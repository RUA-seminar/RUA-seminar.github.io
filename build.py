#!/usr/bin/env python3
"""Build the Agentic Robotics Seminar site.

Everything on the site comes from data/seminar.json. Edit that file, then run:

    python3 build.py

It rewrites index.html with a restrained monochrome editorial layout and zero
external CDN dependencies (fonts bundled in assets/fonts/).
Only the Python standard library is needed (Python 3.8+).
"""
import datetime
import html
import json
import os
import re
import urllib.parse
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "seminar.json")
SITE_URL = "https://rua-seminar.github.io/"
PHOTO_TYPES = ("jpg", "jpeg", "png", "webp")
STATUS_LABEL = {"tentative": "Tentative", "invited": "Invited", "confirmed": "Confirmed"}
STATUS_RANK = {"confirmed": 0, "invited": 1, "tentative": 2}
TZ_MAP = {
    "ET": "America/New_York",
    "EST": "America/New_York",
    "EDT": "America/New_York",
    "PT": "America/Los_Angeles",
    "PST": "America/Los_Angeles",
    "PDT": "America/Los_Angeles",
    "CT": "America/Chicago",
    "CST": "America/Chicago",
    "CDT": "America/Chicago",
    "UTC": "UTC",
    "GMT": "UTC",
}

e = html.escape

MENU_ICON = (
    '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" aria-hidden="true">'
    '<line x1="4" y1="6" x2="20" y2="6"/><line x1="4" y1="12" x2="20" y2="12"/>'
    '<line x1="4" y1="18" x2="20" y2="18"/></svg>'
)

SCRIPT = """<script>
(function () {
  var toggle = document.getElementById("nav-toggle");
  var nav = document.getElementById("nav-menu");
  var links = document.querySelectorAll(".nav-link");

  function onScroll() {
    var pos = (window.scrollY || document.documentElement.scrollTop) + 120;
    links.forEach(function (link) {
      var target = document.querySelector(link.getAttribute("href"));
      if (!target) return;
      var active = pos >= target.offsetTop && pos < target.offsetTop + target.offsetHeight;
      link.classList.toggle("active", active);
    });
  }

  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("nav-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    links.forEach(function (link) {
      link.addEventListener("click", function () {
        nav.classList.remove("nav-open");
        toggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
})();
</script>"""


def load():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote", rel)


def initials(name):
    return "".join(w[0] for w in name.split()[:2]).upper()


def photo(slug):
    """Return a path like assets/people/<slug>.jpg if present."""
    for ext in PHOTO_TYPES:
        rel = "assets/people/%s.%s" % (slug, ext)
        if os.path.exists(os.path.join(ROOT, rel)):
            return rel
    return ""


