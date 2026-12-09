# Futarchy Replay — Foreguild's adoption rules, re-run on two real Seer markets

**Headline (honest, and partly unflattering):** on the only two completed
GnosisDAO futarchy markets Seer has run, final-window TWAP margins were
**0.5–2.4 percentage points**. Our **base regime** (5-day TWAP, 1%
materiality) reproduces one real outcome and misses the other by 0.35 pp.
Our **strict regime** (7-day TWAP, 5% materiality) **would have rejected
both proposals — both of which were actually approved.** The 5% strict
materiality bar sits above every margin these real markets ever produced.
And the manipulation protection in both regimes turns out to rest almost
entirely on the liquidity floor being *real*: at the depth and flow
actually observed in the final windows, flipping either market's verdict
would have cost between **$63 and $3,233** — while the same attack priced
against floor-level liquidity costs $82k–$136k. The floor is the security
parameter; the TWAP parameters are secondary.

All numbers below are computed from on-chain data reconstructed by
`replay/replay_fetch.py` and evaluated by `replay/replay_eval.py`
(stdlib-only Python; raw data under `replay/data/`, full machine output in
`replay/results.json`).

---

## 1. Method

**Markets.** GIP-145 (Seer's advisory futarchy pilot, $100k temporary
liquidity; proposal `0x45e1064348fD8A407D6D1F59Fc64B05F633b28FC`) and
GIP-143 (karpatkey termination question; `0xa28614aa999117C555757D56A8178F271C24d7BA`).

**The indexer could not deliver the tape.** The scout assumed the Eidos
API's `engine-trades` endpoint paginates via a position cursor. It does
not: ~40 parameter variants were probed and the endpoint re-serves the
newest 2,000 trades every time; its OpenAPI spec documents no cursor, and
the production client builds the URL without one (the payload's
`position` field is an intra-block event index, not a cursor). The newest
2,000 GIP-145 trades are, in any case, all post-close arbitrage by a
single bot — none of the decision window is in the served page.

**So the tape was reconstructed from chain logs instead.** The two
conditional pools per market were identified from the API trades' own
transaction receipts, then every `Swap` log was pulled from Gnosis Chain
RPC over the market's full block span and decoded (signed amounts,
execution price, post-trade marginal price from `sqrtPriceX96`). Block
timestamps come from fetched anchor blocks (first swap block per
250-block bucket) with linear interpolation between them — Gnosis has a
regular 5 s slot time, so interpolation error is seconds to ~a minute.
sDAI→USD conversion uses on-chain `convertToAssets` anchors.

**Pool identification is evidence-based, not name-based.** GIP-143's
sample transactions touch a third pool belonging to a *different*
proposal whose tokens carry the same YES/NO naming. Pools are therefore
accepted only if a decoded receipt swap price-matches an API trade of the
same option within 2%. This filter selected exactly the two real pools
for both markets and rejected the foreign one.

**Decision window.** A futarchy TWAP is read when price discovery ends,
so windows end at each market's *effective close* (its last trade). The
index's `closesAt` field is unusable as a read point — for GIP-145 it
pre-dates 30,801 of 30,805 trades (the market traded another month, to
its end-of-February question deadline); for GIP-143 it is null. The
`closesAt` variant is still computed and reported as a sensitivity.

## 2. Validation — the reconstruction reconciles with the indexer

| | GIP-145 | GIP-143 |
|---|---|---|
| Chain swaps in the two GNO pools | 30,805 | 12,665 (pass 6,358 + fail 6,307) |
| Indexer count, same categories | 30,805 | 12,665 (pass 6,358 + fail 6,307) |
| Indexer headline count (all categories) | 30,805 | 19,091 |
| Price agreement on overlapping trades | median err **0.008%**, p95 0.013% | median err **0.008%**, p95 0.017% |

GIP-143's headline 19,091 additionally counts auxiliary-pool flow that
carries no GNO price signal and is correctly excluded from a TWAP tape:
pass-currency 2,680 + fail-currency 3,684 (outcome-token/sDAI conversion
pools) and pass-company 45 + fail-company 17. Category-for-category, the
reconstruction matches the indexer exactly on both markets.

## 3. The markets' real stats

| | GIP-145 | GIP-143 |
|---|---|---|
| Question | approve the futarchy pilot itself | terminate karpatkey's mandate |
| Trading span | 9 Jan – 16 Feb 2026 | 16 – 28 Nov 2025 |
| Trades (GNO pools) | 30,805 | 12,665 |
| Indexer volume (all categories) | $119,923 | $241,506 |
| Traders | 8 | 22 |
| Actual outcome | **approved** (payouts 1/0) | **approved** (payouts 1/0) |
| Final-5-day volume (GNO pools) | $9,130 | $49,445 |

