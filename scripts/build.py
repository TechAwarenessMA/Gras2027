#!/usr/bin/env python3
"""Build the site's pages from data/games.json and data/site.json.

    python3 scripts/build.py

Writes index.html, about.html, credits.html, watch.html, 404.html, one page per
game under g/<slug>/, plus sitemap.xml, robots.txt, ads.txt and vercel.json.
Needs nothing but Python 3. Run it after editing anything in data/.
"""
import hashlib
import html
import json
import os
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


def asset_version():
    h = hashlib.md5()
    for rel in ("assets/css/site.css", "assets/js/site.js", "assets/js/home.js",
                "assets/js/play.js", "assets/js/watch.js", "assets/js/ads.js"):
        with open(os.path.join(ROOT, rel), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:8]


VER = asset_version()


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


# -------------------------------------------------------------------- snippets
def ad(name, kind, extra=""):
    slot = SLOTS.get(name)
    if not (slot and ADS.get("client")):
        return ""
    layout = ""
    if name == "home_infeed" and SLOTS.get("home_infeed_layout_key"):
        layout = ' data-ad-layout-key="%s"' % e(SLOTS["home_infeed_layout_key"])
    return ('<div class="ad ad-%s%s" data-ad-client="%s" data-ad-slot="%s"%s></div>'
            % (kind, extra, e(ADS["client"]), e(slot), layout))


def head(title, description, path, ads=True, image=None, extra=""):
    canonical = BASE + path
    image = BASE + (image or "/assets/img/share.jpg")
    tags = [
        '<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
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
        '<meta name="theme-color" content="#0f222b">',
        '<link rel="icon" type="image/png" href="/assets/img/icon.png">',
        '<link rel="apple-touch-icon" href="/assets/img/icon.png">',
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;600;700&display=swap">',
        '<link rel="stylesheet" href="/assets/css/site.css?v=%s">' % VER,
    ]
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


ICON_WATCH = ('<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="currentColor" stroke="none" d="M8 9h32a4 4 0 0 1 4 4v19a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V13a4 4 0 0 1 4-4Zm12 7.2v12.6a1 1 0 0 0 1.5.86l10.8-6.3a1 1 0 0 0 0-1.72l-10.8-6.3a1 1 0 0 0-1.5.86ZM16 40h16a1.5 1.5 0 0 1 0 3H16a1.5 1.5 0 0 1 0-3Z"/></svg>')
ICON_SHARE = ('<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="currentColor" stroke="none" d="M7 10h34a4 4 0 0 1 4 4v20a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V14a4 4 0 0 1 4-4Zm1.6 4 13.5 10.3a3.1 3.1 0 0 0 3.8 0L39.4 14H8.6ZM7 16.9V34h34V16.9L28.3 26.6a7.1 7.1 0 0 1-8.6 0L7 16.9Z"/></svg>')


def nav(active):
    def item(key, href, label, inner):
        cls = ' class="active"' if key == active else ""
        cur = ' aria-current="page"' if key == active else ""
        return '\t\t\t<li%s><a href="%s"%s>%s<span>%s</span></a></li>' % (cls, href, cur, inner, label)
    items = [
        item("games", "/", "Games", '<img src="/assets/img/game_logo.png" class="nav-games" alt="" width="46" height="46">'),
        item("watch", "/watch.html", "Watch", ICON_WATCH),
        item("about", "/about.html", "About", '<img src="/assets/img/tools.png" class="nav-tools" alt="" width="44" height="44">'),
        '\t\t\t<li><button type="button" data-open-share data-share-url="%s/" data-share-title="%s" '
        'data-share-what="Send %s to your classmates by email, or copy the link.">%s<span>Share</span></button></li>'
        % (e(BASE), e(SITE["name"] + " — " + SITE["tagline"]), e(SITE["name"]), ICON_SHARE),
    ]
    return ('<header class="site-head">\n\t<nav class="nav" aria-label="Main">\n\t\t<ul>\n%s\n\t\t</ul>\n\t</nav>\n</header>'
            % "\n".join(items))


