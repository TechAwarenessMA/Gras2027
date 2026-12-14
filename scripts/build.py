#!/usr/bin/env python3
"""Build the site's pages from data/games.json and data/site.json.

    python3 scripts/build.py

Writes index.html, about.html, credits.html, watch.html, 404.html, one page per
game under g/<slug>/, the browser catalogue (assets/js/games-data.js), plus
sitemap.xml, robots.txt, ads.txt and vercel.json.
Needs nothing but Python 3. Run it after editing anything in data/.
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


SITE = load("site.json")
DATA = load("games.json")
CATS = {c["id"]: c for c in DATA["categories"]}
GAMES = DATA["games"]
for _g in GAMES:
    _g.setdefault("cats", [_g["category"]])   # `cats` lists every category a game shows up in
BASE = SITE["url"].rstrip("/")
ADS = SITE.get("ads", {})
SLOTS = ADS.get("slots", {})
TODAY = date.today()


def e(text):
    return html.escape(str(text), quote=True)


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path) or ROOT, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


NEW_DAYS = 45   # a game counts as "New" for this many days after its `added` date
ROW_MAX = 24    # most cards in one home-page row; "View all" shows the rest
VER = ""        # set in main(), once the generated catalogue file exists


def asset_version():
    h = hashlib.md5()
    for rel in ("assets/css/site.css", "assets/js/games-data.js", "assets/js/site.js", "assets/js/home.js",
                "assets/js/play.js", "assets/js/watch.js", "assets/js/ads.js", "assets/js/fx.js", "assets/js/roms.js"):
        with open(os.path.join(ROOT, rel), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:8]


# ------------------------------------------------------------------ thumbnails
def image_width(sips, path):
    out = subprocess.run([sips, "-g", "pixelWidth", path], capture_output=True, text=True).stdout
    try:
        return int(out.strip().rsplit(":", 1)[1])
    except (IndexError, ValueError):
        return 0


def normalise_thumbs():
    """Shrink any oversized thumbnail in place (uses macOS `sips` when present)."""
    sips = shutil.which("sips")
    folder = os.path.join(ROOT, "assets", "thumbs")
    shrunk = 0
    for g in GAMES:
        path = os.path.join(folder, g["slug"] + ".jpg")
        if not os.path.isfile(path):
            print("  ! no thumbnail for %s (expected assets/thumbs/%s.jpg)" % (g["slug"], g["slug"]))
            continue
        if sips and os.path.getsize(path) > 90_000 and image_width(sips, path) > 520:
            subprocess.run([sips, "-s", "format", "jpeg", "-s", "formatOptions", "78",
                            "--resampleWidth", "520", path, "--out", path],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            shrunk += 1
    if shrunk:
        print("  shrunk %d large thumbnails" % shrunk)


# ----------------------------------------------------------------------- icons
# Stroke icons on a 24x24 grid; they take the colour of the text around them.
ICONS = {
    "home": '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 10v10h14V10"/>',
    "dice": '<rect x="4" y="4" width="16" height="16" rx="3"/><circle cx="9" cy="9" r="1.2" fill="currentColor" stroke="none"/><circle cx="15" cy="9" r="1.2" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none"/><circle cx="9" cy="15" r="1.2" fill="currentColor" stroke="none"/><circle cx="15" cy="15" r="1.2" fill="currentColor" stroke="none"/>',
    "star": '<path d="M12 3l2.7 5.8 6.3.8-4.6 4.4 1.2 6.2L12 17.3 6.4 20.2l1.2-6.2L3 9.6l6.3-.8z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><circle cx="12" cy="8" r="1.1" fill="currentColor" stroke="none"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M16.5 16.5L21 21"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "back": '<path d="M19 12H5"/><path d="M11 18l-6-6 6-6"/>',
    "prev": '<path d="M15 5l-7 7 7 7"/>',
    "next": '<path d="M9 5l7 7-7 7"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "fullscreen": '<path d="M4 9V4h5"/><path d="M15 4h5v5"/><path d="M20 15v5h-5"/><path d="M9 20H4v-5"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 7.5l8.5 6 8.5-6"/>',
    "tv": '<rect x="3" y="5" width="18" height="13" rx="2.5"/><path d="M10.5 9v5l4.2-2.5z"/><path d="M8 21h8"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1.1" fill="currentColor" stroke="none"/><circle cx="4.5" cy="12" r="1.1" fill="currentColor" stroke="none"/><circle cx="4.5" cy="18" r="1.1" fill="currentColor" stroke="none"/>',
    "flame": '<path d="M12 3c1 3-4 5-4 9a4 4 0 0 0 8 0c0-2-1-3.5-2-5-.5 1.5-1 2-2 2.5C12.5 7.5 13 5 12 3z"/>',
    "sparkle": '<path d="M11 4l1.9 5.1L18 11l-5.1 1.9L11 18l-1.9-5.1L4 11l5.1-1.9z"/><path d="M19 15v4M17 17h4"/>',
    "zap": '<path d="M13 2L4 14h6l-1 8 9-12h-6l1-8z"/>',
    "crosshair": '<circle cx="12" cy="12" r="7"/><path d="M12 2v5M12 17v5M2 12h5M17 12h5"/>',
    "gamepad": '<rect x="3" y="8" width="18" height="9" rx="4.5"/><path d="M8 10.5v4M6 12.5h4"/><circle cx="15.5" cy="11.5" r="1" fill="currentColor" stroke="none"/><circle cx="17.5" cy="13.5" r="1" fill="currentColor" stroke="none"/>',
    "puzzle": '<path d="M14 3v2a2 2 0 1 0 4 0V3h3v7h-2a2 2 0 1 0 0 4h2v7h-7v-2a2 2 0 1 0-4 0v2H3v-7h2a2 2 0 1 0 0-4H3V3z"/>',
    "car": '<path d="M5 11l1.5-4.5A2 2 0 0 1 8.4 5h7.2a2 2 0 0 1 1.9 1.5L19 11"/><rect x="3" y="11" width="18" height="6" rx="2"/><circle cx="7.5" cy="19.5" r="1.5"/><circle cx="16.5" cy="19.5" r="1.5"/>',
    "ball": '<circle cx="12" cy="12" r="9"/><path d="M12 8l3.2 2.3-1.2 3.7h-4l-1.2-3.7z"/><path d="M12 8V3.5M15.2 10.3l4.3-1.4M14 14l2.6 3.6M10 14l-2.6 3.6M8.8 10.3L4.5 8.9"/>',
    "speed": '<path d="M5 6l6 6-6 6"/><path d="M13 6l6 6-6 6"/>',
    "mushroom": '<path d="M4 12a8 8 0 0 1 16 0z"/><path d="M9 12v5a2 2 0 0 0 2 2h2a2 2 0 0 0 2-2v-5"/><circle cx="12" cy="8" r="1" fill="currentColor" stroke="none"/><circle cx="8" cy="10" r="1" fill="currentColor" stroke="none"/><circle cx="16" cy="10" r="1" fill="currentColor" stroke="none"/>',
    "mouse": '<rect x="7" y="3" width="10" height="18" rx="5"/><path d="M12 7v3"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><ellipse cx="12" cy="12" rx="4.5" ry="9"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><circle cx="17" cy="9" r="2.8"/><path d="M17.5 14.2c2.6.6 4.5 2.9 4.5 5.8"/>',
    "pan": '<circle cx="10" cy="12" r="6"/><circle cx="10" cy="12" r="2" fill="currentColor" stroke="none"/><path d="M16 12h6"/>',
    "balloon": '<ellipse cx="12" cy="9" rx="6" ry="7"/><path d="M11 16.5h2l-1 1.8z"/><path d="M12 18.5c0 2-2 1.5-2 3.5"/>',
    "ghost": '<path d="M5 11a7 7 0 0 1 14 0v9l-2.3-2-2.35 2-2.35-2-2.35 2L9.3 18 5 20z"/><circle cx="9.5" cy="11" r="1.1" fill="currentColor" stroke="none"/><circle cx="14.5" cy="11" r="1.1" fill="currentColor" stroke="none"/>',
    "pawn": '<circle cx="12" cy="7" r="3"/><path d="M10.5 9.5L8 17h8l-2.5-7.5"/><path d="M6 20h12"/>',
    "cards": '<rect x="4" y="6" width="11" height="15" rx="2"/><path d="M9 3h9a2 2 0 0 1 2 2v12"/><path d="M9.5 11l-2 2.5 2 2.5 2-2.5z"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 21H20"/><path d="M9 8h7"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18c1.4 0 2-.9 2-2 0-1.5-1-2 0-3 1.3-1.3 7 .4 7-4a9 9 0 0 0-9-9z"/><circle cx="7.8" cy="11.5" r="1" fill="currentColor" stroke="none"/><circle cx="11" cy="7.5" r="1" fill="currentColor" stroke="none"/><circle cx="15.5" cy="8.5" r="1" fill="currentColor" stroke="none"/>',
    "hourglass": '<path d="M7 3h10v4l-4 4v2l4 4v4H7v-4l4-4v-2L7 7z"/>',
    "flask": '<path d="M10 3v6l-5.5 9a2 2 0 0 0 1.7 3h11.6a2 2 0 0 0 1.7-3L14 9V3"/><path d="M8.5 3h7"/><path d="M7 15h10"/>',
}


def icon(name, cls=""):
    return ('<svg class="icon%s" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'
            % (" " + cls if cls else "", ICONS[name]))


# ----------------------------------------------------------------- categories
def is_new(g):
    try:
        return date.fromisoformat(g.get("added", "")) >= TODAY - timedelta(days=NEW_DAYS)
    except ValueError:
        return False


def cats_of(g):
    """A game's categories; "new" is worked out from its `added` date, never typed in."""
    cats = [c for c in g["cats"] if c != "new"]
    if is_new(g):
        cats.append("new")
    return cats


