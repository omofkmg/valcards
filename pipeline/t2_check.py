"""Outside check for the newcomer ratings (run by hand; not part of the nightly).

Fit the tier-2 -> VCT translation ONLY on players who arrived in 2025 (2024 below VCT, 2025 in VCT), then predict the 2026
arrivals from their 2025 record and compare with what they actually did in VCT 2026. The comparison methods:
  prior     every newcomer gets the average first-year score
  old       the previous rule: R, kills, damage and first kills down 12 %, nothing else, no pull toward the average
  new       fitted factors, pulled toward the average by the fitted next-season correlation (the best guess at next season)
  site      the same factors with the year gap not pulled in, which is how the site treats every other card
"""
import contextlib, io, statistics as st
import numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import hist as H
b = H.b
ovr = lambda z: H.b.soft(H.b.ovr_from(z, H.b._tmu))

def run(tier):
    train = H.movers(tier, years=(2025,)); test = H.movers(tier, years=(2026,))
    full = dict(H.TF.get(tier, {})); full_rel = H.relT[tier]
    # --- new method, fitted on the 2025 arrivals only
    H.TF[tier] = {}; f = H.fit_factors(train); H.TF[tier] = f
    k, n = H.fit_reliability(train)
    k = k or 0.0
    # the prior a 2025-only fit would have had: mean score of the 2025 arrivals
    prior = st.mean(H.vct_z(pid, t, V)[0] for pid, t, Tr, V, w in train)
    rows = []
    for pid, t, Tr, V, w in test:
        actual, role = H.vct_z(pid, t, V)
        z_new = prior + k * (H.z_of(Tr, role)[0] - prior)
        z_site = prior + min(1.0, k / H.rel[2025]) * (H.z_of(Tr, role)[0] - prior)     # as shown on the site: the year gap is not pulled in (see hist.py)
        # --- old rule
        H.TF[tier] = {"R": 0.88, "kpr": 0.88, "adr": 0.88, "fkpr": 0.88}
        z_old = H.z_of(Tr, role)[0]
        H.TF[tier] = f
        rows.append((pid, actual, z_new, z_old, prior, z_site, H.rounds_of(Tr), H.rounds_of(V)))
    H.TF[tier] = full; H.relT[tier] = full_rel
    a = np.array([r[1] for r in rows])
    print(f"\n{tier}: fitted on {len(train)} players who arrived in 2025 (factors {{{', '.join(f'{k2} {v:.3f}' for k2, v in f.items())}}}, reliability {k:.2f}); tested on {len(rows)} who arrived in 2026")
    print(f"{'method':8s} {'corr with actual':>17s} {'RMSE (z)':>9s} {'bias (z)':>9s} {'mean abs OVR error':>19s} {'OVR bias':>9s}")
    for name, col in (("prior", 4), ("old", 3), ("new", 2), ("site", 5)):
        p = np.array([r[col] for r in rows]); eo = np.array([ovr(x) for x in p]) - np.array([ovr(x) for x in a])
        c = float(np.corrcoef(p, a)[0, 1]) if p.std() > 0 else float("nan")
        print(f"{name:8s} {c:17.2f} {np.sqrt(np.mean((p - a) ** 2)):9.2f} {np.mean(p - a):+9.2f} {np.mean(np.abs(eo)):19.1f} {np.mean(eo):+9.1f}")
    return rows

if __name__ == "__main__":
    print("prior used by the pipeline (2026 first-year players' mean z):", round(H.PRIOR, 2), "| VCT season-to-season reliability:", {k: round(v, 2) for k, v in H.rel.items()})
    for tier in ("T2", "T3"): run(tier)
    print("\nfull-sample fit used by the pipeline:")
    for tier in ("T2", "T3"):
        ps = H.movers(tier)
        print(f"  {tier}: {len(ps)} movers ({sum(1 for p in ps if p[1] == 2025)} arrived 2025, {sum(1 for p in ps if p[1] == 2026)} arrived 2026); factors {{{', '.join(f'{k} {v:.3f}' for k, v in H.TF[tier].items())}}}; next-season correlation {H.corrT[tier]:.2f}, tier reliability {H.relT[tier]:.2f}")
    # bootstrap interval for the factors (resampling players)
    rng = np.random.default_rng(7)
    for tier in ("T2", "T3"):
        ps = H.movers(tier); keep = dict(H.TF[tier]); H.TF[tier] = {}
        L = [(H.fallback(Tr)[0], H.fallback(V)[0], w) for pid, t, Tr, V, w in ps]
        H.TF[tier] = keep
        out = {}
        for k in ("R", "kpr", "dpr", "apr_n", "fkpr_n", "fdpr_n", "adr", "kast"):
            q = [(a[k], v[k], w) for a, v, w in L if k in a and k in v]; s = []
            for _ in range(2000):
                i = rng.integers(0, len(q), len(q)); s.append(sum(q[j][2] * q[j][1] for j in i) / sum(q[j][2] * q[j][0] for j in i))
            out[k.replace("_n", "")] = (round(float(np.percentile(s, 2.5)), 3), round(float(np.percentile(s, 97.5)), 3), len(q))
        print(f"  {tier} factor 95% intervals (bootstrap over players):", out)
