#!/usr/bin/env python3
"""Generate YouTube-ready 1280x720 talk thumbnails for Agentic Robotics Seminar.

Uses speaker metadata and portraits from data/seminar.json + assets/people/,
bundled local fonts from assets/fonts/, and a scannable SVG QR code (via segno
when installed). Renders cleanly via headless Google Chrome CDP.

Examples:
    python3 scripts/make_thumbnail.py --all-recorded
    python3 scripts/make_thumbnail.py runhan-huang --ep 1 --theme swiss
    python3 scripts/make_thumbnail.py runhan-huang --ep 1 --theme dark --accent "#E53935" \
        --out /tmp/preview.png
"""
import argparse
import base64
import datetime
import html
import io
import json
import os
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "seminar.json")
OUT_DIR = os.path.join(ROOT, "assets", "thumbnails")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PHOTO_TYPES = ("jpg", "jpeg", "png", "webp")

THEMES = {
    "swiss": {
        "bg": "#FAFAFA",
        "ink": "#111111",
        "muted": "#52525B",
        "accent": "#C6011F",
        "border": "#E4E4E7",
        "grid": "rgba(17, 17, 17, 0.036)",
        "card_bg": "#FFFFFF",
        "qr_fg": "#111111",
        "qr_bg": "#FFFFFF",
    },
    "paper": {
        "bg": "#FFFFFF",
        "ink": "#111111",
        "muted": "#52525B",
        "accent": "#111111",
        "border": "#E4E4E7",
        "grid": "rgba(17, 17, 17, 0.03)",
        "card_bg": "#F7F7F8",
        "qr_fg": "#111111",
        "qr_bg": "#FFFFFF",
    },
    "dark": {
        "bg": "#0C0D10",
        "ink": "#F8FAFC",
        "muted": "#A1A1AA",
        "accent": "#E53935",
        "border": "#27272A",
        "grid": "rgba(255, 255, 255, 0.035)",
        "card_bg": "#14161B",
        "qr_fg": "#0C0D10",
        "qr_bg": "#FFFFFF",
    },
    "slate": {
        "bg": "#F8FAFC",
        "ink": "#0F172A",
        "muted": "#475569",
        "accent": "#1D4ED8",
        "border": "#CBD5E1",
        "grid": "rgba(15, 23, 42, 0.035)",
        "card_bg": "#FFFFFF",
        "qr_fg": "#0F172A",
        "qr_bg": "#FFFFFF",
    },
}

e = html.escape


def load_data():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def find_photo(slug):
    for ext in PHOTO_TYPES:
        p = os.path.join(ROOT, "assets", "people", f"{slug}.{ext}")
        if os.path.exists(p):
            return p
    return ""


def image_data_uri(path):
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def font_data_uri(filename):
    path = os.path.join(ROOT, "assets", "fonts", filename)
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:font/woff2;base64,{b64}"


