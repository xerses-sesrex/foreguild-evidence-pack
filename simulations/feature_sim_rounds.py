#!/usr/bin/env python3
"""
Uji ulang 3 ronde — stress-test fitur Foreguild (pendamping feature_sim.py).
Stdlib only. Jalankan: python3 feature_sim_rounds.py

Perintah Tak (9 Des 2026): "test lagi minimal 3x". Ronde 1 = kondisi
dasar feature_sim.py (sudah diverifikasi byte-identik terhadap S7
feature-test.md lewat feature_sim.py sendiri). Ronde 2 = jitter
merugikan (attacker-favorable). Ronde 3 = jitter arah sebaliknya.
Setiap ronde mengecek, untuk keenam mekanisme:
  (a) vonis asal masih berdiri (parameter blueprint tetap defisien
      pada arah yang sama), dan
  (b) parameter USULAN feature-test.md masih memenuhi target desainnya.
Target desain (dari feature-test.md):
  M1 biaya serang rezim belanja >= 1x gain
  M2 MoE <= +/-7% pada n usulan + anggaran juror sanggup membeli n itu
  M3 salah-slash jujur <= 1% dan deteksi malas >= 95% (k=40)
  M4 bond usulan menutup >= 1x kerusakan pause termodel
  M5 EV hibrida >= 0 dan total bayaran <= pool pada e = 1-5%
  M6 proposal <= 12/thn dan pangsa outflow ter-govern >= 80%
Konstanta yang bukan dari berkas sumber berlabel ASUMSI, sama seperti
feature_sim.py; jitter diterapkan ke konstanta ASUMSI itu.
"""

import math
import random

GAIN = [10_000, 25_000, 50_000]          # nilai baris anggaran (Uji 1/4)
POOL_AUDIT = 12_440                      # pool audit thn-1 (fee-model S2.4)
SALDO_DASAR = {"seed": 9_000, "bln12": 51_180, "bln24": 108_580,
               "bln36": 165_980}         # saldo bebas Skema A (fee-model S4)
Z95, P_WORST = 1.96, 0.5
TRIALS = 20_000
K_SLASH = 40                             # k minimum usulan (feature-test S3)

# ------------------------------------------------------------ definisi ronde
RONDE = {
    1: dict(nama="DASAR (kondisi feature_sim.py)",
            tau=0.25, posisi=0.50, juror=[25, 50],
            s_jujur=8.0, s_malas=18.0, fraksi=0.30, bias_adv=12.0,
            suku=0.06, friksi=500, biaya_audit=40, p_menang=0.80,
            saldo_x=1.0, beli_besar=2, seed=20261209),
    2: dict(nama="MERUGIKAN / attacker-favorable",
            tau=0.15, posisi=0.35, juror=[37.5, 75],
            s_jujur=11.0, s_malas=13.5, fraksi=0.22, bias_adv=9.0,
            suku=0.09, friksi=750, biaya_audit=55, p_menang=0.60,
            saldo_x=0.6, beli_besar=3, seed=20261210),
    3: dict(nama="MENGUNTUNGKAN / arah sebaliknya",
            tau=0.35, posisi=0.65, juror=[15, 30],
            s_jujur=5.5, s_malas=22.5, fraksi=0.38, bias_adv=15.0,
            suku=0.035, friksi=300, biaya_audit=28, p_menang=0.90,
            saldo_x=1.4, beli_besar=1, seed=20261211),
}
JITTER = [
    ("turnover arus lawan/hari (M1)", "0,25", "0,15 (-40%)", "0,35 (+40%)"),
    ("posisi neto penyerang (M1)", "0,50", "0,35 (-30%)", "0,65 (+30%)"),
    ("biaya juror/berkas $ (M2)", "25/50", "37,5/75 (+50%)", "15/30 (-40%)"),
    ("sigma assessor jujur (M3)", "8,0", "11,0 (+37,5%)", "5,5 (-31%)"),
    ("sigma assessor malas (M3)", "18,0", "13,5 (-25%)", "22,5 (+25%)"),
    ("fraksi+bias adversarial (M3)", "30% / +12", "22% / +9 (-25%)",
     "38% / +15 (+25%)"),
    ("biaya peluang dana (M4)", "6%/thn", "9% (+50%)", "3,5% (-42%)"),
    ("friksi peluncuran/hari (M4)", "$500", "$750 (+50%)", "$300 (-40%)"),
    ("biaya satu audit (M5)", "$40", "$55 (+37,5%)", "$28 (-30%)"),
    ("P(keberatan menang|error) (M5)", "0,80", "0,60 (-25%)",
     "0,90 (+12,5%, plafon probabilitas)"),
    ("saldo bebas Treasury (M6)", "x1,0", "x0,6", "x1,4"),
    ("pembelian besar >ambang/thn (M6)", "2", "3", "1"),
    ("seed Monte Carlo (M3)", "20261209", "20261210", "20261211"),
]


