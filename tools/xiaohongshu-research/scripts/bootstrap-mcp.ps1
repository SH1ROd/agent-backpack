param(
    [string]$RuntimeDirectory = '',
    [int]$Port = 18061,
    [string]$BinaryPath = '',
    [switch]$BuildFromSource,
    [switch]$Restart,
    [switch]$Stop
)

$ErrorActionPreference = 'Stop'

$skillRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$versions = Get-Content -LiteralPath (Join-Path $skillRoot 'assets/versions.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$binaryName = $versions.mcp.binary_name
$expectedBinHash = $versions.mcp.binary_sha256.ToLowerInvariant()
$expectedPatchHash = $versions.mcp.patch_sha256.ToLowerInvariant()
$baseCommit = $versions.mcp.base_commit
$upstream = $versions.upstream

if (-not $RuntimeDirectory) {
    $baseLocal = if ($env:LOCALAPPDATA) { $env:LOCALAPPDATA } else { Join-Path $HOME '.local/share' }
    $RuntimeDirectory = Join-Path $baseLocal 'XhsResearch/mcp'
}
$RuntimeDirectory = [System.IO.Path]::GetFullPath($RuntimeDirectory)

if ($Port -lt 1024 -or $Port -gt 65535) {
    throw "Port must be between 1024 and 65535, got: $Port"
}

function Get-Sha256Lower([string]$Path) {
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Get-PortListenerProcess([int]$ListenPort) {
    $conn = Get-NetTCPConnection -LocalPort $ListenPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $conn) { return $null }
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)" -ErrorAction SilentlyContinue
    return [pscustomobject]@{
        Pid = [int]$conn.OwningProcess
        LocalAddress = $conn.LocalAddress
        ExecutablePath = if ($proc) { $proc.ExecutablePath } else { $null }
    }
}

$targetBinary = Join-Path $RuntimeDirectory $binaryName

if ($Stop) {
    $listener = Get-PortListenerProcess -ListenPort $Port
    if (-not $listener) {
        [pscustomobject]@{ ok = $true; action = 'stop'; status = 'not_running'; port = $Port } | ConvertTo-Json -Depth 4
        return
    }
    if (-not $listener.ExecutablePath -or -not [string]::Equals([System.IO.Path]::GetFullPath($listener.ExecutablePath), $targetBinary, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to stop port $Port owner PID $($listener.Pid) ($($listener.ExecutablePath)): does not match expected binary $targetBinary"
    }
    Stop-Process -Id $listener.Pid -Force
    [pscustomobject]@{ ok = $true; action = 'stop'; stopped_pid = $listener.Pid; port = $Port; binary = $listener.ExecutablePath } | ConvertTo-Json -Depth 4
    return
}

try {
    New-Item -ItemType Directory -Force -Path $RuntimeDirectory | Out-Null
} catch {
    throw "Cannot create writable runtime directory '$RuntimeDirectory': $($_.Exception.Message). Choose a writable path instead of forcing privilege elevation."
}

$holdPath = Join-Path $RuntimeDirectory 'access-hold.json'
if (Test-Path -LiteralPath $holdPath) {
    $hold = Get-Content -LiteralPath $holdPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($hold.active) {
        throw "Access hold active at $holdPath (reason: $($hold.reason)). Refusing to start MCP service; inspect incident and confirm with user before clearing."
    }
}

$receiptPath = Join-Path $RuntimeDirectory 'build-manifest.json'
$binarySource = ''

if ($BinaryPath) {
    $resolvedInput = [System.IO.Path]::GetFullPath($BinaryPath)
    if (-not (Test-Path -LiteralPath $resolvedInput)) {
        throw "BinaryPath not found: $resolvedInput"
    }
    $actualHash = Get-Sha256Lower $resolvedInput
    if ($actualHash -ne $expectedBinHash) {
        throw "BinaryPath SHA256 mismatch. Expected $expectedBinHash, got $actualHash"
    }
    if (-not [string]::Equals($resolvedInput, $targetBinary, [StringComparison]::OrdinalIgnoreCase)) {
        Copy-Item -LiteralPath $resolvedInput -Destination $targetBinary -Force
    }
    $binarySource = 'explicit_binary_path'
} elseif ($BuildFromSource) {
    foreach ($tool in @('git', 'go')) {
        if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
            throw "Required build tool not found on PATH: $tool"
        }
    }
    $patchFile = Join-Path $skillRoot 'assets/v2.8.0-login-fix3.patch'
    if (-not (Test-Path -LiteralPath $patchFile)) {
        throw "Patch file missing: $patchFile"
    }
    $actualPatchHash = Get-Sha256Lower $patchFile
    if ($actualPatchHash -ne $expectedPatchHash) {
        throw "Patch SHA256 mismatch. Expected $expectedPatchHash, got $actualPatchHash"
    }
    $stamp = Get-Date -Format 'yyyy-MM-dd_HHmmss'
    $srcDir = Join-Path $RuntimeDirectory "src-$stamp"
    & git clone --no-checkout $upstream $srcDir | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "git clone failed for $upstream" }
    & git -C $srcDir fetch --depth 1 origin $baseCommit | Out-Null
    & git -C $srcDir checkout --detach $baseCommit | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "git checkout failed for pinned commit $baseCommit" }
    & git -C $srcDir apply --check $patchFile
    if ($LASTEXITCODE -ne 0) { throw "git apply --check failed for $patchFile" }
    & git -C $srcDir apply $patchFile
    if ($LASTEXITCODE -ne 0) { throw "git apply failed for $patchFile" }
    $builtExe = Join-Path $RuntimeDirectory $binaryName
    Push-Location $srcDir
    try {
        & go build -ldflags "-X main.version=v2.8.0-login-fix3" -o $builtExe .
        if ($LASTEXITCODE -ne 0) { throw "go build failed" }
    } finally {
        Pop-Location
    }
    $builtHash = Get-Sha256Lower $builtExe
    $receipt = [ordered]@{
        built_at = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
        timezone = 'Asia/Shanghai'
        upstream = $upstream
        base_commit = $baseCommit
        patch_sha256 = $actualPatchHash
        binary_name = $binaryName
        binary_sha256 = $builtHash
        go_version = (& go version)
        src_dir = $srcDir
    }
    $receipt | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $receiptPath -Encoding UTF8
    $binarySource = 'built_from_pinned_source'
} else {
    $bundled = Join-Path $skillRoot "assets/runtime/windows-amd64/$binaryName"
    if (Test-Path -LiteralPath $targetBinary) {
        $existingHash = Get-Sha256Lower $targetBinary
        $receiptHash = $null
        if (Test-Path -LiteralPath $receiptPath) {
            $r = Get-Content -LiteralPath $receiptPath -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($r.patch_sha256 -eq $expectedPatchHash -and $r.base_commit -eq $baseCommit) {
                $receiptHash = $r.binary_sha256.ToLowerInvariant()
            }
        }
        if ($existingHash -eq $expectedBinHash) {
            $binarySource = 'runtime_verified_pinned_hash'
        } elseif ($receiptHash -and $existingHash -eq $receiptHash) {
            $binarySource = 'runtime_verified_build_receipt'
        } else {
            throw "Existing binary at $targetBinary failed hash verification ($existingHash). Remove it, pass -BinaryPath, or rebuild with -BuildFromSource."
        }
    } elseif (Test-Path -LiteralPath $bundled) {
        $bundledHash = Get-Sha256Lower $bundled
        if ($bundledHash -ne $expectedBinHash) {
            throw "Bundled binary SHA256 mismatch. Expected $expectedBinHash, got $bundledHash"
        }
        Copy-Item -LiteralPath $bundled -Destination $targetBinary -Force
        $binarySource = 'bundled_windows_amd64'
    } else {
        throw "MCP binary not found at $targetBinary or bundled path $bundled. Use the full Windows migration ZIP, pass -BinaryPath, or run with -BuildFromSource (requires git, go, and network)."
    }
}

