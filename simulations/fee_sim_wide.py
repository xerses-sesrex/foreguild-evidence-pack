#!/usr/bin/env python3
"""
fee_sim_wide.py — Simulasi fee Foreguild LEBAR: sweep tarif x rezim pasar.

Perintah Tak (9 Des 2026): simulasikan secara luas — demand rendah & tinggi,
market bearish dan bullish, fear & greed, BTC crash — supaya terlihat fee %
berapa yang realistis, dan fee % berapa yang bekerja untuk jangka pendek
(tahun-1 / peluncuran) vs jangka panjang (bulan 13-36).

Melanjutkan fee_sim.py (model dasar: fee flat + setup 500 sDAI, tumpukan
biaya, break-even). Di sini tarif menjadi variabel sweep (0,5%-5%) dan
demand merespons tarif lewat fungsi elastisitas; kondisi pasar dimodelkan
sebagai rezim dengan pengali eksplisit.

TITIK KEBENARAN yang dijaga model ini: fee dipungut dalam sDAI (terpeg USD),
jadi harga BTC TIDAK memukul revenue secara langsung. Rezim bekerja lewat
anggaran sponsor dan sentimen — volume demand, ukuran pool, dan toleransi
fee — bukan lewat mata uang fee.

Sumber terverifikasi (blueprint-v2.md + seer-research-digest.md):
  - Pool Zcash Q4 grants $5.870.000; Pool Gitcoin Deep Funding $350.000.
SEMUA parameter rezim/elastisitas/demand tambahan di bawah adalah ASUMSI
pemodelan berlabel — BUKAN data.

Jalankan:  python3 fee_sim_wide.py        (stdlib saja)
Semua angka dalam setara USD; denominasi on-chain = sDAI (blueprint §3/§5).
"""

import math

# ----------------------------------------------------------------------------
# KONSTANTA WARISAN dari fee_sim.py (tumpukan biaya — semua ASUMSI, sama)
# ----------------------------------------------------------------------------
SETUP_FEE = 500.0            # sDAI per engagement, tetap di semua tarif sweep
COST_MARKET_RUBRIC = 450.0   # ASUMSI: pasar + rubric flat per engagement
JUROR_RATE = 0.003           # ASUMSI: juror/assessor 0,30% dari pool...
JUROR_MIN = 800.0            #   ...lantai 800 (panel minimum selalu ada)
JUROR_CAP = 20_000.0         #   ...plafon 20.000 (ekonomi skala)
AUDIT_SKIM_RATE = 0.10       # ASUMSI: 10% dari pct fee -> audit pool
DISPUTE_RESERVE_RATE = 0.05  # ASUMSI: 5% dari pct fee -> reserve, rilis +12 bln
RESERVE_RELEASE_MONTHS = 12
MONTHLY_OPS = 3_000.0        # ASUMSI: ops tetap 3.000/bln sejak bulan 1
ANNUAL_OPS = MONTHLY_OPS * 12
MONTHS = 36

POOL_ZCASH = 5_870_000.0     # terverifikasi (digest)
POOL_DEEP = 350_000.0        # terverifikasi (digest)

# Kendala warisan dari fee-model.md (temuan, bukan ASUMSI baru):
#  - Pool di bawah +- $44 rb berkonstribusi negatif pada tarif 2%
#    -> aturan pool minimum resmi. Di sini lantai kebijakan dipasang
#    MIN_POOL = 50.000 pada pool EFEKTIF (setelah pengali rezim);
#    engagement di bawahnya ditolak Foreguild (dihitung sebagai dropped).
#  - Treasury butuh modal awal +- $9-16 rb sebelum engagement pertama;
#    MinSaldo pada output = kebutuhan modal awal tiap kombinasi.
MIN_POOL = 50_000.0

# ----------------------------------------------------------------------------
# SWEEP TARIF
# ----------------------------------------------------------------------------
FEE_SWEEP = [0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.04, 0.05]
FEE_REF = 0.02               # tarif acuan blueprint (pengali demand = 1 di sini)