def games_in(cat_id):
    games = [g for g in GAMES if cat_id in cats_of(g)]
    if cat_id == "new":
        # newest first; games added on the same day keep the latest addition (lowest in games.json) in front
        games.reverse()
        games.sort(key=lambda g: g.get("added", ""), reverse=True)
    return games


def build_catalog():
    """assets/js/games-data.js: the catalogue the browser uses for search, categories and the sidebar."""
    cats = [{"id": c["id"], "name": c["label"], "icon": c["icon"]} for c in DATA["categories"] if games_in(c["id"])]
    games = []
    for g in GAMES:
        item = {"id": g["slug"], "name": g["title"], "cats": cats_of(g)}
        if g.get("tags"):
            item["tags"] = g["tags"]
        games.append(item)
    js = ("/* Generated by scripts/build.py from data/games.json. Do not edit here: change data/games.json and rebuild. */\n"
          "window.GAME_CATEGORIES = %s;\n\n"
          "window.SITE_ICONS = %s;\n\n"
          "window.iconSVG = function (name, cls) {\n"
          "\tvar body = window.SITE_ICONS[name];\n"
          "\tif (!body) return \"\";\n"
          "\treturn '<svg class=\"icon' + (cls ? \" \" + cls : \"\") + '\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" "
          "stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\">' + body + \"</svg>\";\n"
          "};\n\n"
          "window.GAMES = [\n%s\n];\n"
          % (json.dumps(cats, indent="\t"), json.dumps(ICONS, indent="\t"),
             ",\n".join("\t" + json.dumps(x, ensure_ascii=False) for x in games)))
    write("assets/js/games-data.js", js)


# -------------------------------------------------------------------- snippets
def ad(name, kind, extra=""):
    slot = SLOTS.get(name) or SLOTS.get("default")
    if not (slot and ADS.get("client")):
        return ""
    return ('<div class="ad ad-%s%s" data-ad-client="%s" data-ad-slot="%s"></div>'
            % (kind, extra, e(ADS["client"]), e(slot)))


def head(title, description, path, ads=True, image=None, extra="", index=True):
    canonical = BASE + path
    image = BASE + (image or "/assets/img/share.jpg")
    tags = [
        '<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
        "<title>%s</title>" % e(title),
        '<meta name="description" content="%s">' % e(description),
        '<link rel="canonical" href="%s">' % e(canonical),
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="%s">' % e(SITE["name"]),
        '<meta property="og:title" content="%s">' % e(title),
        '<meta property="og:description" content="%s">' % e(description),
        '<meta property="og:url" content="%s">' % e(canonical),
        '<meta property="og:image" content="%s">' % e(image),
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="theme-color" content="#151515">',
        '<link rel="icon" type="image/svg+xml" href="/assets/img/logo.svg">',
        '<link rel="apple-touch-icon" href="/assets/img/icon.png">',
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:ital,wdth,wght@0,62..125,100..900;1,62..125,100..900&family=Outfit:wght@400..900&display=swap">',
        # .js switches on the scroll-in animations; if the scripts never arrive, drop it so nothing stays hidden
        "<script>document.documentElement.className='js';setTimeout(function(){if(!window.Site)document.documentElement.className=''},4000);</script>",
        '<link rel="stylesheet" href="/assets/css/site.css?v=%s">' % VER,
    ]
    if not index:
        tags.insert(4, '<meta name="robots" content="noindex">')
    ga = SITE.get("analytics", {}).get("ga")
    if ga:
        tags.append('<script async src="https://www.googletagmanager.com/gtag/js?id=%s"></script>' % e(ga))
        tags.append("<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
                    "gtag('js',new Date());gtag('config','%s');</script>" % e(ga))
    clarity = SITE.get("analytics", {}).get("clarity")
    if clarity:
        tags.append('<script>(function(c,l,a,r,i,t,y){c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};'
                    't=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;'
                    'y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);})'
                    '(window,document,"clarity","script","%s");</script>' % e(clarity))
    if ads and ADS.get("client"):
        tags.append('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=%s" '
                    'crossorigin="anonymous"></script>' % e(ADS["client"]))
    if extra:
        tags.append(extra)
    return "<head>\n\t" + "\n\t".join(tags) + "\n</head>"


SHARE_SITE = ('data-open-share data-share-url="%s/" data-share-title="%s" '
              'data-share-what="Send this site to your classmates by email, or copy the link."'
              % (e(BASE), e(SITE["name"])))


def side_link(href, icon_name, label, route=""):
    return ('<a class="side-link" href="%s"%s><span class="side-icon">%s</span><span>%s</span></a>'
            % (href, ' data-route="%s"' % route if route else "", icon(icon_name), e(label)))