def fmt(x):
    return f"{x:,.0f}".replace(",", ".")


def ok(b):
    return "LOLOS " if b else "GAGAL "


# ============================================================ M1 futarchy ==
def biaya_serang(F, W, delta, g, tau, posisi):
    sisi = F / 2
    one_shot = sisi * (math.sqrt(1 + delta) - 1) ** 2
    arus = tau * F * W
    return one_shot + arus * delta / 2 + posisi * arus * g, arus


def cek_m1(r):
    print("\n-- M1 Adopsi futarchy ------------------------------------------")
    # (a) parameter blueprint: lantai 100 rb, TWAP 5, materialitas 1%, g=0
    biaya, _ = biaya_serang(100_000, 5, 0.01, 0.0, r["tau"], r["posisi"])
    rasio_a = [biaya / G for G in GAIN]
    a_ok = max(rasio_a) < 1.0
    print(f"  (a) blueprint (100 rb/5 hr/1%): biaya ${fmt(biaya)} -> "
          f"biaya/gain maks {max(rasio_a):.2f}x -> vonis defisien "
          f"{'BERDIRI' if a_ok else 'JATUH'}")
    # (b) rezim belanja usulan: lantai max(250 rb, 12x baris), mat 5%,
    #     TWAP 7 + tunda 7 (W=14)
    lolos = True
    for G in GAIN:
        F = max(250_000, 12 * G)
        b, _ = biaya_serang(F, 14, 0.05, 0.0, r["tau"], r["posisi"])
        lolos &= b / G >= 1.0
        print(f"      usulan baris ${fmt(G):>7}: lantai ${fmt(F):>9} "
              f"biaya ${fmt(b):>9} = {b / G:.2f}x gain [{ok(b / G >= 1.0)}]")
    print(f"  (b) target biaya serang >= 1x gain: [{ok(lolos)}]")
    return a_ok, lolos


# ============================================================ M2 juror =====
def moe(N, n):
    if n >= N:
        return 0.0
    return Z95 * math.sqrt(P_WORST * 0.5 / n * (N - n) / (N - 1))


def n_perlu(N, e=0.07):
    n0 = Z95 ** 2 * 0.25 / e ** 2
    return math.ceil(n0 / (1 + (n0 - 1) / N))


def n_usulan(N):
    return min(N, max(48, n_perlu(N)))


def cek_m2(r):
    print("\n-- M2 Subset juror grammar Deep --------------------------------")
    m_frac = moe(98, round(98 * 0.125))
    a_ok = m_frac > 0.07
    print(f"  (a) aturan fraksi 12,5% pada N=98: MoE +/-{m_frac:.1%} "
          f"(>> 7%) -> vonis defisien {'BERDIRI' if a_ok else 'JATUH'} "
          f"(deterministik, sama di semua ronde)")
    b_ok = True
    for N in (98, 500, 2000):
        n = n_usulan(N)
        m = moe(N, n)
        b_ok &= m <= 0.07
        print(f"      n absolut N={N:>5}: n={n:>4} -> MoE +/-{m:.2%} "
              f"[{ok(m <= 0.07)}]")
    print("      kelayakan anggaran (lantai baru = max(800, n x biaya "
          "satuan); baris fee-model 0,30% pool, maks 20.000):")
    for pool, N in ((350_000, 98), (500_000, 150), (100_000, 60),
                    (5_870_000, 300)):
        n = n_usulan(N)
        for unit in r["juror"]:
            lantai = max(800, n * unit)
            angg = min(20_000, max(lantai, 0.003 * pool))
            feas = angg >= n * unit
            b_ok &= feas
            print(f"        pool ${fmt(pool):>9} N={N:>4} n={n:>4} "
                  f"@${unit:>5}: perlu ${fmt(n * unit):>8}, anggaran "
                  f"${fmt(angg):>8} [{ok(feas)}]")
    # observasi sampingan (bukan target): kontribusi bersih pool 100 rb
    n60 = n_usulan(60)
    net = 2_500 - (450 + n60 * r["juror"][1]) - 200 - 100
    print(f"      observasi: pool $100 rb pada biaya satuan tinggi "
          f"${r['juror'][1]}/berkas -> kontribusi bersih ${fmt(net)} "
          f"(lantai juror baru menekan pool kecil; memperkuat aturan "
          f"pool minimum fee-model)")
    print(f"  (b) target MoE <= 7% + anggaran layak: [{ok(b_ok)}]")
    return a_ok, b_ok


