#!/usr/bin/env python3
"""Build the Agentic Robotics Seminar site.

Everything on the site comes from data/seminar.json. Edit that file, then run:

    python3 build.py

It rewrites index.html (teaser, overview, schedule, organizers).
Only the Python standard library is needed (Python 3.8+).
"""
import datetime
import html
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "seminar.json")
PHOTO_TYPES = ("jpg", "jpeg", "png", "webp")
STATUS_LABEL = {"tentative": "Tentative", "invited": "Invited", "confirmed": "Confirmed"}

e = html.escape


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
    """Return a path like assets/people/<slug>.jpg if the organizer added one."""
    for ext in PHOTO_TYPES:
        rel = "assets/people/%s.%s" % (slug, ext)
        if os.path.exists(os.path.join(ROOT, rel)):
            return rel
    return ""


def face(sp, root):
    src = photo(sp["slug"])
    if src:
        return '<div class="face"><img src="%s%s" alt="Portrait of %s"></div>' % (root, src, e(sp["name"]))
    return '<div class="face" aria-hidden="true">%s</div>' % e(initials(sp["name"]))


def nice_date(iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except ValueError:
        return iso
    return "%s %d, %d" % (d.strftime("%b"), d.day, d.year)


def status_label(sp):
    s = sp.get("status", "tentative")
    return STATUS_LABEL.get(s, s.title())


def page(title, body, root, description, current=""):
    def nav(key, href, label):
        cls = ' class="here"' if key == current else ""
        return '<li><a%s href="%s%s">%s</a></li>' % (cls, root, href, label)

    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<link rel="stylesheet" href="%(root)sassets/style.css">
</head>
<body>
<header class="top">
  <a class="mark" href="%(root)sindex.html">Agentic Robotics Seminar</a>
  <nav aria-label="Sections">
    <ul>
      %(nav)s
    </ul>
  </nav>
</header>
<main>
%(body)s
</main>
%(foot)s
</body>
</html>
""" % {"title": e(title), "desc": e(description), "root": root, "body": body,
       "nav": "\n      ".join([nav("overview", "index.html#overview", "Overview"),
                               nav("schedule", "index.html#schedule", "Schedule"),
                               nav("organizers", "index.html#organizers", "Organizers")]),
       "foot": FOOT % {"root": root}}


FOOT = ""  # filled in main() once the data is loaded


def make_footer(sem):
    return """<footer class="foot">
  <div class="col">
    <p class="mark">%(name)s</p>
    <p>Questions and speaker suggestions: <a href="mailto:%(mail)s">%(mail)s</a></p>
  </div>
</footer>""" % {"name": e(sem["name"]), "mail": e(sem["contact_email"])}


# ---------------------------------------------------------------- home

def build_home(d):
    sem, speakers = d["seminar"], d["speakers"]
    root = ""

    teaser = ""
    t = sem.get("teaser")
    if t and os.path.exists(os.path.join(ROOT, t["image"])):
        credits = ", ".join('<a href="%s">%s</a>' % (e(url), e(label)) for label, url in t["credits"])
        teaser = """<figure class="teaser">
  <img src="%s" alt="%s" width="3224" height="908">
  <figcaption>Frames from the speakers' project videos: %s.</figcaption>
</figure>""" % (e(t["image"]), e(t["alt"]), credits)

    overview = """<section class="sec" id="overview">
  <div class="col">
    <h1 class="sr-only">%s</h1>
    <h2>Overview</h2>
    <p>%s</p>
  </div>
</section>""" % (e(sem["name"]), e(sem["overview"]))

    # Talks with a date come first, in date order; the rest keep the order of the data file.
    dated = sorted((s for s in speakers if s.get("date")), key=lambda s: s["date"])
    order = dated + [s for s in speakers if not s.get("date")]
    rows = []
    for sp in order:
        rows.append("""<li><a class="talk" href="%(home)s">
        <span class="when">%(when)s</span>
        %(face)s
        <span class="who"><strong>%(name)s</strong><span>%(role)s, %(aff)s</span></span>
        <span class="what">%(title)s<em>Related work: %(known)s</em></span>
        <span class="status %(scls)s">%(status)s</span>
      </a></li>""" % {"home": e(sp["homepage"]),
                      "when": e(nice_date(sp["date"])) if sp.get("date") else "Date TBA",
                      "face": face(sp, root), "name": e(sp["name"]),
                      "role": e(sp["role"]), "aff": e(sp["affiliation"]),
                      "title": e(sp["talk_title"]) if sp.get("talk_title") else "Title to be announced",
                      "known": e(sp["known_for"]),
                      "scls": e(sp.get("status", "tentative")), "status": e(status_label(sp))})
    join = ""
    if sem.get("join_url"):
        join = '\n    <p class="aside"><a href="%s">Join the talk</a></p>' % e(sem["join_url"])
    schedule = """<section class="sec" id="schedule">
  <div class="col">
    <h2>Schedule</h2>%(join)s
    <ul class="talks">
      %(rows)s
    </ul>
  </div>
</section>""" % {"join": join, "rows": "\n      ".join(rows)}

    people = "\n      ".join("""<li>
        %(face)s
        <span>%(name)s<em>%(aff)s</em></span>
      </li>""" % {"face": face(o, root), "aff": e(o["affiliation"]),
                  "name": ('<a href="%s">%s</a>' % (e(o["homepage"]), e(o["name"]))) if o.get("homepage")
                          else "<b>%s</b>" % e(o["name"])}
                                for o in d["organizers"])
    organizers = """<section class="sec" id="organizers">
  <div class="col">
    <h2>Organizers</h2>
    <ul class="people">
      %s
    </ul>
  </div>
</section>""" % people

    write("index.html", page(sem["name"], "\n".join(x for x in [teaser, overview, schedule, organizers] if x), root, sem["tagline"]))


def check(d):
    """Fail early on typos in the data file."""
    slugs = set()
    for sp in d["speakers"]:
        assert sp["slug"] not in slugs, "duplicate speaker slug %s" % sp["slug"]
        slugs.add(sp["slug"])
    assert d.get("organizers"), "add at least one organizer"


def main():
    global FOOT
    d = load()
    check(d)
    FOOT = make_footer(d["seminar"])
    build_home(d)


if __name__ == "__main__":
    main()
