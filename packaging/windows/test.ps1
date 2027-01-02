# Smoke test of the Windows build (run by .github/workflows/windows.yml after the build).
# 1. no game: tray icon, bar hidden, autostart on/off
# 2. a stand-in game window (PathOfExile_x64.exe in "Path of Exile 2"): detected, bar
#    shown as app bar on the game's screen, Client.txt found; screenshot
# 3. demo mode: screenshot of the bar
# 4. demo mode with steps: bar height up and down (the bar must stay on the screen's
#    bottom edge), then free placement with simulated drags (the window must follow)
# 7. the windows over the game: the stand-in shows drawn pictures (fake-screen.py) with goods and a
#    remnant's list. Real clicks and keys: tags let them through, the button does not take the keyboard
# 8. the same prices with the game's picture copied from the screen
# 9. the self-update's helper swaps an old and a new program folder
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
Check ($r.webp) "WebP pictures can be read (PoE 2 currency icons)"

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
Check ($r.prices -eq "ok" -and $r.remnants -eq "ok") "prices in the game possible ($($r.prices), $($r.remnants))"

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

# 7. windows over the game, on a screen of the usual size
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class Win {
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] static extern void mouse_event(uint f, int x, int y, uint d, UIntPtr e);
    public static void Click(int x, int y) { SetCursorPos(x, y); System.Threading.Thread.Sleep(150);
        mouse_event(2, 0, 0, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(60); mouse_event(4, 0, 0, 0, UIntPtr.Zero); }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Ansi)] struct Mode {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string name;
        public short spec, driver, size, extra; public int fields, x, y, orientation, fixedOutput;
        public short color, duplex, yres, tt, collate; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string form;
        public short logPixels; public int bits, width, height, flags, frequency, icm, icmIntent, media, dither, r1, r2, pw, ph; }
    [DllImport("user32.dll", CharSet = CharSet.Ansi)] static extern int EnumDisplaySettings(string d, int n, ref Mode m);
    [DllImport("user32.dll", CharSet = CharSet.Ansi)] static extern int ChangeDisplaySettings(ref Mode m, int f);
    public static int Size(int w, int h) { var m = new Mode(); m.size = (short)Marshal.SizeOf(typeof(Mode));
        EnumDisplaySettings(null, -1, ref m); m.width = w; m.height = h; m.fields = 0x180000; return ChangeDisplaySettings(ref m, 0); }
}
"@
$sized = [Win]::Size(1920, 1080)
Start-Sleep -Seconds 2
Check ($sized -eq 0) "screen set to 1920 x 1080 ($sized)"
$fake = Join-Path $root "build/windows/fake"
$show = Join-Path $out "show.txt"
$events = Join-Path $out "events.txt"
$log = Join-Path $env:LOCALAPPDATA "poe-bar/poe-bar.log"
function Show-Picture($name) { Set-Content -NoNewline -Encoding ascii $show (Join-Path $fake "$name.png") }
function Events { if (Test-Path $events) { @(Get-Content $events) } else { @() } }

function StartGame {
    Remove-Item $events -ErrorAction SilentlyContinue
    Show-Picture "items"
    $g = Start-Process "$game\PathOfExile_x64.exe" -ArgumentList "`"$show`"", "`"$events`"" -PassThru
    Start-Sleep -Seconds 3
    return $g
}
function StartBar([string]$steps, $seconds, $report) {
    $env:POEBAR_SELFTEST_STEPS = $steps
    $env:POEBAR_SELFTEST = "$seconds"
    $env:POEBAR_SELFTEST_OUT = $report
    Remove-Item $log -ErrorAction SilentlyContinue
    return Start-Process $exe -PassThru
}
# what the bar said after a step (it writes one line for each)
function Step($name) {
    for ($i = 0; $i -lt 200; $i++) {
        $l = @(Get-Content $log -Encoding utf8 -ErrorAction SilentlyContinue) | Where-Object { $_.StartsWith('poe-bar: step {"step": "' + $name + '"') } | Select-Object -Last 1
        if ($l) { return ($l -replace '^poe-bar: step ', '') | ConvertFrom-Json }
        Start-Sleep -Milliseconds 200
    }
    Write-Host "  (no step $name)"
    return $null
}
function Middle($rect) { return [int]($rect[0] + $rect[2] / 2), [int]($rect[1] + $rect[3] / 2) }
function Goods($s) { return (@($s.panels | ForEach-Object { $_.kind + ": " + (@($_.items | ForEach-Object { "$($_[1])x $($_[0])" }) -join ", ") } | Sort-Object) -join "; ") }
$allGoods = "inventory: 5x Test Orb 1, 40x Test Orb 6; stash: 3x Test Orb 0, 7x Test Orb 3, 12x Test Orb 9"
$title = "Path of Exile 2"

