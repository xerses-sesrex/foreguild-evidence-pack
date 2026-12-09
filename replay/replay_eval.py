#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
replay_eval.py — re-run Foreguild's adoption rules on the real GIP-145 /
GIP-143 futarchy tapes fetched by replay_fetch.py.

Tests (per market, decision window = creation -> EFFECTIVE close = the
tape's last trade; the index's closesAt proved unusable as a read point —
for GIP-145 it pre-dates 30,801 of 30,805 trades, for GIP-143 it is null —
so it is reported as metadata and, where present, also evaluated as a
sensitivity variant):
  (a) BASE regime   : final-5-day TWAP, adopt iff TWAP(pass) >= TWAP(fail) x 1.01
  (b) STRICT regime : final-7-day TWAP, adopt iff ratio >= 1.05
                      (blueprint: + 7-day execution delay with re-verification,
                       floor max($250k, 30x stake) — delay enters test (d))
  (c) Liquidity floor: would the $100k base floor (time-weighted minimum)
      have been met? Depth is NOT observable from a trade tape (no reserve
      history), so three labelled proxies are reported (see PROXIES).
  (d) Manipulation counterfactual: inherited linear cost model from
      security-test.md §1 — cost = F x delta/2 (+ 0.5 x F x g; g = 0 here,
      governance has no fundamental anchor) — with F taken from the OBSERVED
      window volume and from the model form turnover x L x days over the
      proxy/floor range of L. delta = the relative TWAP-ratio move needed
      to flip the observed verdict.