$listener = Get-PortListenerProcess -ListenPort $Port
if ($listener) {
    $sameBin = $listener.ExecutablePath -and [string]::Equals([System.IO.Path]::GetFullPath($listener.ExecutablePath), $targetBinary, [StringComparison]::OrdinalIgnoreCase)
    if (-not $sameBin) {
        throw "Port $Port is already occupied by a different process (PID $($listener.Pid): $($listener.ExecutablePath)). Choose another -Port."
    }
    if (-not $Restart) {
        [pscustomobject]@{
            ok = $true
            status = 'already_running'
            pid = $listener.Pid
            endpoint = "http://127.0.0.1:$Port"
            mcp_endpoint = "http://127.0.0.1:$Port/mcp"
            runtime_directory = $RuntimeDirectory
            binary = $targetBinary
            binary_source = $binarySource
        } | ConvertTo-Json -Depth 4
        return
    }
    Stop-Process -Id $listener.Pid -Force
    Start-Sleep -Milliseconds 600
}

$diagDir = Join-Path $RuntimeDirectory 'login-diagnostics'
New-Item -ItemType Directory -Force -Path $diagDir | Out-Null

$stamp = Get-Date -Format 'yyyy-MM-dd_HHmmss'
$stdoutLog = Join-Path $RuntimeDirectory "$stamp.stdout.log"
$stderrLog = Join-Path $RuntimeDirectory "$stamp.stderr.log"
$cookiesPath = Join-Path $RuntimeDirectory 'cookies.json'

$prevCookies = $env:COOKIES_PATH
$prevDiag = $env:XHS_LOGIN_DIAGNOSTICS
try {
    $env:COOKIES_PATH = $cookiesPath
    $env:XHS_LOGIN_DIAGNOSTICS = $diagDir
    $proc = Start-Process -FilePath $targetBinary `
        -ArgumentList '-headless=true', '-port', "127.0.0.1:$Port" `
        -WorkingDirectory $RuntimeDirectory `
        -WindowStyle Hidden `
        -RedirectStandardOutput $stdoutLog `
        -RedirectStandardError $stderrLog `
        -PassThru
    $proc.Id | Set-Content -LiteralPath (Join-Path $RuntimeDirectory 'mcp.pid') -Encoding UTF8
} finally {
    $env:COOKIES_PATH = $prevCookies
    $env:XHS_LOGIN_DIAGNOSTICS = $prevDiag
}

Start-Sleep -Milliseconds 900
$stillAlive = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
$listeningNow = [bool](Get-PortListenerProcess -ListenPort $Port)

[pscustomobject]@{
    ok = [bool]$stillAlive
    status = if ($listeningNow) { 'started_and_listening' } elseif ($stillAlive) { 'started_initializing' } else { 'exited_early' }
    pid = $proc.Id
    endpoint = "http://127.0.0.1:$Port"
    mcp_endpoint = "http://127.0.0.1:$Port/mcp"
    runtime_directory = $RuntimeDirectory
    cookies_path = $cookiesPath
    diagnostics_dir = $diagDir
    stdout_log = $stdoutLog
    stderr_log = $stderrLog
    binary = $targetBinary
    binary_source = $binarySource
    note = if (-not $listeningNow) { 'First startup may download ~140-190MB bundled browser; inspect stderr_log and wait before calling health.' } else { 'Ready for health/login check.' }
} | ConvertTo-Json -Depth 4