# ============================================================ M3 slashing ==
def ambang_rekal(sigma, k):
    e_abs = sigma * math.sqrt(2 / math.pi)
    sd_abs = sigma * math.sqrt(1 - 2 / math.pi)
    return e_abs + 3 * sd_abs / math.sqrt(k), 3 * sigma / math.sqrt(k)


def mc_slashing(r, k=K_SLASH):
    rng = random.Random(r["seed"])
    varian = {"tetap 8,7/3,8": (8.7, 3.8),
              "rekalibrasi": ambang_rekal(r["s_jujur"], k)}
    kena = {v: {"jujur": 0, "malas": 0, "adversarial": 0} for v in varian}
    for profil in ("jujur", "malas", "adversarial"):
        for _ in range(TRIALS):
            if profil == "jujur":
                d = [rng.gauss(0, r["s_jujur"]) for _ in range(k)]
            elif profil == "malas":
                d = [rng.gauss(0, r["s_malas"]) for _ in range(k)]
            else:
                d = [(rng.gauss(r["bias_adv"], r["s_jujur"])
                      if rng.random() < r["fraksi"]
                      else rng.gauss(0, r["s_jujur"])) for _ in range(k)]
            mad = sum(abs(x) for x in d) / k
            bias = sum(d) / k
            for v, (tm, tb) in varian.items():
                if mad > tm or abs(bias) > tb:
                    kena[v][profil] += 1
    return {v: {p: c / TRIALS for p, c in d.items()}
            for v, d in kena.items()}, varian


def cek_m3(r):
    print("\n-- M3 Toleransi slashing assessor (Monte Carlo, k=40) ----------")
    print(f"      sigma jujur {r['s_jujur']}, malas {r['s_malas']} "
          f"(rasio celah {r['s_malas'] / r['s_jujur']:.2f}x), adversarial "
          f"{r['fraksi']:.0%} x +{r['bias_adv']:.0f}; trials {TRIALS}, "
          f"seed {r['seed']}")
    hasil, varian = mc_slashing(r)
    out = {}
    for v, h in hasil.items():
        tm, tb = varian[v]
        fs_ok = h["jujur"] <= 0.01
        lz_ok = h["malas"] >= 0.95
        out[v] = fs_ok and lz_ok
        print(f"      ambang {v} (MAD>{tm:.1f}, |bias|>{tb:.1f}): "
              f"salah-slash jujur {h['jujur']:.2%} [{ok(fs_ok)}<=1%] | "
              f"deteksi malas {h['malas']:.2%} [{ok(lz_ok)}>=95%] | "
              f"adversarial (info) {h['adversarial']:.2%}")
    print(f"  (a) vonis 'angka tetap hasil kalibrasi dasar rapuh' diuji "
          f"lewat varian tetap; (b) paket usulan = uji ganda + klausul "
          f"rekalibrasi -> dinilai dari varian rekalibrasi: "
          f"[{ok(out['rekalibrasi'])}]")
    return out["tetap 8,7/3,8"], out["rekalibrasi"]


# ============================================================ M4 guardian ==
SKEN_GUARD = [("tanpa engagement", 0, False),
              ("Deep Funding", 350_000, False),
              ("Deep Funding + luncur", 350_000, True),
              ("Zcash", 5_870_000, False),
              ("Zcash + luncur", 5_870_000, True)]


def kerusakan(r, pool, luncur):
    d = pool * r["suku"] * 3 / 365
    return d + (r["friksi"] * 3 if luncur else 0)


def bond_usulan(pool, lantai=2_500, pct=0.001, plafon=10_000):
    return min(plafon, max(lantai, pct * pool))


