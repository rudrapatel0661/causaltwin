"""Website frame and finish for the safety-signage dashboard.

* Glossy enamel: every sign plate gets the shine and depth of a real enamel sign.
* Liquid: the failure rate is a glass tank of liquid (wave surface, rising bubbles).
* Motion: sections rise in on load, key plates catch a sweeping light, buttons ripple.
  Everything stops for people who ask their system for reduced motion.
All builders return one line of markup (Markdown would turn indented lines into code).
"""
from __future__ import annotations

from html import escape
from urllib.parse import quote

from app.theme import BLACK, BLUE, EDGE, GREEN, GREY, ORANGE, PLATE, PURPLE, RED, SKY, SOFT, TEAL, YELLOW, pct

REPO_URL = "https://github.com/rudrapatel0661/causaltwin"

_NOISE = quote("<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'>"
               "<feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/>"
               "<feColorMatrix values='0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 .09 0'/></filter>"
               "<rect width='100%' height='100%' filter='url(#n)'/></svg>")

GLOSS = ("linear-gradient(180deg, rgba(255,255,255,.78) 0%, rgba(255,255,255,.18) 44%, "
         "rgba(255,255,255,0) 45%, rgba(0,0,0,.04) 100%)")
DEPTH = "0 3px 0 rgba(31,35,40,.12), 0 16px 32px -14px rgba(31,35,40,.35)"

