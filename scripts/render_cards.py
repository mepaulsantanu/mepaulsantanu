#!/usr/bin/env python3
"""Render the animated SVG cards for the mepaulsantanu profile README.

Reads data/contributions.json, data/repos.json and data/portrait.json,
writes every card into cards/.

STATIC=1 python scripts/render_cards.py  -> final frame only (for screenshots)
"""
import base64
import datetime as dt
import json
import os
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CARDS = ROOT / "cards"
FONTS = ROOT / "fonts"
STATIC = os.environ.get("STATIC") == "1"

# Colours from mepaulsantanu.github.io ("The Series")
BG = "#07080a"
PANEL = "#101216"
CARD = "#15171c"
LINE = "#23262d"
TEXT = "#f2f3f5"
MUTED = "#9fa3ad"
HOT = "#ff2a3d"
HOT2 = "#ff6a3d"
TEAL = "#19c3b4"

FONT_FILES = {
    "Anton": ("anton.woff", 400),
    "Space Mono": ("spacemono-400.woff", 400),
    "Space Mono Bold": ("spacemono-700.woff", 700),
    "Inter": ("inter-400.woff", 400),
    "Inter SemiBold": ("inter-600.woff", 600),
}
_font_cache = {}


def font_face(names):
    css = []
    for n in names:
        file, weight = FONT_FILES[n]
        b64 = base64.b64encode((FONTS / file).read_bytes()).decode()
        family = n.replace(" Bold", "").replace(" SemiBold", "")
        css.append(
            f"@font-face{{font-family:'{family}';font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(css)


def text_width(s, name, size, spacing=0.0):
    """Advance width of s in px, measured from the embedded font."""
    if name not in _font_cache:
        f = TTFont(FONTS / FONT_FILES[name][0])
        _font_cache[name] = (f.getBestCmap(), f["hmtx"].metrics, f["head"].unitsPerEm)
    cmap, hmtx, upm = _font_cache[name]
    w = 0
    for ch in s:
        g = cmap.get(ord(ch))
        w += hmtx[g][0] if g else upm * 0.5
    return w / upm * size + spacing * max(len(s) - 1, 0)


def wrap(s, name, size, max_w, max_lines=2):
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_width(trial, name, size) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while text_width(lines[-1] + "…", name, size) > max_w:
            lines[-1] = lines[-1].rsplit(" ", 1)[0]
        lines[-1] += "…"
    return lines


BASE_CSS = """
.a{animation-fill-mode:both;animation-timing-function:cubic-bezier(.2,.8,.2,1)}
@keyframes rise{from{opacity:0;transform:translateY(28px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes pop{0%{opacity:0;transform:scale(.2)}70%{opacity:1;transform:scale(1.25)}100%{opacity:1;transform:scale(1)}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes growx{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes pulse{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.35;transform:scale(.7)}}
@keyframes ring{0%{opacity:.7;transform:scale(.2)}80%,100%{opacity:0;transform:scale(1.6)}}
@keyframes nudge{0%,60%,100%{transform:none}75%{transform:translateX(6px)}}
@keyframes swing{0%{opacity:0;transform:translateY(120px) rotate(-9deg)}60%{opacity:1;transform:translateY(-10px) rotate(2deg)}80%{transform:translateY(3px) rotate(-.6deg)}100%{opacity:1;transform:none}}
@keyframes sweep{0%,70%{transform:translateX(-140%)}100%{transform:translateX(260%)}}
.fb{transform-box:fill-box}
@media (prefers-reduced-motion:reduce){
  *{animation:none!important}
  .motion{display:none}
  .final{visibility:visible!important}
}
"""


def svg(w, h, body, fonts, extra_css="", title=""):
    css = font_face(fonts) + BASE_CSS + extra_css
    if STATIC:
        css += "*{animation:none!important}.motion{display:none}.final{visibility:visible!important}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title><style>{css}</style>{body}</svg>"
    )


def anim(name, dur, delay, extra=""):
    return f'class="a {extra}" style="animation-name:{name};animation-duration:{dur}s;animation-delay:{delay:.3f}s"'


