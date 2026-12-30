"""Drawing for the weather, agent, map and home pages. Pure functions: plain data in, (svg, html, css) out. Canvas 1264x1680.

Solid black, white, hairlines and dots only; nothing under 34 px; one large number per page."""
import datetime as dt
import html
import math

e = html.escape
M, PW, PH = 72, 1264, 1680
WEEK = "一二三四五六日"


def kind(code):
    return ("sun" if code <= 1 else "part" if code == 2 else "cloud" if code == 3 else "fog" if code in (45, 48) else "snow" if code in (71, 73, 75, 77, 85, 86)
            else "storm" if code >= 95 else "rain")


# ---------------- 1 today ----------------
def smooth(v, k=2):
    v = [x if x is not None else next((y for y in v if y is not None), 0) for x in v]
    for _ in range(k):
        v = [(v[max(0, i - 1)] + 2 * v[i] + v[min(len(v) - 1, i + 1)]) / 4 for i in range(len(v))]
    return v


def at(v, t):
    i = max(0, min(len(v) - 1.001, t))
    k = int(i)
    return v[k] + (v[k + 1] - v[k]) * (i - k)


def aqi_word(a):
    return "优" if a <= 50 else "良" if a <= 100 else "敏感人群不宜" if a <= 150 else "不健康" if a <= 200 else "很不健康" if a <= 300 else "危险"


