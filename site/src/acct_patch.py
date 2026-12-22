"""Accounts, trading and server-owned cards: the changes outside club.js / club.css.
Usage: python3 acct_patch.py build/template.html   (run after patch_live.py; build.sh does this)
Every "before" must occur exactly once in the template."""
import sys

P = sys.argv[1]
s = open(P, encoding="utf-8").read()
N = 0
def rep(before, after):
    global s, N
    n = s.count(before)
    assert n == 1, (n, before[:90])
    s = s.replace(before, after); N += 1

# 1. header: the account chip sits at the right end of the brand bar
rep('''<span class="brand-src"><i aria-hidden="true"></i>vlr.gg match data</span>
  </div>''', '''<span class="brand-src"><i aria-hidden="true"></i>vlr.gg match data</span>
    <div class="acct" id="acct"></div>
  </div>''')

# 2. tabs: Trade, with a dot for incoming offers
rep('''        <button type="button" data-tab="club" aria-pressed="false">Club</button>
''', '''        <button type="button" data-tab="club" aria-pressed="false">Club</button>
        <button type="button" data-tab="trade" aria-pressed="false">Trade<i id="tradedot" hidden></i></button>
''')

# 3-4. header text follows the account state; the Trade tab gets its own title
rep('''  $("#sub").textContent = sub[state.tab] || "";''', '''  $("#sub").textContent = acctSub(state.tab, sub[state.tab] || "");''')
rep('''state.tab === "packs" ? "VCT Packs" : "VCT " + SEASON_NAME;''', '''state.tab === "packs" ? "VCT Packs" : state.tab === "trade" ? "VCT Trades" : "VCT " + SEASON_NAME;''')

# 5-7. render: the Trade tab, and the call-to-action decides for itself whether to show
rep('''  else if (state.tab === "club") html = clubHTML();
''', '''  else if (state.tab === "club") html = clubHTML();
  else if (state.tab === "trade") html = tradeHTML();
''')
rep('''  if ((state.tab === "cards" || state.tab === "events") && !club.starter && html) html = starterCTA() + html;''',
    '''  if ((state.tab === "cards" || state.tab === "events") && html) html = starterCTA() + html;''')
rep('''  if (state.tab === "packs") afterPacks();
''', '''  if (state.tab === "packs") afterPacks();
  if (state.tab === "trade") afterTrade();
''')

# 8-9. #trade in the address bar
rep('''  if (state.tab === "club") return "club";
''', '''  if (state.tab === "club") return "club";
  if (state.tab === "trade") return "trade";
''')
rep('''  if (h === "club") return go("club");
''', '''  if (h === "club") return go("club");
  if (h === "trade" || h === "trades") return go("trade");
''')

# 10-12. My Team: squads can be loaded again from the account, and every save also goes to the account
rep('''try {
  const raw = JSON.parse(localStorage.getItem(SQ_KEY) || "null");
  if (raw && Array.isArray(raw.list)){''', '''function loadSquads(raw){
  if (raw && Array.isArray(raw.list)){''')
rep('''      return o;
    });
  }
} catch(e){}
function fits(c, slot){''', '''      return o;
    });
  }
}
try { loadSquads(JSON.parse(localStorage.getItem(SQ_KEY) || "null")); } catch(e){}
function fits(c, slot){''')
rep('''function saveSquads(){
''', '''function saveSquads(){
  teamSync();
''')

# 13. My Team invites sign-in when nobody is signed in
rep('''function renderTeam(){
  const s = squad(), st = squadStats(s);''', '''function renderTeam(){
  if (teamGate()) return;
  const s = squad(), st = squadStats(s);''')

# 14-15. opened card and coach note: a Trade button
rep('''<button type="button" id="dadd">Add to team</button><button type="button" id="dflip">''',
    '''<button type="button" id="dadd">Add to team</button><button type="button" id="dtrade" hidden>Trade</button><button type="button" id="dflip">''')
rep('''<button type="button" id="noteadd" hidden>Add to team</button>''',
    '''<button type="button" id="notetrade" hidden>Trade</button><button type="button" id="noteadd" hidden>Add to team</button>''')

# 16-18. keep the Trade button in step with the card that is open
rep('''  $("#dlock").hidden = owns(c.id); $("#dadd").disabled = !owns(c.id);''',
    '''  $("#dlock").hidden = owns(c.id); $("#dadd").disabled = !owns(c.id); cardTradeSync(c);''')
rep('''  syncNoteAdd();
  $("#note").showModal(); $("#noteclose").focus();''', '''  syncNoteAdd(); noteTradeSync(c);
  $("#note").showModal(); $("#noteclose").focus();''')
rep('''  noteFrom = from || null; noteCard = null; $("#noteadd").hidden = true;''',
    '''  noteFrom = from || null; noteCard = null; $("#noteadd").hidden = true; noteTradeSync(null);''')

open(P, "w", encoding="utf-8").write(s)
print("acct patch applied:", N, "replacements")