# ----------------------------------------------------------------------------
# ASUMSI ELASTISITAS DEMAND (semua ASUMSI — bukan data)
#
# Bentuk: pengali_demand(fee) = (fee / FEE_REF) ^ (-eps), dengan kink:
#   eps_low  berlaku untuk fee <= FEE_REF (menurunkan tarif dari acuan)
#   eps_high berlaku untuk fee >  FEE_REF ( menaikkan tarif dari acuan)
# Alasan kink: (1) di bawah acuan, demand jenuh — jumlah proses seleksi di
# pasar terbatas, memotong tarif tidak bisa melipatgandakan putaran tanpa
# batas (dijaga juga oleh MAX_DEMAND_MULT); (2) di atas acuan, tarif
# menembus ambang persetujuan anggaran internal sponsor dan mulai
# dibandingkan dengan biaya administrasi in-house, jadi sensitivitas
# melonjak. Fear menaikkan kedua eps (sponsor memangkas biaya diskresioner
# duluan); greed menurunkannya (anggaran longgar, fee terasa kecil relatif
# terhadap pool yang membengkak).
# ----------------------------------------------------------------------------
MAX_DEMAND_MULT = 2.0        # ASUMSI: plafon kejenuhan pasar (2x laju acuan)

def demand_mult(fee: float, eps_low: float, eps_high: float) -> float:
    eps = eps_low if fee <= FEE_REF else eps_high
    return min(MAX_DEMAND_MULT, (fee / FEE_REF) ** (-eps))

# ----------------------------------------------------------------------------
# ASUMSI REZIM PASAR (semua ASUMSI — bukan data)
#
# Tiap rezim = daftar fase (bulan_mulai, bulan_akhir, pengali_pool,
# pengali_jumlah, eps_low, eps_high). Pengali bekerja pada template demand
# tahunan di bawah. Alasan satu baris per rezim dicetak di output.
# ----------------------------------------------------------------------------
SCENARIOS = {
    # Hanya dua pool terverifikasi, tanpa demand tambahan — cek konservatif.
    "jangkar": {
        "flow": False,
        "alasan": "hanya workload terverifikasi Seer (Zcash + Deep Funding)",
        "phases": [(1, 36, 1.00, 1.00, 0.7, 1.5)],
    },
    # Basis netral: template ASUMSI penuh pada pengali 1,0.
    "dasar": {
        "alasan": "netral: workload jangkar + arus menengah/kecil ASUMSI",
        "flow": True,
        "phases": [(1, 36, 1.00, 1.00, 0.7, 1.5)],
    },
    # Demand rendah: pipeline tipis, sponsor lebih pemilih (eps lebih tinggi).
    "demand-rendah": {
        "alasan": "ASUMSI: separuh laju putaran, pool sedikit menyusut",
        "flow": True,
        "phases": [(1, 36, 0.85, 0.50, 0.9, 1.7)],
    },
    # Demand tinggi: adopsi meluas, sponsor kurang sensitif fee.
    "demand-tinggi": {
        "alasan": "ASUMSI: putaran 1,8x, pool +10%, toleransi fee naik",
        "flow": True,
        "phases": [(1, 36, 1.10, 1.80, 0.5, 1.2)],
    },
    # Bearish / fear: anggaran hibah dipangkas, pool menyusut, fee dihukum.
    "bearish-fear": {
        "alasan": "ASUMSI: pool x0,60, putaran x0,55, eps tinggi (fear)",
        "flow": True,
        "phases": [(1, 36, 0.60, 0.55, 1.1, 2.0)],
    },
    # Bullish / greed: anggaran melimpah, pool membengkak, fee ditoleransi.
    "bullish-greed": {
        "alasan": "ASUMSI: pool x1,50, putaran x1,6, eps rendah (greed)",
        "flow": True,
        "phases": [(1, 36, 1.50, 1.60, 0.35, 0.9)],
    },
    # BTC crash: 6 bulan normal -> kolaps 2 kuartal (bln 7-12) -> pemulihan
    # parsial (thn-2) -> mendekati normal (thn-3). Bukan lewat harga fee
    # (sDAI terpeg USD) melainkan lewat anggaran sponsor yang menguap.
    "btc-crash": {
        "alasan": "ASUMSI: kolaps bln 7-12 (x0,25), pulih parsial sesudahnya",
        "flow": True,
        "phases": [(1, 6, 1.00, 1.00, 0.7, 1.5),
                   (7, 12, 0.50, 0.25, 1.3, 2.2),
                   (13, 24, 0.75, 0.60, 1.0, 1.8),
                   (25, 36, 0.90, 0.85, 0.8, 1.6)],
    },
}