def today(w, aqi, rows, sky, now):
    """w: Open-Meteo reply; rows: [(what, action)] that wait for the owner; sky: code -> word."""
    S, B = [], []
    if w:
        h, D, c = w["hourly"], w["daily"], w["current"]
        i0 = next((i for i, t in enumerate(h["time"]) if t >= now.strftime("%Y-%m-%dT%H:00")), 0)
        T, P, X = h["temperature_2m"][i0:i0 + 25], h["precipitation_probability"][i0:i0 + 25], h["time"][i0:i0 + 25]
        hm = lambda s: int(s[11:13]) + int(s[14:16]) / 60
        rise, sset, h0 = hm(D["sunrise"][0]), hm(D["sunset"][0]), int(X[0][11:13])
        day = lambda t: rise <= t % 24 < sset
        t = c["temperature_2m"]
        rain = next((i for i, p in enumerate(P) if (p or 0) >= 40), None)
        wet = kind(c["weather_code"]) in ("rain", "snow", "storm")
        what = "雪" if rain is not None and T[rain] <= 0 else "雨"
        note = "" if wet else f"{int(X[rain][11:13])} 时起可能有{what}" if rain else f"随时可能有{what}" if rain == 0 else "24 小时无雨雪"
        # a 24-hour dial, noon at the top and midnight at the bottom: each tick is ten minutes, its length the temperature, black = night
        cx, cy, r0, C = 632, 622, 336, smooth(T, 1)
        lo, span = min(C), max(max(C) - min(C), 5)
        size = lambda v: 24 + (v - lo) / span * 124
        ang = lambda hour: math.radians(hour * 15 + 90)                                      # 12 h -> up, 18 h -> right
        pt = lambda r, a: f"{cx + r * math.cos(a):.1f} {cy + r * math.sin(a):.1f}"
        start = now.hour + now.minute / 60
        for k in range(1, 143):
            q = start + k / 6
            a, dark = ang(q), not day(q)
            S.append(f'<path d="M{pt(r0, a)}L{pt(r0 + size(at(C, q - h0)), a)}" stroke="#000" stroke-width="{10.5 if dark else 2.8}"/>')
        for k, p in enumerate(P[:24]):                                                     # hours with rain: dots on the inside
            if (p or 0) >= 40:
                S += [f'<circle cx="{cx + (r0 - 20) * math.cos(ang(h0 + k + f)):.1f}" cy="{cy + (r0 - 20) * math.sin(ang(h0 + k + f)):.1f}" r="5"/>' for f in (.17, .5, .83)]
        for z in (0, 6, 12, 18):
            S.append(f'<text x="{cx + (r0 - 60) * math.cos(ang(z)):.0f}" y="{cy + (r0 - 60) * math.sin(ang(z)) + 12:.0f}" text-anchor="middle">{z}</text>')
        a = ang(start)                                                                       # now: one long hand
        S.append(f'<path d="M{pt(r0 - 12, a)}L{pt(r0 + 164, a)}" stroke="#fff" stroke-width="28"/><path d="M{pt(r0 - 8, a)}L{pt(r0 + 160, a)}" stroke="#000" stroke-width="8"/>'
                 f'<circle cx="{cx + (r0 + 160) * math.cos(a):.1f}" cy="{cy + (r0 + 160) * math.sin(a):.1f}" r="14"/>')
        said = []
        for v in (max(T[:24]), min(T[:24])):                                                 # warmest and coldest hour, just outside the ring
            i = T.index(v)
            q = ang(h0 + i)
            off = (q - a + math.pi) % (2 * math.pi) - math.pi
            if abs(off) < .3:
                q = a + (.3 if off >= 0 else -.3)
            if any(abs((q - z + math.pi) % (2 * math.pi) - math.pi) < .25 for z in said):
                continue
            said.append(q)
            r = r0 + size(v) + 50
            S.append(f'<text x="{cx + (r + 8) * math.cos(q):.0f}" y="{cy + r * math.sin(q) + 18:.0f}" text-anchor="middle" style="font-size:50px;font-weight:700">{v:.0f}°</text>')
        B.append(f'<div class="a n" style="left:0;right:0;top:{cy - 176}px;text-align:center;font-size:250px;text-indent:{.3 if t >= 0 else 0}em">{t:.0f}°</div>')
        line = [f'<div style="font-size:54px;font-weight:700;line-height:1.25">{sky.get(c["weather_code"], "")}</div>']
        if note:
            line.append(f"<div>{note}</div>")
        if aqi is not None:
            line.append(f"<div>空气{aqi_word(aqi)} {aqi}</div>")
        B.append(f'<div class="a" style="left:0;right:0;top:{cy + 62}px;text-align:center;font-size:36px;line-height:1.36">{"".join(line)}</div>')
        # the next days: every bar on one shared scale
        n = min(5, len(D["weather_code"]) - 1)
        L_, H_ = D["temperature_2m_min"][1:n + 1], D["temperature_2m_max"][1:n + 1]
        a0, a1 = min(L_), max(max(H_), min(L_) + 1)
        gap = 34
        cw = (PW - 2 * M + gap) / n
        for j in range(n):
            x, d, bw = M + cw * j, now.date() + dt.timedelta(days=j + 1), cw - gap
            u = lambda v: x + (v - a0) / (a1 - a0) * bw
            S.append(f'<text x="{x:.0f}" y="1144">{"明天" if j == 0 else "周" + WEEK[d.weekday()]}</text><text x="{x + bw:.0f}" y="1144" text-anchor="end">{sky.get(D["weather_code"][j + 1], "")}</text>'
                     f'<text x="{x:.0f}" y="1212" style="font-size:52px;font-weight:700">{L_[j]:.0f}°</text><text x="{x + bw:.0f}" y="1212" text-anchor="end" style="font-size:52px;font-weight:700">{H_[j]:.0f}°</text>'
                     f'<rect x="{x:.0f}" y="1249" width="{bw:.0f}" height="2"/><rect x="{u(L_[j]):.0f}" y="1240" width="{max(14, u(H_[j]) - u(L_[j])):.0f}" height="20"/>')
    n = len(rows)
    li = "".join(f"<div><b>{e(a)}</b><span>{e(b)}</span></div>" for a, b in rows[:2])
    B.append(f'<div class="td"><div class="h">{f"{n} 件事等你" if n else "没有等你的事"}</div>{li}</div>')
    css = """.td{position:absolute;left:72px;right:72px;top:1342px;border-top:7px solid #000;padding-top:16px}.td .h{font-size:36px;margin-bottom:2px}
.td div:not(.h){display:flex;justify-content:space-between;gap:30px;align-items:baseline;font-size:46px;line-height:1.55;white-space:nowrap}.td b{overflow:hidden;text-overflow:ellipsis;font-weight:700}.td span{font-size:36px}"""
    return "".join(S), "".join(B), css


