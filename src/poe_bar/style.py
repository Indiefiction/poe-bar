"""GTK CSS of the bar. @BG@ and @PLAQUE@ are replaced by the generated marble textures."""

CSS = """
/* ---------- shared layout ---------- */
.poebar label { font-family: "Noto Serif", serif; }
.link { border-radius: 3px; font-family: "Noto Serif Display", "Noto Serif", serif; font-variant-caps: small-caps;
        font-size: 17px; font-weight: 600; letter-spacing: 1px; padding: 2px 8px; min-height: 0; }
.rate { border-radius: 3px; padding: 1px 8px; min-height: 0; }
.tile { padding: 0; }
.rate-title { font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 14px;
              font-variant-caps: small-caps; letter-spacing: 0.6px; line-height: 0.85; }
.rate-value { font-size: 17px; font-weight: 700; line-height: 0.85; }
.up { color: #5fbf5f; font-size: 14px; font-weight: 700; }
.down { color: #d65a4a; font-size: 14px; font-weight: 700; }
.flat { font-size: 14px; }
.range { border-radius: 2px; font-family: "Noto Serif Display", "Noto Serif", "Segoe UI Symbol", serif; font-size: 12px;
         font-variant-caps: small-caps; letter-spacing: 0.5px; padding: 0 8px; min-height: 0; min-width: 0; }
.status { font-size: 14px; font-style: italic; }
.regex { border-radius: 3px; font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 16px;
         font-weight: 600; letter-spacing: 0.5px; padding: 1px 6px; min-height: 0; min-width: 0; }
.regex-empty { font-size: 15px; font-style: italic; }
.warn { color: #e0a06a; }

/* site icons in the link buttons: a little muted at rest, full colour on hover */
.site-icon { -gtk-icon-size: 18px; filter: grayscale(0.35) brightness(0.92);
             transition: filter 240ms ease-out; }
.link:hover .site-icon, .range:hover .site-icon { filter: none; }
.range .site-icon { -gtk-icon-size: 13px; }
.compact .link .site-icon, .short .link .site-icon { -gtk-icon-size: 16px; }
.large .link .site-icon { -gtk-icon-size: 20px; }

/* button labels must not take the system theme colour, nor its underline for ".link" */
.link label, .regex label, .range label { color: inherit; }
.link, .link label { text-decoration-line: none; }

/* ---------- Salon gallery: dark marble, silver mouldings, engraved serif ---------- */
window.poebar, window.poebar.background { background-color: #0b0c0e; }
.barroot { background-color: #0f1013;
    background-image: linear-gradient(to bottom, rgba(74,78,86,0.50) 0%, rgba(24,26,30,0.40) 14%,
                                      rgba(8,9,11,0.45) 60%, rgba(3,3,5,0.86) 100%), url("@BG@");
    background-size: auto, 640px 160px;
    border-top: 1px solid #c6cbd2;
    box-shadow: inset 0 1px 0 #63676f, inset 0 2px 0 #17181b,
                inset 0 -5px 0 #08090b, inset 0 -6px 0 #575b62, inset 0 -7px 0 #1a1b1f; }

/* link plaques: carved dark marble, bevelled silver frame, engraved small caps */
.link { color: #e6e8ec; background-color: #26282c;
    background-image: radial-gradient(ellipse at top, rgba(236,240,247,0) 0%, rgba(236,240,247,0) 100%),
        linear-gradient(to bottom, rgba(255,255,255,0.12) 0%, rgba(255,255,255,0.03) 20%,
                        rgba(0,0,0,0.06) 55%, rgba(0,0,0,0.46) 100%),
        url("@PLAQUE@");
    background-size: auto, auto, 480px 120px;
    border: 1px solid #555a62; border-top-color: #b3b9c1; border-left-color: #868c95; border-bottom-color: #1f2124;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.16), inset 0 0 0 2px rgba(0,0,0,0.22),
                inset 0 -2px 0 rgba(0,0,0,0), 0 0 0 rgba(210,216,226,0), 0 2px 4px rgba(0,0,0,0.70);
    transition: background-image 240ms ease-out, border-color 240ms ease-out, box-shadow 240ms ease-out; }
.link label { color: #e6e8ec; text-shadow: 0 1px 1px rgba(0,0,0,0.95), 0 -1px 0 rgba(255,255,255,0.08); }
.link:hover { border-color: #cfd4db; border-top-color: #f3f5f8;
    background-image: radial-gradient(ellipse at top, rgba(236,240,247,0.30) 0%, rgba(236,240,247,0.07) 55%,
                                      rgba(236,240,247,0) 85%),
        linear-gradient(to bottom, rgba(255,255,255,0.12) 0%, rgba(255,255,255,0.03) 20%,
                        rgba(0,0,0,0.06) 55%, rgba(0,0,0,0.46) 100%),
        url("@PLAQUE@");
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.24), inset 0 0 0 2px rgba(0,0,0,0.18),
                inset 0 -2px 0 rgba(214,219,226,0.65), 0 0 12px rgba(210,216,226,0.28), 0 2px 4px rgba(0,0,0,0.70); }
.theme-poe1 .link:hover { box-shadow: inset 0 1px 0 rgba(255,255,255,0.24), inset 0 0 0 2px rgba(0,0,0,0.18),
                inset 0 -2px 0 rgba(255,179,102,0.75), 0 0 12px rgba(210,216,226,0.28), 0 2px 4px rgba(0,0,0,0.70); }
.theme-poe2 .link:hover { box-shadow: inset 0 1px 0 rgba(255,255,255,0.24), inset 0 0 0 2px rgba(0,0,0,0.18),
                inset 0 -2px 0 rgba(179,219,245,0.80), 0 0 12px rgba(210,216,226,0.28), 0 2px 4px rgba(0,0,0,0.70); }
.link:hover label { color: #ffffff; }
.link.off label, .calm .link.off label { color: #70757d; }  /* a switch that is off */
.link:active { border-top-color: #3a3d43;
    background-image: radial-gradient(ellipse at top, rgba(236,240,247,0) 0%, rgba(236,240,247,0) 100%),
        linear-gradient(to bottom, rgba(0,0,0,0.50) 0%, rgba(0,0,0,0.18) 60%, rgba(255,255,255,0.04) 100%),
        url("@PLAQUE@"); }
/* every plaque shows a different part of the marble */
.v0 { background-position: 0 0, 0 0, 0 0; }
.v1 { background-position: 0 0, 0 0, -137px -41px; }
.v2 { background-position: 0 0, 0 0, -262px -17px; }
.v3 { background-position: 0 0, 0 0, -71px -78px; }

/* price cards: darker marble tablets, the selected one framed in silver with an accent edge */
.rate { background-color: #1b1c20;
    background-image: linear-gradient(to bottom, rgba(255,255,255,0.06) 0%, rgba(0,0,0,0.30) 40%,
                                      rgba(0,0,0,0.62) 100%), url("@PLAQUE@");
    background-size: auto, 480px 120px; background-position: 0 0, -211px -63px;
    border: 1px solid #3b3e44; border-top-color: #686d75;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.07), inset 0 0 0 rgba(0,0,0,0),
                0 0 0 rgba(0,0,0,0), 0 1px 3px rgba(0,0,0,0.65);
    transition: border-color 200ms ease-out, box-shadow 200ms ease-out; }
.rate:hover { border-color: #80868f; }
.rate.selected { border-color: #d5d9df; border-top-color: #f2f4f7;
    background-image: linear-gradient(to bottom, rgba(255,255,255,0.12) 0%, rgba(0,0,0,0.18) 40%,
                                      rgba(0,0,0,0.52) 100%), url("@PLAQUE@");
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.14), inset 3px 0 0 rgba(213,217,223,0.85),
                0 0 9px rgba(213,217,223,0.30), 0 1px 3px rgba(0,0,0,0.65); }
.theme-poe1 .rate.selected { box-shadow: inset 0 1px 0 rgba(255,255,255,0.14), inset 3px 0 0 rgba(255,179,102,0.85),
                0 0 9px rgba(213,217,223,0.30), 0 1px 3px rgba(0,0,0,0.65); }
.theme-poe2 .rate.selected { box-shadow: inset 0 1px 0 rgba(255,255,255,0.14), inset 3px 0 0 rgba(179,219,245,0.90),
                0 0 9px rgba(213,217,223,0.30), 0 1px 3px rgba(0,0,0,0.65); }
.rate-title { color: #8e939a; }
/* a line of the card "worth holding" */
.hold { padding: 0 3px; min-height: 0; background: none; border: none; box-shadow: none; border-radius: 3px; }
.hold:hover { background-color: rgba(255,255,255,0.08); }
.hold .rate-title { color: #d5d9df; }
/* tiles with a price curve: no marble, its veins would look like more curves */
.tile { background-image: linear-gradient(to bottom, #1d1f23, #131417); }
.tile .rate-title { color: #c3c7cd; text-shadow: 0 1px 2px #000000, 0 0 3px #000000; }
.tile .rate-value, .tile .up { text-shadow: 0 1px 2px #000000, 0 0 3px #000000; }
.rate-value { color: #e8ebef; text-shadow: 0 1px 1px rgba(0,0,0,0.9); }
.flat, .status { color: #6c7178; }
.status.warn { color: #e0a06a; font-style: normal; }

/* small engraved buttons */
.range { color: #aeb3ba; border: 1px solid #3f4248; border-top-color: #62676f;
    background-image: linear-gradient(to bottom, #2c2f34, #1a1b1f 55%, #121316);
    transition: color 160ms ease-out, border-color 160ms ease-out; }
.range:hover { color: #e6e8ec; border-color: #8a9098; }
.range:checked { color: #ffffff; border-color: #d5d9df;
    background-image: linear-gradient(to bottom, #4e525a, #363940 55%, #24262a); }

/* regex plaques: the same marble with a faint cool tint */
.regex { background-color: #1c1e24;
    background-image: linear-gradient(to bottom, rgba(150,165,200,0.10) 0%, rgba(0,0,0,0.25) 50%,
                                      rgba(0,0,0,0.55) 100%), url("@PLAQUE@");
    background-size: auto, 480px 120px; background-position: 0 0, -95px -22px;
    border: 1px solid #474d59; border-top-color: #727a8a;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.08), 0 0 0 rgba(167,177,200,0), 0 1px 3px rgba(0,0,0,0.60);
    transition: border-color 200ms ease-out, box-shadow 200ms ease-out; }
.regex label { color: #c4cbe0; text-shadow: 0 1px 1px rgba(0,0,0,0.9); }
.regex:hover { border-color: #a7b1c8;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.12), 0 0 7px rgba(167,177,200,0.32), 0 1px 3px rgba(0,0,0,0.60); }
.regex:hover label { color: #edf1fb; }
.regex.copied { border-color: #e6e9ee; }
.regex.copied label { color: #ffffff; }
.regex-empty { color: #6c7178; }

/* run panel (area, run timer, deaths): a marble tablet like the price cards */
.runcard { border-radius: 3px; padding: 3px 9px 4px 9px; background-color: #1b1c20;
    background-image: linear-gradient(to bottom, rgba(255,255,255,0.06) 0%, rgba(0,0,0,0.30) 40%,
                                      rgba(0,0,0,0.62) 100%), url("@PLAQUE@");
    background-size: auto, 480px 120px; background-position: 0 0, -330px -52px;
    border: 1px solid #3b3e44; border-top-color: #686d75;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.07), 0 1px 3px rgba(0,0,0,0.65); }
.theme-poe1 .runcard { box-shadow: inset 0 1px 0 rgba(255,255,255,0.07), inset 0 -2px 0 rgba(255,179,102,0.45),
                       0 1px 3px rgba(0,0,0,0.65); }
.theme-poe2 .runcard { box-shadow: inset 0 1px 0 rgba(255,255,255,0.07), inset 0 -2px 0 rgba(179,219,245,0.50),
                       0 1px 3px rgba(0,0,0,0.65); }
.run-zone { font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 17px; font-variant-caps: small-caps;
            letter-spacing: 0.6px; color: #c9ced5; }
.run-level { font-size: 14px; color: #8e939a; }
.runcard .run-zone, .runcard .run-level, .runcard .g-head, .runcard .status { line-height: 0.85; }
.run-level.xp-ok { color: #5fbf5f; }
.run-level.xp-off { color: #e0a06a; }
.run-time { font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 27px; font-weight: 600;
            font-feature-settings: "tnum", "lnum"; color: #e8ebef; text-shadow: 0 1px 1px rgba(0,0,0,0.9); }
.run-time.paused { color: #70757c; }
.run-deaths { font-size: 16px; font-weight: 700; color: #6c7178; }
.run-deaths.dead { color: #d65a4a; }
/* the map timer beside the game's clock while the bar is hidden: a small marble plaque, carved
   and framed in silver like the link plaques, with the game's colour as a fine lower edge */
window.minitimer, window.minitimer.background { background-color: transparent; box-shadow: none; }
.timerplaque { border-radius: 4px; padding: 3px 13px 5px 13px; background-color: #26282c;
    background-image: linear-gradient(to bottom, rgba(255,255,255,0.13) 0%, rgba(255,255,255,0.02) 24%,
                                      rgba(0,0,0,0.08) 58%, rgba(0,0,0,0.38) 100%), url("@PLAQUE@");
    background-size: auto, 480px 120px; background-position: 0 0, -330px -52px;
    border: 1px solid #555a62; border-top-color: #b3b9c1; border-left-color: #868c95; border-bottom-color: #1f2124;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.18), inset 0 0 0 2px rgba(0,0,0,0.24); }
.theme-poe1 .timerplaque { box-shadow: inset 0 1px 0 rgba(255,255,255,0.18), inset 0 -2px 0 rgba(255,179,102,0.65),
                                       inset 0 0 0 2px rgba(0,0,0,0.24); }
.theme-poe2 .timerplaque { box-shadow: inset 0 1px 0 rgba(255,255,255,0.18), inset 0 -2px 0 rgba(179,219,245,0.65),
                                       inset 0 0 0 2px rgba(0,0,0,0.24); }
.timerplaque .run-time { font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 26px; line-height: 1; letter-spacing: 0.5px; margin: -3px 0;
    text-shadow: 0 1px 1px rgba(0,0,0,0.95), 0 2px 4px rgba(0,0,0,0.70), 0 -1px 0 rgba(255,255,255,0.08); }
.timerplaque .run-time.paused { color: #8b9097; }
.timerplaque separator { min-width: 1px; margin: 5px 0; background-color: rgba(179,185,193,0.38); }
/* the font with the skull has tall lines: they must not make the plaque higher */
.timerplaque .run-deaths { font-size: 18px; margin-top: -12px; margin-bottom: -16px; text-shadow: 0 1px 1px rgba(0,0,0,0.95); }

/* guide layer: columns of engraved text on the marble, headers in small caps */
.gcol { padding: 0 2px; }
.g-head { font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 15px; font-variant-caps: small-caps;
          letter-spacing: 0.8px; color: #8e939a; }
.theme-poe1 .g-head { color: #c79a6e; }
.theme-poe2 .g-head { color: #93b9d2; }
.g-step, .g-optional, .g-info, .g-fact { font-size: 17px; color: #d4d8de; }
.g-optional { color: #a9aeb5; }
.g-info { color: #c9a9a2; font-style: italic; }
.g-hint { font-size: 15px; font-style: italic; color: #8e939a; }
/* PoE 2 checklist: the zone's visual cue (how to find the way), above the steps */
.g-cue { font-size: 16px; color: #c3d3dd; padding: 1px 0 3px 0; }
.g-dim .g-cue { color: #7f8a92; }
.g-dim .g-step, .g-dim .g-optional, .g-dim .g-info { color: #8e939a; }
.g-dim .g-hint { color: #70757c; }

/* chart layer: the list of currencies */
.crow { padding: 1px 8px; }
.crow-name { font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 15px; font-variant-caps: small-caps;
             letter-spacing: 0.5px; color: #c9ced5; }
.crow-value { font-size: 15px; font-weight: 700; color: #e8ebef; }
.short .crow-name, .short .crow-value { font-size: 12px; }
.large .crow-name, .large .crow-value { font-size: 17px; }

/* the search in the layer Top 30: an engraved field and small tags below it */
.find-entry { min-height: 26px; padding: 0 6px; border-radius: 3px; color: #e8ebef; caret-color: #e8ebef;
    font-family: "Noto Serif", serif; font-size: 14px;
    background-color: #121316; background-image: linear-gradient(to bottom, #0d0e10, #17181c);
    border: 1px solid #3f4248; border-top-color: #2a2c31; border-bottom-color: #62676f;
    box-shadow: inset 0 1px 2px rgba(0,0,0,0.7); transition: border-color 160ms ease-out; }
.find-entry:focus-within { border-color: #8a9098; border-bottom-color: #d5d9df; outline: none; }
.find-entry text placeholder { color: #6c7178; font-style: italic; }
.find-entry image { color: #8e939a; -gtk-icon-size: 14px; }
.find-drop > button { min-height: 26px; padding: 0 6px; border-radius: 3px; color: #c3c7cd;
    font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 13px; font-variant-caps: small-caps;
    background-image: linear-gradient(to bottom, #2c2f34, #1a1b1f 55%, #121316);
    border: 1px solid #3f4248; border-top-color: #62676f; }
.find-drop > button:hover { color: #e6e8ec; border-color: #8a9098; }
.find-more { font-size: 12px; min-height: 24px; }
window.market-window { background-color: #0b0c0e; }
.market-window .barroot { background-position: 0 0, 0 0, 0 0; }
.market-facts { font-size: 14px; color: #c3c7cd; }
.find-drop popover contents { background-color: #15161a; border: 1px solid #3f4248; }
.find-drop popover label { font-family: "Noto Serif", serif; font-size: 13px; color: #d5d9df; }
.find-tag { font-size: 10px; padding: 0 4px; min-height: 17px; letter-spacing: 0.3px; }
.theme-poe2 .find-tag:checked { border-color: rgba(179,219,245,0.90); box-shadow: 0 0 6px rgba(179,219,245,0.25); }
.theme-poe1 .find-tag:checked { border-color: rgba(255,179,102,0.85); box-shadow: 0 0 6px rgba(255,179,102,0.25); }

/* links as small tiles: the site's icon alone, its name in the tooltip */
.link.link-tile { padding: 0; min-width: 0; min-height: 0; letter-spacing: 0; }
.link-tile .site-icon { -gtk-icon-size: 22px; }
.link-tile label { font-size: 13px; }
.compact .link-tile .site-icon, .short .link-tile .site-icon { -gtk-icon-size: 18px; }
.large .link-tile .site-icon { -gtk-icon-size: 26px; }
/* what the market's tiles show: currencies, what rose in 1 / 3 / 7 / 10 days, worth holding */
.mode { font-size: 11px; padding: 0 4px; }
/* the tool plaques (browser, trade tool, Expedition, prices): smaller type than the plaques of old */
.link.tool { font-size: 14px; letter-spacing: 0.5px; padding: 2px 4px; }
.compact .link.tool { font-size: 13px; }
.theme-poe2 .mode:checked { border-color: rgba(179,219,245,0.90); }
.theme-poe1 .mode:checked { border-color: rgba(255,179,102,0.85); }

/* compact layout for narrower screens (below 2300 px) */
.compact .link { font-size: 15px; letter-spacing: 0.5px; padding: 2px 5px; }
.compact .regex { font-size: 15px; }
.compact .range { padding: 0 5px; }
.compact .run-zone { font-size: 15px; }
.compact .run-time { font-size: 22px; }
.compact .runcard { padding: 2px 6px 3px 6px; }

/* bars lower than 160 px keep the smaller type, so three rows of rates still fit */
.short .rate-title, .short .up, .short .down, .short .flat, .short .status, .short .run-level { font-size: 11px; }
.short .rate-value, .short .run-zone, .short .run-deaths { font-size: 14px; }
.short .g-head, .short .g-hint, .short .g-cue, .short .regex-empty { font-size: 12px; }
.short .g-step, .short .g-optional, .short .g-info, .short .g-fact, .short .regex { font-size: 13px; }
.short.compact .run-zone, .short.compact .regex { font-size: 12px; }

/* font size "large" (settings / tray menu): needs a bar of at least 170 px (measured: 167) */
.large .rate-title, .large .up, .large .down, .large .flat, .large .status, .large .run-level,
.large .g-hint, .large .g-cue { font-size: 15px; }
.large .regex-empty, .large .g-head { font-size: 16px; }
.large .regex, .large .run-deaths { font-size: 17px; }
.large .rate-value, .large .run-zone, .large .g-step, .large .g-optional, .large .g-info,
.large .g-fact { font-size: 19px; }
.large.compact .run-zone, .large.compact .regex { font-size: 16px; }

/* ---------- Calm theme (setting "theme": "calm"): less visual clutter ----------
   No statues, frieze or pilasters (app.apply_theme), no marble, gradients, shadows or glow:
   flat dark surfaces with thin borders, plain sans type, the game's colour only as a fine
   accent on hover and on the selected card. Comes last, so it wins over the rules above;
   type sizes (compact / short / large) stay as they are. */
.calm .barroot { background-color: #111215; background-image: none;
    border-top: 1px solid #2a2c31; box-shadow: none; }
.calm .link, .calm .rate, .calm .regex, .calm .runcard, .calm .range {
    background-image: none; box-shadow: none; text-shadow: none; transition: border-color 120ms ease-out; }
.calm .link { background-color: #1a1c20; border: 1px solid #2a2d33; border-radius: 4px; }
.calm .link label, .calm .regex label, .calm .rate-value, .calm .run-time { text-shadow: none; }
.calm .link label { color: #d4d7dc; }
.calm .link:hover { background-color: #202328; border-color: #454a52; box-shadow: none; }
.calm.theme-poe1 .link:hover { border-bottom-color: rgba(255,179,102,0.85); box-shadow: none; }
.calm.theme-poe2 .link:hover { border-bottom-color: rgba(179,219,245,0.90); box-shadow: none; }
.calm .link:hover label { color: #ffffff; }
.calm .link:active { background-color: #15171a; background-image: none; }
.calm .link, .calm .run-zone, .calm .g-head, .calm .rate-title, .calm .crow-name, .calm .regex,
.calm .run-time, .calm .range {
    font-family: "Noto Sans", "Segoe UI", sans-serif; font-variant-caps: normal; letter-spacing: 0; }
.calm .link { font-weight: 500; }
.calm .rate, .calm .runcard { background-color: #16171a; border: 1px solid #24262b; }
.calm .rate:hover { border-color: #3c4047; }
.calm .rate.selected { background-color: #1c1e22; border-color: #6a7079; box-shadow: none; }
.calm.theme-poe1 .rate.selected { border-left: 3px solid rgba(255,179,102,0.85); box-shadow: none; }
.calm.theme-poe2 .rate.selected { border-left: 3px solid rgba(179,219,245,0.90); box-shadow: none; }
.calm.theme-poe1 .runcard, .calm.theme-poe2 .runcard { box-shadow: none; }
.calm .timerplaque .run-time { font-family: "Noto Sans", "Segoe UI", sans-serif; text-shadow: none; }
.calm .timerplaque { background-color: #16171a; background-image: none; border: 1px solid #2a2d33; }
.calm.theme-poe1 .timerplaque, .calm.theme-poe2 .timerplaque { box-shadow: none; }
.calm .regex { background-color: #181a1f; border: 1px solid #2b2f37; }
.calm .regex:hover { border-color: #4a5160; box-shadow: none; }
.calm .regex label { color: #c4cad6; }
.calm .range { background-color: #17181c; border: 1px solid #2a2d33; color: #a3a8af; }
.calm .range:hover { border-color: #4a4f57; color: #e6e8ec; }
.calm .range:checked { background-color: #2a2d33; border-color: #6a7079; color: #ffffff; }
.calm .site-icon { filter: grayscale(0.15); }

/* settings window */
window.settings, window.settings.background { background-color: #121317; }
.settings .hint-text { color: #9aa0a8; }
.settings .set-title { font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 24px; letter-spacing: 1px; color: #eef1f4; }
.settings .set-label { font-family: "Noto Serif Display", "Noto Serif", serif; font-variant-caps: small-caps;
                       letter-spacing: 1px; font-size: 16px; color: #c9ced5; }

/* edit mode on the bar (editmode.py): not scaled with the bar's type, the toolbar stays small */
.edit-toolbar { background-color: rgba(11,12,15,0.94); border-bottom: 1px solid rgba(179,219,245,0.55);
    padding: 2px 6px; box-shadow: 0 2px 8px rgba(0,0,0,0.6); }
.theme-poe1 .edit-toolbar { border-bottom-color: rgba(255,179,102,0.6); }
.edit-toolbar label, .edit-toolbar button { font-family: "Noto Sans", "Segoe UI", sans-serif; font-size: 12px; }
.edit-title { font-weight: 700; color: #e8ebef; margin: 0 6px 0 2px; }
.edit-toolbar button { min-height: 0; padding: 1px 10px; border-radius: 4px; color: #c9ced5;
    background: #1d1f24; border: 1px solid #383c44; box-shadow: none; transition: all 150ms ease-out; }
.edit-toolbar button:hover { border-color: #7d838c; color: #ffffff; }
.edit-tab { border-radius: 0; }
.edit-tab:first-child { border-radius: 4px 0 0 4px; }
.edit-tab:last-child { border-radius: 0 4px 4px 0; }
.edit-toolbar .edit-tab:checked { color: #0b0c0e; background: #b3dbf5; border-color: #b3dbf5; }
.theme-poe1 .edit-toolbar .edit-tab:checked { background: #ffb366; border-color: #ffb366; }
.edit-toolbar .edit-done { color: #0b0c0e; background: #b3dbf5; border-color: #b3dbf5; font-weight: 700; }
.theme-poe1 .edit-toolbar .edit-done { background: #ffb366; border-color: #ffb366; }
.edit-tray { padding-left: 8px; border-left: 1px solid #2d3037; margin-left: 4px; }
.edit-tray-label { color: #8a9098; font-style: italic; }
.edit-chip { padding: 1px 9px; border-radius: 10px; background: #23262c; border: 1px dashed #5a606a;
    color: #d7dbe0; transition: all 150ms ease-out; }
.edit-chip:hover { border-style: solid; border-color: #b3dbf5; color: #ffffff; }
.theme-poe1 .edit-chip:hover { border-color: #ffb366; }
.edit-check label { color: #c9ced5; }

/* Twitch chat (chatview.py); its text size is its own setting, so it is not scaled with the bar */
.twitch-card { border-radius: 3px; padding: 3px 6px 4px 6px; background-color: #15161a;
    border: 1px solid #34373d; border-top-color: #5c6168; }
.calm .twitch-card { background-color: #141518; border-color: #2a2d33; }
.twitch-title { font-family: "Noto Serif Display", "Noto Serif", serif; font-variant-caps: small-caps;
    letter-spacing: 0.6px; color: #b39ddb; font-size: 13px; }
.twitch-state { font-size: 11px; font-style: italic; color: #6c7178; }
textview.twitch-chat, textview.twitch-chat text { background-color: transparent; color: #d7dbe0; }
.twitch-chat { font-family: "Noto Sans", "Segoe UI", sans-serif; }
.twitch-small { font-size: 12px; }
.twitch-medium { font-size: 14px; }
.twitch-large { font-size: 16px; }
.twitch-more { padding: 0 10px; min-height: 0; border-radius: 10px; font-size: 11px; color: #0b0c0e;
    background: #b3dbf5; border: none; margin-bottom: 4px; }
.theme-poe1 .twitch-more { background: #ffb366; }

/* tooltips (statue labels, links) */
tooltip.background { background-color: rgba(13,14,17,0.97); border: 1px solid #8d939b; border-radius: 3px; }
tooltip label { color: #e1e4e8; font-family: "Noto Serif", serif; font-size: 15px; }
"""


def _fit_css():
    """Type sizes of the guide's columns one step smaller each (ColumnFlow: fit1 … fit4),
    for the normal, short (.short) and large (.large) type of the bar."""
    sizes = {"": (17, 15, 16), ".short ": (13, 12, 12), ".large ": (19, 15, 15)}  # step, hint, cue
    rules = []
    for i, f in enumerate((0.92, 0.85, 0.78, 0.72), 1):
        for mode, (step, hint, cue) in sizes.items():
            cls = f"{mode}.fit{i}"
            rules.append(f"{cls} .g-step, {cls} .g-optional, {cls} .g-info, {cls} .g-fact "
                         f"{{ font-size: {round(step * f)}px; }}")
            rules.append(f"{cls} .g-hint {{ font-size: {round(hint * f)}px; }}")
            rules.append(f"{cls} .g-cue {{ font-size: {round(cue * f)}px; }}")
    return "\n".join(rules) + "\n"


# before the settings window's rules: app.font_rules scales only the bar's part of the CSS
CSS = CSS.replace("/* settings window */", _fit_css() + "\n/* settings window */", 1)