EXTRA_CSS = f"""
<style>
.stApp {{ background-image: url("data:image/svg+xml,{_NOISE}"),
        radial-gradient(1200px 600px at 70% -10%, rgba(255,255,255,.75), transparent 60%),
        radial-gradient(900px 500px at -10% 30%, rgba(31,90,166,.07), transparent 60%); }}
.block-container, [data-testid="stMainBlockContainer"] {{ padding-top: 3.4rem; }}
[data-testid="stAppDeployButton"] {{ display: none; }}
[data-testid="stSidebar"] {{ background: rgba(246,243,236,.80); backdrop-filter: blur(12px) saturate(1.2);
        -webkit-backdrop-filter: blur(12px) saturate(1.2); }}

/* ---------- glossy enamel on every plate ---------- */
.stApp .ct-sign, .stApp .ct-cell, .stApp .ct-must, .stApp .ct-plate, .stApp .mm-wrap, .stApp .ct-proof,
.stApp .ct-tankcard {{ background-image: {GLOSS}; box-shadow: {DEPTH}; }}
.stApp .ct-row .k, .stApp .ct-grade, .stApp .ct-proof-tag {{ background-image: {GLOSS}; }}
[data-baseweb="tab"] {{ background-image: {GLOSS}; box-shadow: 0 2px 0 rgba(31,35,40,.10); transition: transform .15s ease; }}
[data-baseweb="tab"]:hover {{ transform: translateY(-2px); }}

/* ---------- sweeping light on the plates that matter ---------- */
.stApp .ct-sign.stop, .stApp .ct-must, .ct-proof, .ct-tankcard {{ position: relative; overflow: hidden; }}
.stApp .ct-sign.stop::after, .stApp .ct-must::after, .ct-proof::after, .ct-tankcard::after {{
        content: ""; position: absolute; top: -60%; left: -70%; width: 45%; height: 220%; pointer-events: none;
        background: linear-gradient(100deg, transparent 0%, rgba(255,255,255,.55) 50%, transparent 100%);
        transform: rotate(14deg); animation: ct-sheen 6s ease-in-out infinite; }}
.ct-proof:nth-child(2)::after {{ animation-delay: .6s; }} .ct-proof:nth-child(3)::after {{ animation-delay: 1.2s; }}
.ct-proof:nth-child(4)::after {{ animation-delay: 1.8s; }}
@keyframes ct-sheen {{ 0%, 55% {{ left: -70%; }} 85%, 100% {{ left: 140%; }} }}

/* ---------- buttons: press-in with a liquid ripple ---------- */
.stButton > button {{ position: relative; overflow: hidden; background-image: {GLOSS};
        box-shadow: 0 4px 0 #123E78; transition: transform .08s ease, box-shadow .08s ease; }}
.stButton > button:active {{ transform: translateY(4px); box-shadow: 0 0 0 #123E78; }}
.stButton > button::after {{ content: ""; position: absolute; left: 50%; top: 50%; width: 0; height: 0; border-radius: 50%;
        background: rgba(255,255,255,.45); transform: translate(-50%,-50%); opacity: 0;
        transition: width .6s ease, height .6s ease, opacity .8s ease; }}
.stButton > button:active::after {{ width: 260%; height: 600%; opacity: 1; transition: 0s; }}

/* ---------- sections rise in once ---------- */
.ct-rise {{ animation: ct-rise .7s cubic-bezier(.2,.75,.2,1) both; }}
@keyframes ct-rise {{ from {{ opacity: 0; transform: translateY(18px); }} to {{ opacity: 1; transform: none; }} }}

/* ---------- navigation bar ---------- */
.ct-nav {{ display:flex; align-items:center; justify-content:space-between; gap: 18px; flex-wrap: wrap; position: relative;
        background: rgba(255,255,255,.82); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
        background-image: {GLOSS}; color: {BLACK}; border: 1px solid {SOFT}; border-radius: 16px;
        padding: 10px 14px 14px 12px; box-shadow: {DEPTH}; margin-bottom: 30px; overflow: hidden; }}
.ct-nav::after {{ content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 5px;
        background: repeating-linear-gradient(-45deg, {YELLOW} 0 10px, {BLACK} 10px 20px); }}
.ct-brand {{ display:flex; align-items:center; gap: 12px; }}
.ct-brand .w {{ font-family: 'Anton','Arial Narrow',sans-serif; font-size: 1.7rem; letter-spacing: .02em; line-height: 1; }}
.ct-brand .p {{ color: {GREY}; font-size: .92rem; border-left: 2px solid {SOFT}; padding-left: 12px; }}
.ct-navr {{ display:flex; align-items:center; gap: 12px; flex-wrap: wrap; }}
.ct-live {{ display:inline-flex; align-items:center; gap: 8px; padding: 5px 12px; border-radius: 999px; font-weight: 800;
        font-size: .85rem; border: 2px solid currentColor; background: #fff; }}
.ct-live i {{ width: 10px; height: 10px; border-radius: 50%; background: currentColor; box-shadow: 0 0 0 0 currentColor;
        animation: ct-ping 1.6s ease-out infinite; }}
@keyframes ct-ping {{ 0% {{ box-shadow: 0 0 0 0 currentColor; }} 100% {{ box-shadow: 0 0 0 9px transparent; }} }}
.ct-clock2 {{ font-family: 'Anton','Arial Narrow',sans-serif; font-size: 1.25rem; letter-spacing: .02em; display: inline-flex;
        flex-direction: column; line-height: 1.05; }}
.ct-clock2 small {{ font-family: 'Fira Sans', sans-serif; font-size: .68rem; font-weight: 700; color: {GREY}; letter-spacing: 0; }}
.ct-badge {{ background: {YELLOW}; color: {BLACK}; font-weight: 800; font-size: .82rem; padding: 5px 10px; border-radius: 6px;
        background-image: {GLOSS}; }}
.ct-gh {{ display:inline-flex; align-items:center; gap: 8px; color: #fff !important; background-color: {BLUE};
        text-decoration: none !important; font-weight: 800; font-size: .88rem; padding: 6px 12px; border-radius: 9px;
        background-image: {GLOSS}; box-shadow: 0 3px 0 #123E78; transition: transform .1s ease; }}
.ct-gh:hover {{ transform: translateY(-1px); }}

/* ---------- landing ---------- */
.ct-land {{ display:grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr); gap: 34px; align-items: center; margin-bottom: 26px; }}
.ct-h1 {{ font-family: 'Anton','Arial Narrow',sans-serif; font-size: clamp(2.4rem, 4.2vw, 3.9rem); line-height: 1;
        margin: 0; color: {BLACK}; letter-spacing: .005em; }}
.ct-lead {{ font-size: 1.12rem; line-height: 1.55; margin-top: 14px; max-width: 58ch; }}
.ct-proofs {{ display:grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
.ct-proof {{ background-color: #fff; border: 1px solid {SOFT}; border-top: 6px solid var(--acc, {BLUE});
        border-radius: 14px; padding: 12px 16px 14px;
        animation: ct-rise .7s cubic-bezier(.2,.75,.2,1) both; }}
.ct-proof .v {{ font-family: 'Anton','Arial Narrow',sans-serif; font-size: 2.5rem; line-height: 1.05; color: var(--acc, {BLUE}); }}
.ct-proof .l {{ font-size: .92rem; line-height: 1.35; margin-top: 4px; }}
.ct-proof-tag {{ display:inline-block; font-size: .74rem; font-weight: 800; padding: 1px 9px; border-radius: 999px;
        margin-bottom: 6px; color: #fff; }}

/* ---------- liquid tank + readouts ---------- */
.ct-readouts {{ display:grid; grid-template-columns: 230px minmax(0, 1fr); gap: 14px; margin: 22px 0 10px; align-items: stretch; }}
.ct-readouts .ct-strip {{ margin: 0; grid-template-columns: 1fr; gap: 10px; }}
.ct-readouts .ct-cell {{ display: grid; grid-template-columns: 1fr auto; grid-template-areas: "l b" "d b";
        column-gap: 18px; align-items: center; padding: 9px 18px; }}
.ct-readouts .ct-cell .l {{ grid-area: l; }} .ct-readouts .ct-cell .d {{ grid-area: d; }}
.ct-readouts .ct-cell .b {{ grid-area: b; font-size: 2.3rem; }}
.ct-tankcard {{ background-color: #fff; border: 1px solid {SOFT}; border-radius: 14px; padding: 8px 10px 6px;
        display:flex; flex-direction: column; align-items: center; }}
.ct-tankcard .l {{ font-weight: 700; font-size: .9rem; align-self: flex-start; }}
.ct-tank svg {{ width: 170px; height: auto; display: block; }}
.ct-tank .lv {{ font-family: 'Anton','Arial Narrow',sans-serif; font-size: 34px; fill: #fff; paint-order: stroke;
        stroke: rgba(31,35,40,.85); stroke-width: 5px; }}
.ct-tank .tk {{ font-size: 10px; font-weight: 700; fill: {GREY}; font-family: 'Fira Sans', sans-serif; }}
.ct-tank .w1 {{ animation: ct-wave 3.2s linear infinite; }}
.ct-tank .w2 {{ animation: ct-wave 5.4s linear infinite reverse; }}
.ct-tank .bub {{ animation: ct-bub 3.4s ease-in infinite; }}
@keyframes ct-wave {{ from {{ transform: translateX(0); }} to {{ transform: translateX(-110px); }} }}
@keyframes ct-bub {{ 0% {{ transform: translateY(0); opacity: 0; }} 15% {{ opacity: .85; }}
        100% {{ transform: translateY(-90px); opacity: 0; }} }}

/* ---------- footer ---------- */
.ct-foot {{ margin-top: 40px; background: linear-gradient(135deg, #1F5AA6, #163F78); color: #DCE6F5; border-radius: 16px;
        padding: 20px 24px; box-shadow: {DEPTH};
        display:flex; justify-content: space-between; gap: 20px; flex-wrap: wrap; font-size: .92rem; line-height: 1.5; }}
.ct-foot b {{ color: #fff; }}
.ct-foot a {{ color: {YELLOW} !important; font-weight: 700; }}
.ct-hazline {{ height: 6px; background: repeating-linear-gradient(-45deg, {YELLOW} 0 14px, {BLACK} 14px 28px);
        border-radius: 4px; margin-top: 36px; }}

@media (max-width: 900px) {{ .ct-land, .ct-readouts {{ grid-template-columns: 1fr; }} }}
@media (prefers-reduced-motion: reduce) {{
  .ct-rise, .ct-proof, .ct-live i, .ct-tank .w1, .ct-tank .w2, .ct-tank .bub {{ animation: none !important; }}
  .stApp .ct-sign.stop::after, .stApp .ct-must::after, .ct-proof::after, .ct-tankcard::after {{ display: none; }} }}
</style>
"""

