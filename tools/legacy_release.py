"""从官方完整 ZIP 生成 v1.5.20.1 所需的文件区间索引。不会向 Release 上传附件。"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import urllib.request
from zipfile import ZipFile

MAIN = "GundamCC/GGEA-SD-Gundam-G-Generation-Eternal-Assistant"
RAW = "https://raw.githubusercontent.com/GundamCC/GGEA-Release/main/"
BASE = "v1.5.20.1"


def read_url(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "GGEA-release-check"}), timeout=90)


def official(tag):
    endpoint = f"repos/{MAIN}/releases/{tag}"
    if os.environ.get("GH_TOKEN"):
        # CI 查询元数据使用作业配额；正式包和原版 EXE 仍走公开下载路径。
        release = json.loads(subprocess.check_output(["gh", "api", endpoint]))
    else:
        with read_url(f"https://api.github.com/{endpoint}") as response:
            release = json.load(response)
    actual = release["tag_name"]
    if not re.fullmatch(r"v\d+\.\d+\.\d+\.\d+", actual) or release["draft"] or release["prerelease"]:
        raise ValueError("Expected a stable release")
    if tag != "latest" and tag != "tags/" + actual:
        raise ValueError("Unexpected release tag")
    name = f"GGEA-{actual}-win-x64.zip"
    assets = {a["name"]: a for a in release["assets"] if a["state"] == "uploaded"}
    asset = assets[name]
    url = f"https://github.com/{MAIN}/releases/download/{actual}/{name}"
    if asset["browser_download_url"] != url or assets[name + ".sha256"]["browser_download_url"] != url + ".sha256":
        raise ValueError("Unexpected official package URL")
    return actual, asset


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(asset, path):
    url = asset["browser_download_url"]
    with read_url(url) as source, path.open("wb") as output:
        shutil.copyfileobj(source, output)
    sha = digest(path)
    with read_url(url + ".sha256") as response:
        checksum = response.read().decode("utf-8-sig").strip()
    if (path.stat().st_size != asset["size"] or asset["digest"] != "sha256:" + sha
            or checksum != sha + "  " + asset["name"]):
        raise ValueError("Official archive verification failed")
    return sha


def make_index(archive, tag, sha):
    entries = {}
    with ZipFile(archive) as package, archive.open("rb") as raw:
        items = sorted(package.infolist(), key=lambda item: item.header_offset)
        roots = {item.filename.replace("\\", "/").split("/")[0] for item in items}
        if len(roots) != 1:
            raise ValueError("Expected one package root")
        manifest = None
        for item in items:
            name = item.filename.replace("\\", "/").partition("/")[2]
            if not name or item.is_dir():
                continue
            if name == "build-info.json":
                if manifest is not None:
                    raise ValueError("Duplicate manifest")
                manifest = package.read(item)
                continue
            if (name in entries or set(name.split("/")) & {"", ".", ".."}
                    or ":" in name or item.compress_type not in (0, 8)):
                raise ValueError(f"Invalid ZIP member: {name}")
            raw.seek(item.header_offset)
            header = raw.read(30)
            if header[:4] != b"PK\x03\x04":
                raise ValueError("Invalid ZIP header")
            name_length, extra = struct.unpack_from("<HH", header, 26)
            entries[name] = dict(offset=raw.tell() + name_length + extra, compressed=item.compress_size,
                                 size=item.file_size, method=item.compress_type)
    info = json.loads(manifest)
    if (info["version"] != tag[1:] or info["runtime"] != "win-x64" or set(info["files"]) != set(entries)):
        raise ValueError("ZIP inventory disagrees with release manifest")
    return dict(schema=1, archiveHash=sha, manifest=base64.b64encode(manifest).decode(), entries=entries)


def brotli(source, target, decompress=False):
    mode = "CompressionMode]::Decompress" if decompress else "CompressionLevel]::SmallestSize"
    stream = "$inputFile" if decompress else "$outputFile"
    copy = "$brotli.CopyTo($outputFile)" if decompress else "$inputFile.CopyTo($brotli)"
    command = f"""
        $ErrorActionPreference='Stop'
        $inputFile=[IO.File]::OpenRead($env:INDEX_INPUT)
        $outputFile=[IO.File]::Create($env:INDEX_OUTPUT)
        try {{
            $brotli=[IO.Compression.BrotliStream]::new({stream},[IO.Compression.{mode})
            try {{ {copy} }} finally {{ $brotli.Dispose() }}
        }} finally {{ $inputFile.Dispose(); $outputFile.Dispose() }}
    """
    subprocess.run(["pwsh", "-NoProfile", "-Command", command], check=True,
                   env={**os.environ, "INDEX_INPUT": str(source), "INDEX_OUTPUT": str(target)})


def prepare(tag, archive, asset, sha):
    folder = Path("compat") / tag
    folder.mkdir(exist_ok=True)
    index_path = folder / "files.json.br"
    index = make_index(archive, tag, sha)
    text = archive.parent / "index.json"
    if index_path.exists():
        # 已发布的索引按内容复用，不因 Brotli 版本或 JSON 排版改变其摘要。
        brotli(index_path, text, decompress=True)
        if json.loads(text.read_bytes()) != index:
            raise ValueError("Existing versioned index differs from the official ZIP")
    else:
        text.write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
        brotli(text, index_path)
    release = dict(schemaVersion=1, version=tag[1:], runtime="win-x64", packageName=asset["name"],
                   packageSize=asset["size"], sha256=sha, packageUrl=asset["browser_download_url"],
                   notes=f"旧版客户端可通过官方完整包按文件升级到 {tag}。",
                   index=dict(url=RAW + f"compat/{tag}/files.json.br", size=index_path.stat().st_size,
                              sha256=digest(index_path)))
    Path("compat/latest/release.json").write_text(json.dumps(release, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["plan", "prepare", "baseline", "guard"])
    p.add_argument("--tag", default="")
    p.add_argument("--destination", type=Path)
    args = p.parse_args()
    if args.action == "baseline":
        _, asset = official("tags/" + BASE)
        if asset["digest"] != "sha256:d654e5b822f3df330377f2337ee08361d6d9e1e0d90e2296012279725c6bf0b3":
            raise ValueError("Published legacy binary differs from the verified v1.5.20.1 baseline")
        download(asset, args.destination)
        return
    tag, asset = official("latest")
    if args.tag and args.tag != tag:
        if args.action != "plan":
            raise ValueError(f"Latest stable release is now {tag}")
        # 增量仓库可能先公开同名标签。定时核对会在主仓库正式公开后再处理。
        print(f"Skip {args.tag}; public latest is {tag}")
        if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
            raise ValueError("Manual verification requires the current stable release")
        return
    if args.action == "guard":
        return
    if args.action == "plan":
        receipt = Path("compat/latest/verified.json")
        verified = json.loads(receipt.read_bytes()) if receipt.exists() else {}
        latest = json.loads(Path("compat/latest/release.json").read_bytes())
        if (os.environ.get("GITHUB_EVENT_NAME") == "schedule" and verified.get("tag") == tag
                and verified.get("archiveDigest") == asset["digest"] and latest["version"] == tag[1:]
                and "sha256:" + latest["sha256"] == asset["digest"]):
            return
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            print("tag=" + tag, file=f)
            print("digest=" + asset["digest"], file=f)
        return
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / asset["name"]
        prepare(tag, archive, asset, download(asset, archive))


if __name__ == "__main__":
    main()