def cek_m4(r, lantai=2_500, pct=0.001, plafon=10_000):
    print("\n-- M4 Ekonomi guardian -----------------------------------------")
    worst_flat, worst_usul = 99.0, 99.0
    for nama, pool, luncur in SKEN_GUARD:
        d = kerusakan(r, pool, luncur)
        if d <= 0:
            continue
        c_flat = 1_000 / d
        b = bond_usulan(pool, lantai, pct, plafon)
        c_usul = b / d
        worst_flat, worst_usul = min(worst_flat, c_flat), min(worst_usul,
                                                             c_usul)
        print(f"      {nama:<24} kerusakan ${fmt(d):>7} | bond flat "
              f"menutup {c_flat:.2f}x | bond usulan ${fmt(b):>7} menutup "
              f"{c_usul:.2f}x [{ok(c_usul >= 1.0)}]")
    a_ok = worst_flat < 1.0
    b_ok = worst_usul >= 1.0
    print(f"  (a) bond flat 1.000 defisien (cakupan terburuk "
          f"{worst_flat:.2f}x): {'BERDIRI' if a_ok else 'JATUH'}")
    print(f"  (b) target cakupan usulan >= 1x (terburuk {worst_usul:.2f}x): "
          f"[{ok(b_ok)}]")
    return a_ok, b_ok


# ============================================================ M5 auditor ===
TOTAL_BERKAS = 300 + 98 + 2 * 150 + 4 * 60     # 938 (ASUMSI feature_sim.py)
N_AUDIT = round(TOTAL_BERKAS * 0.20)           # 188


def ev_bayar(r, dasar, bonus, e):
    p = e * r["p_menang"]
    ev = dasar + p * bonus - r["biaya_audit"]
    bayar = N_AUDIT * dasar + N_AUDIT * p * bonus
    return ev, bayar


def cek_m5(r, dasar=36, bonus=600, label="hibrida usulan 36/600"):
    print("\n-- M5 Insentif auditor -----------------------------------------")
    ev1, _ = ev_bayar(r, 0, 1_667, 0.01)
    _, by5 = ev_bayar(r, 0, 1_667, 0.05)
    a_ok = ev1 < 0 or by5 > POOL_AUDIT
    print(f"      menang-saja B=1.667: EV@e=1% ${ev1:.1f}, bayar@e=5% "
          f"${fmt(by5)} -> kerapuhan dua arah "
          f"{'BERDIRI' if a_ok else 'JATUH'}")
    b_ok = True
    for e in (0.01, 0.03, 0.05):
        ev, by = ev_bayar(r, dasar, bonus, e)
        baik = ev >= 0 and by <= POOL_AUDIT
        b_ok &= baik
        print(f"      {label}: e={e:.0%}: EV/audit ${ev:>6.1f} "
              f"[{ok(ev >= 0)}] | total bayar ${fmt(by):>8} "
              f"[{ok(by <= POOL_AUDIT)}<= pool {fmt(POOL_AUDIT)}]")
    print(f"  (b) target EV >= 0 dan bayar <= pool pada e=1-5%: "
          f"[{ok(b_ok)}]")
    return a_ok, b_ok


# ============================================================ M6 ambang ====
# arus keluar thn-1 dasar (fee-model S2.4/S4): biaya langsung 19.560
# (juror Zcash 17.610 + juror DF 1.050 + pasar/rubric 900) + ops 36.000
OUTFLOW = [("ops (standing line)", 36_000, True),
           ("juror Zcash (batch)", 17_610, None),
           ("juror Deep Funding", 1_050, False),
           ("pasar/rubric 2x450", 900, False)]
TOTAL_OUT = sum(v for _, v, _ in OUTFLOW)      # 55.560