COLOR_CSS = f"""
<style>
/* ---------- soft colour light behind the page ---------- */
.stApp {{ background-color: #EEF1F6;
        background-image: url("data:image/svg+xml,{_NOISE}"),
          radial-gradient(38% 46% at 88% 6%, rgba(47,139,234,.30), transparent 70%),
          radial-gradient(34% 40% at 6% 28%, rgba(15,163,163,.26), transparent 70%),
          radial-gradient(36% 42% at 72% 58%, rgba(123,79,214,.20), transparent 70%),
          radial-gradient(40% 40% at 18% 92%, rgba(242,195,0,.26), transparent 70%),
          radial-gradient(30% 34% at 96% 96%, rgba(240,122,26,.22), transparent 70%);
        background-attachment: fixed; }}
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, rgba(255,255,255,.80), rgba(232,240,252,.78)); }}
[data-testid="stSidebar"] h3 {{ background: linear-gradient(90deg, {BLUE}, {PURPLE}); -webkit-background-clip: text;
        background-clip: text; color: transparent !important; }}

/* ---------- headline with a colour rule ---------- */
.ct-h1 {{ color: #1B2333; }}
.ct-h1::after {{ content: ""; display: block; width: 220px; height: 8px; border-radius: 6px; margin-top: 16px;
        background: linear-gradient(90deg, {TEAL}, {BLUE}, {PURPLE}, {ORANGE}); }}

/* ---------- candy-gloss proof cards ---------- */
.ct-proof {{ background-color: var(--c1); background-image: {GLOSS}, linear-gradient(135deg, var(--c1), var(--c2));
        border: none !important; color: #fff; box-shadow: 0 10px 26px -10px var(--c2), 0 3px 0 rgba(0,0,0,.10); }}
.ct-proof .v {{ color: #fff !important; text-shadow: 0 2px 0 rgba(0,0,0,.15); font-size: 2.7rem; }}
.ct-proof .l {{ color: rgba(255,255,255,.94); }}
.ct-proof-tag {{ background: rgba(0,0,0,.22) !important; border: 1px solid rgba(255,255,255,.55) !important; color: #fff !important; }}

/* ---------- section plates get a colour band ---------- */
.stApp .mm-wrap {{ background-image: linear-gradient(90deg, {TEAL}, {BLUE}, {PURPLE}, {ORANGE}), {GLOSS};
        background-size: 100% 6px, auto; background-repeat: no-repeat; padding-top: 16px; }}
.stApp .ct-tankcard {{ background-image: linear-gradient(90deg, {RED}, {ORANGE}), {GLOSS};
        background-size: 100% 6px, auto; background-repeat: no-repeat; }}

/* ---------- cause chain in warm colour ---------- */
.ct-why h2 {{ color: #1B2333; }}
.stApp .ct-sign:not(.caution):not(.stop):not(.safe) {{ background-image: {GLOSS}, linear-gradient(160deg, #FFFFFF, #FFE8DC);
        border-color: {ORANGE}; }}
.ct-arrow {{ background: repeating-linear-gradient(90deg, {ORANGE} 0 12px, transparent 12px 18px); }}
.ct-arrow::after {{ border-left-color: {RED} !important; }}
.stApp .ct-sign.stop {{ background-image: {GLOSS}, linear-gradient(150deg, #E5243E, #A20D27); }}
.stApp .ct-sign.caution {{ background-image: {GLOSS}, linear-gradient(150deg, #FFD43B, #F2B200); }}
.stApp .ct-sign.safe {{ background-image: {GLOSS}, linear-gradient(150deg, #2DA866, #17693F); }}

/* ---------- the fix as a bright glossy sign ---------- */
.stApp .ct-must {{ background-image: {GLOSS}, linear-gradient(120deg, #2F8BEA, #1F5AA6 55%, #5B3FC4);
        border: none; color: #fff; box-shadow: 0 14px 30px -12px rgba(31,90,166,.75), 0 3px 0 rgba(0,0,0,.12); }}
.stApp .ct-must .t, .stApp .ct-must .s {{ color: #fff !important; }}
.stApp .ct-must .ct-mcirc {{ background: #fff; color: {BLUE}; box-shadow: 0 0 0 6px rgba(255,255,255,.25); }}
.stApp .ct-must.warn {{ background-image: {GLOSS}, linear-gradient(120deg, #FFC93C, #F28C18); color: #1B2333;
        box-shadow: 0 14px 30px -12px rgba(240,122,26,.75); }}
.stApp .ct-must.warn .t, .stApp .ct-must.warn .s {{ color: #1B2333 !important; }}
.stApp .ct-must.warn .ct-mcirc {{ background: #1B2333; color: #FFC93C; }}
.stApp .ct-must.ok {{ background-image: {GLOSS}, linear-gradient(120deg, #34C07A, #17693F); box-shadow: 0 14px 30px -12px rgba(30,123,74,.7); }}
.stApp .ct-must.ok .ct-mcirc {{ color: {GREEN}; }}

/* ---------- readouts with colour ---------- */
.ct-readouts .ct-cell {{ border: none !important; border-left: 7px solid var(--acc, {BLUE}) !important;
        background-image: {GLOSS}, linear-gradient(90deg, color-mix(in srgb, var(--acc, {BLUE}) 10%, #fff), #fff 60%) !important; }}
.ct-readouts .ct-cell:nth-child(1) {{ --acc: {PURPLE}; }} .ct-readouts .ct-cell:nth-child(2) {{ --acc: {ORANGE}; }}
.ct-readouts .ct-cell:nth-child(3) {{ --acc: {TEAL}; }}
.ct-readouts .ct-cell .b {{ color: var(--acc) !important; }}

/* ---------- tabs, buttons, footer ---------- */
[data-baseweb="tab"][aria-selected="true"] {{ background-image: {GLOSS}, linear-gradient(120deg, {BLUE}, {PURPLE}) !important;
        border-color: transparent !important; box-shadow: 0 8px 18px -8px {PURPLE}; }}
[data-baseweb="tab"]:not([aria-selected="true"]):hover {{ border-color: {SKY}; }}
.stButton > button {{ background-image: {GLOSS}, linear-gradient(120deg, #2F8BEA, #1F5AA6 60%, #5B3FC4); border: none; }}
.ct-foot {{ background: linear-gradient(120deg, #1F5AA6, #5B3FC4 55%, #0FA3A3) !important; }}
.ct-hazline {{ background: linear-gradient(90deg, {TEAL}, {BLUE}, {PURPLE}, {ORANGE}, {YELLOW}); height: 6px; }}
.ct-gh {{ background-image: {GLOSS}, linear-gradient(120deg, #2F8BEA, #5B3FC4) !important; box-shadow: 0 3px 0 #3B2A8A; }}
/* ---------- extra colour (final pass) ---------- */
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, #DDF0FF 0%, #ECE6FF 48%, #D9F7EA 100%) !important; }}
.ct-h1 {{ background: linear-gradient(100deg, #1F4FA8 0%, #6A3FD0 42%, #D9480F 100%); -webkit-background-clip: text;
        background-clip: text; color: transparent !important; }}
.ct-why h2, .mm-head h3 {{ background: linear-gradient(90deg, #1F4FA8, #7B4FD6); -webkit-background-clip: text;
        background-clip: text; color: transparent !important; }}
.stApp .mm-wrap {{ background-image: linear-gradient(90deg, {TEAL}, {BLUE}, {PURPLE}, {ORANGE}), {GLOSS},
        linear-gradient(135deg, #EAFBFB 0%, #F3F0FF 50%, #FFF4EA 100%);
        background-size: 100% 6px, auto, auto; background-repeat: no-repeat; }}
[data-baseweb="tab"]:nth-child(1):not([aria-selected="true"]) {{ background-color: #CFF6F1; border-color: #5ED8CC; }}
[data-baseweb="tab"]:nth-child(2):not([aria-selected="true"]) {{ background-color: #ECE6FF; border-color: #B9A4F5; }}
[data-baseweb="tab"]:nth-child(3):not([aria-selected="true"]) {{ background-color: #FFE8D6; border-color: #F6AE74; }}
[data-baseweb="tab"]:nth-child(4):not([aria-selected="true"]) {{ background-color: #DCEBFF; border-color: #8DB8F2; }}
[data-baseweb="tab"]:nth-child(5):not([aria-selected="true"]) {{ background-color: #DCF6E5; border-color: #87D9A8; }}
.ct-nav {{ background-image: {GLOSS}, linear-gradient(90deg, rgba(15,163,163,.10), rgba(47,139,234,.10), rgba(123,79,214,.10), rgba(240,122,26,.10)) !important; }}
.ct-tankcard {{ background-color: #FFF6F2 !important; }}
.ct-readouts .ct-cell {{ background-image: {GLOSS}, linear-gradient(90deg, color-mix(in srgb, var(--acc, {BLUE}) 18%, #fff), #fff 75%) !important; }}
</style>
"""

