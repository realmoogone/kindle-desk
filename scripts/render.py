"""HTML (drawn for 1264x1680) -> 16-grey PNG at the Kindle's own resolution, using an installed Chrome / Edge / Chromium."""
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

W, H = 1264, 1680


def browser():
    c = [os.environ.get("CHROME_BIN")]
    for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.environ.get(base):
            c += [rf"{os.environ[base]}\Google\Chrome\Application\chrome.exe", rf"{os.environ[base]}\Microsoft\Edge\Application\msedge.exe"]
    c += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
          "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    c += [shutil.which(x) for x in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge")]
    return next((x for x in c if x and Path(x).exists()), None)


def render(html: str, out: Path, size=(W, H)):
    exe = browser()
    if not exe:
        raise RuntimeError("没有找到 Chrome 或 Edge，请先安装，或用环境变量 CHROME_BIN 指定路径")
    w, h = size
    k = min(w / W, h / H)
    dsf = max(1, math.ceil(k))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        page, raw = Path(t) / "p.html", Path(t) / "p.png"
        page.write_text(html, encoding="utf-8")
        cmd = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--allow-file-access-from-files", f"--user-data-dir={Path(t) / 'profile'}",
               f"--force-device-scale-factor={dsf}", f"--window-size={W},{H}", "--virtual-time-budget=3000", f"--screenshot={raw}", page.as_uri()]
        if os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() == 0:
            cmd.insert(1, "--no-sandbox")
        r = subprocess.run(cmd, capture_output=True, timeout=90)
        if not raw.exists():
            raise RuntimeError("浏览器没有生成截图: " + r.stderr.decode("utf-8", "replace")[-300:])
        im = Image.open(raw).convert("L")
        im.load()
    fit = (round(W * k), round(H * k))
    if im.size != fit:
        im = im.resize(fit, Image.LANCZOS)
    if fit != (w, h):                                   # tiny aspect differences between models: pad with the page colour
        bg = Image.new("L", (w, h), im.getpixel((2, 2)))
        bg.paste(im, ((w - fit[0]) // 2, (h - fit[1]) // 2))
        im = bg
    # fixed 16-step ramp: black and white stay pure, everything else is dithered
    ramp = Image.new("P", (1, 1))
    ramp.putpalette([v for i in range(16) for v in (i * 17,) * 3] + [255] * (768 - 48))
    im = im.convert("RGB").quantize(palette=ramp, dither=Image.Dither.FLOYDSTEINBERG).convert("L")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.png")
    im.save(tmp, optimize=True)
    os.replace(tmp, out)
    return out
