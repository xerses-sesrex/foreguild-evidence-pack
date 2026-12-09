#!/usr/bin/env python3
"""
fee_sim.py — Simulasi model fee Foreguild (kontes Seer / FAO Operating Plan).

Menjalankan model fee blueprint-v2 secara mekanis:
  - Skema A: service fee 2% flat + setup fee 500 sDAI per engagement.
  - Skema B: tiered — 2% untuk pool <= $1 jt, 1,5% untuk pool > $1 jt
             (tarif bracket berlaku ke SELURUH pool, sesuai redaksi
             blueprint-v2 §8) + setup fee 500 sDAI.
Fee dibebankan ke sponsor DI ATAS pool (bukan potongan dari penerima).

Sumber angka terverifikasi (blueprint-v2.md + seer-research-digest.md):
  - Pool Zcash Q4 grants      : $5.870.000
  - Pool Gitcoin Deep Funding : $350.000
  - Setup fee 500 sDAI, tarif 2%, ambang tier $1 jt / 1,5% (blueprint §3, §8)

Semua angka lain adalah ASUMSI pemodelan — ditandai di konstanta di bawah
dan TIDAK boleh dikutip sebagai data.

Jalankan:  python3 fee_sim.py        (stdlib saja)
Semua angka dalam setara USD; denominasi on-chain = sDAI (blueprint §3/§5).
"""

# ----------------------------------------------------------------------------
# KONSTANTA MODEL
# ----------------------------------------------------------------------------

# --- Parameter fee (dari blueprint-v2 §3 & §8 — keputusan desain yang diuji) ---
SETUP_FEE = 500.0            # sDAI per engagement, dibayar sponsor
RATE_A = 0.02                # Skema A: 2% flat dari pool
TIER_THRESHOLD = 1_000_000.0 # Skema B: ambang tier
RATE_B_LOW = 0.02            # Skema B: pool <= ambang -> 2%
RATE_B_HIGH = 0.015          # Skema B: pool >  ambang -> 1,5% (seluruh pool)

# --- Pool terverifikasi (digest 8 Des 2026 — satu-satunya pool berangka) ---
POOL_ZCASH = 5_870_000.0     # Zcash Q4 grants
POOL_DEEP = 350_000.0        # Gitcoin Deep Funding (98 repo)

# --- ASUMSI tumpukan biaya per engagement (BUKAN data) ---
# ASUMSI: biaya pembuatan pasar + rubric = 450 sDAI flat per engagement.
#   Alasan: gas Gnosis Chain murah; komponen utama = komputasi Spec Agent +
#   penyusunan rubric. Sengaja di bawah setup fee 500 (blueprint §3: setup
#   fee "menutup biaya pembuatan pasar + rubric") dengan margin tipis.
COST_MARKET_RUBRIC = 450.0
# ASUMSI: biaya juror/assessor = 0,30% dari pool, lantai 800, plafon 20.000.
#   Alasan: juror manusia menilai subset 10-15% berkas (blueprint §4) +
#   komputasi model assessor; ukuran putaran dipakai sebagai proksi jumlah
#   berkas. Lantai = panel juror minimum tetap ada; plafon = ekonomi skala.
JUROR_RATE = 0.003
JUROR_MIN = 800.0
JUROR_CAP = 20_000.0
# ASUMSI: audit-pool skim = 10% dari percentage fee, masuk sub-akun terbatas
#   (membayar Auditor Agent hanya bila keberatannya menang — blueprint §4).
AUDIT_SKIM_RATE = 0.10
# ASUMSI: dispute reserve = 5% dari percentage fee, ditahan sebagai cadangan
#   bond Reality.eth/Kleros; kembali ke saldo bebas 12 bulan setelah bulan
#   engagement bila tidak ada sengketa yang menang (simulasi dasar: 0 sengketa).
DISPUTE_RESERVE_RATE = 0.05
RESERVE_RELEASE_MONTHS = 12
# ASUMSI: biaya operasional tetap = 3.000 sDAI/bulan (36.000/tahun).
#   Alasan: FAO tanpa staf bergaji (blueprint §4) — biaya tetap = komputasi
#   agen + infrastruktur + pemeliharaan kontrak, berjalan sejak bulan 1.
MONTHLY_OPS = 3_000.0
ANNUAL_OPS = MONTHLY_OPS * 12

