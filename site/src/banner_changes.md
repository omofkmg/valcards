# valcards.app: type banner on special cards

Every PRIME, MVP, CHAMP, WINNER and ICON card gets a tab on its top edge reading its type. Season, coach, unrated and blind daily-pick cards get none.

Each change below is one exact string replacement against `site_index.html`. Every "Before" occurs exactly once in the original, and no two changes touch the same text, so they can be applied in any order. `index.html` in this folder is the original with exactly these 9 replacements applied.

## How it works

- Markup: `faceHTML` now returns the face followed by `<div class="cban cban-KIND" aria-hidden="true"><b>WORD</b></div>`. KIND is the card's `kind` (prime, mvp, champions, masters, icon); WORD comes from `TIER_NAME`.
- The banner is a child of `.card` and a sibling of `.face`, so the face's clip-path does not cut it. It comes after the face, so `card.firstElementChild` is still the face.
- The PRIME switch re-renders the card with `faceHTML`, so the banner appears and disappears with the switch.
- Shape: the tab's left edge continues the card's shoulder chamfer upward, and its base tucks 1.2cqw under the face, so there is no seam. Height is 8.6% of the card width, never under 13px; the word is 6.4% of the card width, never under 9.5px.
- Colours come from the existing designs: PRIME uses the mint of the PRIME switch, MVP the crimson frame, CHAMP the champions gold, WINNER the masters purple, ICON the ivory plate with the gold rim.
- Room: a card with a banner takes a top margin equal to the banner, and grids align rows on the card bottoms. Pages with no banner card lay out exactly as before.
- My Team: one banner on the pitch lowers all six slots by the same amount, so they stay level.
- Dialog: the opened card is about 5% smaller when it has a banner, so card plus banner fit the same stage height.
- Pack opening: the reveal already has room. The summary grid counts the banner when it sizes the cards (JS 7 and CSS 2).

## Not changed

- The ribbons inside the card faces are untouched. "PRIME · 2025 · TL" and "MVP · Masters Santiago" now repeat the banner's word; dropping that prefix is optional and would need a change to `label` use in the ribbon only.
- The hero only ever shows season cards, so no banner appears there. The My Team picker is a text list, not cards.

## Known behaviour

- In Rankings, a card switched to PRIME has its "#n / OVR" line one banner height higher than its neighbours in the same row.
- New class names all start with `cban` (`tb-` was already taken by the team builder).

## 1. CSS 1: banner styles (new block)

New rules, inserted right after the `.plate` rule in the card section.

Before (exact, occurs once in the original):

```
.plate{position:absolute;inset:1cqw;clip-path:var(--shape);background:var(--plate);color:var(--c-ink);overflow:hidden}
```

After:

