#!/usr/bin/env python3
"""Kindle Desk, computer side. Run `desk.py -h`. State lives in ~/.kindle-desk (override: KINDLE_DESK_HOME)."""
import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

for s in (sys.stdout, sys.stderr):
    if s and hasattr(s, "reconfigure"):
        s.reconfigure(encoding="utf-8", errors="replace")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
MIN_PY = (3, 9)
if sys.version_info < MIN_PY:
    sys.exit("需要 Python 3.9 或更高版本")
import data  # noqa: E402
import pages  # noqa: E402
from pages import DATA, ROOT, load  # noqa: E402

CONF, KEY, OUT, KIT = ROOT / "config.json", ROOT / "kindle_key", ROOT / "out", HERE.parent / "kindle"
B = "/mnt/us/kindle-desk"
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}
# code: (name, screen)
MODELS = {
    "PW": ("Paperwhite 1（2012）", (758, 1024)), "PW2": ("Paperwhite 2（2013）", (758, 1024)), "PW3": ("Paperwhite 3（2015）", (1072, 1448)),
    "PW4": ("Paperwhite 4（2018）", (1072, 1448)), "PW5": ("Paperwhite 5（2021）", (1236, 1648)), "PW6": ("Paperwhite 6（2024）", (1264, 1680)),
    "KV": ("Voyage（2014）", (1072, 1448)), "KOA": ("Oasis 1（2016）", (1072, 1448)), "KOA2": ("Oasis 2（2017）", (1264, 1680)), "KOA3": ("Oasis 3（2019）", (1264, 1680)),
    "KT2": ("入门款第 7 代（2014）", (600, 800)), "KT3": ("入门款第 8 代（2016）", (600, 800)), "KT4": ("入门款第 10 代（2019）", (600, 800)),
    "KT5": ("入门款第 11 代（2022）", (1072, 1448)), "KT6": ("入门款（2024）", (1072, 1448)), "KS": ("Scribe（2022）", (1860, 2480)),
    "KS2": ("Scribe（2024）", (1860, 2480)), "CS": ("Colorsoft（2024）", (1264, 1680)),
}


def conf():
    return load(CONF, {}) or {}


def put_conf(**kw):
    c = {**conf(), **kw}
    ROOT.mkdir(parents=True, exist_ok=True)
    CONF.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
    return c


def log(*a):
    line = f"{dt.datetime.now():%m-%d %H:%M:%S} " + " ".join(map(str, a))
    if sys.stdout:
        print(line, flush=True)
    ROOT.mkdir(parents=True, exist_ok=True)
    f = ROOT / "desk.log"
    if f.exists() and f.stat().st_size > 200_000:
        f.write_text(f.read_text(encoding="utf-8")[-50_000:], encoding="utf-8")
    with open(f, "a", encoding="utf-8") as h:
        h.write(line + "\n")


def ssh(cmd, stdin=None, timeout=60):
    c = conf()
    if not c.get("ip"):
        raise RuntimeError("还没有设置 Kindle 的 IP：desk.py set ip=…")
    r = subprocess.run(["ssh", "-i", str(c.get("key") or KEY), "-p", str(c.get("port", 2222)), "-o", "ConnectTimeout=6", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR",
                        "-o", "StrictHostKeyChecking=accept-new", "-o", f"UserKnownHostsFile={ROOT / 'known_hosts'}", f"root@{c['ip']}", cmd],
                       input=stdin if stdin is not None else b"", capture_output=True, timeout=timeout, **NOWIN)
    if r.returncode:
        raise RuntimeError(f"ssh rc={r.returncode} " + r.stderr.decode("utf-8", "replace").strip()[-200:])
    return r.stdout.decode("utf-8", "replace")


def online():
    try:
        return ssh("echo ok", timeout=15).strip() == "ok"
    except Exception:
        return False


# ---------------- setup ----------------
def ver(s):
    return tuple(int(x) for x in re.findall(r"\d+", s))


