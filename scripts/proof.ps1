$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$fallback = Join-Path $env:LOCALAPPDATA 'codex-math-tools\lean-4.19.0-windows\bin'
if (-not (Get-Command lake -ErrorAction SilentlyContinue) -and (Test-Path "$fallback\lake.exe")) {
    $env:Path = "$fallback;$env:Path"
}
Push-Location (Join-Path $root 'proof')
try {
    $version = (& lean --version)
    if ($version -notmatch 'version 4\.19\.0') { throw "Expected Lean 4.19.0, got $version" }
    $version | Out-File -Encoding utf8 '..\logs\lean-version.txt'
    & lake build *> '..\logs\lake-build.log'
    if ($LASTEXITCODE -ne 0) { throw 'lake build failed' }
    & lake env lean Partition.lean *> '..\logs\lean-axioms.log'
    if ($LASTEXITCODE -ne 0) { throw 'axiom audit failed' }
    & lake env lean --run Examples.lean | Out-File -Encoding utf8 '..\logs\lean-examples.txt'
    if ($LASTEXITCODE -ne 0) { throw 'Lean differential examples failed' }
    $forbidden = Select-String -Path 'Partition.lean','Examples.lean' -Pattern '\b(sorry|admit|axiom)\b'
    if ($forbidden) { throw 'unexpected placeholder or axiom declaration' }
    & python '..\tests\check_lean.py'
    if ($LASTEXITCODE -ne 0) { throw 'Python differential check failed' }
    Get-Content '..\logs\lean-axioms.log'
} finally { Pop-Location }
