[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$Opponent,
    [Parameter(Mandatory)]
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9_.-]*$')]
    [string]$OpponentName,
    [ValidateRange(1, 2147483647)]
    [int]$Rounds = 4,
    [ValidateRange(1, 4)]
    [int]$Concurrency = 2,
    [string]$Openings = (Join-Path $PSScriptRoot 'phase3-openings.epd')
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$fastchess = (Resolve-Path -LiteralPath (Join-Path $root 'toolchain-downloads\fastchess-1.8.3-alpha\fastchess-windows-x86-64\fastchess.exe')).Path
$engine = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'build\blood-chess-phase3.exe')).Path
$opponentExe = (Resolve-Path -LiteralPath $Opponent).Path
$book = (Resolve-Path -LiteralPath $Openings).Path
$openingCount = @(Get-Content -LiteralPath $book | Where-Object { $_.Trim() }).Count
if ($Rounds -gt $openingCount) {
    throw "Requested $Rounds opening pairs, but $book contains only $openingCount positions."
}
$build = Split-Path -Parent $engine
$pgn = Join-Path $build "phase3-$OpponentName.pgn"
$log = Join-Path $build "phase3-$OpponentName.log"
if ((Test-Path -LiteralPath $pgn) -or (Test-Path -LiteralPath $log)) {
    throw "Match output for $OpponentName already exists."
}

Push-Location -LiteralPath $build
try {
    & $fastchess -engine "cmd=$engine" name=Blood-Phase3 option.Hash=16 -engine "cmd=$opponentExe" "name=$OpponentName" `
        -each proto=uci tc=10+0.1 -rounds $Rounds -games 2 -repeat -concurrency $Concurrency `
        -openings "file=$book" format=epd order=sequential -pgnout "file=$pgn" append=false timeleft=true 2>&1 |
        Tee-Object -FilePath $log
    if ($LASTEXITCODE -ne 0) { throw "Fastchess failed with exit code $LASTEXITCODE." }
} finally {
    Pop-Location
}
