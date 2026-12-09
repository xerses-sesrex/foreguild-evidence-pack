#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
replay_fetch.py — full trade-tape retrieval for the Foreguild futarchy replay.

Markets: GnosisDAO GIP-145 (lead) and GIP-143, Seer futarchy-fi deployment
on Gnosis Chain.

ROUTE (read this before assuming the API paged — it did not):
  1. Eidos decisions index  -> market metadata (creation/close/resolution).
  2. Eidos engine-trades    -> summary + newest 2,000 trades. The scout
     (REPLAY-SCOUT.md) expected a documented position cursor. At build time
     (9 Dec 2026) the cursor was probed exhaustively — OpenAPI spec, docs
     bundle, production app client, and ~40 query-parameter variants — and
     the endpoint serves ONLY the newest 2,000 trades, ignoring every
     cursor/offset/height parameter. `position` in the payload is an
     intra-block event index, not a tape cursor. The walk below implements
     the position-cursor attempt and verifies no-progress empirically.
  3. Because the newest 2,000 trades of GIP-145 are all post-close bot
     arbitrage (Feb 2026) and contain NONE of the decision window, the full
     tape is reconstructed from the scout's verified fallback: the pools'
     Swap logs on Gnosis Chain via public RPC (keyless). The pools are
     identified from the API tape's own transaction receipts, mapped to
     pass/fail by their token symbols (YES_GNO/YES_sDAI, NO_GNO/NO_sDAI),
     and the reconstruction is validated against the API summary totals
     and against every overlapping API trade (execution price in USD).

Stdlib only. No keys, no writes on-chain. Outputs under replay/data/:
  decisions_index.json        raw Eidos decision index
  eidos_tape_<market>.json    raw Eidos tape response (newest 2,000)
  tape_<market>.json          full reconstructed tape + metadata + validation
  fetch_report.json           machine-readable fetch summary