def cmd_detect(a):
    """Find a Kindle on the USB cable and read its firmware."""
    if os.name == "nt":
        roots = [Path(f"{c}:/") for c in "DEFGHIJKLMNOPQRSTUVWXYZ"]
    else:
        roots = [p for g in ("/Volumes/*", "/media/*/*", "/run/media/*/*", "/mnt/*") for p in Path("/").glob(g[1:])]
    n = 0
    for r in roots:
        try:
            v = (r / "system/version.txt").read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            continue
        m = re.search(r"Kindle ([\d.]+)", v)
        if m and (r / "documents").is_dir():
            n += 1
            free = shutil.disk_usage(r).free // 1_000_000
            print(f"Kindle 在 {r}，固件 {m[1]}，剩余空间 {free:,} MB")
    if not n:
        print("没有找到。换一根能传数据的线，解锁屏幕再试；2024 年以后的型号不显示盘符，需要用户在 设置 → 设备选项 → 设备信息 里看固件")
        return 1
    print("型号读不出来，请用户看机身背面或设置里的设备信息")


def cmd_check(a):
    """Which jailbreaks list this model and firmware (live data from kindlemodding.org)."""
    m = a.model.upper()
    if m not in MODELS:
        sys.exit("型号代码：\n" + "\n".join(f"  {k:5} {v[0]}" for k, v in MODELS.items()))
    if not ver(a.firmware):
        sys.exit("固件版本要写成 5.18.2 这样")
    jb = data.get("https://kindlemodding.org/jailbreaks.json")
    hit = []
    for j in jb:
        for f in j.get("firmwares", []):
            o = f.get("outliers") or {}
            if m not in j.get("models", []) or not ("all" in f["models"] or m in f["models"]) or a.firmware in o.get("denied", []):
                continue
            if a.firmware in o.get("accepted", []) or ver(f["min"]) <= ver(a.firmware) <= ver(f["max"]):
                hit.append(j)
                break
    print(f"{MODELS[m][0]}，固件 {a.firmware}")
    if not hit:
        print("官方列表里暂时没有可用的方法。不要升级固件，过一段时间再查。")
    for j in hit:
        need = [x for x, on in (("需要已注册账号", j.get("registration")), ("需要带广告的版本", j.get("ads"))) if on]
        print(f"- {j['name']}  https://kindlemodding.org{j['url']}  {'，'.join(need) or '不需要注册账号'}")
    put_conf(model=m, firmware=a.firmware, size=list(MODELS[m][1]))


def cmd_backup(a):
    src = Path(a.source)
    src = src / "documents" if (src / "documents").is_dir() else src
    if not src.is_dir():
        sys.exit(f"找不到 {src}")
    dst = ROOT / "backup" / f"{dt.datetime.now():%Y%m%d-%H%M%S}"
    md = lambda p: hashlib.md5(p.read_bytes()).hexdigest()
    n = size = 0
    bad = []
    for f in (x for x in src.rglob("*") if x.is_file()):
        t = dst / "documents" / f.relative_to(src)
        t.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(f, t)
            ok = md(f) == md(t)
        except OSError:
            ok = False
        n, size = n + 1, size + f.stat().st_size
        if not ok:
            bad.append(str(f.relative_to(src)))
    print(f"备份 {n} 个文件，{size / 1e6:.0f} MB，位置 {dst}")
    if bad or not n:
        sys.exit("没有备份完整：" + "、".join(bad[:10]) if bad else "没有找到任何文件")
    print("逐个核对过，内容一致")


