# Gras2027

A collection of open source browser games, with a video page and a share button.
Live at <https://www.gras2027.com> (deployed by Vercel from the `master` branch).

## How the site is laid out

```
index.html, about.html, credits.html, watch.html, 404.html   generated pages, do not edit by hand
g/<slug>/index.html      generated page for each game (player, description, share, related games)
games/<slug>/            the game files themselves, one folder per game
assets/css, assets/js    the site's own styles and scripts
assets/thumbs/<slug>.jpg one picture per game
data/games.json          the catalogue: every game, its category, description and credits
data/site.json           site name, analytics IDs and ad slots
scripts/                 build, test and add-a-game tools (Python 3, nothing to install)
unlisted/                older folders that were never linked from the home page; kept, not shown
vercel.json, sitemap.xml, robots.txt, ads.txt   generated; vercel.json redirects every old game link to its new page
```

Everything a visitor sees is built from the two files in `data/`.

## Everyday jobs

**Rebuild the pages** after changing anything in `data/`:

```bash
python3 scripts/build.py
```

**Preview locally**, then open <http://localhost:8000>:

```bash
python3 -m http.server 8000
```

**Check that games still load** (opens each one in headless Chrome, reports `ok`, `suspect` or `broken`,
and saves a screenshot to `test-results/shots/`):

```bash
python3 scripts/test_games.py
```

Add slugs to test only some games, for example `python3 scripts/test_games.py hextris 2048`.

**Add an open source game from GitHub:**

```bash
python3 scripts/add_game.py OWNER/REPO --title "Game Name" --category puzzle --license MIT --author "Who made it"
```

Use `--branch gh-pages` or `--dir dist` when the playable files are not at the top of the default branch.
Then test it, copy `test-results/shots/<slug>.jpg` to `assets/thumbs/<slug>.jpg` (or use your own picture),
fill in the description in `data/games.json`, and rebuild. Only add games whose license allows it, and keep
the license file that comes with them.

**Remove a game:** delete its entry from `data/games.json`, delete `games/<slug>/`, rebuild.

## Ads

AdSense Auto ads run on the home, game, about and credits pages. The video page has no ad code on purpose:
it only shows other people's embedded videos, which is not content ads are allowed to run against.

Fixed placements are off until you give them a slot ID. In AdSense go to **Ads > By ad unit > Display ads**,
create a unit, and paste its `data-ad-slot` number into `data/site.json`:

| Slot | Where it appears |
| --- | --- |
| `home_top` | Home page, under the Top picks row |
| `home_infeed` | Home page, inside the game grid after the 12th and 42nd game |
| `play_below` | Game page, under the description (well clear of the game itself) |
| `play_side` | Game page, right-hand column on wide screens |
| `footer` | Above the footer on home and game pages |

Each one loads only when it is about to scroll into view. `ads.txt` is generated from the publisher ID.

## Share and Watch

The Share button (nav, footer and every game page) opens the visitor's email with the link filled in, with
Gmail, Outlook and copy-link options. The Watch page plays a pasted YouTube, TikTok, Vimeo, Twitch,
Dailymotion, Instagram or Streamable link in that service's official embedded player.
