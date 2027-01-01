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
    [string]$Openings,
    [string]$Fastchess
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (!$Fastchess) {
    $Fastchess = Join-Path $root 'toolchain-downloads\fastchess-1.8.3-alpha\fastchess-windows-x86-64\fastchess.exe'
}
if (!$Openings) {
    $Openings = Join-Path $root 'benchmarks\openings\smoke.epd'
}
$fastchessExe = (Resolve-Path -LiteralPath $Fastchess).Path
$engine = (Resolve-Path -LiteralPath (Join-Path $root 'build\blood-chess.exe')).Path
$opponentExe = (Resolve-Path -LiteralPath $Opponent).Path
$book = (Resolve-Path -LiteralPath $Openings).Path
$openingCount = @(Get-Content -LiteralPath $book | Where-Object { $_.Trim() }).Count
if ($Rounds -gt $openingCount) {
    throw "Requested $Rounds opening pairs, but $book contains only $openingCount positions."
}
$matchOutput = Join-Path $root 'build\matches'
$null = New-Item -ItemType Directory -Force -Path $matchOutput
$pgn = Join-Path $matchOutput "$OpponentName.pgn"
$log = Join-Path $matchOutput "$OpponentName.log"
if ((Test-Path -LiteralPath $pgn) -or (Test-Path -LiteralPath $log)) {
    throw "Match output for $OpponentName already exists."
}

Push-Location -LiteralPath $matchOutput
try {
    & $fastchessExe -engine "cmd=$engine" name=Blood-Phase3 option.Hash=16 -engine "cmd=$opponentExe" "name=$OpponentName" `
        -each proto=uci tc=10+0.1 -rounds $Rounds -games 2 -repeat -concurrency $Concurrency `
        -openings "file=$book" format=epd order=sequential -pgnout "file=$pgn" append=false timeleft=true 2>&1 |
        Tee-Object -FilePath $log
    if ($LASTEXITCODE -ne 0) { throw "Fastchess failed with exit code $LASTEXITCODE." }
} finally {
    Pop-Location
}