```
.plate{position:absolute;inset:1cqw;clip-path:var(--shape);background:var(--plate);color:var(--c-ink);overflow:hidden}

/* ---------- special-card banner: a tab on the card's top edge (PRIME / MVP / CHAMP / WINNER / ICON) ----------
   Lives outside .face (which is clipped), under it in paint order, and continues the card's shoulder chamfer. */
.card:has(> .cban){isolation:isolate}
.cban{--bh:max(8.6cqw,13px);position:absolute;z-index:-1;left:0;right:0;bottom:100%;height:var(--bh);pointer-events:none;
  transform-origin:50% calc(100% + 76cqw);transition:transform .18s ease-out}
.card.is-tilting > .cban{transform:var(--tilt,none)}
.cban b{position:absolute;left:13cqw;top:0;height:calc(var(--bh) + 1.2cqw);min-width:54cqw;box-sizing:border-box;
  padding:.7cqw 4.4cqw 1.2cqw calc(var(--bh) * 1.14 + 4.4cqw);display:flex;align-items:center;justify-content:center;
  font-family:var(--cond);font-weight:800;font-size:max(6.4cqw,9.5px);line-height:1;letter-spacing:.2em;text-indent:.2em;text-transform:uppercase;white-space:nowrap;
  background:var(--bn-rim);color:var(--bn-ink);
  clip-path:polygon(calc(var(--bh) * 1.14) 0,calc(100% - 3.2cqw) 0,100% 3.2cqw,100% 100%,0 100%,0 var(--bh))}
.cban b::before{content:"";position:absolute;inset:0;z-index:-1;background:var(--bn-fill);
  clip-path:polygon(calc(var(--bh) * 1.14 + .2cqw) .8cqw,calc(100% - 3.5cqw) .8cqw,calc(100% - .8cqw) 3.5cqw,calc(100% - .8cqw) 100%,1.1cqw 100%,1.1cqw var(--bh))}
.cban-prime{--bn-rim:linear-gradient(100deg,#eafff6,#3fd99a 30%,#ffffff 52%,#1e9e6a 78%,#bff5dc);
  --bn-fill:linear-gradient(100deg,#bff5dc,#3fd99a 34%,#eafff6 50%,#5fe3ad 64%,#1e9e6a);--bn-ink:#062016}
.cban-mvp{--bn-rim:linear-gradient(100deg,#ff4655,#ece8e1 30%,#ff4655 55%,#6d0d1c 78%,#ece8e1);
  --bn-fill:linear-gradient(100deg,#ff4655,#d62f40 52%,#8e1326);--bn-ink:#fff}
.cban-champions{--bn-rim:linear-gradient(100deg,#f6e3a1,#a87a22 34%,#fff1b8 52%,#7d5812 76%,#f0d584);
  --bn-fill:linear-gradient(100deg,#e2bd5c,#f6e3a1 42%,#e2bd5c 62%,#b88d32);--bn-ink:#060606}
.cban-masters{--bn-rim:linear-gradient(100deg,#c4b4ff,#5b3fd6 34%,#e6deff 52%,#3a2596 76%,#a48cff);
  --bn-fill:linear-gradient(100deg,#7a5cf0,#5b3fd6 48%,#3a2596);--bn-ink:#f4f0ff}
.cban-icon{--bn-rim:linear-gradient(100deg,#c9a04a,#f1dc9c 30%,#a67c22 55%,#ecd592 78%,#9a7220);
  --bn-fill:linear-gradient(100deg,#fffdf3,#f7ecc9 46%,#fffdf3 62%,#ead9ab);--bn-ink:#2a1d08}
/* gray with the card */
.card.is-dropped > .cban{filter:grayscale(.75) brightness(.72)}
.card.is-dropped:hover > .cban,.mf .card.is-dropped > .cban{filter:grayscale(.4)}
.card.unowned > .cban{filter:grayscale(1) brightness(.6) contrast(.92)}
.card.unowned:hover > .cban{filter:grayscale(.55) brightness(.8)}
/* room: a card with a banner reserves the banner's height above itself; rows line up on the card bottoms */
.card:has(> .cban){margin-top:max(8.6%,13px)}
.grid,.pkd-grid{align-items:end}
.cl-c:has(.cban)[data-n]::after{top:calc(5.35% - 8px)}
/* My Team: one banner on the pitch lowers every slot the same, so the six stay level */
.slot .card:has(> .cban){margin-top:0}
.form:has(.cban) .s-lab{margin-bottom:calc(6px + max(8.6%,13px))}
/* dialog: the opened card shrinks a little so card + banner still fit the stage height */
.mf .card:has(> .cban){width:min(100%,calc(var(--H) / 1.606));margin-top:calc(min(100%,var(--H) / 1.606) * .086)}
/* pack opening: the card fills a fixed slot there, the stage and the summary grid leave the room instead */
.pfx-front .card:has(> .cban){margin-top:0}
@media (prefers-reduced-motion:reduce){.cban{transition:none}}
```

## 2. JS 1: banner markup helper

New helper just above `faceHTML`. `SPECIAL` already lists exactly the five banner kinds (mvp, champions, masters, icon, prime) and `TIER_NAME` already holds their words (MVP, CHAMP, WINNER, ICON, PRIME), so the type is read from the card's `kind`. Blind pick cards (`tier: "pick"`) get none, so the daily pick does not give the card away.

Before (exact, occurs once in the original):

```
function faceHTML(c, interactive){
```

After:

