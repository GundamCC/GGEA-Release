"""找出已有正式完整包、仍需发布增量 ZIP 的版本。"""
import json
import os
import re
import subprocess
from pathlib import Path

SOURCE = "GundamCC/GGEA-SD-Gundam-G-Generation-Eternal-Assistant"
DESTINATION = "GundamCC/GGEA-Release"


def releases(repo):
    pages = subprocess.check_output(["gh", "api", "--paginate", "--slurp",
                                     f"repos/{repo}/releases?per_page=100"])
    return [release for page in json.loads(pages) for release in page]


def pending(source, destination, requested):
    tags = [r["tag_name"] for r in source if not r["draft"] and not r["prerelease"]
            and re.fullmatch(r"v\d+\.\d+\.\d+\.\d+", r["tag_name"])]
    tags.sort(key=lambda tag: tuple(map(int, tag[1:].split("."))))
    # 已迁移的旧标签沿用历史资产；连续发布多个新版时，逐一补齐。
    eligible = [t for t in tags if tuple(map(int, t[1:].split("."))) >= (1, 5, 24, 0)]
    if requested:
        if requested not in eligible:
            raise ValueError(f"Expected published stable release: {requested}")
        return [requested]
    public = {r["tag_name"]: r for r in destination if not r["draft"] and not r["prerelease"]}
    result = []
    for tag in eligible:
        i = tags.index(tag)
        names = {f"GGEA-{tag}-from-{base}-win-x64.delta.zip{suffix}"
                 for base in tags[max(0, i - 2):i] for suffix in ("", ".sha256")}
        assets = public.get(tag, {}).get("assets", [])
        if names and ({a["name"] for a in assets if a["state"] == "uploaded" and a["digest"]} != names
                      or len(assets) != len(names)):
            result.append(tag)
    return result


if __name__ == "__main__":
    tags = pending(releases(SOURCE), releases(DESTINATION), os.environ.get("TAG", ""))
    print("Delta releases:", tags)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        print("tags=" + json.dumps(tags, separators=(",", ":")), file=output)