def footer():
    return """<footer class="disclaimer">
	<p>%s</p>
	<nav aria-label="Footer">
		<a href="/">Games</a>
		<a href="/watch.html">Watch</a>
		<a href="/about.html">About</a>
		<a href="/credits.html">Credits &amp; licenses</a>
		<a href="#" data-open-share data-share-url="%s/">Share with classmates</a>
	</nav>
</footer>""" % (e(SITE["disclaimer"]), e(BASE))


def scripts(*names):
    return "\n".join('<script src="/assets/js/%s.js?v=%s" defer></script>' % (n, VER) for n in names)


def page(head_html, body_class, body):
    return "<!DOCTYPE html>\n<html lang=\"en\">\n\n%s\n\n<body class=\"%s\">\n\n%s\n\n</body>\n\n</html>\n" % (
        head_html, body_class, body)


def is_new(g):
    try:
        return date.fromisoformat(g.get("added", "")) >= TODAY - timedelta(days=45)
    except ValueError:
        return False


def card(g, eager=False):
    cat = CATS[g["category"]]
    tag = '<span class="card-tag card-new">New</span>' if is_new(g) else '<span class="card-tag">%s</span>' % e(cat["label"])
    return ('<a class="card" href="/g/%s/" data-slug="%s" data-title="%s" data-cat="%s" data-tags="%s">'
            '<img class="card-art" src="/assets/thumbs/%s.jpg" alt="" width="480" height="330" %s>'
            '<span class="card-body"><span class="card-title">%s</span>%s</span></a>'
            % (e(g["slug"]), e(g["slug"]), e(g["title"]), e(g["category"]), e(" ".join(g.get("tags", []))),
               e(g["slug"]), 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"',
               e(g["title"]), tag))


# ------------------------------------------------------------------------ home
def build_home():
    counts = {}
    for g in GAMES:
        counts[g["category"]] = counts.get(g["category"], 0) + 1
    chips = ['<button class="chip" type="button" data-cat="favorites" data-label="Your favorites" aria-pressed="false">&hearts; Favorites</button>']
    for c in DATA["categories"]:
        if counts.get(c["id"]):
            chips.append('<button class="chip" type="button" data-cat="%s" data-label="%s games" aria-pressed="false">%s<span>%d</span></button>'
                         % (e(c["id"]), e(c["label"]), e(c["label"]), counts[c["id"]]))

    featured = [g for g in GAMES if g.get("featured")][:14]
    fresh = [g for g in GAMES if is_new(g)]
    fresh = sorted(fresh, key=lambda g: (g.get("added", ""), bool(g.get("featured"))), reverse=True)[:14]

    cards = []
    for i, g in enumerate(GAMES):
        cards.append(card(g, eager=i < 6))
        if i in (11, 41):
            unit = ad("home_infeed", "infeed")
            if unit:
                cards.append(unit)

    rails = ['<section class="rail wrap" id="recent" data-rail data-empty="1" hidden>\n\t<div class="rail-head"><h2>Jump back in</h2><p>Games you played on this device</p></div>\n\t<div class="grid is-row"></div>\n</section>']
    if featured:
        rails.append('<section class="rail wrap" data-rail>\n\t<div class="rail-head"><h2>Top picks</h2></div>\n\t<div class="grid is-row">\n\t\t%s\n\t</div>\n</section>'
                     % "\n\t\t".join(card(g, eager=i < 5) for i, g in enumerate(featured)))
    if fresh:
        rails.append('<section class="rail wrap" data-rail>\n\t<div class="rail-head"><h2>Just added</h2></div>\n\t<div class="grid is-row">\n\t\t%s\n\t</div>\n</section>'
                     % "\n\t\t".join(card(g) for g in fresh))

    body = """%s

<main>
	<section class="hero wrap">
		<h1>%s</h1>
		<p>%d free games that run right in your browser. No downloads, no sign-up.</p>
		<div class="search">
			<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
			<label class="sr-only" for="search">Search games</label>
			<input id="search" type="search" placeholder="Search %d games" autocomplete="off" spellcheck="false">
			<kbd>/</kbd>
		</div>
		<div class="chips" role="group" aria-label="Categories">
			<button class="chip" type="button" id="surprise">&#127922; Surprise me</button>
			%s
		</div>
	</section>

%s

	%s

	<section class="rail wrap" id="all">
		<div class="rail-head"><h2 id="all-title">All games</h2><p id="all-count">%d games</p></div>
		<div class="grid" id="all-games">
			%s
			<p class="empty" id="all-empty" hidden>No games match that. Try a different word or category.</p>
		</div>
	</section>

	%s
</main>

%s

%s""" % (nav("games"), e(SITE["tagline"]), len(GAMES), len(GAMES), "\n\t\t\t".join(chips),
         "\n\n".join(rails), ad("home_top", "banner", " wrap"), len(GAMES), "\n\t\t\t".join(cards),
         ad("footer", "banner", " wrap"), footer(), scripts("site", "home", "ads"))

    ld = json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": BASE + "/",
                     "potentialAction": {"@type": "SearchAction", "target": BASE + "/?q={search_term_string}",
                                         "query-input": "required name=search_term_string"}})
    write("index.html", page(
        head("%s — %s" % (SITE["name"], SITE["tagline"]), SITE["description"], "/",
             extra='<script type="application/ld+json">%s</script>' % ld),
        "page-games", body))