def brand_html():
    """Gras2027 -> Gras<span>2027</span>: the year is set in blue."""
    name = SITE["brand"]
    cut = len(name.rstrip("0123456789"))
    return e(name[:cut]) + ("<span>%s</span>" % e(name[cut:]) if name[cut:] else "")


def brand_letters():
    """The hero logo with each letter in its own box, so they can drop in one at a time."""
    name = SITE["brand"]
    cut = len(name.rstrip("0123456789"))
    letters = ['<i style="--i:%d">%s</i>' % (i, e(ch)) for i, ch in enumerate(name)]
    return "".join(letters[:cut]) + ("<span>%s</span>" % "".join(letters[cut:]) if letters[cut:] else "")


# Decoration only: playing pieces around the hero. Drawn for this site.
PIECES = """<div class="pieces" aria-hidden="true">
			<span class="piece p-die"><svg viewBox="0 0 64 64"><rect x="6" y="6" width="52" height="52" rx="12" fill="#f8b928" stroke="#f3ebd3" stroke-width="4"/><g fill="#151515"><circle cx="20" cy="20" r="4.5"/><circle cx="44" cy="20" r="4.5"/><circle cx="32" cy="32" r="4.5"/><circle cx="20" cy="44" r="4.5"/><circle cx="44" cy="44" r="4.5"/></g></svg></span>
			<span class="piece p-pawn"><svg viewBox="0 0 64 64"><path d="M32 6a11 11 0 0 1 7 19c7 6 11 17 13 31H12c2-14 6-25 13-31a11 11 0 0 1 7-19z" fill="#f47c9c" stroke="#f3ebd3" stroke-width="4" stroke-linejoin="round"/><path d="M19 47h26" stroke="#151515" stroke-width="3" stroke-linecap="round"/></svg></span>
			<span class="piece p-star"><svg viewBox="0 0 24 24"><path d="M12 3l2.7 5.8 6.3.8-4.6 4.4 1.2 6.2L12 17.3 6.4 20.2l1.2-6.2L3 9.6l6.3-.8z" fill="#3fa9f5" stroke="#f3ebd3" stroke-width="1.5" stroke-linejoin="round"/></svg></span>
			<span class="piece p-coin"><svg viewBox="0 0 64 64"><circle cx="32" cy="32" r="25" fill="#2fb457" stroke="#f3ebd3" stroke-width="4"/><circle cx="32" cy="32" r="15" fill="none" stroke="#151515" stroke-width="3" stroke-dasharray="4 5"/><circle cx="32" cy="32" r="5" fill="#151515"/></svg></span>
			<span class="piece p-card"><svg viewBox="0 0 64 64"><rect x="12" y="6" width="40" height="52" rx="7" fill="#9b7be0" stroke="#f3ebd3" stroke-width="4"/><path d="M32 20l9 12-9 12-9-12z" fill="#151515"/></svg></span>
			<span class="piece p-spark s1"><svg viewBox="0 0 24 24"><path d="M12 2l2.6 7.4L22 12l-7.4 2.6L12 22l-2.6-7.4L2 12l7.4-2.6z" fill="#f3ebd3"/></svg></span>
			<span class="piece p-spark s2"><svg viewBox="0 0 24 24"><path d="M12 2l2.6 7.4L22 12l-7.4 2.6L12 22l-2.6-7.4L2 12l7.4-2.6z" fill="#f8b928"/></svg></span>
			<span class="piece p-spark s3"><svg viewBox="0 0 24 24"><path d="M12 2l2.6 7.4L22 12l-7.4 2.6L12 22l-2.6-7.4L2 12l7.4-2.6z" fill="#f47c9c"/></svg></span>
		</div>"""


def tape(games):
    """A strip of game names that scrolls sideways for ever. The list is printed twice so the loop has no seam."""
    names = "".join("<span>%s</span>" % e(g["title"]) for g in games)
    return '<div class="tape" aria-hidden="true"><div class="tape-run">%s%s</div></div>' % (names, names)


def sidebar():
    cats = "\n\t\t\t".join(side_link("/#c/" + c["id"], c["icon"], c["label"], "c/" + c["id"])
                           for c in DATA["categories"] if games_in(c["id"]))
    return """<aside class="sidebar" id="sidebar" aria-label="Menu">
	<a class="side-logo" href="/"><img src="/assets/img/logo.svg" alt="" width="34" height="34">%s</a>
	<nav id="side-nav" aria-label="Browse">
		%s
		<button class="side-link" type="button" data-random><span class="side-icon">%s</span><span>Random Game</span></button>
		%s
		<button class="side-link" type="button" %s><span class="side-icon">%s</span><span>Share with classmates</span></button>
		<div class="side-block">
			<h3>Favorites</h3>
			<div class="side-list" id="side-favs"><p class="side-hint">Hover a game and hit the star</p></div>
		</div>
		<div class="side-block">
			<h3>Recently Played</h3>
			<div class="side-list" id="side-recent"><p class="side-hint">Games you play show up here</p></div>
		</div>
		<div class="side-block">
			<h3>Categories</h3>
			%s
		</div>
		<div class="side-block">
			%s
			%s
		</div>
	</nav>
</aside>
<div class="side-scrim" id="side-scrim"></div>""" % (
        brand_html(), side_link("/", "home", "Home", "home"), icon("dice"),
        side_link("/watch.html", "tv", "Watch", "watch") + "\n\t\t" + side_link("/roms.html", "gamepad", "ROM player", "roms"),
        SHARE_SITE, icon("mail"), cats,
        side_link("/about.html", "info", "About", "about"),
        side_link("/credits.html", "list", "Credits & licenses", "credits"))


NAV_ART = {
    "menu": '<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="currentColor" d="M9 12h30a2.5 2.5 0 0 1 0 5H9a2.5 2.5 0 0 1 0-5Zm0 9.5h30a2.5 2.5 0 0 1 0 5H9a2.5 2.5 0 0 1 0-5ZM9 31h30a2.5 2.5 0 0 1 0 5H9a2.5 2.5 0 0 1 0-5Z"/></svg>',
    "games": '<img src="/assets/img/game_logo.png" class="nav-games" alt="" width="46" height="46">',
    "watch": '<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="M8 9h32a4 4 0 0 1 4 4v19a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V13a4 4 0 0 1 4-4Zm12 7.2v12.6a1 1 0 0 0 1.5.860l10.8-6.3a1 1 0 0 0 0-1.72l-10.8-6.3a1 1 0 0 0-1.5.860ZM16 40h16a1.5 1.5 0 0 1 0 3H16a1.5 1.5 0 0 1 0-3Z"/></svg>',
    "roms": '<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="M11 6h26a4 4 0 0 1 4 4v28a4 4 0 0 1-4 4h-3v-7H14v7h-3a4 4 0 0 1-4-4V10a4 4 0 0 1 4-4Zm4 6v13h18V12H15Z"/></svg>',
    "about": '<img src="/assets/img/tools.png" class="nav-tools" alt="" width="44" height="44">',
    "share": '<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="M7 10h34a4 4 0 0 1 4 4v20a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V14a4 4 0 0 1 4-4Zm1.6 4 13.5 10.3a3.1 3.1 0 0 0 3.8 0L39.4 14H8.6ZM7 16.9V34h34V16.9L28.3 26.6a7.1 7.1 0 0 1-8.6 0L7 16.9Z"/></svg>',
}