# Template demand tahunan pada tarif acuan (bulan-dalam-tahun, pool, jenis).
# "jangkar" = pool terverifikasi. "arus" = ASUMSI eksplorasi sensitivitas
# (pola yang sama dengan skenario "tumbuh" fee_sim.py) — BUKAN klaim demand.
ANNUAL_TEMPLATE = [
    (4, POOL_ZCASH, "jangkar"),
    (10, POOL_DEEP, "jangkar"),
    (3, 500_000.0, "arus"),
    (9, 500_000.0, "arus"),
    (2, 100_000.0, "arus"),
    (5, 100_000.0, "arus"),
    (8, 100_000.0, "arus"),
    (11, 100_000.0, "arus"),
]


def phase_at(scenario: dict, month: int):
    for (a, b, pm, cm, el, eh) in scenario["phases"]:
        if a <= month <= b:
            return pm, cm, el, eh
    raise ValueError(month)


# ----------------------------------------------------------------------------
# FUNGSI MODEL (warisan fee_sim.py, tarif menjadi parameter)
# ----------------------------------------------------------------------------

def juror_cost(pool: float) -> float:
    return max(JUROR_MIN, min(JUROR_CAP, JUROR_RATE * pool))


def engagement_flows(pool: float, fee_rate: float) -> dict:
    pf = fee_rate * pool
    gross = pf + SETUP_FEE
    direct = COST_MARKET_RUBRIC + juror_cost(pool)
    skim = AUDIT_SKIM_RATE * pf
    reserve = DISPUTE_RESERVE_RATE * pf
    return {
        "gross": gross, "direct_cost": direct, "audit_skim": skim,
        "reserve": reserve,
        "net_free": gross - direct - skim - reserve,
    }


def breakeven_pool(fee_rate: float) -> float:
    """Pool terkecil berkonstribusi >= 0 pada tarif ini (zona juror minimum,
    berlaku di seluruh sweep karena hasilnya < ambang juror proporsional):
    0,85 x fee x pool + 500 - 1.250 >= 0."""
    return (COST_MARKET_RUBRIC + JUROR_MIN - SETUP_FEE) / (
        fee_rate * (1 - AUDIT_SKIM_RATE - DISPUTE_RESERVE_RATE))


def simulate(scenario: dict, fee_rate: float) -> dict:
    by_month = {}
    for (miy, pool, kind) in ANNUAL_TEMPLATE:
        if kind == "arus" and not scenario["flow"]:
            continue
        by_month.setdefault(miy, []).append(pool)
    balance = 0.0
    audit_pool = 0.0
    releases = {}
    net_y1 = net_1336 = 0.0     # net_free + rilis reserve, sebelum ops
    gross_y1 = gross_1336 = 0.0
    min_balance = 0.0
    dropped = 0.0               # bobot engagement ditolak (di bawah MIN_POOL)
    for m in range(1, MONTHS + 1):
        balance -= MONTHLY_OPS
        if m in releases:
            balance += releases[m]
            if m <= 12:
                net_y1 += releases[m]
            else:
                net_1336 += releases[m]
        miy = (m - 1) % 12 + 1
        for pool0 in by_month.get(miy, []):
            pm, cm, el, eh = phase_at(scenario, m)
            pool = pool0 * pm
            weight = cm * demand_mult(fee_rate, el, eh)
            if pool < MIN_POOL:
                dropped += weight
                continue
            f = engagement_flows(pool, fee_rate)
            balance += f["net_free"] * weight
            audit_pool += f["audit_skim"] * weight
            rel = m + RESERVE_RELEASE_MONTHS
            if rel <= MONTHS:
                releases[rel] = releases.get(rel, 0.0) + f["reserve"] * weight
            if m <= 12:
                gross_y1 += f["gross"] * weight
                net_y1 += f["net_free"] * weight
            else:
                gross_1336 += f["gross"] * weight
                net_1336 += f["net_free"] * weight
        if balance < min_balance:
            min_balance = balance
    net_y1_after_ops = net_y1 - ANNUAL_OPS
    net_1336_after_ops = net_1336 - 2 * ANNUAL_OPS
    return {
        "gross_y1": gross_y1, "gross_1336": gross_1336,
        "net_y1": net_y1_after_ops, "net_1336": net_1336_after_ops,
        "saldo36": balance, "min_balance": min_balance,
        "audit_pool": audit_pool, "dropped": dropped,
        "runway36": balance / MONTHLY_OPS if balance > 0 else 0.0,
    }


