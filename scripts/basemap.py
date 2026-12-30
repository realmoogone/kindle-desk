"""Natural Earth (public domain) -> a small basemap file: land, lakes, rivers, province lines, cities.

  python basemap.py out.json [west south east north] [--cache DIR] [--country CHN]
The whole-world files are downloaded and cropped on this computer, so nobody learns which area is wanted.
No national borders are written, only coastlines and the lines between provinces/states."""
import json
import math
import sys
import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
FIX = {"Bose": "百色", "Jinxi": "葫芦岛", "Jianmen": "天门"}             # wrong Chinese names in the source
FILES = {"land": "ne_10m_land", "lakes": "ne_10m_lakes", "rivers": "ne_10m_rivers_lake_centerlines", "prov": "ne_10m_admin_1_states_provinces_lines", "cities": "ne_10m_populated_places"}


def features(name, cache):
    f = Path(cache) / f"{name}.geojson"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        t = f.with_suffix(".part")
        with urllib.request.urlopen(urllib.request.Request(URL + f.name, headers={"User-Agent": "kindle-desk"}), timeout=60) as r, open(t, "wb") as o:
            while b := r.read(1 << 16):
                o.write(b)
        t.replace(f)
    return json.loads(f.read_text(encoding="utf-8"))["features"]


def thin(pts, tol):
    """Douglas-Peucker, iterative."""
    if len(pts) < 3:
        return pts
    keep, todo = {0, len(pts) - 1}, [(0, len(pts) - 1)]
    while todo:
        a, b = todo.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        d, n, m = math.hypot(x2 - x1, y2 - y1), None, tol
        for i in range(a + 1, b):
            x, y = pts[i]
            q = abs((x2 - x1) * (y1 - y) - (x1 - x) * (y2 - y1)) / d if d else math.hypot(x - x1, y - y1)
            if q > m:
                n, m = i, q
        if n:
            keep.add(n)
            todo += [(a, n), (n, b)]
    return [pts[i] for i in sorted(keep)]


def clip_poly(p, box):
    for ax, v, s in ((0, box[0], 1), (1, box[1], 1), (0, box[2], -1), (1, box[3], -1)):
        out = []
        for i, b in enumerate(p):
            a = p[i - 1]
            ia, ib = (a[ax] - v) * s >= 0, (b[ax] - v) * s >= 0
            if ia != ib:
                t = (v - a[ax]) / (b[ax] - a[ax])
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            if ib:
                out.append(b)
        p = out
        if not p:
            break
    return p


def clip_line(l, box):
    cur, out = [], []
    for x, y in l:
        if box[0] <= x <= box[2] and box[1] <= y <= box[3]:
            cur.append((x, y))
        elif cur:
            out.append(cur)
            cur = []
    return [c for c in out + [cur] if len(c) > 1]


def build(box, cache, tol=.008, country=None):
    r = lambda l: [[round(x, 3), round(y, 3)] for x, y in thin([(p[0], p[1]) for p in l], tol)]
    o = {"box": list(box), "source": "Natural Earth"}
    for k in ("land", "lakes"):
        o[k] = []
        for f in features(FILES[k], cache):
            g = f["geometry"]
            for poly in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]:
                p = clip_poly([(q[0], q[1]) for q in poly[0]], box)
                if len(p) > 3 and max(max(q[i] for q in p) - min(q[i] for q in p) for i in (0, 1)) > .06:
                    o[k].append(r(p))
    for k in ("rivers", "prov"):
        o[k] = []
        for f in features(FILES[k], cache):
            g = f["geometry"]
            if k == "prov" and country and f["properties"].get("ADM0_A3") != country:
                continue
            if g and not (k == "rivers" and (f["properties"].get("scalerank") or 9) > 7):
                for l in g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]:
                    o[k] += [r(c) for c in clip_line(l, box)]
    o["cities"] = []
    for f in features(FILES["cities"], cache):
        p = {a.lower(): b for a, b in f["properties"].items()}
        x, y = f["geometry"]["coordinates"][:2]
        if box[0] <= x <= box[2] and box[1] <= y <= box[3]:
            zh = FIX.get(p["name"]) or p.get("name_zh") or ""
            if zh.endswith("镇"):
                continue
            if len(zh) > 2 and zh[-1] in "区县":
                zh = zh[:-1]
            o["cities"].append([zh.removesuffix("市") if 1 < len(zh) < 7 else p["name"], round(x, 3), round(y, 3), int(p.get("scalerank") or 0), int(p.get("pop_max") or 0)])
    o["cities"].sort(key=lambda c: (c[3], -c[4]))
    return o


if __name__ == "__main__":
    a = sys.argv[1:]
    cache = a.pop(a.index("--cache") + 1) if "--cache" in a else Path(a[0]).parent / "natural-earth"
    only = a.pop(a.index("--country") + 1) if "--country" in a else None      # province lines of one country, e.g. CHN
    a = [x for x in a if x not in ("--cache", "--country")]
    m = build([float(x) for x in a[1:5]] if len(a) > 4 else (73, 17, 136, 54), cache, country=only)
    Path(a[0]).write_text(json.dumps(m, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print({k: len(v) for k, v in m.items() if isinstance(v, list)}, Path(a[0]).stat().st_size)
