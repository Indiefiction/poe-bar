# Changelog

## 0.2.0 – 2026-11-29
- Own repository; code split into small modules
- Window layout built in: the KWin script is loaded over D-Bus at start and unloaded on exit, nothing is installed
- Always on the main display (KDE priority 1); windows are placed again when the resolution or monitor changes
- Five layouts from 1366 px to ultrawide and 4K; automatic or fixed bar height
- Settings window (gear button or `--settings`): bar height with live resizing of the game window, monitor, animations, browser
- poe.ninja: one request per refresh instead of eleven, history on demand, no requests while no game runs
- Command line: `--demo`, `--size`, `--layout`, `--config`, `--quit-after`, `--settings`

## 0.1.0 – 2026-11-29
- First version as a single file: links, regex clipboard, rates with history, overlay browser
- Salon gallery design with statues, marble and frieze; short, event-driven animations
- Bar and overlay disappear within half a second after the game closes
