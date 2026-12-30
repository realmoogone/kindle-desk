"""Collectors: each one writes a small JSON file into DATA. A collector that fails keeps the previous file."""
import datetime as dt
import json
import os
import re
import shlex
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

from pages import DATA, ROOT, load

HERE = Path(__file__).resolve().parent


def save(name, obj):
    DATA.mkdir(parents=True, exist_ok=True)
    t = DATA / (name + ".tmp")
    t.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    os.replace(t, DATA / name)


def fresh(name, seconds):
    f = DATA / name
    return f.exists() and time.time() - f.stat().st_mtime < seconds


def get(url, headers=None, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "kindle-desk", **(headers or {})}), timeout=timeout) as r:
        return json.load(r)


def secret(key):
    """Environment first, then ROOT/secrets.env (KEY=value lines, typed in by the owner)."""
    if os.environ.get(key):
        return os.environ[key]
    f = ROOT / "secrets.env"
    for line in f.read_text(encoding="utf-8-sig").splitlines() if f.exists() else []:
        k, _, v = line.partition("=")
        if k.strip() == key:
            return v.strip().strip("\"'")
    return None


# ---------------- weather (Open-Meteo, no key, city-level position) ----------------
def find_city(name):
    r = get("https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name": name, "count": 5, "language": "zh"})).get("results") or []
    return [{"name": x["name"], "area": f'{x.get("admin1", "")} {x.get("country", "")}'.strip(), "lat": round(x["latitude"], 1), "lon": round(x["longitude"], 1)} for x in r]


def weather(cfg):
    if fresh("weather.json", 1700):
        return
    c = cfg["city"]
    q = f'latitude={c["lat"]}&longitude={c["lon"]}&timezone=auto'
    w = get("https://api.open-meteo.com/v1/forecast?" + q + "&current=temperature_2m,weather_code&hourly=temperature_2m,precipitation_probability"
            "&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset&forecast_days=6")
    try:
        a = get("https://air-quality-api.open-meteo.com/v1/air-quality?" + q + "&current=us_aqi")
    except Exception:
        a = {}
    save("weather.json", {"w": w, "a": a})


# ---------------- agents: only timestamps are read from local session logs, never the text ----------------
STAMP = re.compile(rb'"timestamp"\s*:\s*"(\d{4}-\d\d-\d\dT\d\d:\d\d)')


def agents(cfg):
    """grid[day][hour] = minutes in which any local agent session was active, last 14 days, oldest first."""
    dirs = [Path(p).expanduser() for p in cfg.get("agent_logs") or ["~/.claude/projects", "~/.codex/sessions"]]
    since, cache, seen, minutes = time.time() - 14 * 86400, load(DATA / "agents-cache.json", {}) or {}, {}, set()
    for d in dirs:
        for f in d.rglob("*.jsonl") if d.exists() else []:
            try:
                st = f.stat()
                if st.st_mtime < since:
                    continue
                k, sig = str(f), f"{st.st_size}-{int(st.st_mtime)}"
                old = cache.get(k)
                if not old or old[0] != sig:
                    with open(f, "rb") as h:
                        old = [sig, sorted({m.decode() for line in h for m in STAMP.findall(line)})]
                seen[k] = old
                minutes.update(old[1])
            except OSError:
                continue
    if not seen and ((DATA / "agents.json").exists() or not (DATA / "tasks.json").exists()):      # e.g. on a NAS: keep what the computer sent
        return
    grid, today = [[0] * 24 for _ in range(14)], dt.date.today()
    for m in minutes:
        t = dt.datetime.fromisoformat(m + ":00+00:00").astimezone()
        i = 13 - (today - t.date()).days
        if 0 <= i <= 13:
            grid[i][t.hour] += 1
    save("agents-cache.json", seen)
    save("agents.json", {"grid": grid})


# ---------------- reading: progress and highlights from the Kindle itself ----------------
def short(title):
    t = re.sub(r"\s*\(Z-Lib[^)]*\)?.*$", "", title)
    t = re.sub(r"\s*\[[^\]]*\]?|\s*\([^)]*\)\s*$", "", t)
    return re.split(r"[（(：:【]", t)[0].strip(" 《》") or title[:12]


def clean(s):
    s = re.sub(r"\[\d+\]|\[\d*$|〔[一二三四五六七八九十百零〇\d]+〕", "", s)
    s = re.sub(r"[ \t　]+", " ", s).strip()
    for o, c in (("“", "”"), ("「", "」")):
        if s.endswith(c) and s.count(c) > s.count(o):
            s = s[:-1].rstrip()
        if s.startswith(o) and s.count(o) > s.count(c):
            s = s[1:].lstrip()
    return s


def reading(ssh):
    q = "select p_titles_0_nominal, p_percentFinished, p_lastAccess from Entries where p_percentFinished > 0 and p_percentFinished < 99.5 and p_lastAccess > 0 order by p_lastAccess desc limit 1;"
    row = ssh(f"sqlite3 -separator '\t' /var/local/cc.db \"{q}\"").strip().split("\t")
    if len(row) != 3:
        return
    title, marks = short(row[0]), []
    for x in ssh("cat '/mnt/us/documents/My Clippings.txt' 2>/dev/null; true").replace("\ufeff", "").split("=========="):
        ln = [y.strip() for y in x.strip().splitlines()]
        if len(ln) >= 3 and short(ln[0]) == title and re.search(r"标注|標註|Highlight", ln[1]):
            t = clean(" ".join(ln[2:]))
            if marks and (t in marks[-1] or marks[-1] in t):      # the Kindle appends again when a highlight is extended
                marks[-1] = max(marks[-1], t, key=len)
            elif t:
                marks.append(t)
    save("reading.json", {"title": title, "pct": float(row[1]), "last": dt.date.fromtimestamp(int(row[2])).isoformat(), "quotes": marks, "marks": len(marks)})


