"""GTK CSS of the bar. @BG@ and @PLAQUE@ are replaced by the generated marble textures."""

CSS = """
/* ---------- shared layout ---------- */
.poebar label { font-family: "Noto Serif", serif; }
.link { border-radius: 3px; font-family: "Noto Serif Display", "Noto Serif", serif; font-variant-caps: small-caps;
        font-size: 17px; font-weight: 600; letter-spacing: 1px; padding: 2px 8px; min-height: 0; }
.rate { border-radius: 3px; padding: 1px 8px; min-height: 0; }
.rate-title { font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 11px;
              font-variant-caps: small-caps; letter-spacing: 0.6px; }
.rate-value { font-size: 14px; font-weight: 700; }
.up { color: #5fbf5f; font-size: 11px; font-weight: 700; }
.down { color: #d65a4a; font-size: 11px; font-weight: 700; }
.flat { font-size: 11px; }
.range { border-radius: 2px; font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 12px;
         font-variant-caps: small-caps; letter-spacing: 0.5px; padding: 0 8px; min-height: 0; min-width: 0; }
.status { font-size: 11px; font-style: italic; }
.regex { border-radius: 3px; font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 15px;
         font-weight: 600; letter-spacing: 0.5px; padding: 2px 8px; min-height: 0; }
.regex-empty { font-size: 12px; font-style: italic; }
.warn { color: #e0a06a; }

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
.rate-value { color: #e8ebef; text-shadow: 0 1px 1px rgba(0,0,0,0.9); }
.flat, .status { color: #6c7178; }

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

/* compact layout for narrower screens (below 2300 px) */
.compact .link { font-size: 15px; letter-spacing: 0.5px; padding: 2px 5px; }
.compact .regex { font-size: 13px; }
.compact .range { padding: 0 5px; }

/* settings window */
window.settings, window.settings.background { background-color: #121317; }
.settings .hint-text { color: #9aa0a8; }
.settings .set-title { font-family: "Noto Serif Display", "Noto Serif", serif; font-size: 24px; letter-spacing: 1px; color: #eef1f4; }
.settings .set-label { font-family: "Noto Serif Display", "Noto Serif", serif; font-variant-caps: small-caps;
                       letter-spacing: 1px; font-size: 16px; color: #c9ced5; }

/* tooltips (statue labels, links) */
tooltip.background { background-color: rgba(13,14,17,0.97); border: 1px solid #8d939b; border-radius: 3px; }
tooltip label { color: #e1e4e8; font-family: "Noto Serif", serif; font-size: 13px; }
"""
