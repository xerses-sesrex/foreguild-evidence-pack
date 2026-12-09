#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
security_sim_rounds.py — Uji ULANG 3 ronde atas uji keamanan mekanisme
Foreguild (9 Des 2026). Perintah Tak: "test lagi minimal 3x".

Ini BUKAN menjalankan ulang skrip deterministik yang sama: setiap ronde
mengubah seed Monte Carlo DAN menjitter konstanta ASUMSI kunci ±25-50%
ke arah yang dinyatakan (Ronde 2 = menguntungkan penyerang; Ronde 3 =
campuran/defender-favorable), lalu mengecek dua hal per vektor serangan
dari security-test.md:
  (a) arah vonis asal masih berdiri (parameter blueprint tetap defisien
      pada arah yang sama; wash FGCF tetap dapat dieksploitasi TANPA
      perbaikan), dan
  (b) MITIGASI usulan security-test.md masih memenuhi targetnya pada
      kondisi ronde itu.

Ronde 1 = kondisi security_sim.py persis (reproduksi baseline sudah
diverifikasi terpisah: output security_sim.py byte-identik dengan S9
security-test.md, 21.515 karakter, diff kosong).

Model biaya serang futarchy diwarisi dari security_sim.py / feature_sim.py:
  F = turnover x likuiditas x hari; biaya = F x delta/2 + 0,5 x F x g
  (proposal belanja & parameter: g = 0).