def cmd_init(a):
    """Private key, city, fonts."""
    for d in (DATA, OUT, ROOT / "fonts"):
        d.mkdir(parents=True, exist_ok=True)
    if not KEY.exists():
        subprocess.run(["ssh-keygen", "-q", "-t", "rsa", "-m", "PEM", "-b", "3072", "-N", "", "-C", "kindle-desk", "-f", str(KEY)], check=True)
        print("已生成专用密钥", KEY)
    if a.city:
        r = data.find_city(a.city)
        if not r:
            sys.exit(f"没有找到城市 {a.city}，换个写法试试")
        put_conf(city=r[0])
        (DATA / "weather.json").unlink(missing_ok=True)
        print("城市：", r[0]["name"], r[0]["area"], "" if len(r) == 1 else "　其他同名：" + "；".join(x["area"] for x in r[1:]))
    c = conf()
    if "pages" not in c:
        put_conf(pages=list(pages.NAMES))
    if a.fonts:
        for f, u in (("NotoSansSC.ttf", "ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf"), ("NotoSerifSC.ttf", "ofl/notoserifsc/NotoSerifSC%5Bwght%5D.ttf")):
            t = ROOT / "fonts" / f
            if t.exists():
                continue
            for base in ("https://raw.githubusercontent.com/google/fonts/main/", "https://cdn.jsdelivr.net/gh/google/fonts@main/"):
                try:
                    with urllib.request.urlopen(base + u, timeout=60) as r, open(t.with_suffix(".part"), "wb") as h:
                        shutil.copyfileobj(r, h)
                    os.replace(t.with_suffix(".part"), t)
                    print("字体", f)
                    break
                except Exception as x:
                    print("字体下载失败：", type(x).__name__)
            else:
                print(f"{f} 没有下载成功，先用系统字体，不影响使用")


def cmd_pair(a):
    """Write the 'Kindle Desk' book that opens the connection."""
    if not KEY.exists():
        sys.exit("先运行 desk.py init")
    t = (KIT / "book.sh").read_text(encoding="utf-8").replace("@PUBKEY@", KEY.with_suffix(".pub").read_text().strip()).replace("@BOOT@", (KIT / "boot.sh").read_text(encoding="utf-8").strip())
    d = Path(a.to) if a.to else OUT
    d = d / "documents" if (d / "documents").is_dir() else d
    d.mkdir(parents=True, exist_ok=True)
    f = d / "KindleDesk.sh"
    f.write_bytes(t.replace("\r", "").encode())
    print("已写入", f)


def tarball(files):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for name, raw in files:
            i = tarfile.TarInfo(name)
            i.size, i.mode, i.mtime = len(raw), 0o755 if name.endswith(".sh") else 0o644, int(time.time())
            t.addfile(i, io.BytesIO(raw))
    return b.getvalue()


# stop the device program and wait until it is really gone (it finishes its current sleep first)
STOP = f"P=$(cat {B}/desk.pid 2>/dev/null); [ -n \"$P\" ] && kill $P 2>/dev/null; i=0; while [ -n \"$P\" ] && kill -0 $P 2>/dev/null && [ $i -lt 20 ]; do sleep 1; i=$((i+1)); done; "


def cmd_install(a):
    """Device scripts + start at boot."""
    r = ssh("eips -i 2>/dev/null | grep -E 'xres:|yres:'; true")
    m = re.search(r"xres:\s*(\d+)\s+yres:\s*(\d+)", r)
    c = conf()
    if m:
        c = put_conf(size=[int(m[1]), int(m[2])])
    elif not c.get("size"):
        sys.exit("读不到屏幕尺寸，先运行 desk.py check 型号 固件")
    w, h = c["size"]
    kit = [(n, (KIT / n).read_bytes().replace(b"\r", b"")) for n in ("desk.sh", "boot.sh")]
    kit += [("desk.conf", f"WIDTH={w}\nROTATE={int(c.get('rotate_minutes', 0)) * 60}\nBATTERY={int(bool(c.get('on_battery', True)))}\nWAKE={int(c.get('wake_minutes', 60)) * 60}\n".encode()), ("key.pub", KEY.with_suffix(".pub").read_bytes() if KEY.with_suffix(".pub").exists() else b"")]
    print(ssh(f"mkdir -p {B}/pages && tar xf - -C {B} && sh -n {B}/desk.sh && sh -n {B}/boot.sh && {{ {STOP} rm -f {B}/desk.pid; ls {B}; }}", tarball([k for k in kit if k[1]])))
    # /mnt/us/emergency.sh is run at boot by jailbreaks that ship jb.sh; keep whatever is already there
    print(ssh(f"""F=/mnt/us/emergency.sh; L='sh {B}/boot.sh # kindle-desk'
if [ ! -d /var/local/kmc ] && [ ! -f /etc/upstart/kmc.conf ]; then echo "没有开机钩子：重启后要点一次 Kindle Desk 这本书"; else
[ -f $F ] || echo '#!/bin/sh' > $F
grep -qF "$L" $F || {{ cp $F $F.before-kindle-desk; {{ head -1 $F; echo "$L"; tail -n +2 $F; }} > $F.t && mv $F.t $F; }}
sh -n $F && echo "开机自动启动：已设置"; fi
setsid sh {B}/desk.sh >/dev/null 2>&1 & sleep 2; if kill -0 $(cat {B}/desk.pid) 2>/dev/null; then echo "看板程序：运行中"; else echo "看板程序没有启动"; exit 1; fi"""))
    print(f"屏幕 {w}x{h}")


