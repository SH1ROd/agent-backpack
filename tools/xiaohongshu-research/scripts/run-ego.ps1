param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('open-login', 'handoff', 'check-identity', 'search', 'detail', 'finish')]
    [string]$Action,
    [int]$SpaceId = 0,
    [string]$SpaceName = 'xhs-research',
    [string]$PageLabel = 'p1',
    [string]$Keyword = '',
    [string]$NoteId = '',
    [string]$XsecToken = '',
    [int]$MaxNotes = 20,
    [int]$MaxRoots = 20,
    [int]$ReplyLimit = 20,
    [int]$MaxScrolls = 12,
    [int]$MaxExpandClicks = 30,
    [string]$ExpectedUserId = '',
    [string[]]$KeepPages = @(),
    [string]$Output = '',
    [string]$RuntimeDirectory = ''
)

$ErrorActionPreference = 'Stop'

$collectorPath = (Resolve-Path (Join-Path $PSScriptRoot 'ego_collect.mjs')).Path
$xhsPy = (Resolve-Path (Join-Path $PSScriptRoot 'xhs.py')).Path

$baseLocal = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { Join-Path $HOME '.local/share' }
if (-not $RuntimeDirectory) {
    $RuntimeDirectory = Join-Path $baseLocal 'XhsResearch/ego'
}
if (-not $Output) {
    $Output = Join-Path $baseLocal 'XhsResearch/runs'
}
$holdPath = Join-Path $RuntimeDirectory 'access-hold.json'
if ($Action -notin @('handoff', 'finish') -and (Test-Path -LiteralPath $holdPath)) {
    $hold = Get-Content -LiteralPath $holdPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($hold.active) {
        throw "Access hold active at $holdPath (reason: $($hold.reason)). Refusing to send website requests."
    }
}

function Find-EgoBrowser {
    $cmd = Get-Command 'ego-browser' -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $activeLink = Join-Path $HOME '.local/share/ego/active_version_dir/ego-browser.exe'
    if (Test-Path -LiteralPath $activeLink) { return $activeLink }
    $programFilesRoot = if ($env:ProgramFiles) { $env:ProgramFiles } else { 'C:\Program Files' }
    $roots = @(Join-Path $programFilesRoot 'Citro Labs/ego lite/Application')
    if ($env:LOCALAPPDATA) {
        $roots += Join-Path $env:LOCALAPPDATA 'Citro Labs/ego lite/Application'
    }
    $found = @()
    foreach ($r in $roots) {
        if (Test-Path -LiteralPath $r) {
            Get-ChildItem -LiteralPath $r -Directory -ErrorAction SilentlyContinue | ForEach-Object {
                $exe = Join-Path $_.FullName 'ego-browser.exe'
                if (Test-Path -LiteralPath $exe) {
                    $ver = [version]'0.0.0.0'
                    [void][version]::TryParse($_.Name, [ref]$ver)
                    $found += [pscustomobject]@{ Version = $ver; Path = $exe }
                }
            }
        }
    }
    if ($found.Count -gt 0) {
        return ($found | Sort-Object Version -Descending | Select-Object -First 1).Path
    }
    throw "ego-browser executable not found on PATH or standard Citro Labs install directories. Install EgoLite from https://lite.ego.app/ and complete first-run onboarding."
}

$egoExe = Find-EgoBrowser

$outputRoot = [System.IO.Path]::GetFullPath($Output)
$shanghaiNow = [DateTimeOffset]::UtcNow.ToOffset([TimeSpan]::FromHours(8))
$stamp = $shanghaiNow.ToString('yyyy-MM-dd_HHmmss_ffffff')
$batchDir = Join-Path $outputRoot "$stamp-ego-$Action"
New-Item -ItemType Directory -Force -Path $batchDir | Out-Null

$capturedAt = $shanghaiNow.ToString('yyyy-MM-dd HH:mm:ss')
$config = [ordered]@{
    action = $Action
    spaceId = $SpaceId
    spaceName = $SpaceName
    pageLabel = $PageLabel
    keyword = $Keyword
    noteId = $NoteId
    xsecToken = $XsecToken
    maxNotes = $MaxNotes
    maxRoots = $MaxRoots
    replyLimit = $ReplyLimit
    maxScrolls = $MaxScrolls
    maxExpandClicks = $MaxExpandClicks
    expectedUserId = $ExpectedUserId
    keepPages = @($KeepPages)
    outputDir = ($batchDir -replace '\\', '/')
}

$requestPath = Join-Path $batchDir 'request.json'
$config | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $requestPath -Encoding UTF8

$collectorUrl = ([uri]$collectorPath).AbsoluteUri | ConvertTo-Json -Compress
$configJson = $config | ConvertTo-Json -Depth 6 -Compress
$entryPath = Join-Path $batchDir 'entry.mjs'
$entryCode = @"
const { runJob } = await import($collectorUrl);
const config = $configJson;
await runJob(config);
"@
[System.IO.File]::WriteAllText($entryPath, $entryCode, [System.Text.UTF8Encoding]::new($false))

$entryUrl = ([uri]$entryPath).AbsoluteUri.Replace("'", '%27')
$rawOutput = & $egoExe nodejs -e "await import('$entryUrl')"
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    Write-Output $rawOutput
    exit $exitCode
}

$normalizeResult = $null
$rawJsonCandidate = if ($Action -eq 'search') {
    Join-Path $batchDir 'search.json'
} elseif ($Action -eq 'detail') {
    Join-Path $batchDir 'detail.json'
} else {
    $null
}

if ($rawJsonCandidate -and (Test-Path -LiteralPath $rawJsonCandidate)) {
    $recordsFile = Join-Path $batchDir 'records.jsonl'
    $normJson = & python $xhsPy normalize $rawJsonCandidate --records $recordsFile --captured-at $capturedAt
    if ($LASTEXITCODE -ne 0) {
        throw "Normalization failed for $rawJsonCandidate"
    }
    $normalizeResult = $normJson | ConvertFrom-Json
}

[pscustomobject]@{
    ok = $true
    action = $Action
    ego_browser = $egoExe
    batch_directory = $batchDir
    captured_at = $capturedAt
    normalize = $normalizeResult
    collector_output = ($rawOutput -join "`n")
} | ConvertTo-Json -Depth 6