def topbar(active):
    """The segmented pill from the original site: the controller logo is Games, with the newer pages beside it."""
    def link(key, href, label):
        return '<li%s><a href="%s"%s>%s<span>%s</span></a></li>' % (
            ' class="active"' if key == active else "", href,
            ' aria-current="page"' if key == active else "", NAV_ART[key], label)
    return """<header class="topbar">
	<nav class="nav" aria-label="Main">
		<ul>
			<li><button type="button" id="menu-toggle" aria-controls="sidebar" aria-expanded="false">%s<span>Menu</span></button></li>
			%s
			%s
			%s
			%s
			<li><button type="button" %s>%s<span>Share</span></button></li>
		</ul>
	</nav>
</header>""" % (NAV_ART["menu"], link("games", "/", "Games"), link("watch", "/watch.html", "Watch"),
                link("roms", "/roms.html", "ROMs"), link("about", "/about.html", "About"), SHARE_SITE, NAV_ART["share"])


def footer():
    return """<footer class="disclaimer">
	<p>%s</p>
	<nav aria-label="Footer">
		<a href="/">Games</a>
		<a href="/watch.html">Watch</a>
		<a href="/roms.html">ROM player</a>
		<a href="/about.html">About</a>
		<a href="/credits.html">Credits &amp; licenses</a>
		<button type="button" %s>Share with classmates</button>
	</nav>
</footer>""" % (e(SITE["disclaimer"]), SHARE_SITE)


def scripts(*names):
    return "\n".join('<script src="/assets/js/%s.js?v=%s" defer></script>' % (n, VER) for n in names)


def page(head_html, body_class, body):
    return "<!DOCTYPE html>\n<html lang=\"en\">\n\n%s\n\n<body class=\"%s\">\n\n%s\n\n</body>\n\n</html>\n" % (
        head_html, body_class, body)


def shell(active, main, js):
    """A page with the menu drawer and the top bar around it."""
    return "%s\n\n<div class=\"content\">\n\n%s\n\n%s\n\n%s\n\n</div>\n\n%s" % (
        sidebar(), topbar(active), main, footer(), scripts("games-data", "site", "fx", *js))


def tiles(labels, flip=False):
    """The labelled squares printed along one stretch of the path."""
    labels = list(reversed(labels)) if flip else labels
    order = range(len(labels) - 1, -1, -1) if flip else range(len(labels))
    return '<div class="tiles" aria-hidden="true">%s</div>' % "".join(
        '<span style="--i:%d">%s</span>' % (i, e(x)) for i, x in zip(order, labels))


def card(g, eager=False):
    return ('<a class="card" href="/g/%s/" data-game="%s"><img src="/assets/thumbs/%s.jpg" alt="%s" %s>'
            '<span class="card-title">%s</span></a>'
            % (e(g["slug"]), e(g["slug"]), e(g["slug"]), e(g["title"]),
               'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"', e(g["title"])))


# ------------------------------------------------------------------------ home
def build_home():
    cats = [c for c in DATA["categories"] if games_in(c["id"])]
    rows = []
    for n, c in enumerate(cats):
        games = games_in(c["id"])
        extra = ""
        if n == 0:
            extra = ad("home_top", "banner")
        elif n % 4 == 3:      # after the 4th, 8th, 12th... row: a screen or more apart
            extra = ad("home_infeed", "banner")
        rows.append("""<section class="cat-section stop reveal" id="row-%s">
				%s%s
				<div class="section-head">
					<div><h2>%s %s</h2><p>%d games</p></div>
					<a class="pill view-all" href="#c/%s">View all (%d)</a>
				</div>
				<div class="hrow-wrap"><div class="hrow">
					%s
				</div></div>%s%s
			</section>""" % (e(c["id"]), '<span class="flag" aria-hidden="true">START</span>\n\t\t\t\t' if n == 0 else "",
                     tiles([c["label"]] + [g["title"] for g in games[:5]], flip=n % 2 == 1),
                     icon(c["icon"]), e(c["label"]), len(games), e(c["id"]), len(games),
                     "\n\t\t\t\t\t".join(card(g, eager=(n == 0 and i < 8)) for i, g in enumerate(games[:ROW_MAX])),
                     "\n\t\t\t\t" + extra if extra else "",
                     '\n\t\t\t\t<div class="ready" aria-hidden="true"><span>READY?</span></div>' if n == len(cats) - 1 else ""))

    chips = ['<a class="chip" href="#c/%s" data-route="c/%s" style="--i:%d">%s <b>%d</b></a>'
             % (e(c["id"]), e(c["id"]), i, e(c["label"]), len(games_in(c["id"]))) for i, c in enumerate(cats)]
    chips.append('<a class="chip" href="#favorites" data-route="favorites" style="--i:%d">%s Favorites</a>' % (len(cats), icon("star")))
    chips.append('<a class="chip" href="#recent" data-route="recent" style="--i:%d">%s Recently played</a>' % (len(cats) + 1, icon("clock")))

    main = """<main>
	<h1 class="sr-only">%s</h1>
	<section class="hero">
		<p class="logo" aria-hidden="true">%s</p>
		<p class="hero-tag"><span data-count="%d">%d</span> open source games. Nothing to download.</p>
		<p class="hero-note">free, in your browser</p>
		<div class="searchbox box">
			<div class="field">
				<label for="game-search">Find a game</label>
				<div class="searchbar">
					<span class="search-icon">%s</span>
					<input type="search" id="game-search" placeholder="Search %d games..." autocomplete="off" spellcheck="false">
					<kbd>/</kbd>
				</div>
			</div>
			<button class="pill" type="button" data-random>%s Play a random game</button>
		</div>
		%s
	</section>
	<nav class="chips" aria-label="Categories">
		%s
	</nav>
	<div id="home">
		%s
		<div class="path">
			%s
		</div>
		<section class="tell">
			<h2>Tell your classmates</h2>
			<p>Send the link by email. Your own mail app opens with the message already written, so nothing is sent from this site.</p>
			<button class="pill" type="button" %s>%s Share by email</button>
		</section>
		%s
	</div>
	<div id="view" hidden%s></div>
</main>""" % (e(SITE["name"]), brand_letters(), len(GAMES), len(GAMES), icon("search"), len(GAMES), icon("dice"), PIECES,
              "\n\t\t".join(chips), tape((games_in("popular") or GAMES)[:ROW_MAX]), "\n\n\t\t\t".join(rows), SHARE_SITE, icon("mail"), ad("footer", "banner"),
              ' data-ad-client="%s" data-ad-slot="%s"' % (e(ADS["client"]), e(SLOTS.get("list_infeed") or SLOTS.get("default")))
              if ADS.get("client") and (SLOTS.get("list_infeed") or SLOTS.get("default")) else "")

    ld = json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": BASE + "/",
                     "potentialAction": {"@type": "SearchAction", "target": BASE + "/?q={search_term_string}",
                                         "query-input": "required name=search_term_string"}})
    write("index.html", page(
        head("%s | %s" % (SITE["name"], SITE["brand"]), SITE["description"], "/",
             extra='<script type="application/ld+json">%s</script>' % ld),
        "page-games", shell("games", main, ("home", "ads"))))


