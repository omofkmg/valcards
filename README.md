# valcards

Fan-made VCT player cards, live at https://valcards.app. Ratings come from vlr.gg match stats. Not affiliated with Riot Games.

## What is where

| Path | What it is |
| --- | --- |
| `index.html`, `details.json`, `pool.json` | Built files, never edited by hand. The page with every card face in it; the stats behind the cards (loaded after the page); the card list the accounts server draws packs from |
| `privacy.html`, `terms.html`, `404.html` | Built files too, from `site/src/pages/` |
| `site/src/` | The page's source: `page.html` (markup), `css/`, `js/`, `pages/` (the three small pages), `make.py` |
| `site/template.html` | The source joined and minified by `make.py`, with gaps for the data |
| `site/build.py` | Puts the data into the template and writes the built files. Needs Python only |
| `site/flags.json`, `flags/` | Country flags: one picture with the flags in use, single files for the rest |
| `photos/`, `photos/manifest.json`, `photos/s/` | Card photos, which card uses which, and 400 px copies for the lists |
| `logos/` | Team logos and their list |
| `og.jpg` | The picture a link to the site shows. `site/src/og.py` draws it from the page's own cards |
| `pipeline/` | Scrapes vlr.gg and rates every card. `nightly.py` runs all of it |
| `worker/` | Accounts, packs and trading (Cloudflare Worker with D1) |
| `site/src/tests/` | Browser checks (Playwright) against a local copy of the page and the Worker |
| `fonts/` | Big Shoulders Display, Sofia Sans and Sofia Sans Condensed (SIL Open Font License, see `fonts/OFL.txt`) |

## How to change things

**The page:** edit `site/src/`, then

    python3 site/src/make.py      # needs esbuild (ESBUILD=/path/to/esbuild); without it the page works but is bigger
    python3 site/build.py

After a change to the card looks, draw `og.jpg` again with `site/src/og.py` (the command is at the top of the file) and raise the `?v=` behind it in `page.html`, or chats keep showing the old picture.

**A photo:** put it in `photos/`, point the card's id at it in `photos/manifest.json`, then

    python3 site/thumbs.py        # makes the small copies (needs Pillow)
    python3 site/build.py

Event shots (file names with `icon-`, `event-`, `-mvp`, `-champions` or `-masters`) fill the card. If a face is cut off, give the photo a line in `SHOT_Y` in `site/src/js/02-photos.js`.

**The copy on claude.ai** may hold 512 files, so it goes without the small photos: `VALCARDS_SMALL=0 VALCARDS_OUT=/somewhere/index.html python3 site/build.py`, then publish that folder's `index.html` and `details.json` there, and any new photo.

**Ratings:** nothing by hand. GitHub Actions runs `pipeline/nightly.py` every day at 09:41 UTC and commits what changed. The formula lives in `pipeline/stats3.py` (this season) and `pipeline/past.py` (earlier ones). Before changing it, run `python3 pipeline/bench.py`: it rates players from the maps before an event and checks the ratings on the event.

## One look

Colors, text sizes and shapes are set once, at the top of `site/src/css/01-tokens.css`. `make.py` stops on a text size, a text color or a rounded corner that is not on the list. The cards have palettes of their own in `02-cards.css`. Motion goes by `html[data-motion]` (the Animations button in the footer), not by the media query. `make.py` also puts every `:hover` rule behind `@media (hover:hover)`, so a button does not keep its hover look after a tap on a phone.
