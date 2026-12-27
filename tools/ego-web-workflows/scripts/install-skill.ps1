[CmdletBinding(SupportsShouldProcess=$true)]
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('codex','claude','agents','antigravity','custom')]
    [string]$Target,
    [string]$Destination
)
$ErrorActionPreference = 'Stop'
$root = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
$name = 'ego-web-workflows'
if ($Destination -and $Target -ne 'custom') { throw 'Destination requires Target custom.' }
$dst = switch ($Target) {
    'codex' {
        $base = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
        Join-Path $base "skills/$name"
    }
    'claude' { Join-Path $HOME ".claude/skills/$name" }
    'agents' { Join-Path $HOME ".agents/skills/$name" }
    'antigravity' { Join-Path $HOME ".gemini/antigravity/skills/$name" }
    'custom' {
        if (!$Destination) { throw 'Specify a new skill directory with -Destination.' }
        $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
    }
}
$dst = [IO.Path]::GetFullPath($dst)
if (Test-Path -LiteralPath $dst) { throw 'Destination exists. Refusing to overwrite.' }
if ($dst.StartsWith($root + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a destination outside the source skill.'
}
$files = @(
    'README.md','SKILL.md','agents/openai.yaml',
    'references/actions.md','references/cases.md','references/research.md',
    'references/runtime.md','references/tool-routing.md',
    'scripts/run-ego.ps1','scripts/discover.py','scripts/install-skill.ps1'
)
foreach ($file in $files) {
    if (!(Test-Path -LiteralPath (Join-Path $root $file) -PathType Leaf)) { throw "Missing $file" }
}
if ($PSCmdlet.ShouldProcess($dst, 'Copy reviewed skill files')) {
    New-Item -ItemType Directory -Path $dst | Out-Null
    foreach ($sub in 'agents','scripts','references') {
        New-Item -ItemType Directory -Path (Join-Path $dst $sub) | Out-Null
    }
    foreach ($file in $files) {
        [IO.File]::Copy((Join-Path $root $file), (Join-Path $dst $file), $false)
    }
    Write-Output 'Skill files copied. Browser and account state are not included.'
}
