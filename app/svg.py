"""Hand-drawn SVG visuals in the safety-signage style (no chart library needed).

mimic()     : a control-room 'mimic' of biscuit line 1. The machines, a tag plate per
              sensor with its live value, and the twin's answer drawn ON the machines:
              cause path in red, unmeasured cause in yellow, decoy with a prohibition
              sign, the fix as a blue mandatory-action tag. Biscuits leave the oven
              burnt in proportion to the predicted failure rate.
cause_map() : the learned cause-and-effect map as sign plates and arrows.
Every function returns ONE line of markup (Markdown would treat indented lines as code).
"""
from __future__ import annotations

import math
from html import escape

from app.theme import (BLACK, BLUE, EDGE, GREEN, GREY, NAMES, ORANGE, PLATE, PURPLE, RED, SOFT, STAGE, TEAL,
                       UNITS, YELLOW, pct)

DARK_YELLOW = "#B58F00"
BISCUIT, BURNT = "#E2A54A", "#3B1A0C"

MIMIC_CSS = f"""<style>
.mm-wrap {{ background-color:#fff; border:1px solid {SOFT}; border-radius:16px; padding:12px 14px 6px; margin: 6px 0 4px; }}
.mm-head {{ display:flex; justify-content:space-between; align-items:baseline; gap:12px; flex-wrap:wrap; padding: 2px 6px 0; }}
.mm-head h3 {{ font-family:'Anton','Arial Narrow',sans-serif; font-weight:400; font-size:1.55rem; margin:0; text-transform:uppercase; }}
.mm-key {{ display:flex; gap:16px; flex-wrap:wrap; font-size:.86rem; font-family:'Fira Sans',sans-serif; }}
.mm-key span {{ display:inline-flex; align-items:center; gap:6px; }}
.mm-key i {{ display:inline-block; width:14px; height:14px; border:2px solid {EDGE}; border-radius:3px; }}
.mm svg {{ width:100%; height:auto; display:block; }}
.mm text {{ font-family:'Fira Sans',system-ui,sans-serif; }}
.mm .lab {{ font-size:13px; font-weight:700; fill:{BLACK}; }}
.mm .val {{ font-family:'Anton','Arial Narrow',sans-serif; font-size:25px; fill:{BLACK}; }}
.mm .sm {{ font-size:11.5px; fill:{GREY}; font-weight:600; }}
.mm .eq {{ font-family:'Anton','Arial Narrow',sans-serif; font-size:15px; fill:{BLACK}; letter-spacing:.5px; }}
.mm .big {{ font-family:'Anton','Arial Narrow',sans-serif; font-size:46px; fill:#fff; }}
.mm .bang {{ font-family:'Anton','Arial Narrow',sans-serif; font-size:15px; fill:{BLUE}; }}
.mm .nm {{ font-family:'Anton','Arial Narrow',sans-serif; font-size:20px; letter-spacing:.3px; }}
.mm .belt {{ stroke-dasharray: 14 10; animation: mm-belt 1.2s linear infinite; }}
.mm .rot {{ transform-box: fill-box; transform-origin: center; animation: mm-rot 1.6s linear infinite; }}
.mm .rot.slow {{ animation-duration: 3.2s; }}
.mm .flow {{ animation: mm-flow 9s linear infinite; }}
.mm .pulse {{ animation: mm-pulse 1.4s ease-in-out infinite; }}
.mm .flowline {{ stroke-dasharray: 12 7; animation: mm-flowline .9s linear infinite; }}
.mm .glint {{ animation: mm-glint 5s ease-in-out infinite; }}
.mm .shimmer {{ animation: mm-shimmer 1.8s ease-in-out infinite; }}
.mm .shimmer.b {{ animation-delay: .6s; }} .mm .shimmer.c {{ animation-delay: 1.2s; }}
@keyframes mm-flowline {{ to {{ stroke-dashoffset: -38; }} }}
@keyframes mm-glint {{ 0%, 50% {{ transform: translateX(0); }} 90%, 100% {{ transform: translateX(380px); }} }}
@keyframes mm-shimmer {{ 0% {{ transform: translateY(0); opacity: 0; }} 30% {{ opacity: .9; }} 100% {{ transform: translateY(-26px); opacity: 0; }} }}
@keyframes mm-belt {{ to {{ stroke-dashoffset: -24; }} }}
@keyframes mm-rot {{ to {{ transform: rotate(360deg); }} }}
@keyframes mm-flow {{ from {{ transform: translateX(0); }} to {{ transform: translateX(120px); }} }}
@keyframes mm-pulse {{ 50% {{ opacity: .55; }} }}
@media (prefers-reduced-motion: reduce) {{ .mm .belt, .mm .rot, .mm .flow, .mm .pulse, .mm .flowline, .mm .glint, .mm .shimmer {{ animation: none; }} }}
</style>"""