```
const banHTML = c => SPECIAL[c.kind] != null && c.tier !== "pick" ? `<div class="cban cban-${esc(c.kind)}" aria-hidden="true"><b>${esc(TIER_NAME[c.kind])}</b></div>` : "";
function faceHTML(c, interactive){
```

## 3. JS 2: faceHTML emits the banner after the face

The banner is a sibling of `.face` (so the face's clip-path cannot cut it) and comes after it, so `card.firstElementChild` is still the face. Because the PRIME switch re-renders with `art.innerHTML = faceHTML(next, true)`, the banner follows the switch with no other change, and `cardHTML`, `staticCard`, the dialog and the hero all get it from the same place. Coach and unrated faces return earlier in `faceHTML`, so they never get one.

Before (exact, occurs once in the original):

```
  </div></div>`;
}
const cardHTML = c =>
```

After:

```
  </div></div>${banHTML(c)}`;
}
const cardHTML = c =>
```

## 4. JS 3: hover tilt carries the banner

The tilt sets an inline transform on the face only. Publish the same transform as `--tilt` so the CSS rule `.card.is-tilting > .cban` tilts the banner around the same point.

Before (exact, occurs once in the original):

```
    card.style.setProperty("--sx", (x * 100).toFixed(1) + "%"); card.style.setProperty("--sy", (y * 100).toFixed(1) + "%");
```

After:

```
    card.style.setProperty("--sx", (x * 100).toFixed(1) + "%"); card.style.setProperty("--sy", (y * 100).toFixed(1) + "%");
    card.style.setProperty("--tilt", card.firstElementChild.style.transform);
```

## 5. JS 4: PRIME switch keeps the card under the pointer (part 1 of 3)

Switching a season card to PRIME adds a banner, so its row grows by the banner's height and the card would slide down from under the pointer. Remember where the card was; `hold()` scrolls the page by the difference afterwards (instant, the page has `scroll-behavior:smooth`).

Before (exact, occurs once in the original):

```
  const sl = art.closest(".slot");
  if (sl && state.tab === "team"){ const sk = squad();
```

After:

```
  const y0 = art.getBoundingClientRect().top, hold = el => { const d = el ? el.getBoundingClientRect().top - y0 : 0; if (Math.abs(d) > .5) window.scrollBy({top: d, behavior: "instant"}); };
  const sl = art.closest(".slot");
  if (sl && state.tab === "team"){ const sk = squad();
```

## 6. JS 5: PRIME switch keeps the card under the pointer (part 2 of 3, My Team slot)

Same, for the My Team path that re-renders the pitch.

Before (exact, occurs once in the original):

```
const nb = main.querySelector(`.slot.s-${sl.dataset.slot} .prime-sw`); if (nb) nb.focus(); return; } }
```

After:

```
const nb = main.querySelector(`.slot.s-${sl.dataset.slot} .prime-sw`); if (nb){ nb.focus(); hold(nb.closest(".card")); } return; } }
```

## 7. JS 6: PRIME switch keeps the card under the pointer (part 3 of 3, grids)

Same, for cards switched in place.

Before (exact, occurs once in the original):

```
  const nb = art.querySelector(".prime-sw"); if (nb) nb.focus();
}, true);
```

After:

```
  const nb = art.querySelector(".prime-sw"); if (nb) nb.focus();
  hold(art);
}, true);
```

## 8. JS 7: pack summary sizes its cards with the banner counted

PackFX `layout()` fits the summary cards to the stage by height. When the pack has a banner card, each row is a card plus a banner (8.6% of the card width, at least 13px). The banner uses 10px of the gap that is already there (the gap is 10 or 16px and the scroller has 14px of top padding), so each cell only needs the rest as extra room: `max(3px, 8.6% - 10px)`. Size against that. Packs with no banner card lay out exactly as before.

(Now part of packfx.js / packfx.css: the summary was rebuilt around the best pull in Dec 2026.)

## 9. CSS 2: pack summary rows leave room for the banner

Goes with JS 7. Inserted right after the `.pfx-sum-cell .pfx-front` rule.

(Now part of packfx.js / packfx.css: the summary was rebuilt around the best pull in Dec 2026.)
