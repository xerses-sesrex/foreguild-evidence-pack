# Foreguild Evidence Pack — Key Results

All figures below are outputs of the simulation scripts in `simulations/`,
re-run from inside this pack on 9 Dec 2026 and verified (see the verification
table). Full raw outputs are preserved in `output/*.out.txt`. The scripts'
own output language is Indonesian; the load-bearing blocks are quoted
verbatim, with an English gloss where the number feeds a headline claim in
the operating plan.

## Verification (9 Dec 2026)

| Script | Command | Exit | Output | Lines |
|---|---|---|---|---|
| fee_sim.py | `python3 fee_sim.py` | 0 | output/fee_sim.out.txt | 77 |
| fee_sim_wide.py | `python3 fee_sim_wide.py` | 0 | output/fee_sim_wide.out.txt | 166 |
| feature_sim.py | `python3 feature_sim.py` | 0 | output/feature_sim.out.txt | 214 |
| feature_sim_rounds.py | `python3 feature_sim_rounds.py` | 0 | output/feature_sim_rounds.out.txt | 256 |
| security_sim.py | `python3 security_sim.py` | 0 | output/security_sim.out.txt | 336 |
| security_sim_rounds.py | `python3 security_sim_rounds.py` | 0 | output/security_sim_rounds.out.txt | 432 |
| security_sim_s4c_variants.py | `python3 security_sim_s4c_variants.py` | 0 | output/security_sim_s4c_variants.out.txt | 16 |

All scripts are Python-stdlib only, deterministic (fixed seeds), and have no
file inputs — they run identically from any directory.

## 1. Fee model (`fee_sim.py`) — plan §3.3

Year-1, verified workload only (1× Zcash $5.87M + 1× Deep Funding $350k):

```
DASAR Skema A: gross    125,400 | biaya langsung   19,560 | skim   12,440 | reserve    6,220 | NET setelah ops     51,180
DASAR Skema B: gross     96,050 | biaya langsung   19,560 | skim    9,505 | reserve    4,752 | NET setelah ops     26,232
LANTAI Skema A: gross     66,450 | biaya langsung   10,530 | skim    6,570 | reserve    3,285 | NET setelah ops     10,065
LANTAI Skema B: gross     51,775 | biaya langsung   10,530 | skim    5,102 | reserve    2,551 | NET setelah ops     -2,409
```

(Skema A = flat 2.0%; Skema B = tiered 2.0%/1.5%. DASAR = base case,
LANTAI = floor scenario.)

- Gross year-1 fees at 2.0% flat: **$125,400**; net after direct costs,
  audit skim, dispute reserve and $36,000/yr operating cost: **$51,180**.
- Floor scenario: **+$10,065** flat vs **−$2,409** tiered.
- Tiered cliff: a $1,000,000 pool pays $20,500; a $1,000,001 pool pays
  $15,500 — crossing the threshold *lowers* the absolute fee by $5,000.
- Break-even vs $36,000/yr operating cost: 38× $100k pools, **8× $350k
  pools**, 3× $1M pools, or 1× $5.87M pool per year.
- Pools below ≈$44k contribute negatively in both schemes → official
  minimum pool **$50,000**.
- Treasury seed requirement: balance bottoms at **−$9,000** (month 3,
  base scenario) before the first engagement closes.

## 2. Wide fee sweep (`fee_sim_wide.py`) — plan §3.2

Eight rates × seven regimes × 36 months. Rate-selection summary
(Worst = worst regime, i.e. maximin; SeedMaks = largest seed requirement
across regimes):

```
     Fee     TotalTh1    WorstTh1       Total36      Worst36    SeedMaks
    0,5%     -112,230     -32,188      -293,043      -94,051      94,051
    1,0%      236,946     -10,814       770,371      -27,414      27,414
    1,5%      435,183      -4,054     1,363,806       -6,987      12,060
    2,0%      584,596      -2,033     1,811,538       -1,070       9,000
    2,5%      571,287      -7,421     1,764,875      -18,241      19,543
    3,0%      557,240     -11,404     1,718,627      -30,859      30,859
    4,0%      532,374     -16,821     1,639,597      -47,949      47,949
    5,0%      512,520     -20,306     1,577,979      -58,906      58,906
```

- **2.0% is the optimum** in the anchor regime (year-1 net $51,180;
  months 13–36 $114,800) and the base regime ($69,080 / $153,400), and is
  the **maximin** rate: worst year-1 outcome −$2,033 (fear regime), worst
  36-month outcome −$1,070 — no other rate is close on either horizon.
- Seed requirement at 2.0%: **$9,000** max across regimes, vs $19,543 at
  2.5%, $30,859 at 3.0%, $58,906 at 5.0%.
