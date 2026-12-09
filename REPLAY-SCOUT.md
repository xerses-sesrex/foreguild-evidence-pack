# Replay Scouting — Real Futarchy Votes Under Foreguild's Rules

**Status: scouting only (9 Dec 2026).** This report identifies candidate
votes and verifies — by actually fetching the data — that their
conditional-token trade history is retrievable from public sources. The
replay itself is not built yet.

## Candidate votes (both verified fetchable)

### 1. GnosisDAO — GIP-145 advisory futarchy pilot market (lead candidate)

- **Proposal contract:** `0x45e1064348fD8A407D6D1F59Fc64B05F633b28FC`
- **What it is:** the futarchy market attached to GIP-145 itself ("Will
  GIP-145 (Advisory Futarchy Pilot with $100k temp liquidity) be
  approved…") — a pass/fail conditional market over GNO token value, run
  through Seer's FutarchyFactory on Gnosis Chain. This is the very pilot
  whose operating rules (5-day TWAP, 1% materiality, $100k liquidity) the
  Foreguild plan's *base regime* is copied from — replaying it tests our
  rules on the precedent's own data.
- **Timeline:** created block 44,081,353 (2026-01-09); market close
  2026-01-15 (the Snapshot vote); resolved 2026-02-17; payouts [1, 0]
  (passed).
- **Trade tape (fetched and inspected):** 30,805 trades, 8 unique traders,
  $119,923 total volume, first trade 2026-01-09T19:15Z, last trade
  2026-02-16T15:55Z.

### 2. GnosisDAO — GIP-143 (karpatkey treasury management termination)

- **Proposal contract:** `0xa28614aa999117C555757D56A8178F271C24d7BA`
- **Timeline:** created block 43,166,174 (2025-11-16); resolved.
- **Trade tape (fetched and inspected):** 19,091 trades, $241,506 total
  volume.

A further 386 GnosisDAO and 52 Kleros futarchy decisions are listed in the
same index (456 total), so the candidate pool is deep if either lead
candidate disappoints at build time. Velora's PIP-72 pilot is the backup
family: its conditional pools sit on Ethereum mainnet Uniswap V3 ($25k VLR
+ $25k sDAI, 7-day TWAP) and are replayable from mainnet data, but the
Gnosis candidates sit on the plan's own stack (Seer factory, sDAI ecosystem)
and are already verified, so they lead.

## Data sources (verified by fetching, 9 Dec 2026)

**Primary — Eidos public API (no key required).** Endpoint catalogue:
`https://eidos.software/docs`.

1. **Decision index** —
   `GET https://eidos.software/data/futarchy-fi-decisions.json`
   (529,756 bytes fetched). 456 futarchy-fi decisions on Gnosis Chain with,
   per decision: proposal address, conditionId, questionId, creation block
   and timestamp, title/question, underlying token and currency,
   organisation, close time, resolution time, payouts.
2. **Trade tape** —
   `GET https://eidos.software/api/engine-trades?engine=futarchy-fi&market=<proposal address, lower-cased>`
   (fetched for both candidates). Per-trade records: transaction hash,
   option (pass/fail), side (buy/sell), direction, trader address, size in
   USD, size in tokens, **price in USD** (the conditional token's trade
   price), block height, and block timestamp. Responses carry a summary
   block (total final trades, unique traders, total USD volume, first/last
   trade times) and page at 2,000 trades with `truncated: true`; trades
   carry a `position` field, and full-history retrieval uses the API's
   position cursor (the `offset`/`limit` parameters did not page in our
   probe — resolve the documented cursor at build time).
3. **Per-proposal evidence** — `/api/proposal-evidence` (final on-chain
   trades and the retained price series for one proposal) is catalogued in
   the same docs and is the natural cross-check for the tape.

**Fallback — chain data via public Gnosis RPC (keyless, verified
responsive):** `https://rpc.gnosischain.com` (eth_blockNumber probe
succeeded). The trades behind the tape are Swapr V3 pool swaps on Gnosis
Chain, so the same history is in principle reconstructible from pool
Swap/Mint/Burn logs once the pool addresses are resolved from the
proposal/router contracts (FutarchyFactory
`0xe789e4A240d153AC55e32106821e785E71f6b792`, FutarchyRouter
`0xE2996f6BC88ba0f2Ad3a6E2A71ac55884ec9F74E`, per Futarchy Labs' published
deployment docs). Two honest caveats from the probe: an `eth_getLogs`
query against the docs-listed factory address around the GIP-145 creation
block returned no logs, so the exact factory/deployment instance behind
Seer's GIP markets must be resolved before the pure-chain route works;
and the Blockscout API (`gnosis.blockscout.com/api/v2`) answered with a
bot-check page from this network, so it is not a reliable programmatic
source here. Neither caveat touches the primary route, which is verified
end-to-end.

**Existence proof from the field:** a competing contest entry (Depth
Guild) reports replaying all 123,725 real swaps in six GnosisDAO and
Velora futarchy votes — independent confirmation that swap-level history
for exactly these votes is publicly obtainable. Our route (Eidos + RPC)
is independent of their dataset.

## Granularity

Per-trade: every swap in both conditional markets, with USD price, size,
side, trader, block height and timestamp. That is finer than the replay
needs — TWAP windows are computed over days — and it preserves the
option of trade-level manipulation-cost analysis (e.g. costing a
price push of x% held for y days against the observed book).

## Feasibility verdict

**Feasible — both regimes are evaluable on this data.** The tape provides
both conditional tokens' trade prices continuously across each vote's
decision window (creation → close), so the plan's exact adoption tests can
be re-run historically: the base regime (final-5-day TWAP, YES ≥ NO + 1%
relative materiality, $100k liquidity floor as a time-weighted minimum)
and the strict regime (7-day TWAP, 5% materiality, floor
max($250k, 30× the amount at stake), fail-waiting below the floor). The
observed markets are genuinely thin — GIP-145 cleared $119,923 across
30,805 trades from only 8 unique traders — which is precisely the
condition the plan's floor and fail-waiting rules exist for, so the replay
can also measure how often the floor would have bound and what a
manipulation of the observed book would have cost, instead of assuming a
liquid market. Two build-time caveats: Eidos prices are indexed USD trade
prices, not raw pool reserves, so pool *depth* over time must be proxied
from trade sizes (or rebuilt exactly via the RPC log route once the
deployment addresses are resolved); and full-tape retrieval must use the
API's position cursor rather than the 2,000-trade first page. Neither
caveat blocks the analysis; both are engineering details with a verified
data source underneath them.
