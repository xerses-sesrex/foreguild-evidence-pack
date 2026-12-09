# Foreguild — Red-Team Report

**Adversarial security testing of the Foreguild FAO mechanism design**
Standalone English edition of the security battery of 9 Dec 2026 and its
three-round re-test. All figures are outputs of `simulations/security_sim.py`,
`simulations/security_sim_rounds.py`, and `simulations/security_sim_s4c_variants.py`
— re-run and verified in this pack (`output/`). No figure has been altered in
translation.

## Scope and method

The target is the mechanism design of the Foreguild operating plan (no
contracts existed at test time): futarchy trade manipulation, metric gaming,
assessment-layer attacks, auditor and guardian abuse, escrow/sponsor attacks,
and the oracle layer.

**Method — worst case by construction.** Unlike the feature tests, the
security battery uses attacker-favourable assumptions as the *base* case
(thin honest flow, cheap gas, contingent-bribe contracts), not as an edge
case. Every constant not taken from the design documents is labelled an
assumption in the simulation code. Verdict scale:

- **HELD** — attack cost exceeds gain with margin under worst-case assumptions.
- **ADJUST** — a concrete parameter or specification change closes the gap.
- **HOLE** — no parameter fix exists; the design itself must change.

After the first battery, the full test was **re-run in three rounds** with
assumptions jittered ±25–50% (round 2 deliberately attacker-favourable) and
fresh Monte Carlo seeds. Each vector was checked twice per round: (a) does
the original verdict direction still stand, and (b) does the proposed
mitigation still meet its target? Mitigations that failed received a
*second correction*, recorded in §11. A parameter was locked only if its
defence held in all three rounds.

## Verdict summary

| # | Attack | Verdict |
|---|---|---|
| 1a | End-of-window TWAP sniping + execution re-verification gap | **ADJUST** |
| 1b | Liquidity-floor faking (wash depth) | **ADJUST (severe)** |
| 1c | Manipulation of security-parameter proposals (base regime) | **ADJUST** |
| 2 | FGCF-365 fee wash & front-loading | **HOLE** |
| 3 | Triage market pump-and-dump | **ADJUST** |
| 4a | Juror bribery | **ADJUST** |
| 4b | Assessor model poisoning (clean-label) | **ADJUST** |
| 4c | Applicant↔assessor collusion inside slashing tolerance | **ADJUST** |
| 4d | Sigma-recalibration gaming | **ADJUST** |
| 5a | Auditor base-pay farming | **ADJUST** |
| 5b | Objection griefing — escrow freeze | **ADJUST** |
| 6a | Repeated pause griefing | **ADJUST (light)** — economics HELD |
| 6b | Pause killing TWAP measurement / escrow release | **ADJUST (light)** |
| 6c | Guardian + manipulator collusion: fake pause ratification | **ADJUST (severe)** |
| 7a | Cancellation-refund evasion (information harvesting) | **ADJUST** |
| 7b | Rubric capture by sponsor-operator | **ADJUST** — high residual |
| 7c | Fake-winner Sybil applications | **ADJUST** |
| 8a | Reality.eth bond-escalation war | **ADJUST** |
| 8b | Kleros bribery | **HELD** (conditional on 8a) |

One HOLE was found (§2). The most dangerous attack overall is the
**FGCF-365 fee wash (§2)** — it targets the root metric on which every
governance market settles, at near-zero cost under the accounting rules as
first drafted.

---

## 1. Trade manipulation in the futarchy markets

The earlier adoption test had shown the locked spending regime (5%
materiality, 7-day TWAP, 7-day delay, floor max($250k, 20× the budget
line)) yields attack costs of 1.05–2.20× the gain. These three attacks go
after the assumptions around that result.

### 1a. End-of-window TWAP sniping + the execution re-verification gap

Two questions. (i) Is concentrating distortion at the tail of the TWAP
window (a spike) cheaper than sustaining it? (ii) Does the 7-day execution
delay actually add attack cost?

**Results.** (i) In the inherited linear-flow model, attack cost is
*invariant* to the distortion's shape: holding 7 days × 5%, spiking 1 day
× 35%, and spiking 2 days × 17.5% all cost exactly **$13,125** at a $500k
floor. TWAP is genuinely snipe-neutral — and the linear model is generous
to the attacker (in a convex AMM, spikes cost more), so the invariance is
a safe conclusion. (ii) The delay adds cost *only if the price must still
hold / be re-tested at execution* — and the blueprint did not say so.
Without re-verification, attack cost on every budget line falls to
**0.53–0.66× the gain** ($10k line: $6,562; $25k: $13,125; $50k: $26,250);
with re-verification (14-day hold): **1.05–1.31×**. Half the spending
regime's protection rested on one unwritten sentence.

**Verdict: ADJUST.** Write it explicitly: a spending proposal's adoption
*lapses* if, at execution (after the 7-day delay), the short TWAP / running
price is below the adoption threshold — equivalent to extending the
measurement window through the delay. Without that sentence, the delay is
decorative.

### 1b. Liquidity-floor faking (wash depth)

The floor is measured from combined pool depth — but nothing on-chain
distinguishes the attacker's own liquidity from honest liquidity. Model:
the attacker supplies the shortfall themselves (cost = capital opportunity
cost, 6%/yr over 14 days) and real attack cost is computed only against
the *honest* liquidity that actually trades against them.

**Results.** For a $25k budget line (nominal floor $500k): if honest
liquidity is only $20k / $50k / $100k, total attack cost (faking +
manipulation) is **$2,155 / $3,661 / $6,171 = 0.09× / 0.15× / 0.25× the
gain**. Faking a $500k floor costs only ≈$921–1,105 of opportunity cost.
Wash *volume* is irrelevant (the floor is depth, not volume) — the fatal
point is that the attacker's own depth does not trade against the
attacker. A nominal floor gives false comfort precisely in young markets
where honest liquidity is thinnest.

