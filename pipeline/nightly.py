"""Nightly update (GitHub Actions, or by hand): new 2027 matches and fan picks -> rebuilt cards -> index.html.
Every step is deterministic, so a night with nothing new rebuilds byte-identical files and nothing gets committed."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [
    ("2027 matches from vlr.gg", ["scrape27.py"]),
    ("2026 model and cards", ["build_cards2.py"]),
    ("2027 rosters from vlr.gg team pages", ["roster_pull.py"]),
    ("current rosters", ["build_2027.py"]),
    ("newcomers' record below VCT from vlr.gg", ["t2_pull.py"]),
    ("returning players' history and newcomers' ratings", ["hist.py"]),
    ("head coaches", ["coaches_build.py"]),
    ("ICON, MVP and winner cards 2021-2025", ["icons_build.py"]),
    ("2027 stats into the cards", ["season27.py"]),
    ("fan picks", ["community.py"]),
    ("PRIME: each player's best year", ["primes.py"]),
    ("live card set", ["build_live.py"]),
    ("free-agent signings from vlr.gg", ["fa_check.py"]),
    ("live card set with signings", ["build_live.py"]),
]
def run(label, args, allow_fail=False):
    t = time.time()
    r = subprocess.run([sys.executable] + args, cwd=HERE, capture_output=True, text=True)
    tail = (r.stdout.strip().splitlines() or [""])[-1][:160]
    print(f"[{'ok' if r.returncode == 0 else 'FAIL'}] {label} ({time.time() - t:.0f}s) {tail}")
    if r.returncode != 0:
        print(r.stderr[-3000:])
        if not allow_fail: sys.exit(r.returncode)
    return r.returncode == 0
if __name__ == "__main__":
    for label, args in STEPS:
        run(label, args, allow_fail=label.startswith("2027 matches") or label in ("fan picks", "free-agent signings from vlr.gg", "2027 rosters from vlr.gg team pages", "newcomers' record below VCT from vlr.gg"))   # vlr.gg or the vote server being down never blocks the rebuild
    site = os.path.join(HERE, "..", "site", "build.py")
    if os.path.exists(site): run("site", [site])