# Tag plates: var -> (x, y) top-left; anchor point on the machine for the leader line.
TAG_W, TAG_H = 150, 64
TAGS = {
    "humidity": ((20, 14), (95, 112)),
    "mixer_speed": ((182, 14), (128, 132)),
    "dough_moisture": ((344, 14), (262, 236)),
    "oven_temp": ((506, 14), (560, 120)),
    "fan_speed": ((668, 14), (743, 84)),
    "core_temp": ((870, 14), (872, 236)),
    "grid_voltage": ((150, 322), (160, 300)),
    "motor_current": ((312, 322), (350, 300)),
    "vibration": ((474, 322), (395, 270)),
}


def _fmt(var, value):
    if value is None:
        return "-"
    digits = 0 if abs(value) >= 100 else 1 if abs(value) >= 10 else 2
    return f"{value:.{digits}f}"


def _tag(var, x, y, value, state, extra=""):
    """state: normal | abnormal | cause | hidden | decoy"""
    fill, stroke, sw = "#fff", "#9AA0A8", 2
    if state == "abnormal":
        stroke, sw = RED, 4
    if state == "cause":
        fill, stroke, sw = "#FBE3E6", RED, 5
    if state == "hidden":
        fill, stroke, sw = YELLOW, "#A88400", 3
    unit = UNITS.get(var, "")
    out = [f"<rect x='{x}' y='{y}' width='{TAG_W}' height='{TAG_H}' rx='9' fill='{fill}' stroke='{stroke}' stroke-width='{sw}'/>",
           f"<rect x='{x + 3}' y='{y + 3}' width='{TAG_W - 6}' height='{TAG_H / 2 - 3}' rx='7' fill='rgba(255,255,255,.45)'/>",
           (f"<rect x='{x + 2}' y='{y + 2}' width='7' height='{TAG_H - 4}' rx='3.5' fill='{STAGE.get(var, GREY)}'/>"
            if state in ("normal", "decoy") else ""),
           f"<text class='lab' x='{x + 15}' y='{y + 20}'>{escape(NAMES.get(var, var))}</text>",
           f"<text class='val' x='{x + 15}' y='{y + 52}'>{_fmt(var, value)}</text>",
           f"<text class='sm' x='{x + TAG_W - 12}' y='{y + 51}' text-anchor='end'>{escape(unit)}</text>"]
    if state == "decoy":
        cx, cy = x + TAG_W - 20, y + 20
        out.append(f"<circle cx='{cx}' cy='{cy}' r='12' fill='#fff' stroke='{RED}' stroke-width='3'/>"
                   f"<line x1='{cx - 8}' y1='{cy + 8}' x2='{cx + 8}' y2='{cy - 8}' stroke='{RED}' stroke-width='3'/>")
    if state == "hidden":
        out.append(_triangle(x + TAG_W - 22, y + 8, 18))
    return "".join(out) + extra