MONTHS = 36

# ----------------------------------------------------------------------------
# FUNGSI MODEL
# ----------------------------------------------------------------------------

def pct_fee(pool: float, scheme: str) -> float:
    """Percentage fee saja (tanpa setup fee)."""
    if scheme == "A":
        return RATE_A * pool
    if scheme == "B":
        rate = RATE_B_LOW if pool <= TIER_THRESHOLD else RATE_B_HIGH
        return rate * pool
    raise ValueError(scheme)


def gross_fee(pool: float, scheme: str) -> float:
    """Total fee yang dibayar sponsor = percentage fee + setup fee."""
    return pct_fee(pool, scheme) + SETUP_FEE


def juror_cost(pool: float) -> float:
    return max(JUROR_MIN, min(JUROR_CAP, JUROR_RATE * pool))


def engagement_flows(pool: float, scheme: str) -> dict:
    """Arus kas satu engagement pada bulan ia berjalan.

    gross        : fee masuk Treasury (yang dihitung FGCF-365)
    direct_cost  : biaya pasar+rubric dan juror/assessor (keluar bulan itu)
    audit_skim   : pindah ke audit pool (terbatas, tetap aset Treasury)
    reserve      : dispute reserve (terbatas, rilis +12 bulan)
    net_free     : kontribusi bersih ke saldo bebas bulan itu
    """
    pf = pct_fee(pool, scheme)
    gross = pf + SETUP_FEE
    direct = COST_MARKET_RUBRIC + juror_cost(pool)
    skim = AUDIT_SKIM_RATE * pf
    reserve = DISPUTE_RESERVE_RATE * pf
    return {
        "pool": pool,
        "pct_fee": pf,
        "gross": gross,
        "direct_cost": direct,
        "audit_skim": skim,
        "reserve": reserve,
        "net_free": gross - direct - skim - reserve,
    }


def fmt(x: float) -> str:
    return f"{x:,.0f}"


def fmt2(x: float) -> str:
    return f"{x:,.2f}"


# ----------------------------------------------------------------------------
# 1. TABEL TARIF EFEKTIF
# ----------------------------------------------------------------------------

def print_effective_rates() -> None:
    pools = [5_000, 10_000, 25_000, 50_000, 100_000, 250_000, 350_000,
             500_000, 1_000_000, 2_000_000, 5_870_000]
    print("=" * 78)
    print("1. TARIF EFEKTIF (fee total / pool) — Skema A vs Skema B")
    print("=" * 78)
    print(f"{'Pool':>12} | {'Fee A':>12} {'Eff A':>7} | {'Fee B':>12} {'Eff B':>7}")
    print("-" * 78)
    for p in pools:
        fa, fb = gross_fee(p, "A"), gross_fee(p, "B")
        print(f"{fmt(p):>12} | {fmt(fa):>12} {fa / p * 100:>6.2f}% | "
              f"{fmt(fb):>12} {fb / p * 100:>6.2f}%")
    print()
    print("Catatan cliff Skema B: pool tepat $1.000.000 -> fee B $20.500;")
    print("pool $1.000.001 -> fee B $15.500. Melintasi ambang justru menurunkan")
    print("fee absolut sebesar $5.000 (efek tarif bracket ke seluruh pool).")
    print()


# ----------------------------------------------------------------------------
# 2. KONTRIBUSI PER ENGAGEMENT + BREAK-EVEN
# ----------------------------------------------------------------------------