Two structural facts matter for everything below: activity in GIP-145's
final window had collapsed (five days totalling $9,130, much of it one
arbitrage bot's two-legged transactions), and GIP-143 had a near-dead day
($63 of volume) inside its final window.

## 4. Test results

### (a) Base regime — final-5-day TWAP, adopt iff pass ≥ fail × 1.01

| | TWAP pass | TWAP fail | Ratio | Verdict | Actual |
|---|---|---|---|---|---|
| GIP-145 | $129.00 | $126.00 | 1.0238 (+2.38 pp) | **ADOPTED** (1.38 pp clear) | approved ✓ |
| GIP-143 | $130.80 | $129.97 | 1.0065 (+0.65 pp) | **NOT ADOPTED** (0.35 pp short) | approved ✗ |

### (b) Strict regime — final-7-day TWAP, adopt iff ratio ≥ 1.05

| | Ratio | Verdict | Actual |
|---|---|---|---|
| GIP-145 | 1.0241 (+2.41 pp) | **NOT ADOPTED** (2.59 pp short) | approved ✗ |
| GIP-143 | 1.0049 (+0.49 pp) | **NOT ADOPTED** (4.51 pp short) | approved ✗ |

The strict regime's 5% materiality is calibrated above the entire
observed range of real Seer-market margins (0.49–2.41 pp). Applied
historically, it functions less as an anti-manipulation bar than as a
standing veto on ordinary proposals.

### (c) Liquidity floor — $100k base floor, time-weighted minimum, fail-waiting

Depth is not observable from a trade tape (no reserve history), so two
labelled proxies are reported. **Assumption (proxy A):** depth = daily
volume ÷ turnover, turnover ∈ {0.15, 0.25}/day (the security model's own
range). **Assumption (proxy B):** per-swap impact-implied depth,
|Δquote| ÷ relative marginal-price move, window median.

| | Proxy A (worst day) | Proxy B (median) | Base floor $100k | Strict floor |
|---|---|---|---|---|
| GIP-145 | $1,161–$1,936 | $39,232 (n=3,096) | **NOT MET** (both proxies) | $3.0M (30× the $100k stake): **NOT MET** |
| GIP-143 | $252–$420 | $620,314 (n=5,247) | **MET by B only** | $250k: **MET by B only** |

Under our own fail-waiting rule, GIP-145 — the pilot Seer actually ran
with $100k of supplied temporary liquidity — would have been held
waiting in its final window. For GIP-143 the two proxies disagree by
~1,500×, which is itself the finding: **tape data alone cannot decide
the floor question**; the floor must be measured from pool reserves at
runtime, not inferred after the fact.

### (d) Manipulation counterfactual — inherited linear cost model

Model (from `security-test.md` §1, reused unchanged): cost = F·δ/2, where
δ is the relative TWAP-ratio move needed to flip the observed verdict and
F is window flow — taken three ways: observed flow, and turnover × L ×
days at floor/proxy depth L. Reference gains: $25k / $100k.

| | δ to flip | Cost @ observed flow | Cost @ floor-level L | Cost @ proxy-B L |
|---|---|---|---|---|
| GIP-145 base | 1.38 pp | **$63** | $518–$863 (L=$100k) | $203–$339 |
| GIP-145 strict | 2.59 pp | **$173** | **$81,630–$136,051** (L=$3.0M, 14-day hold) | $1,068–$1,779 |
| GIP-143 base | 0.35 pp | **$88** | $133–$221 (L=$100k) | $824–$1,373 |
| GIP-143 strict | 4.51 pp | **$3,233** | $11,851–$19,752 (L=$250k, 14-day hold) | $29,406–$49,010 |

At observed flow, flipping any verdict costs 0.1–13% of the smaller
reference gain. The strict regime only prices an attacker out (>$80k)
under the counterfactual where its $3.0M floor liquidity *actually
exists* — on the real market, observed depth was ~1.3% of that floor.
One cell does clear the bar on observed data: GIP-143 strict at proxy-B
depth ($29k–$49k vs a $25k gain), because its δ (4.51 pp) is large.

## 5. What this proves, and what it does not

**Proves (chain data, cross-validated against the indexer):**
- The base regime's mechanics run end-to-end on real market data and
  reproduce one of two real outcomes; the strict regime's 5% materiality
  exceeds every final margin real Seer markets have produced.
- Final-window flow collapse is real and is the dominant security fact:
  manipulation cost is a function of *live* depth, and live depth in
  these markets fell one to two orders of magnitude below floor levels
  exactly when the TWAP was being read.
- Indexer metadata (`closesAt`) cannot be trusted as a decision-read
  timestamp; a replay — or a production reader — must derive the window
  from the tape itself.

**Does not prove:**
- *Exact historical depth.* No reserve history was reconstructed; both
  depth figures are labelled proxies, and on GIP-143 they disagree by
  ~1,500×. Floor verdicts are therefore stated per-proxy, never merged.
- *That the strict regime is wrong in general.* The sample is two
  markets, both low-stakes advisory questions that passed. A 5% bar may
  be right for high-value spending proposals; the replay shows its cost
  (it would have vetoed both real approvals), not that the cost is never
  worth paying.
- *Exact manipulation costs.* The linear F·δ/2 model is inherited from
  the security test for comparability; it ignores order-book shape,
  arbitrage response, and the attacker's exit. Treat the figures as
  order-of-magnitude comparisons between regimes, not predictions.
- *Clean price discovery.* GIP-145's late flow is dominated by a single
  arbitrage bot; the final margins partly reflect mechanical arbitrage
  against the resolution, not informed trading. The replay measures the
  rules against the market as it was, bot included — which is the
  honest test, since a production rule would face the same tape.

## 6. Reproduce

```bash
cd replay
python3 replay_fetch.py   # Eidos index + API tapes; chain-log reconstruction
python3 replay_eval.py    # writes replay/results.json, prints the full report
```

Both scripts are stdlib-only. Fetched logs and block-timestamp anchors
are cached under `replay/data/`, so re-runs are incremental; a cold run
needs only public Gnosis RPC endpoints and the keyless Eidos API.