def _triangle(x, y, s):
    return (f"<polygon points='{x},{y + s} {x + s / 2},{y} {x + s},{y + s}' fill='{BLACK}'/>"
            f"<text x='{x + s / 2}' y='{y + s - 3}' text-anchor='middle' font-size='{s * .62:.0f}' font-weight='800' fill='{YELLOW}'>!</text>")


def _fix_badge(x, y, text):
    w = 18 + 8.2 * len(text)
    return (f"<g><rect x='{x}' y='{y}' width='{w + 34:.0f}' height='30' rx='15' fill='{BLUE}' stroke='{EDGE}' stroke-width='3'/>"
            f"<circle cx='{x + 16}' cy='{y + 15}' r='10' fill='#fff'/><text class='bang' x='{x + 16}' y='{y + 20}' text-anchor='middle'>!</text>"
            f"<text x='{x + 32}' y='{y + 20}' font-size='14' font-weight='800' fill='#fff'>{escape(text)}</text></g>")


def mimic(status: dict, chain: dict, rec, decoys: list[dict], target: float) -> str:
    cur, z = status["current"], status["z"]
    risk = status["risk_next30"]
    chain_vars = [n["var"] for n in chain["nodes"] if n["var"] != "failure"]
    hidden = set(status["hidden"])
    unmeasured_on = chain_vars[0] if chain.get("unmeasured") and chain_vars else None
    decoy_vars = {d["var"] for d in decoys if any(a in chain_vars for a in d["driven_by"])}
    fix_do = rec.best.do if (rec is not None and rec.best is not None) else {}
    failing = risk > target
    oven_hot = "oven_temp" in chain_vars or abs(z.get("oven_temp", 0)) >= 2
    shaking = "vibration" in chain_vars

    s = ["<svg viewBox='0 0 1200 400' xmlns='http://www.w3.org/2000/svg' role='img' "
         "aria-label='Diagram of biscuit line 1 with live sensor values and the cause of failure highlighted'>"]
    s.append(f"<defs><marker id='mmA' viewBox='0 0 10 10' refX='8' refY='5' markerWidth='6' markerHeight='6' orient='auto'>"
             f"<path d='M0,0 L10,5 L0,10 z' fill='{RED}'/></marker></defs>")
    # floor
    s.append(f"<line x1='10' y1='302' x2='1190' y2='302' stroke='{EDGE}' stroke-width='2.5'/>")
    s.append("".join(f"<line x1='{x}' y1='302' x2='{x - 14}' y2='316' stroke='#B5B0A6' stroke-width='2'/>"
                     for x in range(30, 1190, 26)))

    # --- leader lines (drawn first, under machines and tags)
    for var, ((tx, ty), (ax, ay)) in TAGS.items():
        on_path = var in chain_vars
        bx, by = tx + TAG_W / 2, (ty + TAG_H if ty < 200 else ty)
        color, width, dash = (RED, 3.5, "class='flowline'") if on_path else (GREY, 2, "stroke-dasharray='5 5'")
        s.append(f"<polyline points='{ax},{ay} {ax},{(by + ay) / 2:.0f} {bx},{(by + ay) / 2:.0f} {bx},{by}' fill='none' "
                 f"stroke='{color}' stroke-width='{width}' {dash}/><circle cx='{ax}' cy='{ay}' r='4' fill='{color}'/>")

    # --- mixer
    s.append(f"<rect x='60' y='112' width='110' height='120' rx='14' fill='#CCF1EE' stroke='{TEAL}' stroke-width='3'/>"
             "<rect x='64' y='116' width='102' height='50' rx='11' fill='rgba(255,255,255,.55)'/>")
    s.append(f"<g class='rot slow'><line x1='88' y1='162' x2='142' y2='162' stroke='{EDGE}' stroke-width='5'/>"
             f"<line x1='115' y1='135' x2='115' y2='189' stroke='{EDGE}' stroke-width='5'/></g>")
    s.append(f"<circle cx='115' cy='162' r='7' fill='{BLACK}'/>")
    s.append(f"<path d='M150 232 L150 246 L215 246' fill='none' stroke='{EDGE}' stroke-width='3'/>")
    s.append(f"<line x1='75' y1='232' x2='75' y2='302' stroke='{EDGE}' stroke-width='3'/>"
             f"<line x1='155' y1='232' x2='155' y2='302' stroke='{EDGE}' stroke-width='3'/>")
    s.append("<text class='eq' x='115' y='224' text-anchor='middle'>MIXER</text>")

    # --- conveyor belt + rollers
    s.append(f"<rect x='205' y='248' width='860' height='16' rx='8' fill='#C9D6EA' stroke='#5C6F8F' stroke-width='3'/>")
    s.append(f"<line class='belt' x1='213' y1='248' x2='1057' y2='248' stroke='{EDGE}' stroke-width='3'/>")
    for x in (215, 1055):
        s.append(f"<circle cx='{x}' cy='256' r='13' fill='{PLATE}' stroke='{EDGE}' stroke-width='3'/>"
                 f"<g class='rot'><line x1='{x - 9}' y1='256' x2='{x + 9}' y2='256' stroke='{EDGE}' stroke-width='3'/></g>")
    for x in range(300, 1040, 120):
        s.append(f"<line x1='{x}' y1='264' x2='{x}' y2='302' stroke='{EDGE}' stroke-width='3'/>")

    # --- biscuits: raw before the oven, baked (some burnt) after it
    n_after = 7
    burnt = min(n_after, round(risk * n_after * 1.6)) if failing else 0
    raw = "".join(f"<ellipse cx='{x}' cy='241' rx='15' ry='6' fill='#F3E3C3' stroke='{EDGE}' stroke-width='2'/>"
                  for x in range(250, 470, 60))
    s.append(f"<g class='flow'>{raw}</g>")
    baked = []
    for i, x in enumerate(range(850, 1060, 30)):
        col = BURNT if i < burnt else BISCUIT
        baked.append(f"<ellipse cx='{x}' cy='241' rx='12' ry='6' fill='{col}' stroke='{EDGE}' stroke-width='2'/>")
    s.append("".join(baked))

    # --- tunnel oven
    oven_stroke = RED if oven_hot else BLACK
    s.append(f"<rect x='480' y='120' width='340' height='122' rx='10' fill='#E9E5DC' stroke='{oven_stroke}' stroke-width='{6 if oven_hot else 4}'/>")
    s.append(f"<rect x='500' y='145' width='300' height='56' rx='6' fill='#2B3038'/>")
    glow = RED if oven_hot else "#F2A100"
    for i, x in enumerate(range(520, 800, 40)):
        s.append(f"<path class='{'pulse' if oven_hot else ''}' d='M{x} 199 q8 -22 0 -40 q16 16 10 40 z' fill='{glow}'/>")
    s.append("<clipPath id='mmwin'><rect x='500' y='145' width='300' height='56' rx='6'/></clipPath>"
             "<g clip-path='url(#mmwin)'><polygon points='520,145 548,145 520,201 492,201' fill='rgba(255,255,255,.16)'/>"
             "<g class='glint'><polygon points='470,145 486,145 458,201 442,201' fill='rgba(255,255,255,.35)'/></g></g>")
    if oven_hot:
        s.append("".join(f"<path class='shimmer {c}' d='M{x} 116 q-6 -8 0 -16 q6 -8 0 -16' fill='none' stroke='{RED}' "
                         f"stroke-width='3' stroke-linecap='round' opacity='0'/>" for x, c in ((540, ''), (600, 'b'), (800, 'c'))))
    s.append(f"<rect x='480' y='242' width='16' height='60' fill='{EDGE}'/><rect x='804' y='242' width='16' height='60' fill='{EDGE}'/>")
    s.append("<text class='eq' x='650' y='228' text-anchor='middle'>TUNNEL OVEN</text>")
    # core-temp probe at oven exit
    s.append(f"<line x1='872' y1='200' x2='872' y2='236' stroke='{EDGE}' stroke-width='3'/><circle cx='872' cy='198' r='6' fill='{BLACK}'/>")

    # --- exhaust fan + duct on the oven roof
    s.append(f"<rect x='734' y='108' width='18' height='14' fill='#FFE3CC' stroke='{ORANGE}' stroke-width='3'/>")
    s.append(f"<circle cx='743' cy='100' r='16' fill='{PLATE}' stroke='{EDGE}' stroke-width='3.5'/>")
    blades = "".join(f"<path d='M743 100 L{743 + 12 * math.cos(a):.1f} {100 + 12 * math.sin(a):.1f} "
                     f"L{743 + 12 * math.cos(a + .6):.1f} {100 + 12 * math.sin(a + .6):.1f} z' fill='{BLACK}'/>"
                     for a in (0, 2.094, 4.189))
    s.append(f"<g class='rot'>{blades}</g>")

    # --- motor + power feed
    motor_stroke = RED if shaking else BLACK
    s.append(f"<rect x='330' y='268' width='70' height='34' rx='6' fill='#E9E5DC' stroke='{motor_stroke}' stroke-width='{6 if shaking else 4}'/>"
             f"<text class='eq' x='365' y='291' text-anchor='middle'>MOTOR</text>")
    if shaking:
        s.append("".join(f"<path class='pulse' d='M{x} 266 q4 -6 0 -12 q-4 -6 0 -12' fill='none' stroke='{RED}' stroke-width='3'/>"
                         for x in (412, 422)))
    s.append(f"<path d='M160 300 L160 285 L330 285' fill='none' stroke='{EDGE}' stroke-width='3'/>")
    s.append(f"<polygon points='166,270 156,286 164,286 158,298 172,280 164,280 170,270' fill='{YELLOW}' stroke='{EDGE}' stroke-width='1.5'/>")

    # --- QC station + failure plate
    fail_fill = RED if failing else GREEN
    s.append(f"<rect x='1072' y='150' width='118' height='152' rx='12' fill='{fail_fill}' stroke='{'#8E0B20' if failing else '#145536'}' stroke-width='3'/>"
             "<rect x='1076' y='154' width='110' height='68' rx='9' fill='rgba(255,255,255,.16)'/>")
    s.append(f"<text x='1131' y='176' text-anchor='middle' font-size='13' font-weight='800' fill='#fff'>QC: failure rate</text>"
             f"<text class='big' x='1131' y='228' text-anchor='middle'>{pct(risk)}</text>"
             f"<text x='1131' y='250' text-anchor='middle' font-size='12' font-weight='600' fill='#fff'>next 30 min</text>"
             f"<text x='1131' y='284' text-anchor='middle' font-size='12' font-weight='800' fill='#fff'>"
             f"{'LINE FAILING' if failing else 'LINE SAFE'}</text>")

    # --- cause path arrow onto the failure plate
    if chain_vars:
        last = chain_vars[-1]
        (tx, ty), (ax, ay) = TAGS.get(last, ((0, 0), (900, 240)))
        start_x, start_y = (tx + TAG_W, ty + TAG_H / 2) if ty < 200 else (tx + TAG_W, ty + TAG_H / 2)
        s.append(f"<path d='M{start_x} {start_y} C {start_x + 60} {start_y}, 1131 {start_y if ty < 200 else 330}, 1131 "
                 f"{148 if ty < 200 else 304}' class='flowline' fill='none' stroke='{RED}' stroke-width='3' marker-end='url(#mmA)'/>")

    # --- tag plates on top
    for var, ((tx, ty), _) in TAGS.items():
        if var == unmeasured_on and var in hidden:
            state = "hidden"
        elif var in chain_vars:
            state = "cause"
        elif var in decoy_vars:
            state = "decoy"
        elif abs(z.get(var, 0)) >= 2:
            state = "abnormal"
        else:
            state = "normal"
        extra = ""
        if var in fix_do:
            extra = _fix_badge(tx + 6, ty + TAG_H + 6 if ty < 200 else ty - 36, f"change {fix_do[var]:+.0%}")
        s.append(_tag(var, tx, ty, cur.get(var), state, extra))

    # unmeasured cause not tied to a hidden flag (e.g. equipment wear): caution mark on the machine
    if chain.get("unmeasured") and unmeasured_on and unmeasured_on not in hidden:
        mx, my = (296, 302) if unmeasured_on == "vibration" else TAGS.get(unmeasured_on, ((0, 0), (600, 120)))[1]
        s.append(f"<g>{_triangle(mx - 4, my - 30, 30)}</g>")
    s.append("</svg>")

    key = ("<div class='mm-key'>"
           f"<span><i style='background:#FBE3E6;border-color:{RED}'></i>on the cause path</span>"
           f"<span><i style='background:{YELLOW}'></i>unmeasured cause</span>"
           f"<span><i style='background:#fff;border-color:{RED};border-radius:50%'></i>not a cause</span>"
           f"<span><i style='background:{BLUE}'></i>change this</span></div>")
    return (f"{MIMIC_CSS}<div class='mm-wrap'><div class='mm-head'><h3>Line 1, live</h3>{key}</div>"
            f"<div class='mm'>{''.join(s)}</div></div>")