def countup(x, y, final, prefix="", suffix="", begin=0.0, frames=18, step=0.045, attrs=""):
    """Number that counts up from zero. SMIL <set> frames, one text per value."""
    out = []
    if not STATIC and isinstance(final, int) and final > 0:
        vals = sorted({round(final * (i / frames) ** 0.6) for i in range(frames)} - {final})
        out.append('<g class="motion">')
        for i, v in enumerate(vals):
            t0 = begin + i * step
            out.append(
                f'<text x="{x}" y="{y}" {attrs} visibility="hidden">{prefix}{v}{escape(suffix)}'
                f'<set attributeName="visibility" to="visible" begin="{t0:.3f}s" dur="{step:.3f}s"/></text>'
            )
        out.append("</g>")
        end = begin + len(vals) * step
        out.append(
            f'<text class="final" x="{x}" y="{y}" {attrs} visibility="hidden">{prefix}{final}{escape(suffix)}'
            f'<set attributeName="visibility" to="visible" begin="{end:.3f}s" fill="freeze"/></text>'
        )
    else:
        out.append(f'<text x="{x}" y="{y}" {attrs}>{prefix}{final}{escape(suffix)}</text>')
    return "".join(out)


# ---------------------------------------------------------------- data
def load_days():
    raw = json.loads((DATA / "contributions.json").read_text())
    days = [(dt.date.fromisoformat(d["date"]), int(d["count"])) for d in raw["days"]]
    days.sort()
    return days


def stats(days):
    total = sum(c for _, c in days)
    active = sum(1 for _, c in days if c)
    best_day = max(days, key=lambda d: (d[1], d[0]))
    longest = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    for i, (_, c) in enumerate(reversed(days)):
        if c:
            current += 1
        elif i == 0:
            continue  # today not committed yet does not break the streak
        else:
            break
    first = next((d for d, c in days if c), None)
    return dict(total=total, active=active, best_day=best_day, longest=longest,
                current=current, first=first)


# ---------------------------------------------------------------- hero
# level 0-9 -> glyph. Dark hair and suit get dense glyphs (drawn red) so the
# silhouette reads on a black card; skin and shirt go brighter = denser.
GLYPH = "@%#-=+*#%@"


