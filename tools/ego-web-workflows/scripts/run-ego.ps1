[CmdletBinding(DefaultParameterSetName='Round')]
param(
    [Parameter(Mandatory, ParameterSetName='Round')][string]$ScriptPath,
    [Parameter(Mandatory, ParameterSetName='Guide')][switch]$Guide
)
$ErrorActionPreference = 'Stop'
$cmd = Get-Command ego-browser -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
$exe = if ($cmd) { $cmd.Source } else { Join-Path $HOME '.local/share/ego/active_version_dir/ego-browser.exe' }
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'ego-browser missing. See the official ego-browser skill installation reference.' }
if ($Guide) { & $exe skill; exit $LASTEXITCODE }
$file = Get-Item -LiteralPath $ScriptPath
if ($file.PSIsContainer -or $file.Extension -ne '.mjs') { throw 'Expected a local UTF-8 .mjs round file.' }
$url = ([uri]$file.FullName).AbsoluteUri.Replace("'",'%27')
if (!$url.StartsWith('file:///')) { throw 'Use a local file.' }
& $exe nodejs -e "await import('$url')"
exit $LASTEXITCODE