def print_contributions() -> None:
    pools = [5_000, 25_000, 100_000, 350_000, 1_000_000, 5_870_000]
    print("=" * 78)
    print("2. KONTRIBUSI BERSIH PER ENGAGEMENT (fee - biaya langsung - skim - reserve)")
    print("=" * 78)
    for scheme in ("A", "B"):
        print(f"-- Skema {scheme} --")
        print(f"{'Pool':>12} {'Gross':>12} {'Biaya':>10} {'Skim':>10} "
              f"{'Reserve':>10} {'Net bebas':>12}")
        for p in pools:
            f = engagement_flows(p, scheme)
            print(f"{fmt(p):>12} {fmt(f['gross']):>12} "
                  f"{fmt(f['direct_cost']):>10} {fmt(f['audit_skim']):>10} "
                  f"{fmt(f['reserve']):>10} {fmt(f['net_free']):>12}")
        print()
    print(f"Break-even terhadap biaya operasional tetap ASUMSI "
          f"${fmt(ANNUAL_OPS)}/tahun:")
    for scheme in ("A", "B"):
        parts = []
        for p in (100_000, 350_000, 1_000_000, 5_870_000):
            net = engagement_flows(p, scheme)["net_free"]
            if net <= 0:
                parts.append(f"pool {fmt(p)}: tidak pernah")
            else:
                import math
                parts.append(f"pool {fmt(p)}: {math.ceil(ANNUAL_OPS / net)}x/thn")
        print(f"  Skema {scheme}: " + " | ".join(parts))
    print("  Pool di bawah +- $44 rb: kontribusi per engagement NEGATIF pada")
    print("  kedua skema (lantai biaya juror 800 + biaya pasar/rubric 450")
    print("  mengalahkan fee) — lihat baris pool 5.000 dan 25.000 di tabel.")
    print()


# ----------------------------------------------------------------------------
# 3. TAHUN-1: KASUS DASAR & KASUS LANTAI (laju tahunan, mengikuti blueprint)
# ----------------------------------------------------------------------------

def year_summary(engagements, scheme):
    """engagements: list of (pool, count_per_year boleh pecahan utk annualisasi)."""
    gross = direct = skim = reserve = net = 0.0
    for pool, count in engagements:
        f = engagement_flows(pool, scheme)
        gross += f["gross"] * count
        direct += f["direct_cost"] * count
        skim += f["audit_skim"] * count
        reserve += f["reserve"] * count
        net += f["net_free"] * count
    net_after_ops = net - ANNUAL_OPS
    return gross, direct, skim, reserve, net_after_ops


def print_year1() -> None:
    print("=" * 78)
    print("3. TAHUN-1 — KASUS DASAR (blueprint: hanya pool terverifikasi)")
    print("   Kasus dasar  = 1x Zcash $5,87 jt + 1x Deep Funding $350 rb")
    print("   Kasus lantai = laju tahunan: 0,5x Zcash-skala + 1x Deep Funding")
    print("=" * 78)
    base = [(POOL_ZCASH, 1), (POOL_DEEP, 1)]
    floor = [(POOL_ZCASH, 0.5), (POOL_DEEP, 1)]
    for name, eng in (("DASAR", base), ("LANTAI", floor)):
        for scheme in ("A", "B"):
            g, d, s, r, net = year_summary(eng, scheme)
            print(f"{name} Skema {scheme}: gross {fmt(g):>10} | biaya langsung "
                  f"{fmt(d):>8} | skim {fmt(s):>8} | reserve {fmt(r):>8} | "
                  f"NET setelah ops {fmt(net):>10}")
    print()


# ----------------------------------------------------------------------------
# 4. SIMULASI BULANAN 36 BULAN — GRID SKENARIO
# ----------------------------------------------------------------------------
# Jadwal engagement (bulan ke-, 1..36). "dasar" dan "lantai" hanya memakai
# pool terverifikasi. "tumbuh" adalah ASUMSI skenario eksplorasi (pool
# menengah tambahan) — BUKAN data dan di luar klaim tahun-1 dokumen final.

SCENARIOS = {
    "lantai":  # Zcash-skala 1x per 2 tahun (bln 8, 32) + Deep Funding tahunan
        [(8, POOL_ZCASH), (32, POOL_ZCASH),
         (3, POOL_DEEP), (15, POOL_DEEP), (27, POOL_DEEP)],
    "dasar":   # Zcash + Deep Funding setiap tahun
        [(4, POOL_ZCASH), (16, POOL_ZCASH), (28, POOL_ZCASH),
         (10, POOL_DEEP), (22, POOL_DEEP), (34, POOL_DEEP)],
    "tumbuh":  # ASUMSI eksplorasi: dasar + pool menengah thn-2/3
        [(4, POOL_ZCASH), (16, POOL_ZCASH), (28, POOL_ZCASH),
         (10, POOL_DEEP), (22, POOL_DEEP), (34, POOL_DEEP),
         (18, 500_000), (24, 500_000),
         (27, 500_000), (30, 500_000), (30, 1_000_000),
         (33, 500_000), (36, 500_000)],
}


