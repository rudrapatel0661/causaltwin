"""Visual identity: FACTORY SAFETY SIGNAGE.

The page is the factory floor (concrete), every panel is an enamel sign plate, and
colour follows the ISO 7010 safety-sign meanings that every plant worker already knows:
  red    = stop / failure                 yellow = caution / unmeasured cause
  blue   = mandatory action (the fix)     green  = safe condition (running normally)
  red prohibition sign = "not a cause" (the decoy)
Hazard stripes appear only while the line is failing.
All HTML builders return single-line strings (Markdown would turn indented lines
into code blocks).
"""
from __future__ import annotations

from html import escape

# ---- palette (safety colours)
FLOOR, PLATE, BLACK, GREY = "#E7E4DE", "#FBFAF7", "#1F2328", "#5E636B"
EDGE, SOFT = "#4A5059", "#CFC9BE"   # graphite outline, soft plate rule
RED, YELLOW, BLUE, GREEN = "#C8102E", "#F2C300", "#1F5AA6", "#1E7B4A"
LINE = "#D9D4CB"
# stage colours: which part of the line a signal belongs to (decoration, not status)
TEAL, ORANGE, PURPLE, SKY = "#0FA3A3", "#F07A1A", "#7B4FD6", "#2F8BEA"
STAGE = {"humidity": TEAL, "mixer_speed": TEAL, "dough_moisture": TEAL, "recipe_B": TEAL,
         "oven_temp": ORANGE, "fan_speed": ORANGE, "core_temp": ORANGE, "conveyor_speed": PURPLE,
         "grid_voltage": PURPLE, "motor_current": PURPLE, "vibration": PURPLE}            # chart grid / quiet rules
# semantic aliases used by the app
INK, MUTED = BLACK, GREY
FIX, FAIL, DECOY, SENSOR, CAUTION, SAFE = BLUE, RED, RED, GREY, YELLOW, GREEN

UNITS = {"oven_temp": "°C", "conveyor_speed": "m/min", "mixer_speed": "rpm", "fan_speed": "%",
         "humidity": "%", "grid_voltage": "V", "dough_moisture": "%", "motor_current": "A",
         "vibration": "mm/s", "core_temp": "°C"}
NAMES = {"oven_temp": "Oven temp", "conveyor_speed": "Conveyor speed", "mixer_speed": "Mixer speed",
         "fan_speed": "Exhaust fan", "humidity": "Humidity", "grid_voltage": "Grid voltage",
         "dough_moisture": "Dough moisture", "motor_current": "Motor current", "vibration": "Vibration",
         "core_temp": "Core temp", "failure": "Failure", "recipe_B": "Recipe B"}

SIGN = "'Anton', 'Arial Narrow', sans-serif"
BODY = "'Fira Sans', system-ui, sans-serif"
HAZARD = f"repeating-linear-gradient(-45deg, {YELLOW} 0 22px, {BLACK} 22px 44px)"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Anton&family=Fira+Sans:wght@400;500;600;700;800&display=swap');
.stApp {{ font-family: {BODY}; color: {BLACK}; background: {FLOOR}; font-feature-settings: "tnum" 1; }}
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {{ font-family: {SIGN}; font-weight: 400; color: {BLACK};
        letter-spacing: .01em; text-transform: uppercase; }}
