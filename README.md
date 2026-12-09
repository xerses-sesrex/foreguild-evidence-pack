# Foreguild — Evidence Pack

Supporting evidence for **Foreguild: The Selection Desk**, an operating plan
submitted to the Seer Foreguild FAO Operating Plan Contest (Poidh Base
bounty #1531).

The plan's central claim is that its parameters were not asserted but
tested. This pack is that testing, in runnable form: every headline number
in the plan traces to a script below, a public-record figure, or a labelled
assumption — and the scripts can be re-run by anyone to check.

## Contents

| Path | What it is |
|---|---|
| `simulations/` | The seven simulation / stress-test scripts (Python stdlib only, deterministic, no file inputs) |
| `output/` | Raw outputs of the verification run of 9 Dec 2026 (`*.out.txt`) |
| `RESULTS.md` | The key outputs, collected and glossed |
| `RED-TEAM-REPORT.md` | Standalone edition of the 19-vector adversarial security battery and its three-round re-test |
| `contracts/` | FGCF-365 accounting reference implementation (Solidity, Foundry) — **unaudited, not deployed** |
| `REPLAY-SCOUT.md` | Feasibility scouting for replaying real futarchy votes under the plan's rules |
| `REPLAY.md` + `replay/` | The replay itself: the plan's adoption rules re-run on two real Seer futarchy markets (GIP-143, GIP-145) — fetch/eval scripts + `results.json`; raw tapes regenerable via `replay/replay_fetch.py` |

## Verification

On 9 Dec 2026 every script was copied into this pack and re-run from inside
`simulations/`. All seven exited 0 with the outputs preserved in `output/`
(see the table in `RESULTS.md`). The reference contract compiles clean:
`forge build` (Foundry 1.10.1, solc 0.8.26) — "Compiler run successful!",
lint warnings only; see `contracts/build.log`.

## Every headline number in the plan, and where it comes from

Run commands are from inside `simulations/`.

### §2 — The metric (FGCF-365)

| Plan figure | Source |
|---|---|
| Fee wash: +$117,900 of metric per Zcash-scale cycle for $2,958 (Deep Funding scale: Δ $7,500 / $181; 3 cycles Δ $353,700 / $8,874; break-even stake ≈ $3,031–3,146) | `python3 security_sim.py` (§2 of its output) |
| Wash Δ = exactly zero under the locked recognition rules, incl. multi-sponsor collusion, in 3 re-test rounds | `python3 security_sim_rounds.py` |
| Residual genuine-fee variant bounded by the 10%-of-floor position cap | `python3 security_sim_rounds.py` (second-correction grid) |

### §3 — Revenue model

| Plan figure | Source |
|---|---|
| Fee 2.0% flat + 500 sDAI setup; year-1 gross $125,400; net $51,180; cost stack $19,560 / $12,440 / $6,220 / $36,000 | `python3 fee_sim.py` |
| Floor scenario +$10,065 (flat) vs −$2,409 (tiered); tiered cliff ($1,000,001 pool pays $5,000 less than $1,000,000) | `python3 fee_sim.py` |
| Break-even: 8 Deep-Funding-scale engagements/yr; pools below ≈$44k negative → $50,000 minimum pool; seed ≈$9,000 | `python3 fee_sim.py` |
| 2.0% optimal in anchor ($51,180 / $114,800) and base ($69,080 / $153,400) regimes, both horizons | `python3 fee_sim_wide.py` |
| Maximin: worst year-1 −$2,033 (fear), worst 36-month −$1,070, at 2.0% | `python3 fee_sim_wide.py` |
| Seed by rate: $9,000 (2.0%) vs $19,543 (2.5%), $30,859 (3.0%), $58,906 (5.0%) | `python3 fee_sim_wide.py` |
| Break-even pools $88,235 (1.0%), $176,471 (0.5%); band-floor worst cases −$27,414 (1.0%) vs −$6,987 (1.5%) | `python3 fee_sim_wide.py` |
| BTC-crash regime: months 13–36 net $65,137 at 2.0%, $12,469 at 5.0%; fear at 0.5%: −$32,188 | `python3 fee_sim_wide.py` |
| Zcash Q4 pool $5,870,000; Deep Funding $350,000 / 98 repos; Seer fee revenue ≈$0.75/day; 246 entries / 127 wallets | Public record (Seer/Gnosis sources gathered in the plan's research digest) — not simulation outputs |

### §5 — Agent system

| Plan figure | Source |
|---|---|
| Triage snapshot snipe $2,071 vs $20,000 award EV | `python3 security_sim.py` (§3) |
| Depth floor L_min = max($20,000, 60% × largest award) | `python3 security_sim_rounds.py` (correction §5.3) |
| Juror subset: fixed 10–15% → MoE ±23–30% at N=98; absolute-n rule 66 / 142 / 179 (N = 98 / 500 / 2,000) | `python3 feature_sim.py` |
| Slashing dual test MAD > 8.7 / \|bias\| > 3.8, k ≥ 40, honest false-slash ≈0.5%; fixed thresholds → 52% false-slash in the adverse round | `python3 feature_sim.py`; `python3 feature_sim_rounds.py` |
| Juror bribery ROI 50–400× (naive panel); defended worst case 0.82; juror bond max($500, 3% × largest award) | `python3 security_sim.py` (§4a); `python3 security_sim_rounds.py` (correction §5.4) |
| Cluster-influence cap 5% → 1% | `python3 security_sim_rounds.py` (correction §5.5) |
| Collusion detection: signed positive-tail statistic; required slash ≈$17,700 in the worst cell (band $15–30k) | `python3 security_sim_s4c_variants.py`; `python3 security_sim_rounds.py` (correction §5.6) |
| Auditor farming: ungated farmer EV +$50/audit; win-only bounty negative-EV / pool-overflow results | `python3 security_sim.py` (§5a); `python3 feature_sim.py` |

### §6–§8 — Governance, spending, human intervention

| Plan figure | Source |
|---|---|
| Spending-proposal manipulation under base rules: $626 vs $25,000 gain | `python3 feature_sim.py` (test 1) |
| Strict regime worst-case attack cost 1.05× the gain; floor multiplier 20× → 30× | `python3 security_sim_rounds.py` (correction §5.1); `python3 feature_sim_rounds.py` |
| Snapshot liquidity floor fakeable for ≈$1,000 → time-weighted minimum + fail-waiting | `python3 security_sim.py` (§1b) |
| Pause-ratification collusion $375–625 (base) → $14,626 ≈ 1.05× (strict) | `python3 security_sim.py` (§6c) |
| Reality.eth: at a $50 initial bond, honest defence exhausts by rounds 6–7 → $1,000 minimum | `python3 security_sim.py` (§8a) |
| Kleros bribery break-even $84,000 (adverse round, general court) → 1.58× (dedicated FGCF court) | `python3 security_sim_rounds.py` (correction §5.11) |
| Objection bond $25 froze a $5.87M pool, 3,474× leverage; ≥3% restores coverage ≥1.35× | `python3 security_sim.py` (§5b); `python3 security_sim_rounds.py` (correction §5.8) |
| Cancellation harvest: 85% of signal for 60% of price, $46,960 saved at Zcash scale | `python3 security_sim.py` (§7a) |
| Winner deposit $500 (first value) → $750 = max($375, 3% × average award) | `python3 security_sim.py` (§7c); `python3 security_sim_rounds.py` (correction §5.9) |
| Guardian bond: flat 1,000 sDAI covers 0.2–0.3× pause damage → max(3,000, 0.125% × largest pool), cap 10,000 | `python3 feature_sim.py`; `python3 feature_sim_rounds.py` |

## Honesty notes

- Every elasticity, regime multiplier and attack-model constant in the
  scripts is an **illustrative assumption**, labelled as such in the code
  and outputs. The simulations eliminate extremes and rank options under
  stated assumptions; they are not market data. The plan says exactly this
  in its §3.2 limitation.
- Two figures in the plan are public-record facts, not model outputs (the
  Zcash and Deep Funding pool sizes, and Seer's measured fee revenue);
  they are marked as such in the table above.
- The reference contract is a readability-first sketch of the plan's §2
  accounting rules. It is unaudited and has never been deployed.
