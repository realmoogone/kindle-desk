"""The six pages, drawn for 1264x1680 (render.py scales them to other screens).

One idea per page: the data itself is the picture, a few large numbers sit beside it. See references/design.md before changing anything.
Every page reads small JSON files from DATA; a page whose file is missing is left out."""
import datetime as dt
import html
import json
import math
import os
import re
from pathlib import Path

import art

ROOT = Path(os.environ.get("KINDLE_DESK_HOME") or Path.home() / ".kindle-desk")
DATA = ROOT / "data"
WEEK = "一二三四五六日"
e = html.escape
NAMES = {"today": "今天", "agents": "Agent", "car": "车", "home": "家", "read": "阅读", "people": "人物"}
ORDER = list(NAMES.items())          # publish() narrows this to the pages in use
M, PW, PH = 72, 1264, 1680
SANS = '"PingFang SC",DeskSans,"Noto Sans CJK SC","Noto Sans SC","Microsoft YaHei",sans-serif'
SERIF = 'DeskSerif,"Songti SC","Noto Serif CJK SC","Noto Serif SC",SimSun,serif'

CSS = """
@@FONTS@@
*{margin:0;padding:0;box-sizing:border-box}
body{width:1264px;height:1680px;background:var(--bg);color:var(--ink);font:500 36px/1.4 @@SANS@@;position:relative;overflow:hidden;--bg:#fff;--ink:#000}
body.d{--bg:#000;--ink:#fff}
.a{position:absolute;white-space:nowrap}
.pn{left:72px;top:56px;font-size:44px;line-height:1.2;font-weight:700}.tm{right:72px;top:60px;font-size:36px}
.n{font-weight:800;line-height:.9;letter-spacing:-.035em}.n i{font-style:normal;font-size:.36em;letter-spacing:0;font-weight:700;margin-left:.1em}
.v{font-size:88px;font-weight:700;line-height:1.05;letter-spacing:-.02em}.v i{font-style:normal;font-size:38px;font-weight:500;margin-left:8px;letter-spacing:0}
.l{font-size:36px;line-height:1.3}
.row{position:absolute;left:72px;right:72px;display:flex;justify-content:space-between}
svg{position:absolute;left:0;top:0;display:block}svg text{font-family:@@SANS@@;font-weight:500;font-size:34px;fill:var(--ink)}
.nav{position:absolute;left:72px;right:72px;bottom:40px;display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:12px}.nav i{height:3px;background:var(--ink);align-self:end}.nav i.on{height:12px}
"""


def style():
    f = "".join(f'@font-face{{font-family:{n};font-weight:100 900;src:url("{(ROOT / "fonts" / p).as_uri()}")}}'
                for n, p in (("DeskSans", "NotoSansSC.ttf"), ("DeskSerif", "NotoSerifSC.ttf")) if (ROOT / "fonts" / p).exists())
    return CSS.replace("@@FONTS@@", f).replace("@@SANS@@", SANS)


SKY = {0: "晴", 1: "晴", 2: "多云", 3: "阴", 45: "雾", 48: "雾", 51: "小雨", 53: "小雨", 55: "中雨", 56: "冻雨", 57: "冻雨", 61: "小雨", 63: "中雨", 65: "大雨",
       66: "冻雨", 67: "冻雨", 71: "小雪", 73: "中雪", 75: "大雪", 77: "雪", 80: "阵雨", 81: "阵雨", 82: "暴雨", 85: "阵雪", 86: "阵雪", 95: "雷雨", 96: "雷雨", 99: "雷雨"}