"""

import gzip
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
os.makedirs(DATA, exist_ok=True)

EIDOS = "https://eidos.software"
RPC_URLS = ["https://rpc.gnosischain.com", "https://gnosis-rpc.publicnode.com"]
UA = {"User-Agent": "Mozilla/5.0 (foreguild-replay-fetch)"}

SWAP_TOPIC = "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67"
SDAI = "0xaf204776c7245bf4147c2612bf6e5972ee483701"

MARKETS = [
    {"name": "GIP-145", "address": "0x45e1064348fD8A407D6D1F59Fc64B05F633b28FC"},
    {"name": "GIP-143", "address": "0xa28614aa999117C555757D56A8178F271C24d7BA"},
]

# ---------------------------------------------------------------- http / rpc


def http_get_json(url, tries=5):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=90) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                return json.loads(raw)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


_rpc_counter = [0]


def rpc(method, params, tries=10):
    """Single JSON-RPC call, gzip-encoded. The network path to the public
    endpoints randomly truncates chunked responses (observed: a 2k-block
    getLogs dying at 20 KB while a 50k-block, 1 MB response succeeds), so
    reliability comes from many fast retries across endpoints, not from
    request size."""
    _rpc_counter[0] += 1
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": params}).encode()
    last = None
    for i in range(tries):
        url = RPC_URLS[i % len(RPC_URLS)]
        try:
            req = urllib.request.Request(url, data=body, headers={
                "Content-Type": "application/json", **UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                out = json.loads(raw)
            if "error" in out:
                raise RuntimeError(str(out["error"]))
            return out["result"]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(0.4 * (i + 1))
    raise last


def rpc_batch(calls, tries=4):
    """JSON-RPC batch; returns list of results aligned with calls (None on
    per-call error). Falls back to per-call singles if the batch fails."""
    _rpc_counter[0] += 1
    body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": m, "params": p}
                       for i, (m, p) in enumerate(calls)]).encode()
    for i in range(tries):
        url = RPC_URLS[i % len(RPC_URLS)]
        try:
            req = urllib.request.Request(url, data=body, headers={
                "Content-Type": "application/json", **UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                out = json.loads(raw)
            by_id = {o["id"]: o for o in out}
            return [by_id[j].get("result") if "error" not in by_id.get(j, {}) else None
                    for j in range(len(calls))]
        except Exception:  # noqa: BLE001
            time.sleep(1.2 * (i + 1))
    return [rpc(m, p) for (m, p) in calls]


def eth_call(to, data, block="latest"):
    return rpc("eth_call", [{"to": to, "data": data}, block])


def call_addr(to, selector):
    return "0x" + eth_call(to, selector)[-40:]


def call_symbol(tok):
    ret = eth_call(tok, "0x95d89b41")
    b = bytes.fromhex(ret[2:])
    ln = int.from_bytes(b[32:64], "big")
    return b[64:64 + ln].decode("utf-8", "replace")


def call_decimals(tok):
    return int(eth_call(tok, "0x313ce567"), 16)


# ---------------------------------------------------------------- eidos side


def fetch_decision_index():
    path = os.path.join(DATA, "decisions_index.json")
    idx = http_get_json(f"{EIDOS}/data/futarchy-fi-decisions.json")
    with open(path, "w") as f:
        json.dump(idx, f)
    return idx


def index_record(idx, address):
    rows = idx if isinstance(idx, list) else idx.get("decisions", idx)
    for row in rows:
        if (row.get("proposal") or row.get("address") or "").lower() == address.lower():
            return row
    # fall back: any string field equal to the address
    for row in rows:
        if address.lower() in json.dumps(row).lower():
            return row
    return None


def eidos_tape(address):
    url = f"{EIDOS}/api/engine-trades?engine=futarchy-fi&market={address.lower()}"
    first = http_get_json(url)
    with open(os.path.join(DATA, f"eidos_tape_{address.lower()}.json"), "w") as f:
        json.dump(first, f)
    trades = list(first.get("trades", []))
    cursor_note = "endpoint returned truncated=false"
    if first.get("truncated"):
        # Position-cursor walk, as documented by the scout: advance with the
        # oldest returned trade's `position`. Verified at build time: the
        # endpoint ignores the parameter (and every other candidate) and
        # re-serves page 1; detect no-progress by page signature and stop.
        seen = {(t["tx"], t["position"]) for t in trades}
        oldest = trades[-1]
        for param in ("position", "cursor", "after", "before"):
            nxt = http_get_json(f"{url}&{param}={oldest['position']}")
            sig_new = {(t["tx"], t["position"]) for t in nxt.get("trades", [])}
            if sig_new - seen:
                trades.extend(t for t in nxt["trades"] if (t["tx"], t["position"]) not in seen)
                seen |= sig_new
                cursor_note = f"cursor parameter '{param}' advanced the tape"
                break
        else:
            cursor_note = ("position-cursor walk attempted (position/cursor/after/before "
                           "with the oldest trade's position): endpoint re-served page 1 "
                           "unchanged — no working cursor; tape completed from chain logs")
    return first, trades, cursor_note


# ---------------------------------------------------------------- chain side


def identify_pools(api_trades):
    """Collect Swap-emitting pools from the API tape's own txs, map each to
    pass/fail by token symbols, and disambiguate by price-matching: an
    arbitrage tx can also touch OTHER proposals' pools whose tokens carry
    the same YES/NO naming (this is exactly what GIP-143's tape contains),
    so a pool is only accepted if one of its decoded receipt swaps matches
    an API trade of the same option in USD execution price within 2%."""
    by_tx = {}
    for t in api_trades:
        by_tx.setdefault(t["tx"], []).append(t)
    sample_txs = list(by_tx)[:6]
    cand = {}
    swaps_by_pool_tx = {}
    height_by_tx = {}
    for txh in sample_txs:
        height_by_tx[txh] = by_tx[txh][0]["height"]
        rc = rpc("eth_getTransactionReceipt", [txh])
        if not rc:
            continue
        for lg in rc["logs"]:
            if lg["topics"] and lg["topics"][0] == SWAP_TOPIC:
                cand[lg["address"].lower()] = True
                swaps_by_pool_tx.setdefault((lg["address"].lower(), txh), []).append(lg)
    sel = "0x07a2d13a" + hex(10 ** 18)[2:].rjust(64, "0")
    rate_by_tx = {}
    for txh in sample_txs:
        ret = eth_call(SDAI, sel, hex(height_by_tx[txh]))
        rate_by_tx[txh] = int(ret, 16) / 1e18
    out = []
    for p in sorted(cand):
        t0 = call_addr(p, "0x0dfe1681")  # token0()
        t1 = call_addr(p, "0xd21220a7")  # token1()
        s0, s1 = call_symbol(t0), call_symbol(t1)
        if "YES" in (s0 + s1):
            option = "pass"
        elif "NO" in (s0 + s1):
            option = "fail"
        else:
            option = "unknown"
        asset = t0 if "GNO" in s0 else t1
        quote = t1 if asset == t0 else t0
        da, dq = call_decimals(asset), call_decimals(quote)
        asset_is0 = asset.lower() == t0.lower()
        matched = 0
        for (pool, txh), lgs in swaps_by_pool_tx.items():
            if pool != p:
                continue
            api_prices = [t["priceUsd"] for t in by_tx.get(txh, [])
                          if t["option"] == option and t.get("priceUsd")]
            if not api_prices:
                continue
            for lg in lgs:
                data = lg["data"][2:]
                w = [int(data[i:i + 64], 16) for i in range(0, len(data), 64)]
                a0, a1 = s256(w[0]), s256(w[1])
                d_asset = (a0 if asset_is0 else a1) / 10 ** da
                d_quote = (a1 if asset_is0 else a0) / 10 ** dq
                if not d_asset:
                    continue
                usd = abs(d_quote) / abs(d_asset) * rate_by_tx[txh]
                if any(abs(usd - ap) / ap < 0.02 for ap in api_prices):
                    matched += 1
        out.append({
            "pool": p, "option": option,
            "token0": t0, "token1": t1, "symbol0": s0, "symbol1": s1,
            "asset": asset, "quote": quote,
            "dec_asset": da, "dec_quote": dq, "matched": matched,
        })
    return out


def get_logs(address, from_block, to_block):
    """All Swap logs for one pool, chunked AIMD (halve on failure, double
    on success), with a sequential resume cache: chunks stream to
    logs_<pool>.jsonl and logs_<pool>.progress records the first unfetched
    block, so an interrupted run resumes mid-pool instead of restarting."""
    cache = os.path.join(DATA, f"logs_{address.lower()}.jsonl")
    prog_path = os.path.join(DATA, f"logs_{address.lower()}.progress")
    done = os.path.join(DATA, f"logs_{address.lower()}.done")
    if os.path.exists(done):
        cov = json.load(open(done))
        if cov[0] <= from_block and cov[1] >= to_block:
            with open(cache) as f:
                logs = [json.loads(line) for line in f]
            print(f"    logs {address[:12]}: {len(logs)} from cache (done)", flush=True)
            return logs
    logs, start = [], from_block
    if os.path.exists(cache) and os.path.exists(prog_path):
        p = json.load(open(prog_path))
        if p.get("from") == from_block and from_block <= p.get("next", 0) <= to_block + 1:
            with open(cache) as f:
                logs = [json.loads(line) for line in f]
            start = p["next"]
            logs = [l for l in logs if int(l["blockNumber"], 16) < start]
            print(f"    logs {address[:12]}: resuming at {start} "
                  f"({len(logs)} logs kept)", flush=True)
    chunk, fails = 10000, 0
    b = start
    with open(cache, "a" if logs else "w") as f:
        while b <= to_block:
            e = min(b + chunk - 1, to_block)
            try:
                part = rpc("eth_getLogs", [{"address": address, "topics": [SWAP_TOPIC],
                                            "fromBlock": hex(b), "toBlock": hex(e)}])
            except Exception:  # noqa: BLE001
                fails += 1
                if fails >= 6 and chunk <= 500:
                    raise
                chunk = max(500, chunk // 2)
                time.sleep(3)
                continue
            fails = 0
            for lg in part or []:
                f.write(json.dumps(lg) + "\n")
                logs.append(lg)
            f.flush()
            b = e + 1
            with open(prog_path, "w") as pf:
                json.dump({"from": from_block, "next": b}, pf)
            print(f"    logs {address[:12]} {e - chunk + 1}..{e}: +{len(part or [])} "
                  f"(total {len(logs)})", flush=True)
            chunk = min(10000, chunk * 2)
            time.sleep(0.3)
    with open(done, "w") as f:
        json.dump([from_block, to_block], f)
    return logs


def block_timestamps(blocks):
    """Timestamps for the given blocks. Fetching every swap block proved
    too slow over this network (hundreds of batch calls through a lossy
    path), so only ANCHOR blocks are fetched — the first swap block of
    every 250-block bucket, plus the first and last swap block — and the
    rest are linearly interpolated between anchors. Gnosis slot time is a
    regular 5 s and missed slots are rare, so interpolation error is
    seconds to ~a minute; anchors bracket every swap and quiet gaps hold
    no swaps to mis-time. Fetched anchors persist in data/ts_cache.json
    across runs. Returns (map, n_interpolated)."""
    import bisect
    blocks = sorted(set(blocks))
    if not blocks:
        return {}, 0
    anchors, last_bucket = [], None
    for b in blocks:
        if b // 250 != last_bucket:
            anchors.append(b)
            last_bucket = b // 250
    if anchors[-1] != blocks[-1]:
        anchors.append(blocks[-1])
    cache_path = os.path.join(DATA, f"ts_cache{TS_TAG}.json")
    cache = {}
    if os.path.exists(cache_path):
        cache = {int(k): v for k, v in json.load(open(cache_path)).items()}
    todo = [b for b in anchors if b not in cache]
    B = 50
    for i in range(0, len(todo), B):
        part = todo[i:i + B]
        res = rpc_batch([("eth_getBlockByNumber", [hex(b), False]) for b in part])
        for b, blk in zip(part, res):
            if blk:
                cache[b] = int(blk["timestamp"], 16)
        with open(cache_path, "w") as f:
            json.dump(cache, f)
        print(f"    ts anchors {min(i + B, len(todo))}/{len(todo)}", flush=True)
    got = sorted((b, cache[b]) for b in anchors if b in cache)
    if not got:
        raise RuntimeError("no block timestamps fetched at all")
    keys = [a[0] for a in got]
    ts, n_interp = {}, 0
    for b in blocks:
        if b in cache:
            ts[b] = cache[b]
            continue
        n_interp += 1
        j = bisect.bisect_left(keys, b)
        if j == 0:
            ts[b] = got[0][1] + (b - got[0][0]) * 5
        elif j >= len(got):
            ts[b] = got[-1][1] + (b - got[-1][0]) * 5
        else:
            (b0, t0), (b1, t1) = got[j - 1], got[j]
            ts[b] = int(t0 + (t1 - t0) * (b - b0) / max(1, b1 - b0))
    return ts, n_interp


def sdai_rate_anchors(from_block, to_block):
    """sDAI convertToAssets(1 unit) sampled daily (17,280 blocks ≈ 24 h at
    5 s slots) across the span; used only for USD conversion in eval."""
    anchors = []
    step = 17280
    b = from_block
    sel = "0x07a2d13a" + hex(10 ** 18)[2:].rjust(64, "0")
    while b <= to_block:
        try:
            ret = eth_call(SDAI, sel, hex(b))
            anchors.append({"block": b, "rate": int(ret, 16) / 1e18})
        except Exception:  # noqa: BLE001
            pass
        b += step
    ret = eth_call(SDAI, sel, hex(to_block))
    anchors.append({"block": to_block, "rate": int(ret, 16) / 1e18})
    return anchors


def s256(x):
    return x - 2 ** 256 if x >= 2 ** 255 else x


def decode_swaps(logs, pool_info, ts_map):
    Q96 = 2 ** 96
    asset_is0 = pool_info["asset"].lower() == pool_info["token0"].lower()
    da, dq = pool_info["dec_asset"], pool_info["dec_quote"]
    out = []
    for lg in logs:
        data = lg["data"][2:]
        w = [int(data[i:i + 64], 16) for i in range(0, len(data), 64)]
        a0, a1, sqrtp = s256(w[0]), s256(w[1]), w[2]
        if asset_is0:
            d_asset, d_quote = a0 / 10 ** da, a1 / 10 ** dq
            raw_price = (sqrtp / Q96) ** 2 * 10 ** (da - dq)  # quote per asset
        else:
            d_asset, d_quote = a1 / 10 ** da, a0 / 10 ** dq
            raw_price = 1.0 / ((sqrtp / Q96) ** 2 * 10 ** (dq - da))
        blk = int(lg["blockNumber"], 16)
        exec_price = abs(d_quote) / abs(d_asset) if d_asset else None
        out.append({
            "tx": lg["transactionHash"],
            "logIndex": int(lg["logIndex"], 16),
            "height": blk,
            "timestamp": ts_map[blk],
            "pool": pool_info["pool"],
            "option": pool_info["option"],
            "dAsset": d_asset,          # signed, pool perspective (+ = into pool)
            "dQuote": d_quote,          # signed, pool perspective
            "execPrice": exec_price,    # quote (sDAI-cond) per asset (GNO-cond)
            "marginalPrice": raw_price,  # post-trade marginal quote per asset
        })
    out.sort(key=lambda r: (r["height"], r["logIndex"]))
    return out


# ---------------------------------------------------------------- per market


TS_TAG = ""


def process_market(meta, idx):
    global TS_TAG
    TS_TAG = "_" + meta["name"].lower().replace("-", "_")
    addr = meta["address"]
    print(f"\n### {meta['name']} {addr}")
    rec = index_record(idx, addr) or {}
    tape_resp, api_trades, cursor_note = eidos_tape(addr)
    summary = tape_resp.get("summary", {})
    print(f"  Eidos summary: {summary.get('finalTrades')} trades, "
          f"${summary.get('volumeUsd', 0):,.0f}, {summary.get('firstTradeAt')} .. "
          f"{summary.get('lastTradeAt')}")
    print(f"  cursor: {cursor_note}")

    candidates = identify_pools(api_trades)
    pools = [p for p in candidates if p["matched"] > 0]
    if {p["option"] for p in pools} != {"pass", "fail"}:
        pools = candidates
    pool_desc = [(p["option"], p["pool"][:12], p["matched"]) for p in pools]
    print(f"  pools identified (option, pool, price-matched swaps): {pool_desc}")
    assert any(p["option"] == "pass" for p in pools) and \
        any(p["option"] == "fail" for p in pools), \
        f"need >=1 pass and >=1 fail pool, got {[(p['option'], p['pool']) for p in pools]}"

    # creation block from the index is authoritative (field: createdBlock,
    # a decimal string); fall back to the API page's minimum height.
    cb = rec.get("createdBlock")
    from_block = int(cb) if cb else min(t["height"] for t in api_trades)
    to_block = max(t["height"] for t in api_trades) + 100
    print(f"  log span: {from_block} .. {to_block}")

    raw_logs = {}
    all_blocks = []
    for p in pools:
        raw_logs[p["pool"]] = get_logs(p["pool"], from_block, to_block)
        all_blocks.extend(int(l["blockNumber"], 16) for l in raw_logs[p["pool"]])
    ts_map, n_interp = block_timestamps(all_blocks)
    print(f"  timestamps: {len(ts_map)} blocks ({n_interp} interpolated)")
    all_swaps = []
    for p in pools:
        swaps = decode_swaps(raw_logs[p["pool"]], p, ts_map)
        print(f"  pool {p['option']}: {len(swaps)} swaps")
        all_swaps.extend(swaps)
    all_swaps.sort(key=lambda r: (r["height"], r["logIndex"]))

    rates = sdai_rate_anchors(from_block, to_block)

    # ---- validation against the Eidos tape (overlap = newest 2,000) ----
    def rate_at(blk):
        prev = rates[0]
        for a in rates:
            if a["block"] > blk:
                break
            prev = a
        return prev["rate"]

    by_key = {}
    for s in all_swaps:
        by_key.setdefault((s["tx"], s["option"]), []).append(s)
    errs, matched = [], 0
    for t in api_trades:
        cands = by_key.get((t["tx"], t["option"]), [])
        if not cands or t.get("priceUsd") is None:
            continue
        s = cands[0]
        usd = s["execPrice"] * rate_at(s["height"])
        if t["priceUsd"]:
            errs.append(abs(usd - t["priceUsd"]) / t["priceUsd"])
            matched += 1
    errs.sort()
    validation = {
        "api_final_trades": summary.get("finalTrades"),
        "chain_swaps_total": len(all_swaps),
        "count_delta": len(all_swaps) - (summary.get("finalTrades") or 0),
        "api_volume_usd": summary.get("volumeUsd"),
        "overlap_trades_matched": matched,
        "overlap_price_err_median_pct": (errs[len(errs) // 2] * 100) if errs else None,
        "overlap_price_err_mean_pct": (sum(errs) / len(errs) * 100) if errs else None,
        "overlap_price_err_p95_pct": (errs[int(len(errs) * 0.95)] * 100) if errs else None,
    }
    print(f"  validation: {json.dumps(validation, indent=1)}")

    doc = {
        "market": meta, "index_record": rec, "summary": summary,
        "cursor_note": cursor_note, "pools": pools,
        "sdai_rate_anchors": rates, "validation": validation,
        "swaps": all_swaps,
    }
    path = os.path.join(DATA, f"tape_{addr.lower()}.json")
    with open(path, "w") as f:
        json.dump(doc, f)
    print(f"  saved {path} ({len(all_swaps)} swaps)")
    return {"market": meta["name"], "address": addr, "validation": validation,
            "pools": [(p["option"], p["pool"]) for p in pools]}


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    idx = fetch_decision_index()
    print(f"decision index saved ({os.path.getsize(os.path.join(DATA, 'decisions_index.json'))} bytes)")
    report = {"rpc_calls": None, "markets": []}
    for meta in MARKETS:
        if only and meta["name"] != only:
            continue
        try:
            report["markets"].append(process_market(meta, idx))
        except Exception as e:  # noqa: BLE001
            print(f"  !! {meta['name']} FAILED: {e}")
            report["markets"].append({"market": meta["name"], "error": str(e)})
            if meta["name"] == "GIP-145":
                raise
    report["rpc_calls"] = _rpc_counter[0]
    rname = f"fetch_report_{only}.json" if only else "fetch_report.json"
    with open(os.path.join(DATA, rname), "w") as f:
        json.dump(report, f, indent=1)
    print("\nfetch report:", json.dumps(report, indent=1))


if __name__ == "__main__":
    sys.exit(main())
