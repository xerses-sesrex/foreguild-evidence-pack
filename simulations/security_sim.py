#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
security_sim.py — Uji keamanan mekanisme Foreguild / Seer (9 Des 2026).

Perintah Tak: "Sekarang test fitur keamanan, manipulasi trade, dll."

Metode: keamanan dievaluasi WORST-CASE — asumsi yang menguntungkan
penyerang dipakai sebagai kasus dasar. Setiap konstanta yang bukan dari
berkas sumber dilabeli ASUMSI dengan rasional satu baris. Model biaya
serang futarchy diwarisi dari feature_sim.py agar konsisten lintas
putaran: arus F = turnover x likuiditas x hari; biaya = F x delta/2
+ 0,5 x F x g (g = kerusakan FGCF sejati; proposal belanja &
parameter-keamanan: g = 0, tak ada jangkar fundamental).

KONSTANTA SUMBER (dari blueprint-v2.md / fee-model.md / feature-test.md):
  - Fee 2% + setup 500 sDAI; band pasar 1,5-3,0%.
  - Rezim dasar: TWAP 5 hari, materialitas 1%, lantai gabungan $100 rb.
  - Rezim belanja: materialitas 5%, TWAP 7 hari, tunda eksekusi 7 hari
    (pasar tetap terbuka), lantai max($250 rb, 20x nilai baris).
  - Bond guardian: max(3.000, 0,125% x pool terbesar berjalan),
    plafon 10.000 sDAI. Kerusakan pause (feature-test/retest):
    DF $173; DF+luncur $1.673 (R2 $2.509); Zcash $2.895;
    Zcash+luncur $4.395 (R2 $6.592).
  - Auditor: dasar $58 + bonus $100; pool audit tahun-1 $12.440;
    intensitas audit 188/thn; skim audit 10%, reserve sengketa 5%.
  - FGCF-365 jujur tahun-1 (kasus dasar fee-model): $125.400.
  - Pembatalan (fee-model S3.2, PILIHAN DESAIN): sebelum pasar dibuat
    pct fee kembali 100%; sesudah penilaian mulai pct fee ditahan
    pro-rata fraksi berkas yang dinilai, setup hangus penuh.
  - Netting refund FGCF (fee-model S3.4): masih berstatus USULAN,
    belum terkunci di blueprint.

KONSTANTA ASUMSI (attacker-favorable):
  - TURNOVER_ADV 0,15/hari: turnover ronde-2 feature-retest (arus jujur
    tipis) — dipakai sebagai kasus dasar keamanan.
  - TURNOVER_BASE 0,25/hari: nilai dasar feature_sim.py.
  - OPP 6%/tahun: biaya peluang modal (konsisten feature-test S4).
  - GAS $5/transaksi di Gnosis (rantai murah; murah hati ke penyerang).
  - JUROR_PAY $50/berkas (ujung atas rentang fee-model $25-50).
  - BRIBE_MULT 5x bayaran juror, kontingen hasil (model Dark DAO).
  - FLIP_EFF 0,7: peluang suap panel benar-benar membalik verdict.
  - CRAFT $75/berkas aplikasi rekayasa (agen AI membuat aplikasi murah).
  - POISON_SHIFT +30%: kenaikan peluang menang berkas target akibat
    poisoning model pada kadar racun 15% subset latih.
  - UPLIFT_CUT $500/berkas: potongan nilai harap award yang bisa
    dibagikan aplikant kolusi ke assessor per berkas yang digelembungkan.
  - FARM_COST $8/audit: biaya audit usaha-rendah (komputasi agen).
  - AUDIT_COST $40: biaya audit jujur (fee-model/feature-test).
  - VALID_FARM 37% / VALID_HONEST 95%: peluang audit lolos gerbang
    validasi (skor dalam toleransi konsensus) untuk usaha-rendah vs jujur.
  - OBJ_BOND $25: bond masuk Reality.eth yang kecil (rantai Gnosis).
  - KL_JUROR_LOSS $200 + reward $50 per juror Kleros; premium risiko
    suap 2x; P(banding mengoreksi jawaban objektif) 90%/ronde.
