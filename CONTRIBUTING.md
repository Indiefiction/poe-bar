# Contributing

Thanks for your interest! A few rules keep the project easy to review:

1. **Readable code:** Python and JavaScript only; nothing compiled or minified, no scripts loaded at runtime.
2. **Transparency:** if you add a new file, network, process or D-Bus access, update [SECURITY.md](SECURITY.md) in the same pull request.
3. **Light on resources:** no continuous redraw loops; animations only as short events. For visual changes, please state the CPU load before and after.
4. **GGG's rules:** no access to game memory, no input to the game, no automation.
5. **Testing without the game:** `./poe-bar --demo poe2 --size 1920x1080 --quit-after 30` shows the bar on a simulated screen.

New desktop backends go into `src/poe_bar/layout/`. Each backend documents in its docstring exactly what it sends to the compositor.