$g = StartGame
$steps = "look=1,look=2,look=3,look=4,look=off,look=on1,look=on2,look=r1,look=r2,look=r3,expedition=1,look=sheet,expedition=2,hide,look=timer,show," +
         "open=https://example.com/,look=b1,look=b2,look=b3,browser=1,browser=2,look=b4,look=end1,look=end2,look=end3"
$p = StartBar $steps 83 (Join-Path $out "7-over.json")
try {
    $s = Step "look=4"
    Shot "7-items"
    Check ((Goods $s) -eq $allGoods) "goods read from the game's window ($(Goods $s))"
    Check ($s.over.keyboard -eq $title) "the game has the keyboard ($($s.over.keyboard))"
    $tags = @($s.over.windows.PSObject.Properties | Where-Object { $_.Name -like "PoE Bar Prices*" -and $_.Value.shown })
    Check ($tags.Count -eq 2) "two windows with price tags ($($tags.Count))"
    Check ($s.over.windows.card.shown) "the card is shown ($($s.over.windows.card.rect -join ','))"
    Check ($s.over.windows.switch.shown) "the button is shown ($($s.over.windows.switch.rect -join ','))"
    # a click on a price tag belongs to the game
    $n = @(Events | Where-Object { $_ -like "click*" }).Count
    if ($tags.Count) { [Win]::Click($tags[0].Value.rect[0] + 12, $tags[0].Value.rect[1] + 40) }
    Start-Sleep -Milliseconds 300
    Check (@(Events | Where-Object { $_ -like "click*" }).Count -eq $n + 1) "a click on a tag reaches the game"
    # one on the button does not
    $x, $y = Middle $s.over.windows.switch.rect
    [Win]::Click($x, $y)
    $s = Step "look=off"
    Check (@(Events | Where-Object { $_ -like "click*" }).Count -eq $n + 1) "a click on the button does not"
    Check ($s.prices_on -eq $false -and @($s.panels).Count -eq 0) "the button stops the price check"
    Check ($s.over.keyboard -eq $title) "the game keeps the keyboard ($($s.over.keyboard))"
    Shot "7-off"
    $x, $y = Middle $s.over.windows.switch.rect
    [Win]::Click($x, $y)
    $s = Step "look=on2"
    Check ($s.prices_on -and (Goods $s) -eq $allGoods) "the button starts it again ($(Goods $s))"
    Show-Picture "remnant"
    $s = Step "look=r3"
    Shot "7-remnant"
    $want = (Get-Content (Join-Path $fake "expected.json") -Raw | ConvertFrom-Json).remnant
    Check (($s.remnant -join ",") -eq ($want -join ",")) "remnant's list read ($($s.remnant -join ','))"
    Check ($s.over.windows."PoE Bar Remnant".shown) "prices beside it ($($s.over.windows.'PoE Bar Remnant'.rect -join ','))"
    $s = Step "expedition=1"
    Shot "7-expedition"
    Check ($s.over.windows.sheet.shown) "Expedition list opened ($($s.over.windows.sheet.rect -join ','))"
    $s = Step "expedition=2"
    Check ($s.over.keyboard -eq $title) "closed, the keyboard is back with the game ($($s.over.keyboard))"
    $s = Step "hide"
    Shot "7-timer"
    $s = Step "look=timer"
    Check ($s.over.windows.timer.shown) "bar hidden: the map timer is shown ($($s.over.windows.timer.rect -join ','))"
    Check (($s.over.game -join ",") -eq "0,0,1920,944") "bar hidden: the game's window stays ($($s.over.game -join ','))"
    $s = Step "look=b2"
    Shot "7-browser"
    $s = Step "look=b3"
    Check (($s.over.browser.rect -join ",") -eq ($s.over.game -join ",")) "browser exactly over the game ($($s.over.browser.rect -join ','))"
    Check (-not @($s.over.windows.PSObject.Properties | Where-Object { $_.Value.shown -and $_.Name -ne "sheet" })) "no prices over the browser"
    $s = Step "browser=1"
    Check ($s.over.browser.minimized -and $s.over.keyboard -eq $title) "browser put away, back to the game ($($s.over.keyboard))"
    $s = Step "look=b4"
    Check (-not $s.over.browser.minimized -and $s.over.browser.keyboard) "browser back in front"
    $g.Kill()
    $s = Step "look=end3"
    Check ($s.over.browser.windows -eq 0) "game closed: its browser is closed too ($($s.over.browser.windows))"
} finally {
    if (-not $g.HasExited) { $g.Kill() }
    if (-not $p.WaitForExit(60000)) { $p.Kill() }
    Copy-Item (Join-Path $env:LOCALAPPDATA "poe-bar/*.log") $out -ErrorAction SilentlyContinue
    Copy-Item $log (Join-Path $out "7-over.log") -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 2
$left = @(Get-Process PoE-Bar -ErrorAction SilentlyContinue)
Check ($left.Count -eq 0) "the watchers ended with the bar ($($left.Count) left)"

# 8. the picture from the screen: the bar's own windows must not be in it
$env:POEBAR_GRAB = "screen"
$g = StartGame
$p = StartBar "look=1,look=2,look=3,look=4,look=5,look=6" 22 (Join-Path $out "8-screen.json")
try {
    $s = Step "look=5"
    Shot "8-screen"
    Check ((Goods $s) -eq $allGoods) "goods read from the screen ($(Goods $s))"
    $s = Step "look=6"
    Check ((Goods $s) -eq $allGoods) "and again with the tags on them ($(Goods $s))"
    $seen = @($s.over.windows.PSObject.Properties | Where-Object { $_.Value.shown -and -not $_.Value.secret } | ForEach-Object { $_.Name })
    Check ($seen.Count -eq 0) "the bar's windows are left out of screen copies ($($seen -join ', '))"
} finally {
    $g.Kill()
    if (-not $p.WaitForExit(40000)) { $p.Kill() }
    Copy-Item $log (Join-Path $out "8-screen.log") -ErrorAction SilentlyContinue
}
Remove-Item Env:POEBAR_GRAB, Env:POEBAR_SELFTEST_STEPS

# 9. the self-update's helper swaps the folders (without starting anything): update.ps1 from the build
Write-Host "9. update helper"
$u = Join-Path $out "update"
Remove-Item -Recurse -Force $u -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force (Join-Path $u "PoE-Bar"), (Join-Path $u "PoE-Bar.new") | Out-Null
Set-Content (Join-Path $u "PoE-Bar/PoE-Bar.exe") "old"
Set-Content (Join-Path $u "PoE-Bar.new/PoE-Bar.exe") "new"
$helper = @(Get-ChildItem (Split-Path $exe) -Recurse -Filter update.ps1)[0].FullName
Check ($null -ne $helper) "update.ps1 is in the build"
$sleeper = Start-Process -PassThru -WindowStyle Hidden powershell "-NoProfile -Command Start-Sleep -Seconds 2"
& powershell -NoProfile -ExecutionPolicy Bypass -File $helper -Wait $sleeper.Id -Old (Join-Path $u "PoE-Bar") `
    -New (Join-Path $u "PoE-Bar.new") -Log (Join-Path $u "update.log") -NoStart
Check ($LASTEXITCODE -eq 0) "the helper ended well"
Check ((Get-Content (Join-Path $u "PoE-Bar/PoE-Bar.exe")) -eq "new") "the new build is in the program folder"
Check ((Get-Content (Join-Path $u "PoE-Bar.old/PoE-Bar.exe")) -eq "old") "the old build is kept as PoE-Bar.old"
Check (-not (Test-Path (Join-Path $u "PoE-Bar.new"))) "nothing is left of the unpacked folder"
Check ((Get-Content (Join-Path (Split-Path $exe) "_internal/poe_bar/version.txt") -ErrorAction SilentlyContinue) -ne $null) "the build knows its version"

if ($fail.Count) { throw "failed: $($fail -join '; ')" }