def qr_svg_inline(url, fg="#111111", bg="#FFFFFF"):
    try:
        import segno
    except ImportError:
        return ""
    qr = segno.make(url, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", xmldecl=False, svgns=True, omitsize=True, border=1, dark=fg, light=bg)
    return buf.getvalue().decode("utf-8")


def nice_date(iso):
    if not iso:
        return "Date TBA"
    try:
        d = datetime.date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def split_title(full_title, fallback_known_for=""):
    text = (full_title or fallback_known_for or "Seminar Talk").strip()
    if ":" in text:
        head, tail = text.split(":", 1)
        return head.strip() + ":", tail.strip()
    return text, ""


def initials(name):
    return "".join(w[0] for w in name.split()[:2]).upper()


def build_html(sp, ep, theme_cfg, title_override=None, subtitle_override=None,
               date_override=None, time_override=None, qr_url="https://rua-seminar.github.io/"):
    raw_title = title_override if title_override is not None else (sp.get("talk_title") or sp.get("known_for") or "")
    head, sub = split_title(raw_title, sp.get("known_for", ""))
    if subtitle_override is not None:
        sub = subtitle_override

    date_str = date_override if date_override is not None else nice_date(sp.get("date", ""))
    if time_override:
        date_str = f"{date_str} &middot; {e(time_override)}"
    else:
        date_str = e(date_str)

    # Adaptive font sizing for longer titles/subtitles
    head_len = len(head)
    if head_len <= 10:
        head_size = "68px"
    elif head_len <= 20:
        head_size = "56px"
    else:
        head_size = "46px"

    sub_len = len(sub)
    if sub_len <= 44:
        sub_size = "37px"
    elif sub_len <= 64:
        sub_size = "32px"
    else:
        sub_size = "29px"

    ep_label = f"EP. {ep:02d}" if ep is not None else "TALK"

    photo_path = find_photo(sp["slug"])
    if photo_path:
        portrait_html = f'<img src="{image_data_uri(photo_path)}" alt="{e(sp["name"])}">'
    else:
        portrait_html = f'<div class="portrait-fallback">{e(initials(sp["name"]))}</div>'

    qr_svg = qr_svg_inline(qr_url, fg=theme_cfg["qr_fg"], bg=theme_cfg["qr_bg"])
    qr_block = f'<div class="qr-box">{qr_svg}</div>' if qr_svg else ""

    f_sans_n = font_data_uri("instrument-sans-latin-wght-normal.woff2")
    f_sans_i = font_data_uri("instrument-sans-latin-wght-italic.woff2")
    f_pop = font_data_uri("poppins-latin-500-normal.woff2")

    sub_html = f'<p class="talk-subtitle">{e(sub)}</p>' if sub else ""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
@font-face {{
  font-family: "Instrument Sans";
  src: url("{f_sans_n}") format("woff2");
  font-weight: 400 700;
  font-style: normal;
}}
@font-face {{
  font-family: "Instrument Sans";
  src: url("{f_sans_i}") format("woff2");
  font-weight: 400 700;
  font-style: italic;
}}
@font-face {{
  font-family: "Poppins";
  src: url("{f_pop}") format("woff2");
  font-weight: 500;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 1280px;
  height: 720px;
  overflow: hidden;
  background: {theme_cfg["bg"]};
  color: {theme_cfg["ink"]};
  font-family: "Instrument Sans", system-ui, -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
}}
.canvas {{
  position: relative;
  width: 1280px;
  height: 720px;
  padding: 50px 58px 46px 64px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 348px;
  column-gap: 48px;
  background-color: {theme_cfg["bg"]};
  background-image:
    linear-gradient(to right, {theme_cfg["grid"]} 1px, transparent 1px),
    linear-gradient(to bottom, {theme_cfg["grid"]} 1px, transparent 1px);
  background-size: 40px 40px;
}}
/* Crisp scalpel top edge bar */
.top-accent {{
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 6px;
  background: {theme_cfg["accent"]};
}}
.left {{
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-width: 0;
}}
.series-row {{
  display: flex;
  align-items: center;
  gap: 14px;
}}
.series-bar {{
  width: 28px;
  height: 4px;
  background: {theme_cfg["accent"]};
  flex: none;
}}
.series-name {{
  font-family: "Poppins", "Instrument Sans", sans-serif;
  font-size: 17px;
  font-weight: 500;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: {theme_cfg["muted"]};
}}
.ep-tag {{
  margin-left: 2px;
  padding: 4px 11px;
  border-radius: 3px;
  border: 1.5px solid {theme_cfg["accent"]};
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: {theme_cfg["accent"]};
  background: {theme_cfg["card_bg"]};
}}
.title-block {{
  padding: 12px 0 18px;
}}
.talk-head {{
  font-size: {head_size};
  font-weight: 700;
  line-height: 1.06;
  letter-spacing: -0.028em;
  color: {theme_cfg["ink"]};
  margin-bottom: 18px;
}}
.talk-head .colon {{
  color: {theme_cfg["accent"]};
}}
.talk-subtitle {{
  font-size: {sub_size};
  font-weight: 500;
  line-height: 1.24;
  letter-spacing: -0.015em;
  color: {theme_cfg["ink"]};
  opacity: 0.88;
  max-width: 720px;
}}
.meta-row {{
  display: flex;
  align-items: center;
  gap: 18px;
  padding-top: 22px;
  border-top: 1px solid {theme_cfg["border"]};
}}
.qr-box {{
  width: 76px;
  height: 76px;
  flex: none;
  padding: 4px;
  border-radius: 4px;
  border: 1px solid {theme_cfg["border"]};
  background: {theme_cfg["qr_bg"]};
  display: flex;
  align-items: center;
  justify-content: center;
}}
.qr-box svg {{
  width: 100%;
  height: 100%;
  display: block;
}}
.meta-text {{
  display: flex;
  flex-direction: column;
  gap: 5px;
}}
.meta-date {{
  font-size: 20px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: {theme_cfg["ink"]};
}}
.meta-urls {{
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 14px;
  letter-spacing: 0.01em;
  color: {theme_cfg["muted"]};
}}
.meta-urls span.sep {{
  margin: 0 8px;
  color: {theme_cfg["accent"]};
}}
/* Right speaker column kept cleanly clear of YouTube bottom-right timestamp */
.right {{
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-start;
  padding-top: 46px;
  padding-bottom: 72px;
}}
.portrait-frame {{
  width: 332px;
  height: 332px;
  border-radius: 6px;
  border: 1.5px solid {theme_cfg["border"]};
  overflow: hidden;
  background: {theme_cfg["card_bg"]};
  margin-bottom: 24px;
}}
.portrait-frame img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}}
.portrait-fallback {{
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  font-size: 72px;
  font-weight: 700;
  color: {theme_cfg["ink"]};
}}
.speaker-name {{
  font-size: 30px;
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.015em;
  color: {theme_cfg["ink"]};
  text-align: center;
}}
.speaker-aff {{
  margin-top: 8px;
  font-size: 19px;
  font-weight: 500;
  line-height: 1.3;
  color: {theme_cfg["muted"]};
  text-align: center;
  max-width: 332px;
}}
</style>
</head>
<body>
<div class="canvas">
  <div class="top-accent"></div>
  <div class="left">
    <div class="series-row">
      <span class="series-bar"></span>
      <span class="series-name">Agentic Robotics Seminar</span>
      <span class="ep-tag">{e(ep_label)}</span>
    </div>
    <div class="title-block">
      <h1 class="talk-head">{e(head[:-1]) + '<span class="colon">:</span>' if head.endswith(":") else e(head)}</h1>
      {sub_html}
    </div>
    <div class="meta-row">
      {qr_block}
      <div class="meta-text">
        <div class="meta-date">{date_str}</div>
        <div class="meta-urls">rua-seminar.github.io<span class="sep">&middot;</span>youtube.com/@RUASeminar</div>
      </div>
    </div>
  </div>
  <div class="right">
    <div class="portrait-frame">{portrait_html}</div>
    <div class="speaker-name">{e(sp["name"])}</div>
    <div class="speaker-aff">{e(sp["affiliation"])}</div>
  </div>
