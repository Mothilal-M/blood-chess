[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$BloodArchive,
    [string]$Clang
)

$ErrorActionPreference = 'Stop'
$bloodVersion = '0.0.26'
$expectedHash = '99ce754484151e748bb0a02d67c5e2889c25ba56f1b1a805a28bc4d96d3f3cbb'
$archivePath = (Resolve-Path -LiteralPath $BloodArchive).Path
$actualHash = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash
if ($actualHash -ne $expectedHash) {
    throw "The archive does not match the official Blood $bloodVersion Windows x64 ZIP."
}

$root = Split-Path -Parent $PSScriptRoot
$phaseOutput = Join-Path $root 'build'
$null = New-Item -ItemType Directory -Path $phaseOutput -Force
$toolchainRoot = Join-Path $root 'toolchain-downloads'
$toolchain = Join-Path $toolchainRoot "blood-$bloodVersion"
$compiler = Join-Path $toolchain 'bin\blood.exe'
if (!(Test-Path -LiteralPath $compiler -PathType Leaf)) {
    Expand-Archive -LiteralPath $archivePath -DestinationPath $toolchain -Force
}
if (!(Test-Path -LiteralPath $compiler -PathType Leaf)) {
    throw "The archive did not yield a Blood compiler at $compiler."
}

$banner = & $compiler --version
if ($LASTEXITCODE -ne 0 -or ($banner -join ' ') -notmatch '(?<![\d.])0\.0\.26(?![\d.])') {
    throw "Expected Blood $bloodVersion. Received: $banner"
}
$banner | Write-Output

$previousEnv = @{
    PATH = $env:PATH
    BLOOD_CC = $env:BLOOD_CC
    BLOOD_DB = $env:BLOOD_DB
    BLOOD_TOOLCHAIN = $env:BLOOD_TOOLCHAIN
    BLOOD_NO_VERDICT_CACHE = $env:BLOOD_NO_VERDICT_CACHE
    BLOOD_OBJ_CACHE = $env:BLOOD_OBJ_CACHE
}
Push-Location -LiteralPath (Join-Path $root 'examples\native-uci-smoke')
try {
    if ($Clang) {
        $clangPath = (Resolve-Path -LiteralPath $Clang).Path
        $env:BLOOD_CC = $clangPath
        $env:PATH = "$(Split-Path -Parent $clangPath);$env:PATH"
        Write-Output "Clang: $clangPath"
        & $clangPath --version
        if ($LASTEXITCODE -ne 0) { throw 'Clang version check failed.' }
        $linker = Get-Command lld-link.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($linker) {
            Write-Output "Linker: $($linker.Source)"
            & $linker.Source --version
            if ($LASTEXITCODE -ne 0) { throw 'lld-link version check failed.' }
        }
    }
    if (!$env:BLOOD_DB) {
        $env:BLOOD_DB = Join-Path $toolchainRoot "store-$bloodVersion"
    }
    $env:BLOOD_TOOLCHAIN = 'local'
    $env:BLOOD_NO_VERDICT_CACHE = '1'
    $env:BLOOD_OBJ_CACHE = '0'

    & $compiler test --engine native
    if ($LASTEXITCODE -ne 0) { throw 'Blood native tests failed.' }

    $binary = Join-Path $phaseOutput 'blood-chess-phase0.exe'
    & $compiler build phasezero.main --release -o $binary
    if ($LASTEXITCODE -ne 0) { throw 'Blood native release build failed.' }

    $binaryReader = [IO.BinaryReader]::new([IO.File]::OpenRead($binary))
    try {
        if ($binaryReader.ReadUInt16() -ne 0x5A4D) { throw 'Expected a Windows executable.' }
        $binaryReader.BaseStream.Position = 0x3C
        $binaryReader.BaseStream.Position = $binaryReader.ReadUInt32()
        if ($binaryReader.ReadUInt32() -ne 0x00004550 -or $binaryReader.ReadUInt16() -ne 0x8664) {
            throw 'Expected a Windows x64 PE executable.'
        }
    }
    finally {
        $binaryReader.Dispose()
    }

    & python -B (Join-Path $root 'tests\smoke_native.py') $binary
    if ($LASTEXITCODE -ne 0) { throw 'Native UCI smoke test failed.' }
    Write-Output "Native binary: $binary"
}
finally {
    Pop-Location
    foreach ($name in $previousEnv.Keys) {
        Set-Item "Env:$name" $previousEnv[$name]
    }
}