PROXIES (assumptions, stated once here and in REPLAY.md):
  A. Flow-implied depth: L = daily USD volume / turnover, turnover in
     {0.15, 0.25}/day (the security model's own range).
  B. Impact-implied depth: per swap, L_i = |dQuote| / (|dp|/p) from
     consecutive marginal prices in the same pool; window median.
  C. Rolling-24h USD volume (activity lower bound, not depth).

Prices: pool marginal price (quote per asset, from sqrtPriceX96) x sDAI
vault rate at the swap's block (anchors fetched on-chain) = USD. The
adoption tests are ratio tests, so the sDAI rate cancels; it matters only
for USD-denominated volumes and costs.

Stdlib only. Prints the full report and writes replay/results.json.
"""

import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
DAY = 86400.0

BASE = {"twap_days": 5, "materiality": 0.01, "floor": 100_000}
STRICT = {"twap_days": 7, "materiality": 0.05, "floor_min": 250_000,
          "floor_mult": 30, "delay_days": 7}
TURNOVERS = (0.15, 0.25)
REF_GAINS = (25_000, 100_000)  # security-test budget line; GIP-145 pilot stake


def parse_iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def load_tapes():
    out = []
    for fn in sorted(os.listdir(DATA)):
        if fn.startswith("tape_0x") and fn.endswith(".json"):
            with open(os.path.join(DATA, fn)) as f:
                out.append(json.load(f))
    return out


class Tape:
    def __init__(self, doc):
        self.doc = doc
        self.rec = doc["index_record"]
        self.name = doc["market"]["name"]
        self.swaps = doc["swaps"]
        self.anchors = doc["sdai_rate_anchors"]
        self.created = parse_iso(self.rec["createdAt"])
        self.close_meta = parse_iso(self.rec["closesAt"]) if self.rec.get("closesAt") else None
        self.end = max(s["timestamp"] for s in self.swaps)
        self.resolved = parse_iso(self.rec["resolvedAt"]) if self.rec.get("resolvedAt") else None

    def rate_at_block(self, blk):
        prev = self.anchors[0]["rate"]
        for a in self.anchors:
            if a["block"] > blk:
                break
            prev = a["rate"]
        return prev

    def series(self, option):
        """(t, price_usd) step points from marginal prices, window only."""
        pts = []
        for s in self.swaps:
            if s["option"] == option and s["timestamp"] <= self.end:
                pts.append((s["timestamp"], s["marginalPrice"] * self.rate_at_block(s["height"])))
        return pts

    def twap(self, option, w0, w1):
        """Time-weighted average of the LTCF step series over [w0, w1].
        Returns (twap, coverage_fraction)."""
        pts = self.series(option)
        # price in force at w0 = last point <= w0
        cur, start = None, w0
        for (t, p) in pts:
            if t <= w0:
                cur = p
            else:
                break
        if cur is None:
            # no trade at or before w0: integrate from first in-window trade
            nxt = next(((t, p) for (t, p) in pts if w0 < t <= w1), None)
            if nxt is None:
                return None, 0.0
            start = nxt[0]
            cur = nxt[1]
        area, t_prev = 0.0, start
        for (t, p) in pts:
            if t <= start:
                cur = p
                continue
            if t > w1:
                break
            area += cur * (t - t_prev)
            t_prev, cur = t, p
        area += cur * (w1 - t_prev)
        return area / (w1 - start), (w1 - start) / (w1 - w0)

    def window_volume_usd(self, w0, w1):
        v = 0.0
        for s in self.swaps:
            if w0 <= s["timestamp"] <= w1:
                v += abs(s["dQuote"]) * self.rate_at_block(s["height"])
        return v

    def daily_volumes(self):
        days = {}
        for s in self.swaps:
            if s["timestamp"] <= self.end:
                d = int(s["timestamp"] // DAY)
                days[d] = days.get(d, 0.0) + abs(s["dQuote"]) * self.rate_at_block(s["height"])
        return days

    def impact_depths(self, w0, w1):
        """Proxy B: per-pool implied depth from consecutive marginal prices."""
        vals = []
        by_pool = {}
        for s in self.swaps:
            by_pool.setdefault(s["pool"], []).append(s)
        for pool_swaps in by_pool.values():
            prev = None
            for s in pool_swaps:
                if prev is not None and w0 <= s["timestamp"] <= w1:
                    p0, p1 = prev["marginalPrice"], s["marginalPrice"]
                    if p0 > 0 and p1 != p0:
                        rel = abs(p1 - p0) / p0
                        vals.append(abs(s["dQuote"]) * self.rate_at_block(s["height"]) / rel)
                prev = s
        vals.sort()
        return vals


def median(xs):
    return xs[len(xs) // 2] if xs else None


def adoption_test(tape, twap_days, materiality, w1=None):
    w1 = tape.end if w1 is None else w1
    w0 = w1 - twap_days * DAY
    tp, covp = tape.twap("pass", w0, w1)
    tf, covf = tape.twap("fail", w0, w1)
    ratio = tp / tf if (tp and tf) else None
    return {
        "window": [w0, w1], "twap_pass_usd": tp, "twap_fail_usd": tf,
        "ratio": ratio, "threshold": 1 + materiality,
        "adopted": (ratio is not None and ratio >= 1 + materiality),
        "margin_pp": (ratio - 1) * 100 if ratio else None,
        "gap_to_threshold_pp": (ratio - (1 + materiality)) * 100 if ratio else None,
        "coverage_pass": covp, "coverage_fail": covf,
        "window_volume_usd": tape.window_volume_usd(w0, w1),
    }


def floor_test(tape, twap_days):
    w1 = tape.end
    w0 = w1 - twap_days * DAY
    days = tape.daily_volumes()
    win_days = [v for d, v in sorted(days.items()) if w0 <= d * DAY + DAY - 1 and d * DAY <= w1]
    implied = []
    for v in win_days:
        implied.append((v / TURNOVERS[1], v / TURNOVERS[0]))  # (L at 0.25, L at 0.15)
    depths = tape.impact_depths(w0, w1)
    med_b = median(depths)
    return {
        "window_days_volume_usd": win_days,
        "proxyA_implied_depth_range_per_day": implied,
        "proxyA_min_low": min((x[0] for x in implied), default=None),
        "proxyA_min_high": min((x[1] for x in implied), default=None),
        "proxyB_impact_depth_median_usd": med_b,
        "proxyB_samples": len(depths),
        "proxyC_window_volume_usd": tape.window_volume_usd(w0, w1),
    }


def attack_costs(tape, test, twap_days, hold_days, floors):
    """delta = relative ratio move needed to flip the observed verdict."""
    ratio, thr = test["ratio"], test["threshold"]
    if ratio is None:
        return {}
    delta_flip = abs(ratio - thr)
    f_obs = test["window_volume_usd"]
    out = {"delta_to_flip": delta_flip, "F_observed_usd": f_obs,
           "cost_direct_observed_flow": f_obs * delta_flip / 2}
    for label, L in floors.items():
        per = {}
        for tov in TURNOVERS:
            F = tov * L * hold_days
            per[f"turnover_{tov}"] = F * delta_flip / 2
        out[f"cost_model_L={label}"] = per
    out["cost_over_ref_gains"] = {
        g: out["cost_direct_observed_flow"] / g for g in REF_GAINS}
    return out


def fmt(x, dec=2):
    if x is None:
        return "n/a"
    return f"{x:,.{dec}f}"


def evaluate(doc):
    tape = Tape(doc)
    print("=" * 78)
    print(f"{tape.name} — {tape.rec.get('title', '')[:100]}")
    print(f"created {tape.rec['createdAt']}  index closesAt {tape.rec.get('closesAt')}  "
          f"resolved {tape.rec.get('resolvedAt')}  payouts {tape.rec.get('payouts')}")
    win_swaps = [s for s in tape.swaps if s["timestamp"] <= tape.end]
    print(f"tape: {len(tape.swaps)} swaps total, {len(win_swaps)} up to effective close "
          f"(last trade {datetime.fromtimestamp(tape.end, timezone.utc).isoformat()}); "
          f"validation: {json.dumps(doc['validation'])}")
    res = {"market": tape.name, "validation": doc["validation"],
           "effective_close": datetime.fromtimestamp(tape.end, timezone.utc).isoformat(),
           "index_closesAt": tape.rec.get("closesAt")}
    if tape.close_meta:
        n_meta = sum(1 for s in tape.swaps if s["timestamp"] <= tape.close_meta)
        sens = adoption_test(tape, BASE["twap_days"], BASE["materiality"], w1=tape.close_meta)
        res["closesAt_sensitivity_base"] = {**sens, "swaps_up_to_closesAt": n_meta}
        print(f"[sensitivity] index closesAt window: only {n_meta} of {len(tape.swaps)} swaps "
              f"precede it; base test there gives ratio {fmt(sens['ratio'], 4)} at coverage "
              f"pass {sens['coverage_pass']:.2f} / fail {sens['coverage_fail']:.2f} — "
              f"a read on a near-empty market, reported for transparency only")

    for label, cfg in (("BASE", BASE), ("STRICT", STRICT)):
        t = adoption_test(tape, cfg["twap_days"], cfg["materiality"])
        res[label] = t
        print(f"\n[{label}] final-{cfg['twap_days']}d TWAP: pass ${fmt(t['twap_pass_usd'])} "
              f"vs fail ${fmt(t['twap_fail_usd'])} -> ratio {fmt(t['ratio'], 4)} "
              f"(margin {fmt(t['margin_pp'])}pp, threshold {cfg['materiality'] * 100:.0f}%) "
              f"-> {'ADOPTED' if t['adopted'] else 'NOT ADOPTED'} "
              f"(gap to threshold {fmt(t['gap_to_threshold_pp'])}pp; coverage "
              f"pass {t['coverage_pass']:.2f} / fail {t['coverage_fail']:.2f}; "
              f"window volume ${fmt(t['window_volume_usd'], 0)})")

    fl = floor_test(tape, BASE["twap_days"])
    res["floor_base_window"] = fl
    print(f"\n[floor] base window daily volumes (USD): "
          f"{[round(v) for v in fl['window_days_volume_usd']]}")
    print(f"  proxy A implied depth: worst-day range "
          f"${fmt(fl['proxyA_min_low'], 0)}–${fmt(fl['proxyA_min_high'], 0)} "
          f"vs base floor $100,000 -> {'MET' if (fl['proxyA_min_low'] or 0) >= 100_000 else 'NOT MET'}")
    print(f"  proxy B impact-implied depth (median, n={fl['proxyB_samples']}): "
          f"${fmt(fl['proxyB_impact_depth_median_usd'], 0)} "
          f"vs $100,000 -> {'MET' if (fl['proxyB_impact_depth_median_usd'] or 0) >= 100_000 else 'NOT MET'}")

    stake = 100_000 if tape.name == "GIP-145" else None
    strict_floor = max(STRICT["floor_min"], STRICT["floor_mult"] * stake) if stake else STRICT["floor_min"]
    best_proxy = max(fl["proxyB_impact_depth_median_usd"] or 0, fl["proxyA_min_high"] or 0)
    print(f"  strict floor for this market: ${strict_floor:,} "
          f"(max($250k, 30x stake {('$' + format(stake, ',')) if stake else 'n/a -> $250k generic'})) "
          f"-> {'MET' if best_proxy >= strict_floor else 'NOT MET'} under the best proxy "
          f"reading ${fmt(best_proxy, 0)}")

    cb = attack_costs(tape, res["BASE"], BASE["twap_days"], BASE["twap_days"],
                      {"floor_100k": 100_000,
                       "proxyB_median": fl["proxyB_impact_depth_median_usd"] or 0})
    res["attack_base"] = cb
    print(f"\n[attack/base] delta to flip verdict: {fmt(cb.get('delta_to_flip'), 4)} "
          f"({fmt((cb.get('delta_to_flip') or 0) * 100)}pp of ratio)")
    print(f"  cost at observed window flow (F=${fmt(cb.get('F_observed_usd'), 0)}): "
          f"${fmt(cb.get('cost_direct_observed_flow'), 0)}")
    for k, v in cb.items():
        if k.startswith("cost_model"):
            print(f"  {k}: " + ", ".join(f"{kk} ${fmt(vv, 0)}" for kk, vv in v.items()))
    print(f"  cost/gain at observed flow: " +
          ", ".join(f"${g:,}: {fmt(r, 3)}x" for g, r in cb.get("cost_over_ref_gains", {}).items()))

    hold = STRICT["twap_days"] + STRICT["delay_days"]
    cs = attack_costs(tape, res["STRICT"], STRICT["twap_days"], hold,
                      {"strict_floor": strict_floor,
                       "proxyB_median": fl["proxyB_impact_depth_median_usd"] or 0})
    res["attack_strict"] = cs
    print(f"\n[attack/strict] delta to flip: {fmt(cs.get('delta_to_flip'), 4)}; "
          f"hold {hold:.0f} days (7 TWAP + 7 delay, re-verified)")
    print(f"  cost at observed window flow: ${fmt(cs.get('cost_direct_observed_flow'), 0)}")
    for k, v in cs.items():
        if k.startswith("cost_model"):
            print(f"  {k}: " + ", ".join(f"{kk} ${fmt(vv, 0)}" for kk, vv in v.items()))
    print(f"  cost/gain at observed flow: " +
          ", ".join(f"${g:,}: {fmt(r, 3)}x" for g, r in cs.get("cost_over_ref_gains", {}).items()))
    return res


def main():
    docs = load_tapes()
    if not docs:
        print("no tapes found in data/ — run replay_fetch.py first")
        return 1
    results = [evaluate(d) for d in docs]
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(results, f, indent=1, default=str)
    print("\nwrote replay/results.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