def cek_m6(r):
    print("\n-- M6 Ambang belanja & allowance epoch -------------------------")
    saldo = {k: v * r["saldo_x"] for k, v in SALDO_DASAR.items()}
    amb_seed = 10_000 / saldo["seed"]
    a_ok = amb_seed >= 0.5
    print(f"  (a) ambang tetap 10.000 = {amb_seed:.0%} saldo bebas fase "
          f"seed (${fmt(saldo['seed'])}) -> vonis terlalu longgar di awal "
          f"{'BERDIRI' if a_ok else 'JATUH'}")
    amb = min(10_000, 0.10 * saldo["bln12"])
    allow = min(15_000, 0.25 * saldo["bln12"])
    gov = sum(v for _, v, g in OUTFLOW if g or (g is None and v > amb))
    share = gov / TOTAL_OUT
    n_prop = 1 + 1 + r["beli_besar"] + 1   # seed likuiditas + batch juror
    # + pembelian besar + standing line (sekali)
    print(f"      ambang usulan bln-12 = min(10 rb, 10% x "
          f"${fmt(saldo['bln12'])}) = ${fmt(amb)}; allowance = "
          f"${fmt(allow)}")
    print(f"      proposal terpicu/thn = {n_prop} [{ok(n_prop <= 12)}"
          f"<= 12] | outflow ter-govern ${fmt(gov)} dari "
          f"${fmt(TOTAL_OUT)} = {share:.1%} [{ok(share >= 0.80)}>= 80%]")
    print(f"      catatan: allowance fase seed = "
          f"${fmt(min(15_000, 0.25 * saldo['seed']))} < ops bulanan "
          f"$3.000 -> standing line tetap penopang (konsisten vonis asal)")
    b_ok = n_prop <= 12 and share >= 0.80
    print(f"  (b) target proposal <= 12 dan pangsa ter-govern >= 80%: "
          f"[{ok(b_ok)}]")
    return a_ok, b_ok


# ============================================================ koreksi =====
def koreksi_m1():
    print("\n" + "=" * 78)
    print("PENCARIAN KOREKSI M1 — kombinasi (pengali lantai, tunda eksekusi)")
    print("yang lolos target di KETIGA ronde (mat 5%, TWAP 7 + tunda):")
    for tunda in (7, 14, 21, 28):
        for m in (12, 16, 20, 24, 28, 32):
            lolos = True
            for r in RONDE.values():
                for G in GAIN:
                    F = max(250_000, m * G)
                    b, _ = biaya_serang(F, 7 + tunda, 0.05, 0.0,
                                        r["tau"], r["posisi"])
                    lolos &= b / G >= 1.0
            if lolos:
                print(f"  LOLOS: lantai = max($250 rb, {m}x nilai baris), "
                      f"tunda {tunda} hari (lantai baris $50 rb = "
                      f"${fmt(max(250_000, m * 50_000))})")
    print("  (kombinasi pertama per tunda = perubahan terkecil yang lolos)")


def koreksi_m3():
    print("\n" + "=" * 78)
    print("ANALITIK KOREKSI M3 — syarat celah sigma pada k=40 (aproksimasi")
    print("normal): deteksi malas >= 95% pada salah-slash <= 1% butuh")
    print("mu_malas - mu_jujur >= (3*sd_jujur + 1,645*sd_malas)/sqrt(k).")
    for label, sj, sm in (("dasar", 8.0, 18.0), ("ronde 2", 11.0, 13.5),
                          ("ronde 3", 5.5, 22.5)):
        mu_j = sj * math.sqrt(2 / math.pi)
        mu_m = sm * math.sqrt(2 / math.pi)
        sd_j = sj * math.sqrt(1 - 2 / math.pi)
        sd_m = sm * math.sqrt(1 - 2 / math.pi)
        perlu = (3 * sd_j + 1.645 * sd_m) / math.sqrt(40)
        punya = mu_m - mu_j
        k_req = ((3 * sd_j + 1.645 * sd_m) / punya) ** 2 if punya > 0 \
            else float("inf")
        print(f"  {label:<8}: celah mu {punya:.2f} vs perlu {perlu:.2f} -> "
              f"{'CUKUP' if punya >= perlu else 'KURANG'}; rasio sigma "
              f"{sm / sj:.2f}x; k yang dibutuhkan bila celah tetap: "
              f"{fmt(k_req) if k_req != float('inf') else 'tak hingga'}")
    print("  rasio sigma minimum pada k=40 (dari rumus yang sama): "
          "r >= 1,69x")


def koreksi_m4():
    print("\n" + "=" * 78)
    print("PENCARIAN KOREKSI M4 — (lantai, % pool, plafon) bond guardian")
    print("yang menutup >= 1x kerusakan di semua skenario x ketiga ronde:")
    best = None
    for lantai in (2_500, 3_000, 3_500, 4_000):
        for pct in (0.001, 0.00125, 0.0015, 0.00175, 0.002):
            for plafon in (10_000, 12_000, 15_000):
                lolos = all(
                    bond_usulan(pool, lantai, pct, plafon)
                    / kerusakan(r, pool, l) >= 1.0
                    for r in RONDE.values()
                    for _, pool, l in SKEN_GUARD if pool > 0)
                if lolos:
                    skor = (abs(pct - 0.001) / 0.001
                            + abs(lantai - 2_500) / 2_500
                            + abs(plafon - 10_000) / 10_000)
                    if best is None or skor < best[0]:
                        best = (skor, lantai, pct, plafon)
    if best:
        _, lantai, pct, plafon = best
        print(f"  LOLOS terdekat dari usulan asal: bond = max"
              f"({fmt(lantai)} sDAI, {pct:.3%} x pool terbesar berjalan)"
              f", plafon {fmt(plafon)} sDAI")
        for no, r in RONDE.items():
            w = min(bond_usulan(pool, lantai, pct, plafon)
                    / kerusakan(r, pool, l)
                    for _, pool, l in SKEN_GUARD if pool > 0)
            print(f"    ronde {no}: cakupan terburuk {w:.2f}x")


