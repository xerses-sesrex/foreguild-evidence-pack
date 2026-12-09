import random, math

ROUNDS = [
    ("R1", 20261209, 8.0, 4.0),
    ("R2", 20261210, 10.0, 6.0),
    ("R3", 20261211, 6.5, 3.0),
]
M, K_R = 600, 40
CELLS = [(0.05, 15), (0.10, 15)]

def run(seed, SIG, NOISE, variant, pct, k_t=20, T=3000, CAL=2000):
    rng = random.Random(seed)
    thr_mad = 8.7 * SIG / 8.0
    thr_bias = 3.8 * SIG / 8.0
    def portfolio(f, b):
        ncol = int(round(f * M))
        return [rng.gauss(b, SIG) if i < ncol else rng.gauss(0, SIG) for i in range(M)]
    def obs(divs):
        return [x + rng.gauss(0, NOISE) for x in divs]
    def stat_mad(divs):
        o = obs(divs)
        idx = sorted(range(M), key=lambda i: -abs(o[i]))[:k_t]
        return sum(abs(divs[i]) for i in idx) / k_t
    def stat_signed(divs):
        o = obs(divs)
        idx = sorted(range(M), key=lambda i: -o[i])[:k_t]
        return sum(divs[i] for i in idx) / k_t
    def stat_count(divs):
        o = obs(divs)
        thr = 2.0 * math.sqrt(SIG * SIG + NOISE * NOISE)
        return sum(1 for x in o if x > thr)
    stat = {"mad": stat_mad, "signed": stat_signed, "count": stat_count}[variant]
    cal = sorted(stat(portfolio(0.0, 0.0)) for _ in range(CAL))
    thr_t = cal[int(pct * len(cal))]
    # honest FP of targeted alone
    fp = sum(1 for _ in range(1000) if stat(portfolio(0.0, 0.0)) > thr_t) / 1000
    out = {}
    for f, b in CELLS:
        hg = 0
        for _ in range(T):
            divs = portfolio(f, b)
            s = rng.sample(divs, K_R)
            r = (sum(abs(x) for x in s) / K_R > thr_mad) or (abs(sum(s) / K_R) > thr_bias)
            hg += r or (stat(divs) > thr_t)
        out[(f, b)] = hg / T
    return fp, out

for variant, pct in [("mad", 0.99), ("mad", 0.975), ("signed", 0.995), ("count", 0.995)]:
    print(f"--- varian {variant} @ persentil {pct} ---")
    for name, seed, SIG, NOISE in ROUNDS:
        fp, out = run(seed, SIG, NOISE, variant, pct)
        cells = " | ".join(f"f={int(f*100)}%,b={b}: {v*100:.1f}%" for (f, b), v in out.items())
        print(f"  {name}: FP jujur {fp*100:.2f}% | {cells}")
