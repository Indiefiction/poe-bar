# Smoke test of the Windows build (run by .github/workflows/windows.yml after the build).
# 1. no game: tray icon, bar hidden, autostart on/off
# 2. a stand-in game window (PathOfExile_x64.exe in "Path of Exile 2"): detected, bar
#    shown as app bar on the game's screen, Client.txt found; screenshot
# 3. demo mode: screenshot of the bar
# 4. demo mode with steps: bar height up and down (the bar must stay on the screen's
#    bottom edge), then free placement with simulated drags (the window must follow)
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
Check (($r.layers.chart -contains "rates") -and -not ($r.layers.market -contains "rates")) "price cards only in the chart layer ($($r.layers.chart -join ','))"
Check (($r.layers.market -contains "go_chart") -and ($r.layers.market -contains "link:trade")) "main layer: links and buttons ($($r.layers.market -join ','))"

# 4. height changes and drags
$env:POEBAR_SELFTEST_STEPS = "height=220,height=136,height=200,height=136,free,drag=WEST:100:0,drag=EAST:-120:0,drag=NORTH:0:-40,drag=MOVE:-50:-100,bottom"
$r = RunBar "4-steps" 34 @("--demo", "poe2") 31
Remove-Item Env:POEBAR_SELFTEST_STEPS
Check ($r.steps.Count -eq 10) "all steps ran ($($r.steps.Count) of 10)"
foreach ($s in $r.steps) {
    $x, $y, $w, $h = $s.rect
    $sl, $st, $sr, $sb = $s.screen
    if ($s.step -like "height=*" -or $s.step -eq "bottom") {
        Check ($y + $h -eq $sb -and $h -eq $s.bar_height_px) "$($s.step): bar on the bottom edge ($($s.rect -join ',') on $($s.screen -join ','))"
        Check ($h -ge 100 -and $h -le 400) "$($s.step): bar height plausible ($h)"
        Check ($x -ge $sl -and $x + $w -le $sr) "$($s.step): bar within the screen's width ($x..$($x + $w) in $sl..$sr)"
    }
    if ($s.step -like "drag=*") {
        $edge, $dx, $dy = ($s.step -replace '^drag=', '').Split(":")
        $bx, $by, $bw, $bh = $s.before
        $dx = [int]$dx; $dy = [int]$dy
        $ex, $ey, $ew, $eh = $bx, $by, $bw, $bh
        if ($edge -eq "MOVE") { $ex = $bx + $dx; $ey = $by + $dy }
        if ($edge -like "*EAST*") { $ew = $bw + $dx }
        if ($edge -like "*WEST*") { $ew = $bw - $dx; $ex = $bx + $dx }
        if ($edge -like "*SOUTH*") { $eh = $bh + $dy }
        if ($edge -like "*NORTH*") { $eh = $bh - $dy; $ey = $by + $dy }
        $ok = ([math]::Abs($x - $ex) -le 2) -and ([math]::Abs($y - $ey) -le 2) -and ([math]::Abs($w - $ew) -le 2) -and ([math]::Abs($h - $eh) -le 2)
        Check $ok "$($s.step): window $($s.rect -join ',') (expected $ex,$ey,$ew,$eh)"
    }
}

# 5. edit mode on the bar: start it, move a part into the chart layer, undo, hide a part, finish
$env:POEBAR_SELFTEST_STEPS = "edit,editmove=run:chart:1,editundo,edithide=link:trade,editmove=settings:guide:0,editdone"
$r = RunBar "5-edit" 20 @("--demo", "poe2") 10
Remove-Item Env:POEBAR_SELFTEST_STEPS
Check ($r.steps.Count -eq 6) "edit steps ran ($($r.steps.Count) of 6)"
Check ($r.steps[0].editing) "edit mode started"
Check ($r.steps[1].ok -and ($r.steps[1].layers.chart -contains "run") -and -not ($r.steps[1].layers.market -contains "run")) "part moved into the chart layer ($($r.steps[1].layers.chart -join ','))"
Check ($r.steps[2].undone -and ($r.steps[2].layers.market -contains "run")) "undo brought it back ($($r.steps[2].layers.market -join ','))"
Check ($r.steps[3].ok -and -not ($r.steps[3].layers.market -contains "link:trade")) "one link hidden ($($r.steps[3].layers.market -join ','))"
Check ($r.steps[4].ok -and ($r.steps[4].layers.guide[0] -eq "settings") -and -not ($r.steps[4].layers.market -contains "settings")) "one button moved into the guide layer ($($r.steps[4].layers.guide -join ','))"
Check (-not $r.steps[5].editing) "edit mode finished"

# 6. Twitch chat without network: add the part to the bar, three messages into it, one deleted
$env:POEBAR_SELFTEST_STEPS = "twitchadd,twitchfake"
$r = RunBar "6-twitch" 14 @("--demo", "poe2") 0
Remove-Item Env:POEBAR_SELFTEST_STEPS
Check ($r.steps.Count -eq 2) "twitch steps ran ($($r.steps.Count) of 2)"
Check ($r.steps[0].layers.market -contains "twitch") "chat added to the main layer ($($r.steps[0].layers.market -join ','))"
Check ($r.steps[1].chat_messages -eq 2) "chat shows 2 messages after one was deleted ($($r.steps[1].chat_messages))"

if ($fail.Count) { throw "failed: $($fail -join '; ')" }