Konstanta SUMBER (blueprint-v2 / fee-model / feature-test) tidak dijitter;
yang dijitter hanya konstanta ASUMSI, ditabelkan di output.
"""

import math
import random

# ---------------------------------------------------------------- fmt


def fi(x):
    return f"{int(round(x)):,}".replace(",", ".")


def fd(x, dec=2):
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def ratio(cost, gain):
    return cost / gain if gain else float("inf")


def tag(ok):
    return "[LOLOS ]" if ok else "[GAGAL ]"


# ---------------------------------------------------------------- model warisan

def attack_cost(liq, days, delta, turnover, g=0.0):
    F = turnover * liq * days
    return F * delta / 2 + 0.5 * F * g


def guardian_bond(pool):
    return min(10_000, max(3_000, 0.00125 * pool))


ZCASH_POOL = 5_870_000
DF_POOL = 350_000
ZCASH_FEE = 0.02 * ZCASH_POOL + 500          # 117.900
MULT_LOCK = 20                                # pengali lantai terkunci
FLOOR_MIN = 250_000

# ---------------------------------------------------------------- parameter ronde
# guard_dmg: [DF berjalan, DF+luncur, Zcash berjalan, Zcash+luncur]
#   R1 = kolom R1 security-test S6a; R2 = kolom R2-nya; R3 = R1 x 0,7.

ROUNDS = [
    dict(
        name="RONDE 1 — DASAR (kondisi security_sim.py)",
        seed=20261209,
        tov_adv=0.15, tov_base=0.25, opp_cap=0.06, opp_dmg=0.06, gas=5,
        lock_days=3, pwin=0.20, bribe_mult=5, flip_eff=0.70, juror_pool=30,
        craft=75, poison_shift=0.30, uplift=500,
        sig_hon=8.0, targ_noise=4.0, atk_sigma=16.0,
        farm_cost=8, audit_cost=40, valid_farm=0.37, valid_hon=0.95,
        guard_dmg=[173, 1_673, 2_895, 4_395],
        sig_curve=[65, 85, 95], milestone=0.35,
        syb_craft=50, syb_p=0.02, syb_miss=0.05,
        fgcf_base=125_400, oi=1_000_000, kl_premium=2.0, kl_pcorr=0.90,
        p_grow=0.20,
    ),
    dict(
        name="RONDE 2 — MERUGIKAN / attacker-favorable",
        seed=20261210,
        tov_adv=0.10, tov_base=0.17, opp_cap=0.04, opp_dmg=0.09, gas=3,
        lock_days=2, pwin=0.30, bribe_mult=7, flip_eff=0.90, juror_pool=20,
        craft=50, poison_shift=0.40, uplift=650,
        sig_hon=10.0, targ_noise=6.0, atk_sigma=20.0,
        farm_cost=5, audit_cost=55, valid_farm=0.50, valid_hon=0.88,
        guard_dmg=[259, 2_509, 4_342, 6_592],
        sig_curve=[75, 92, 98], milestone=0.45,
        syb_craft=35, syb_p=0.025, syb_miss=0.075,
        fgcf_base=75_240, oi=1_000_000, kl_premium=1.5, kl_pcorr=0.75,
        p_grow=0.10,
    ),
    dict(
        name="RONDE 3 — CAMPURAN / defender-favorable",
        seed=20261211,
        tov_adv=0.20, tov_base=0.30, opp_cap=0.075, opp_dmg=0.045, gas=6,
        lock_days=4, pwin=0.15, bribe_mult=4, flip_eff=0.60, juror_pool=40,
        craft=100, poison_shift=0.25, uplift=400,
        sig_hon=6.5, targ_noise=3.0, atk_sigma=14.0,
        farm_cost=11, audit_cost=30, valid_farm=0.30, valid_hon=0.97,
        guard_dmg=[121, 1_171, 2_027, 3_077],
        sig_curve=[55, 78, 90], milestone=0.30,
        syb_craft=65, syb_p=0.015, syb_miss=0.025,
        fgcf_base=175_560, oi=300_000, kl_premium=2.5, kl_pcorr=0.95,
        p_grow=0.35,
    ),
]

RES = {}  # RES[seksi][idx_ronde] = (vonis_berdiri, mitigasi_lolos|None)


def record(sec, idx, verdict_hold, mit_hold):
    RES.setdefault(sec, {})[idx] = (verdict_hold, mit_hold)


# ---------------------------------------------------------------- S1a

def s1a(P, idx):
    print("-" * 78)
    print("S1a — sniping TWAP + re-verifikasi eksekusi")
    tov = P["tov_adv"]
    # invariansi spike (lantai baris 25 rb = 500 rb)
    tot = attack_cost(500_000, 7, 0.05, tov)
    sp1 = attack_cost(500_000, 1, 0.35, tov)
    sp2 = attack_cost(500_000, 2, 0.175, tov)
    inv = abs(tot - sp1) < 1 and abs(tot - sp2) < 1
    print(f"  invariansi spike: tahan ${fi(tot)} vs spike1 ${fi(sp1)} vs spike2 ${fi(sp2)} -> {inv}")
    worst_no = 9.9
    worst_yes = 9.9
    for line in (10_000, 25_000, 50_000):
        fl = max(FLOOR_MIN, MULT_LOCK * line)
        c7 = attack_cost(fl, 7, 0.05, tov)
        c14 = attack_cost(fl, 14, 0.05, tov)
        worst_no = min(worst_no, ratio(c7, line))
        worst_yes = min(worst_yes, ratio(c14, line))
        print(f"  baris ${fi(line):>7}: tanpa re-verif {fd(ratio(c7, line))}x | dengan re-verif {fd(ratio(c14, line))}x")
    verdict = worst_no < 1.0
    mit = worst_yes >= 1.0
    print(f"  (a) vonis berdiri (tanpa re-verif terburuk {fd(worst_no)}x < 1): {verdict}")
    print(f"  (b) mitigasi re-verifikasi >= 1x semua baris (terburuk {fd(worst_yes)}x): {tag(mit)}")
    record("1a", idx, verdict, mit)
    return worst_yes


# ---------------------------------------------------------------- S1b

def s1b(P, idx):
    print("-" * 78)
    print("S1b — pemalsuan lantai likuiditas")
    tov, opp = P["tov_adv"], P["opp_cap"]
    floor_nom, gain = 500_000, 25_000
    worst = 9.9
    blocked_all = True
    for lh in (20_000, 50_000, 100_000):
        fake = (floor_nom - lh) * opp * 14 / 365
        real = attack_cost(lh, 14, 0.05, tov)
        tot = fake + real
        worst = min(worst, ratio(tot, gain))
        # mitigasi: lantai minimum tertimbang-waktu + gugur-menunggu.
        # modal palsu terkunci 44 hari (7 TWAP + 7 tunda + maks 30 menunggu);
        # gain TIDAK dapat direalisasikan selama likuiditas jujur < lantai.
        fake44 = (floor_nom - lh) * opp * 44 / 365
        attempt = fake44 + real
        eff = attempt / P["p_grow"]
        print(f"  lik.jujur ${fi(lh):>7}: tanpa mitigasi total ${fi(tot)} = {fd(ratio(tot, gain))}x | "
              f"mitigasi: biaya percobaan ${fi(attempt)}, gain terblokir (lh < lantai), "
              f"biaya/sukses harap {fd(ratio(eff, gain))}x")
        if lh >= floor_nom:
            blocked_all = False
    verdict = worst < 1.0
    mit = blocked_all  # gain tak terealisasi pada semua sel uji lh < lantai
    print(f"  (a) vonis berdiri (terburuk {fd(worst)}x < 1): {verdict}")
    print(f"  (b) mitigasi: gain terblokir selama lh < lantai di semua sel: {tag(mit)} "
          f"(bila lh mencapai lantai, perlindungan kembali ke rasio S1a)")
    record("1b", idx, verdict, mit)


# ---------------------------------------------------------------- S1c

def s1c(P, idx):
    print("-" * 78)
    print("S1c — proposal parameter keamanan di rezim dasar")
    tov = P["tov_adv"]
    gains = [6_338, 21_000, 47_000, 25_000]
    if idx == 1:
        gains = [int(g * 1.30) for g in gains]     # nilai berisiko naik R2
    if idx == 2:
        gains = [int(g * 0.80) for g in gains]
    c_base = attack_cost(100_000, 5, 0.01, tov)
    verdict = all(ratio(c_base, g) < 0.25 for g in gains)
    worst_mit = 9.9
    for g in gains:
        fl = max(FLOOR_MIN, MULT_LOCK * g)
        c = attack_cost(fl, 14, 0.05, tov)
        worst_mit = min(worst_mit, ratio(c, g))
    mit = worst_mit >= 1.0
    print(f"  biaya rezim dasar ${fi(c_base)} vs gain {fi(min(gains))}-{fi(max(gains))} -> vonis berdiri: {verdict}")
    print(f"  (b) mitigasi klasifikasi konstitusional (lantai 20x nilai berisiko): terburuk {fd(worst_mit)}x {tag(mit)}")
    record("1c", idx, verdict, mit)


# ---------------------------------------------------------------- S2

def s2(P, idx):
    print("-" * 78)
    print("S2 — fee wash FGCF-365: tanpa perbaikan vs DENGAN perbaikan")
    opp, gas, base = P["opp_cap"], P["gas"], P["fgcf_base"]
    # (a) TANPA perbaikan: siklus batal (akuntansi bruto saat pendanaan)
    worst_impas = 0
    for pool in (DF_POOL, ZCASH_POOL):
        fee = 0.02 * pool + 500
        lock = (pool + fee) * opp * P["lock_days"] / 365 + gas
        impas = lock / (fee / base)
        worst_impas = max(worst_impas, impas)
        print(f"  tanpa fix: pool ${fi(pool):>9} delta ${fi(fee):>8} biaya ${fi(lock):>7} stake impas ${fi(impas)}")
    fee_z = ZCASH_FEE
    lock_z = (ZCASH_POOL + fee_z) * opp * P["lock_days"] / 365 + gas
    print(f"  tanpa fix: x3 siklus Zcash delta ${fi(3 * fee_z)} biaya ${fi(3 * lock_z)}")
    verdict = worst_impas < 10_000  # impas jauh di bawah posisi realistis mana pun
    print(f"  (a) vonis LUBANG berdiri (wash murah, impas maks ${fi(worst_impas)}): {verdict}")
    # (b) DENGAN perbaikan: netting wajib + akuntansi penyelesaian + batal = 0
    ev_cancel = -lock_z  # delta 0, hanya biaya kunci+gas yang hilang
    # wash banyak engagement kecil ($50 rb = pool minimum fee-model):
    fee_small = 0.02 * 50_000 + 500
    k = math.ceil(fee_z / fee_small)
    profit_small = 125_000 * (k * fee_small / base) - k * fee_small
    # inflasi fee ASLI (engagement sungguhan sampai tutup, tanpa recapture pool):
    ev_genuine_nocap = -(fee_z) - ZCASH_POOL  # fee tertahan + pool benar-benar terdistribusi
    # dengan recapture pool via boneka (fraud S7b): laba = stake x delta/base - fee
    s_max = 125_000  # ASUMSI posisi maks 25% lantai pasar $500 rb
    profit_capture = s_max * (fee_z / base) - fee_z
    # dengan batas posisi 10% lantai (usulan penjaga tambahan):
    s_cap = 50_000
    profit_capture_capped = s_cap * (fee_z / base) - fee_z
    mit = (ev_cancel < 0) and (profit_small < 0)
    print(f"  dengan fix: siklus batal EV ${fi(ev_cancel)} (delta 0); wash {k} engagement kecil "
          f"laba maks ${fi(profit_small)}; fee asli tanpa recapture EV ${fi(ev_genuine_nocap)}")
    print(f"  (b) mitigasi (target wash EV <= 0): {tag(mit)}")
    print(f"  RESIDUAL fee-asli + recapture pool (fraud S7b): stake maks ${fi(s_max)} -> laba ${fi(profit_capture)} "
          f"(impas stake = basis FGCF ${fi(base)}); dengan batas posisi 10% lantai: laba ${fi(profit_capture_capped)}")
    record("2", idx, verdict, mit)
    return profit_capture


# ---------------------------------------------------------------- S3

def s3(P, idx):
    print("-" * 78)
    print("S3 — pump-and-dump triase")
    tov, pwin = P["tov_base"], P["pwin"]
    # (a) blueprint: peringkat snapshot -> snipe CPMM (tak bergantung turnover)
    L, d = 10_000, 1.0
    pos = L * (math.sqrt(1 + d) - 1)
    snipe = pos * d / (1 + d)
    verdict = snipe < pwin * 25_000 and snipe < pwin * 100_000
    print(f"  (a) snipe snapshot L=$10 rb d=100%: ${fi(snipe)} vs EV award 25 rb ${fi(pwin * 25_000)} "
          f"/ 100 rb ${fi(pwin * 100_000)} -> vonis berdiri: {verdict}")
    # (b) mitigasi: TWAP 5 hari + L_min + slot 70/30 (P(lolos|pompa #1) ~= 0,8 ASUMSI)
    def ev_adj(award):
        return 0.8 * pwin * award

    def hold(Lm, dd=1.0):
        return tov * Lm * 5 * dd / 2

    worst_doc = 9.9   # mitigasi tertulis tanpa angka L_min: uji pada L grid dokumen
    for award in (25_000, 100_000):
        for Lm in (10_000, 20_000):
            worst_doc = min(worst_doc, ratio(hold(Lm), ev_adj(award)))
    mit_doc = worst_doc >= 1.0
    print(f"  (b) mitigasi sebagaimana tertulis (L grid dokumen): terburuk {fd(worst_doc)}x {tag(mit_doc)}")
    record("3", idx, verdict, mit_doc)


# ---------------------------------------------------------------- S4a

JUROR_PAY = 50.0
SUBSET = [(98, 66), (500, 142), (2000, 179)]


def s4a(P, idx):
    print("-" * 78)
    print("S4a — suap juror")
    bribe = P["bribe_mult"] * JUROR_PAY
    eff = P["flip_eff"]
    # (a) konfigurasi naif: suap kontingen terverifikasi
    worst_roi = 0.0
    for N, n in SUBSET:
        p = n / N
        for need in (1, 2):
            cost = need * bribe * p * eff
            gain = p * eff * 25_000
            worst_roi = max(worst_roi, gain / cost if cost else 0)
    verdict = worst_roi > 10
    print(f"  (a) ROI suap kontingen terburuk (award 25 rb) {fd(worst_roi, 0)}x -> vonis berdiri: {verdict}")
    # (b) mitigasi tertulis: receipt-free -> bayar di muka ke seluruh pool;
    #     efikasi receipt-free = flip_eff x 0,5 (ASUMSI: juror dapat mengambil
    #     uang dan tetap jujur). Bond juror pada mitigasi (iv) TIDAK berangka
    #     di dokumen -> diuji pada 0.
    eff_rf = eff * 0.5
    upfront = P["juror_pool"] * bribe
    worst = 0.0
    for N, n in SUBSET:
        p = n / N
        for award in (25_000, 100_000):
            roi = (p * eff_rf * award) / upfront
            worst = max(worst, roi)
    mit = worst < 1.0
    print(f"  (b) mitigasi tertulis (pool {P['juror_pool']} x suap ${fi(bribe)} = ${fi(upfront)} di muka): "
          f"ROI terburuk {fd(worst)} {tag(mit)}")
    record("4a", idx, verdict, mit)


# ---------------------------------------------------------------- S4b

def s4b(P, idx):
    print("-" * 78)
    print("S4b — poisoning model assessor (clean-label)")
    craft, shift = P["craft"], P["poison_shift"]
    g25 = shift * 25_000
    # (a) tanpa mitigasi
    verdict = False
    rows = []
    for N, n in SUBSET:
        subs = (0.15 * n) / (n / N)
        cost = subs * craft
        rows.append((N, subs, cost))
        if cost < g25:
            verdict = True
    print(f"  (a) biaya racun vs gain award 25 rb ${fi(g25)}: " +
          ", ".join(f"N={N} ${fi(c)}" for N, s_, c in rows) + f" -> vonis berdiri: {verdict}")
    # (b) mitigasi tertulis: plafon klaster 5% -> pengali biaya x3
    worst = 9.9
    for N, subs, cost in rows:
        worst = min(worst, ratio(cost * 3, g25))
    mit = worst >= 1.0
    print(f"  (b) mitigasi plafon 5% (x3): rasio biaya/gain terburuk {fd(worst)}x {tag(mit)}")
    record("4b", idx, verdict, mit)


# ---------------------------------------------------------------- S4c

def s4c(P, idx):
    print("-" * 78)
    print("S4c — kolusi aplikant<->assessor (Monte Carlo)")
    rng = random.Random(P["seed"])
    M, K_R, SIG, NOISE = 600, 40, P["sig_hon"], P["targ_noise"]
    thr_mad = 8.7 * SIG / 8.0     # aturan rekalibrasi terkunci (rumus sigma)
    thr_bias = 3.8 * SIG / 8.0

    def portfolio(f, b):
        ncol = int(round(f * M))
        return [rng.gauss(b, SIG) if i < ncol else rng.gauss(0, SIG) for i in range(M)]

    def rand_hit(divs):
        s = rng.sample(divs, K_R)
        mad = sum(abs(x) for x in s) / K_R
        bias = sum(s) / K_R
        return mad > thr_mad or abs(bias) > thr_bias

    def targ_mad(divs, k_t):
        top = sorted(divs, key=lambda x: -abs(x + rng.gauss(0, NOISE)))[:k_t]
        return sum(abs(x) for x in top) / k_t

    def calibrate(k_t, trials=2000):
        cal = sorted(targ_mad(portfolio(0.0, 0.0), k_t) for _ in range(trials))
        return cal[int(0.995 * len(cal))]

    thr_t = calibrate(20)
    T = 3000
    cells = {}
    worst_rand = 1.0
    worst_comb = 1.0
    for f, b in ((0.05, 15), (0.05, 30), (0.10, 15), (0.10, 30)):
        hr = hg = 0
        for _ in range(T):
            divs = portfolio(f, b)
            r = rand_hit(divs)
            g = r or (targ_mad(divs, 20) > thr_t)
            hr += r
            hg += g
        cells[(f, b)] = (hr / T, hg / T)
        worst_rand = min(worst_rand, hr / T)
        worst_comb = min(worst_comb, hg / T)
        print(f"  f={fd(f * 100, 0)}% b=+{b}: deteksi acak {fd(hr / T * 100, 1)}% | gabungan {fd(hg / T * 100, 1)}%")
    verdict = worst_rand < 0.50
    mit = worst_comb >= 0.50
    print(f"  (a) vonis berdiri (deteksi acak terburuk {fd(worst_rand * 100, 1)}% < 50%): {verdict}")
    print(f"  (b) mitigasi audit tertarget k=20: deteksi gabungan terburuk {fd(worst_comb * 100, 1)}% {tag(mit)}")
    record("4c", idx, verdict, mit)
    return cells


# ---------------------------------------------------------------- S4d

def s4d(P, idx):
    print("-" * 78)
    print("S4d — gaming jendela rekalibrasi sigma")
    atk = P["atk_sigma"]
    # (a) sigma dari data assessor sendiri
    room_max = 0.0
    for q in (0.05, 0.25, 0.50, 1.00):
        s_est = math.sqrt((1 - q) * 64 + q * atk * atk)
        room_max = max(room_max, 3.8 * s_est / 8 - 3.8)
    verdict = room_max > 3.0
    print(f"  (a) ruang bias gratis maks (q->1, sigma serang {fd(atk, 0)}): +{fd(room_max)} poin -> vonis berdiri: {verdict}")
    # (b) mitigasi: sigma dari dispersi antar-juror + estimator robust
    #     (pengaruh terbatas ASUMSI: sigma_est = 8 x (1 + 0,25 q_j)) + lantai
    #     pelebaran 1,25x kalibrasi peluncuran.
    room_mit = 0.0
    for q in (0.05, 0.25, 0.50, 1.00):
        s_est = 8.0 * (1 + 0.25 * q)
        thr = min(3.8 * s_est / 8, 3.8 * 1.25)
        room_mit = max(room_mit, thr - 3.8)
    mit = room_mit <= 0.95 + 1e-9
    print(f"  (b) mitigasi: ruang bias residual maks +{fd(room_mit)} poin (<= pita pelebaran 1,25x = 0,95) {tag(mit)}")
    record("4d", idx, verdict, mit)


# ---------------------------------------------------------------- S5a

AUDIT_BASE_LOCK = 58.0
STAKE_LOCK = 174.0


def s5a(P, idx):
    print("-" * 78)
    print("S5a — farming bayaran dasar auditor")
    fc, ac = P["farm_cost"], P["audit_cost"]
    vf, vh = P["valid_farm"], P["valid_hon"]
    ev_farm_nogate = AUDIT_BASE_LOCK - fc
    verdict = ev_farm_nogate > 0
    ev_f = vf * AUDIT_BASE_LOCK - fc - (1 - vf) * STAKE_LOCK
    ev_h = vh * AUDIT_BASE_LOCK - ac - (1 - vh) * STAKE_LOCK
    mit = ev_f < 0 and ev_h >= 0
    print(f"  (a) EV petani tanpa gerbang +${fi(ev_farm_nogate)} -> vonis berdiri: {verdict}")
    print(f"  (b) mitigasi gerbang + stake $174: EV petani ${fi(ev_f)}, EV jujur ${fi(ev_h)} {tag(mit)}")
    record("5a", idx, verdict, mit)


# ---------------------------------------------------------------- S5b

def s5b(P, idx):
    print("-" * 78)
    print("S5b — griefing keberatan escrow")
    od = P["opp_dmg"]
    dmg_pool = ZCASH_POOL * od * 90 / 365
    lev = dmg_pool / 25.0
    verdict = lev > 100
    print(f"  (a) leverage konfigurasi kini (bond $25, bekukan seluruh pool): {fi(lev)}x -> vonis berdiri: {verdict}")
    worst = 9.9
    for C in (5_000, 50_000, 350_000):
        bond = max(100, 0.02 * C)
        worst = min(worst, bond / (C * od * 90 / 365))
    mit = worst >= 1.0
    print(f"  (b) mitigasi isolasi per-award + bond 2%: cakupan terburuk {fd(worst)}x {tag(mit)}")
    record("5b", idx, verdict, mit)


# ---------------------------------------------------------------- S6

GUARD_POOLS = [DF_POOL, DF_POOL, ZCASH_POOL, ZCASH_POOL]
GUARD_NAMES = ["DF berjalan", "DF + luncur", "Zcash berjalan", "Zcash + luncur"]


def s6(P, idx):
    print("-" * 78)
    print("S6 — penyalahgunaan guardian (a/b/c)")
    dmg = P["guard_dmg"]
    # 6a ekonomi bond terkunci + aturan strikes
    worst_cov = 9.9
    for pool, d in zip(GUARD_POOLS, dmg):
        worst_cov = min(worst_cov, guardian_bond(pool) / d)
    max_pause_90 = 30  # rantai pause 72 jam tanpa cooldown
    bound_with = 2 * max(dmg)          # 2 strikes -> rotasi kunci
    bound_without = max_pause_90 * max(dmg)
    mit6a = worst_cov >= 1.0 and bound_with < bound_without
    print(f"  6a: cakupan bond terkunci terburuk {fd(worst_cov)}x; kerusakan maks/90 hari: "
          f"tanpa aturan strikes ${fi(bound_without)} vs dengan aturan ${fi(bound_with)} {tag(mit6a)}")
    record("6a", idx, True, mit6a)
    # 6b: non-efek pause adalah koreksi teks spesifikasi (non-parametrik)
    print("  6b: daftar non-efek pause = koreksi teks; tidak ada parameter untuk dijitter -> TAHAN struktural")
    record("6b", idx, True, True)
    # 6c kolusi ratifikasi
    tov = P["tov_adv"]
    value = guardian_bond(ZCASH_POOL) + dmg[3]
    c_fake = attack_cost(100_000, 5, 0.01, tov)
    verdict6c = value / c_fake > 5
    fl = max(FLOOR_MIN, MULT_LOCK * value)
    c_strict = attack_cost(fl, 14, 0.05, tov)
    mit6c = ratio(c_strict, value) >= 1.0
    print(f"  6c: nilai terselamatkan ${fi(value)} vs biaya ratifikasi palsu ${fi(c_fake)} "
          f"(leverage {fd(value / c_fake, 1)}x) -> vonis berdiri: {verdict6c}")
    print(f"      mitigasi rezim ketat (lantai 20x): biaya ${fi(c_strict)} = {fd(ratio(c_strict, value))}x nilai {tag(mit6c)}")
    record("6c", idx, verdict6c, mit6c)


# ---------------------------------------------------------------- S7a

def sig_at(P, f):
    """Kelengkapan sinyal pada fraksi f (interpolasi linier dari kurva ronde)."""
    pts = [(0.0, 0.0), (0.4, P["sig_curve"][0]), (0.6, P["sig_curve"][1]), (0.8, P["sig_curve"][2]), (1.0, 100.0)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= f <= x1:
            return y0 + (y1 - y0) * (f - x0) / (x1 - x0)
    return 100.0


def s7a(P, idx):
    print("-" * 78)
    print("S7a — penghindaran refund pembatalan (panen informasi)")
    total = ZCASH_FEE + 500
    extr = {}
    for f in (0.4, 0.6, 0.8):
        pay = f * ZCASH_FEE + 500
        extr[f] = sig_at(P, f) / 100 * total - pay
    verdict = extr[0.6] > 0
    ms = P["milestone"]
    pre = sig_at(P, ms) / 100 * total - (ms * ZCASH_FEE + 500)
    post = sig_at(P, 0.8) / 100 * total - total  # sesudah tonggak: retensi 100%
    mit = post <= 0
    print(f"  (a) ekstraksi bersih batal f=0,6: ${fi(extr[0.6])} -> vonis berdiri: {verdict}")
    print(f"  (b) mitigasi retensi tonggak informasi (f={fd(ms)}): ekstraksi sesudah tonggak ${fi(post)} {tag(mit)}; "
          f"residual pra-tonggak ${fi(pre)} = nilai sinyal publik (harga triase/assessor terbuka untuk non-sponsor)")
    record("7a", idx, verdict, mit)


# ---------------------------------------------------------------- S7c

def s7c(P, idx):
    print("-" * 78)
    print("S7c — aplikasi Sybil pemenang palsu")
    rej = 1 - P["syb_miss"]
    verdict = False
    mit = True
    for s in (25, 50, 100):
        ev = s * P["syb_p"] * 25_000
        ev_nodep = ev - s * P["syb_craft"]
        ev_mit = ev - s * P["syb_craft"] - s * rej * 500
        if ev_nodep > 0:
            verdict = True
        if ev_mit >= 0:
            mit = False
        print(f"  Sybil {s:>3}: EV rebut ${fi(ev)} | tanpa deposit ${fi(ev_nodep)} | deposit $500+klaster ${fi(ev_mit)}")
    print(f"  (a) vonis berdiri: {verdict} | (b) mitigasi EV < 0 semua baris: {tag(mit)}")
    record("7c", idx, verdict, mit)


# ---------------------------------------------------------------- S8

def ladder_cum(b0, k):
    return b0 * (2 ** (k + 1) - 1)


def s8(P, idx):
    print("-" * 78)
    print("S8 — lapisan oracle: Reality.eth (a) & Kleros (b)")
    oi = P["oi"]
    # (a) keadaan blueprint: bond awal $50, reserve sengketa saja $6.220
    reserve = 6_220
    # pihak jujur memasang pada ronde genap: kumulatif = b0 x (2^(k+1)-1)/3
    k_die = None
    for k in range(0, 11):
        if 50 * (2 ** (k + 1) - 1) / 3 > reserve:
            k_die = k
            break
    verdict8a = k_die is not None and k_die <= 8
    print(f"  8a(a) bond $50 + reserve $6.220: pertahanan jujur kehabisan dana ~ronde {k_die} -> vonis berdiri: {verdict8a}")
    # (b) mitigasi: bond awal $1.000 + baris pertahanan >= 5% bunga terbuka.
    #     Uji bentuk deterren: penyerang harus mengunci lebih dari pertahanan
    #     jujur mampu membalas; EV serang dihitung dengan P(bertahan di Kleros).
    D = max(reserve, 0.05 * oi)
    p_surv = (1 - P["kl_pcorr"]) ** 2
    k_hon = 0
    for k in range(0, 11):
        if 1000 * (2 ** (k + 1) - 1) / 3 <= D:
            k_hon = k
    atk_lock = ladder_cum(1000, k_hon + 1)
    ev_atk = p_surv * oi - (1 - p_surv) * atk_lock
    mit8a = ev_atk < 0
    lit10 = 1000 * (2 ** 11 - 1) / 3  # kumulatif jujur literal sampai ronde 10
    print(f"  8a(b) mitigasi: baris pertahanan ${fi(D)} menahan jawaban jujur s.d. ronde {k_hon}; "
          f"kunci penyerang untuk melampaui ${fi(atk_lock)}; EV serang ${fi(ev_atk)} {tag(mit8a)}")
    print(f"       catatan literal: solvabilitas memasang terus s.d. ronde 10 butuh ${fi(lit10)} "
          f"(>> baris 5%) — mitigasi bekerja sebagai deterren + pendanaan banding, bukan tanding dana")
    record("8a", idx, verdict8a, mit8a)
    # 8b suap Kleros: vonis asal TAHAN bersyarat; diuji pada gain $300 rb
    # (ujung bawah rentang ASUMSI bunga terbuka dokumen).
    bribe_j = (200 + 50) * P["kl_premium"]
    total_bribe = (2 + 4 + 8) * bribe_j
    be = total_bribe / p_surv if p_surv > 0 else float("inf")
    verdict8b = be > 300_000
    print(f"  8b: suap/juror ${fi(bribe_j)}, total 3 panel ${fi(total_bribe)}, P(bertahan 2 banding) "
          f"{fd(p_surv * 100, 2)}% -> gain impas ${fi(be)}; TAHAN pada gain $300 rb: {verdict8b}")
    record("8b", idx, verdict8b, verdict8b)


# ---------------------------------------------------------------- pencarian koreksi

def grid_futarchy():
    print("=" * 78)
    print("KOREKSI G1 — (pengali lantai x hari tahan) untuk S1a/S1c/S6c")
    print("Syarat: rasio biaya/gain >= 1 di SEMUA ronde untuk baris 10/25/50 rb")
    print("(S1a), target parameter S1c, dan ratifikasi S6c.")
    print("=" * 78)
    for mult in (20, 24, 28, 30, 32):
        for days in (14, 21, 28):
            worst = 9.9
            for P in ROUNDS:
                tov = P["tov_adv"]
                for line in (10_000, 25_000, 50_000):
                    fl = max(FLOOR_MIN, mult * line)
                    worst = min(worst, ratio(attack_cost(fl, days, 0.05, tov), line))
                for g in (47_000, 61_100):
                    fl = max(FLOOR_MIN, mult * g)
                    worst = min(worst, ratio(attack_cost(fl, days, 0.05, tov), g))
                val = guardian_bond(ZCASH_POOL) + P["guard_dmg"][3]
                fl = max(FLOOR_MIN, mult * val)
                worst = min(worst, ratio(attack_cost(fl, days, 0.05, tov), val))
            print(f"  pengali {mult}x, tahan {days} hari: rasio terburuk {fd(worst)}x {tag(worst >= 1.0)}")
    print()


def grid_triage():
    print("=" * 78)
    print("KOREKSI G3 — L_min pasar aplikasi sebagai fraksi award terbesar")
    print("Syarat: biaya tahan TWAP >= EV pompa terkoreksi-undian (0,8 x P(menang)")
    print("x award) di semua ronde, award $25 rb dan $100 rb.")
    print("=" * 78)
    for frac in (0.40, 0.50, 0.60, 0.75, 1.00):
        worst = 9.9
        for P in ROUNDS:
            for award in (25_000, 100_000):
                Lm = max(20_000, frac * award)
                hold = P["tov_base"] * Lm * 5 * 1.0 / 2
                worst = min(worst, ratio(hold, 0.8 * P["pwin"] * award))
        print(f"  L_min = max($20 rb, {fd(frac * 100, 0)}% x award): terburuk {fd(worst)}x {tag(worst >= 1.0)}")
    print()


def grid_juror_bond():
    print("=" * 78)
    print("KOREKSI G4a — bond juror sebagai % award terbesar (slash outlier,")
    print("P(slash|verdict dibalik) 0,5 ASUMSI). Suap perlu = mult x bayaran +")
    print("0,5 x bond; biaya di muka = pool juror x suap perlu; target ROI < 1")
    print("pada sel terburuk (N=98, award $100 rb) di semua ronde.")
    print("=" * 78)
    for pct in (0.0, 0.01, 0.02, 0.03, 0.05):
        worst = 0.0
        for P in ROUNDS:
            for N, n in SUBSET:
                p = n / N
                for award in (25_000, 100_000):
                    bond = max(500, pct * award)
                    need = P["bribe_mult"] * JUROR_PAY + 0.5 * bond
                    upfront = P["juror_pool"] * need
                    roi = (p * P["flip_eff"] * 0.5 * award) / upfront
                    worst = max(worst, roi)
        print(f"  bond = max($500, {fd(pct * 100, 0)}% x award): ROI terburuk {fd(worst)} {tag(worst < 1.0)}")
    print()


def grid_cluster_cap():
    print("=" * 78)
    print("KOREKSI G4b — plafon pengaruh klaster. Pengali biaya = ceil(15 / cap%).")
    print("Target: biaya racun termitigasi >= gain award 25 rb di semua N, semua ronde.")
    print("=" * 78)
    for cap_pct in (5, 3, 2, 1):
        mult = math.ceil(15 / cap_pct)
        worst = 9.9
        for P in ROUNDS:
            g25 = P["poison_shift"] * 25_000
            for N, n in SUBSET:
                subs = (0.15 * n) / (n / N)
                worst = min(worst, ratio(subs * P["craft"] * mult, g25))
        print(f"  cap {cap_pct}% (pengali x{mult}): rasio terburuk {fd(worst)}x {tag(worst >= 1.0)}")
    print()


def grid_targeted_k():
    print("=" * 78)
    print("KOREKSI G4c — ukuran audit tertarget k pada sel terburuk (f=5%, b=+15).")
    print("Target: deteksi gabungan >= 50% per ronde audit di semua ronde uji.")
    print("=" * 78)
    for k_t in (30, 40):
        line = f"  k_tertarget {k_t}: "
        allok = True
        for P in ROUNDS:
            rng = random.Random(P["seed"] + 7)
            M, SIG, NOISE = 600, P["sig_hon"], P["targ_noise"]
            thr_mad = 8.7 * SIG / 8.0
            thr_bias = 3.8 * SIG / 8.0

            def portfolio(f, b):
                ncol = int(round(f * M))
                return [rng.gauss(b, SIG) if i < ncol else rng.gauss(0, SIG) for i in range(M)]

            def targ_mad(divs):
                top = sorted(divs, key=lambda x: -abs(x + rng.gauss(0, NOISE)))[:k_t]
                return sum(abs(x) for x in top) / k_t

            cal = sorted(targ_mad(portfolio(0.0, 0.0)) for _ in range(2000))
            thr_t = cal[int(0.995 * len(cal))]
            T = 3000
            hg = 0
            for _ in range(T):
                divs = portfolio(0.05, 15)
                s = rng.sample(divs, 40)
                r = (sum(abs(x) for x in s) / 40 > thr_mad) or (abs(sum(s) / 40) > thr_bias)
                hg += r or (targ_mad(divs) > thr_t)
            det = hg / T
            allok = allok and det >= 0.50
            line += f"R{ROUNDS.index(P) + 1} {fd(det * 100, 1)}%  "
        print(line + tag(allok))
    print()


def grid_auditor_pay():
    print("=" * 78)
    print("KOREKSI G5a — (pengali dasar terindeks biaya audit x pengali stake).")
    print("Dasar = pengali x biaya audit ronde; stake = pengali x dasar. Syarat:")
    print("EV petani < 0 dan EV jujur >= 0 di SEMUA ronde.")
    print("=" * 78)
    for bm in (1.05, 1.20, 1.45, 1.60, 1.80):
        for sm in (1.0, 1.5, 2.0, 3.0):
            ok = True
            worst_h = 9e9
            for P in ROUNDS:
                base = bm * P["audit_cost"]
                stake = sm * base
                ev_f = P["valid_farm"] * base - P["farm_cost"] - (1 - P["valid_farm"]) * stake
                ev_h = P["valid_hon"] * base - P["audit_cost"] - (1 - P["valid_hon"]) * stake
                worst_h = min(worst_h, ev_h)
                ok = ok and ev_f < 0 and ev_h >= 0
            print(f"  dasar {fd(bm)}x biaya, stake {fd(sm, 1)}x dasar: EV jujur terburuk ${fi(worst_h)} {tag(ok)}")
    print()


def grid_objection_bond():
    print("=" * 78)
    print("KOREKSI G5b — lantai bond keberatan sebagai % nilai disengketakan.")
    print("Syarat: cakupan >= 1x kerusakan 90 hari di semua ronde.")
    print("=" * 78)
    for pct in (0.02, 0.025, 0.03, 0.04):
        worst = 9.9
        for P in ROUNDS:
            for C in (5_000, 50_000, 350_000):
                bond = max(100, pct * C)
                worst = min(worst, bond / (C * P["opp_dmg"] * 90 / 365))
        print(f"  bond {fd(pct * 100, 1)}%: cakupan terburuk {fd(worst)}x {tag(worst >= 1.0)}")
    print()


def grid_sybil_deposit():
    print("=" * 78)
    print("KOREKSI G7c — deposit aplikasi (tolakan klaster sesuai ronde).")
    print("Syarat: EV Sybil < 0 pada 25/50/100 berkas di semua ronde.")
    print("=" * 78)
    for dep in (500, 625, 750, 1_000):
        worst = -9e18
        for P in ROUNDS:
            rej = 1 - P["syb_miss"]
            for s in (25, 50, 100):
                ev = s * P["syb_p"] * 25_000 - s * P["syb_craft"] - s * rej * dep
                worst = max(worst, ev)
        print(f"  deposit ${fi(dep)}: EV terburuk ${fi(worst)} {tag(worst < 0)}")
    print()


def grid_kleros():
    print("=" * 78)
    print("KOREKSI G8b — (stake juror court FGCF x jumlah ronde banding).")
    print("Gain impas = total suap mayoritas / P(bertahan). Syarat: impas >=")
    print("bunga terbuka ronde ($1 jt R1/R2, $300 rb R3) di semua ronde.")
    print("=" * 78)
    for stake in (200, 500, 1_000):
        for appeals in (2, 3):
            maj = (2 + 4 + 8) if appeals == 2 else (2 + 4 + 8 + 16)
            ok = True
            worst_be = 9e18
            for P in ROUNDS:
                bj = (stake + 50) * P["kl_premium"]
                be = maj * bj / ((1 - P["kl_pcorr"]) ** appeals)
                worst_be = min(worst_be, be / P["oi"])
                ok = ok and be >= P["oi"]
            print(f"  stake ${fi(stake)}, {appeals} banding: impas/OI terburuk {fd(worst_be)}x {tag(ok)}")
    print()


# ---------------------------------------------------------------- main

JITTER_ROWS = [
    ("turnover futarchy (S1)", "0,15", "0,10 (-33%)", "0,20 (+33%)"),
    ("turnover triase (S3)", "0,25", "0,17 (-32%)", "0,30 (+20%)"),
    ("biaya peluang modal penyerang", "6%", "4% (-33%)", "7,5% (+25%)"),
    ("tarif kerusakan nilai-waktu", "6%", "9% (+50%)", "4,5% (-25%)"),
    ("gas/transaksi", "$5", "$3 (-40%)", "$6 (+20%)"),
    ("kunci modal wash (S2)", "3 hari", "2 hari (-33%)", "4 hari (+33%)"),
    ("P(menang|lolos) (S3)", "20%", "30% (+50%)", "15% (-25%)"),
    ("suap juror (S4a)", "5x / efikasi 0,70 / pool 30", "7x / 0,90 / pool 20", "4x / 0,60 / pool 40"),
    ("biaya rekayasa racun (S4b)", "$75", "$50 (-33%)", "$100 (+33%)"),
    ("geser racun (S4b)", "+30%", "+40% (+33%)", "+25% (-17%)"),
    ("sigma jujur / noise target (S4c)", "8,0 / 4,0", "10,0 / 6,0 (+25%/+50%)", "6,5 / 3,0 (-19%/-25%)"),
    ("sigma penyerang (S4d)", "16", "20 (+25%)", "14 (-12,5%)"),
    ("biaya audit petani / jujur (S5a)", "$8 / $40", "$5 / $55", "$11 / $30"),
    ("lolos validasi petani / jujur (S5a)", "37% / 95%", "50% / 88%", "30% / 97%"),
    ("kerusakan guardian (S6)", "kolom R1 dok.", "kolom R2 dok.", "R1 x 0,7"),
    ("kurva sinyal (S7a) / tonggak", "65/85/95 @ f=0,35", "75/92/98 @ f=0,45", "55/78/90 @ f=0,30"),
    ("Sybil: biaya / P(layak) / miss klaster", "$50 / 2% / 5%", "$35 / 2,5% / 7,5%", "$65 / 1,5% / 2,5%"),
    ("basis FGCF jujur (S2/S8)", "$125.400", "$75.240 (x0,6)", "$175.560 (x1,4)"),
    ("bunga terbuka FGCF (S8)", "$1 jt", "$1 jt", "$300 rb"),
    ("Kleros: premium suap / P(banding koreksi)", "2,0x / 90%", "1,5x / 75%", "2,5x / 95%"),
    ("P(likuiditas jujur capai lantai) (S1b)", "20%", "10%", "35%"),
    ("seed Monte Carlo", "20261209", "20261210", "20261211"),
]

SECTION_NAMES = [
    ("1a", "Sniping TWAP + re-verifikasi"), ("1b", "Pemalsuan lantai likuiditas"),
    ("1c", "Proposal parameter keamanan"), ("2", "Fee wash FGCF-365"),
    ("3", "Pump-and-dump triase"), ("4a", "Suap juror"),
    ("4b", "Poisoning model"), ("4c", "Kolusi aplikant-assessor"),
    ("4d", "Gaming rekalibrasi sigma"), ("5a", "Farming auditor"),
    ("5b", "Griefing keberatan escrow"), ("6a", "Griefing pause berulang"),
    ("6b", "Pause vs TWAP/escrow (teks)"), ("6c", "Kolusi ratifikasi pause"),
    ("7a", "Panen refund pembatalan"), ("7b", "Penangkapan rubric (analisis)"),
    ("7c", "Sybil pemenang palsu"), ("8a", "Perang bond Reality.eth"),
    ("8b", "Suap Kleros"),
]


def main():
    print("#" * 78)
    print("UJI ULANG 3 RONDE — UJI KEAMANAN MEKANISME FOREGUILD")
    print("Ronde 1 = baseline security_sim.py (reproduksi byte-identik dengan")
    print("S9 security-test.md terverifikasi terpisah). Ronde 2/3 = jitter")
    print("ASUMSI +-25-50% + seed baru. (a) vonis asal berdiri? (b) mitigasi")
    print("usulan masih memenuhi targetnya?")
    print("#" * 78)
    print()
    print("Tabel jitter ASUMSI (dasar | ronde 2 | ronde 3):")
    for name, a, b, c in JITTER_ROWS:
        print(f"  {name:<42} {a:<26} {b:<26} {c}")
    print()
    record("7b", 0, True, None)
    record("7b", 1, True, None)
    record("7b", 2, True, None)
    for idx, P in enumerate(ROUNDS):
        print()
        print("#" * 78)
        print(P["name"])
        print("#" * 78)
        s1a(P, idx)
        s1b(P, idx)
        s1c(P, idx)
        s2(P, idx)
        s3(P, idx)
        s4a(P, idx)
        s4b(P, idx)
        s4c(P, idx)
        s4d(P, idx)
        s5a(P, idx)
        s5b(P, idx)
        s6(P, idx)
        s7a(P, idx)
        s7c(P, idx)
        s8(P, idx)
    print()
    grid_futarchy()
    grid_triage()
    grid_juror_bond()
    grid_cluster_cap()
    grid_targeted_k()
    grid_auditor_pay()
    grid_objection_bond()
    grid_sybil_deposit()
    grid_kleros()
    print("=" * 78)
    print("RINGKASAN STABILITAS (a = vonis asal berdiri, b = mitigasi lolos target)")
    print("=" * 78)
    for sec, nm in SECTION_NAMES:
        cells = []
        for i in range(3):
            v, m = RES[sec][i]
            cells.append(f"R{i + 1}: a={'YA' if v else 'TIDAK'} b={'-' if m is None else ('YA' if m else 'TIDAK')}")
        print(f"  {sec:>3} {nm:<34} " + " | ".join(cells))
    print("=" * 78)
    print("SELESAI — semua angka di atas adalah output program ini.")
    print("=" * 78)


if __name__ == "__main__":
    main()