def nice_date(iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except ValueError:
        return iso
    return "%s %d, %d" % (d.strftime("%b"), d.day, d.year)


def status_label(sp):
    s = sp.get("status", "tentative")
    return STATUS_LABEL.get(s, s.title())


def render_related_work(known_for, credit_map):
    if not known_for:
        return ""
    parts = []
    for token in known_for.split(","):
        item = token.strip()
        if not item:
            continue
        url = credit_map.get(item)
        if url:
            parts.append('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(url), e(item)))
        else:
            parts.append(e(item))
    if not parts:
        return ""
    return '<div class="topic-related">Related work: %s</div>' % ", ".join(parts)


def build_header(sem):
    nav_items = [
        ("#overview", "Overview"),
        ("#schedule", "Schedule"),
        ("#present", "Present"),
        ("#organizers", "Organizers"),
    ]
    links = "\n        ".join(
        '<li><a class="nav-link" href="%s">%s</a></li>' % (href, label)
        for href, label in nav_items
    )
    return """<header id="header">
  <div class="header-inner">
    <a class="brand" href="#hero"><img class="brand-logo" src="assets/logo-grid.svg?v=2" alt="" width="30" height="30"><span>RUA Seminar</span></a>
    <button id="nav-toggle" class="nav-toggle" type="button" aria-label="Toggle navigation" aria-expanded="false">
      %s
    </button>
    <nav id="nav-menu" class="nav-menu" aria-label="Primary navigation">
      <ul>
        %s
      </ul>
    </nav>
  </div>
</header>""" % (MENU_ICON, links)


def build_hero(sem):
    mail = e(sem["contact_email"])
    join_btn = ""
    if sem.get("join_url"):
        join_btn = ' <a class="btn btn-secondary" href="%s" target="_blank" rel="noopener">Join Talk</a>' % e(sem["join_url"])

    teaser_html = ""
    t = sem.get("teaser")
    if t and os.path.exists(os.path.join(ROOT, t["image"])):
        credits = ", ".join(
            '<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(url), e(label))
            for label, url in t["credits"]
        )
        teaser_html = """
    <figure class="teaser-frame">
      <img src="%s" alt="%s" width="3224" height="908">
      <figcaption>Frames from the speakers' project videos: %s.</figcaption>
    </figure>""" % (e(t["image"]), e(t["alt"]), credits)

    return """<section id="hero">
  <div class="container">
    <div class="hero-head">
      <h1>%(title)s</h1>
      <div class="hero-actions">
        <a class="btn btn-primary" href="#schedule">View Schedule</a>
        <a class="btn btn-secondary" href="mailto:%(mail)s">Suggest a Speaker</a>%(join)s
      </div>
    </div>%(teaser)s
  </div>
</section>""" % {
        "title": e(sem["name"]),
        "mail": mail,
        "join": join_btn,
        "teaser": teaser_html,
    }


def build_overview(sem):
    mail = e(sem["contact_email"])

    if sem.get("youtube_url"):
        rec_val = '<a href="%s" target="_blank" rel="noopener">All talks recorded publicly on YouTube</a>' % e(sem["youtube_url"])
    else:
        rec_val = "All videos will be made public"

    if sem.get("join_url"):
        pc = ' (Passcode: %s)' % e(sem["join_passcode"]) if sem.get("join_passcode") else ""
        contact_val = '<a href="%s" target="_blank" rel="noopener">Zoom</a>%s &middot; <a href="mailto:%s">%s</a>' % (
            e(sem["join_url"]),
            pc,
            mail,
            mail,
        )
    else:
        contact_val = 'Link TBA &middot; <a href="mailto:%s">%s</a>' % (mail, mail)

    return """<section id="overview" class="section section-band">
  <div class="container">
    <h2 class="section-title">Overview</h2>
    <p class="overview-copy">%(overview)s</p>
    <dl class="meta-bar">
      <div class="meta-item">
        <dt>Format</dt>
        <dd>Public virtual talk series</dd>
      </div>
      <div class="meta-item">
        <dt>Recordings</dt>
        <dd>%(recordings)s</dd>
      </div>
      <div class="meta-item">
        <dt>Livestream &amp; Contact</dt>
        <dd>%(contact)s</dd>
      </div>
    </dl>
  </div>
</section>""" % {
        "overview": e(sem["overview"]),
        "recordings": rec_val,
        "contact": contact_val,
    }


def parse_talk_window(date_iso, time_str, duration_min=60):
    """Parse ISO date + '10:00 AM ET' into timezone-accurate (start_utc, end_utc)."""
    if not date_iso or not time_str:
        return None
    m = re.match(r"^\s*(\d{1,2}):(\d{2})\s*(AM|PM)\s*([A-Z]{2,4})\s*$", time_str, re.I)
    if not m:
        return None
    hh, mm, ampm, tz_abbr = int(m.group(1)), int(m.group(2)), m.group(3).upper(), m.group(4).upper()
    tz_name = TZ_MAP.get(tz_abbr)
    if not tz_name:
        return None
    if ampm == "PM" and hh != 12:
        hh += 12
    elif ampm == "AM" and hh == 12:
        hh = 0
    d = datetime.date.fromisoformat(date_iso)
    start_local = datetime.datetime(d.year, d.month, d.day, hh, mm, tzinfo=ZoneInfo(tz_name))
    start_utc = start_local.astimezone(datetime.timezone.utc)
    end_utc = start_utc + datetime.timedelta(minutes=duration_min)
    return start_utc, end_utc


def event_summary(sp):
    title = sp.get("talk_title") or sp.get("known_for") or "Talk"
    return "RUA Seminar: %s — %s" % (title, sp["name"])


def event_details(sp, sem):
    lines = []
    if sp.get("affiliation"):
        aff = ", ".join(x for x in (sp.get("role"), sp.get("affiliation")) if x)
        lines.append("Speaker: %s (%s)" % (sp["name"], aff))
    if sem.get("join_url"):
        line = "Zoom: %s" % sem["join_url"]
        if sem.get("join_passcode"):
            line += " (Passcode: %s)" % sem["join_passcode"]
        lines.append(line)
    if sp.get("paper_url"):
        lines.append("Paper: %s" % sp["paper_url"])
    for label, url in (sp.get("work_links") or {}).items():
        lines.append("%s: %s" % (label, url))
    lines.append("Seminar page: %s" % SITE_URL)
    return "\n".join(lines)


def gcal_url(sp, sem, start_utc, end_utc):
    params = {
        "action": "TEMPLATE",
        "text": event_summary(sp),
        "dates": "%s/%s" % (start_utc.strftime("%Y%m%dT%H%M%SZ"), end_utc.strftime("%Y%m%dT%H%M%SZ")),
        "details": event_details(sp, sem),
        "location": sem.get("join_url") or SITE_URL,
    }
    return "https://calendar.google.com/calendar/render?" + urllib.parse.urlencode(params)


def ics_escape(s):
    return (
        s.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def ics_vevent(sp, sem, start_utc, end_utc):
    uid = "%s-%s@rua-seminar.github.io" % (sp["slug"], sp["date"])
    stamp = start_utc.strftime("%Y%m%dT%H%M%SZ")
    end_s = end_utc.strftime("%Y%m%dT%H%M%SZ")
    location = sem.get("join_url") or SITE_URL
    return "\r\n".join([
        "BEGIN:VEVENT",
        "UID:" + uid,
        "DTSTAMP:" + stamp,
        "DTSTART:" + stamp,
        "DTEND:" + end_s,
        "SUMMARY:" + ics_escape(event_summary(sp)),
        "DESCRIPTION:" + ics_escape(event_details(sp, sem)),
        "LOCATION:" + ics_escape(location),
        "URL:" + SITE_URL,
        "END:VEVENT",
    ])


def wrap_ics(vevents, cal_name="RUA Seminar"):
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//RUA Seminar//Schedule//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:" + ics_escape(cal_name),
    ]
    lines.extend(vevents)
    lines.append("END:VCALENDAR")
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def write_calendars(d):
    sem = d["seminar"]
    cal_dir = os.path.join(ROOT, "assets", "calendar")
    os.makedirs(cal_dir, exist_ok=True)
    all_events = []
    scheduled = sorted(
        (sp for sp in d["speakers"] if sp.get("date") and sp.get("time")),
        key=lambda sp: (sp["date"], sp["slug"]),
    )
    for sp in scheduled:
        win = parse_talk_window(sp["date"], sp.get("time", ""))
        if not win:
            continue
        start_utc, end_utc = win
        ev = ics_vevent(sp, sem, start_utc, end_utc)
        all_events.append(ev)
        per_talk = os.path.join(cal_dir, "%s.ics" % sp["slug"])
        with open(per_talk, "wb") as f:
            f.write(wrap_ics([ev], cal_name=event_summary(sp)))
    series_path = os.path.join(ROOT, "calendar.ics")
    with open(series_path, "wb") as f:
        f.write(wrap_ics(all_events, cal_name="RUA Seminar"))
    print("wrote calendar.ics (%d events)" % len(all_events))


def render_schedule_row(sp, row_cls="schedule-row", sem=None, in_drawer=False):
    if sp.get("date"):
        date_text = e(nice_date(sp["date"]))
        if sp.get("time"):
            date_text = "%s<br>%s" % (date_text, e(sp["time"]))
        if in_drawer:
            date_cls = "cell-date tba"
        else:
            date_cls = "cell-date"
            if not sp.get("video_url"):
                date_text = '%s<span class="date-tag">Upcoming</span>' % date_text
    else:
        date_text = "Date TBA"
        date_cls = "cell-date tba"

    src = photo(sp["slug"])
    if src:
        avatar_inner = '<img src="%s" alt="Portrait of %s">' % (e(src), e(sp["name"]))
    else:
        avatar_inner = e(initials(sp["name"]))

    if sp.get("homepage"):
        hp = e(sp["homepage"])
        avatar = '<a class="speaker-avatar" href="%s" target="_blank" rel="noopener" aria-label="%s homepage">%s</a>' % (hp, e(sp["name"]), avatar_inner)
        name_html = '<a class="speaker-name" href="%s" target="_blank" rel="noopener">%s</a>' % (hp, e(sp["name"]))
    else:
        avatar = '<div class="speaker-avatar" aria-hidden="true">%s</div>' % avatar_inner
        name_html = '<span class="speaker-name">%s</span>' % e(sp["name"])

    aff_parts = [x for x in (sp.get("role"), sp.get("affiliation")) if x]
    aff_html = '<span class="speaker-aff">%s</span>' % e(", ".join(aff_parts)) if aff_parts else ""

    if sp.get("talk_title"):
        title_html = '<div class="topic-title">%s</div>' % e(sp["talk_title"])
    elif sp.get("known_for"):
        title_html = '<div class="topic-title tba-work">%s</div>\n          <div class="topic-sub">Title to be announced</div>' % e(sp["known_for"])
    else:
        title_html = '<div class="topic-title tba">Title to be announced</div>'

    resources = []
    if sp.get("paper_url"):
        resources.append('<a href="%s" target="_blank" rel="noopener">Paper</a>' % e(sp["paper_url"]))
    work_links = sp.get("work_links") or {}
    if len(work_links) == 1:
        (_, wurl), = work_links.items()
        resources.append('<a href="%s" target="_blank" rel="noopener">Project</a>' % e(wurl))
    elif len(work_links) > 1:
        for wlabel, wurl in work_links.items():
            resources.append('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(wurl), e(wlabel)))
    if sp.get("video_url"):
        resources.append('<a href="%s" target="_blank" rel="noopener">YouTube</a>' % e(sp["video_url"]))
    if sp.get("slides_url"):
        resources.append('<a href="%s" target="_blank" rel="noopener">Slides</a>' % e(sp["slides_url"]))
    sem = sem or {}
    join_url = sem.get("join_url", "")
    passcode = sem.get("join_passcode", "")
    if sp.get("date") and not sp.get("video_url") and not in_drawer:
        if join_url:
            note = '<span class="res-note">(passcode %s)</span>' % e(passcode) if passcode else ""
            resources.append(
                '<span class="res-zoom"><a href="%s" target="_blank" rel="noopener">Zoom</a>%s</span>'
                % (e(join_url), note)
            )
        win = parse_talk_window(sp["date"], sp.get("time", ""))
        if win:
            start_utc, end_utc = win
            gc = gcal_url(sp, sem, start_utc, end_utc)
            ics_rel = "assets/calendar/%s.ics" % sp["slug"]
            resources.append(
                '<span class="res-cal"><a href="%s" target="_blank" rel="noopener">GCal</a> &middot; <a href="%s" download>ICS</a></span>'
                % (e(gc), e(ics_rel))
            )
    if resources:
        res_html = "\n          ".join(resources)
    else:
        res_html = '<span class="res-empty">&mdash;</span>'

    return """<div class="%(row_cls)s">
        <div class="%(date_cls)s">%(date_text)s</div>
        <div class="cell-speaker">
          %(avatar)s
          <div class="speaker-meta">
            %(name)s
            %(aff)s
          </div>
        </div>
        <div class="cell-topic">
          %(title)s
        </div>
        <div class="cell-resources">
          %(resources)s
        </div>
      </div>""" % {
        "row_cls": row_cls,
        "date_cls": date_cls,
        "date_text": date_text,
        "avatar": avatar,
        "name": name_html,
        "aff": aff_html,
        "title": title_html,
        "resources": res_html,
    }


def build_schedule(sem, speakers):
    indexed = list(enumerate(speakers))
    dated = [
        sp for _, sp in sorted(
            (item for item in indexed if item[1].get("date") and item[1].get("talk_title")),
            key=lambda item: (item[1]["date"], item[0]),
            reverse=True,
        )
    ]
    tba = [
        sp for _, sp in sorted(
            (item for item in indexed if not (item[1].get("date") and item[1].get("talk_title"))),
            key=lambda item: (
                0 if item[1].get("date") else 1,
                item[1].get("date") or "9999-99-99",
                STATUS_RANK.get(item[1].get("status", "tentative"), 9),
                item[0],
            ),
        )
    ]

    dated_rows = []
    for sp in dated:
        cls = "schedule-row is-past" if sp.get("video_url") else "schedule-row is-upcoming"
        dated_rows.append(render_schedule_row(sp, row_cls=cls, sem=sem, in_drawer=False))

    drawer_html = ""
    if tba:
        mini_avatars = []
        for sp in tba:
            src = photo(sp["slug"])
            if src:
                mini_avatars.append('<img class="mini-avatar" src="%s" alt="">' % e(src))
            else:
                mini_avatars.append('<span class="mini-avatar mini-initials" aria-hidden="true">%s</span>' % e(initials(sp["name"])))
        tba_rows = [render_schedule_row(sp, row_cls="schedule-row is-tba", sem=sem, in_drawer=True) for sp in tba]
        drawer_html = """
    <details class="upcoming-drawer" open>
      <summary class="upcoming-summary">
        <span class="upcoming-summary-left">
          <span class="upcoming-label">Upcoming Speakers</span>
          <span class="upcoming-count">%(count)d speakers &middot; TBD</span>
          <span class="avatar-stack" aria-hidden="true">%(avatars)s</span>
        </span>
        <span class="upcoming-toggle">
          <span class="toggle-open">Show all &#9662;</span>
          <span class="toggle-close">Hide &#9652;</span>
        </span>
      </summary>
      <div class="upcoming-body">
        %(rows)s
      </div>
    </details>""" % {
            "count": len(tba),
            "avatars": "".join(mini_avatars),
            "rows": "\n        ".join(tba_rows),
        }

    actions = ['<a class="btn btn-secondary" href="calendar.ics" download>Subscribe (.ics)</a>']
    if sem.get("join_url"):
        actions.append('<a class="btn btn-secondary" href="%s" target="_blank" rel="noopener">Join the talk</a>' % e(sem["join_url"]))
    actions_html = '\n      <div class="section-actions">%s</div>' % "".join(actions)

    return """<section id="schedule" class="section">
  <div class="container">
    <div class="section-head-row">
      <h2 class="section-title">Schedule</h2>%(actions)s
    </div>
    <div class="schedule-table">
      <div class="schedule-header">
        <div>Date</div>
        <div>Presenter</div>
        <div>Topic</div>
        <div>Resources</div>
      </div>
      %(rows)s
    </div>%(drawer)s
  </div>
</section>""" % {"actions": actions_html, "rows": "\n      ".join(dated_rows), "drawer": drawer_html}


def build_present(sem):
    mail = e(sem["contact_email"])
    steps = [
        ("01", "Get in touch", 'Write to <a href="mailto:%s">%s</a> with the topic or work you would like to present and your preferred dates.' % (mail, mail)),
        ("02", "Schedule a slot", "We confirm an available date and list your talk details on the seminar schedule."),
        ("03", "Present", "Share your work in a public virtual talk followed by open community Q&amp;A."),
    ]
    items = "\n      ".join(
        """<div class="step-item">
        <div class="step-num">%s</div>
        <h3>%s</h3>
        <p>%s</p>
      </div>""" % (num, e(title), body)
        for num, title, body in steps
    )
    return """<section id="present" class="section section-band">
  <div class="container">
    <div class="section-head-row">
      <h2 class="section-title">Want to Present?</h2>
      <span class="section-note">Open to speakers across agentic robotics, harnesses, RL, and real-time inference</span>
    </div>
    <div class="steps-strip">
      %s
    </div>
  </div>
</section>""" % items


def build_organizers(organizers):
    cards = []
    for o in organizers:
        src = photo(o["slug"])
        if src:
            media = '<img src="%s" alt="Portrait of %s">' % (e(src), e(o["name"]))
        else:
            media = '<div class="organizer-fallback" aria-hidden="true">%s</div>' % e(initials(o["name"]))

        if o.get("homepage"):
            url = e(o["homepage"])
            photo_html = '<a class="organizer-photo" href="%s" target="_blank" rel="noopener" aria-label="%s homepage">%s</a>' % (url, e(o["name"]), media)
            name_html = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (url, e(o["name"]))
        else:
            photo_html = '<div class="organizer-photo">%s</div>' % media
            name_html = e(o["name"])

        cards.append("""<article class="organizer-card">
        %(photo)s
        <div class="organizer-name">%(name)s</div>
        <div class="organizer-aff">%(aff)s</div>
      </article>""" % {"photo": photo_html, "name": name_html, "aff": e(o["affiliation"])})

    return """<section id="organizers" class="section">
  <div class="container">
    <h2 class="section-title">Organizers</h2>
    <div class="organizers-grid">
      %s
    </div>
  </div>
</section>""" % "\n      ".join(cards)


def build_footer(sem):
    mail = e(sem["contact_email"])
    return """<footer id="footer">
  <div class="container footer-inner">
    <span class="footer-name">%(name)s</span>
    <span>Questions and speaker suggestions: <a href="mailto:%(mail)s">%(mail)s</a></span>
  </div>
</footer>""" % {"name": e(sem["name"]), "mail": mail}


def render_page(d):
    sem = d["seminar"]
    sections = "\n\n".join(
        [
            build_hero(sem),
            build_overview(sem),
            build_schedule(sem, d["speakers"]),
            build_present(sem),
            build_organizers(d["organizers"]),
        ]
    )
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<link rel="icon" type="image/svg+xml" href="assets/logo-grid.svg?v=2">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
%(header)s
<main>
%(sections)s
</main>
%(footer)s
%(script)s
</body>
</html>
""" % {
        "title": e(sem["name"]),
        "desc": e(sem["tagline"]),
        "header": build_header(sem),
        "sections": sections,
        "footer": build_footer(sem),
        "script": SCRIPT,
    }


def check(d):
    """Fail early on typos in the data file."""
    slugs = set()
    for sp in d["speakers"]:
        assert sp["slug"] not in slugs, "duplicate speaker slug %s" % sp["slug"]
        slugs.add(sp["slug"])
    assert d.get("organizers"), "add at least one organizer"


def main():
    d = load()
    check(d)
    write_calendars(d)
    write("index.html", render_page(d))


if __name__ == "__main__":
    main()
