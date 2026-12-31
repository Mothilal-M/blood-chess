[CmdletBinding()]
param(
    [string]$VisualStudio,
    [string]$Python = 'python',
    [ValidateSet(1, 2, 3)][int]$Phase = 1
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$toolchainRoot = Join-Path $root 'toolchain-downloads'
$compiler = Join-Path $toolchainRoot 'blood-0.0.26\bin\blood.exe'
if (!(Test-Path -LiteralPath $compiler -PathType Leaf)) {
    throw 'Run the Phase 0 setup to extract the verified Blood 0.0.26 compiler.'
}
$banner = & $compiler --version
if ($LASTEXITCODE -ne 0 -or ($banner -join ' ') -notmatch '(?<![\d.])0\.0\.26(?![\d.])') {
    throw "Expected Blood 0.0.26. Received: $banner"
}
$banner

if (!$VisualStudio) {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    $VisualStudio = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if ($LASTEXITCODE -ne 0 -or !$VisualStudio) { throw 'Visual Studio x64 C++ Build Tools were not found.' }
}
$vcvars = Join-Path $VisualStudio 'VC\Auxiliary\Build\vcvars64.bat'
$clang = Join-Path $VisualStudio 'VC\Tools\Llvm\x64\bin\clang.exe'
$linker = Join-Path (Split-Path -Parent $clang) 'lld-link.exe'
foreach ($tool in $vcvars, $clang, $linker) {
    if (!(Test-Path -LiteralPath $tool -PathType Leaf)) { throw "Missing tool: $tool" }
}
& $clang --version
if ($LASTEXITCODE -ne 0) { throw 'Clang version check failed.' }
& $linker --version
if ($LASTEXITCODE -ne 0) { throw 'LLD version check failed.' }

$vcEnvironment = & cmd.exe /d /c ('call "' + $vcvars + '" >nul && set')
if ($LASTEXITCODE -ne 0) { throw 'Could not initialize the Visual Studio x64 environment.' }
$oldEnvironment = @{}
function Set-BuildEnvironment([string]$Name, [string]$Value) {
    if (!$oldEnvironment.ContainsKey($Name)) {
        $oldEnvironment[$Name] = [Environment]::GetEnvironmentVariable($Name, 'Process')
    }
    [Environment]::SetEnvironmentVariable($Name, $Value, 'Process')
}

Push-Location -LiteralPath $PSScriptRoot
try {
    foreach ($entry in $vcEnvironment) {
        if ($entry -match '^(PATH|LIB|LIBPATH|INCLUDE|VCINSTALLDIR|VSINSTALLDIR|VCToolsInstallDir|VCToolsVersion|WindowsSdkDir|WindowsSDKVersion|UniversalCRTSdkDir|UCRTVersion)=(.*)$') {
            Set-BuildEnvironment $Matches[1] $Matches[2]
        }
    }
    Set-BuildEnvironment 'PATH' "$(Split-Path -Parent $clang);$env:PATH"
    Set-BuildEnvironment 'BLOOD_CC' $clang
    Set-BuildEnvironment 'BLOOD_DB' (Join-Path $toolchainRoot 'store-phase1-0.0.26')
    Set-BuildEnvironment 'BLOOD_TOOLCHAIN' 'local'
    Set-BuildEnvironment 'BLOOD_OBJ_CACHE' '0'
    Set-BuildEnvironment 'BLOOD_NO_VERDICT_CACHE' '1'

    $build = Join-Path $PSScriptRoot 'build'
    $null = New-Item -ItemType Directory -Path $build -Force
    $binary = Join-Path $build "blood-chess-phase$Phase.exe"
    $entry = switch ($Phase) {
        1 { 'bloodchess.main' }
        2 { 'bloodchess.engine.main' }
        3 { 'bloodchess.optimized.main' }
    }
    & $compiler test --engine native
    if ($LASTEXITCODE -ne 0) { throw 'Blood native tests failed.' }
    & $compiler build $entry --release -o $binary
    if ($LASTEXITCODE -ne 0) { throw 'Blood native release build failed.' }

    $verifier = if ($Phase -eq 1) { 'verify.py' } else { 'verify-phase2.py' }
    $verifyArgs = if ($Phase -eq 3) { @('--phase', '3') } else { @() }
    & $Python -B (Join-Path $PSScriptRoot $verifier) $binary @verifyArgs
    if ($LASTEXITCODE -ne 0) { throw "Phase $Phase verification failed." }
    "Native binary: $binary"
} finally {
    Pop-Location
    foreach ($name in $oldEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $oldEnvironment[$name], 'Process')
    }
}
