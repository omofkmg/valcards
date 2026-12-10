import json, collections, statistics as st

rows = json.load(open("rows.json")); places = json.load(open("places.json"))
W = {"KO": 1.0, "S1": 1.5, "S2": 2.0, "M1": 3.0, "M2": 3.5, "CH": 4.0}
EVNAME = {"KO": "Kickoff", "M1": "Santiago", "S1": "Stage 1", "M2": "London", "S2": "Stage 2", "CH": "Shanghai"}
ORDER = ["KO", "M1", "S1", "M2", "S2", "CH"]
ROLE = {}
for a in "jett raze reyna phoenix yoru neon iso waylay".split(): ROLE[a] = "Duelist"
for a in "sova breach skye kayo fade gekko tejo".split(): ROLE[a] = "Initiator"
for a in "brimstone omen astra harbor clove miks".split(): ROLE[a] = "Controller"
for a in "killjoy cypher sage chamber deadlock vyse veto viper".split(): ROLE[a] = "Sentinel"  # Viper plays a sentinel-style role

TEAMS = {  # tag: (full name, region)
 "100T": ("100 Thieves", "Americas"), "C9": ("Cloud9", "Americas"), "ENVY": ("ENVY", "Americas"), "EG": ("Evil Geniuses", "Americas"),
 "FUR": ("FURIA", "Americas"), "G2": ("G2 Esports", "Americas"), "KRÜ": ("KRÜ Esports", "Americas"), "LEV": ("LEVIATÁN", "Americas"),
 "LOUD": ("LOUD", "Americas"), "MIBR": ("MIBR", "Americas"), "NRG": ("NRG", "Americas"), "SEN": ("Sentinels", "Americas"),
 "BBL": ("BBL Esports", "EMEA"), "EF": ("Eternal Fire", "EMEA"), "FNC": ("FNATIC", "EMEA"), "FUT": ("FUT Esports", "EMEA"),
 "GX": ("GIANTX", "EMEA"), "M8": ("Gentle Mates", "EMEA"), "KC": ("Karmine Corp", "EMEA"), "NAVI": ("Natus Vincere", "EMEA"),
 "PCF": ("PCIFIC Esports", "EMEA"), "TH": ("Team Heretics", "EMEA"), "TL": ("Team Liquid", "EMEA"), "VIT": ("Team Vitality", "EMEA"),
 "DFM": ("DetonatioN FocusMe", "Pacific"), "FS": ("FULL SENSE", "Pacific"), "GEN": ("Gen.G", "Pacific"), "GE": ("Global Esports", "Pacific"),
 "KRX": ("KIWOOM DRX", "Pacific"), "NS": ("Nongshim RedForce", "Pacific"), "PRX": ("Paper Rex", "Pacific"), "RRQ": ("Rex Regum Qeon", "Pacific"),
 "T1": ("T1", "Pacific"), "TS": ("Team Secret", "Pacific"), "VL": ("VARREL", "Pacific"), "ZETA": ("ZETA DIVISION", "Pacific"),
 "EDG": ("EDward Gaming", "China"), "XLG": ("Xi Lai Gaming", "China"),
 "AG": ("All Gamers", "China"), "BLG": ("Bilibili Gaming", "China"), "DRG": ("Dragon Ranger Gaming", "China"),
 "FPX": ("FunPlus Phoenix", "China"), "JDG": ("JD Gaming", "China"), "NOVA": ("Nova Esports", "China"),
 "TE": ("Trace Esports", "China"), "TEC": ("Titan Esports Club", "China"), "TYL": ("TYLOO", "China"),
 "WOL": ("Wolves Esports", "China"),
}
NAME2TAG = {v[0]: k for k, v in TEAMS.items()}
NAME2TAG.update({"LEVIATÁN": "LEV"})

# Regional-league stats are discounted by how much each region's players' ratings drop at internationals
# (intl R minus regional R, shrunk toward 0 by sample size: n/(n+15)); Americas is the reference.
REGION_ADJ = {"Americas": 0.0, "EMEA": -0.021, "Pacific": -0.026, "China": -0.17}
ADJ_KEYS = {"R", "ACS", "KD", "KPR", "ADR"}

def place_of(ev, region, tag):
    key = f"{ev}-{'Intl' if ev in ('M1','M2','CH') else region}"
    for p, _, n in places.get(key, []):
        if NAME2TAG.get(n) == tag: return p
    return None

