# valcards

Fan-made VCT player cards, live at https://valcards.app. Ratings come from vlr.gg match stats. Not affiliated with Riot Games.

- `index.html`, `pool.json`: built files, not edited by hand.
- `pipeline/nightly.py`: scrapes vlr.gg, rates every card and rebuilds the page. GitHub Actions runs it every day.
- `site/build.py`: puts `pipeline/live.json` into `site/template.html` and writes `index.html`.
- `site/src/`: the parts the template is made of. `python3 site/src/patch_live.py` writes `site/src/template.html`; copy that over `site/template.html`, then run `site/build.py`.
- `site/src/tests/`: browser checks (Playwright) against a local copy of the page and the Worker.
- `worker/`: accounts, packs and trading (Cloudflare Worker with D1).
- `fonts/`: Big Shoulders Display, Sofia Sans and Sofia Sans Condensed (SIL Open Font License, see `fonts/OFL.txt`).