# ---------------- Home Assistant: rooms, reminders, and optionally the car ----------------
class HA:
    def __init__(self, cfg):
        self.url, tok = cfg["url"].rstrip("/"), secret("HA_TOKEN")
        if not tok:
            raise RuntimeError("缺少 HA_TOKEN（请你自己写进 secrets.env）")
        self.h = {"Authorization": "Bearer " + tok}
        self.st = {s["entity_id"]: s for s in get(self.url + "/api/states", self.h)}

    def val(self, ent):
        s = self.st.get(ent)
        return None if not s or s["state"] in ("unknown", "unavailable") else s["state"]

    def num(self, ent):
        try:
            return float(self.val(ent))
        except (TypeError, ValueError):
            return None

    def history(self, ents):
        """{entity: 49 values, one per half hour}"""
        now = dt.datetime.now(dt.timezone.utc)
        start = now - dt.timedelta(hours=24)
        r = get(f"{self.url}/api/history/period/{urllib.parse.quote(start.isoformat())}?filter_entity_id={','.join(ents)}&minimal_response&no_attributes", self.h, 40)
        out = {}
        for rows in r:
            pts = []
            for x in rows:
                try:
                    pts.append((dt.datetime.fromisoformat(x["last_changed"].replace("Z", "+00:00")), float(x["state"])))
                except (KeyError, ValueError):
                    continue
            if pts and rows[0].get("entity_id"):
                out[rows[0]["entity_id"]] = [next((v for t, v in reversed(pts) if t <= start + dt.timedelta(minutes=30 * i)), pts[0][1]) for i in range(49)]
        return out


def home(cfg, ha):
    c = cfg["home"]
    H = ha.history([r["temp"] for r in c["rooms"] if r.get("temp")])
    on = lambda ent: None if not ent or ha.val(ent) is None else ha.val(ent) != "off"           # None = not known
    rooms = [{"name": r["name"], "temp": ha.num(r.get("temp")), "hist": H.get(r.get("temp")), "ac": on(r.get("ac")), "light": on(r.get("light")), "humidity": ha.num(r.get("humidity"))} for r in c["rooms"]]
    al = []
    for a in c.get("alerts", []):           # {"name": "扫地机拖布", "entity": "sensor.x", "below": 10, "do": "更换"}
        v = ha.num(a["entity"])
        if v is not None and v <= a["below"]:
            al.append({"text": f'{a["name"]}剩 {v:.0f}%', "do": a.get("do", "")})
    save("home.json", {"rooms": rooms, "ac_on": [r["name"] for r in rooms if r["ac"]], "alerts": al})


def car_ha(cfg, ha):
    c = cfg["car"]["entities"]              # battery, range, charging, tpms[], month_km, year_km
    ch = ha.val(c["charging"]) in ("on", "charging", "Charging") if c.get("charging") else False
    n = {k: ha.num(c[k]) for k in ("battery", "month_km", "year_km") if c.get(k)}
    rng = ha.num(c["range"]) if c.get("range") else None
    save("car.json", {**n, "range": round(rng) if rng is not None else None, "charging": ch, "state": "充电中" if ch else "", "tpms": [ha.num(x) for x in c.get("tpms", [])]})


# ---------------- TeslaMate: read-only SQL through a psql command the owner configures ----------------
def teslamate(cfg):
    cmd = cfg["car"]["psql"]
    cmd = cmd if isinstance(cmd, list) else shlex.split(cmd)

    def q(name, timeout):
        sql = (HERE / name).read_text(encoding="utf-8").encode()
        r = subprocess.run(cmd, input=sql, capture_output=True, timeout=timeout)
        out = r.stdout.decode("utf-8", "replace").strip()
        if r.returncode or not out.startswith("{"):
            raise RuntimeError(f"psql rc={r.returncode} " + r.stderr.decode("utf-8", "replace")[-160:])
        return json.loads(out)
    n = q("teslamate-car.sql", 60)
    days = (dt.date.today() - dt.date.fromisoformat(n["since"])).days if n.get("since") else 0
    when = "今天" if days == 0 else f"{days} 天前"
    n["state"] = "充电中" if n["charging"] else "行驶中" if n["driving"] else (f"停在{n['place']}，{when}" if n.get("place") and cfg["car"].get("show_place") else f"停车，{when}")
    save("car.json", n)
    if not fresh("tracks.json", 86400):
        save("tracks.json", q("teslamate-tracks.sql", 400))


def collect(cfg, log=print):
    """Everything that does not need the Kindle."""
    jobs = [("weather", lambda: weather(cfg) if cfg.get("city") else None), ("agents", lambda: agents(cfg))]
    if cfg.get("home") or (cfg.get("car") or {}).get("source") == "homeassistant":
        def both():
            ha = HA(cfg["homeassistant"])
            if cfg.get("home"):
                home(cfg, ha)
            if (cfg.get("car") or {}).get("source") == "homeassistant":
                car_ha(cfg, ha)
        jobs.append(("homeassistant", both))
    if (cfg.get("car") or {}).get("source") == "teslamate":
        jobs.append(("teslamate", lambda: teslamate(cfg)))
    bad = {}
    for n, f in jobs:
        try:
            f()
        except Exception as x:
            bad[n] = f"{type(x).__name__}: {str(x)[:140]}"
            log(f"{n}: {bad[n]}")
    return bad