def cmd_uninstall(a):
    print(ssh(f"""{STOP}
lipc-set-prop -i com.lab126.powerd preventScreenSaver 0
kill -CONT $(pidof minerva_service) 2>/dev/null
[ -f {B}/light.saved ] && lipc-set-prop -i com.lab126.powerd flIntensity $(cat {B}/light.saved)
F=/mnt/us/emergency.sh; [ -f $F ] && grep -v '# kindle-desk$' $F > $F.t && mv $F.t $F; rm -f $F.before-kindle-desk
initctl start framework >/dev/null 2>&1; initctl start lab126_gui >/dev/null 2>&1
rm -rf {B} /mnt/us/documents/KindleDesk.sh; echo 已卸载"""))


# ---------------- everyday ----------------
def build(demo=False):
    from render import render
    if demo:
        pages.DATA = data.DATA = Path(demo)
    keys = pages.available(conf().get("pages") or list(pages.NAMES))
    if not keys:
        raise RuntimeError("还没有任何页面的数据")
    pages.use(keys)
    size, d = tuple(conf().get("size") or (1264, 1680)), OUT / "demo" if demo else OUT

    def one(k):
        try:
            return k, render(pages.BUILD[k](), d / f"{k}.png", size)
        except Exception as x:
            log("页面", k, "失败：", type(x).__name__, str(x)[:200])
            return k, None
    with cf.ThreadPoolExecutor(3) as ex:
        return [(k, f) for k, f in ex.map(one, keys) if f]


def push(done):
    files = [(f"{i}.png", f.read_bytes()) for i, (_, f) in enumerate(done)]
    keep = "|".join(n for n, _ in files)
    ssh(f"cd {B}/pages && rm -rf .new && mkdir .new && tar xf - -C .new && mv -f .new/*.png . && rmdir .new && for f in [0-9]*.png; do case $f in {keep}) ;; *) rm -f $f;; esac; done; "
        f"[ $(cat ../page 2>/dev/null || echo 0) -lt {len(files)} ] || echo 0 > ../page; date +%s > ../pushed", tarball(files), 90)


def cmd_once(a):
    if not online():
        log("Kindle 不在线（没插电时会休眠，属于正常）")
        return 0 if not a.force else 1
    c = conf()
    data.collect(c, log)
    try:
        data.reading(ssh)
    except Exception as x:
        log("阅读数据：", type(x).__name__, str(x)[:120])
    done = build()
    push(done)
    log("已更新", len(done), "页：", "、".join(pages.NAMES[k] for k, _ in done))


def cmd_run(a):
    """Stay running: update at once when the Kindle wakes up, then every --minutes."""
    was, last = False, 0
    while True:
        try:
            now = online()
            if now and (not was or time.time() - last >= a.minutes * 60):
                cmd_once(argparse.Namespace(force=False))
                last = time.time()
            was = now
        except Exception as x:
            log("出错：", type(x).__name__, str(x)[:200])
            last = time.time()
        time.sleep(8)          # on battery the Kindle is only awake for about a minute


def cmd_preview(a):
    if a.demo:
        import demo
        done = build(demo.write(ROOT / "demo"))
    else:
        data.collect(conf(), log)
        done = build()
    for k, f in done:
        print(f"{pages.NAMES[k]:6} {f}")


