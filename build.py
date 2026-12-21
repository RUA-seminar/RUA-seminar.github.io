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
import urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "seminar.json")
PHOTO_TYPES = ("jpg", "jpeg", "png", "webp")
STATUS_LABEL = {"tentative": "Tentative", "invited": "Invited", "confirmed": "Confirmed"}
STATUS_RANK = {"confirmed": 0, "invited": 1, "tentative": 2}

e = html.escape

# Minimal monochrome geometric favicon
FAVICON_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>"
    "<rect width='64' height='64' rx='10' fill='#111111'/>"
    "<path d='M18 46V26a14 14 0 0 1 28 0v20' fill='none' stroke='#ffffff' stroke-width='4.5' stroke-linecap='round'/>"
    "<circle cx='32' cy='24' r='5' fill='#ffffff'/>"
    "</svg>"
)
FAVICON_DATA_URI = "data:image/svg+xml," + urllib.parse.quote(FAVICON_SVG)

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
    <a class="brand" href="#hero">%s</a>
    <button id="nav-toggle" class="nav-toggle" type="button" aria-label="Toggle navigation" aria-expanded="false">
      %s
    </button>
    <nav id="nav-menu" class="nav-menu" aria-label="Primary navigation">
      <ul>
        %s
      </ul>
    </nav>
  </div>
</header>""" % (e(sem["name"]), MENU_ICON, links)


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
    <p class="hero-kicker">Public Seminar Series &middot; University of Michigan</p>
    <h1>%(title)s</h1>
    <p class="hero-sub">%(tagline)s</p>
    <div class="hero-actions">
      <a class="btn btn-primary" href="#schedule">View Schedule</a>
      <a class="btn btn-secondary" href="mailto:%(mail)s">Suggest a Speaker</a>%(join)s
    </div>%(teaser)s
  </div>
</section>""" % {
        "title": e(sem["name"]),
        "tagline": e(sem["tagline"]),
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
        contact_val = '<a href="%s" target="_blank" rel="noopener">Join livestream</a> &middot; <a href="mailto:%s">%s</a>' % (
            e(sem["join_url"]),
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


def build_schedule(sem, speakers):
    base_credit_map = {}
    if sem.get("teaser") and sem["teaser"].get("credits"):
        base_credit_map = {label: url for label, url in sem["teaser"]["credits"]}

    order = [
        sp
        for _, sp in sorted(
            enumerate(speakers),
            key=lambda item: (
                STATUS_RANK.get(item[1].get("status", "tentative"), 9),
                0 if item[1].get("date") else 1,
                item[1].get("date") or "9999-99-99",
                item[0],
            ),
        )
    ]

    rows = []
    for sp in order:
        if sp.get("date"):
            date_text = e(nice_date(sp["date"]))
            if sp.get("time"):
                date_text = "%s<br>%s" % (date_text, e(sp["time"]))
            date_cls = "cell-date"
        else:
            date_text = "Date TBA"
            date_cls = "cell-date tba"

        src = photo(sp["slug"])
        if src:
            avatar = '<div class="speaker-avatar"><img src="%s" alt="Portrait of %s"></div>' % (e(src), e(sp["name"]))
        else:
            avatar = '<div class="speaker-avatar" aria-hidden="true">%s</div>' % e(initials(sp["name"]))

        if sp.get("homepage"):
            name_html = '<a class="speaker-name" href="%s" target="_blank" rel="noopener">%s</a>' % (e(sp["homepage"]), e(sp["name"]))
        else:
            name_html = '<span class="speaker-name">%s</span>' % e(sp["name"])

        aff_parts = [x for x in (sp.get("role"), sp.get("affiliation")) if x]
        aff_html = '<span class="speaker-aff">%s</span>' % e(", ".join(aff_parts)) if aff_parts else ""

        if sp.get("talk_title"):
            title_html = '<div class="topic-title">%s</div>' % e(sp["talk_title"])
        elif sp.get("video_url") and sp.get("known_for"):
            title_html = '<div class="topic-title">%s</div>' % e(sp["known_for"])
        else:
            title_html = '<div class="topic-title tba">Title to be announced</div>'

        credit_map = dict(base_credit_map)
        if sp.get("work_links"):
            credit_map.update(sp["work_links"])
        related_html = render_related_work(sp.get("known_for", ""), credit_map)

        scls = sp.get("status", "tentative")
        status_html = '<span class="status-tag %s">%s</span>' % (e(scls), e(status_label(sp)))

        extra_links = []
        for key, label in (("video_url", "YouTube"), ("slides_url", "Slides"), ("paper_url", "Paper")):
            if sp.get(key):
                extra_links.append(
                    '<a class="resource-link" href="%s" target="_blank" rel="noopener">%s</a>'
                    % (e(sp[key]), label)
                )
        links_html = '\n          <div class="row-links">%s</div>' % "".join(extra_links) if extra_links else ""

        rows.append("""<div class="schedule-row">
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
          %(related)s
        </div>
        <div class="cell-status">
          %(status)s%(links)s
        </div>
      </div>""" % {
            "date_cls": date_cls,
            "date_text": date_text,
            "avatar": avatar,
            "name": name_html,
            "aff": aff_html,
            "title": title_html,
            "related": related_html,
            "status": status_html,
            "links": links_html,
        })

    join_link = ""
    if sem.get("join_url"):
        join_link = '\n      <a class="btn btn-secondary" href="%s" target="_blank" rel="noopener">Join the talk</a>' % e(sem["join_url"])

    return """<section id="schedule" class="section">
  <div class="container">
    <div class="section-head-row">
      <h2 class="section-title">Schedule</h2>%(join)s
    </div>
    <div class="schedule-table">
      <div class="schedule-header">
        <div>Date</div>
        <div>Speaker</div>
        <div>Topic &amp; Related Work</div>
        <div>Status &amp; Resources</div>
      </div>
      %(rows)s
    </div>
  </div>
</section>""" % {"join": join_link, "rows": "\n      ".join(rows)}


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
            name_html = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(o["homepage"]), e(o["name"]))
        else:
            name_html = e(o["name"])

        cards.append("""<article class="organizer-card">
        <div class="organizer-photo">%(media)s</div>
        <div class="organizer-name">%(name)s</div>
        <div class="organizer-aff">%(aff)s</div>
      </article>""" % {"media": media, "name": name_html, "aff": e(o["affiliation"])})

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
<link rel="icon" type="image/svg+xml" href="%(favicon)s">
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
        "favicon": FAVICON_DATA_URI,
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
    write("index.html", render_page(d))


if __name__ == "__main__":
    main()
