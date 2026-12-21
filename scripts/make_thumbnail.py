#!/usr/bin/env python3
"""Generate Swiss Minimalist 1280x720 YouTube talk thumbnails (Option 2: Inter + D2 Grid).

Uses speaker metadata and portraits from data/seminar.json + assets/people/,
bundled local fonts from assets/fonts/, the D2 Swiss Kinetic Grid logo from
assets/logo-grid.svg, and a scannable SVG QR code (via segno) pointing directly
to each talk's YouTube recording (or Zoom join link for upcoming talks).

Presets:
    rua (default) — Pure Inter Swiss Modernist + D2 Grid (#FFFFFF / #000000)
    serif         — EB Garamond Editorial Poster + D2 Grid
    colloquium    — Warm University Colloquium (#F6F3EC / #0D1F3C / #9E2A2B)
    dark          — Editorial Obsidian Dark (#0A0A0A / #F5F5F5 / #E53935)

Examples:
    python3 scripts/make_thumbnail.py --all-dated
    python3 scripts/make_thumbnail.py --all-recorded
    python3 scripts/make_thumbnail.py runhan-huang --ep 1 --theme serif --out /tmp/preview.png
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
LOGO_GRID = os.path.join(ROOT, "assets", "logo-grid.svg")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PHOTO_TYPES = ("jpg", "jpeg", "png", "webp")
CHANNEL_TEXT = "youtube.com/@RUASeminar"

THEMES = {
    "rua": {
        "bg": "#FFFFFF",
        "ink": "#000000",
        "body": "#1F1F1F",
        "muted": "#555555",
        "accent": "#000000",
        "rule": "#000000",
        "rule_soft": "#E5E5E5",
        "zoom_color": "#000000",
        "qr_fg": "#000000",
        "qr_bg": "#FFFFFF",
        "qr_border": 0,
        "qr_pad_bg": "transparent",
        "poster_frame": False,
        "mat_frame": False,
        "italic_kicker": False,
        "pure_inter": True,
        "series_label": "RUA Seminar",
        "use_grid_logo": True,
    },
    "serif": {
        "bg": "#FFFFFF",
        "ink": "#000000",
        "body": "#1A1A1A",
        "muted": "#555555",
        "accent": "#C6011F",
        "rule": "#000000",
        "rule_soft": "#E0E0E0",
        "zoom_color": "#000000",
        "qr_fg": "#000000",
        "qr_bg": "#FFFFFF",
        "qr_border": 0,
        "qr_pad_bg": "transparent",
        "poster_frame": False,
        "mat_frame": False,
        "italic_kicker": False,
        "pure_inter": False,
        "series_label": "RUA Seminar",
        "use_grid_logo": True,
    },
    "colloquium": {
        "bg": "#F6F3EC",
        "ink": "#0D1F3C",
        "body": "#1E3252",
        "muted": "#4A5568",
        "accent": "#9E2A2B",
        "rule": "rgba(13, 31, 60, 0.22)",
        "rule_soft": "rgba(13, 31, 60, 0.18)",
        "zoom_color": "#9E2A2B",
        "qr_fg": "#0D1F3C",
        "qr_bg": "#F6F3EC",
        "qr_border": 0,
        "qr_pad_bg": "transparent",
        "poster_frame": True,
        "mat_frame": True,
        "italic_kicker": True,
        "pure_inter": False,
        "series_label": "Robot Use Agent Seminar",
        "use_grid_logo": False,
    },
    "dark": {
        "bg": "#0A0A0A",
        "ink": "#FFFFFF",
        "body": "#D4D4D4",
        "muted": "#8A8A8A",
        "accent": "#E53935",
        "rule": "#2A2A2A",
        "rule_soft": "#2A2A2A",
        "zoom_color": "#D4D4D4",
        "qr_fg": "#0A0A0A",
        "qr_bg": "#FFFFFF",
        "qr_border": 2,
        "qr_pad_bg": "#FFFFFF",
        "poster_frame": False,
        "mat_frame": False,
        "italic_kicker": False,
        "pure_inter": True,
        "series_label": "RUA Seminar",
        "use_grid_logo": True,
    },
}

L1_MARK_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="34" height="34" aria-hidden="true">
  <path d="M 40.5 9.1 A 24.5 24.5 0 1 1 23.5 9.1"
        fill="none" stroke="{ink}" stroke-width="3.2" stroke-linecap="round"/>
  <polygon points="36.2,7.5 43.2,6.2 40.8,13.1" fill="{ink}"/>
  <line x1="32" y1="6.5" x2="32" y2="21"
        stroke="{ink}" stroke-width="4.2" stroke-linecap="round"/>
  <rect x="17.5" y="19" width="29" height="5.2" rx="1.6" fill="{ink}"/>
  <path d="M 20.5 23 V 34.5 L 25.2 40.5 V 43.2"
        fill="none" stroke="{ink}" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M 43.5 23 V 34.5 L 38.8 40.5 V 43.2"
        fill="none" stroke="{ink}" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="32" cy="37" r="4.8" fill="{accent}"/>
</svg>"""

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
    if ext == "svg":
        mime = "image/svg+xml"
    elif ext in ("jpg", "jpeg"):
        mime = "image/jpeg"
    else:
        mime = f"image/{ext}"
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def font_data_uri(filename):
    path = os.path.join(ROOT, "assets", "fonts", filename)
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:font/woff2;base64,{b64}"