LOGO = (f"<svg width='42' height='42' viewBox='0 0 42 42' aria-hidden='true'><rect x='2' y='2' width='38' height='38' rx='9' "
        f"fill='{YELLOW}' stroke='{EDGE}' stroke-width='2'/><circle cx='13' cy='26' r='6' fill='{BLACK}'/>"
        f"<circle cx='30' cy='14' r='6' fill='{RED}' stroke='{BLACK}' stroke-width='2.5'/>"
        f"<path d='M17 22 L24.5 17' stroke='{BLACK}' stroke-width='3.5' stroke-linecap='round'/>"
        f"<path d='M21 15.2 L26 16.4 L24.2 21' fill='none' stroke='{BLACK}' stroke-width='3' stroke-linejoin='round' "
        f"stroke-linecap='round'/></svg>")

GH_ICON = ("<svg width='18' height='18' viewBox='0 0 16 16' aria-hidden='true'><path fill='currentColor' d='M8 0C3.58 0 0 "
           "3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09"
           "-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51"
           "-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32"
           "-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87"
           " 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58"
           "-8-8-8z'/></svg>")


def navbar(now, risk: float, target: float) -> str:
    if risk <= target:
        live, color = "Live: line safe", GREEN
    elif risk <= 3 * target:
        live, color = "Live: caution", "#A88400"
    else:
        live, color = "Live: line failing", RED
    return (f"<nav class='ct-nav ct-rise'><div class='ct-brand'>{LOGO}<span class='w'>CAUSALTWIN</span>"
            f"<span class='p'>Biscuit line 1, digital twin</span></div><div class='ct-navr'>"
            f"<span class='ct-live' style='color:{color}'><i></i>{live}</span>"
            f"<span class='ct-clock2' title='Time inside the simulated week the twin is watching'>"
            f"<small>Simulated time</small>{now:%a %d %b, %H:%M}</span>"
            f"<span class='ct-badge'>SNH'26 AI track</span>"
            f"<a class='ct-gh' href='{REPO_URL}' target='_blank' rel='noopener'>{GH_ICON}Code</a></div></nav>")