# ===================================================================== cause map
MAP_POS = {  # column layout, x in 0..4, y in rows
    "humidity": (0, 0), "mixer_speed": (0, 1), "recipe_B": (0, 2), "oven_temp": (0, 3.2),
    "conveyor_speed": (0, 4.4), "grid_voltage": (0, 5.6),
    "dough_moisture": (1.35, 1), "fan_speed": (1.35, 4.05), "motor_current": (1.35, 5.3),
    "core_temp": (2.7, 2.2), "vibration": (2.7, 5.3), "failure": (4, 3.7),
}
NODE_W, NODE_H = 170, 58


def _map_xy(v):
    cx, cy = MAP_POS.get(v, (2, 6.2))
    return 40 + NODE_W / 2 + cx * 255, 34 + NODE_H / 2 + cy * 92


def _clip(x0, y0, x1, y1, pad=6):
    """Point where the segment from the centre (x0,y0) toward (x1,y1) leaves the node box."""
    dx, dy = x1 - x0, y1 - y0
    if dx == 0 and dy == 0:
        return x0, y0
    tx = (NODE_W / 2 + pad) / abs(dx) if dx else math.inf
    ty = (NODE_H / 2 + pad) / abs(dy) if dy else math.inf
    t = min(tx, ty)
    return x0 + dx * t, y0 + dy * t