# ------------------------------------------------------------------ game pages
def related(g, n=10):
    mine = set(cats_of(g)) - {"popular", "new"}
    same = [x for x in GAMES if x["slug"] != g["slug"] and mine & set(x["cats"])]
    if same:
        k = int(hashlib.md5(g["slug"].encode()).hexdigest(), 16) % len(same)
        same = same[k:] + same[:k]
    picks = same[:n]
    if len(picks) < n:
        seen = {x["slug"] for x in picks} | {g["slug"]}
        picks += [x for x in GAMES if "popular" in x["cats"] and x["slug"] not in seen][:n - len(picks)]
    return picks


def build_game(g):
    url = "/g/%s/" % g["slug"]
    external = g["path"].startswith("http")
    src = g["path"] if external else "/" + g["path"]
    thumb = "/assets/thumbs/%s.jpg" % g["slug"]
    desc = g.get("description") or "Play %s free in your browser." % g["title"]
    cat = CATS[g["category"]]
    in_cat = len(games_in(cat["id"]))

    tags = "\n\t\t".join('<a class="chip" href="/#c/%s">%s %s</a>' % (e(c), icon(CATS[c]["icon"]), e(CATS[c]["label"]))
                         for c in cats_of(g))

    info = '<div><h2 class="h2">About %s</h2><p>%s</p></div>' % (e(g["title"]), e(desc))
    if g.get("controls"):
        info += '\n\t\t\t<div><h2 class="h2">How to play</h2><p>%s</p></div>' % e(g["controls"])

    stickers = []
    if g.get("author"):
        stickers.append('<div class="sticker orange"><b>Made by</b>%s</div>' % e(g["author"]))
    if g.get("license") or g.get("source"):
        label = "%s, open source" % e(g["license"]) if g.get("license") else "Open source"
        link = ('<a href="%s" rel="noopener" target="_blank">%s</a>' % (e(g["source"]), e(re.sub(r"^https?://(www\.)?", "", g["source"]).rstrip("/")))
                if g.get("source") else "Shared under its original license.")
        stickers.append('<div class="sticker"><b>%s</b>%s</div>' % (label, link))
    credits = '\n\t\t<div class="game-credits">\n\t\t\t%s\n\t\t</div>' % "\n\t\t\t".join(stickers) if stickers else ""

    frame_style = ' style="height:auto;aspect-ratio:%s"' % e(g["aspect"]) if g.get("aspect") else ""

    # "licensed_only": true in data/site.json keeps every ad off the pages of games that have no license listed
    ads_ok = bool(g.get("license")) or not ADS.get("licensed_only")
    show = (lambda name, kind: ad(name, kind)) if ads_ok else (lambda name, kind: "")

    main = """<main class="player-wrap">

	%s

	<nav class="band" aria-label="You are here">
		<span class="band-num" aria-hidden="true">%d</span><a href="/">All games</a><a href="/#c/%s">%s</a><span class="here">%s</span><span class="rest"></span>
	</nav>

	<div class="player-bar">
		<h1 class="display small" id="player-title">%s</h1>
		<div class="player-actions">
			<button class="pill" type="button" id="player-fav" title="Add to favorites" aria-pressed="false">%s<span>Add to favorites</span></button>
			<button class="pill ghost" type="button" id="player-random" data-random-icon>%s Random</button>
			<button class="pill ghost" type="button" id="player-share" data-open-share data-share-id="%s" data-share-url="%s" data-share-title="%s" data-share-what="Send %s to your classmates by email, or copy the link.">%s Share by email</button>
			<button class="pill ghost" type="button" id="player-fullscreen">%s Full screen</button>
		</div>
	</div>

	<div class="box player-box">
		<div class="player-frame-wrap" id="player-stage" data-game="%s" data-title="%s" data-cat="%s">
			<div class="frame-loader" aria-hidden="true"><span class="loader-die"></span><span>Setting up the board...</span></div>
			<iframe id="player-frame" src="%s" title="%s"%s onload="this.parentNode.classList.add('loaded')" allow="fullscreen; autoplay; gamepad; clipboard-write; accelerometer; gyroscope" allowfullscreen sandbox="allow-scripts allow-same-origin allow-forms allow-pointer-lock allow-popups allow-popups-to-escape-sandbox allow-modals allow-orientation-lock allow-downloads"></iframe>
		</div>
		<div class="player-hint">
			<span>%s</span>
			<a href="%s" target="_blank" rel="noopener">Open the game in its own tab</a>
		</div>
	</div>

	<div class="player-tags chips" id="player-tags">
		%s
	</div>

	<section class="game-info">
		<div class="game-copy">
			%s
		</div>%s
	</section>

	%s

	<section class="more-games">
		<div class="section-head">
			<h2>More games you might like</h2>
			<a class="pill view-all" href="/#c/%s">View all (%d)</a>
		</div>
		<div class="games-grid" id="suggestions">
			%s
		</div>
	</section>

	%s

</main>""" % (show("play_top", "banner"), in_cat, e(cat["id"]), e(cat["label"]), e(g["title"]),
              e(g["title"]), icon("star"), icon("dice"),
              e(g["slug"]), e(BASE + url), e(g["title"]), e(g["title"]), icon("mail"), icon("fullscreen"),
              e(g["slug"]), e(g["title"]), e(g["category"]), e(src), e(g["title"]), frame_style,
              e(g.get("controls") or "Plays right here in your browser."), e(src),
              tags, info, credits, show("play_below", "banner"),
              e(cat["id"]), in_cat, "\n\t\t\t".join(card(x) for x in related(g, 12)),
              show("footer", "banner"))

    ld = json.dumps({"@context": "https://schema.org", "@type": "VideoGame", "name": g["title"], "description": desc,
                     "url": BASE + url, "image": BASE + thumb, "genre": cat["label"],
                     "gamePlatform": "Web browser", "applicationCategory": "Game", "operatingSystem": "Any",
                     "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}})
    write("g/%s/index.html" % g["slug"], page(
        head("%s — play free online | %s" % (g["title"], SITE["name"]), desc, url, image=thumb, ads=ads_ok,
             extra='<script type="application/ld+json">%s</script>' % ld),
        "page-play", shell("games", main, ("play", "ads"))))


# ----------------------------------------------------------------- other pages
def build_watch():
    services = ["YouTube", "YouTube Shorts", "TikTok", "Vimeo", "Twitch", "Dailymotion", "Instagram", "Streamable"]
    main = """<main class="watch">
	<section class="hero">
		<h1 class="display">Watch<span>.here</span></h1>
		<p class="hero-tag">Paste a video link and it plays right here.</p>
		<form class="watch-form box" id="watch-form">
			<div class="field">
				<label for="watch-url">Video link</label>
				<div class="searchbar">
					<span class="search-icon">%s</span>
					<input id="watch-url" type="text" inputmode="url" placeholder="Paste a YouTube or TikTok link" autocomplete="off" spellcheck="false" autofocus>
				</div>
			</div>
			<button class="pill" type="submit">Play it</button>
		</form>
		<p class="watch-note" id="watch-note" role="status"></p>
		<div class="services chips" aria-label="Works with">
			%s
		</div>
	</section>

	<div class="watch-cols">
		<div class="watch-main">
			<section class="player box" id="player" hidden>
				<div class="player-frame-wrap stage" id="watch-stage"></div>
				<div class="watch-bar">
					<p id="watch-caption"></p>
					<div>
						<a class="btn" id="watch-open" target="_blank" rel="noopener"><span>Open original</span></a>
						<button class="btn primary" type="button" id="watch-share">%s Share</button>
					</div>
				</div>
			</section>
			<div class="box watch-empty">
				<div class="player-frame-wrap stage">
					<svg width="56" height="64" viewBox="0 0 56 64" aria-hidden="true"><path d="M0 0L56 32L0 64Z" fill="#f3ebd3"/></svg>
					<span>The video plays here</span>
				</div>
			</div>
		</div>
		<div class="watch-side">
			<div>
				<h2 class="h2">How it works</h2>
				<p>Videos play in each service&rsquo;s own official player, straight from that service &mdash; the same
					way an embedded video works on any website. Nothing is downloaded or re-hosted here, and your recently
					watched list stays in this browser.</p>
			</div>
			<section id="watch-history" hidden>
				<div class="section-head">
					<h2>Recently watched</h2>
					<button class="view-all" type="button" id="watch-clear">Clear</button>
				</div>
				<div class="history"></div>
			</section>
		</div>
	</div>
</main>""" % (icon("link"), "\n\t\t\t".join('<span class="chip" style="--i:%d">%s</span>' % (i, s) for i, s in enumerate(services)),
              icon("mail"))
    # No ad code on this page: it has no content of our own, only other people's embedded videos.
    write("watch.html", page(
        head("Watch YouTube, TikTok and more | %s" % SITE["name"],
             "Paste a YouTube, TikTok, Vimeo or Twitch link and watch it in one place.", "/watch.html", ads=False),
        "page-games", shell("watch", main, ("watch",))))


# Systems the ROM player offers: (label, EmulatorJS core, file endings that mean this system)
ROM_SYSTEMS = [
    ("NES", "nes", "nes fds unf unif"),
    ("Super Nintendo", "snes", "sfc smc fig swc bsx"),
    ("Game Boy / Color", "gb", "gb gbc dmg"),
    ("Game Boy Advance", "gba", "gba"),
    ("Nintendo 64", "n64", "n64 z64 v64"),
    ("Nintendo DS", "nds", "nds"),
    ("Sega Genesis / Mega Drive", "segaMD", "md gen smd"),
    ("Sega Master System", "segaMS", "sms"),
    ("Sega Game Gear", "segaGG", "gg"),
    ("Atari 2600", "atari2600", "a26"),
    ("Atari 7800", "atari7800", "a78"),
    ("Atari Lynx", "lynx", "lnx"),
    ("PC Engine / TurboGrafx-16", "pce", "pce"),
    ("Neo Geo Pocket", "ngp", "ngp ngc"),
    ("WonderSwan", "ws", "ws wsc"),
    ("ColecoVision", "coleco", "col cv"),
    ("Virtual Boy", "vb", "vb vboy"),
]
EMULATOR_DATA = "https://cdn.emulatorjs.org/stable/data/"


def load_roms():
    """Free homebrew games offered on the ROM page: data/roms.json, if there is one.
    Only games whose file and license file are both in the repository are shown."""
    path = os.path.join(ROOT, "data", "roms.json")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        roms = json.load(f).get("roms", [])
    cores = {c for _, c, _ in ROM_SYSTEMS}
    keep = []
    for r in roms:
        license_file = os.path.splitext(r.get("file", ""))[0] + ".LICENSE.txt"
        if (r.get("system") in cores and os.path.isfile(os.path.join(ROOT, r.get("file", "")))
                and os.path.isfile(os.path.join(ROOT, license_file))):
            if r.get("thumb") and not os.path.isfile(os.path.join(ROOT, r["thumb"])):
                r = dict(r, thumb="")
            keep.append(dict(r, license_file=license_file))
    return keep


ROMS = load_roms()
ROM_LABEL = {c: l for l, c, _ in ROM_SYSTEMS}
ROM_SHORT = {"gb": "Game Boy", "gba": "Game Boy Advance", "segaMD": "Sega Genesis", "segaMS": "Master System",
             "snes": "Super Nintendo"}


def rom_card(r):
    art = ('<img src="/%s" alt="" loading="lazy" decoding="async">' % e(r["thumb"]) if r.get("thumb")
           else '<span class="rom-blank" aria-hidden="true">%s</span>' % icon("gamepad"))
    return ('<button class="card rom-card" type="button" data-rom="%s" title="%s">%s'
            '<span class="card-title">%s</span><span class="rom-sys">%s</span></button>'
            % (e(r["slug"]), e(r.get("description", "")), art, e(r["title"]), e(ROM_SHORT.get(r["system"], ROM_LABEL[r["system"]]))))


def rom_shelf():
    if not ROMS:
        return ""
    return """
	<section class="rom-shelf" id="free-games">
		<div class="section-head">
			<h2>Free games, ready to play</h2>
			<p>%d homebrew games made for old consoles by their own authors, shared under open licenses. Pick one and it starts.</p>
		</div>
		<div class="rom-grid">
			%s
		</div>
		<p class="small">Authors and licenses are on the <a href="/credits.html#homebrew">credits page</a>.</p>
	</section>
""" % (len(ROMS), "\n\t\t\t".join(rom_card(r) for r in ROMS))


def build_roms():
    """The ROM player: free homebrew games from data/roms.json, or a file from the visitor's own device."""
    endings = sorted({"." + x for _, _, exts in ROM_SYSTEMS for x in exts.split()} | {".zip", ".7z", ".bin"})
    systems = json.dumps([{"label": l, "core": c, "ext": x.split()} for l, c, x in ROM_SYSTEMS], separators=(",", ":"))
    shelf = json.dumps([{"slug": r["slug"], "title": r["title"], "core": r["system"], "file": "/" + r["file"],
                         "author": r.get("author", ""), "license": r.get("license", ""), "source": r.get("source", ""),
                         "text": r.get("description", ""), "controls": r.get("controls", "")} for r in ROMS],
                       separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    main = """<main class="roms">
	<section class="hero">
		<h1 class="display">ROM<span>.player</span></h1>
		<p class="hero-tag">%s</p>
		<div class="rom-drop box" id="rom-drop">
			<input class="sr-only" type="file" id="rom-file" accept="%s">
			<label class="pill" for="rom-file">%s Choose a ROM file</label>
			<p>or drop one on this box</p>
			<div class="field">
				<label for="rom-system">System</label>
				<select id="rom-system">
					<option value="">Work it out from the file name</option>
					%s
				</select>
			</div>
		</div>
		<p class="watch-note" id="rom-note" role="status"></p>
		<div class="services chips" aria-label="Plays">
			%s
		</div>
	</section>
%s
	<div class="watch-cols">
		<div class="watch-main">
			<section class="player box" id="rom-player" hidden>
				<div class="player-frame-wrap stage rom-stage" id="rom-stage"></div>
				<div class="watch-bar">
					<p id="rom-caption"></p>
					<div>
						<button class="btn" type="button" id="rom-full">%s Full screen</button>
						<button class="btn primary" type="button" id="rom-close">Close game</button>
					</div>
				</div>
			</section>
			<div class="rom-about box" id="rom-about" hidden>
				<h2 class="h2" id="rom-about-title"></h2>
				<p id="rom-about-text"></p>
				<p class="small" id="rom-about-credit"></p>
			</div>
			<div class="box watch-empty">
				<div class="player-frame-wrap stage">
					<svg width="72" height="64" viewBox="0 0 72 64" aria-hidden="true"><path d="M6 4h60v44H52v12H20V48H6z" fill="#f3ebd3"/><rect x="16" y="12" width="40" height="22" fill="#151515"/></svg>
					<span>Your game plays here</span>
				</div>
			</div>
		</div>
		<div class="watch-side">
			<div>
				<h2 class="h2">How it works</h2>
				<p>Games run in an emulator inside this browser tab. A file you open yourself never leaves your
					device: nothing is uploaded.</p>
			</div>
			<div>
				<h2 class="h2">Controls and saves</h2>
				<p>Keyboard and gamepads both work. The bar under the game has a controller button that shows the keys
					and lets you change them, plus save and load buttons. Saves stay in this browser.</p>
			</div>
			<div>
				<h2 class="h2">Only play what you own</h2>
				<p>%s</p>
			</div>
			<p class="small">The emulator is <a href="https://emulatorjs.org/" target="_blank" rel="noopener">EmulatorJS</a>,
				open source under GPL-3.0, loaded from its own servers when you open a file.</p>
		</div>
	</div>
</main>
<script>window.ROM_SYSTEMS=%s;window.ROM_SHELF=%s;</script>""" % (
              "Play a free homebrew game, or open a game file you own." if ROMS else "Open a game file you own and play it right here.",
              ",".join(endings), icon("gamepad"),
              "\n\t\t\t\t\t".join('<option value="%s">%s</option>' % (c, e(l)) for l, c, _ in ROM_SYSTEMS),
              "\n\t\t\t".join('<span class="chip" style="--i:%d">%s</span>' % (i, e(l)) for i, (l, _, _) in enumerate(ROM_SYSTEMS[:10])),
              rom_shelf(), icon("fullscreen"),
              ("The free games on this page are homebrew: written for old consoles by their own authors and shared under "
               "open licenses. For anything else, use ROM files made from games you own. This site hosts no commercial games."
               if ROMS else
               "Use ROM files made from games you own, or free homebrew games whose authors allow sharing. "
               "This site does not provide ROMs."),
              systems, shelf)
    # No ad code here, for the same reason as the video page: what plays is not this site's own content.
    write("roms.html", page(
        head("ROM player: NES, SNES, Game Boy, GBA and more | %s" % SITE["name"],
             ("Play free homebrew games for Game Boy, NES and more, or open a ROM file from your own device. "
              "Nothing is uploaded.") if ROMS else
             "Open a ROM file from your own device and play it in the browser. Nothing is uploaded.", "/roms.html", ads=False),
        "page-games", shell("roms", main, ("roms",))))

    # The emulator runs in its own small page inside a frame, so closing a game throws all of it away.
    write("rom-player.html", """<!DOCTYPE html>
<html lang="en">
<head>
	<meta charset="UTF-8">
	<meta name="viewport" content="width=device-width, initial-scale=1.0">
	<meta name="robots" content="noindex">
	<title>ROM player</title>
	<style>html,body{margin:0;height:100%%;background:#000;overflow:hidden}#game{width:100%%;height:100%%}</style>
</head>
<body>
<div id="game"></div>
<script>
window.startRom = function (o) {
	window.EJS_player = '#game';
	window.EJS_core = o.core;
	// re-wrap the file in this frame, or the emulator does not recognise it as a File
	window.EJS_gameUrl = new File([o.file], o.fileName);
	window.EJS_gameName = o.name;
	window.EJS_pathtodata = '%s';
	window.EJS_color = '#f8b928';
	window.EJS_backgroundColor = '#151515';
	window.EJS_startOnLoaded = true;
	var s = document.createElement('script');
	s.src = window.EJS_pathtodata + 'loader.js';
	s.onerror = function () { parent.postMessage({ rom: 'error' }, location.origin); };
	document.body.appendChild(s);
};
if (parent !== window) parent.postMessage({ rom: 'ready' }, location.origin);
</script>
</body>
</html>
""" % EMULATOR_DATA)


def build_about():
    main = """<main class="about">
	<section class="hero">
		<h1 class="display small">Made for fun<span>.</span></h1>
		<p class="hero-tag">About this site</p>
	</section>

	<div class="path">
		<section class="stop reveal">
			<span class="flag" aria-hidden="true">START</span>
			%s
			<div class="about-row">
				<div>
					<h2 class="h2">What this is</h2>
					<p>This site is a collection of open source games, gathered in one place purely for fun.
						Everything here is meant for casual, personal enjoyment on your own time &mdash; playing
						with friends, killing time at home, or just exploring what open source game developers
						have built and shared with the world.</p>
				</div>
				<div><div class="sticker"><b>%d games</b>Every open source game here keeps its original license.</div></div>
			</div>
		</section>

		<section class="stop reveal">
			%s
			<div class="about-row">
				<div>
					<h2 class="h2">Not for school</h2>
					<p>These games are <strong>not</strong> meant to be used in school. This site is not
						designed for, intended for, or endorsed for use during class, on school networks, or on
						school-managed devices. School time is for learning &mdash; play these at home.</p>
					<p class="small">Any use of this site inside a school is not intended and is solely the user's
						own choice and responsibility.</p>
				</div>
				<div><button class="pill" type="button" %s>%s Share with classmates</button></div>
			</div>
		</section>
	</div>

	<section class="credits-block">
		<h2 class="h2">Credits</h2>
		<p>Credit to <strong>EmulatorOS/gfile</strong> for the open source games featured on this
			site. This collection exists thanks to the open source community and the developers who
			make their work freely available.</p>
		<p>Every open source game here keeps its original license. The full list of games, authors,
			licenses and links to their source code is on the <a href="/credits.html">credits &amp; licenses</a> page.</p>
	</section>
	%s
</main>""" % (tiles(["About this site", "Open source", "Free to play", "On your own time"]), len(GAMES),
              tiles(["Not for school", "School time is for learning", "Play these at home"], flip=True),
              SHARE_SITE, icon("mail"), ad("footer", "banner"))
    write("about.html", page(head("About | %s" % SITE["name"], SITE["description"], "/about.html"),
                             "page-tools", shell("about", main, ())))


def rom_credits():
    if not ROMS:
        return ""
    rows = []
    for r in sorted(ROMS, key=lambda x: x["title"].lower()):
        src = '<a href="%s" target="_blank" rel="noopener">Source</a>' % e(r["source"]) if r.get("source") else ""
        rows.append('<tr><td><a href="/roms.html#play/%s">%s</a></td><td>%s</td><td>%s</td>'
                    '<td><a href="/%s">%s</a></td><td>%s</td></tr>'
                    % (e(r["slug"]), e(r["title"]), e(ROM_LABEL[r["system"]]), e(r.get("author", "")),
                       e(r["license_file"]), e(r.get("license", "License")), src))
    return """<section class="credits-block" id="homebrew">
		<h2 class="h2">Homebrew games on the ROM page</h2>
		<p>These were written for old consoles by their own authors and are shared here under each one&rsquo;s license.
			None of them is a commercial release.</p>
		<div class="table-scroll">
		<table class="credits">
			<thead><tr><th>Game</th><th>System</th><th>Author</th><th>License</th><th>Code</th></tr></thead>
			<tbody>
				%s
			</tbody>
		</table>
		</div>
	</section>""" % "\n\t\t\t\t".join(rows)


def build_credits():
    rows = []
    for g in sorted(GAMES, key=lambda x: x["title"].lower()):
        if not (g.get("license") or g.get("source")):
            continue
        src = '<a href="%s" target="_blank" rel="noopener">Source</a>' % e(g["source"]) if g.get("source") else ""
        rows.append('<tr><td><a href="/g/%s/">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>'
                    % (e(g["slug"]), e(g["title"]), e(g.get("author", "")), e(g.get("license", "")), src))
    main = """<main class="about wide">
	<section class="hero">
		<h1 class="display small">Credits<span> &amp; licenses</span></h1>
		<p class="hero-tag">%d open source games, each under its own license.</p>
	</section>
	<section class="credits-block" style="padding-top:0">
		<p>These games are open source. Each one is the work of its own authors and is shared here under its
			original license, with the license file kept in the game&rsquo;s folder. Thank you to everyone who made them.</p>
		<div class="table-scroll">
		<table class="credits">
			<thead><tr><th>Game</th><th>Author</th><th>License</th><th>Code</th></tr></thead>
			<tbody>
				%s
			</tbody>
		</table>
		</div>
	</section>
	%s
	%s
</main>""" % (len(rows), "\n\t\t\t".join(rows), rom_credits(), ad("footer", "banner"))
    write("credits.html", page(head("Credits & licenses | %s" % SITE["name"],
                                    "Authors, licenses and source code for the open source games on %s." % SITE["name"],
                                    "/credits.html"), "page-tools", shell("credits", main, ())))


def build_404():
    main = """<main class="about">
	<section class="hero">
		<h1 class="display small">Not here<span>.</span></h1>
		<p class="hero-tag">The game may have moved. Try searching for it.</p>
		<a class="pill" href="/">Browse all games</a>
	</section>
</main>"""
    write("404.html", page(head("Page not found | %s" % SITE["name"], "Page not found.", "/404.html", ads=False, index=False),
                           "page-tools", shell("", main, ())))


def build_legacy_player():
    """play.html?g=<id> was the player address in an earlier version of the site: send it to the game's own page."""
    ids = {g["legacy_id"]: g["slug"] for g in GAMES if g.get("legacy_id")}
    slugs = [g["slug"] for g in GAMES]
    body = ("<script>(function(){var a=%s,s=%s,g=new URLSearchParams(location.search).get('g')||'';"
            "g=a[g]||g;location.replace(s.indexOf(g)!==-1?'/g/'+g+'/':'/');})();</script>\n"
            '<noscript><p><a href="/">Browse all games</a></p></noscript>'
            % (json.dumps(ids, separators=(",", ":")), json.dumps(slugs, separators=(",", ":"))))
    write("play.html", page(head("Play | %s" % SITE["name"], SITE["description"], "/", ads=False, index=False),
                            "page-play", body))


# ---------------------------------------------------------------- site plumbing
def build_plumbing():
    urls = ["/", "/watch.html", "/roms.html", "/about.html", "/credits.html"] + ["/g/%s/" % g["slug"] for g in GAMES]
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s\n</urlset>\n'
          % "\n".join("  <url><loc>%s%s</loc></url>" % (BASE, u) for u in urls))
    write("robots.txt", "User-agent: *\nAllow: /\nDisallow: /games/\n\nSitemap: %s/sitemap.xml\n" % BASE)
    if ADS.get("client"):
        write("ads.txt", "google.com, %s, DIRECT, f08c47fec0942fa0\n" % ADS["client"].replace("ca-", ""))

    redirects = [{"source": "/tools.html", "destination": "/about.html", "permanent": True},
                 {"source": "/index.html", "destination": "/", "permanent": True}]
    seen = set()
    for g in GAMES:
        for old in g.get("old_paths", []):
            # an old game page -> its new page with the player around it
            sources = ["/" + old]
            folder, _, name = old.rpartition("/")
            if folder and name in ("index.html", "index.htm"):
                sources += ["/" + folder, "/" + folder + "/"]
            for s in sources:
                s = s.replace(" ", "%20")
                if s not in seen:
                    seen.add(s)
                    redirects.append({"source": s, "destination": "/g/%s/" % g["slug"], "permanent": False})
    for old, dest in DATA.get("retired", {}).items():
        # games that were taken down: send the old link (and anything under it) to the replacement or the home page
        for s in ["/" + old, "/" + old + "/:path*"]:
            if s not in seen:
                seen.add(s)
                redirects.append({"source": s.replace(" ", "%20"), "destination": dest, "permanent": False})
    for old_dir, new_dir in DATA.get("moved_folders", {}).items():
        # everything else that used to live in that folder (deep links to assets)
        redirects.append({"source": "/%s/:path*" % old_dir, "destination": "/%s/:path*" % new_dir, "permanent": False})
    config = {
        "redirects": redirects,
        "headers": [
            {"source": "/assets/thumbs/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=604800"}]},
            {"source": "/assets/(css|js|img)/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}]},
            {"source": "/games/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=86400"}]},
        ],
    }
    write("vercel.json", json.dumps(config, indent=2) + "\n")