**Verdict: ADJUST (severe).** Mitigation package: (i) the floor is
measured as the **time-weighted minimum liquidity across the whole
measurement window plus delay**, not a snapshot — faking then requires
locking capital publicly for weeks; (ii) execution re-verification (§1a)
is computed against the liquidity actually present at execution; a
proposal **fails-waiting** (max 30 days) if real liquidity is below the
floor, instead of passing on fictitious liquidity; (iii) protection
claims in the final plan are stated against honest-liquidity scenarios,
not the nominal floor. Acknowledged residual: a patient attacker can
still pre-position capital — the mitigation raises its cost, exposure
duration, and visibility; it does not eliminate it.

### 1c. Manipulation of security-parameter proposals

The design splits proposals into parameter proposals (base regime: 1%
materiality, 5-day TWAP, $100k floor) and spending proposals (strict
regime). But some "parameter" proposals change the *security parameters
themselves* — the guardian bond formula, the slashing formula, the floor
multiplier, the delay length, the registry/netting rules. Such a proposal
does not move FGCF directly (fundamental anchor g = 0), so the anchor
that protects ordinary parameter proposals is absent, while the gain is a
weakened defence for other attacks.

**Results.** Base-regime attack cost at g = 0 is only **$375** (turnover
0.15) to **$625** (turnover 0.25). Target gains: weakening the guardian
bond ($6,338 per pause), weakening the slashing formula (opens ≈$21,000/yr
of collusion, §4c), removing netting (opens the §2 wash, ≈$47,000 per
$50k position), shortening the execution delay ($25,000) — cost/gain
ratios of **0.01–0.06×**. Under the strict regime with $25k of value at
risk, an attack cost of $26,250 closes all of them.

**Verdict: ADJUST.** Classify any proposal touching a security parameter
(closed list: guardian bond formula, slashing formula and thresholds,
floor multiplier, TWAP/delay lengths, registry and FGCF accounting rules,
the fee band) as **constitutional**: strict regime mandatory (5%
materiality, TWAP 7 days + 7-day delay, floor max($250k, 20× the value at
risk)), where value at risk is the modelled damage of the parameter change
itself.

## 2. FGCF-365 metric gaming — fee wash & front-loading

**Attack mechanism.** The metric's first-draft definition counted sDAI
*entering* the Treasury as service fees from registered engagements. The
cancellation rule refunded the percentage fee in full if the sponsor
cancelled before markets were created. While inflows are counted gross at
funding time, a sponsor can: register an engagement → fee enters (counted
in FGCF) → cancel → fee returned in full → repeat. A sponsor with a *real*
engagement does not even need a fake pool: it cycles its own engagement
funding before launch. The only existing defence — refund netting — was
an *unlocked proposal* in the fee model, not part of the blueprint.

**Results.** One Zcash-scale cycle inflates FGCF by **$117,900** at a cost
of **$2,958** (3-day capital-lock time value + gas); Deep Funding scale:
Δ $7,500 for $181. Three cycles: Δ $353,700 (a 3.82× multiplier on honest
FGCF of $125,400) for $8,874. The attacker's break-even stake is only
**≈$3,031–3,146** — any small YES position bought at fair prices profits
from the inflation (modelled example: a $25,000 stake → ≈$23,505 profit
per Zcash cycle). The front-loading variant (pulling a real engagement
forward by 6 months) yields the same Δ for the time value of the fee alone
($3,537), because FGCF-365 measures only the first 365 days.

**Verdict: HOLE.** No parameter (floor, TWAP, materiality) patches this —
the accounting definition is wrong: the metric counted money that *passed
through*, not money that *stayed*. The required design change, all three
parts together:

1. **Mandatory refund netting** (promote the fee-model proposal to a
   locked rule): every refund to the same sponsor on the same engagement
   reduces that engagement's FGCF contribution.
2. **Settlement accounting:** a fee counts toward FGCF only when its
   engagement **closes** (final assessment / escrow release), not at
   funding. A wash cycle must then actually run a full selection process,
   and its cost becomes the full fee ($117,900 per Zcash-scale cycle) —
   above the profit at any realistic stake (break-even > a $125,400
   position in markets with $100k–$1M floors). Settlement accounting also
   closes front-loading: a fee settling after day 365 does not count.
3. **Cancelled engagements never contribute FGCF**, at any cancellation
   stage.

With all three, §2 drops to HELD; without them, this is the cheapest
attack on the most foundational part of the whole design — every futarchy
market redeems against this number. (The fix is verified in §10 below,
and is implemented in the reference contract in `contracts/`.)

## 3. Triage market attacks (Opportunity Markets grammar)

**Mechanism.** The blueprint set "the market price is the ranking" with no
temporal definition. An applicant pumps their own application's token (or
buries a rival's) to enter the full-assessment slots.

**Results.** If the ranking is read as a snapshot, a snipe is cheap: at
application-market depth L = $10k and 100% distortion, the snipe costs
only **$2,071** (CPMM model) — breaking through the EV of a $25k award
($5,000) and a $100k award ($20,000) at P(win | shortlisted) = 20%
(assumption). Reading the ranking as a TWAP over the whole triage window
(5 days, assumption) raises the cost to $6,250 in the same cell — enough
for small awards (EV $720) but still breakable for large awards in
shallow markets. Burying a rival is symmetric in cost.

