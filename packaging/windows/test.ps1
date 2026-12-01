# Smoke test of the Windows build (run by .github/workflows/windows.yml after the build).
# 1. no game: tray icon, bar hidden, autostart on/off
# 2. a stand-in game window (PathOfExile_x64.exe in "Path of Exile 2"): detected, bar
#    shown as app bar on the game's screen, Client.txt found; screenshot
# 3. demo mode: screenshot of the bar
$ErrorActionPreference = "Stop"
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$exe = Join-Path $root "dist/PoE-Bar/PoE-Bar.exe"
$out = Join-Path $root "build/windows/test"
New-Item -ItemType Directory -Force $out | Out-Null
Add-Type -AssemblyName System.Windows.Forms, System.Drawing

function Shot($name) {
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
    $bmp.Save((Join-Path $out "$name.png"))
    $g.Dispose(); $bmp.Dispose()
}

function RunBar($name, $seconds, [string[]]$barArgs = @(), $shotAfter = 0) {
    $report = Join-Path $out "$name.json"
    Remove-Item $report -ErrorAction SilentlyContinue
    $env:POEBAR_SELFTEST = "$seconds"
    $env:POEBAR_SELFTEST_OUT = $report
    $p = if ($barArgs.Count) { Start-Process $exe -ArgumentList $barArgs -PassThru } else { Start-Process $exe -PassThru }
    if ($shotAfter) { Start-Sleep -Seconds $shotAfter; Shot $name }
    if (-not $p.WaitForExit(($seconds + 30) * 1000)) { $p.Kill(); throw "${name}: the bar did not quit" }
    Copy-Item (Join-Path $env:LOCALAPPDATA "poe-bar/poe-bar.log") (Join-Path $out "$name.log") -ErrorAction SilentlyContinue
    if (-not (Test-Path $report)) { throw "${name}: no self-test report (exit code $($p.ExitCode))" }
    $line = (Get-Content $report -Raw).Trim()
    Write-Host "$name -> $line"
    return ($line -replace '^SELFTEST ', '') | ConvertFrom-Json
}

$fail = @()
function Check($cond, $what) { if ($cond) { Write-Host "  ok    $what" } else { Write-Host "  FAIL  $what"; $script:fail += $what } }

# 1. no game
$env:POEBAR_SELFTEST_AUTOSTART = "1"
$r = RunBar "1-idle" 8
Remove-Item Env:POEBAR_SELFTEST_AUTOSTART
Check ($r.edition -eq "windows") "edition is windows"
Check ($r.tray) "tray icon registered"
Check (-not $r.bar_visible) "bar hidden without a game"
Check ($r.autostart.enabled -and -not $r.autostart.after_disable -and -not $r.autostart.enable_error) "autostart on and off"
Check ($r.fonts_registered) "bundled fonts registered ($($r.fonts_registered))"

# 2. stand-in game
$game = "C:\fake\Path of Exile 2"
New-Item -ItemType Directory -Force "$game\logs" | Out-Null
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /target:winexe "/out:$game\PathOfExile_x64.exe" "$PSScriptRoot\fake-game.cs"
$now = Get-Date -Format "yyyy/MM/dd HH:mm:ss"
@(
    "$now 1 abc [INFO Client 1] ***** LOG FILE OPENING *****",
    "$now 2 abc [DEBUG Client 1] Generating level 1 area `"G1_1`" with seed 1",
    "$now 3 abc [INFO Client 1] : You have entered The Riverbank."
) | Set-Content -Encoding utf8 "$game\logs\Client.txt"
$g = Start-Process "$game\PathOfExile_x64.exe" -PassThru
Start-Sleep -Seconds 3
$r = RunBar "2-game" 16 @() 12
$g.Kill()
Check ($r.detected -eq "poe2") "game detected as PoE 2"
Check ($r.bar_visible) "bar shown while the game runs"
Check ($r.dock_mode -eq "appbar" -and $r.appbar) "docked as app bar ($($r.appbar -join ','))"
Check ($r.log -like "*Path of Exile 2*Client.txt") "Client.txt found ($($r.log))"
Check ($r.game_output) "game screen found ($($r.game_output))"

# 3. demo
$r = RunBar "3-demo" 14 @("--demo", "poe1") 10
Check ($r.bar_visible -and $r.detected -eq "poe1") "demo bar shown"

if ($fail.Count) { throw "failed: $($fail -join '; ')" }