"""

import math
import random

# ---------------------------------------------------------------- fmt


def fi(x):
    """Integer, pemisah ribuan titik (gaya Indonesia)."""
    return f"{int(round(x)):,}".replace(",", ".")


def fd(x, dec=2):
    """Desimal, koma sebagai pemisah desimal."""
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def ratio(cost, gain):
    return cost / gain if gain else float("inf")


# ---------------------------------------------------------------- S1a

TURNOVER_ADV = 0.15
TURNOVER_BASE = 0.25
OPP = 0.06
GAS = 5.0


def attack_cost(liq, days, delta, turnover=TURNOVER_ADV, g=0.0):
    """Model feature_sim: F = turnover x L x hari; biaya = F*d/2 + 0,5*F*g."""
    F = turnover * liq * days
    return F * delta / 2 + 0.5 * F * g


def s1a():
    print("=" * 78)
    print("S1a — SNIPING TWAP JENDELA-AKHIR + CELAH RE-VERIFIKASI EKSEKUSI")
    print("Rezim belanja terkunci: mat 5%, TWAP 7 hari, tunda eksekusi 7 hari,")
    print("lantai max($250 rb, 20x baris). Turnover attacker-favorable 0,15/hari.")
    print("Pertanyaan 1: apakah menyerang hanya di ekor jendela TWAP lebih murah?")
    print("Dalam model arus linier: biaya = turnover x L x (jumlah delta harian)/2")
    print("-> sebaran delta tidak mengubah biaya (invarian). Model linier ini")
    print("murah hati ke penyerang: di AMM konveks (CPMM) spike justru lebih mahal.")
    print("=" * 78)
    liq = 500_000  # baris 25 rb -> lantai 20x = 500 rb
    total = attack_cost(liq, 7, 0.05)
    spike1 = attack_cost(liq, 1, 0.35)   # 1 hari x 35% = rata-rata 5%
    spike2 = attack_cost(liq, 2, 0.175)  # 2 hari x 17,5%
    print(f"  baris $25.000, lantai $500.000:")
    print(f"    tahan 7 hari x 5%        : biaya ${fi(total)}")
    print(f"    spike 1 hari x 35%       : biaya ${fi(spike1)}  (identik — invarian)")
    print(f"    spike 2 hari x 17,5%     : biaya ${fi(spike2)}  (identik — invarian)")
    print()
    print("Pertanyaan 2: tunda eksekusi 7 hari hanya menolong BILA harga harus")
    print("bertahan/diuji ulang saat eksekusi. Blueprint tidak menuliskannya.")
    print("Biaya serang TANPA re-verifikasi (tahan 7 hari) vs DENGAN (14 hari):")
    print(f"  {'Baris':>10} {'Lantai':>12} {'7 hari':>12} {'x gain':>8} {'14 hari':>12} {'x gain':>8}")
    for line in (10_000, 25_000, 50_000):
        fl = max(250_000, 20 * line)
        c7 = attack_cost(fl, 7, 0.05)
        c14 = attack_cost(fl, 14, 0.05)
        print(f"  {fi(line):>10} {fi(fl):>12} {fi(c7):>12} {fd(ratio(c7, line)):>8} "
              f"{fi(c14):>12} {fd(ratio(c14, line)):>8}")
    print("  -> Tanpa re-verifikasi tertulis, SEMUA baris jatuh ke 0,53-0,66x:")
    print("     tunda eksekusi menjadi dekoratif. Dengan re-verifikasi: 1,05-1,31x.")
    print()


def s1b():
    print("=" * 78)
    print("S1b — WASH / LIKUIDITAS PALSU UNTUK MEMALSUKAN LANTAI")
    print("Lantai diukur dari kedalaman pool. Penyerang bisa menyediakan sendiri")
    print("likuiditas lantai itu; yang benar-benar melawan serangan hanyalah")
    print("likuiditas JUJUR. Biaya palsu = biaya peluang modal selama jendela+tunda")
    print("(6%/thn, 14 hari). Biaya serang nyata dihitung atas likuiditas jujur saja.")
    print("Kasus: baris $25.000, lantai nominal $500.000, mat 5%, tahan 14 hari.")
    print("=" * 78)
    floor_nom = 500_000
    gain = 25_000
    print(f"  {'Lik. jujur':>12} {'Biaya palsu':>12} {'Biaya serang':>13} {'Total':>10} {'x gain':>8}")
    for lh in (20_000, 50_000, 100_000):
        fake = (floor_nom - lh) * OPP * 14 / 365
        real = attack_cost(lh, 14, 0.05)
        tot = fake + real
        print(f"  {fi(lh):>12} {fi(fake):>12} {fi(real):>13} {fi(tot):>10} {fd(ratio(tot, gain)):>8}")
    print("  -> Bila likuiditas jujur hanya $20-100 rb dari lantai $500 rb, seluruh")
    print("     perlindungan rezim belanja runtuh ke 0,09-0,25x gain. Wash VOLUME")
    print("     tidak relevan (lantai = kedalaman, bukan volume), tetapi kedalaman")
    print("     milik penyerang sendiri tidak melawan penyerang.")
    print()


def s1c():
    print("=" * 78)
    print("S1c — MANIPULASI PROPOSAL PARAMETER KEAMANAN (rezim dasar)")
    print("Proposal yang mengubah parameter keamanan (rumus bond guardian, rumus")
    print("slashing, pengali lantai, tunda, aturan registry/netting) TIDAK mengubah")
    print("FGCF secara langsung -> g = 0 -> rezim dasar (1%, TWAP 5, lantai $100 rb)")
    print("melindunginya hanya seharga biaya serang g=0.")
    print("=" * 78)
    for tov, lbl in ((TURNOVER_ADV, "turnover 0,15"), (TURNOVER_BASE, "turnover 0,25")):
        c = attack_cost(100_000, 5, 0.01, turnover=tov)
        print(f"  biaya serang rezim dasar ({lbl}): ${fi(c)}")
    c = attack_cost(100_000, 5, 0.01)
    gains = [
        ("Melemahkan bond guardian 7.338 -> 1.000 (per pause)", 6_338),
        ("Melemahkan rumus slashing -> kolusi assessor (S4c)", 21_000),
        ("Menghapus netting FGCF -> membuka wash S2 (per posisi $50 rb)", 47_000),
        ("Memperpendek tunda eksekusi belanja 7 -> 0 hari", 25_000),
    ]
    print(f"  {'Target parameter':<58} {'Gain':>10} {'Biaya/gain':>11}")
    for name, g_ in gains:
        print(f"  {name:<58} {fi(g_):>10} {fd(ratio(c, g_)):>11}")
    print("  Di bawah rezim ketat (5%, 7+7 hari, lantai max($250 rb, 20x nilai-")
    print("  berisiko $25 rb) = $500 rb): biaya serang "
          f"${fi(attack_cost(500_000, 14, 0.05))} — menutup semua gain di atas.")
    print()


# ---------------------------------------------------------------- S2

FGCF_BASE = 125_400  # fee-model kasus dasar tahun-1


def s2():
    print("=" * 78)
    print("S2 — GAMING METRIK FGCF-365: FEE WASH & FRONT-LOADING")
    print("Sponsor mendaftarkan engagement, fee masuk Treasury (terhitung FGCF),")
    print("lalu membatalkan sebelum pasar dibuat -> pct fee kembali 100% (fee-model")
    print("S3.2). TANPA netting, inflow bruto tetap terhitung. Sponsor engagement")
    print("nyata bahkan bisa mensikluskan pendanaannya sendiri sebelum peluncuran.")
    print("Gain dimodelkan (ASUMSI): tebusan token kondisional YES sebanding FGCF")
    print("terealisasi di dunia-adopsi; penyerang memegang posisi dibeli di harga")
    print("wajar ~0,5 -> laba ~= stake x (deltaFGCF / FGCF dasar).")
    print("=" * 78)
    print(f"  FGCF jujur tahun-1 (SUMBER fee-model): ${fi(FGCF_BASE)}")
    print(f"  {'Siklus wash':<28} {'deltaFGCF':>12} {'Biaya/siklus':>13} {'Stake impas':>13}")
    for pool in (350_000, 5_870_000):
        fee = 0.02 * pool + 500
        lock = (pool + fee) * OPP * 3 / 365 + GAS  # kunci 3 hari (ASUMSI)
        impas = lock / (fee / FGCF_BASE)
        print(f"  pool ${fi(pool):>12} x1 siklus   {fi(fee):>12} {fi(lock):>13} {fi(impas):>13}")
    fee = 0.02 * 5_870_000 + 500
    lock = (5_870_000 + fee) * OPP * 3 / 365 + GAS
    print(f"  pool $5.870.000 x3 siklus   {fi(3 * fee):>12} {fi(3 * lock):>13} "
          f"{fi(3 * lock / (3 * fee / FGCF_BASE)):>13}")
    print("  Contoh laba: stake $25.000, 1 siklus Zcash -> uplift "
          f"{fd(fee / FGCF_BASE, 2)}x basis -> laba ~= ${fi(25_000 * fee / FGCF_BASE)} "
          f"vs biaya ${fi(lock)}.")
    print("  DENGAN netting: delta bersih per siklus = 0 -> serangan mati.")
    print("  DENGAN akuntansi penyelesaian (fee terhitung saat engagement TUTUP):")
    print("  siklus harus benar-benar berjalan; biaya = fee penuh yang tertahan")
    print(f"  (${fi(fee)} per siklus skala-Zcash) > laba pada stake realistis mana pun")
    print("  di pasar berlantai $100 rb-$1 jt (stake impas > "
          f"${fi(FGCF_BASE)} posisi).")
    print("  Front-loading: memajukan engagement NYATA 6 bulan menelan biaya nilai-")
    print(f"  waktu fee saja: ${fi(fee * OPP * 0.5)} per engagement skala-Zcash untuk")
    print("  delta yang sama — akuntansi penyelesaian menutupnya juga (fee yang")
    print("  penyelesaiannya jatuh sesudah hari ke-365 tidak terhitung).")
    print()


# ---------------------------------------------------------------- S3


def s3():
    print("=" * 78)
    print("S3 — PUMP-AND-DUMP PASAR TRIASE (grammar Opportunity Markets)")
    print("Blueprint: 'harga pasar adalah peringkat' — TANPA definisi temporal.")
    print("Dua varian serangan: (i) snipe snapshot — pompa harga sesaat sebelum")
    print("potret peringkat (model CPMM: posisi = L x (sqrt(1+d)-1), rugi lepas =")
    print("posisi x d/(1+d)); (ii) tahan sepanjang jendela (model arus, turnover")
    print("0,25/hari ASUMSI pasar kecil, jendela triase 5 hari ASUMSI).")
    print("Gain = P(menang | lolos penilaian) 20% (ASUMSI) x award.")
    print("=" * 78)
    awards = (3_600, 25_000, 100_000)
    print("  Gain EV: " + " | ".join(f"award ${fi(a)} -> ${fi(0.2 * a)}" for a in awards))
    print(f"  {'L':>9} {'delta':>6} {'Snipe snapshot':>15} {'Tahan 5 hari':>13}")
    for L in (5_000, 10_000, 20_000):
        for d in (0.5, 1.0, 2.0):
            pos = L * (math.sqrt(1 + d) - 1)
            snipe = pos * d / (1 + d)
            hold = TURNOVER_BASE * L * 5 * d / 2
            print(f"  {fi(L):>9} {fd(d * 100, 0):>5}% {fi(snipe):>15} {fi(hold):>13}")
    print("  -> Snipe snapshot pada L=$10 rb, d=100% hanya $2.071: lolos terhadap")
    print("     EV award $25 rb ($5.000) dan $100 rb ($20.000). TWAP triase menaikkan")
    print("     biaya ke kolom 'tahan', tetapi award besar tetap tembus di L kecil —")
    print("     kedalaman minimum pasar aplikasi harus diskalakan ke pool.")
    print()


# ---------------------------------------------------------------- S4

JUROR_PAY = 50.0
BRIBE = 5 * JUROR_PAY
FLIP_EFF = 0.7


def s4a():
    print("=" * 78)
    print("S4a — SUAP JUROR (subset acak grammar Deep)")
    print(f"ASUMSI: bayaran juror ${fi(JUROR_PAY)}/berkas; suap kontingen ${fi(BRIBE)}")
    print("(5x bayaran, dibayar hanya bila hasil berbalik — kontrak suap ala Dark")
    print("DAO); efikasi balik 0,7. P(berkas target masuk subset) = n/N aturan")
    print("n absolut terkunci: 66/98, 142/500, 179/2.000.")
    print("=" * 78)
    print(f"  {'N':>6} {'P(masuk)':>9} {'Panel':>6} {'EV biaya':>10} {'EV gain award 25 rb':>20} {'EV gain award 100 rb':>21}")
    for N, n in ((98, 66), (500, 142), (2000, 179)):
        p = n / N
        for j, need in ((1, 1), (3, 2)):
            cost = need * BRIBE * p * FLIP_EFF
            g25 = p * FLIP_EFF * 25_000
            g100 = p * FLIP_EFF * 100_000
            print(f"  {fi(N):>6} {fd(p, 3):>9} {j:>6} {fi(cost):>10} {fi(g25):>20} {fi(g100):>21}")
    print("  -> Dengan suap kontingen yang bisa diverifikasi, ROI 50-400x di semua")
    print("     konfigurasi panel. Pertahanan yang benar-benar bekerja bersifat")
    print("     kriptografis: verdict commit-reveal TANPA bukti cara juror memilih")
    print("     (receipt-free) membuat suap kontingen tidak bisa ditegakkan —")
    print("     penyerang harus membayar di muka ke SELURUH pool juror (ASUMSI 30")
    print(f"     juror x ${fi(BRIBE)} = ${fi(30 * BRIBE)} per percobaan, tanpa jaminan),")
    print("     yang membalik EV untuk award $25 rb dan menekan award $100 rb.")
    print()


CRAFT = 75.0
POISON_SHIFT = 0.30


def s4b():
    print("=" * 78)
    print("S4b — POISONING MODEL ASSESSOR (clean-label)")
    print(f"ASUMSI: berkas racun harus tampak kuat (juror menilainya tinggi secara")
    print(f"jujur — label bersih); biaya rekayasa ${fi(CRAFT)}/berkas; kadar racun")
    print("15% subset latih menggeser peluang menang berkas target +30%.")
    print("=" * 78)
    print(f"  {'N':>6} {'Subset':>7} {'Racun di subset':>16} {'Submit perlu':>13} {'Biaya':>10} {'Gain 25 rb':>11} {'Gain 100 rb':>12}")
    for N, n in ((98, 66), (500, 142), (2000, 179)):
        in_sub = 0.15 * n
        subs = in_sub / (n / N)
        cost = subs * CRAFT
        print(f"  {fi(N):>6} {n:>7} {fd(in_sub, 1):>16} {fi(subs):>13} {fi(cost):>10} "
              f"{fi(POISON_SHIFT * 25_000):>11} {fi(POISON_SHIFT * 100_000):>12}")
    print("  -> Engagement kecil (N=98) paling rapuh: $1.102 membeli kadar racun")
    print("     penuh. Plafon pengaruh klaster 5% bobot latih memaksa >= 3 klaster")
    print("     fitur berbeda (ASUMSI biaya x3) -> $3.307/$16.875/$67.500: membunuh")
    print("     serangan pada award $25 rb, menekan award $100 rb.")
    print()


def s4c():
    print("=" * 78)
    print("S4c — KOLUSI APLIKANT<->ASSESSOR DI DALAM TOLERANSI SLASHING")
    print("Monte Carlo: portofolio assessor 600 berkas (ASUMSI), divergensi jujur")
    print("N(0, 8); berkas kolusi bergeser +b pada fraksi f portofolio. Audit acak")
    print("k=40, uji ganda terkunci (MAD > 8,7 ATAU |bias| > 3,8). Audit tertarget:")
    print("20 berkas |divergensi| terbesar (peringkat teramati + noise N(0,4));")
    print("ambang MAD tertarget dikalibrasi persentil 99,5 dari 2.000 trial jujur.")
    print("Gain kolusi (ASUMSI): f x 600 berkas x $500 potongan uplift per berkas.")
    print("=" * 78)
    rng = random.Random(20261209)
    M, K_R, K_T, SIG, NOISE = 600, 40, 20, 8.0, 4.0

    def portfolio(f, b):
        ncol = int(round(f * M))
        return [rng.gauss(b, SIG) if i < ncol else rng.gauss(0, SIG) for i in range(M)]

    def rand_hit(divs):
        s = rng.sample(divs, K_R)
        mad = sum(abs(x) for x in s) / K_R
        bias = sum(s) / K_R
        return mad > 8.7 or abs(bias) > 3.8

    def targ_mad(divs):
        top = sorted(divs, key=lambda x: -abs(x + rng.gauss(0, NOISE)))[:K_T]
        return sum(abs(x) for x in top) / K_T

    cal = sorted(targ_mad(portfolio(0.0, 0.0)) for _ in range(2000))
    thr_t = cal[int(0.995 * len(cal))]
    print(f"  Ambang MAD audit tertarget (kalibrasi jujur): {fd(thr_t, 1)} poin")
    honest_fp = sum(1 for _ in range(1000) if targ_mad(portfolio(0.0, 0.0)) > thr_t) / 1000
    print(f"  Salah-flag assessor jujur oleh audit tertarget: {fd(honest_fp * 100, 2)}%")
    print(f"  {'f':>5} {'b':>4} {'Deteksi acak':>13} {'Deteksi gabungan':>17} {'Deteksi/thn (4 ronde)':>22} {'Gain/thn':>10} {'Slash perlu':>12}")
    for f, b in ((0.05, 15), (0.05, 30), (0.10, 15), (0.10, 30)):
        T = 3000
        hr = hg = 0
        for _ in range(T):
            divs = portfolio(f, b)
            r = rand_hit(divs)
            g = r or (targ_mad(divs) > thr_t)
            hr += r
            hg += g
        p_r, p_g = hr / T, hg / T
        p_yr = 1 - (1 - p_g) ** 4
        gain = f * M * 500
        slash = gain / p_yr if p_yr > 0 else float("inf")
        print(f"  {fd(f * 100, 0):>4}% {b:>4} {fd(p_r * 100, 1):>12}% {fd(p_g * 100, 1):>16}% "
              f"{fd(p_yr * 100, 1):>21}% {fi(gain):>10} {fi(slash):>12}")
    print("  -> Kolusi fraksi-rendah (f=5%) LOLOS uji acak menurut konstruksi:")
    print("     divergensi tercampur di bawah ambang. Audit tertarget (peringkat")
    print("     deviasi terbesar) menaikkan deteksi tajam karena berkas kolusi")
    print("     justru menempati ekor deviasi. Slash perlu = gain / P(tertangkap")
    print("     setahun) — tanpa audit tertarget, slash yang dituntut tidak")
    print("     realistis terhadap ekonomi assessor.")
    print()


def s4d():
    print("=" * 78)
    print("S4d — GAMING JENDELA REKALIBRASI SIGMA")
    print("Penyerang berperilaku bising (sigma 16, tanpa bias) selama kalibrasi")
    print("agar estimasi sigma jujur membengkak; ambang bias berskala ~ sigma.")
    print("q = pangsa observasi kalibrasi yang dikuasai penyerang.")
    print("=" * 78)
    print(f"  {'q':>6} {'Sigma estimasi':>15} {'Ambang bias':>12} {'Ruang bias gratis':>18}")
    for q in (0.05, 0.25, 0.50, 1.00):
        s_est = math.sqrt((1 - q) * 64 + q * 256)
        thr = 3.8 * s_est / 8
        print(f"  {fd(q, 2):>6} {fd(s_est, 2):>15} {fd(thr, 2):>12} {fd(thr - 3.8, 2):>17} poin")
    print("  -> Bila sigma diestimasi dari data assessor sendiri (q -> 1), penyerang")
    print("     membeli +3,8 poin ruang bias — persis sebesar ambang aslinya.")
    print("     Sumber sigma yang kebal: dispersi ANTAR-juror pada berkas yang sama")
    print("     (assessor tidak menyentuhnya) + estimator robust (median/MAD) +")
    print("     lantai ambang pada kalibrasi peluncuran (pelebaran > 1,25x wajib")
    print("     lewat governance rezim ketat).")
    print()


# ---------------------------------------------------------------- S5

AUDIT_BASE = 58.0
FARM_COST = 8.0
AUDIT_COST = 40.0


def s5a():
    print("=" * 78)
    print("S5a — FARMING BAYARAN DASAR AUDITOR ($58/audit terkunci)")
    print(f"ASUMSI: biaya audit usaha-rendah ${fi(FARM_COST)} (komputasi agen) vs")
    print(f"jujur ${fi(AUDIT_COST)}; peluang lolos gerbang validasi: usaha-rendah")
    print("37%, jujur 95%. Stake audit = 3x dasar ($174), hangus bila validasi")
    print("gagal. Volume tahun-1: 188 audit (SUMBER feature-test).")
    print("=" * 78)
    rows = [
        ("Tanpa gerbang (desain terkunci saat ini)", 1.00, 1.00, 0),
        ("Gerbang validasi saja", 0.37, 0.95, 0),
        ("Gerbang validasi + stake $174", 0.37, 0.95, 174),
    ]
    print(f"  {'Skema':<42} {'EV petani':>10} {'EV jujur':>10}")
    for name, vf, vh, stake in rows:
        ev_f = vf * AUDIT_BASE - FARM_COST - (1 - vf) * stake
        ev_h = vh * AUDIT_BASE - AUDIT_COST - (1 - vh) * stake
        print(f"  {name:<42} {fi(ev_f):>10} {fi(ev_h):>10}")
    print(f"  Sewa farming tanpa gerbang bila petani merebut 50% dari 188 audit:")
    print(f"  94 x ${fi(AUDIT_BASE - FARM_COST)} = ${fi(94 * (AUDIT_BASE - FARM_COST))}/tahun, "
          "sambil mengusir separuh cakupan audit jujur.")
    print("  -> Dasar $58 yang tidak digerbang validasi adalah keran farming;")
    print("     gerbang + stake membalik EV petani ke -$96 sementara EV jujur")
    print("     tetap +$6 (belum termasuk bonus menang $100).")
    print()


OBJ_BOND = 25.0


def s5b():
    print("=" * 78)
    print("S5b — GRIEFING KEBERATAN: MENAHAN PELEPASAN ESCROW")
    print("Escrow lepas hanya sesudah jendela audit tutup tanpa sengketa menang /")
    print(f"Reality.eth final. Keberatan menggantung membekukan pelepasan; bond")
    print(f"masuk keberatan bisa sekecil ${fi(OBJ_BOND)} (ASUMSI, Gnosis). Kerusakan")
    print("= nilai waktu dana tertahan pada 6%/thn. Ekstorsi adalah model gain-nya.")
    print("=" * 78)
    print(f"  {'Yang dibekukan':>18} {'Tunda 30 hari':>14} {'Tunda 90 hari':>14} {'Bond usulan 2%':>16} {'Cakupan':>8}")
    for name, C in (("Satu award $50 rb", 50_000), ("Satu engagement $350 rb", 350_000),
                    ("SELURUH pool $5,87 jt", 5_870_000)):
        d30 = C * OPP * 30 / 365
        d90 = C * OPP * 90 / 365
        bond = max(100, 0.02 * C)
        print(f"  {name:>18} {fi(d30):>14} {fi(d90):>14} {fi(bond):>16} {fd(bond / d90):>8}")
    print(f"  -> Dengan bond $25 dan pembekuan seluruh pool, leverage griefing")
    print(f"     mencapai {fi(5_870_000 * OPP * 90 / 365 / OBJ_BOND)}x terhadap kerusakan")
    print("     90 hari. Isolasi pelepasan per-award (yang tak disengketakan lepas")
    print("     tepat waktu) + lantai bond 2% dari nilai disengketakan membalik")
    print("     semua baris ke cakupan >= 1,35x.")
    print()


# ---------------------------------------------------------------- S6

GUARD_SCEN = [
    ("Deep Funding berjalan", 350_000, 173, 259),
    ("Deep Funding + luncur", 350_000, 1_673, 2_509),
    ("Zcash berjalan", 5_870_000, 2_895, 4_342),
    ("Zcash + luncur", 5_870_000, 4_395, 6_592),
]


def guardian_bond(pool):
    return min(10_000, max(3_000, 0.00125 * pool))


def s6():
    print("=" * 78)
    print("S6 — PENYALAHGUNAAN GUARDIAN")
    print("(a) Griefing pause berulang: bond terkunci vs kerusakan per pause")
    print("(SUMBER kerusakan: feature-test S4 + ronde-2 retest).")
    print("=" * 78)
    print(f"  {'Skenario':<26} {'Bond':>9} {'Rusak R1':>10} {'Cakupan':>8} {'Rusak R2':>10} {'Cakupan':>8}")
    for name, pool, d1, d2 in GUARD_SCEN:
        b = guardian_bond(pool)
        print(f"  {name:<26} {fi(b):>9} {fi(d1):>10} {fd(b / d1):>8} {fi(d2):>10} {fd(b / d2):>8}")
    print("  -> Ekonomi murni TAHAN: setiap pause tak-teratifikasi merugikan")
    print("     guardian 1,11-17,34x kerusakan yang ia timbulkan (terburuk 1,11x). Celahnya bukan")
    print("     angka: blueprint tidak punya aturan strikes/cooldown — tidak ada")
    print("     yang mencabut kunci guardian yang berulang kali membakar bond.")
    print()
    print("(b) Pause membunuh pengukuran TWAP / pelepasan escrow: teks blueprint")
    print("membatasi pause pada 'pasar baru + spending baru' — jam TWAP yang")
    print("sedang berjalan, tunda eksekusi, dan pelepasan escrow TIDAK tercakup.")
    print("Itu benar hanya bila implementasi menaati teks secara harfiah;")
    print("blueprint tidak menuliskannya sebagai non-efek eksplisit.")
    print()
    print("(c) Kolusi guardian + manipulator: pause yang 'diratifikasi' pasar")
    print("tidak membakar bond. Meratifikasi secara palsu lewat rezim DASAR hanya")
    c_lo = attack_cost(100_000, 5, 0.01, turnover=TURNOVER_ADV)
    c_hi = attack_cost(100_000, 5, 0.01, turnover=TURNOVER_BASE)
    print(f"berharga ${fi(c_lo)}-${fi(c_hi)} (biaya serang g=0 rezim dasar), sementara")
    print("nilai yang diselamatkan = bond + kerusakan yang bisa ditimbulkan gratis:")
    for name, pool, d1, d2 in (("Deep Funding + luncur (R2)", 350_000, 0, 2_509),
                               ("Zcash + luncur (R2)", 5_870_000, 0, 6_592)):
        val = guardian_bond(pool) + d2
        print(f"  {name}: nilai ${fi(val)} vs biaya ratifikasi palsu ${fi(c_lo)}-${fi(c_hi)} "
              f"-> leverage {fd(val / c_hi, 1)}-{fd(val / c_lo, 1)}x")
    val_z = guardian_bond(5_870_000) + 6_592
    fl_r = max(250_000, 20 * val_z)
    c_strict = attack_cost(fl_r, 14, 0.05)
    print(f"  Ratifikasi di bawah rezim KETAT (lantai max($250 rb, 20x nilai")
    print(f"  berisiko ${fi(val_z)}) = ${fi(fl_r)}): biaya ${fi(c_strict)} = "
          f"{fd(ratio(c_strict, val_z))}x nilai -> kolusi mati.")
    print()


# ---------------------------------------------------------------- S7

ZCASH_PCT_FEE = 117_400


def s7a():
    print("=" * 78)
    print("S7a — PENYALAHGUNAAN REFUND PEMBATALAN (menghindar sesudah kerja selesai)")
    print("Harga triase + harga assessor bersifat PUBLIK selama penilaian: sponsor")
    print("memperoleh produk informasinya (peringkat) sebelum penilaian selesai,")
    print("lalu membatalkan dan membayar hanya fraksi pro-rata (fee-model S3.2).")
    print("ASUMSI kelengkapan sinyal peringkat: f=0,4 -> 65%; 0,6 -> 85%; 0,8 -> 95%")
    print("(pasar mengonvergen lebih awal daripada pekerjaan administratif).")
    print("=" * 78)
    print(f"  {'Batal pada f':>13} {'Sinyal didapat':>15} {'Bayar kini':>12} {'Hemat':>10}")
    for f, sig in ((0.4, 65), (0.6, 85), (0.8, 95)):
        pay = f * ZCASH_PCT_FEE + 500
        print(f"  {fd(f, 1):>13} {sig:>14}% {fi(pay):>12} {fi(ZCASH_PCT_FEE + 500 - pay):>10}")
    print("  Pada f=0,6 sponsor memanen 85% produk dengan 60% harga (hemat $46.960")
    print("  pada skala Zcash), lalu mendistribusikan sendiri di luar platform.")
    print("  Aturan usulan: retensi dikunci ke INFORMASI yang terkirim, bukan")
    print("  pekerjaan yang selesai — sesudah verdict subset juror terbit (model")
    print("  hidup, ASUMSI ~ f=0,35 linimasa), retensi pct fee = 100%; pool tetap")
    print("  kembali. Penghindaran sesudah tonggak itu menghemat $0.")
    print(f"  Cek Treasury: biaya langsung tertanggung pada tonggak = juror maks")
    print(f"  $20.000 + pasar/rubric $450 = $20.450 << fee tertahan ${fi(ZCASH_PCT_FEE)}.")
    print()


def s7c():
    print("=" * 78)
    print("S7c — APLIKASI SYBIL PEMENANG PALSU")
    print("ASUMSI: ronde N=98 berkas asli, 10 award, award rata-rata $25.000;")
    print("berkas Sybil hasil generasi agen berharga $50, masing-masing berpeluang")
    print("2% layak-award (vs 10,2% berkas asli); 80% Sybil tertolak di gerbang")
    print("kelayakan (deposit hangus), klaster near-duplicate menaikkan tolakan")
    print("ke 95%. Deposit dikembalikan penuh untuk aplikant jujur.")
    print("=" * 78)
    print(f"  {'Sybil':>6} {'EV rebut':>10} {'Deposit 0':>11} {'Deposit $250':>13} {'Deposit $500':>13} {'$500+klaster':>13}")
    for s in (25, 50, 100):
        ev = s * 0.02 * 25_000
        craft = s * 50
        nets = []
        for dep, rej in ((0, 0.8), (250, 0.8), (500, 0.8), (500, 0.95)):
            nets.append(ev - craft - s * rej * dep)
        print(f"  {s:>6} {fi(ev):>10} {fi(nets[0]):>11} {fi(nets[1]):>13} {fi(nets[2]):>13} {fi(nets[3]):>13}")
    print("  (kolom = EV bersih penyerang sesudah biaya rekayasa + deposit hangus)")
    print("  -> Tanpa deposit, Sybil adalah mesin cetak EV. Deposit $500 saja")
    print("     belum cukup (EV tetap positif tipis); deposit $500 + tolakan")
    print("     klaster/dust 95% membaliknya negatif. Deposit yang sama juga")
    print("     menaikkan biaya modal poisoning S4b (tetapi tidak menghukumnya —")
    print("     berkas racun lolos kelayakan, depositnya kembali).")
    print()


# ---------------------------------------------------------------- S8


def s8():
    print("=" * 78)
    print("S8 — LAPISAN ORACLE: REALITY.ETH & KLEROS")
    print("(a) Perang eskalasi bond Reality.eth: setiap jawaban baru menggandakan")
    print("bond. Yang bertahan terakhir saat jendela tutup memenangkan jawaban;")
    print("kekalahan total di Kleros menyerahkan bond ke pihak yang benar.")
    print("=" * 78)
    for b0 in (50, 1_000):
        print(f"  Bond awal ${fi(b0)}:")
        cum = 0
        for k in range(0, 11):
            cum += b0 * (2 ** k)
            if k in (4, 6, 7, 10):
                print(f"    ronde {k:>2}: bond jawaban ${fi(b0 * 2 ** k):>9} | "
                      f"total terkunci penyerang ${fi(cum):>9}")
    print(f"  Reserve sengketa tahun-1 (SUMBER fee-model): $6.220 — pertahanan")
    print("  jujur kehabisan dana di sekitar ronde 6-7 pada bond awal $50.")
    print("  Gain membalik resolusi FGCF = seluruh bunga terbuka pasar futarchy")
    print("  yang mengacu FGCF-365 tahun itu (ASUMSI $300 rb-$1 jt lintas pasar).")
    print()
    print("(b) Suap Kleros (mekanisme): panel 3 -> 7 -> 15 juror per banding")
    print("(ASUMSI pola Kleros: juror berlipat +1). Suap per juror harus menutup")
    print("eksposur kehilangan stake $200 + reward $50, premium risiko 2x -> $500.")
    tot = 0
    for jurors in (3, 7, 15):
        maj = jurors // 2 + 1
        tot += maj * 500
        print(f"    panel {jurors:>2}: mayoritas {maj} x $500 = ${fi(maj * 500)}")
    print(f"  Total suap bertahan 3 ronde: ${fi(tot)}. Tetapi FGCF adalah angka")
    print("  OBJEKTIF yang bisa direproduksi siapa pun dari data on-chain (query")
    print("  publik dirujuk blueprint): juror yang memilih melawan angka yang bisa")
    print("  dicek akan tampak tidak koheren di banding. ASUMSI P(banding")
    print("  mengoreksi) 90%/ronde -> P(suap bertahan 2 banding) ~= 1% -> EV suap")
    print(f"  negatif untuk gain < ${fi(tot / 0.01)}. Vonis lapis ini TAHAN —")
    print("  bersyarat pendanaan banding di (a) benar-benar ada.")
    print()


def main():
    print("#" * 78)
    print("UJI KEAMANAN MEKANISME FOREGUILD — manipulasi trade & permukaan serangan")
    print("Kasus dasar = asumsi menguntungkan penyerang (worst-case). Semua angka")
    print("adalah output program ini; konstanta ASUMSI berlabel di kepala berkas.")
    print("#" * 78)
    print()
    s1a()
    s1b()
    s1c()
    s2()
    s3()
    s4a()
    s4b()
    s4c()
    s4d()
    s5a()
    s5b()
    s6()
    s7a()
    s7c()
    s8()
    print("=" * 78)
    print("SELESAI — semua angka di atas adalah output program ini;")
    print("konstanta ASUMSI berlabel di kepala berkas security_sim.py.")
    print("=" * 78)


if __name__ == "__main__":
    main()