def qr_svg_inline(url, fg="#000000", bg="#FFFFFF", border=0):
    try:
        import segno
    except ImportError:
        return ""
    qr = segno.make(url, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", xmldecl=False, svgns=True, omitsize=True, border=border, dark=fg, light=bg)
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
        return head.strip(), tail.strip()
    return text, ""


def strip_scheme(url):
    for prefix in ("https://", "http://"):
        if url.startswith(prefix):
            return url[len(prefix):]
    return url


def initials(name):
    return "".join(w[0] for w in name.split()[:2]).upper()


def resolve_qr_url(sp, sem, explicit_qr_url):
    if explicit_qr_url:
        return explicit_qr_url
    if sp.get("video_url"):
        return sp["video_url"]
    if sem.get("join_url"):
        return sem["join_url"]
    return "https://rua-seminar.github.io/"


def build_html(sp, sem, ep, theme_cfg, title_override=None, subtitle_override=None,
               date_override=None, time_override=None, zoom_override=None,
               passcode_override=None, qr_url=None):
    raw_title = title_override if title_override is not None else (sp.get("talk_title") or sp.get("known_for") or "")
    head, sub = split_title(raw_title, sp.get("known_for", ""))
    if subtitle_override is not None:
        sub = subtitle_override

    base_date = date_override if date_override is not None else nice_date(sp.get("date", ""))
    time_str = time_override if time_override is not None else (sp.get("time") or "")
    date_line = f"{base_date} · {time_str}" if time_str else base_date

    zoom_url = zoom_override if zoom_override is not None else (sp.get("join_url") or sem.get("join_url") or "")
    passcode = passcode_override if passcode_override is not None else (sp.get("join_passcode") or sem.get("join_passcode") or "")

    pure_inter = theme_cfg.get("pure_inter", True)
    head_len = len(head)
    sub_len = len(sub)
    if pure_inter:
        if head_len <= 10:
            head_size = "74px"
        elif head_len <= 22:
            head_size = "58px"
        else:
            head_size = "48px"
        if sub_len <= 44:
            sub_size = "40px"
        elif sub_len <= 64:
            sub_size = "35px"
        else:
            sub_size = "30px"
        title_font = '"Inter", -apple-system, sans-serif'
        title_weight = "700"
        title_track = "-0.04em"
        sub_track = "-0.025em"
        sub_lh = "1.18"
        name_font = '"Inter", -apple-system, sans-serif'
        name_size = "32px"
        name_weight = "600"
        name_track = "-0.025em"
        meta_font = '"Inter", -apple-system, sans-serif'
        rule_h = "2px"
    else:
        if head_len <= 10:
            head_size = "76px"
        elif head_len <= 22:
            head_size = "62px"
        else:
            head_size = "52px"
        if sub_len <= 44:
            sub_size = "46px"
        elif sub_len <= 64:
            sub_size = "40px"
        else:
            sub_size = "35px"
        title_font = '"EB Garamond", Georgia, serif'
        title_weight = "500"
        title_track = "-0.02em"
        sub_track = "-0.012em"
        sub_lh = "1.14"
        name_font = '"EB Garamond", Georgia, serif'
        name_size = "38px"
        name_weight = "500"
        name_track = "-0.01em"
        meta_font = '"JetBrains Mono", monospace'
        rule_h = "3px"

    ep_label = f"NO. {ep:02d}" if ep is not None else "SEMINAR"
    if theme_cfg["italic_kicker"]:
        ep_label = f"LECTURE {ep_label}"

    photo_path = find_photo(sp["slug"])
    if photo_path:
        portrait_html = f'<img src="{image_data_uri(photo_path)}" alt="{e(sp["name"])}">'
    else:
        portrait_html = f'<div class="portrait-fallback">{e(initials(sp["name"]))}</div>'

    if theme_cfg.get("use_grid_logo") and os.path.exists(LOGO_GRID):
        with open(LOGO_GRID, encoding="utf-8") as f:
            mark_svg = f.read()
    else:
        mark_svg = L1_MARK_SVG.format(ink=theme_cfg["ink"], accent=theme_cfg["accent"])

    actual_qr_url = resolve_qr_url(sp, sem, qr_url)
    qr_svg = qr_svg_inline(
        actual_qr_url,
        fg=theme_cfg["qr_fg"],
        bg=theme_cfg["qr_bg"],
        border=theme_cfg["qr_border"],
    )
    qr_block = (
        f'<div class="qr" aria-label="QR code for {e(actual_qr_url)}">{qr_svg}</div>'
        if qr_svg else ""
    )

    if zoom_url:
        zoom_display = strip_scheme(zoom_url)
        zoom_html = f'<div class="m-zoom">Zoom: {e(zoom_display)}</div>'
        if passcode:
            sub_meta_html = (
                f'<div class="m-sub">Passcode <b>{e(passcode)}</b> &nbsp;&middot;&nbsp; rua-seminar.github.io</div>'
            )
        else:
            sub_meta_html = f'<div class="m-sub">rua-seminar.github.io &nbsp;&middot;&nbsp; {CHANNEL_TEXT}</div>'
    else:
        zoom_html = '<div class="m-zoom">rua-seminar.github.io</div>'
        sub_meta_html = f'<div class="m-sub">{CHANNEL_TEXT}</div>'

    f_inter = font_data_uri("inter-normal.woff2")
    extra_fonts = ""
    if not pure_inter:
        f_eb_n = font_data_uri("eb-garamond-normal.woff2")
        f_eb_i = font_data_uri("eb-garamond-italic.woff2")
        f_mono = font_data_uri("jetbrains-mono-normal.woff2")
        extra_fonts = f"""
@font-face {{
  font-family: "EB Garamond";
  src: url("{f_eb_n}") format("woff2");
  font-weight: 400 800;
  font-style: normal;
}}
@font-face {{
  font-family: "EB Garamond";
  src: url("{f_eb_i}") format("woff2");
  font-weight: 400 800;
  font-style: italic;
}}
@font-face {{
  font-family: "JetBrains Mono";
  src: url("{f_mono}") format("woff2");
  font-weight: 100 800;
  font-style: normal;
}}"""

    sub_html = f'<p class="subtitle">{e(sub)}</p>' if sub else ""
    series_label = theme_cfg.get("series_label", "RUA Seminar")

    if theme_cfg["poster_frame"]:
        masthead_html = f"""<div class="masthead colloquium-masthead">
      <div class="series-italic">{e(series_label)}</div>
      <div class="series-ep">{e(ep_label)}</div>
    </div>"""
        accent_rule_html = ""
        outer_open = '<div class="outer"><div class="page framed">'
        outer_close = "</div></div>"
    else:
        masthead_html = f"""<div class="masthead">
      {mark_svg}
      <div class="series">{e(series_label)}</div>
      <div class="series-ep">{e(ep_label)}</div>
    </div>"""
        accent_rule_html = '<div class="accent-rule"></div>'
        outer_open = '<div class="page">'
        outer_close = "</div>"

    portrait_cls = "portrait mat" if theme_cfg["mat_frame"] else "portrait"
    caption_cls = "speaker-caption centered" if theme_cfg["mat_frame"] else "speaker-caption"
    aff_style = "font-family: 'EB Garamond', Georgia, serif; font-style: italic; font-size: 21px;" if theme_cfg["italic_kicker"] else ""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
@font-face {{
  font-family: "Inter";
  src: url("{f_inter}") format("woff2");
  font-weight: 100 900;
  font-style: normal;
}}{extra_fonts}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 1280px;
  height: 720px;
  overflow: hidden;
  background: {theme_cfg["bg"]};
  color: {theme_cfg["ink"]};
  font-family: "Inter", -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
}}
.outer {{
  width: 1280px;
  height: 720px;
  padding: 28px;
}}
.page {{
  width: 1280px;
  height: 720px;
  padding: 54px 64px 50px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 392px;
  column-gap: 64px;
}}
.page.framed {{
  width: 100%;
  height: 100%;
  border: 1px solid {theme_cfg["rule"]};
  padding: 36px 46px 34px;
  grid-template-columns: minmax(0, 1fr) 374px;
  column-gap: 54px;
}}
.left {{
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-width: 0;
}}
.masthead {{
  display: flex;
  align-items: center;
  gap: 14px;
}}
.masthead svg {{
  width: 34px;
  height: 34px;
  display: block;
  flex: none;
}}
.colloquium-masthead {{
  align-items: baseline;
  justify-content: space-between;
  padding-bottom: 14px;
  border-bottom: 1px solid {theme_cfg["rule_soft"]};
}}
.series {{
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: {theme_cfg["ink"]};
}}
.series-italic {{
  font-family: "EB Garamond", Georgia, serif;
  font-style: italic;
  font-size: 25px;
  font-weight: 500;
  color: {theme_cfg["accent"]};
  letter-spacing: 0.01em;
}}
.series-ep {{
  font-family: {meta_font};
  font-variant-numeric: tabular-nums;
  font-size: 13px;
  font-weight: 500;
  color: {theme_cfg["muted"]};
  margin-left: auto;
  letter-spacing: 0.06em;
  white-space: nowrap;
}}
.title-wrap {{
  padding: 12px 0;
}}
.accent-rule {{
  width: 34px;
  height: {rule_h};
  background: {theme_cfg["accent"]};
  margin-bottom: 24px;
}}
.title {{
  font-family: {title_font};
  font-size: {head_size};
  font-weight: {title_weight};
  line-height: 1.0;
  letter-spacing: {title_track};
  color: {theme_cfg["ink"]};
  margin-bottom: 18px;
}}
.subtitle {{
  font-family: {title_font};
  font-size: {sub_size};
  font-weight: 400;
  line-height: {sub_lh};
  letter-spacing: {sub_track};
  color: {theme_cfg["body"]};
  max-width: 660px;
}}
.meta {{
  display: flex;
  align-items: center;
  gap: 22px;
  padding-top: 22px;
  border-top: 1px solid {theme_cfg["rule"]};
}}
.qr {{
  width: 102px;
  height: 102px;
  flex: none;
  background: {theme_cfg["qr_pad_bg"]};
}}
.qr svg {{
  width: 100%;
  height: 100%;
  display: block;
}}
.meta-lines {{
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}}
.m-date {{
  font-size: 27px;
  font-weight: 600;
  line-height: 1.16;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
  color: {theme_cfg["ink"]};
  white-space: nowrap;
}}
.m-zoom {{
  font-family: {meta_font};
  font-variant-numeric: tabular-nums;
  font-size: 19px;
  font-weight: 500;
  line-height: 1.25;
  color: {theme_cfg["zoom_color"]};
  white-space: nowrap;
}}
.m-sub {{
  font-size: 17px;
  font-weight: 400;
  line-height: 1.25;
  color: {theme_cfg["muted"]};
  white-space: nowrap;
}}
.m-sub b {{
  color: {theme_cfg["ink"]};
  font-weight: 600;
}}
.right {{
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
}}
.portrait {{
  width: 392px;
  height: 472px;
  overflow: hidden;
  background: #F2F2F2;
}}
.portrait.mat {{
  width: 374px;
  height: 446px;
  border: 1px solid {theme_cfg["rule_soft"]};
  padding: 6px;
  background: #FBF9F4;
}}
.portrait img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 20%;
  display: block;
}}
.portrait-fallback {{
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  font-family: {title_font};
  font-size: 96px;
  font-weight: 600;
  color: {theme_cfg["ink"]};
}}
.speaker-caption {{
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px solid {theme_cfg["rule_soft"]};
}}
.speaker-caption.centered {{
  margin-top: 18px;
  padding-top: 0;
  border-top: 0;
  text-align: center;
}}
.sp-name {{
  font-family: {name_font};
  font-size: {name_size};
  font-weight: {name_weight};
  line-height: 1.08;
  letter-spacing: {name_track};
  color: {theme_cfg["ink"]};
}}
.sp-aff {{
  margin-top: 6px;
  font-size: 16px;
  font-weight: 400;
  color: {theme_cfg["muted"]};
  letter-spacing: 0.01em;
  {aff_style}
}}
</style>
</head>
<body>
{outer_open}
  <div class="left">
    {masthead_html}
    <div class="title-wrap">
      {accent_rule_html}
      <h1 class="title">{e(head)}</h1>
      {sub_html}
    </div>
    <div class="meta">
      {qr_block}
      <div class="meta-lines">
        <div class="m-date">{e(date_line)}</div>
        {zoom_html}
        {sub_meta_html}
      </div>
    </div>
  </div>
  <div class="right">
    <div class="{portrait_cls}">{portrait_html}</div>
    <div class="{caption_cls}">
      <div class="sp-name">{e(sp["name"])}</div>
      <div class="sp-aff">{e(sp["affiliation"])}</div>
    </div>
  </div>
{outer_close}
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
            time.sleep(0.55)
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
    for key in ("bg", "ink", "muted", "accent"):
        val = getattr(args, key, None)
        if val:
            cfg[key] = val
    if args.border:
        cfg["rule"] = args.border
    return cfg