def check():
    problems = 0
    slugs = set()
    for g in GAMES:
        if g["slug"] in slugs:
            print("  ! duplicate slug: %s" % g["slug"]); problems += 1
        slugs.add(g["slug"])
        for c in [g["category"]] + g.get("cats", []):
            if c not in CATS:
                print("  ! %s has unknown category %r" % (g["slug"], c)); problems += 1
    for c in DATA["categories"]:
        if c.get("icon") not in ICONS:
            print("  ! category %s has unknown icon %r" % (c["id"], c.get("icon"))); problems += 1
    for g in GAMES:
        entry = g["path"].split("?")[0].split("#")[0]
        if not g["path"].startswith("http") and not os.path.isfile(os.path.join(ROOT, entry)):
            print("  ! %s: game file not found at %s" % (g["slug"], g["path"])); problems += 1
    path = os.path.join(ROOT, "data", "roms.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            listed = json.load(f).get("roms", [])
        shown = [r["slug"] for r in ROMS]
        for r in listed:
            if r.get("slug") not in shown:
                print("  ! ROM %s left off the shelf: unknown system, or its file or license file is missing" % r.get("slug")); problems += 1
        if len(set(shown)) != len(shown):
            print("  ! duplicate ROM slug in data/roms.json"); problems += 1
    return problems


def main():
    if check():
        sys.exit("Fix the problems above in data/games.json, then run the build again.")
    normalise_thumbs()
    build_catalog()
    global VER
    VER = asset_version()
    # remove pages for games that are no longer in the catalogue
    gdir = os.path.join(ROOT, "g")
    keep = {g["slug"] for g in GAMES}
    if os.path.isdir(gdir):
        for name in os.listdir(gdir):
            if name not in keep and os.path.isdir(os.path.join(gdir, name)):
                shutil.rmtree(os.path.join(gdir, name))
    build_home()
    for g in GAMES:
        build_game(g)
    build_watch()
    build_roms()
    build_about()
    build_credits()
    build_404()
    build_legacy_player()
    build_plumbing()
    print("Built %d game pages + home, watch, about, credits." % len(GAMES))


if __name__ == "__main__":
    main()
