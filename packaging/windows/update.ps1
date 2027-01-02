# PoE Bar's update helper (Windows build), started by selfupdate.py from a copy in %TEMP%:
#   waits until the bar (-Wait <pid>) has ended, moves the program folder (-Old) aside as PoE-Bar.old,
#   moves the unpacked new one (-New) into its place and starts the new PoE-Bar.exe.
#   If the new one cannot take the old one's place, the old one is put back and started again.
#   -NoStart: swap only (the test in test.ps1). Writes what it does to -Log.
param(
    [Parameter(Mandatory)][int]$Wait,
    [Parameter(Mandatory)][string]$Old,
    [Parameter(Mandatory)][string]$New,
    [string]$Log = "$env:TEMP\poe-bar-update.log",
    [string]$Zip = "",
    [switch]$NoStart
)
$ErrorActionPreference = "Stop"
function Say($text) { Add-Content -Encoding utf8 -Path $Log -Value ("{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $text) }

function Move-Retry($from, $to) {
    # a file of the old build may still be open for a moment (the watchers, tesseract, the virus scanner)
    for ($i = 0; $i -lt 60; $i++) {
        try { Move-Item -LiteralPath $from -Destination $to; return $true }
        catch { Start-Sleep -Milliseconds 500 }
    }
    Say "cannot move $from -> ${to}: $($_.Exception.Message)"
    return $false
}

Say "update: waiting for process $Wait"
try { Wait-Process -Id $Wait -Timeout 60 -ErrorAction SilentlyContinue } catch {}
# the bar's own helper processes (PoE-Bar.exe --watch ...) end with it; wait for all of them
$exe = Join-Path $Old "PoE-Bar.exe"
for ($i = 0; $i -lt 40; $i++) {
    $left = @(Get-Process -Name "PoE-Bar" -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe })
    if ($left.Count -eq 0) { break }
    Start-Sleep -Milliseconds 500
}

if (-not (Test-Path -LiteralPath (Join-Path $New "PoE-Bar.exe"))) { Say "no PoE-Bar.exe in $New, nothing changed"; exit 1 }
$backup = "$Old.old"
if (Test-Path -LiteralPath $backup) { Remove-Item -LiteralPath $backup -Recurse -Force -ErrorAction SilentlyContinue }

if (-not (Move-Retry $Old $backup)) { Say "the old build is still in use, nothing changed"; exit 1 }
if (-not (Move-Retry $New $Old)) {
    Say "the new build could not take its place, putting the old one back"
    Move-Retry $backup $Old | Out-Null
    if (-not $NoStart) { Start-Process -FilePath $exe -WorkingDirectory $Old }
    exit 1
}
if ($Zip -and (Test-Path -LiteralPath $Zip)) { Remove-Item -LiteralPath $Zip -Force -ErrorAction SilentlyContinue }
Say "updated: $Old (the previous build is in $backup)"
if (-not $NoStart) {
    $env:POEBAR_UPDATED = "1"
    Start-Process -FilePath $exe -WorkingDirectory $Old
}
exit 0