def to_nas(*names):
    """Copy data files to the always-on machine set as nas=user@host:/path/state/data."""
    f = [str(DATA / n) for n in names if (DATA / n).exists()]
    if conf().get("nas") and f:
        r = subprocess.run(["scp", "-q", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", *f, conf()["nas"].rstrip("/") + "/"], capture_output=True, timeout=60, **NOWIN)
        print("已送到 NAS" if r.returncode == 0 else "没送到 NAS：" + r.stderr.decode("utf-8", "replace").strip()[-160:])
        return r.returncode
    return 0


def cmd_sync(a):
    if not conf().get("nas"):
        sys.exit("先设置：desk.py set nas=用户@主机:/路径/state/data")
    data.agents(conf())
    return to_nas("tasks.json", "agents.json")


def cmd_task(a):
    L = load(DATA / "tasks.json", []) or []
    now = f"{dt.datetime.now():%Y-%m-%d %H:%M}"
    t = next((x for x in L if x["title"] == a.title), None)
    if not t:
        t = {"title": a.title, "created": now}
        L.insert(0, t)
    t["state"] = a.state
    t["who"] = a.who or t.get("who", "")
    t["note"] = a.note if a.note is not None else t.get("note", "")
    if a.state == "done":
        t["closed"] = now
    L = [x for x in L if x["state"] != "done"] + [x for x in L if x["state"] == "done"][:60]
    data.save("tasks.json", L)
    print(f"{t['state']}  {t['title']}")
    to_nas("tasks.json")


def cmd_set(a):
    kw = {}
    for p in a.pairs:
        k, _, v = p.partition("=")
        if re.search(r"token|password|secret|cookie", k, re.I):
            sys.exit("密钥不要写在命令里，请自己写进 " + str(ROOT / "secrets.env"))
        try:
            kw[k] = json.loads(v)
        except ValueError:
            kw[k] = v
    put_conf(**kw)
    print("已保存：", "、".join(kw))


def cmd_schedule(a):
    """Start `desk.py run` at login."""
    py, me = Path(sys.executable), HERE / "desk.py"
    if os.name == "nt":
        w = py.with_name("pythonw.exe")
        f = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/Kindle Desk.vbs"
        body = f'CreateObject("WScript.Shell").Run """{w if w.exists() else py}"" ""{me}"" run", 0, False\r\n'
        enc, start = "utf-16", ["wscript", str(f)]
    elif sys.platform == "darwin":
        f = Path.home() / "Library/LaunchAgents/kindle-desk.plist"
        body = ('<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict><key>Label</key><string>kindle-desk</string>'
                f'<key>ProgramArguments</key><array><string>{py}</string><string>{me}</string><string>run</string></array><key>RunAtLoad</key><true/><key>KeepAlive</key><true/></dict></plist>')
        enc, start = "utf-8", ["launchctl", "load", "-w", str(f)]
    else:
        f = Path.home() / ".config/systemd/user/kindle-desk.service"
        body = f'[Unit]\nDescription=Kindle Desk\n[Service]\nExecStart="{py}" "{me}" run\nRestart=always\nRestartSec=30\n[Install]\nWantedBy=default.target\n'
        enc, start = "utf-8", ["systemctl", "--user", "enable", "--now", "kindle-desk"]
    if a.remove:
        f.unlink(missing_ok=True)
        print("已取消开机启动；正在运行的那个，重启电脑后就没有了")
    elif not a.apply:
        print(f"将写入：{f}\n内容：{body.strip()}\n确认后加 --apply")
    else:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body, encoding=enc)
        subprocess.run(start, check=True)
        print("已设置开机启动，并且现在就开始运行")


def cmd_map(a):
    """Base map for routes outside China: Natural Earth, cropped on this computer."""
    import basemap
    P = [p for r in pages.routes() for p in r]
    if not P:
        sys.exit("还没有路线：先接上车的数据，运行一次 preview")
    x, y = [p[0] for p in P], [p[1] for p in P]
    print("下载全世界的底图（约 50 MB，只需一次），在本机裁剪，不会把路线发出去")
    m = basemap.build([min(x) - 12, min(y) - 12, max(x) + 12, max(y) + 12], ROOT / "natural-earth")
    (DATA / "map.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    print("已生成", DATA / "map.json")


def cmd_doctor(a):
    from render import browser
    ok = lambda n, v, tip="": print(("✓ " if v else "✗ ") + n + ("" if v or not tip else "：" + tip))
    ok("浏览器", browser(), "安装 Chrome 或 Edge")
    ok("ssh", shutil.which("ssh") and shutil.which("ssh-keygen"), "安装 OpenSSH 客户端")
    c = conf()
    ok("专用密钥", KEY.exists() or c.get("key"), "desk.py init")
    ok("城市", c.get("city"), "desk.py init --city 城市名")
    ok("开源字体", (ROOT / "fonts/NotoSansSC.ttf").exists(), "可选，desk.py init --fonts")
    ok("Kindle 地址", c.get("ip"), "desk.py set ip=…")
    if not c.get("ip"):
        return
    try:
        print(ssh(f"""cat /sys/class/power_supply/*/pluggedin /sys/class/power_supply/*/online 2>/dev/null | grep -q '^1' && echo '✓ 插着充电器：约每 10 分钟更新' || echo '- 没插充电器：每小时醒来更新一次，其余时间在睡觉，连不上是正常的'
[ -s {B}/desk.pid ] && kill -0 $(cat {B}/desk.pid) 2>/dev/null && echo '✓ 看板程序在运行' || echo '✗ 看板程序没在运行：desk.py install'
echo "  页面 $(ls {B}/pages 2>/dev/null | wc -l) 张，当前第 $(cat {B}/page 2>/dev/null || echo 0) 张"; tail -5 {B}/desk.log 2>/dev/null; true""").strip())
    except Exception as x:
        ok("连接 Kindle", False, f"{x}。唤醒 Kindle，确认在同一个 Wi-Fi，再点一次 Kindle Desk 这本书")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="c", required=True)

    def add(n, f, h, *args):
        q = s.add_parser(n, help=h)
        for names, kw in args:
            q.add_argument(*names, **kw)
        q.set_defaults(f=f)
    T = {"action": "store_true"}
    add("detect", cmd_detect, "找到插着数据线的 Kindle，读出固件版本")
    add("sync", cmd_sync, "把任务和工作时间送到 NAS")
    add("check", cmd_check, "这个型号和固件能用哪种越狱", (["model"], {}), (["firmware"], {}))
    add("backup", cmd_backup, "备份 Kindle 里的文件并逐个核对", (["source"], {"help": "Kindle 盘符或目录"}))
    add("init", cmd_init, "生成密钥、设置城市、下载字体", (["--city"], {}), (["--fonts"], T))
    add("pair", cmd_pair, "生成 Kindle Desk 这本“书”", (["--to"], {"help": "Kindle 盘符"}))
    add("set", cmd_set, "修改设置，如 ip=192.168.1.50", (["pairs"], {"nargs": "+"}))
    add("install", cmd_install, "把看板程序装进 Kindle")
    add("uninstall", cmd_uninstall, "从 Kindle 卸载")
    add("preview", cmd_preview, "只在电脑上生成图片", (["--demo"], T))
    add("once", cmd_once, "更新一次", (["--force"], T))
    add("run", cmd_run, "一直运行，定时更新", (["--minutes"], {"type": int, "default": 10}))
    add("schedule", cmd_schedule, "开机自动运行", (["--apply"], T), (["--remove"], T))
    add("task", cmd_task, "登记一件事", (["title"], {}), (["--state"], {"choices": ["waiting", "blocked", "doing", "done"], "default": "doing"}), (["--who"], {}), (["--note"], {}))
    add("map", cmd_map, "给中国以外的路线生成底图")
    add("doctor", cmd_doctor, "检查哪里没好")
    a = p.parse_args()
    try:
        sys.exit(a.f(a))
    except (RuntimeError, subprocess.SubprocessError, OSError) as x:
        sys.exit(f"没有完成：{x}")


if __name__ == "__main__":
    main()