# ------------------------------------------------------------------ game pages
def related(g, n=12):
    same = [x for x in GAMES if x["category"] == g["category"] and x["slug"] != g["slug"]]
    if same:
        k = int(hashlib.md5(g["slug"].encode()).hexdigest(), 16) % len(same)
        same = same[k:] + same[:k]
    picks = same[:n]
    if len(picks) < n:
        seen = {x["slug"] for x in picks} | {g["slug"]}
        picks += [x for x in GAMES if x.get("featured") and x["slug"] not in seen][:n - len(picks)]
    return picks


def build_game(g):
    cat = CATS[g["category"]]
    url = "/g/%s/" % g["slug"]
    external = g["path"].startswith("http")
    src = g["path"] if external else "/" + g["path"]
    thumb = "/assets/thumbs/%s.jpg" % g["slug"]
    desc = g.get("description") or "Play %s free in your browser." % g["title"]

    credit = []
    if g.get("author"):
        credit.append("Made by %s." % e(g["author"]))
    if g.get("license"):
        credit.append("Open source under the %s license." % e(g["license"]))
    if g.get("source"):
        credit.append('<a href="%s" rel="noopener" target="_blank">Source code</a>.' % e(g["source"]))
    credit.append('<a href="%s" target="_blank" rel="noopener">Open the game in its own tab</a> if it does not fit.' % e(src))

    info = '<h2>About %s</h2>\n\t\t\t\t<p>%s</p>' % (e(g["title"]), e(desc))
    if g.get("controls"):
        info += '\n\t\t\t\t<h2>How to play</h2>\n\t\t\t\t<p>%s</p>' % e(g["controls"])

    side = ad("play_side", "side")
    more = related(g)
    aspect = ' style="aspect-ratio:%s"' % e(g["aspect"]) if g.get("aspect") else ""

    body = """%s

<main class="play wrap">
	<p class="crumbs"><a href="/">Games</a> &rsaquo; <a href="/?c=%s">%s</a></p>
	<div class="play-head">
		<h1>%s</h1>
		<div class="play-actions">
			<button class="btn" type="button" id="fullscreen"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>Fullscreen</button>
			<button class="btn" type="button" id="favorite" aria-pressed="false"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10Z"/></svg><span>Save</span></button>
			<button class="btn primary" type="button" data-open-share data-share-id="%s" data-share-url="%s" data-share-title="%s" data-share-what="Send %s to your classmates by email, or copy the link."><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>Share</button>
		</div>
	</div>

	<div class="stage" id="stage" data-slug="%s" data-title="%s" data-cat="%s" data-src="%s"%s>
		<button class="stage-cover" id="cover" type="button" style="background-image:url('%s')" aria-label="Play %s">
			<span class="play-btn"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4.5v15a1 1 0 0 0 1.5.86l12.5-7.5a1 1 0 0 0 0-1.72L8.5 3.64A1 1 0 0 0 7 4.5Z"/></svg></span>
			<strong>Play %s</strong>
		</button>
	</div>

	<div class="play-cols%s">
		<div>
			<section class="panel">
				%s
				<p class="meta">%s</p>
			</section>
			%s
		</div>
		%s
	</div>

	<section class="rail">
		<div class="rail-head"><h2>More %s games</h2><a href="/?c=%s">See all</a></div>
		<div class="grid">
			%s
		</div>
	</section>

	%s
</main>

%s

%s""" % (nav("games"), e(cat["id"]), e(cat["label"]), e(g["title"]),
         e(g["slug"]), e(BASE + url), e(g["title"]), e(g["title"]),
         e(g["slug"]), e(g["title"]), e(cat["id"]), e(src), aspect, e(thumb), e(g["title"]), e(g["title"]),
         " has-side" if side else "", info, " ".join(credit), ad("play_below", "box"), side,
         e(cat["label"].lower()), e(cat["id"]), "\n\t\t\t".join(card(x) for x in more),
         ad("footer", "banner"), footer(), scripts("site", "play", "ads"))

    ld = json.dumps({"@context": "https://schema.org", "@type": "VideoGame", "name": g["title"], "description": desc,
                     "url": BASE + url, "image": BASE + thumb, "genre": cat["label"], "gamePlatform": "Web browser",
                     "applicationCategory": "Game", "operatingSystem": "Any",
                     "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}})
    write("g/%s/index.html" % g["slug"], page(
        head("%s — play free online | %s" % (g["title"], SITE["name"]), desc, url, image=thumb,
             extra='<script type="application/ld+json">%s</script>' % ld),
        "page-games", body))


# ----------------------------------------------------------------- other pages
def build_watch():
    body = """%s

<main>
	<section class="hero wrap">
		<h1>Watch</h1>
		<p>Paste a video link and it plays right here.</p>
		<form class="watch-form" id="watch-form">
			<div class="search">
				<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>
				<label class="sr-only" for="watch-url">Video link</label>
				<input id="watch-url" type="text" inputmode="url" placeholder="Paste a YouTube or TikTok link" autocomplete="off" spellcheck="false" autofocus>
			</div>
			<button class="btn primary" type="submit">Play</button>
		</form>
		<p class="watch-note" id="watch-note" role="status"></p>
		<div class="services" aria-label="Works with">
			<span>YouTube</span><span>YouTube Shorts</span><span>TikTok</span><span>Vimeo</span><span>Twitch</span><span>Dailymotion</span><span>Instagram</span><span>Streamable</span>
		</div>
	</section>

	<section class="player wrap" id="player" hidden>
		<div class="stage" id="watch-stage"></div>
		<div class="player-bar">
			<p id="watch-caption"></p>
			<div class="play-actions">
				<a class="btn" id="watch-open" target="_blank" rel="noopener"><span>Open original</span></a>
				<button class="btn primary" type="button" id="watch-share"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>Share</button>
			</div>
		</div>
	</section>

	<section class="rail wrap" id="watch-history" hidden>
		<div class="rail-head"><h2>Recently watched</h2><a href="#" id="watch-clear" role="button">Clear</a></div>
		<div class="history"></div>
	</section>

	<section class="about">
		<p>Videos play in each service&rsquo;s own official player, straight from that service &mdash; the same way an embedded
			video works on any website. Nothing is downloaded or re-hosted here, and your recently watched list stays in this browser.</p>
	</section>
</main>

%s

%s""" % (nav("watch"), footer(), scripts("site", "watch"))
    # No ad code on this page: it has no content of our own, only other people's embedded videos.
    write("watch.html", page(
        head("Watch YouTube, TikTok and more | %s" % SITE["name"],
             "Paste a YouTube, TikTok, Vimeo or Twitch link and watch it in one place.", "/watch.html", ads=False),
        "page-games", body))


def build_about():
    body = """%s

<main class="about">
	<h1>About This Site</h1>

	<p>This site is a collection of open source games, gathered in one place purely for fun.
		Everything here is meant for casual, personal enjoyment on your own time &mdash; playing
		with friends, killing time at home, or just exploring what open source game developers
		have built and shared with the world.</p>

	<p>These games are <strong>not</strong> meant to be used in school. This site is not
		designed for, intended for, or endorsed for use during class, on school networks, or on
		school-managed devices. School time is for learning &mdash; play these at home. Any use
		of this site inside a school is not intended and is solely the user's own choice and
		responsibility.</p>

	<h2>Credits</h2>

	<p>Credit to <strong>EmulatorOS/gfile</strong> for the open source games featured on this
		site. This collection exists thanks to the open source community and the developers who
		make their work freely available.</p>

	<p>Every open source game here keeps its original license. The full list of games, authors,
		licenses and links to their source code is on the <a href="/credits.html">credits &amp; licenses</a> page.</p>

	<p style="text-align:center;margin-top:40px"><button class="btn primary" type="button" data-open-share data-share-url="%s/">Share this site with your classmates</button></p>
</main>

%s

%s""" % (nav("about"), e(BASE), footer(), scripts("site"))
    write("about.html", page(head("About | %s" % SITE["name"], SITE["description"], "/about.html"), "page-about", body))


def build_credits():
    rows = []
    for g in sorted(GAMES, key=lambda x: x["title"].lower()):
        if not (g.get("license") or g.get("source")):
            continue
        src = '<a href="%s" target="_blank" rel="noopener">Source</a>' % e(g["source"]) if g.get("source") else ""
        rows.append('<tr><td><a href="/g/%s/">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>'
                    % (e(g["slug"]), e(g["title"]), e(g.get("author", "")), e(g.get("license", "")), src))
    body = """%s

<main class="about" style="max-width:980px">
	<h1>Credits &amp; licenses</h1>
	<p>These games are open source. Each one is the work of its own authors and is shared here under its
		original license, with the license file kept in the game&rsquo;s folder. Thank you to everyone who made them.</p>
	<div style="overflow-x:auto">
	<table class="credits">
		<thead><tr><th>Game</th><th>Author</th><th>License</th><th>Code</th></tr></thead>
		<tbody>
			%s
		</tbody>
	</table>
	</div>
</main>

%s

%s""" % (nav("about"), "\n\t\t\t".join(rows), footer(), scripts("site"))
    write("credits.html", page(head("Credits & licenses | %s" % SITE["name"],
                                    "Authors, licenses and source code for the open source games on %s." % SITE["name"],
                                    "/credits.html"), "page-games", body))


def build_404():
    body = """%s

<main class="about" style="text-align:center">
	<h1>That page is not here</h1>
	<p>The game may have moved. Try searching for it.</p>
	<p><a class="btn primary" href="/">Browse all games</a></p>
</main>

%s

%s""" % (nav(""), footer(), scripts("site"))
    write("404.html", page(head("Page not found | %s" % SITE["name"], "Page not found.", "/404.html", ads=False),
                           "page-games", body))


# ---------------------------------------------------------------- site plumbing
def build_plumbing():
    urls = ["/", "/watch.html", "/about.html", "/credits.html"] + ["/g/%s/" % g["slug"] for g in GAMES]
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
        if g["category"] not in CATS:
            print("  ! %s has unknown category %r" % (g["slug"], g["category"])); problems += 1
        entry = g["path"].split("?")[0].split("#")[0]
        if not g["path"].startswith("http") and not os.path.isfile(os.path.join(ROOT, entry)):
            print("  ! %s: game file not found at %s" % (g["slug"], g["path"])); problems += 1
    return problems


def main():
    if check():
        sys.exit("Fix the problems above in data/games.json, then run the build again.")
    normalise_thumbs()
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
    build_about()
    build_credits()
    build_404()
    build_plumbing()
    print("Built %d game pages + home, watch, about, credits." % len(GAMES))


if __name__ == "__main__":
    main()
