param([Parameter(Mandatory)][ValidatePattern('^v\d+\.\d+\.\d+\.\d+$')][string]$Tag,
    [Parameter(Mandatory)][string]$Receipt)
$ErrorActionPreference = 'Stop'
$work = [IO.Directory]::CreateTempSubdirectory('ggea-old-').FullName
try {
    $archive = Join-Path $work 'old.zip'
    python "$PSScriptRoot/legacy_release.py" baseline --destination $archive
    if ($LASTEXITCODE) { throw '旧客户端正式包校验失败' }
    [IO.Compression.ZipFile]::ExtractToDirectory($archive, "$work/old")
    $roots = @(Get-ChildItem "$work/old")
    if ($roots.Count -ne 1 -or !$roots[0].PSIsContainer) { throw 'Invalid baseline ZIP root' }
    dotnet build "$PSScriptRoot/LegacyProbe/LegacyProbe.csproj" -c Release --artifacts-path "$work/build" -o "$work/hook"
    if ($LASTEXITCODE) { throw '旧客户端验收工具构建失败' }
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = Join-Path $roots[0].FullName 'GGEA.exe'
    $start.WorkingDirectory = $roots[0].FullName
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.Environment['DOTNET_STARTUP_HOOKS'] = "$work/hook/LegacyProbe.dll"
    $start.Environment['GGEA_PROBE_RESULT'] = "$work/result"
    $start.Environment['GGEA_PROBE_VERSION'] = $Tag.Substring(1)
    $proc = [Diagnostics.Process]::Start($start)
    try {
        if (!$proc.WaitForExit(32 * 60000)) { $proc.Kill($true); $proc.WaitForExit(); throw '旧客户端验收超时' }
        $result = Get-Content -LiteralPath "$work/result" -Raw -Encoding utf8
        if ($proc.ExitCode -ne 0) { throw $result }
        $report = $result | ConvertFrom-Json
        if ($report.baseline -ne '1.5.20.1' -or $report.version -ne $Tag.Substring(1) -or $report.files -lt 1) { throw 'Incomplete acceptance report' }
        $result | Set-Content -LiteralPath $Receipt -Encoding utf8NoBOM
        Write-Host "原版 $($report.baseline) → $Tag，下载 $($report.downloadedBytes) 字节，验收 $($report.files) 个文件。"
    } finally { $proc.Dispose() }
} finally {
    if ([IO.Path]::GetDirectoryName($work) -ne [IO.Path]::GetTempPath().TrimEnd('\','/') -or
        [IO.Path]::GetFileName($work) -notlike 'ggea-old-*') { throw 'Unexpected QA path' }
    [IO.Directory]::Delete($work, $true)
}