def simulate(schedule, scheme):
    by_month = {}
    for month, pool in schedule:
        by_month.setdefault(month, []).append(pool)
    balance = 0.0          # saldo bebas Treasury
    audit_pool = 0.0       # sub-akun terbatas
    restricted = 0.0       # dispute reserve yang sedang ditahan
    releases = {}          # bulan -> reserve yang rilis
    gross_y1 = net_y1 = 0.0
    min_balance, min_month = 0.0, 0
    snap = {}
    for m in range(1, MONTHS + 1):
        balance -= MONTHLY_OPS
        if m in releases:
            balance += releases[m]
            restricted -= releases[m]
        for pool in by_month.get(m, []):
            f = engagement_flows(pool, scheme)
            balance += f["net_free"]
            audit_pool += f["audit_skim"]
            restricted += f["reserve"]
            rel = m + RESERVE_RELEASE_MONTHS
            if rel <= MONTHS:
                releases[rel] = releases.get(rel, 0.0) + f["reserve"]
            if m <= 12:
                gross_y1 += f["gross"]
                net_y1 += f["net_free"]
        if m <= 12:
            pass
        if balance < min_balance:
            min_balance, min_month = balance, m
        if m in (12, 24, 36):
            snap[m] = balance
    net_y1_after_ops = net_y1 - ANNUAL_OPS
    runway = snap[36] / MONTHLY_OPS if snap[36] > 0 else 0.0
    return {
        "gross_y1": gross_y1, "net_y1": net_y1_after_ops,
        "snap": snap, "audit_pool": audit_pool, "restricted": restricted,
        "min_balance": min_balance, "min_month": min_month,
        "runway": runway,
    }


def print_simulation() -> None:
    print("=" * 78)
    print("4. SIMULASI BULANAN 36 BULAN — saldo bebas Treasury (USD setara)")
    print("   Ops 3.000/bln sejak bulan 1; reserve rilis +12 bln; 0 sengketa.")
    print("=" * 78)
    print(f"{'Skenario':<9} {'Skema':<6} {'GrossTh1':>10} {'NetTh1':>10} "
          f"{'Bln12':>11} {'Bln24':>11} {'Bln36':>11} {'Audit36':>10} "
          f"{'Runway36':>9} {'MinSaldo':>11}")
    for name, sched in SCENARIOS.items():
        for scheme in ("A", "B"):
            r = simulate(sched, scheme)
            print(f"{name:<9} {scheme:<6} {fmt(r['gross_y1']):>10} "
                  f"{fmt(r['net_y1']):>10} {fmt(r['snap'][12]):>11} "
                  f"{fmt(r['snap'][24]):>11} {fmt(r['snap'][36]):>11} "
                  f"{fmt(r['audit_pool']):>10} {r['runway']:>8.1f}b "
                  f"{fmt(r['min_balance']):>11}")
    print()
    r = simulate(SCENARIOS["dasar"], "A")
    print(f"Catatan modal awal: pada skenario dasar, saldo menyentuh titik")
    print(f"terendah {fmt(r['min_balance'])} (bulan {r['min_month']}) sebelum "
          f"engagement pertama")
    print("masuk — Treasury butuh modal awal/talangan sebesar itu (ASUMSI modal")
    print("awal tidak dimodelkan; ini kebutuhan desain, bukan angka revenue).")
    print("Runway36 = saldo bebas bulan-36 / biaya ops bulanan (bulan bertahan")
    print("bila inflow berhenti total setelah bulan ke-36).")


if __name__ == "__main__":
    print_effective_rates()
    print_contributions()
    print_year1()
    print_simulation()