</div>
</body>
</html>
"""


def render_html_to_png(html_text, out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        html_file = os.path.join(tmpdir, "thumb.html")
        with open(html_file, "w", encoding="utf-8") as f:
            f.write(html_text)
        file_url = "file://" + html_file

        port = 9231
        chrome = subprocess.Popen(
            [CHROME, "--headless", "--disable-gpu", f"--remote-debugging-port={port}", "about:blank"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(40):
                try:
                    targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json").read())
                    ws_url = targets[0]["webSocketDebuggerUrl"]
                    break
                except Exception:
                    time.sleep(0.15)
            else:
                raise RuntimeError("Headless Chrome CDP did not start")

            u = urlparse(ws_url)
            s = socket.create_connection((u.hostname, u.port), timeout=15)
            key = base64.b64encode(b"rua-thumb-cdp-key").decode()
            s.sendall(
                f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\n"
                f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode()
            )
            buf = b""
            while b"\r\n\r\n" not in buf:
                buf += s.recv(4096)

            def send_ws(msg):
                data = msg.encode()
                mask = b"\x21\x43\x65\x87"
                hdr = bytearray([0x81])
                n = len(data)
                if n < 126:
                    hdr.append(0x80 | n)
                elif n < 65536:
                    hdr.append(0x80 | 126)
                    hdr.extend(struct.pack("!H", n))
                else:
                    hdr.append(0x80 | 127)
                    hdr.extend(struct.pack("!Q", n))
                hdr.extend(mask)
                s.sendall(bytes(hdr) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

            def recv_ws():
                def exact(k):
                    out = bytearray()
                    while len(out) < k:
                        chunk = s.recv(k - len(out))
                        if not chunk:
                            raise EOFError()
                        out.extend(chunk)
                    return bytes(out)

                while True:
                    b1, b2 = exact(2)
                    ln = b2 & 0x7F
                    if ln == 126:
                        ln = struct.unpack("!H", exact(2))[0]
                    elif ln == 127:
                        ln = struct.unpack("!Q", exact(8))[0]
                    payload = exact(ln)
                    if (b1 & 0x0F) == 1:
                        return json.loads(payload.decode())

            cid = [0]

            def cdp(method, params=None):
                cid[0] += 1
                my = cid[0]
                send_ws(json.dumps({"id": my, "method": method, "params": params or {}}))
                while True:
                    m = recv_ws()
                    if m.get("id") == my:
                        return m

            cdp("Page.enable")
            cdp("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False})
            cdp("Page.navigate", {"url": file_url})
            time.sleep(0.6)
            cdp("Runtime.evaluate", {"expression": "document.fonts.ready.then(() => true)", "awaitPromise": True})
            time.sleep(0.15)
            shot = cdp("Page.captureScreenshot", {"format": "png", "clip": {"x": 0, "y": 0, "width": 1280, "height": 720, "scale": 1}})
            with open(out_path, "wb") as f:
                f.write(base64.b64decode(shot["result"]["data"]))
            print("wrote", out_path)
        finally:
            chrome.terminate()
            chrome.wait(timeout=5)


def resolve_theme(args):
    cfg = dict(THEMES[args.theme])
    for key in ("bg", "ink", "muted", "accent", "border"):
        val = getattr(args, key, None)
        if val:
            cfg[key] = val
    return cfg


def main():
    p = argparse.ArgumentParser(description="Generate 1280x720 talk thumbnails from data/seminar.json")
    p.add_argument("slug", nargs="?", help="Speaker slug in data/seminar.json")
    p.add_argument("--all-recorded", action="store_true", help="Generate thumbnails for all speakers with video_url")
    p.add_argument("--ep", type=int, default=None, help="Episode number (e.g. 1 -> EP. 01)")
    p.add_argument("--theme", choices=sorted(THEMES.keys()), default="swiss", help="Color theme preset")
    p.add_argument("--bg", help="Override background hex color")
    p.add_argument("--ink", help="Override primary text hex color")
    p.add_argument("--muted", help="Override secondary text hex color")
    p.add_argument("--accent", help="Override accent hex color")
    p.add_argument("--border", help="Override border hex color")
    p.add_argument("--title", help="Override talk title")
    p.add_argument("--subtitle", help="Override subtitle")
    p.add_argument("--date", help="Override date string")
    p.add_argument("--time", help="Optional time string appended after date")
    p.add_argument("--qr-url", default="https://rua-seminar.github.io/", help="URL encoded in QR code")
    p.add_argument("--out", help="Output PNG path (single-speaker mode)")
    args = p.parse_args()

    data = load_data()
    theme_cfg = resolve_theme(args)

    if args.all_recorded:
        recorded = [s for s in data["speakers"] if s.get("video_url")]
        recorded.sort(key=lambda s: (s.get("date") or "9999-99-99", s["slug"]))
        for idx, sp in enumerate(recorded, start=1):
            out = os.path.join(OUT_DIR, f"ep{idx:02d}-{sp['slug']}.png")
            html_text = build_html(sp, idx, theme_cfg, qr_url=args.qr_url)
            render_html_to_png(html_text, out)
        return

    if not args.slug:
        p.error("specify a speaker slug or --all-recorded")

    matches = [s for s in data["speakers"] if s["slug"] == args.slug]
    if not matches:
        p.error(f"unknown speaker slug: {args.slug}")
    sp = matches[0]
    ep = args.ep
    if args.out:
        out = args.out
    elif ep is not None:
        out = os.path.join(OUT_DIR, f"ep{ep:02d}-{sp['slug']}.png")
    else:
        out = os.path.join(OUT_DIR, f"{sp['slug']}.png")

    html_text = build_html(
        sp,
        ep,
        theme_cfg,
        title_override=args.title,
        subtitle_override=args.subtitle,
        date_override=args.date,
        time_override=args.time,
        qr_url=args.qr_url,
    )
    render_html_to_png(html_text, out)


if __name__ == "__main__":
    main()