def cause_map(edges, roles: dict, variables: list[str], title: str, show_stability: bool = True) -> str:
    """edges: DataFrame with cause, effect, lag, strength, (stability), (status)."""
    W, H = 40 + 4 * 255 + NODE_W + 40, 34 + 5.75 * 92 + NODE_H
    colors = {"correct": GREEN, "false": RED, "missed": "#A8A39A", "found": EDGE}
    s = [f"<svg viewBox='0 0 {W:.0f} {H:.0f}' xmlns='http://www.w3.org/2000/svg' role='img' aria-label='{escape(title)}'>",
         "<defs>" + "".join(
             f"<marker id='cm{k}' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='5' markerHeight='5' orient='auto'>"
             f"<path d='M0,0 L10,5 L0,10 z' fill='{c}'/></marker>" for k, c in colors.items()) + "</defs>"]
    labels = []
    for r in edges.itertuples():
        status = getattr(r, "status", "found")
        x0, y0 = _map_xy(r.cause)
        x1, y1 = _map_xy(r.effect)
        sx, sy = _clip(x0, y0, x1, y1)
        ex, ey = _clip(x1, y1, x0, y0, pad=10)
        width = 2 if status == "missed" else 2 + 5 * min(abs(r.strength), 0.8)
        dash = " stroke-dasharray='8 6'" if status == "missed" else ""
        s.append(f"<line x1='{sx:.1f}' y1='{sy:.1f}' x2='{ex:.1f}' y2='{ey:.1f}' stroke='{colors.get(status, BLACK)}' "
                 f"stroke-width='{width:.1f}'{dash} marker-end='url(#cm{status if status in colors else 'found'})'/>")
        text = f"{r.lag} min"
        stab = getattr(r, "stability", float("nan"))
        if show_stability and stab == stab:
            text += f" · {stab:.0%}"
        mx, my = sx + (ex - sx) * 0.5, sy + (ey - sy) * 0.5
        w = 7.2 * len(text) + 12
        labels.append(f"<rect x='{mx - w / 2:.1f}' y='{my - 11:.1f}' width='{w:.1f}' height='22' rx='11' fill='#fff' "
                      f"stroke='#B5B0A6' stroke-width='1.5'/><text x='{mx:.1f}' y='{my + 4.5:.1f}' text-anchor='middle' "
                      f"font-size='12' font-weight='700' fill='{BLACK}'>{escape(text)}</text>")
    for v in variables:
        cx, cy = _map_xy(v)
        x, y = cx - NODE_W / 2, cy - NODE_H / 2
        role = roles.get(v, "sensor / outside")
        if role == "outcome":
            body = f"<rect x='{x}' y='{y}' width='{NODE_W}' height='{NODE_H}' rx='10' fill='{RED}' stroke='#8E0B20' stroke-width='3'/>"
            tc, sub = "#fff", "outcome"
        else:
            stripe = {"setting": BLUE, "setting, no path to failure": RED}.get(role, STAGE.get(v, GREY))
            tint = {"setting": "#E3EEFF", "setting, no path to failure": "#FFFFFF"}.get(
                role, {TEAL: "#D8F5F2", ORANGE: "#FFE8D6", PURPLE: "#ECE4FD"}.get(STAGE.get(v), "#F2F2F2"))
            body = (f"<rect x='{x}' y='{y}' width='{NODE_W}' height='{NODE_H}' rx='10' fill='{tint}' "
                    f"stroke='#9AA0A8' stroke-width='2'/><rect x='{x + 3}' y='{y + 3}' width='10' height='{NODE_H - 6}' rx='4' fill='{stripe}'/>")
            tc = BLACK
            sub = {"setting": "setting you can change", "setting, no path to failure": "no path to failure"}.get(role, "sensor / outside")
        s.append(body + f"<text class='nm' x='{x + 24}' y='{y + 27}' style='fill:{tc}'>"
                 f"{escape(NAMES.get(v, v).upper())}</text><text x='{x + 24}' y='{y + 46}' font-size='12' font-weight='600' "
                 f"style='fill:{tc if role == 'outcome' else GREY}'>{escape(sub)}</text>")
        if role == "setting, no path to failure":
            ix, iy = x + NODE_W - 22, y + NODE_H / 2
            s.append(f"<circle cx='{ix}' cy='{iy}' r='12' fill='#fff' stroke='{RED}' stroke-width='3'/>"
                     f"<line x1='{ix - 8}' y1='{iy + 8}' x2='{ix + 8}' y2='{iy - 8}' stroke='{RED}' stroke-width='3'/>")
    s.extend(labels)
    s.append("</svg>")
    return (f"{MIMIC_CSS}<div class='mm-wrap'><div class='mm-head'><h3>{escape(title)}</h3></div>"
            f"<div class='mm'>{''.join(s)}</div></div>")