def load(p, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def doc(key, body, dark=False, css="", right=None, title=None):
    nav = "".join(f'<i class="{"on" if k == key else ""}"></i>' for k, _ in ORDER)
    right = f"{dt.datetime.now():%H:%M} 更新" if right is None else right
    return (f'<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>{style()}{css}</style></head><body class="{"d" if dark else ""}">'
            f'{body}<div class="a pn">{title or dict(ORDER)[key]}</div><div class="a tm">{right}</div><div class="nav">{nav}</div></body></html>')


def svg(s):
    return f'<svg width="{PW}" height="{PH}" viewBox="0 0 {PW} {PH}">{s}</svg>'








# ---------------- facts ----------------
def tasks():
    """tasks.json: [{title, who, note, state: waiting|blocked|doing|done}], written with `desk.py task`."""
    o = {"waiting": [], "blocked": [], "doing": [], "done": []}
    for t in load(DATA / "tasks.json", []) or []:
        o.get(t.get("state"), o["doing"]).append(t)
    return o


def todo():
    """What needs the owner: (area, what, action)."""
    o = [(t.get("who") or "", t["title"], t.get("note") or "") for t in tasks()["waiting"]]
    n = load(DATA / "car.json", {}) or {}
    tp = [x for x in (n.get("tpms") or []) if x is not None]
    if tp and min(tp) < 2.6:
        o.append(("车", f"胎压偏低，最低 {min(tp):.1f} bar", "补气"))
    if n.get("battery") is not None and n["battery"] < 20 and not n.get("charging"):
        o.append(("车", f"电量 {n['battery']:.0f}%", "该充电了"))
    for a in (load(DATA / "home.json", {}) or {}).get("alerts", []):
        o.append(("家", a["text"], a.get("do") or ""))
    return o


# ---------------- 1 today ----------------
def today():
    now, d = dt.datetime.now(), load(DATA / "weather.json", {}) or {}
    rows = [(y, z if len(z) <= 9 else x) for x, y, z in todo()]
    S, B, css = art.today(d.get("w"), ((d.get("a") or {}).get("current") or {}).get("us_aqi"), rows, SKY, now)
    return doc("today", svg(S) + B, css=css, title=f"{now.month} 月 {now.day} 日　星期{WEEK[now.weekday()]}")


# ---------------- 2 agents: every open task by name, the owner's first ----------------
def agents():
    a, t, day = load(DATA / "agents.json", {}) or {}, tasks(), dt.date.today()

    def f(L):
        o = []
        for x in L:
            try:
                n = (day - dt.date.fromisoformat(str(x.get("created", ""))[:10])).days
            except ValueError:
                n = 0
            o.append({"title": x["title"], "who": x.get("who") or "", "note": x.get("note") or "", "days": n})
        return sorted(o, key=lambda y: -y["days"])
    done = sum(str(x.get("closed", ""))[:10] == day.isoformat() for x in t["done"])
    S, B, css = art.board(f(t["waiting"]), f(t["doing"]), f(t["blocked"]), done, [sum(r) for r in a.get("grid") or [[0]] * 14])
    return doc("agents", svg(S) + B, dark=True, css=css)


# ---------------- 3 car: every road driven, on a map ----------------
def routes():
    raw = load(DATA / "tracks.json", {}) or {}
    if not isinstance(raw, dict):
        return [[(p[1], p[0]) for p in r] for r in raw if len(r) > 1]
    R = []
    for q in raw.values():                               # TeslaMate export: "lat,lon,speed;dlat,dlon,speed;..." in 1/2500 degree
        la = lo = 0
        pts = []
        for p in (x.split(",") for x in q.split(";")):
            la, lo = la + int(p[0]), lo + int(p[1])
            pts.append((lo / 2500, la / 2500))
        R.append(pts)
    return R


def track_map(box):
    """Cached until the tracks, the map or the drawing code change. Map: data/map.json (`desk.py map`), else the bundled one for China."""
    src, own, cache = DATA / "tracks.json", DATA / "map.json", DATA / "tracks.svg.json"
    mp = own if own.exists() else Path(__file__).resolve().parent.parent / "assets" / "china-map.json"
    key = "|".join(str(p.stat().st_mtime_ns if p.exists() else 0) for p in (src, mp, Path(art.__file__))) + str(box)
    old = load(cache, {}) or {}
    if old.get("key") == key:
        return old["svg"]
    R, m = routes(), load(mp)
    if m and R and not all(m["box"][0] < p[0] < m["box"][2] and m["box"][1] < p[1] < m["box"][3] for r in R for p in (r[0], r[-1])):
        m = None                                         # routes outside this map
    s = art.route_map(R, m, box)
    cache.write_text(json.dumps({"key": key, "svg": s}), encoding="utf-8")
    return s


def car():
    n = load(DATA / "car.json", {}) or {}
    bat = n.get("battery") or 0
    tp = [x for x in (n.get("tpms") or []) if x is not None]
    try:
        tr = track_map((0, 136, PW, 1004))
    except Exception:
        tr = ""
    S = tr
    if not tr:                                             # no routes: the battery itself becomes the picture
        for i in range(100):
            a = math.radians(-90 + i * 3.6)
            r1, r2, w = (300, 440, 15) if i < bat else (400, 440, 3)
            S += f'<path d="M{632 + r1 * math.cos(a):.1f} {650 + r1 * math.sin(a):.1f}L{632 + r2 * math.cos(a):.1f} {650 + r2 * math.sin(a):.1f}" stroke="#fff" stroke-width="{w}"/>'
    S += f'<rect x="{M}" y="1420" width="{PW - 2 * M}" height="5" fill="#fff"/><rect x="{M}" y="1408" width="{(PW - 2 * M) * bat / 100:.0f}" height="28" fill="#fff"/>'
    row = []
    if n.get("month_km") is not None:
        row.append(f'本月 {n["month_km"]:,.0f} km')
    if tp:
        row.append("胎压正常" if min(tp) >= 2.6 else f"胎压偏低 {min(tp):.1f}")
    body = (svg(S) + f'<div class="a n" style="left:62px;top:1164px;font-size:250px">{bat:.0f}<i>%</i></div>'
            f'<div class="a" style="right:72px;top:1190px;text-align:right"><div class="v" style="font-size:120px">{n.get("range") or "—"}<i>km</i></div>'
            f'<div style="font-size:40px;margin-top:14px">{e(n.get("state") or "")}</div></div>'
            f'<div class="row" style="top:1474px;font-size:44px;font-weight:700">{"".join(f"<span>{x}</span>" for x in row)}</div>')
    y, km = dt.date.today().year, n.get("year_km")
    return doc("car", body, dark=True, right=None if km is None else f"{y} 年走过 {km:,.0f} km")


# ---------------- 4 home: one row per place ----------------
def home():
    h = load(DATA / "home.json", {}) or {}
    out = (((load(DATA / "weather.json", {}) or {}).get("w") or {}).get("current") or {}).get("temperature_2m")
    R = []
    for r in h.get("rooms", []):
        tags = (["空调开"] if r.get("ac") else []) + (["灯亮"] if r.get("light") else ["灯关"] if r.get("light") is False and r.get("temp") is None else [])
        if r.get("humidity") is not None:
            tags.append(f'湿度 {r["humidity"]:.0f}%')
        if r.get("temp") is not None or tags:
            R.append({**r, "tags": tags})
    al = [y for x, y, _ in todo() if x == "家"]
    ac, lights = h.get("ac_on") or [], [r["name"] for r in h.get("rooms", []) if r.get("light")]
    sub = (f"空调开 {len(ac)} 台" if ac else "空调全关") + "，" + ("、".join(lights) + "亮着灯" if lights else "灯全关")
    S, B, css = art.rooms(R, "，".join(al[:2]) if al else "家里一切正常", sub)
    return doc("home", svg(S) + B, css=css, right=(f"室外 {out:.0f}°　" if out is not None else "") + f"{dt.datetime.now():%H:%M} 更新")


# ---------------- 5 reading: one line you marked, set vertically ----------------
def pick_quote(it):
    ok = [t for t in it if 9 <= len(t) <= 58 and "——" not in t and "：" not in t and t.count("“") == t.count("”")
          and re.match(r"^[\u4e00-\u9fff]", t) and re.search(r"[。！？，；]", t) and not re.search(r"[A-Za-z0-9《》\[\]]", t)]
    return ok[(dt.date.today().toordinal() * 7) % len(ok)] if ok else None


def read():
    b = load(DATA / "reading.json", {}) or {}
    if not b.get("title"):
        return doc("read", '<div class="a" style="left:72px;top:700px;font-size:60px">没有正在读的书</div>')
    q, body, t = pick_quote(b.get("quotes") or []), "", b["title"]
    if q:
        cl = [x for x in re.split(r"(?<=[，。！？；])\s*|\s+", q) if x]      # one clause per column, long ones fold at 11
        cols = [x[i:i + 11] for x in cl for i in range(0, len(x), 11)]
        size = min(96, int(900 / (1.62 * len(cols))))
        body = f'<div class="q" style="font-size:{size}px">{"".join("<p>" + e(re.sub(r"[，。；]$", "", x)) + "</p>" for x in cols)}</div>'
    if re.search(r"[\u4e00-\u9fff]", t):
        body += f'<div class="bk" style="font-size:{min(150, int(960 / max(1, len(t[:14]))))}px">{e(t[:14])}</div>'
    else:
        body += f'<div class="bk" style="font-size:88px;max-height:1010px;max-width:200px;overflow:hidden">{e(t[:44])}</div>'
    pct = b.get("pct") or 0
    S = "".join(f'<rect x="{M + i * (PW - 2 * M) / 100:.1f}" y="{1262 if i < pct else 1322}" width="{7.6 if i < pct else 1.8}" height="{110 if i < pct else 50}"/>' for i in range(100))
    idle = (dt.date.today() - dt.date.fromisoformat(b["last"])).days
    body += (svg(S) + f'<div class="a n" style="left:64px;top:1422px;font-size:170px">{pct:.1f}<i>%</i></div>'
             f'<div class="a" style="right:72px;top:1424px;text-align:right;font-size:46px;font-weight:700;line-height:1.5">{f"{idle} 天没翻开" if idle > 1 else "昨天读过" if idle == 1 else "今天读过"}'
             + (f'<br><span style="font-weight:500">划过 {b["marks"]} 处</span>' if b.get("marks") else "") + "</div>")
    css = f""".q{{position:absolute;right:72px;top:176px;height:1020px;writing-mode:vertical-rl;font-family:{SERIF};font-weight:600;line-height:1.62}}.q p{{letter-spacing:.06em;white-space:nowrap}}
.bk{{position:absolute;left:72px;top:176px;writing-mode:vertical-rl;font-family:{SERIF};font-weight:900;line-height:1;letter-spacing:.06em}}"""
    return doc("read", body, css=css)


# ---------------- 6 people: who everyone is to the main character ----------------
def people():
    """people.json: {title, until, center, inner: [[name, relation]] (max 6), outer: [[name, relation]] (max 10), links: [[a, b]], recap}"""
    b = load(DATA / "people.json", {}) or {}
    inner, outer = (b.get("inner") or [])[:6], (b.get("outer") or [])[:10]
    cx, cy, r1, r2 = 632, 782, 268, 500
    S = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#000" stroke-width="{1.1 if r < r1 or r > r2 else .8}" stroke-opacity="{.75 if r <= r2 else max(0, .6 - (r - r2) / 330):.2f}"/>'
         for r in range(96, 700, 11)]
    pos = {}
    for ring, L, off, sy in ((r1, inner, -90, 1), (r2, outer, -90 + 180 / max(1, len(outer)), 1.12)):
        for i, (n, _) in enumerate(L):
            a = math.radians(off + i * 360 / len(L))
            pos[n] = (cx + ring * math.cos(a), cy + ring * math.sin(a) * sy)
    S += [f'<path d="M{cx} {cy}L{pos[n][0]:.0f} {pos[n][1]:.0f}" stroke="#000" stroke-width="7"/>' for n, _ in inner]
    S += [f'<path d="M{pos[a][0]:.0f} {pos[a][1]:.0f}L{pos[c][0]:.0f} {pos[c][1]:.0f}" stroke="#000" stroke-width="4"/>' for a, c in b.get("links") or [] if a in pos and c in pos]

    def node(x, y, n, rel, R, black):
        fs = min({56: 42, 72: 48, 104: 74}[R], int(R * 1.62 / max(1, len(n))))
        S.append((f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{R}" fill="#000" stroke="#fff" stroke-width="16"/>' if black else f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{R}" fill="#fff" stroke="#000" stroke-width="5"/>')
                 + f'<text x="{x:.0f}" y="{y + fs * .36:.0f}" text-anchor="middle" style="font-size:{fs}px;font-weight:700;fill:{"#fff" if black else "#000"}">{e(n)}</text>')
        if rel:
            S.append(f'<text x="{x:.0f}" y="{y + R + 44:.0f}" text-anchor="middle" stroke="#fff" stroke-width="14" stroke-linejoin="round" paint-order="stroke" style="font-weight:700;font-size:38px">{e(rel[:6])}</text>')
    for n, rel in outer:
        node(*pos[n], n, rel, 56, False)
    for n, rel in inner:
        node(*pos[n], n, rel, 72, True)
    node(cx, cy, b.get("center") or "", "", 104, True)
    B = ('<div class="a" style="left:0;right:0;top:1440px;bottom:70px;background:#fff"></div><div class="a" style="left:72px;right:72px;top:1452px;border-top:7px solid #000;padding-top:18px;font-size:40px;line-height:1.42;white-space:normal;font-weight:700">'
         f'<div style="display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden">{e(b.get("recap") or "")}</div></div>')
    return doc("people", svg("".join(S)) + B, title=f'<span style="background:#fff;padding:0 14px 4px 0">{e(b.get("title") or "人物")}</span>',
               right=f'<span style="background:#fff;padding:0 0 4px 14px">{e(b.get("until") or "")}</span>')


BUILD = {"today": today, "agents": agents, "car": car, "home": home, "read": read, "people": people}
NEEDS = {"today": "weather.json", "agents": "agents.json", "car": "car.json", "home": "home.json", "read": "reading.json", "people": "people.json"}


def available(wanted):
    """Pages in the configured order that have data."""
    return [k for k in wanted if k in BUILD and (DATA / NEEDS[k]).exists()]


def use(keys):
    ORDER[:] = [(k, NAMES[k]) for k in keys]