**Verdict: ADJUST.** (i) Triage ranking = **price TWAP over the whole
triage window**, never a snapshot. (ii) Minimum application-market depth
**scaled to the engagement pool** (a shallow application market on a
large-pool round is a pump invitation; the minimum depth is stated as a
fraction of the pool, not a fixed number — the fraction is fixed in the
re-test, §11.3). (iii) Slot allocation is not pure top-N by price: mix a
weighted lottery drawn from the top 3× slots of candidates (proposed 70%
TWAP ranking / 30% lottery) — pumping to rank 1 no longer guarantees
entry, and burying one rival no longer erases their chance. Residual: for
very large awards, TWAP pump cost stays below EV — the mitigation raises
cost ≈3×, it does not erase it; recorded as an open risk.

## 4. Assessment-layer attacks

### 4a. Juror bribery

**Mechanism.** The juror subset is random, but the blueprint did not
specify panel size per file, assignment anonymity, or how verdicts are
collected. In a naive configuration (small panel, assignment known before
the verdict, verdict provable to the briber), a contingent bribery
contract in the Dark DAO style — paid only if the outcome flips — makes
the bribe cost almost pure expected value.

**Results.** With a $250 bribe per juror (5× the $50 juror pay,
assumption) and flip efficacy 0.7: expected bribe cost is only **$16–236**
across all combinations of N (98/500/2,000) × panel (1/3 jurors), against
expected gains of **$1,566–47,143** — ROI of **50–400×**. Enlarging the
panel to 3 jurors barely helps (a majority of 2). What reverses the
picture is not panel size but receipt-freeness: if verdicts are collected
commit-reveal, **with no way for a juror to prove how they voted**, a
contingent bribe cannot be enforced; the attacker must pay the whole
juror pool up front (assumption: 30 jurors × $250 = $7,500 per attempt,
no guarantee) — EV turns negative for a $25k award (expected gain $4,970
at N=500) and is heavily compressed for $100k.

**Verdict: ADJUST.** Mandatory panel specification: (i) ≥ 3 jurors per
file, median aggregation; (ii) juror assignment anonymous until all
verdicts are locked; (iii) commit-reveal, receipt-free (a juror obtains
no individual proof of their verdict that can be sold to a briber);
(iv) a juror bond, slashed for extreme outlier verdicts against the panel
on the same file. Without this specification, the assessment layer rests
on the honesty of the cheapest actor in the system. (Bond size fixed in
the re-test, §11.4.)

### 4b. Assessor model poisoning (clean-label)

**Mechanism.** The assessor model is trained on juror verdicts over the
subset. The attacker submits many engineered applications that *look
strong* (jurors honestly score them high — clean labels) and share
features with their own weak target file; the model learns those features
as a quality signal and over-prices the target. This is not label noise —
ordinary holdout validation does not catch it, because the poison files
are legitimately labelled "good".