def koreksi_m5():
    print("\n" + "=" * 78)
    print("PENCARIAN KOREKSI M5 — pasangan (dasar, bonus) hibrida yang")
    print("memenuhi EV >= 0 (e=1%) dan bayar <= pool (e=5%) di KETIGA ronde:")
    feas = []
    for dasar in range(30, 82, 2):
        for bonus in range(100, 901, 50):
            rasio_min = 99.0
            baik = True
            for r in RONDE.values():
                ev, _ = ev_bayar(r, dasar, bonus, 0.01)
                _, by = ev_bayar(r, dasar, bonus, 0.05)
                baik &= ev >= 0 and by <= POOL_AUDIT
                rasio_min = min(rasio_min, ev / r["biaya_audit"] + 1,
                                POOL_AUDIT / by)
            if baik:
                feas.append((rasio_min, dasar, bonus))
    feas.sort(reverse=True)
    print(f"  pasangan layak: {len(feas)} dari grid; 5 dengan margin "
          f"pengaman terbesar (rasio kendala minimum):")
    for rasio, dasar, bonus in feas[:5]:
        print(f"    dasar ${dasar}/audit + bonus ${bonus}: margin "
              f"{rasio:.2f}x")
    if feas:
        _, dasar, bonus = feas[0]
        print(f"  PILIHAN: dasar ${dasar} + bonus ${bonus} — verifikasi "
              f"per ronde:")
        for no, r in RONDE.items():
            ev, _ = ev_bayar(r, dasar, bonus, 0.01)
            _, by = ev_bayar(r, dasar, bonus, 0.05)
            print(f"    ronde {no}: EV@e=1% ${ev:.1f} | bayar@e=5% "
                  f"${fmt(by)} (pool {fmt(POOL_AUDIT)})")


# ============================================================ main ========
def main():
    print("=" * 78)
    print("UJI ULANG 3 RONDE — STRESS-TEST FITUR FOREGUILD")
    print("Ronde 1 dijalankan juga lewat feature_sim.py asli: output")
    print("byte-identik dengan S7 feature-test.md (terverifikasi terpisah).")
    print("Tabel jitter ASUMSI (dasar -> ronde 2 / ronde 3):")
    for nama, d, r2, r3 in JITTER:
        print(f"  {nama:<38} {d:>14} | {r2:>22} | {r3:>26}")
    print("=" * 78)
    ringkasan = {}
    for no, r in RONDE.items():
        print("\n" + "#" * 78)
        print(f"RONDE {no} — {r['nama']}")
        print("#" * 78)
        ringkasan[no] = {}
        ringkasan[no]["M1"] = cek_m1(r)
        ringkasan[no]["M2"] = cek_m2(r)
        ringkasan[no]["M3"] = cek_m3(r)
        ringkasan[no]["M4"] = cek_m4(r)
        ringkasan[no]["M5"] = cek_m5(r)
        ringkasan[no]["M6"] = cek_m6(r)
    koreksi_m1()
    koreksi_m3()
    koreksi_m4()
    koreksi_m5()
    print("\n" + "=" * 78)
    print("RINGKASAN STABILITAS (a = vonis asal berdiri, b = usulan lolos "
          "target)")
    for m in ("M1", "M2", "M3", "M4", "M5", "M6"):
        baris = " | ".join(
            f"R{no}: a={'YA' if ringkasan[no][m][0] else 'TIDAK'} "
            f"b={'YA' if ringkasan[no][m][1] else 'TIDAK'}"
            for no in (1, 2, 3))
        print(f"  {m}: {baris}")
    print("=" * 78)
    print("SELESAI — semua angka di atas adalah output program ini.")
    print("=" * 78)


if __name__ == "__main__":
    main()