def pts(p, ev, intl):
    if p is None: return 1.0 if intl else 0.5   # played but outside the listed top 8 / top 12
    n = int(p.split("–")[0].split("-")[0].rstrip("stndrdth"))
    return {1: 10, 2: 7, 3: 5, 4: 4}.get(n, 3 if n <= 6 else 2 if n <= 8 else 1 if n <= 12 else 0.5)

def ordinal(p):
    if p is None: return "Group stage"
    return p.replace("–", "–")

# --- aggregate per player
by = collections.defaultdict(list)
for r in rows:
    if r["team"] not in TEAMS or not r["rounds"] or r["R"] is None: continue
    by[r["pid"]].append(r)

players = {}
for pid, rs in by.items():
    rs.sort(key=lambda r: ORDER.index(r["ev"]))
    maps = sum(r["maps"] for r in rs); rounds = sum(r["rounds"] for r in rs)
    if maps < 5: continue   # 5+ maps; under 10 only kept if on the team's final roster (checked below)
    tw = sum(W[r["ev"]] * r["rounds"] for r in rs)
    def m(k):
        def adj(r):
            return r[k]
        v = [(W[r["ev"]] * r["rounds"], adj(r)) for r in rs if r[k] is not None]
        t = sum(a for a, _ in v); return sum(a * b for a, b in v) / t if t else 0
    s = {k: m(k) for k in ["R", "ACS", "KD", "KAST", "ADR", "KPR", "APR", "FK", "FD", "HS", "CL"]}
    s["FKFD"] = s["FK"] / s["FD"] if s["FD"] else 1
    # role from weighted agent usage
    rc = collections.Counter()
    for r in rs:
        for a, p in r["agents"]:
            if a == "chamber":
                rc["Duelist"] += W[r["ev"]] * r["rounds"] * p * 0.5; rc["Sentinel"] += W[r["ev"]] * r["rounds"] * p * 0.5
            elif a in ROLE: rc[ROLE[a]] += W[r["ev"]] * r["rounds"] * p
    tot = sum(rc.values()) or 1
    top, share = rc.most_common(1)[0] if rc else ("Flex", 0)
    role = top if share / tot >= 0.6 else "Flex"
    last = rs[-1]; tag = last["team"]; region = TEAMS[tag][1]
    ev_pts, ev_w, events = 0, 0, []
    for r in rs:
        intl = r["ev"] in ("M1", "M2", "CH")
        p = place_of(r["ev"], TEAMS[r["team"]][1], r["team"])
        ev_pts += W[r["ev"]] * pts(p, r["ev"], intl); ev_w += W[r["ev"]]
        events.append(dict(code=r["ev"], event=EVNAME[r["ev"]], team=r["team"], placement=p, maps=int(r["maps"]), rounds=int(r["rounds"]),
                           R=r["R"], ACS=r["ACS"], KD=r["KD"], KAST=r["KAST"], ADR=r["ADR"], KPR=r["KPR"], APR=r["APR"],
                           FK=r["FK"], FD=r["FD"], HS=r["HS"], CL=r["CL"], clw=r["clw"], cla=r["cla"],
                           agents=r["agents"]))
    # an absent big event still counts in the denominator (missing Masters/Champions hurts)
    for ev in ("M1", "M2", "CH"):
        if not any(r["ev"] == ev for r in rs): ev_w += W[ev] * 0.5
    players[pid] = dict(pid=pid, ign=last["ign"], nat=last["nat"], team=tag, team_full=TEAMS[tag][0], region=region, role=role,
                        role_mix={k: round(v / tot * 100) for k, v in rc.items()}, maps=int(maps), rounds=int(rounds), s=s,
                        team_score=ev_pts / ev_w, events=events)

def clip(x, lo=30, hi=99): return max(lo, min(hi, round(x)))
def attrs(s):
    return dict(FIRE=40 + (s["KD"] - 0.7) * 50 + (s["KPR"] - 0.5) * 60,
                ENTRY=30 + s["FK"] * 2.5 + (s["FKFD"] - 1) * 20,
                IMPACT=40 + (s["ADR"] - 100) * 1.0,
                CLUTCH=40 + s["CL"] * 2.2,
                UTIL=30 + s["APR"] * 150,
                CONSIST=30 + (s["KAST"] - 60) * 3)
