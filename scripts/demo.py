"""Invented sample data for `desk.py preview --demo`. Nothing here is real."""
import datetime as dt
import json
import math
import random
from pathlib import Path


def write(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    R, now, day = random.Random(7), dt.datetime.now(), dt.date.today()
    put = lambda n, o: (d / n).write_text(json.dumps(o, ensure_ascii=False), encoding="utf-8")
    t0 = dt.datetime.combine(day, dt.time())
    T = [t0 + dt.timedelta(hours=i) for i in range(144)]
    temp = [round(14 + 7 * math.sin((t.hour - 9) / 24 * 2 * math.pi) + R.uniform(-.4, .4), 1) for t in T]
    days = [(day + dt.timedelta(days=i)).isoformat() for i in range(6)]
    put("weather.json", {"w": {"current": {"temperature_2m": temp[now.hour], "weather_code": 1},
                               "hourly": {"time": [t.strftime("%Y-%m-%dT%H:00") for t in T], "temperature_2m": temp, "precipitation_probability": [5] * 144},
                               "daily": {"weather_code": [1, 2, 61, 3, 0, 1], "temperature_2m_max": [21, 20, 16, 17, 22, 23], "temperature_2m_min": [7, 8, 9, 8, 9, 11],
                                         "sunrise": [x + "T06:20" for x in days], "sunset": [x + "T18:05" for x in days]}}, "a": {"current": {"us_aqi": 42}}})
    put("agents.json", {"grid": [[(R.randint(1, 55) if R.random() < (.62 if 9 <= h <= 23 else .06) else 0) for h in range(24)] for _ in range(14)]})
    ago = lambda n: (day - dt.timedelta(days=n)).isoformat()
    T = lambda title, who, note, state, n: {"title": title, "who": who, "note": note, "state": state, "created": ago(n)}
    put("tasks.json", [T("确认封面用哪一张", "Claude", "三张都已经做好，选定以后继续排版", "waiting", 1), T("备份硬盘", "Claude", "目标盘已满，先清出 200 GB", "blocked", 3),
                       T("整理去年的照片", "Codex", "按地点分好了一半", "doing", 2), T("个人网站改版", "Claude", "首页已经完成", "doing", 0), T("把录音转成文字", "Codex", "", "doing", 0)]
        + [{"title": f"示例 {i}", "state": "done", "closed": f"{day} 10:00"} for i in range(6)])
    put("reading.json", {"title": "红楼梦", "pct": 31.4, "last": (day - dt.timedelta(days=3)).isoformat(), "marks": 48, "quotes": ["原来姹紫嫣红开遍，似这般都付与断井颓垣。"]})
    room = lambda b: [round(b + 2.2 * math.sin(i / 49 * 6.28 + b) + R.uniform(-.2, .2), 1) for i in range(49)]
    H = [(n, room(b)) for n, b in (("主卧", 21), ("书房", 23), ("客厅", 22), ("次卧", 19), ("阳台", 14))]
    rooms = [{"name": n, "temp": h[-1], "hist": h, "ac": True if n == "客厅" else None, "light": n in ("书房", "客厅")} for n, h in H]
    rooms[4]["humidity"] = 61
    put("home.json", {"rooms": rooms + [{"name": "餐厅", "light": False}], "ac_on": ["客厅"], "alerts": [{"text": "扫地机拖布剩 6%", "do": "更换"}]})
    put("car.json", {"battery": 68, "range": 312, "tpms": [2.9, 2.9, 3.0, 3.0], "charging": False, "state": "停车，今天", "month_km": 640, "year_km": 12480})
    C = {"成都": (104.07, 30.67), "重庆": (106.59, 29.57), "贵阳": (106.72, 26.58), "长沙": (112.97, 28.2), "武汉": (114.27, 30.58), "西安": (108.89, 34.28),
         "宜昌": (111.28, 30.7), "桂林": (110.28, 25.28), "广州": (113.26, 23.13), "南昌": (115.88, 28.68), "绵阳": (104.69, 31.47), "广元": (105.87, 32.43)}
    tr = []
    for a, b in (("成都", "绵阳"), ("绵阳", "广元"), ("广元", "西安"), ("成都", "重庆"), ("重庆", "贵阳"), ("贵阳", "桂林"), ("桂林", "广州"), ("重庆", "宜昌"), ("宜昌", "武汉"), ("武汉", "长沙"), ("长沙", "桂林"), ("武汉", "南昌")):
        (x1, y1), (x2, y2), n, w = C[a], C[b], 160, 0
        L = math.hypot(x2 - x1, y2 - y1)
        r = []
        for i in range(n + 1):                             # a made-up road: a wandering line between two cities
            w = w * .97 + R.gauss(0, .025)
            k = i / n
            f = min(1, k * 6, (1 - k) * 6) * w
            r.append([round(y1 + (y2 - y1) * k + f * (x2 - x1) / L, 3), round(x1 + (x2 - x1) * k - f * (y2 - y1) / L, 3)])
        tr.append(r)
    put("tracks.json", tr)
    put("people.json", {"title": "红楼梦", "until": "第 31 回为止", "center": "宝玉",
                        "inner": [["贾母", "祖母"], ["黛玉", "姑母之女"], ["袭人", "大丫鬟"], ["王夫人", "母亲"], ["宝钗", "姨母之女"], ["贾政", "父亲"]],
                        "outer": [["元春", "姐，贵妃"], ["湘云", "祖母侄孙女"], ["紫鹃", "黛玉丫鬟"], ["晴雯", "丫鬟"], ["平儿", "凤姐心腹"], ["凤姐", "堂嫂，管家"], ["贾琏", "堂兄"], ["薛蟠", "宝钗之兄"], ["贾环", "异母弟"], ["探春", "异母妹"]],
                        "links": [["黛玉", "紫鹃"], ["宝钗", "薛蟠"], ["凤姐", "贾琏"], ["凤姐", "平儿"], ["贾母", "湘云"], ["贾政", "探春"], ["贾政", "贾环"]],
                        "recap": "第 31 回　晴雯跌扇顶嘴，宝玉让她撕扇取乐；湘云来府，与翠缕论阴阳，拾得金麒麟。"})
    return d