CARD_COLORS = [("#2F8BEA", "#1F4FA8"), ("#14B8A6", "#0B7A78"), ("#8B5CF6", "#5B32C2"), ("#FB923C", "#E0560E")]


def landing(stats: list[tuple[str, str, str, str]]) -> str:
    """stats: (tag, value, label, colour)."""
    cards = "".join(
        f"<div class='ct-proof' style='animation-delay:{0.15 + 0.12 * i:.2f}s;--acc:{tc};"
        f"--c1:{CARD_COLORS[i % 4][0]};--c2:{CARD_COLORS[i % 4][1]}'>"
        f"<span class='ct-proof-tag' style='background-color:{tc}'>{escape(tag)}</span>"
        f"<div class='v'>{escape(v)}</div><div class='l'>{escape(lbl)}</div></div>"
        for i, (tag, v, lbl, tc) in enumerate(stats))
    return ("<section class='ct-land'><div class='ct-rise'><h1 class='ct-h1'>FIND WHY THE LINE FAILS.<br>"
            "FIX THE CAUSE,<br>NOT THE SYMPTOM.</h1><p class='ct-lead'>CausalTwin learns cause and effect from a "
            "factory's own sensor data, tests changes on a digital twin before anyone touches the real line, and "
            "recommends the smallest fix that works. Its accuracy is measured against the simulator's true answers.</p>"
            f"</div><div class='ct-proofs'>{cards}</div></section>")


