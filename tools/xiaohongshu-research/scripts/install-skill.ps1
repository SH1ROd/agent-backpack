param(
    [ValidateSet('codex', 'claude', 'agents', 'antigravity', 'custom')]
    [string]$Target = 'codex',
    [string]$Destination = '',
    [switch]$All
)

$ErrorActionPreference = 'Stop'

$skillRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$skillName = 'xiaohongshu-research'

function Resolve-TargetPath([string]$Kind) {
    switch ($Kind) {
        'codex' {
            $base = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
            return Join-Path $base "skills/$skillName"
        }
        'claude' {
            return Join-Path $HOME ".claude/skills/$skillName"
        }
        'agents' {
            return Join-Path $HOME ".agents/skills/$skillName"
        }
        'antigravity' {
            return Join-Path $HOME ".gemini/antigravity/skills/$skillName"
        }
        'custom' {
            if (-not $Destination) { throw "-Destination is required when -Target is custom" }
            return [System.IO.Path]::GetFullPath($Destination)
        }
    }
}

function Copy-CleanSkill([string]$Src, [string]$Dst) {
    $resolvedSrc = [System.IO.Path]::GetFullPath($Src)
    $resolvedDst = [System.IO.Path]::GetFullPath($Dst)
    if ([string]::Equals($resolvedSrc, $resolvedDst, [StringComparison]::OrdinalIgnoreCase)) {
        return [pscustomobject]@{ destination = $resolvedDst; status = 'skipped_same_path' }
    }
    if (Test-Path -LiteralPath $resolvedDst) {
        throw "Destination already exists: $resolvedDst. Choose an unused destination."
    }
    New-Item -ItemType Directory -Force -Path $resolvedDst | Out-Null

    $allowedTop = @('README.md', 'SKILL.md', 'bundle-manifest.json', 'agents', 'assets', 'references', 'scripts')
    foreach ($entry in $allowedTop) {
        $from = Join-Path $resolvedSrc $entry
        if (Test-Path -LiteralPath $from) {
            Copy-Item -LiteralPath $from -Destination $resolvedDst -Recurse -Force
        }
    }
    # Prune caches only inside the destination created by this invocation.
    Get-ChildItem -LiteralPath $resolvedDst -Recurse -Force -ErrorAction SilentlyContinue |
        Where-Object { -not $_.PSIsContainer -and ($_.Extension -in @('.pyc', '.pyo') -or $_.Name -like '*cookies*') } |
        Remove-Item -Force -ErrorAction SilentlyContinue

    $skillMd = Join-Path $resolvedDst 'SKILL.md'
    if (-not (Test-Path -LiteralPath $skillMd)) {
        throw "Install verification failed: missing $skillMd"
    }
    return [pscustomobject]@{ destination = $resolvedDst; status = 'installed'; skill_md = $skillMd }
}

$targets = if ($All) {
    @('codex', 'claude', 'agents', 'antigravity')
} else {
    @($Target)
}

$results = @()
foreach ($t in $targets) {
    $dest = Resolve-TargetPath -Kind $t
    $res = Copy-CleanSkill -Src $skillRoot -Dst $dest
    $results += [pscustomobject]@{ target = $t; destination = $res.destination; status = $res.status }
}

[pscustomobject]@{
    ok = $true
    source = $skillRoot
    installed = $results
    note = 'Open a new agent chat session for automatic skill discovery; or point the AI directly to SKILL.md.'
} | ConvertTo-Json -Depth 5