def main():
    p = argparse.ArgumentParser(description="Generate Swiss Minimalist 1280x720 talk thumbnails from data/seminar.json")
    p.add_argument("slug", nargs="?", help="Speaker slug in data/seminar.json")
    p.add_argument("--all-recorded", action="store_true", help="Generate thumbnails for all speakers with video_url")
    p.add_argument("--all-dated", action="store_true", help="Generate thumbnails for all speakers with date and talk_title")
    p.add_argument("--ep", type=int, default=None, help="Episode number (e.g. 1 -> 01)")
    p.add_argument("--theme", choices=sorted(THEMES.keys()), default="rua", help="Color theme preset")
    p.add_argument("--bg", help="Override background hex color")
    p.add_argument("--ink", help="Override primary text hex color")
    p.add_argument("--muted", help="Override secondary text hex color")
    p.add_argument("--accent", help="Override accent hex color")
    p.add_argument("--border", help="Override divider rule color")
    p.add_argument("--title", help="Override talk title")
    p.add_argument("--subtitle", help="Override subtitle")
    p.add_argument("--date", help="Override date string")
    p.add_argument("--time", default=None, help="Override time/timezone string appended after date")
    p.add_argument("--zoom", default=None, help="Override Zoom URL shown on thumbnail")
    p.add_argument("--passcode", default=None, help="Override Zoom passcode shown on thumbnail")
    p.add_argument("--qr-url", default=None, help="Override QR URL (defaults to video_url, then join_url)")
    p.add_argument("--out", help="Output PNG path (single-speaker mode)")
    args = p.parse_args()

    data = load_data()
    sem = data.get("seminar", {})
    theme_cfg = resolve_theme(args)

    if args.all_dated:
        dated = [s for s in data["speakers"] if s.get("date") and s.get("talk_title")]
        dated.sort(key=lambda s: (s.get("date") or "9999-99-99", s["slug"]))
        for idx, sp in enumerate(dated, start=1):
            out = os.path.join(OUT_DIR, f"ep{idx:02d}-{sp['slug']}.png")
            qr_target = resolve_qr_url(sp, sem, args.qr_url)
            print(f"ep{idx:02d} {sp['slug']} -> QR={qr_target}")
            html_text = build_html(
                sp, sem, idx, theme_cfg,
                time_override=args.time, zoom_override=args.zoom,
                passcode_override=args.passcode, qr_url=args.qr_url,
            )
            render_html_to_png(html_text, out)
        return

    if args.all_recorded:
        recorded = [s for s in data["speakers"] if s.get("video_url")]
        recorded.sort(key=lambda s: (s.get("date") or "9999-99-99", s["slug"]))
        for idx, sp in enumerate(recorded, start=1):
            out = os.path.join(OUT_DIR, f"ep{idx:02d}-{sp['slug']}.png")
            qr_target = resolve_qr_url(sp, sem, args.qr_url)
            print(f"ep{idx:02d} {sp['slug']} -> QR={qr_target}")
            html_text = build_html(
                sp, sem, idx, theme_cfg,
                time_override=args.time, zoom_override=args.zoom,
                passcode_override=args.passcode, qr_url=args.qr_url,
            )
            render_html_to_png(html_text, out)
        return

    if not args.slug:
        p.error("specify a speaker slug, --all-recorded, or --all-dated")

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

    qr_target = resolve_qr_url(sp, sem, args.qr_url)
    print(f"{sp['slug']} -> QR={qr_target}")
    html_text = build_html(
        sp,
        sem,
        ep,
        theme_cfg,
        title_override=args.title,
        subtitle_override=args.subtitle,
        date_override=args.date,
        time_override=args.time,
        zoom_override=args.zoom,
        passcode_override=args.passcode,
        qr_url=args.qr_url,
    )
    render_html_to_png(html_text, out)


if __name__ == "__main__":
    main()