- Break-even pool by rate: $176,471 at 0.5%; $88,235 at 1.0%; $44,118 at
  2.0% — below ≈1.8% the break-even pool exceeds the $50,000 minimum-pool
  rule (the basis for the 1.5% band floor: 36-month worst case −$27,414
  at 1.0% vs −$6,987 at 1.5%).
- BTC-crash regime: 2.0% still maximises both horizons (months 13–36 net
  $65,137; at 5.0% only $12,469). In fear, every rate loses in year 1 and
  cutting is worst (−$32,188 at 0.5%).

## 3. Mechanism stress tests (`feature_sim.py`, `feature_sim_rounds.py`) — plan §5–§8, Appendix A

Headline outputs (full workings in the output files; verdicts and the
three-round re-test are documented in the underlying test reports):

- Futarchy manipulation, blueprint base rules (TWAP 5d, 1% materiality,
  $100k floor), spending proposal (fundamental anchor g = 0): attack cost
  **$626** against gains of $10k/$25k/$50k (cost/gain 0.06×/0.03×/0.01×) —
  the result that forced the strict regime.
- Juror subset: a fixed 10–15% fraction gives margin of error ±23–30% at
  N=98; the locked absolute-n rule (66 / 142 / 179 files for N = 98 / 500
  / 2,000) targets ±7%.
- Slashing calibration at base-case assumptions: dual test MAD > 8.7
  points or |bias| > 3.8 points on audit sample k ≥ 40, honest false-slash
  ≈0.5%; fixed thresholds collapsed under adverse jitter (52% honest
  false-slash in the worst re-test round) → tolerance is a formula over
  measured dispersion, with mandatory recalibration.
- Guardian bond: flat 1,000 sDAI covers only 0.2–0.3× pause damage during
  large engagements → locked at max(3,000 sDAI, 0.125% × largest running
  pool), capped at 10,000 sDAI.
- Auditor pay: win-only bounty gives negative EV at low error rates and
  overflows the pool at high ones → base 1.45× measured audit cost
  (≈$58) + $100 win bonus, validation-gated, 1× stake.

## 4. Security battery (`security_sim.py`, `security_sim_rounds.py`,
##    `security_sim_s4c_variants.py`) — plan §2, §9

Nineteen attack vectors under attacker-favourable assumptions, re-run in
three jittered rounds. The full battery, verdicts, second corrections and
honest limitations are in `RED-TEAM-REPORT.md`. Anchoring outputs:

- **FGCF fee wash (the design hole):** under count-at-funding accounting,
  one Zcash-scale cycle inflates FGCF by **$117,900** at a cost of
  **$2,958** (Deep Funding scale: Δ $7,500 for $181; three cycles:
  Δ $353,700 for $8,874; attacker break-even stake ≈ $3,031–3,146).
  Under the locked rules (recognition at close, refund netting,
  cancellations = zero) wash Δ is **exactly zero in all three re-test
  rounds**, including multi-sponsor collusion.
- Spending-proposal manipulation: $626 (base rules) → strict regime
  worst-case attack cost **1.05× the gain** (floor multiplier corrected
  20× → 30× after the re-test).
- Liquidity-floor faking: a snapshot $500k floor is fakeable for
  ≈$921–1,105 of opportunity cost → floor redefined as a time-weighted
  minimum with fail-waiting.
- Triage snapshot snipe: **$2,071** vs $20,000 award EV → TWAP ranking,
  depth floor L_min = max($20,000, 60% × largest award), lottery slots.
- Juror bribery: naive-panel ROI 50–400× → defended worst case **0.82**
  (commit-reveal, median panels ≥3, anonymity, juror bond
  max($500, 3% × largest award)).
- Auditor base-pay farming: ungated farmer EV **+$50/audit** → negative
  in all re-test rounds once gated and staked; honest EV stays positive.
- Escrow griefing: a $25 objection bond froze a $5.87M pool (3,474×
  damage leverage) → per-award isolation + objection bond ≥ 3% of the
  disputed award (coverage ≥ 1.35×).
- Fake-winner Sybils: deposit $750 = max($375, 3% × average award) +
  95% cluster/dust rejection turns Sybil EV negative ($500 still failed
  in adverse rounds).
- Oracle layer: Reality.eth minimum initial bond $1,000 for FGCF
  questions (at $50, honest defence exhausts by escalation rounds 6–7);
  dedicated Kleros FGCF court, juror stake ≥ $500, three appeal rounds
  (bribery break-even 1.58×, vs $84,000 on a general court in the adverse
  round).
- Cancellation harvesting: without milestone-locked retention a sponsor
  harvests 85% of the ranking signal for 60% of the price (saves $46,960
  at Zcash scale); retention is 100% after the juror verdict publishes.