RW = {
 "Duelist":   dict(FIRE=.30, ENTRY=.30, IMPACT=.20, CLUTCH=.05, UTIL=.03, CONSIST=.12),
 "Initiator": dict(FIRE=.15, ENTRY=.05, IMPACT=.15, CLUTCH=.10, UTIL=.35, CONSIST=.20),
 "Controller":dict(FIRE=.15, ENTRY=.03, IMPACT=.15, CLUTCH=.12, UTIL=.35, CONSIST=.20),
 "Sentinel":  dict(FIRE=.30, ENTRY=.10, IMPACT=.20, CLUTCH=.15, UTIL=.10, CONSIST=.15),
 "Flex":      dict(FIRE=.22, ENTRY=.15, IMPACT=.18, CLUTCH=.10, UTIL=.15, CONSIST=.20),
}
def rtg_score(r): return 70 + (r - 1.0) * 100

# manual role corrections (from the user's knowledge of the teams)
ROLE_FIX = {"lukxo": "Sentinel", "neon": "Flex", "sato": "Duelist", "spike": "Duelist", "kingg": "Controller", "erde": "Controller"}

# --- dropped players: didn't play their team's final 2026 event
team_last = {}
for p in players.values():
    for e in p["events"]:
        t = e["team"]; team_last[t] = max(team_last.get(t, 0), ORDER.index(e["code"]))
for p in players.values():
    mine = [ORDER.index(e["code"]) for e in p["events"] if e["team"] == p["team"]]
    p["dropped"] = max(mine) < team_last[p["team"]]
    p["natural_role"] = ROLE_FIX.get(p["ign"].lower(), p["role"])
    p["role"] = p["natural_role"]

for pid in [k for k, p in players.items() if p["maps"] < 10 and p["dropped"]]:
    del players[pid]

# --- rookies: no VCT partner-league / international maps in 2024 or 2025
old = json.load(open("vct_2024_2025.json"))
for p in players.values(): p["rookie"] = p["pid"] not in old

# --- one player per role on each team: best fit of the active five by agent usage
import itertools
ROLES5 = ["Duelist", "Initiator", "Controller", "Sentinel", "Flex"]
_igl = json.load(open("igl.json"))
IGL_SET = {n.lower() for k, v in _igl.items() if not k.startswith("_") and v for n in v}
def fit(p, r):
    mix = p["role_mix"]
    if r == "Flex":   # fallback slot for whoever doesn't fit; spread agent pools suit it
        return (100 - max(mix.values(), default=0)) ** 2 + 400
    v = mix.get(r, 0)
    if v < 20: return -5000          # never put a player on a role he barely plays
    return v * v * p["s"]["R"] ** 2  # ties on a main role go to the stronger player
for tag in TEAMS:
    act = [p for p in players.values() if p["team"] == tag and not p["dropped"]]
    lastcode = ORDER[team_last.get(tag, 0)]
    act.sort(key=lambda p: -sum(e["rounds"] for e in p["events"] if e["code"] == lastcode))
    core = act[:5]
    best = max(itertools.permutations(ROLES5, len(core)), key=lambda perm: sum(fit(p, r) for p, r in zip(core, perm)))
    # (unique-role assignment removed at the user's request; roles stay natural)
    for p in act[5:]: p["sub"] = True; p["dropped"] = True   # sixth man in the final event (fewest rounds): benched, hidden like dropped players
    for p in act[5:]: p["sub"] = True

# ---- map-level model (stats3): opponent-adjusted, agent-normalised, shrunk per stat ----
import stats3
LAYER = stats3.Layer(TEAMS)
MODEL = stats3.Model(LAYER, players, field="_n")   # rating: agent and Operator effects removed
FACE = stats3.Model(LAYER, players, field="_a")    # card faces: stats as played
RW = stats3.RW; FRAG_W = stats3.FRAG_W
rolestat = MODEL.rolestat
for pid, p in players.items():
    if pid not in MODEL.S:   # no map rows (should not happen for 2026 partner players)
        p["raw_attrs"] = None; p["z"] = p["zs"] = 0.0; continue
    p["S3"] = MODEL.S[pid]; p["raw_attrs"] = FACE.A[pid]
    p["z"] = p["zs"] = MODEL.z[pid]          # small samples are already shrunk stat by stat
    p["provisional"] = p["rounds"] < stats3.POOL_MIN
pool = [p for p in players.values() if p["rounds"] >= 300]
def frag_z(v): return (v - MODEL.amu["FIREPOWER"]) / MODEL.asd["FIREPOWER"]
json.dump(dict(players=players, rolestat=rolestat), open("model2.json", "w"), default=str)
if __name__ == "__main__":
    print(rolestat, len(players), len(pool))