def fmt(x: float) -> str:
    return f"{x:,.0f}"


def pct(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + "%"


# ----------------------------------------------------------------------------
# OUTPUT
# ----------------------------------------------------------------------------

def print_header() -> None:
    print("=" * 100)
    print("SIMULASI FEE LEBAR FOREGUILD — sweep tarif x rezim pasar (36 bulan)")
    print("Setup fee tetap 500 sDAI/engagement di semua tarif. Fee dalam sDAI")
    print("(terpeg USD): harga BTC tidak memukul revenue langsung; rezim bekerja")
    print("lewat volume demand, ukuran pool, dan toleransi fee sponsor.")
    print("Semua parameter rezim & elastisitas = ASUMSI berlabel, bukan data.")
    print("=" * 100)
    print()
    print("Profil elastisitas per rezim (eps_low <= 2% acuan / eps_high > 2%):")
    seen = []
    for name, sc in SCENARIOS.items():
        for (a, b, pm, cm, el, eh) in sc["phases"]:
            key = (el, eh)
            if key not in seen:
                seen.append(key)
    print(f"  {'Profil':<28} {'eps_low':>8} {'eps_high':>9}")
    labels = {(0.7, 1.5): "dasar / jangkar / crash-awal",
              (0.9, 1.7): "demand-rendah",
              (0.5, 1.2): "demand-tinggi",
              (1.1, 2.0): "bearish-fear",
              (0.35, 0.9): "bullish-greed",
              (1.3, 2.2): "crash-kolaps (bln 7-12)",
              (1.0, 1.8): "crash-pulih (bln 13-24)",
              (0.8, 1.6): "crash-akhir (bln 25-36)"}
    for (el, eh) in seen:
        print(f"  {labels.get((el, eh), ''):<28} {el:>8.2f} {eh:>9.2f}")
    print()
    print("Pengali demand relatif terhadap laju pada tarif acuan 2%:")
    print(f"  {'Fee':>6} | " + " | ".join(
        f"{labels.get(k, '')[:18]:>18}" for k in
        [(0.7, 1.5), (1.1, 2.0), (0.35, 0.9), (1.3, 2.2)]))
    for fee in FEE_SWEEP:
        row = " | ".join(
            f"{demand_mult(fee, el, eh):>18.2f}x" for (el, eh) in
            [(0.7, 1.5), (1.1, 2.0), (0.35, 0.9), (1.3, 2.2)])
        print(f"  {pct(fee):>6} | {row}")
    print(f"  (plafon kejenuhan ASUMSI: {MAX_DEMAND_MULT:.1f}x — pasar proses")
    print("   seleksi terbatas; memotong tarif tidak melipatgandakan putaran)")
    print()


def print_breakeven() -> None:
    print("=" * 100)
    print("POOL BREAK-EVEN PER TARIF (kontribusi per engagement >= 0)")
    print("Lantai kebijakan MIN_POOL = $50.000 (warisan fee-model.md). Di bawah")
    print("tarif +-1,8%, pool break-even MELEBIHI lantai kebijakan: engagement")
    print("antara $50 rb dan pool break-even tetap merugi walau diterima.")
    print("=" * 100)
    for fee in FEE_SWEEP:
        print(f"  Fee {pct(fee):>5}: pool break-even ${fmt(breakeven_pool(fee))}")
    print()


def print_results() -> dict:
    print("=" * 100)
    print("HASIL PER REZIM — NET Treasury setelah ops (USD setara)")
    print("NetTh1 = tahun-1 (jangka pendek); Net13-36 = bulan 13-36 kumulatif")
    print("(jangka panjang); Saldo36 = saldo bebas akhir; MinSaldo = titik")
    print("terendah saldo (= kebutuhan modal awal bila negatif).")
    print("=" * 100)
    results = {}
    for name, sc in SCENARIOS.items():
        print(f"\n-- Rezim: {name} — {sc['alasan']} --")
        print(f"  {'Fee':>6} {'GrossTh1':>11} {'NetTh1':>11} "
              f"{'Net13-36':>12} {'Saldo36':>12} {'MinSaldo':>11} "
              f"{'Runway36':>9}")
        results[name] = {}
        for fee in FEE_SWEEP:
            r = simulate(sc, fee)
            results[name][fee] = r
            print(f"  {pct(fee):>6} {fmt(r['gross_y1']):>11} "
                  f"{fmt(r['net_y1']):>11} {fmt(r['net_1336']):>12} "
                  f"{fmt(r['saldo36']):>12} {fmt(r['min_balance']):>11} "
                  f"{r['runway36']:>8.1f}b")
    print()
    return results


def print_optima(results: dict) -> None:
    print("=" * 100)
    print("TARIF OPTIMAL PER REZIM PER HORIZON (argmax NET)")
    print("ST = jangka pendek (tahun-1); LT = jangka panjang (bulan 13-36).")
    print("Baris bertanda * = CROSSOVER: tarif pemenang ST dan LT berbeda.")
    print("=" * 100)
    print(f"  {'Rezim':<15} {'Fee ST':>7} {'NetTh1':>11} {'Fee LT':>7} "
          f"{'Net13-36':>12} {'Fee Total36':>12}")
    for name, per_fee in results.items():
        best_y1 = max(FEE_SWEEP, key=lambda f: per_fee[f]["net_y1"])
        best_lt = max(FEE_SWEEP, key=lambda f: per_fee[f]["net_1336"])
        best_tot = max(FEE_SWEEP, key=lambda f: per_fee[f]["saldo36"])
        mark = " *" if best_y1 != best_lt else ""
        print(f"  {name:<15} {pct(best_y1):>7} "
              f"{fmt(per_fee[best_y1]['net_y1']):>11} {pct(best_lt):>7} "
              f"{fmt(per_fee[best_lt]['net_1336']):>12} {pct(best_tot):>12}"
              f"{mark}")
    print()


def print_robustness(results: dict) -> None:
    print("=" * 100)
    print("KETAHANAN LINTAS REZIM PER TARIF (7 rezim, bobot sama — ASUMSI")
    print("pembobotan: tidak ada rezim yang dianggap lebih mungkin).")
    print("Total = jumlah NET semua rezim; Worst = rezim terburuk (maximin).")
    print("Modal awal maks = kebutuhan seed terbesar lintas rezim.")
    print("=" * 100)
    print(f"  {'Fee':>6} {'TotalTh1':>12} {'WorstTh1':>11} {'Total36':>13} "
          f"{'Worst36':>12} {'SeedMaks':>11}")
    for fee in FEE_SWEEP:
        tot_y1 = sum(results[n][fee]["net_y1"] for n in results)
        worst_y1 = min(results[n][fee]["net_y1"] for n in results)
        tot_36 = sum(results[n][fee]["saldo36"] for n in results)
        worst_36 = min(results[n][fee]["saldo36"] for n in results)
        seed = max(-results[n][fee]["min_balance"] for n in results)
        print(f"  {pct(fee):>6} {fmt(tot_y1):>12} {fmt(worst_y1):>11} "
              f"{fmt(tot_36):>13} {fmt(worst_36):>12} {fmt(seed):>11}")
    print()
    print("Catatan: Saldo36 belum termasuk audit pool (aset terbatas) dan")
    print("dispute reserve yang belum rilis di bulan ke-36. Engagement di")
    print("bawah pool minimum $50 rb (pool efektif) ditolak di semua rezim;")
    print("pada tarif rendah, engagement kecil yang lolos lantai tetap bisa")
    print("berkontribusi negatif — lihat tabel pool break-even di atas.")


if __name__ == "__main__":
    print_header()
    print_breakeven()
    res = print_results()
    print_optima(res)
    print_robustness(res)