**Results.** Reaching a 15% poison share of the training subset
(assumption: threshold for a +30% shift in the target's win probability)
costs **$1,102** at N=98 (15 submissions), **$5,625** at N=500 (75), and
**$22,500** at N=2,000 (300) — against gains of $7,500 (a $25k award) /
$30,000 (a $100k award). Small engagements — exactly the Deep Funding
anchor at N=98 — are the most fragile: the attack profits 6.8× even on a
$25k award.

**Verdict: ADJUST.** (i) Cluster influence cap: one feature/entity cluster
may hold at most 5% of training weight — forcing the attacker to spread
across ≥ 3 genuinely different feature profiles (assumption: cost ×3 →
$3,307 / $16,875 / $67,500; kills the attack on a $25k award at every N).
(ii) Juror holdout validation retained (catches label poison, complements
(i)). (iii) Per-entity submission caps per engagement. Residual: a $100k
award at large N stays thinly positive after mitigation — recorded openly.
(The 5% cap itself failed the re-test and was corrected to 1% — §11.5.)

### 4c. Applicant↔assessor collusion inside slashing tolerance

**Mechanism.** The locked slashing test (MAD > 8.7 OR |bias| > 3.8 on a
random audit of k=40) catches laziness and large bias. The question: can
a colluding pair inflate a *small fraction* of files by just enough to
blend under the thresholds — by construction?

**Results (Monte Carlo).** Yes, against random audit alone. At collusion
fraction f=5% × +15 points shift, random-audit detection is only **3.0%**
per round; f=5% × +30: 19.3%; f=10% × +15: 10.2%; f=10% × +30: 55.7%. The
slash required to make collusion EV-negative with random audit alone
reaches ≈$131k (derived: $15,000 gain / 11.5% annual catch probability in
the worst cell) — unrealistic against assessor economics. But a
**targeted** audit — the 20 files with the largest |assessor − model|
deviation, with its own calibrated threshold (20.6 points; honest
false-flag rate 0.10%) — raises combined detection to **56.7% / 100% /
95.5% / 100%** per round (96.5–100% per year), because colluded files sit
exactly in the deviation tail. The required slash on the combined package
falls to **$15,000–30,000** per proven violation (= annual gain / annual
catch probability ≈ 1.0× the gain — slash at least the gain, stated as a
formula).

**Verdict: ADJUST.** Two-tier audit becomes the specification: random
k=40 (locked; catches laziness/coarse bias) + targeted k=20 on the
largest deviations (separately calibrated threshold, recomputed from
actual data). The assessor slash size — which the blueprint had not set —
is written as a formula: slash ≥ modelled gain / P(caught within a year
under the combined audit package). (The targeted statistic itself was
replaced in the re-test — §11.6.)

### 4d. Sigma-recalibration gaming

**Mechanism.** The feature re-test correction set slashing thresholds as
a formula over *measured* honest sigma, with mandatory recalibration. The
dark side: if sigma is estimated from assessors' own behaviour, an
attacking assessor can behave noisily (high variance, no bias) during the
calibration period to inflate sigma — bias thresholds scale with sigma,
so the tolerance widens with it.

**Results.** If the attacker controls share q of the calibration
observations, estimated sigma rises from 8.0 to 8.58 (q=5%), 10.58 (25%),
12.65 (50%), 16.00 (100% — the attacker's own per-assessor sigma); the
bias threshold rises with it, 3.8 → 4.08 / 5.03 / 6.01 / 7.60 points. As
q → 1 the attacker buys **+3.8 points of free bias room — exactly the size
of the original threshold** — before starting to collude inside it.

**Verdict: ADJUST.** (i) Sigma is estimated from **inter-juror dispersion
on the same files** (jurors are the ground truth; assessors never touch
this number), not from assessor divergence. (ii) A robust estimator
(median/MAD-based) with per-assessor winsorisation. (iii) A threshold
floor: a recalibrated threshold may not widen beyond 1.25× the launch
calibration without a constitutional proposal (§1c).

## 5. Auditor-layer abuse

### 5a. Base-pay farming

**Mechanism.** The feature-test corrections locked a $58/audit base pay
so honest auditor EV survives — but a base paid for "a completed audit"
with no quality gate is a faucet: a low-effort audit (agent compute,
assumption $8) claims the same base as an honest audit ($40).

**Results.** EV per audit — no gate: farmer **+$50**, honest +$18. If
farmers take 50% of the 188 year-1 audits, farming rent is **$4,700/yr**
from the $12,440 pool while displacing half the honest audit coverage
(the real damage is uncaught errors, not just the money). A validation
gate alone (base paid only if the audit score lands within consensus
tolerance; assumed pass rates: low-effort 37%, honest 95%): farmer +$13,
honest +$15 — not enough. Gate + an audit stake of 3× the base ($174,
forfeited on validation failure): farmer **−$96**, honest **+$6** (before
the $100 win bonus and its EV) — the only combination that flips the
farmer without killing the thin honest EV left by the earlier correction.

**Verdict: ADJUST.** (i) Base pay is validation-gated as above. (ii) An
audit stake of $174 (3× base) per claim. (iii) Audit assignment is
**randomised by the system**, not self-selected by the auditor (prevents
harvesting easy files), plus a per-auditor per-epoch audit cap. (The
re-test later re-indexed the base and cut the stake to 1× — §11.7.)

### 5b. Objection griefing — holding escrow release

**Mechanism.** Escrow releases only after the audit window closes with no
prevailing dispute, or Reality.eth finalises. A pending objection — even
one that eventually loses — freezes release while the dispute runs. The
objection bond can be as small as $25 (assumption, Gnosis); the
attacker's gain model is extortion ("pay me to withdraw") or sabotage of
the sponsor's schedule.

**Results.** Time-value damage at 6%/yr: freezing one $50k award for 90
days = $740; one $350k engagement = $5,178; **the whole $5.87M pool =
$86,844** — griefing leverage of **3,474×** against a $25 bond in the
original configuration (single-gate release for the whole pool).

**Verdict: ADJUST.** (i) **Per-award release isolation:** an objection
freezes only the disputed award/file; the rest releases on time — maximum
damage per objection falls from $86,844 to $740 in the example above.
(ii) An objection-bond floor of **max($100, 2% × the disputed value)** →
coverage ≥ 1.35× the 90-day damage on every row of the table. (Raised to
3% in the re-test — §11.8.)

## 6. Guardian abuse

### 6a. Repeated pause griefing

**Results.** With the locked bond (max(3,000 sDAI, 0.125% × largest
running pool), capped at 10,000), bond coverage of per-pause damage is
**1.11–17.34×** across all scenarios × both condition rounds (worst:
Zcash + delayed launch under round-2 conditions, 1.11×). In pure economic
terms an unratified pause always costs the guardian more than the damage
it causes — this part is **HELD**. The gap is not a number: the blueprint
has no **strikes or cooldown** rule. A guardian (or a leaked guardian key)
willing to burn bonds repeatedly never loses its seat; nothing revokes
the key.

**Verdict: ADJUST (light).** Add: 2 unratified pauses within 90 days
automatically trigger a guardian key-rotation proposal, and a 14-day
cooldown per guardian seat between pauses.

### 6b. Pause killing a TWAP measurement / escrow release

**Textual analysis.** The blueprint limits pause to "halting new market
creation + new spending". A running proposal's TWAP clock, the execution
delay, dispute windows, and escrow release are **not** included — so a
well-timed pause, by itself, cannot kill a running measurement or hold
escrow. But this holds only if the implementation obeys the text
literally; the blueprint does not write it as an explicit non-effect, and
"new spending" reads loosely enough to cover execution of an
already-adopted budget line (which would hand the guardian a de facto veto
over adoptions — interacting with §1a).

**Verdict: ADJUST (light).** Write the non-effects list explicitly in the
specification: pause does not stop, pause, or reset TWAP clocks,
execution delays, Reality.eth dispute windows, or escrow releases;
execution of an already-adopted line is not "new spending".

### 6c. Guardian + manipulator collusion: fake ratification

**Mechanism.** A pause that the market **ratifies** within 7 days does
not burn the bond. Ratification is a market decision — and if it runs
under the *base* regime, faking ratification costs the same as a g=0
base-regime attack: **$375–625**. A guardian colluding with a market
manipulator obtains unlimited free pauses: bond saved + damage caused, at
no cost.

**Results.** Value saved per cycle (bond + round-2 damage) = $5,509
(Deep Funding + launch) and **$13,930** (Zcash + launch) — collusion
leverage of **8.8–14.7×** and **22.3–37.1×** over the fake-ratification
cost. This is the cheapest lever for nullifying the entire guardian-bond
regime that two feature-test rounds had repaired. Under the strict regime
with value at risk = bond + estimated damage (floor max($250k,
20× $13,930) = $278,590), fake ratification cost rises to **$14,626 =
1.05× the value** — the collusion dies even in the worst case.

**Verdict: ADJUST (severe).** Pause ratification must run under the
**constitutional/strict regime** (§1c): 5% materiality, TWAP 7 days +
delay, floor max($250k, 20× (bond + estimated pause damage)). The default
without ratification stands: the bond burns.

## 7. Escrow & sponsor attacks

### 7a. Cancellation-refund evasion (information harvesting)

**Mechanism.** The cancellation rule retained the percentage fee pro-rata
to the *fraction of files assessed*. But most of what a sponsor buys is
INFORMATION — and triage prices + assessor prices are public while
assessment runs, so the ranking signal is delivered far earlier than the
work completes. A rational sponsor cancels mid-way, pays a fraction of
the work, then distributes off-platform using the harvested ranking.

**Results.** At Zcash scale (percentage fee $117,400), with assumed signal
completeness of 65%/85%/95% at f = 0.4/0.6/0.8: cancelling at f=0.6
harvests **85% of the product for 60% of the price — saving $46,960**; at
f=0.4 it saves $70,440 for 65% of the signal. The Treasury does not lose
directly (direct costs are covered); what leaks is revenue and fairness
between sponsors.

**Verdict: ADJUST.** Lock retention to **information milestones**, not
work fractions: once the juror subset verdict publishes (the model goes
live — assumed ≈ f=0.35 on the timeline), percentage-fee retention is
**100%**; before that milestone, pro-rata as now. The pool still returns
minus distributions. Post-milestone evasion saves $0; Treasury check:
direct costs covered at the milestone ($20,450) are far below the retained
fee ($117,400).

### 7b. Rubric capture by the sponsor-operator

**Mechanism analysis (not simulated — no honest quantitative model exists
for it; stated as-is).** The sponsor writes the brief; the Spec Agent
turns it into a rubric. If the sponsor is in fact an operator managing
third-party money (a DAO/foundation pool), it can collude with its puppet
"winner": the rubric is written so only the puppet can satisfy it,
Foreguild's assessment lends a stamp of legitimacy, escrow pays the
puppet, and the pool drains "legitimately". The potential gain is the
largest on the whole attack surface: **the pool itself** (up to $5.87M at
Zcash scale). Available mechanism defences raise cost and make capture
*visible* rather than impossible: (i) the rubric is published and passes
a **challenge window of ≥ 7 days before funding** — challenges via a
Reality.eth bond; (ii) a **match-concentration flag**: a rubric measurably
satisfiable by fewer than 3 plausible entities from the applicant universe
requires independent spec review before it may be funded; (iii) the Spec
Agent is assigned by rotation/market — not chosen, and not dismissable by
the sponsor, for that engagement.

**Verdict: ADJUST — with high residual explicitly acknowledged.** The root
is a principal–agent problem outside Foreguild (pool owners choose their
own operator); no Foreguild design can prove from inside that a rubric is
"honest". What the mechanism can do is (i)–(iii) above, and the final plan
must state the risk as it is: Foreguild sells a selection process, not a
guarantee of sponsor honesty.

### 7c. Fake-winner Sybil applications

**Mechanism.** With no application deposit, one actor submits many
agent-generated applications to capture award share and flood triage
(synergy with §4b).

**Results.** In an N=98 round, average award $25k (assumption), per-Sybil
award-worthiness probability 2%: capture EV is $12,500 / $25,000 / $50,000
for 25/50/100 Sybils. Attacker net EV: no deposit **+$11,250 / +$22,500 /
+$45,000**; a $250 deposit (forfeited on 80% eligibility rejection):
+$6,250 / +$12,500 / +$25,000; a $500 deposit: still +$1,250 / +$2,500 /
+$5,000; a $500 deposit **+ 95% cluster/dust rejection**: **−$625 /
−$1,250 / −$2,500** — the only combination that flips EV.

**Verdict: ADJUST.** Application deposit = **max($250, 2% × the
engagement's average award)** (=$500 in the example), fully refunded if
the application passes the eligibility gate, forfeited if rejected as
spam/dust; near-duplicate cluster rejection must reach ≈95% effectiveness
against clustered Sybils (triage price below the dust threshold for the
whole window = rejected). The same deposit raises §4b's capital cost,
though it does not punish poison files that pass eligibility. (Deposit
raised in the re-test — §11.9.)

## 8. Oracle layer

### 8a. Reality.eth bond-escalation war

**Mechanism.** FGCF resolution is submitted as a Reality.eth question;
each new answer doubles the bond, and the answer standing when the window
closes wins (before a Kleros appeal). A deep pocket can always win the
escalation *lockup*; what holds the system is the risk of forfeiting the
bond if Kleros reverses — and the honest side's ability to co-fund
escalation + appeal.

**Results.** At a $50 initial bond, the ladder reaches a $51,200 answer
bond at round 10 with $102,350 total attacker capital locked — cheap
against the gain from flipping a resolution (the whole open interest of
that year's FGCF-referencing futarchy markets, assumed $300k–$1M). The
year-1 dispute reserve is only **$6,220** (fee model): the honest defence
runs out of money around rounds 6–7. At a $1,000 initial bond, the same
ladder demands $255,000 total locked at round 7 and $2,047,000 at round
10 — escalation becomes expensive for the attacker too.

**Verdict: ADJUST.** For FGCF-class questions (one question per year —
it can afford a long window): (i) a minimum initial Reality.eth bond of
**$1,000**; (ii) long per-round answer windows; (iii) a standing
**resolution-defence line** in the Treasury, indexed to futarchy open
interest (proposed ≥ 5% of open interest), funding honest-answer
escalation and Kleros appeal costs — the existing 5% dispute reserve is
not sufficient and must be described as a component of this funding, not
its totality. (Target restated in the re-test — §11.10.)

### 8b. Kleros bribery

**Mechanism & results.** Kleros panels of 3 → 7 → 15 jurors per appeal
(assumed standard pattern); a bribe per juror must cover stake exposure
of $200 + a $50 reward at a 2× risk premium = $500; a majority held across
three rounds costs ≈ **$7,000**. That is cheap in absolute terms — but
FGCF is an **objective** figure, reproducible by anyone from public
on-chain data (the query referenced by the plan). A juror voting against
a re-checkable number looks incoherent to the larger appeal panel, which
can compute the same number. With an assumed P(appeal corrects) of 90% per
round, P(a bribe survives two appeals) ≈ 1% → bribe EV is negative for
gains below **$700,000**.

**Verdict: HELD — with an explicit condition.** The condition is §8a:
honest-side appeal funding actually exists, and the question is filed in
a court with adequate juror stake. Without appeal funding, the verdict
drops to ADJUST, because an unfunded appeal chain never runs. (This is
the one verdict that flipped in the re-test — §11.11.)

## 9. Risk ranking (impact × cheapness × centrality)

1. **§2 — FGCF-365 fee wash (HOLE).** Attacks the root metric on which
   every governance market settles; costs $181–2,958 per cycle against
   inflation of $7,500–117,900; attacker break-even stake only
   ≈$3,031–3,146. The only full design hole in this battery.
2. **§6c — Pause-ratification collusion.** A $375–625 lever nullifies up
   to $7,338 of guardian bond and enables free pause griefing (leverage
   8.8–37.1×). Cheap, quiet, and it cancels two rounds of guardian-bond
   repairs at once.
3. **§7b — Rubric capture.** The largest gain on the surface (the pool
   itself, up to $5.87M of third-party money) and only partly addressable
   by mechanism; the risk is reputational as well as financial.
4. **§1b — Liquidity-floor faking.** The hard-won spending-regime
   protection collapses silently to 0.09–0.25× the gain when honest
   liquidity is thin — and no alarm sounds when it happens.
5. **§4a — Juror bribery on an unspecified panel.** ROI 50–400× in the
   naive configuration; the whole assessment layer rests on the cheapest
   actor in the system until the specification is written.
6. **§1a — Execution re-verification gap.** Half the spending regime's
   protection (1.05× vs 0.53×) depends on one unwritten specification
   sentence.
7. **§1c — Security-parameter proposals under the base regime.** $375 to
   weaken defences worth $6,338–47,000 per use; the opening move for §2,
   §4c, and §6c.
8. **§5a — Auditor farming.** A $4,700/yr faucet looks small, but the
   real damage is erosion of honest audit coverage — the foundation under
   §4c and §5b.
9. **§4c — Low-fraction collusion.** Passes random audit by construction
   (3.0% detection in the worst cell); closed only once targeted audit is
   added.
10. **§3 triage snipe ($2,071 vs $20,000 EV), §7a refund evasion ($46,960
    saved at f=0.6), §5b escrow griefing (3,474× leverage in the original
    configuration)** — all medium impact, all closed by the specification
    changes written in their sections.

**Most dangerous attack: the FGCF-365 fee wash (§2).** It attacks not one
market or one engagement but the number that acts as settlement judge for
the entire governance system — and under the original accounting it costs
nearly nothing for exactly the actor most able to perform it (a large
sponsor cycling its own funding). No other parameter fix in this report
means much while the root metric can be inflated with pass-through money.
The good news: the fix is fully identified (mandatory netting + settlement
accounting + cancelled engagements never contribute), and once all three
are adopted the attack drops to HELD — as the re-test now verifies.

## 10. Re-test, part 1 — does the FGCF fix close the hole?

The fix = mandatory refund netting + fees counted only when the engagement
**closes** (settlement accounting) + cancelled engagements never
contribute. Break attempts were tested one by one, in all three rounds
(round 2 = attacker-favourable jitter: wash capital lock 2 days, honest
FGCF base ×0.6, etc.):

- **Cancel/refund cycles** (including many distinct colluding sponsors
  cycling funds): ΔFGCF = 0 exactly — refunded fees never count, cancelled
  engagements' fees never count. Attacker EV = −capital-lock cost only:
  −$2,958 / −$1,315 / −$4,928 per Zcash-scale cycle (rounds 1/2/3).
  Multi-sponsor collusion changes nothing: netting and settlement operate
  per engagement, not per identity.
- **Timing across the close boundary:** a fee from an engagement closing
  after day 365 does not count toward FGCF-365 (Δ = 0); pulling forward
  the close of an engagement that genuinely ran is not wash — its fee is
  real and retained (it falls into the residual category below).
- **Wash via many small engagements under thresholds:** there is no
  threshold to hide under — a $50k minimum pool applies, and every
  engagement must genuinely close with its fee retained. 79 small
  engagements produce Δ $118,500 at a cost of $118,500 in fees:
  dollar-for-dollar, no longer pass-through money.

**The strongest break attempt found — genuine-fee inflation.** The
attacker runs real engagements to close (fees genuinely retained), holds
a YES position in an FGCF-referencing market, and — so the pool is not
really lost — recaptures the pool through a puppet winner (§7b fraud).
Profit = stake × Δ/base − fee; break-even exactly at stake = the honest
FGCF base:

| Round | Honest FGCF base | Profit at max stake $125k + recapture | Without recapture |
|---|---|---|---|
| 1 | $125,400 | −$376 | −$5,987,900 |
| 2 | $75,240 | **+$77,973** | −$5,987,900 |
| 3 | $175,560 | −$33,954 | −$5,987,900 |

So the fix closes the hole in the sense the original document claimed —
wash (fake Δ from pass-through money) is completely dead — but its
protection against genuine-fee inflation is exactly "the attacker must
stake a position larger than the entire honest annual fee base", and
that protection is thinnest precisely in the launch year and in low-fee
years (round 2). The residual is a different class of attack: it demands
five-digit real fees, a six-digit governance position, and rubric fraud
simultaneously. Its second correction is §11.2.

**Verdict: the wash hole is closed in 3/3 rounds.** The §2 HOLE verdict
itself also stood in all three rounds (without the fix, wash break-even
stake is $839–$7,337 under all conditions).

## 11. Re-test, part 2 — stability and second corrections

**Original verdicts: 18 of 19 stood in all 3 rounds.** The only reversal
was §8b (conditional HELD → bribe break-even fell to $84,000 in round 2,
below a $300k gain). **Mitigations: 6 held in full** (1b, 4d, 6a, 6b, 7a,
8a in deterrent form); the FGCF fix held for its wash target in 3/3 rounds
with one residual correction; **11 needed a second correction** (1a, 1c,
3, 4a, 4b, 4c, 5a, 5b, 6c, 7c, 8b); §7b remains partial by design.

Two failure patterns emerged. (1) *Point calibration without margin*:
mitigations derived exactly at base-case assumptions passed rounds 1 and
3 and failed only in the adverse round — fixed by margins or indexation,
not by changing mechanisms. (2) *Key numbers never written*: three
mitigations (3, 4a, 4b) failed in *all* rounds, including baseline,
because the original document stated them as directions ("depth scaled to
the pool", "a juror bond with slashing", "a 5% cluster cap") without a
number tested at the worst cell. Once tested at the worst cell, the
direction was right but the scale was short by 2–7×. The lesson is
recorded plainly: a mitigation without a number is not a mitigation, only
an intention.

### 11.1 §1a/§1c/§6c — strict-regime floor multiplier: 20× → 30× (or a 21-day hold)

All three share one root: strict-regime protection ratio = turnover ×
multiplier × days × 2.5%. At round-2 turnover (0.10) the locked package
(20×, 14-day hold) yields only 0.70× on all three. Grid search: the
smallest combinations passing all three rounds are **multiplier 30× at a
14-day hold (worst case 1.05×)** or **multiplier 20× with the hold
extended to 21 days (1.05×)**. Recorded honestly: under the first option
the floor for a $50k budget line becomes $1.5M — heavy for a young
governance market; under the second, execution slows by another 7 days.
One of the two levers (liquidity or time) must pay for thin turnover.

### 11.2 §2 residual — position cap in FGCF-referencing markets

Cap the position side of the genuine-fee-inflation residual: **an entity's
net position (including affiliates) in any market settling on FGCF-365 is
limited to ≤ 10% of that market's liquidity floor** (at a $500k floor:
max stake $50k). Residual profit after the cap: −$70,890 / −$39,551 /
−$84,322 (rounds 1/2/3) — negative in all rounds even with full pool
recapture. Equivalent alternative: fees from engagements whose sponsor
holds an above-de-minimis position in a live FGCF market are deferred
from counting until the position closes.

### 11.3 §3 — application-market depth, numbered: L_min = max($20k, 60% × largest award)

The written mitigation (TWAP + "depth scaled to pool" + 70/30 lottery)
failed in all rounds because its scale fraction was never written: at the
documented depth grid ($10–20k) the worst ratios were 0.39×/0.18×/0.62×.
Grid: a 40% fraction (0.71×) and 50% (0.89×) still fail in round 2;
**60% passes (worst 1.06×)**. Correction: minimum application-market depth
= max($20k, 60% × the engagement's largest award), alongside the existing
TWAP and lottery.

### 11.4 §4a — juror bond, numbered: max($500, 3% × largest award)

The written mitigation (commit-reveal receipt-free + panel ≥3 + anonymity
+ bond) failed in all rounds at the worst cell (N=98, $100k award): bribe
ROI 3.14/4.33/2.53 — because the bond size in item (iv) was never written,
leaving the attacker's upfront cost at pool × bribe only. Grid (required
bribe = multiplier × pay + 0.5 × bond, P(slash | flipped verdict) 0.5,
assumption): a 1% bond (worst ROI 1.78) and 2% (1.12) still fail; **3%
passes (worst ROI 0.82)**. Correction: juror bond = max($500, 3% × the
engagement's largest award), forfeited for extreme outlier verdicts
against the panel on the same file (as in the original specification).

### 11.5 §4b — cluster influence cap: 5% → 1%

The 5% cap (cost multiplier ×3) failed in all rounds on small engagements:
the cost/gain ratio for a $25k award at N=98 was only 0.44×/0.22×/0.71× —
the Deep Funding anchor engagement (N=98) is indeed its worst cell,
something the original document's claim ("kills the attack on a $25k
award at every N") did not survive even at baseline. Grid: a 3% cap (×5,
worst 0.37×) and 2% (×8, 0.59×) fail; **a 1% cap (×15) passes (worst
1.10×)**. Operational tension recorded: a 1% cap is only sensible if
"cluster" is defined as coordinated entity/feature relatedness, not mere
similarity — legitimately similar applications will keep touching this
cap. Residual still open (already acknowledged in the original): a $100k
award attack at N=98 stays positive after the correction (cost $11,250 vs
gain $40,000 in round 2).

### 11.6 §4c — targeted-audit statistic replaced; detection target made conditional

In round 2 (honest sigma 10, ranking noise 6) combined detection in the
worst cell (f=5%, +15) collapsed to 15.0%, and the f=10%/+15 cell to
48.5% — both below the 50% target. Raising targeted k proved
counterproductive (k=30: 21.8%; k=40: 17.0% in round 2 — a larger sample
dilutes the tail with honest files). A statistic-variant search
(`security_sim_s4c_variants.py`) found the best statistic to be the
**signed positive-tail mean** (the mean of actual divergences of the 20
files with the largest signed observed divergence, 99.5th-percentile
calibration): worst-cell detection 80.5% / 37.4% / 99.8% (rounds 1/2/3)
with honest false-flag ≤ 0.8% — far above the original document's MAD
statistic (56.5% / 15.0% / 96.6%). But **no variant reaches 50% in round
2** in the worst cell. The correction is therefore two-layered: (i)
replace the targeted statistic with the signed positive-tail mean; (ii)
write the detection target conditionally on ranking noise and measured
sigma (≥50%/round applies at noise ≤ ±4 and sigma ≤ ±8), and in noisier
regimes let the binding protection be the existing slash formula: slash ≥
annual gain / P(caught within a year, measured). In round 2's worst cell
with the new statistic: P(caught within a year, 4 rounds) = 1 − (1 −
0.374)⁴ = 84.7% → required slash ≈ $17,700 (1.18× the annual gain) —
still inside the original document's $15–30k band. With the old statistic
the same figure is $31,400.

### 11.7 §5a — audit stake 3× → 1× base; base stays indexed at 1.45×

The locked package (fixed $58 base + $174 stake) failed in round 2 on the
honest side: honest auditor EV −$25 (audit cost rose to $55 and the
validation pass rate fell to 88%, while the nominal base did not move).
Grid (base = multiplier × the round's measured audit cost; stake =
multiplier × base): combinations passing all three rounds include
(1.45×, 1.0×) with worst honest EV +$6 and (1.60×, 1.0×) with +$12.
Correction, closest to the locked design: **base pay indexed at 1.45× the
measured audit cost (still $58 at the $40 base-case cost — reviving the
indexation clause from the feature-test correction) and the audit stake
cut from 3× to 1× the base ($58 at base-case cost)**. Farmer EV stays
negative in all rounds (−$23 / −$5 / −$28).

### 11.8 §5b — objection-bond floor: 2% → 3%

At round 2's damage rate (9%/yr) a 2% bond covers only 0.90× the 90-day
damage. Grid: 2.5% passes thinly (1.13×); **3% restores the 1.35×
coverage** — the original document's coverage figure — in all rounds.
Correction: objection-bond floor = max($100, 3% × the disputed value);
per-award release isolation unchanged.

### 11.9 §7c — application deposit: $500 → $750 (3% × average award)

In round 2 (cheaper Sybil files, higher eligibility probability, cluster
miss 7.5%) a $500 deposit leaves EV of +$3,188 / +$6,375 / +$12,750.
Grid: a $625 deposit still fails (+$1,188); **$750 passes (worst EV
−$2,594)**. Correction: application deposit = max($375, 3% × the
engagement's average award) — $750 at a $25k average award — with the
refund/forfeit rules as in the original document.

### 11.10 §8a — the defence-line target restated

The mitigation ($1,000 initial bond + a defence line ≥ 5% of open
interest) passed all three rounds in deterrent form: attack EV
−$242,450 / −$176,562 / −$62,092, and the honest side can keep answering
to round 6/6/4 — far enough to make the attacker's lockup ($255k / $255k
/ $63k) irrational against P(survival at Kleros). But the literal reading
of the target — "solvently matching through round 10" — is met in no
round: cumulative honest posting through round 10 is $682,333, far above
any 5% line. The correction is a restatement of the target, not a number:
the defence line is specified as a **measured deterrent (attack EV < 0) +
Kleros appeal funding**, and a promise to match funds through round 10
must not be written into the final plan.

### 11.11 §8b — dedicated FGCF court: juror stake $500 + three appeal rounds

The §8b HELD verdict was the only one to flip: in round 2 (bribe premium
1.5×, P(appeal corrects) 75%) the bribe break-even fell to $84,000 —
bribery becomes profitable even at a moderate $300k gain. (Even in round
1, the $700k break-even already sat below the top of the $1M open-interest
range; the original HELD was always conditional.) Grid: stake $500 with 2
appeals fails (0.18×); **stake $500 + 3 appeal rounds (panels up to 31
jurors) passes with worst break-even/open-interest of 1.58×**; the
alternative stake $1,000 + 3 appeals gives 3.02×. Correction: FGCF-class
questions go to a dedicated court with juror stake ≥ $500 and three
appeal rounds — which also strengthens §8a's condition (appeal funding
actually exists, now including the third round).

## 12. Limitations of this battery (stated honestly)

- The futarchy attack-cost model is the inherited linear-flow model,
  deliberately generous to the attacker; a real convex AMM makes some
  attacks more expensive than the figures here. ADJUST verdicts did not
  flip across the tested turnover range (0.15–0.25), but exact margins
  will move with Seer's actual market microstructure.
- The §2 gain model (conditional-token redemption proportional to
  realised FGCF) is a simplifying assumption about Seer's redemption
  mechanism; the direction and order of magnitude are robust (wash cost
  is near zero under gross accounting), while exact profit figures depend
  on the final redemption design.
- Several attacked parameters were not yet specified in the blueprint
  (juror panel size, assessor slash size, the Reality.eth initial bond
  for FGCF questions). For those, ADJUST reads as "this specification
  must be written, with the following values" — not as a claim that the
  blueprint wrote them wrongly.
- §7b was not simulated: there is no honest quantitative model for rubric
  capture; its verdict is mechanism analysis with the residual
  acknowledged as open.
- The load-bearing assumptions: turnover 0.15/day (§1), 3-day wash
  capital lock (§2), P(win | shortlisted) 20% (§3), bribe = 5× juror pay
  with efficacy 0.7 (§4a), $75 engineering cost (§4b), a $500/file uplift
  slice (§4c), $8 low-effort audit cost (§5a), a $25 objection bond (§5b),
  P(appeal corrects) 90% (§8b). Changing an assumption changes the
  figures; across the reasonable ranges tested, no verdict changed
  direction.