def tank(risk: float, target: float, scale: float = 0.5) -> str:
    """A glass tank filled to the predicted failure rate (full tank = `scale`)."""
    top, bottom, left, right = 18, 168, 26, 146
    level = max(0.04, min(risk / scale, 1.0))
    y = bottom - (bottom - top) * level
    color, light = (RED, "#E8505F") if risk > target else (GREEN, "#3D9E6A")
    ty = bottom - (bottom - top) * min(target / scale, 1)
    wave = lambda yy: (f"M0 {yy:.1f} q 27.5 -9 55 0 t 55 0 t 55 0 t 55 0 t 55 0 t 55 0 V 190 H 0 Z")
    ticks = "".join(f"<line x1='{right}' y1='{bottom - (bottom - top) * f / scale:.1f}' x2='{right + 8}' "
                    f"y2='{bottom - (bottom - top) * f / scale:.1f}' stroke='{EDGE}' stroke-width='2'/>"
                    f"<text class='tk' x='{right + 11}' y='{bottom - (bottom - top) * f / scale + 3.5:.1f}'>{f:.0%}</text>"
                    for f in (0.1, 0.2, 0.3, 0.4, 0.5))
    bubbles = "".join(f"<circle class='bub' cx='{cx}' cy='{bottom - 6}' r='{r}' fill='rgba(255,255,255,.7)' "
                      f"style='animation-delay:{d}s'/>" for cx, r, d in ((52, 3, 0), (78, 2.2, 1.1), (104, 3.4, 2.0),
                                                                          (122, 2, 0.6), (66, 2.6, 2.6)))
    return (f"<div class='ct-tankcard ct-tank'><span class='l'>Failure rate, next 30 min</span>"
            f"<svg viewBox='0 0 180 186' role='img' aria-label='Failure rate {pct(risk)}'>"
            f"<defs><clipPath id='tankclip'><rect x='{left}' y='{top}' width='{right - left}' height='{bottom - top}' rx='16'/>"
            f"</clipPath></defs>"
            f"<rect x='{left}' y='{top}' width='{right - left}' height='{bottom - top}' rx='16' fill='#E9E6DF'/>"
            f"<g clip-path='url(#tankclip)'><g class='w2'><path d='{wave(y - 3)}' fill='{light}' opacity='.75'/></g>"
            f"<g class='w1'><path d='{wave(y)}' fill='{color}'/></g>{bubbles if risk > 0.02 else ''}"
            f"<line x1='{left}' y1='{ty:.1f}' x2='{right}' y2='{ty:.1f}' stroke='{BLACK}' stroke-width='2' stroke-dasharray='6 5'/>"
            f"<rect x='{left + 10}' y='{top + 8}' width='12' height='{bottom - top - 26}' rx='6' fill='rgba(255,255,255,.55)'/>"
            f"</g><rect x='{left}' y='{top}' width='{right - left}' height='{bottom - top}' rx='16' fill='none' "
            f"stroke='{EDGE}' stroke-width='3'/>{ticks}"
            f"<text class='lv' x='{(left + right) / 2}' y='{(top + bottom) / 2 + 12}' text-anchor='middle'>{pct(risk)}</text>"
            f"<text class='tk' x='{left + 4}' y='{ty - 5:.1f}'>target</text></svg></div>")


def readouts(tank_html: str, strip_html: str) -> str:
    return f"<div class='ct-readouts ct-rise' style='animation-delay:.25s'>{tank_html}{strip_html}</div>"


def rise(inner: str, delay: float = 0.0) -> str:
    return f"<div class='ct-rise' style='animation-delay:{delay:.2f}s'>{inner}</div>"


def footer() -> str:
    return ("<div class='ct-hazline'></div><footer class='ct-foot'><div><b>CausalTwin</b>. Built for SNH'26, the SpectoV "
            "National Hackathon, challenge SNH-AI-01 (AI track).<br>All plant data is simulated by "
            "<code>sim/factory.py</code>, so every prediction can be checked against the true answer. Every number on "
            "this page is computed by the project's code: live by the twin, or by the evaluation scripts in "
            "<code>scripts/</code> (results in <code>docs/</code>).</div><div>"
            f"<a href='{REPO_URL}' target='_blank' rel='noopener'>Source code</a><br>"
            f"<a href='{REPO_URL}/blob/main/DISCLOSURE.md' target='_blank' rel='noopener'>Tools and data disclosure</a>"
            "</div></footer>")