def portrait_rows():
    p = json.loads((DATA / "portrait.json").read_text())
    rows = p["rows"]
    h, w = len(rows), len(rows[0])
    bg = [[False] * w for _ in range(h)]
    stack = [(y, x) for y in range(h) for x in (0, w - 1)] + [(0, x) for x in range(w)]
    while stack:  # flood-fill the light studio background from the edges
        y, x = stack.pop()
        if 0 <= y < h and 0 <= x < w and not bg[y][x] and 7 <= rows[y][x] <= 8:
            bg[y][x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    out = []
    for y in range(h):
        line = []
        for x in range(w):
            v = rows[y][x]
            line.append((" ", -1) if bg[y][x] else (GLYPH[v], v))
        while line and line[-1][0] == " ":
            line.pop()
        out.append(line)
    return out


def tone(v):
    # dark hair and suit in deep red, skin in grey, highlights in white
    return None if v < 0 else ("#5e0f19", "#8f1626", "#b51c2c")[v] if v <= 2 else "#6b6f78" if v <= 4 else MUTED if v <= 6 else TEXT


def portrait_text(line):
    spans, cur, buf = [], None, ""
    for ch, v in line:
        c = tone(v) if ch != " " else cur
        if c != cur and buf:
            spans.append((cur, buf)); buf = ""
        cur = c; buf += ch
    if buf:
        spans.append((cur, buf))
    return "".join(f'<tspan fill="{c or MUTED}">{escape(t)}</tspan>' for c, t in spans)


def hero(s):
    W, H = 1000, 470
    body = [f'<defs>'
            f'<radialGradient id="glow" cx="78%" cy="40%" r="60%"><stop offset="0" stop-color="{HOT}" stop-opacity=".22"/>'
            f'<stop offset="1" stop-color="{HOT}" stop-opacity="0"/></radialGradient>'
            f'<linearGradient id="fadeb" x1="0" y1="0" x2="0" y2="1"><stop offset=".72" stop-color="{BG}" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="{BG}"/></linearGradient>'
            f'<linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="420" y2="0">'
            f'<stop offset="0" stop-color="{HOT}"/><stop offset=".42" stop-color="{HOT2}"/>'
            f'<stop offset=".5" stop-color="#ffd2c4"/><stop offset=".58" stop-color="{HOT2}"/><stop offset="1" stop-color="{HOT}"/>'
            + ("" if STATIC else
               '<animateTransform attributeName="gradientTransform" type="translate" values="-460 0;460 0;460 0" '
               'keyTimes="0;.45;1" dur="4.5s" begin="1.6s" repeatCount="indefinite"/>')
            + '</linearGradient>'
            f'<linearGradient id="hot" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{HOT}"/><stop offset="1" stop-color="{HOT2}"/></linearGradient>'
            f'<clipPath id="clip"><rect width="{W}" height="{H}" rx="18"/></clipPath></defs>',
            f'<g clip-path="url(#clip)"><rect width="{W}" height="{H}" fill="{BG}"/>'
            f'<rect width="{W}" height="{H}" fill="url(#glow)"/>']

    # portrait, printed row by row
    rows = portrait_rows()
    fs, lh, px, py = 8.9, 10.2, 548, 34
    body.append(f'<g font-family="Space Mono" font-size="{fs}" xml:space="preserve">')
    for i, r in enumerate(rows):
        body.append(f'<text x="{px}" y="{py + i * lh:.1f}" {anim("fade", .25, .25 + i * .035)}>{portrait_text(r)}</text>')
    body.append("</g>")
    body.append(f'<rect x="{px - 10}" y="0" width="{W - px + 10}" height="{H}" fill="url(#fadeb)"/>')

    x = 56
    body.append(f'<g {anim("fade", .6, .05)}><polygon points="{x},62 {x + 11},68.5 {x},75" fill="{HOT}"/>'
                f'<text x="{x + 20}" y="74" font-family="Space Mono" font-weight="700" font-size="13" letter-spacing="3.2" fill="{HOT}">A SANTANU PAUL ORIGINAL</text></g>')
    body.append(f'<text x="{x - 4}" y="206" font-family="Anton" font-size="124" letter-spacing="1" fill="{TEXT}" {anim("rise", .8, .15, "fb")}>SANTANU</text>')
    body.append(f'<text x="{x - 4}" y="330" font-family="Anton" font-size="124" letter-spacing="1" fill="url(#shine)" {anim("rise", .8, .35, "fb")}>PAUL</text>')
    body.append(f'<text x="{x}" y="374" font-family="Space Mono" font-size="15" letter-spacing="2.4" fill="{MUTED}" {anim("fade", .6, .7)}>GROWTH · CREATORS · EVENTS · AI</text>')
    body.append(f'<rect x="{x}" y="392" width="300" height="3" rx="1.5" fill="url(#hot)" style="transform-origin:{x}px 393px;animation-name:growx;animation-duration:.9s;animation-delay:.8s" class="a"/>')

    lines = [("NOW", "MBA Marketing · CHRIST University, Bengaluru"),
             ("ALSO", "Ping Me Entertainment · building Placeo")]
    for j, (k, v) in enumerate(lines):
        yy = 424 + j * 26
        body.append(f'<g {anim("rise", .6, .95 + j * .12, "fb")}>')
        if j == 0:
            body.append(f'<circle cx="{x + 5}" cy="{yy - 5}" r="5" fill="{HOT}" class="a fb" style="transform-origin:center;animation-name:pulse;animation-duration:1.6s;animation-iteration-count:infinite;animation-delay:1.5s"/>')
        else:
            body.append(f'<circle cx="{x + 5}" cy="{yy - 5}" r="5" fill="none" stroke="{MUTED}" stroke-width="1.5"/>')
        body.append(f'<text x="{x + 20}" y="{yy}" font-family="Space Mono" font-weight="700" font-size="12" letter-spacing="2" fill="{TEXT}">{k}</text>'
                    f'<text x="{x + 66}" y="{yy}" font-family="Inter" font-size="15" fill="{MUTED}">{escape(v)}</text></g>')
    body.append(f'</g><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="none" stroke="{LINE}"/>')
    return svg(W, H, "".join(body), ["Anton", "Space Mono", "Space Mono Bold", "Inter"],
               title="Santanu Paul: growth, creators, events, AI")


# ---------------------------------------------------------------- red contribution graph
def level(c, mx):
    if c == 0:
        return 0
    q = c / mx
    return 1 if q <= .25 else 2 if q <= .5 else 3 if q <= .75 else 4


def graph(days, s):
    W, H = 1000, 250
    colors = [CARD, "#4d1119", "#8f1626", "#d4202f", HOT]
    mx = max(c for _, c in days) or 1
    start = days[0][0]
    offset = (start.weekday() + 1) % 7  # GitHub weeks start on Sunday
    cell, gap, gx, gy = 14, 3.2, 52, 86
    body = [f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="{PANEL}" stroke="{LINE}"/>']
    body.append(f'<g {anim("fade", .5, .3)}><text x="40" y="50" font-family="Anton" font-size="30" letter-spacing=".5" fill="{TEXT}">{s["total"]} CONTRIBUTIONS</text>'
                f'<text x="{40 + text_width(str(s["total"]) + " CONTRIBUTIONS", "Anton", 30, .5) + 14}" y="50" font-family="Space Mono" font-size="13" letter-spacing="1.5" fill="{MUTED}">IN THE LAST YEAR</text></g>')
    seen = set()
    for i, (d, c) in enumerate(days):
        idx = i + offset
        wk, dow = divmod(idx, 7)
        x, y = gx + wk * (cell + gap), gy + dow * (cell + gap)
        lv = level(c, mx)
        delay = .45 + wk * .028
        body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="3" fill="{colors[lv]}" '
                    f'class="a fb" style="transform-origin:center;animation-name:pop;animation-duration:.35s;animation-delay:{delay:.3f}s"/>')
        if d.day <= 7 and dow == 0 and (d.year, d.month) not in seen and wk < 52:
            seen.add((d.year, d.month))
            body.append(f'<text x="{x}" y="{gy - 10}" font-family="Space Mono" font-size="11" fill="{MUTED}" {anim("fade", .4, delay)}>{d.strftime("%b").upper()}</text>')
    for dow, lab in ((1, "MON"), (3, "WED"), (5, "FRI")):
        body.append(f'<text x="14" y="{gy + dow * (cell + gap) + 11}" font-family="Space Mono" font-size="10" fill="{MUTED}">{lab}</text>')
    # premiere marker on the first active day
    if s["first"]:
        idx = (s["first"] - start).days + offset
        wk, dow = divmod(idx, 7)
        x = gx + wk * (cell + gap) + cell / 2
        ty = gy + 7 * (cell + gap) + 22
        lbl = f"SEASON 1 PREMIERED · {s['first'].strftime('%d %b %Y').upper()}"
        tw = text_width(lbl, "Space Mono Bold", 11, 1.2)
        tx = min(max(x - tw / 2, 40), W - 40 - tw)
        d0 = .45 + wk * .028 + .4
        body.append(f'<g {anim("rise", .5, d0, "fb")}><line x1="{x}" y1="{gy + 7 * (cell + gap) - 2}" x2="{x}" y2="{ty - 14}" stroke="{HOT}" stroke-width="1.5"/>'
                    f'<text x="{tx}" y="{ty}" font-family="Space Mono" font-weight="700" font-size="11" letter-spacing="1.2" fill="{HOT}">{lbl}</text></g>')
    # legend
    lx = W - 40 - 5 * 17 - 80
    body.append(f'<g {anim("fade", .4, .3)}><text x="{lx}" y="48" font-family="Space Mono" font-size="11" fill="{MUTED}">LESS</text>')
    for k in range(5):
        body.append(f'<rect x="{lx + 38 + k * 17}" y="37" width="13" height="13" rx="3" fill="{colors[k]}"/>')
    body.append(f'<text x="{lx + 38 + 5 * 17 + 4}" y="48" font-family="Space Mono" font-size="11" fill="{MUTED}">MORE</text></g>')
    return svg(W, H, "".join(body), ["Anton", "Space Mono", "Space Mono Bold"],
               title=f"{s['total']} contributions in the last year")


# ---------------------------------------------------------------- weekly bars + stats
def bars(days, s):
    W, H = 1000, 300
    end = days[-1][0]
    weeks = []
    for k in range(11, -1, -1):
        we = end - dt.timedelta(days=7 * k)
        ws = we - dt.timedelta(days=6)
        weeks.append((ws, sum(c for d, c in days if ws <= d <= we)))
    mx = max(c for _, c in weeks) or 1
    best = max(range(len(weeks)), key=lambda i: (weeks[i][1], i))
    body = [f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="{PANEL}" stroke="{LINE}"/>',
            f'<defs><linearGradient id="hot" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{HOT}"/><stop offset="1" stop-color="{HOT2}"/></linearGradient></defs>',
            f'<text x="40" y="50" font-family="Anton" font-size="30" fill="{TEXT}" {anim("fade", .5, .2)}>EPISODES PER WEEK</text>',
            f'<text x="40" y="74" font-family="Space Mono" font-size="12" letter-spacing="1.2" fill="{MUTED}" {anim("fade", .5, .3)}>CONTRIBUTIONS · LAST 12 WEEKS</text>']
    bx, by, bw, bh, step = 40, 250, 34, 140, 49
    for i, (ws, c) in enumerate(weeks):
        x = bx + i * step
        h = max(c / mx * bh, 3 if c else 2)
        fill = "url(#hot)" if i == best else ("#3a3e48" if c else LINE)
        delay = .5 + i * .06
        body.append(f'<rect x="{x}" y="{by - h:.1f}" width="{bw}" height="{h:.1f}" rx="5" fill="{fill}" '
                    f'class="a fb" style="transform-origin:bottom;animation-name:grow;animation-duration:.7s;animation-delay:{delay:.2f}s"/>')
        if i % 2 == 0 or i == best:
            body.append(f'<text x="{x + bw / 2}" y="{by + 20}" text-anchor="middle" font-family="Space Mono" font-size="10" fill="{HOT if i == best else MUTED}">{ws.strftime("%d %b").upper()}</text>')
        if i == best and c:
            body.append(f'<text x="{x + bw / 2}" y="{by - h - 10:.1f}" text-anchor="middle" font-family="Anton" font-size="20" fill="{HOT}" '
                        f'class="a fb" style="transform-origin:center;animation-name:pop;animation-duration:.45s;animation-delay:{.5 + 12 * .06 + .5:.2f}s">{c}</text>')
    # stat column
    sx = 660
    body.append(f'<line x1="{sx - 30}" y1="40" x2="{sx - 30}" y2="{H - 40}" stroke="{LINE}"/>')
    bd = s["best_day"]
    items = [("ACTIVE DAYS", s["active"], ""), ("LONGEST STREAK", s["longest"], " days"),
             ("PER ACTIVE DAY", round(s["total"] / max(s["active"], 1)), "contributions on average"),
             ("BUSIEST DAY", bd[1], f" on {bd[0].strftime('%d %b')}")]
    for j, (k, v, suf) in enumerate(items):
        yy = 64 + j * 60
        d0 = 1.0 + j * .15
        body.append(f'<g {anim("rise", .5, d0, "fb")}><text x="{sx}" y="{yy}" font-family="Space Mono" font-size="11" letter-spacing="1.6" fill="{MUTED}">{k}</text></g>')
        body.append(countup(sx, yy + 32, v, begin=d0 + .2,
                            attrs=f'font-family="Anton" font-size="30" fill="{TEXT}"'))
        body.append(f'<text x="{sx + text_width(str(v), "Anton", 30) + 8}" y="{yy + 32}" font-family="Inter" font-size="15" fill="{MUTED}" {anim("fade", .4, d0 + .7)}>{escape(suf.strip())}</text>')
    return svg(W, H, "".join(body), ["Anton", "Space Mono", "Inter"], title="Contributions per week, streaks and busiest day")


# ---------------------------------------------------------------- tiles
def tile(ep, label, number, suffix, unit, line, bg, fg, delay, title):
    W, H = 320, 300
    sub = "rgba(7,8,10,.72)" if fg == BG else "rgba(255,255,255,.82)"
    body = [f'<defs><clipPath id="c"><rect width="{W}" height="{H}" rx="18"/></clipPath>'
            f'<linearGradient id="sh" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>',
            f'<g class="a" style="transform-origin:50% 100%;animation-name:swing;animation-duration:1.1s;animation-delay:{delay}s"><g clip-path="url(#c)">',
            f'<rect width="{W}" height="{H}" fill="{bg}"/>',
            f'<circle cx="{W - 34}" cy="34" r="70" fill="none" stroke="{fg}" stroke-opacity=".35" stroke-width="2" class="a fb motion" '
            f'style="transform-origin:center;animation-name:ring;animation-duration:2.6s;animation-iteration-count:infinite;animation-delay:{delay + 1:.2f}s"/>',
            f'<text x="28" y="44" font-family="Space Mono" font-weight="700" font-size="12" letter-spacing="2.4" fill="{fg}">EPISODE {ep}</text>',
            f'<text x="28" y="66" font-family="Space Mono" font-size="12" letter-spacing="2.4" fill="{sub}">{escape(label)}</text>']
    body.append(countup(26, 168, number, suffix=suffix, begin=delay + .55,
                        attrs=f'font-family="Anton" font-size="92" fill="{fg}"'))
    body.append(f'<text x="28" y="200" font-family="Inter" font-weight="600" font-size="17" fill="{fg}">{escape(unit)}</text>')
    for k, ln in enumerate(wrap(line, "Inter", 14.5, W - 56)):
        body.append(f'<text x="28" y="{232 + k * 21}" font-family="Inter" font-size="14.5" fill="{sub}">{escape(ln)}</text>')
    body.append(f'<g class="a" style="animation-name:nudge;animation-duration:2.4s;animation-iteration-count:infinite;animation-delay:{delay + 1.4:.2f}s">'
                f'<text x="{W - 52}" y="{H - 24}" font-family="Space Mono" font-weight="700" font-size="24" fill="{fg}">→</text></g>')
    body.append(f'<rect class="a motion" x="0" y="0" width="{W * .45:.0f}" height="{H}" fill="url(#sh)" '
                f'style="animation-name:sweep;animation-duration:5s;animation-iteration-count:infinite;animation-delay:{delay + 1.2:.2f}s;transform:translateX(-140%)"/>')
    body.append("</g></g>")
    return svg(W, H, "".join(body), ["Anton", "Space Mono", "Space Mono Bold", "Inter", "Inter SemiBold"],
               extra_css="svg{overflow:hidden}", title=title)


# ---------------------------------------------------------------- repo cards
LANG = {"TypeScript": "#3178c6", "JavaScript": "#f1e05a", "HTML": "#e34c26", "Python": "#3572A5", "CSS": "#663399"}


def repo_card(r, i):
    W, H = 495, 190
    d0 = .15 + i * .15
    body = [f'<defs><clipPath id="c"><rect width="{W}" height="{H}" rx="16"/></clipPath></defs>',
            f'<g {anim("rise", .6, d0, "fb")}><g clip-path="url(#c)">',
            f'<rect width="{W}" height="{H}" fill="{PANEL}"/>',
            f'<rect x="24" y="24" width="{text_width(r["tag"], "Space Mono Bold", 10.5, 1.6) + 18:.0f}" height="22" rx="4" fill="{HOT}"/>',
            f'<text x="33" y="39" font-family="Space Mono" font-weight="700" font-size="10.5" letter-spacing="1.6" fill="{BG}">{escape(r["tag"])}</text>',
            f'<text x="24" y="86" font-family="Anton" font-size="30" letter-spacing=".4" fill="{TEXT}">{escape(r["title"].upper())}</text>']
    for k, ln in enumerate(wrap(r["description"], "Inter", 14.5, W - 48)):
        body.append(f'<text x="24" y="{114 + k * 21}" font-family="Inter" font-size="14.5" fill="{MUTED}">{escape(ln)}</text>')
    lang = r.get("language") or ""
    if lang:
        body.append(f'<circle cx="30" cy="{H - 27}" r="5.5" fill="{LANG.get(lang, MUTED)}"/>'
                    f'<text x="42" y="{H - 22}" font-family="Space Mono" font-size="12" fill="{MUTED}">{escape(lang)}</text>')
    body.append(f'<g class="a" style="animation-name:nudge;animation-duration:2.4s;animation-iteration-count:infinite;animation-delay:{d0 + 1.5:.2f}s">'
                f'<text x="{W - 24}" y="{H - 22}" text-anchor="end" font-family="Space Mono" font-weight="700" font-size="12" letter-spacing="1.4" fill="{TEXT}">▶ {escape(r["cta"])}</text></g>')
    # "continue watching" bar
    body.append(f'<rect x="0" y="{H - 4}" width="{W}" height="4" fill="{LINE}"/>'
                f'<rect x="0" y="{H - 4}" width="{W * r.get("bar", .6):.0f}" height="4" fill="{HOT}" class="a" '
                f'style="transform-origin:0 0;animation-name:growx;animation-duration:1.2s;animation-delay:{d0 + .4:.2f}s"/>')
    body.append(f'</g><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" fill="none" stroke="{LINE}"/></g>')
    return svg(W, H, "".join(body), ["Anton", "Space Mono", "Space Mono Bold", "Inter"],
               extra_css=f"svg{{overflow:hidden}}", title=f"{r['title']}: {r['description']}")


# ---------------------------------------------------------------- end card
def credits():
    W, H = 1000, 150
    body = [f'<defs><linearGradient id="hot" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{HOT}"/><stop offset="1" stop-color="{HOT2}"/></linearGradient></defs>',
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="{BG}" stroke="{LINE}"/>',
            f'<text x="40" y="70" font-family="Anton" font-size="40" fill="{TEXT}" {anim("rise", .7, .2, "fb")}>THANKS FOR WATCHING</text>',
            f'<text x="40" y="104" font-family="Space Mono" font-size="13" letter-spacing="1.5" fill="{MUTED}" {anim("fade", .6, .5)}>OPEN TO MARKETING, GROWTH AND PRODUCT ROLES · MBA 2027</text>',
            f'<g {anim("fade", .6, .8)}><rect x="{W - 268}" y="52" width="228" height="48" rx="8" fill="url(#hot)"/>'
            f'<text x="{W - 154}" y="82" text-anchor="middle" font-family="Space Mono" font-weight="700" font-size="13" letter-spacing="1.6" fill="{BG}">NEXT EPISODE →</text></g>',
            f'<rect x="40" y="122" width="{W - 80}" height="3" rx="1.5" fill="{LINE}"/>',
            f'<rect x="40" y="122" width="{W - 80}" height="3" rx="1.5" fill="url(#hot)" class="a" '
            f'style="transform-origin:40px 0;animation-name:growx;animation-duration:6s;animation-delay:.6s;animation-timing-function:linear"/>']
    return svg(W, H, "".join(body), ["Anton", "Space Mono", "Space Mono Bold"], title="Thanks for watching. Contact links below.")


# ---------------------------------------------------------------- main
def main():
    CARDS.mkdir(exist_ok=True)
    days = load_days()
    s = stats(days)
    repos = json.loads((DATA / "repos.json").read_text())
    cfg = json.loads((DATA / "featured.json").read_text())

    out = {"hero.svg": hero(s), "graph.svg": graph(days, s), "bars.svg": bars(days, s), "credits.svg": credits()}

    t = cfg["tiles"]
    public = repos.get("public_count", 0)
    out["tile-ai.svg"] = tile("01", t[0]["label"], public, "", t[0]["unit"], t[0]["line"], HOT, "#ffffff", .2, t[0]["title"])
    out["tile-creators.svg"] = tile("02", t[1]["label"], t[1]["number"], t[1]["suffix"], t[1]["unit"], t[1]["line"], HOT2, BG, .35, t[1]["title"])
    out["tile-events.svg"] = tile("03", t[2]["label"], t[2]["number"], t[2]["suffix"], t[2]["unit"], t[2]["line"], TEAL, BG, .5, t[2]["title"])

    live = {r["name"]: r for r in repos.get("repos", [])}
    for i, f in enumerate(cfg["featured"]):
        r = dict(f)
        api = live.get(f["name"], {})
        r["description"] = f.get("description") or api.get("description") or ""
        r["language"] = api.get("language") or f.get("language")
        out[f"repo-{f['name'].replace('.', '-')}.svg"] = repo_card(r, i % 2)

    for name, content in out.items():
        (CARDS / name).write_text(content, encoding="utf-8")
    print(f"rendered {len(out)} cards · {s['total']} contributions · longest streak {s['longest']} · static={STATIC}")


if __name__ == "__main__":
    main()