header[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stDecoration"], footer {{ display: none; }}
.block-container, [data-testid="stMainBlockContainer"] {{ padding-top: 1.6rem; max-width: 1400px; }}
[data-testid="stSidebar"] {{ background: {PLATE}; border-right: 1px solid {SOFT}; }}
[data-testid="stSidebar"] h3 {{ font-size: 1.35rem; margin: .5rem 0 .1rem; }}
[data-baseweb="tab-list"] {{ gap: 10px; border-bottom: none; }}
[data-baseweb="tab"] {{ background-color: #fff; border: 2px solid {SOFT}; border-radius: 10px; padding: 6px 18px;
        height: auto; }}
[data-baseweb="tab"] p {{ font-family: {BODY}; font-weight: 800; font-size: 1rem; color: {BLACK}; }}
[data-baseweb="tab"][aria-selected="true"] {{ background-color: {BLUE}; border-color: {BLUE}; }}
[data-baseweb="tab"][aria-selected="true"] p {{ color: #fff; }}
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] {{ display: none; }}
[data-baseweb="tab-panel"] {{ padding-top: 1.3rem; }}
.stButton > button {{ background: {BLUE}; color: #fff; border: 2px solid {SOFT}; border-radius: 8px;
        font-weight: 800; padding: .5rem 1.2rem; }}
.stButton > button:hover {{ background: #184a8a; color: #fff; border-color: #174A8C; }}
.stButton > button:focus-visible {{ outline: 3px solid {YELLOW}; outline-offset: 2px; }}
[data-testid="stCaptionContainer"] {{ color: {GREY}; }}
[data-testid="stExpander"] {{ border: 2px solid {SOFT}; border-radius: 10px; background: {PLATE}; }}
[data-testid="stPlotlyChart"] {{ outline: 2px solid {SOFT}; outline-offset: -3px; border-radius: 12px; overflow: hidden; }}

/* ---------- hazard band + hero ---------- */
.ct-haz {{ height: 12px; background: {HAZARD}; border-radius: 4px; margin: 0 0 22px; }}
.ct-hero {{ display:flex; justify-content:space-between; align-items:center; gap:24px; flex-wrap:wrap; margin-bottom: 10px; }}
.ct-word {{ font-family: {SIGN}; font-size: 4.2rem; line-height: .95; margin: 0; color: {BLACK}; letter-spacing: .01em; }}
.ct-sub {{ font-size: 1.08rem; margin-top: 8px; max-width: 64ch; }}
.ct-plate {{ background: {PLATE}; border: 2.5px solid {EDGE}; border-radius: 12px; padding: 10px 18px; }}
.ct-time {{ font-family: {SIGN}; font-size: 1.9rem; line-height: 1.1; }}
.ct-stat {{ display:inline-block; margin-top: 6px; padding: 3px 12px; border-radius: 6px; font-weight: 800; color: #fff; }}

/* ---------- cause chain (signature) ---------- */
.ct-why h2 {{ font-family: {SIGN}; font-size: 2.6rem; margin: 26px 0 0; line-height: 1; }}
.ct-why-note {{ font-size: 1rem; color: {GREY}; margin-top: 6px; }}
.ct-chain {{ display:flex; align-items:stretch; flex-wrap:wrap; row-gap: 16px; margin: 18px 0 4px; }}
.ct-sign {{ background: {PLATE}; border: 2.5px solid {EDGE}; border-radius: 12px; padding: 12px 18px; min-width: 176px;
        box-sizing: border-box; animation: ct-in .4s ease-out both; }}
.ct-sign .n {{ font-weight: 700; font-size: .95rem; }}
.ct-sign .v {{ font-family: {SIGN}; font-size: 2.3rem; line-height: 1.05; margin-top: 2px; }}
.ct-sign .z {{ font-size: .88rem; }}
.ct-sign.caution {{ background-color: {YELLOW}; border-color: #A88400; }}
.ct-sign.caution .v {{ font-family: {BODY}; font-weight: 800; font-size: 1.25rem; margin-top: 6px; }}
.ct-sign.stop {{ background-color: {RED}; color: #fff; border-color: #8E0B20; }}
.ct-sign.safe {{ background-color: {GREEN}; color: #fff; border-color: #145536; }}
.ct-tri {{ display:inline-block; width:0; height:0; border-left:12px solid transparent; border-right:12px solid transparent;
        border-bottom:20px solid {BLACK}; vertical-align:-3px; margin-right:8px; position: relative; }}
.ct-arrow {{ align-self:center; width:62px; height:14px; position:relative; margin:0 4px; flex: 0 0 auto;
        background: repeating-linear-gradient(90deg, {EDGE} 0 12px, transparent 12px 18px);
        transform-origin: left; animation: ct-draw .35s ease-out both; }}
.ct-arrow::after {{ content:""; position:absolute; right:-14px; top:-10px; border-left:18px solid {EDGE};
        border-top:17px solid transparent; border-bottom:17px solid transparent; }}
.ct-no {{ display:flex; align-items:center; gap:14px; margin: 18px 0 0; font-size: 1.05rem; max-width: 90ch; }}
.ct-nosign {{ width:44px; height:44px; border-radius:50%; border:6px solid {RED}; background:#fff; position:relative;
        flex: 0 0 auto; box-sizing: border-box; }}
.ct-nosign::after {{ content:""; position:absolute; left:-4px; top:13px; width:44px; height:6px; background:{RED};
        transform: rotate(-45deg); }}
.ct-must {{ display:flex; align-items:center; gap:18px; margin-top: 20px; background-color: #EEF3FB; border: 2.5px solid {BLUE};
        border-radius: 12px; padding: 14px 20px; max-width: 1000px; }}
.ct-must.warn {{ background-color: #FFF4C2; border-color: #A88400; }}
.ct-must.ok {{ border-color: {GREEN}; background-color: #EEF8F1; }}
.ct-mcirc {{ width:58px; height:58px; border-radius:50%; background:{BLUE}; color:#fff; font-family:{SIGN}; font-size:2rem;
        display:flex; align-items:center; justify-content:center; flex:0 0 auto; }}
.ct-mcirc.ok {{ background: {GREEN}; }}
.ct-mcirc.warn {{ background: #A88400; color: #fff; }}
.ct-must .t {{ font-family: {SIGN}; font-size: 2rem; line-height: 1.05; color: {BLUE}; text-transform: uppercase; }}
.ct-must.warn .t {{ color: {BLACK}; }}
.ct-must.ok .t {{ color: {GREEN}; }}
.ct-must .s {{ font-size: 1rem; margin-top: 4px; }}
@keyframes ct-draw {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
@keyframes ct-in {{ from {{ opacity: 0; transform: translateY(5px); }} to {{ opacity: 1; transform: none; }} }}
@media (prefers-reduced-motion: reduce) {{ .ct-sign, .ct-arrow {{ animation: none; }} }}

/* ---------- readout plates ---------- */
.ct-strip {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin: 22px 0 10px; }}
.ct-cell {{ background: {PLATE}; border: 2px solid {SOFT}; border-radius: 10px; padding: 10px 16px; }}
.ct-cell .l {{ font-weight: 700; font-size: .9rem; }}
.ct-cell .b {{ font-family: {SIGN}; font-size: 2rem; line-height: 1.1; margin-top: 2px; }}
.ct-cell .d {{ font-size: .86rem; color: {GREY}; }}

/* ---------- explanation rows ---------- */
.ct-rows {{ margin: 8px 0 12px; }}
.ct-row {{ display:grid; grid-template-columns: 172px 1fr; gap: 16px; align-items: start; padding: 10px 0;
        border-bottom: 1px solid {LINE}; }}
.ct-row .k {{ justify-self: start; font-weight: 800; font-size: .88rem; padding: 3px 12px; border-radius: 6px;
        border: 1.5px solid rgba(0,0,0,.18); }}
.ct-row .t {{ line-height: 1.55; max-width: 80ch; }}
.ct-note {{ background: #FFF4C2; border: 2px solid #A88400; border-radius: 10px; padding: 10px 16px; margin: 8px 0 14px;
        font-weight: 600; }}
@media (max-width: 760px) {{ .ct-row {{ grid-template-columns: 1fr; gap: 4px; }} .ct-word {{ font-size: 3rem; }} }}

/* ---------- fix panel ---------- */
.ct-big {{ font-family: {SIGN}; font-size: 2.3rem; line-height: 1.05; margin: 2px 0 16px; text-transform: uppercase; }}
.ct-track {{ display:grid; grid-template-columns: 100px 1fr 80px; align-items:center; gap: 12px; margin: 8px 0; }}
.ct-track .bar {{ height: 16px; background: #ECE8E1; border: none; border-radius: 6px; overflow: hidden; }}
.ct-track .fill {{ height: 100%; }}
.ct-track .lab {{ font-weight: 700; }}
.ct-track .num {{ font-family: {SIGN}; font-size: 1.4rem; text-align: right; }}
.ct-grade {{ display:inline-block; padding: 5px 16px; border-radius: 8px; font-weight: 800; border: 2px solid {SOFT}; margin: 6px 0; }}
</style>
"""


def pct(x: float) -> str:
    return f"{x * 100:.0f}%" if x >= 0.095 else f"{x * 100:.1f}%"


def risk_tone(risk: float, target: float) -> tuple[str, str]:
    if risk <= target:
        return "Line safe", GREEN
    if risk <= 3 * target:
        return "Caution", "#B58F00"
    return "Line failing", RED


def hero(now, risk: float, target: float) -> str:
    label, color = risk_tone(risk, target)
    band = "<div class='ct-haz'></div>" if risk > target else ""
    stat_style = f"background:{color}" + (f";color:{BLACK};background:{YELLOW}" if label == "Caution" else "")
    return (f"{band}<div class='ct-hero'><div><p class='ct-word'>CAUSALTWIN</p>"
            "<div class='ct-sub'>Biscuit line 1. Finds why the line is failing, and the smallest safe fix. "
            "Learned from last week's sensors; sees only the past.</div></div>"
            f"<div class='ct-plate'><div class='ct-time'>{now:%a %d %b, %H:%M}</div>"
            f"<span class='ct-stat' style='{stat_style}'>{label}: {pct(risk)} next 30 min</span></div></div>")


def _fmt(var: str, value) -> str:
    if value is None:
        return ""
    unit = UNITS.get(var, "")
    digits = 0 if abs(value) >= 100 else 1 if abs(value) >= 10 else 2
    return f"{value:.{digits}f} {unit}".strip()


def cause_chain(chain: dict, decoys: list[dict], fix: str, fix_risk: float | None,
                fix_kind: str, target: float) -> str:
    risk, nodes = chain["risk"], chain["nodes"]
    if chain["normal"]:
        head = "Why is line 1 failing?" if risk > target else "Is anything wrong on line 1?"
        note = ("Every signal is inside its normal range." if risk <= target else
                "Risk is above target, but no single signal is outside its normal range yet.")
    else:
        head, note = "Why is line 1 failing?", "Traced back from the failure along the learned cause map."
    seq = []  # (kind, name, value, small)
    if chain["unmeasured"]:
        first = NAMES.get(nodes[0]["var"], nodes[0]["var"]).lower()
        text = (f"Fault pushing {first} {'up' if nodes[0]['z'] > 0 else 'down'}"
                if chain["unmeasured_reason"].startswith("unmeasured fault") else "Likely equipment condition")
        seq.append(("caution", "<span class='ct-tri'></span>Unmeasured cause", escape(text), ""))
    for n in nodes:
        v = n["var"]
        if v == "failure":
            seq.append(("stop" if risk > target else "safe", "Failure rate", pct(risk), "next 30 min"))
        else:
            arrow = "above" if n["z"] > 0 else "below"
            seq.append(("", escape(NAMES.get(v, v)), _fmt(v, n["value"]), f"{abs(n['z']):.1f}σ {arrow} normal"))

    parts = [f"<div class='ct-why'><h2>{head}</h2><div class='ct-why-note'>{note}</div><div class='ct-chain'>"]
    for i, (kind, name, value, small) in enumerate(seq):
        delay = f"{i * 0.3:.2f}s"
        if i:
            parts.append(f"<div class='ct-arrow' style='animation-delay:{delay}'></div>")
        z = f"<div class='z'>{escape(small)}</div>" if small else ""
        parts.append(f"<div class='ct-sign {kind}' style='animation-delay:{delay}'><div class='n'>{name}</div>"
                     f"<div class='v'>{value}</div>{z}</div>")
    parts.append("</div>")

    chain_vars = {n["var"] for n in nodes}
    for d in decoys:
        if any(a in chain_vars for a in d["driven_by"]):
            name = NAMES.get(d["var"], d["var"])
            src = ", ".join(NAMES.get(s, s).lower() for s in d["driven_by"])
            parts.append(f"<div class='ct-no'><div class='ct-nosign'></div><div><b>{escape(name)} is not a cause.</b> "
                         f"It rises with failures only because it follows {escape(src)}. Changing it does nothing."
                         f"</div></div>")
    if fix:
        kind = {"fix": "", "partial": " warn", "no_action": " ok"}.get(fix_kind, "")
        icon = {"fix": "!", "partial": "!", "no_action": "✓"}.get(fix_kind, "!")
        sub = {"fix": "Smallest fix.", "partial": "No setting change within safe limits is enough.",
               "no_action": "Risk is within target."}.get(fix_kind, "")
        if fix_risk is not None:
            sub += f" Failure rate {pct(risk)} to {pct(fix_risk)}."
        parts.append(f"<div class='ct-must{kind}'><div class='ct-mcirc{kind}'>{icon}</div>"
                     f"<div><div class='t'>{escape(fix)}</div><div class='s'>{escape(sub)}</div></div></div>")
    parts.append("</div>")
    return "".join(parts)


def strip(cells: list[tuple[str, str, str, str]]) -> str:
    """cells: (label, big value, detail, colour)."""
    out = ["<div class='ct-strip'>"]
    for label, value, detail, color in cells:
        out.append(f"<div class='ct-cell'><div class='l'>{escape(label)}</div>"
                   f"<div class='b' style='color:{color}'>{escape(value)}</div>"
                   f"<div class='d'>{escape(detail)}</div></div>")
    out.append("</div>")
    return "".join(out)


def note(text: str) -> str:
    return f"<div class='ct-note'>{escape(text)}</div>"


# (prefix, chip text, chip background, chip text colour)
ROW_TONES = [("Predicted", "Forecast", PLATE, BLACK), ("Hidden cause", "Unmeasured cause", YELLOW, BLACK),
             ("Recommended", "Do this", BLUE, "#fff"), ("Best available", "Stop-gap", YELLOW, BLACK),
             ("Alternatives", "Alternatives", PLATE, BLACK), ("No combination", "Limit", RED, "#fff"),
             ("Root cause", "Root cause", RED, "#fff"), ("Not worth changing", "Not a cause", "#fff", RED),
             ("No action", "Safe", GREEN, "#fff"), ("Confidence", "Confidence", PLATE, BLACK),
             ("Limit", "Limit", YELLOW, BLACK), ("Passed", "Passed", GREEN, "#fff"), ("Not met", "Not met", RED, "#fff")]


def explanation_rows(lines: list[str]) -> str:
    out = ["<div class='ct-rows'>"]
    for line in lines:
        key, bg, fg, text = "Note", PLATE, BLACK, line
        for prefix, k, b, f in ROW_TONES:
            if line.startswith(prefix):
                key, bg, fg = k, b, f
                text = line.split(": ", 1)[1] if ": " in line and line.index(": ") < 40 else line
                if prefix in ("Predicted", "No combination", "No action"):
                    text = line
                text = text[:1].upper() + text[1:]
                break
        out.append(f"<div class='ct-row'><div class='k' style='background:{bg};color:{fg}'>{escape(key)}</div>"
                   f"<div class='t'>{escape(text)}</div></div>")
    out.append("</div>")
    return "".join(out)


def fix_panel(status: str, action: str, risk_now: float, risk_after: float | None, target: float) -> str:
    title = {"fix": action, "partial": f"Call maintenance. Stop-gap: {action.lower()}" if action else "Call maintenance",
             "no_action": "No change needed"}[status]
    color = {"fix": BLUE, "partial": RED, "no_action": GREEN}[status]
    top = max(risk_now, risk_after or 0, target, 0.05) * 1.15

    def track(label, value, c):
        return (f"<div class='ct-track'><span class='lab'>{label}</span><div class='bar'>"
                f"<div class='fill' style='width:{value / top * 100:.1f}%;background:{c}'></div></div>"
                f"<span class='num' style='color:{c}'>{pct(value)}</span></div>")
    rows = [track("Now", risk_now, RED if risk_now > target else GREEN)]
    if risk_after is not None:
        rows.append(track("After fix", risk_after, GREEN if risk_after <= target else "#B58F00"))
    rows.append(track("Target", target, GREY))
    return f"<div><div class='ct-big' style='color:{color}'>{escape(title)}</div>{''.join(rows)}</div>"


def grade_badge(grade: str) -> str:
    bg, fg = {"High": (GREEN, "#fff"), "Medium": (YELLOW, BLACK), "Low": (RED, "#fff")}[grade]
    return f"<span class='ct-grade' style='background:{bg};color:{fg}'>Confidence: {grade}</span>"


# ---------------------------------------------------------------- plotly styling
def style(fig, height: int = 320, title: str | None = None, legend: bool = True):
    fig.update_layout(
        height=height, paper_bgcolor=PLATE, plot_bgcolor=PLATE,
        font=dict(family="Fira Sans, system-ui, sans-serif", color=GREY, size=12),
        title=dict(text=title.upper() if title else None,
                   font=dict(family="Anton, Arial Narrow, sans-serif", size=19, color=BLACK),
                   x=0.01, xanchor="left") if title else None,
        margin=dict(l=14, r=14, t=56 if title else 14, b=12), showlegend=legend,
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=BLACK), orientation="h", y=-0.18),
        colorway=[BLUE, RED, "#B58F00", BLACK, GREEN, GREY],
        hoverlabel=dict(bgcolor="#fff", bordercolor=SOFT, font=dict(color=BLACK, family="Fira Sans")),
    )
    fig.update_xaxes(gridcolor="#ECE8E1", zerolinecolor=LINE, linecolor=SOFT, tickfont=dict(color=GREY), automargin=True,
                     title_standoff=12)
    fig.update_yaxes(gridcolor="#ECE8E1", zerolinecolor=LINE, linecolor=SOFT, tickfont=dict(color=GREY), automargin=True,
                     title_standoff=10)
    return fig
