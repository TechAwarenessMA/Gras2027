# Gras2027

A collection of open source browser games, with a video page, a ROM player and a share button.
Live at <https://www.gras2027.com> (deployed by Vercel from the `master` branch).

## How the site is laid out

```
index.html, about.html, credits.html, watch.html, roms.html, rom-player.html, 404.html   generated pages, do not edit by hand
g/<slug>/index.html      generated page for each game (player, description, share, related games)
play.html                generated; sends old play.html?g=<id> links to the game's page
games/<slug>/            the game files themselves, one folder per game
assets/css, assets/js    the site's own styles and scripts
assets/js/games-data.js  generated copy of the catalogue for the browser (search, categories, sidebar)
assets/thumbs/<slug>.jpg one picture per game
data/games.json          the catalogue: every game, its categories, description and credits
data/site.json           site name, analytics IDs and ad slots
data/roms.json           the free homebrew games on the ROM page
roms/<system>/           those games' files and licenses
scripts/                 build, test and add-a-game tools (Python 3, nothing to install)
unlisted/                older folders that were never linked from the home page; kept, not shown
vercel.json, sitemap.xml, robots.txt, ads.txt   generated; vercel.json redirects every old game link to its new page
```

Everything a visitor sees is built from the files in `data/`.

The look is a board game: a cream path winds down a dark page and each category is a numbered stop on it,
with the categories repeated as stickers under the search box. The Menu button opens a drawer with Home,
Random Game, Watch, ROM player, Share, Favorites, Recently Played and every category.
Motion that the site works without lives in `assets/js/fx.js` and the "more motion and decoration" part of
`assets/css/site.css`: playing pieces around the logo, the tape of game names, the "you are here" token, cards that
lean toward the pointer, the dice roll before a random game, confetti and the loading die on a game page. All of
it is switched off for visitors whose device asks for reduced motion.
Categories and their icons are listed at the top of `data/games.json`; each game's `cats` says which rows it
appears in (`category` is its main one). "New" is automatic: a game is in it for 45 days after its `added` date.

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

AdSense Auto ads run on the home, game, about and credits pages. The video page and the ROM player have no ad
code on purpose: what plays there is not this site's own content, which is not something ads may run against.

Fixed placements are off until they have a slot ID. The quick way: in AdSense go to **Ads > By ad unit > Display ads**,
create one responsive unit, paste its `data-ad-slot` number into `"default"` in `data/site.json`, and rebuild.
Every placement below then switches on. Give a placement its own ID if you want to see its earnings separately.

| Slot | Where it appears |
| --- | --- |
| `home_top` | Home page, inside the first stop (Popular) |
| `home_infeed` | Home page, inside every fourth stop |
| `list_infeed` | Category, search and favorites grids, after the first 12 games |
| `play_top` | Game page, above the title |
| `play_below` | Game page, under the description |
| `footer` | Above the footer on home, game, about and credits pages |

Each one is labelled, loads only when it is about to scroll into view, keeps clear of the game itself and never
refreshes on a timer. `ads.txt` is generated from the publisher ID.

Two things earn more than any fixed unit and are switched on in the AdSense account, not in this code:
**Auto ads > Overlay formats** (anchor ads, side rails and vignettes, the full-screen ad between two pages) and
**Privacy & messaging** (the consent message, without which ads earn far less in Europe and some US states).

`"licensed_only": true` in `data/site.json` keeps all ad code off the pages of games that have no license listed.
Google does not allow ads next to content the site has no rights to, so this is the safer setting for the account.

Full-screen ads before a game (H5 Games Ads) are a separate AdSense product you apply for, and they are meant to be
called from inside a game you own, so they are not wired up here.

## ROM player

`/roms.html` does two things. It offers a shelf of free homebrew games, and it runs a ROM file the visitor opens
from their own device (NES, SNES, Game Boy, GBA, N64, DS, Genesis and more); a visitor's own file is never uploaded.
The emulator is EmulatorJS (GPL-3.0), loaded from `cdn.emulatorjs.org` inside `rom-player.html` when a game starts.
The list of systems is `ROM_SYSTEMS` in `scripts/build.py`.

The shelf is `data/roms.json`. Each game there needs three files, and the build leaves it off the page (and says
so) if the first two are not both present:

```
roms/<system>/<slug>.<ext>           the ROM, as published by its author
roms/<system>/<slug>.LICENSE.txt     the license text, with the source URL on the first line
assets/roms/<slug>.png               a screenshot (optional)
```

Only homebrew belongs here: games written for old consoles by their own authors, under a license that allows
sharing and commercial use. Never a commercial game, a ROM hack or a fan game built on someone else's characters.
Authors and licenses are listed on the credits page.

## Share and Watch

The Share button (top bar, menu, footer and every game page) opens the visitor's email with the link filled in, with
Gmail, Outlook and copy-link options. The Watch page plays a pasted YouTube, TikTok, Vimeo, Twitch,
Dailymotion, Instagram or Streamable link in that service's official embedded player.
