"""Newcomer ratings on the page (runs after acct_patch.py, before fx_patch.py):  python3 ratings_patch.py template.html
- the "How ratings work" text for players with no VCT games yet;
- ratings that vlr.gg does not list and the pipeline estimated are printed with a "~";
- stats an event does not record print as a dash, not "–%".
"""
import sys
path = sys.argv[1]
s = open(path, encoding="utf-8").read()
n = 0
def rep(a, b, count=1):
    global s, n
    assert s.count(a) == count, (s.count(a), a[:90])
    s = s.replace(a, b); n += 1

rep("First-year players: role average as the start, rated after 100 rounds. Returning players with no 2026 maps: older seasons, z′ = prior + r·(z − prior), r = 0.67 (2025), 0.55 (2024).</p>",
    "Returning players with no 2026 maps: older seasons, z′ = prior + r·(z − prior), r = 0.69 (2025), 0.65 (2024).</p>\n"
    "        <h3>Newcomers</h3>\n"
    "        <pre class=\"f\">stat_VCT = stat below VCT × factor\nz′ = prior + r·(z − prior)</pre>\n"
    "        <p>No VCT games yet: rated from the record below VCT since 2024 (Challengers leagues, Ascension, China Evolution Series; "
    "qualifiers and third-party cups only when a player has under 100 rounds anywhere else). Factor = what the 209 players who made the same jump in 2025 or 2026 "
    "did in VCT ÷ what they did the year before: rating ×0.89, kills ×0.89, deaths ×1.04, assists ×0.92, first kills ×0.85, damage ×0.90, KAST ×0.96. "
    "r = 0.63 for Challengers, 0.52 for cups and qualifiers, times the season r above for older years; prior = the average first-year player (OVR 75). "
    "Tested on the 2026 arrivals with factors fitted on 2025 only: average miss 5 OVR, against 5.4 for a flat −12%. "
    "Events vlr.gg lists without a rating (most of China's tier 2): rating, ADR and KAST estimated from K:D, kills, assists and ACS, rating shown with ~. "
    "A player with no recorded match stays unrated until he has 100 VCT rounds.</p>")

# estimated VLR rating: "~" on the card face, the season line and the event table
rep('<div class="vlr" title="VLR rating, ${esc(c.vlr_scope)}"><span>VLR</span><b>${f2(c.vlr)}</b></div>',
    '<div class="vlr" title="${c.vlr_est ? "Rating estimated from K:D, kills, assists and ACS (vlr.gg lists none for these events)" : "VLR rating, " + esc(c.vlr_scope)}"><span>VLR</span><b>${c.vlr_est ? "~" : ""}${f2(c.vlr)}</b></div>')
rep('<div><b>${f2(s.R)}</b><span>Rating</span></div>', '<div><b>${c.vlr_est ? "~" : ""}${f2(s.R)}</b><span>Rating</span></div>')
rep('${row("Rating", e => f2(e.R))}', '${row("Rating", e => (e.R_est ? "~" : "") + f2(e.R))}')
# a stat the event does not record: a dash, without a unit after it
rep('<div><b>${f1(s.FK)}%</b><span>FK%</span></div><div><b>${f1(s.FD)}%</b><span>FD%</span></div><div><b>${f1(s.CL)}%</b><span>CL%</span></div>',
    '<div><b>${s.FK == null ? "–" : f1(s.FK) + "%"}</b><span>FK%</span></div><div><b>${s.FD == null ? "–" : f1(s.FD) + "%"}</b><span>FD%</span></div><div><b>${s.CL == null ? "–" : f1(s.CL) + "%"}</b><span>CL%</span></div>')
rep('"No 2026 head-coach record" : "No VCT data yet"}</div>', '"No 2026 head-coach record" : "No recorded matches yet"}</div>')

open(path, "w", encoding="utf-8").write(s)
print("ratings patch applied: %d replacements" % n)