# ---------------- 2 agents ----------------
def board(waiting, doing, stuck, done, week):
    """Lists of {title, who, note, days}. What the owner must act on comes first, everything open is visible by name."""
    age = lambda t: "" if not t.get("days") else f'{t["days"]} 天'
    wide = lambda s: sum(1 if ord(ch) > 255 else .56 for ch in s)
    lines = lambda s, size, most: min(most, max(1, math.ceil(wide(s) * size / 1090)))
    room, B = 1240, []                       # px left for blocks
    show, tight = waiting[:2], len(waiting) > 1 and len(doing) + len(stuck) > 2
    for i, t in enumerate(show):
        note = f'<p>{e(t["note"])}</p>' if t.get("note") and not (i and tight) else ""
        B.append(f'<section class="you"><h1>{"等你处理" + (f"　{len(waiting)} 件" if len(waiting) > 1 else "") if i == 0 else "<s></s>"}<i>{e(t["who"])}{"　" + age(t) if age(t) else ""}</i></h1><h2>{e(t["title"])}</h2>{note}</section>')
        room -= (127 if i == 0 else 109) + 24 + 81 * lines(t["title"], 66, 2) + (12 + 59 * lines(t["note"], 42, 2) if note else 0)
    if len(waiting) > 2:
        B.append(f'<div class="more">另有 {len(waiting) - 2} 件在等你</div>')
        room -= 60
    if not waiting:
        B.append('<section class="calm"><b>不用管</b><span>没有任务在等你</span></section>')
        room -= 230
    cap = max(0, int((room - 104 * (bool(doing) + bool(stuck))) // 95))
    a = min(len(doing), max(cap - len(stuck), (cap + 1) // 2))
    b = min(len(stuck), cap - a)
    spare = room - 95 * (a + b) - 104 * (bool(doing) + bool(stuck))
    for name, L, k in (("卡住", stuck, b), ("在做", doing, a)):
        if L:
            why = [bool(t.get("note")) and (spare := spare - 52) >= 0 for t in L[:k]]          # reasons for stuck work first, then the rest while there is room
            li = "".join(f'<li{" class=w" if y else ""}><b>{e(t["title"])}</b><span>{e(t["who"])}</span><em>{age(t) or "今天"}</em>{"<p>" + e(t["note"]) + "</p>" if y else ""}</li>' for t, y in zip(L, why))
            B.append(f'<section class="ls"><h3><b>{name}</b> {len(L)}{f"（列出 {k}）" if k < len(L) else ""}</h3><ul>{li}</ul></section>')
    mx, S = max([*week, 1]), []
    x0, bw = 560, (PW - M - 560) / 14
    for i, v in enumerate(week[-14:]):
        bh = max(4, v / mx * 104)
        S.append(f'<rect x="{x0 + i * bw + 6:.1f}" y="{1536 - bh:.0f}" width="{bw - 12:.1f}" height="{bh:.0f}" fill="#fff" fill-opacity="{1 if i == 13 else .55}"/>')
    S.append(f'<text x="{x0 + 6}" y="1580">近 14 天</text><text x="{PW - M - 6}" y="1580" text-anchor="end">今天</text>')
    B = f'<div class="bd">{"".join(B)}</div><div class="a n" style="left:66px;top:1420px;font-size:150px">{done}</div><div class="a" style="left:{66 + 92 * len(str(done)) + 26}px;top:1496px;font-size:40px">今天完成</div>'
    css = """.bd{position:absolute;left:44px;right:44px;padding:0 28px;top:146px;height:1240px;overflow:hidden}.bd section{margin-bottom:34px}
.you{background:#fff;color:#000;margin-left:-28px;margin-right:-28px;padding:26px 28px 30px}.you h1{font-size:38px;font-weight:700;display:flex;justify-content:space-between}.you h1 i{font-style:normal;font-weight:500}
.you h2{font-size:66px;line-height:1.22;font-weight:800;margin-top:10px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.you p{font-size:42px;line-height:1.4;margin-top:12px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.bd .you+.you{margin-top:-18px}.more{font-size:38px;margin:-10px 0 24px}
.calm{padding:10px 0 6px}.calm b{display:block;font-size:130px;line-height:1.15;font-weight:800}.calm span{font-size:42px}
.ls h3{font-size:38px;font-weight:500;padding-bottom:10px;border-bottom:4px solid #fff}.ls h3 b{font-weight:700}
.ls ul{list-style:none}.ls li{display:grid;grid-template-columns:1fr 160px 116px;align-items:center;align-content:center;height:94px;border-bottom:2px solid #777;white-space:nowrap}.ls li.w{height:146px}.ls li p{grid-column:1/4;font-size:36px;line-height:1.3;overflow:hidden;text-overflow:ellipsis}
.ls li b{font-size:48px;font-weight:700;overflow:hidden;text-overflow:ellipsis;padding-right:24px}.ls span,.ls em{font-size:36px;font-style:normal;text-align:right}"""
    return "".join(S), B, css


# ---------------- 3 the map under the routes ----------------
def route_map(routes, m, box):
    """routes: [[(lon, lat), ...]]; m: basemap.json or None; box=(x, y, w, h). White on black, sea as fine lines, names of cities the routes reach."""
    routes = [r for r in routes if len(r) > 1]
    if not routes:
        return ""
    bx, by, bw, bh = box
    xs, ys = [p[0] for r in routes for p in r], [p[1] for r in routes for p in r]
    lat = (min(ys) + max(ys)) / 2
    c = math.cos(math.radians(lat))
    k = min((bw - 150) / max((max(xs) - min(xs)) * c, .3), (bh - 170) / max(max(ys) - min(ys), .3))       # at least ~30 km across
    cx, cy = (min(xs) + max(xs)) / 2, lat
    X, Y = (lambda x: bx + bw / 2 + (x - cx) * c * k), (lambda y: by + bh / 2 - (y - cy) * k)

    def path(l, close=False, eps=1.0):
        q = []
        for p in l:
            z = (round(X(p[0]), 1), round(Y(p[1]), 1))
            if not q or abs(z[0] - q[-1][0]) + abs(z[1] - q[-1][1]) >= eps:
                q.append(z)
        if len(q) < 2 or max(z[0] for z in q) < bx or min(z[0] for z in q) > bx + bw or max(z[1] for z in q) < by or min(z[1] for z in q) > by + bh:
            return ""
        return "M" + "L".join(f"{a} {b}" for a, b in q) + ("Z" if close else "")
    S = []
    if m:
        P = {n: "".join(path(l, n in ("land", "lakes")) for l in m[n]) for n in ("land", "lakes", "rivers", "prov")}
        sea = "".join(f'<path d="M{bx} {y}H{bx + bw}"/>' for y in range(by + 5, by + bh, 9))
        S.append(f'<g stroke="#fff" stroke-opacity=".5" stroke-width="2">{sea}</g><path d="{P["land"]}" fill="#000" stroke="#fff" stroke-opacity=".85" stroke-width="3"/>'
                 f'<g fill="none" stroke-linejoin="round"><path d="{P["rivers"]}" stroke="#fff" stroke-opacity=".42" stroke-width="2.4"/>'
                 f'<path d="{P["prov"]}" stroke="#fff" stroke-opacity=".55" stroke-width="2.4" stroke-dasharray="3 9" stroke-linecap="round"/></g>'
                 f'<path d="{P["lakes"]}" fill="#777" stroke="#fff" stroke-opacity=".7" stroke-width="1.5"/>')
    d = "".join(path(r, eps=.8) for r in routes)
    S.append(f'<g fill="none" stroke-linejoin="round" stroke-linecap="round"><path d="{d}" stroke="#000" stroke-width="10"/><path d="{d}" stroke="#fff" stroke-width="4.6"/></g>')
    if m:
        cell, taken, n, near = .2, [], 0, {}
        for r in routes:
            for q in {(round(p[0] / cell), round(p[1] / cell)) for p in r}:
                near[q] = near.get(q, 0) + 1
        seen = lambda c: max(near.get((round(c[1] / cell) + a, round(c[2] / cell) + b), 0) for a in (-1, 0, 1) for b in (-1, 0, 1))
        C = [c for c in m["cities"] if seen(c)]
        top = sorted(C, key=seen, reverse=True)[:1]
        for name, x, y, *_ in top + [c for c in C if c not in top]:
            px, py = X(x), Y(y)
            w = sum(40 if ord(ch) > 255 else 21 for ch in name)
            for lx, ly in ((px + 18, py + 14), (px - 18 - w, py + 14), (px - w / 2, py - 22), (px - w / 2, py + 52)):
                b = (lx - 8, ly - 38, lx + w + 8, ly + 10)
                if b[0] > bx + 14 and b[2] < bx + bw - 14 and b[1] > by + 10 and b[3] < by + bh - 10 and not any(b[0] < t[2] and b[2] > t[0] and b[1] < t[3] and b[3] > t[1] for t in taken):
                    taken += [b, (px - 14, py - 14, px + 14, py + 14)]
                    S.append(f'<circle cx="{px:.0f}" cy="{py:.0f}" r="9" fill="#fff" stroke="#000" stroke-width="5"/><text x="{lx:.0f}" y="{ly:.0f}" stroke="#000" stroke-width="12" stroke-linejoin="round" paint-order="stroke" style="font-size:40px;font-weight:700">{e(name)}</text>')
                    n += 1
                    break
            if n >= 12:
                break
    return f'<clipPath id="mp"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}"/></clipPath><g clip-path="url(#mp)">{"".join(S)}</g>'


# ---------------- 4 home ----------------
def rooms(R, foot, sub):
    """R: [{name, temp|None, hist, tags:[...]}], up to 8 rows. Dots = last 24 hours, one temperature scale for the whole page."""
    R = R[:8]
    S, B, n = [], [], max(1, len(R))
    top, h = 150, min(424, 1270 / n)
    allv = [v for r in R for v in [*(r.get("hist") or []), r.get("temp")] if v is not None] or [20]
    lo, hi = math.floor(min(allv)) - 2, math.ceil(max(allv)) + 1
    hi = max(hi, lo + 10)
    big = min(168, h * .82)
    for i, r in enumerate(R):
        y = top + i * h
        if i:
            S.append(f'<rect x="{M}" y="{y:.0f}" width="{PW - 2 * M}" height="2"/>')
        tags, bare = "", r.get("temp") is None
        for t in r.get("tags") or []:                      # as many as fit beside the dots
            if len(tags) + len(t) <= 9:
                tags += ("，" if tags else "") + t
        B.append(f'<div class="a" style="left:72px;top:{y:.0f}px;height:{h:.0f}px;width:330px;display:flex;flex-direction:column;justify-content:center"><div style="font-size:52px;font-weight:700;line-height:1.25">{e(r["name"])}</div>'
                 + (f'<div style="font-size:36px;line-height:1.3">{e(tags)}</div>' if tags and not bare else "") + "</div>")
        if bare:
            B.append(f'<div class="a" style="right:72px;top:{y:.0f}px;line-height:{h:.0f}px;font-size:52px;font-weight:700">{e(tags)}</div>')
            continue
        B.append(f'<div class="a n" style="right:66px;top:{y:.0f}px;height:{h:.0f}px;line-height:{h:.0f}px;font-size:{big:.0f}px">{r["temp"]:.0f}°</div>')
        if r.get("hist"):
            H, c, x0, cols = smooth(r["hist"], 2), 15, 410, 34
            nr = max(3, int((h - 44) / c))
            yb = y + (h + nr * c) / 2
            for a in range(cols):
                v = at(H, a * (len(H) - 1) / (cols - 1))
                for b in range(nr):
                    on = lo + b * (hi - lo) / nr < v
                    S.append(f'<circle cx="{x0 + c * (a + .5):.1f}" cy="{yb - c * (b + .5):.1f}" r="{6.3 if on else 1.2}"/>')
    B.append(f'<div class="a" style="left:72px;right:72px;top:1448px;border-top:7px solid #000;padding-top:18px;font-size:46px;font-weight:700;overflow:hidden;text-overflow:ellipsis">{e(foot)}</div><div class="a l" style="left:72px;right:72px;top:1544px;overflow:hidden;text-overflow:ellipsis">{e(sub)}</div>')
    return "".join(S), "".join(B), ""
