#!/usr/bin/env python3
"""
Feature stress-test Foreguild — uji parameter NON-fee blueprint v2.
Stdlib only. Jalankan: python3 feature_sim.py

Sumber angka terverifikasi (dari berkas proyek, BUKAN asumsi):
- Pool Zcash $5.870.000, Deep Funding $350.000 / 98 repo (digest + blueprint §3)
- Audit-pool skim = 10% dari percentage fee; dispute reserve 5% (fee-model §2.2)
- Biaya langsung per engagement: pasar/rubric 450; juror 0,30% pool
  (min 800, maks 20.000); ops tetap 3.000/bln (fee-model §2.2)
- Tahun-1 dasar Skema A: gross 125.400, skim audit total 12.440,
  NET setelah ops 51.180; saldo bebas bln-24 108.580, bln-36 165.980;
  titik saldo terendah -9.000 (fee-model §2.4/§4)
- Parameter teruji (blueprint §5/§6): TWAP 5 hari; materialitas 1%;
  lantai likuiditas gabungan $100.000; subset juror 10-15%;
  bond guardian 1.000 sDAI, pause maks 72 jam; ambang baris anggaran
  10.000 sDAI; epoch allowance 30 hari.

SEMUA konstanta di bawah blok ini yang bertanda ASUMSI adalah asumsi
berlabel dengan rasional satu baris — bukan data.
"""

import math
import random

# ---------------------------------------------------------------- ASUMSI ---
# Uji 1 — manipulasi futarchy
TAU_TURNOVER = 0.25        # ASUMSI: arus lawan (arbitrase + flow jujur) per hari
                           # = 25% dari likuiditas gabungan; pasar governance
                           # kecil di Gnosis — angka ini sudah murah hati.
POSISI_FLOW = 0.50         # ASUMSI: 50% arus lawan berakhir sebagai posisi neto
                           # penyerang; sisanya round-trip antar arbitraseur.
GAIN_ADOPSI = [10_000, 25_000, 50_000]  # ASUMSI: nilai yang bisa diekstrak dari
                           # memaksa adopsi satu baris anggaran (baris > 10.000
                           # menurut blueprint §6; kasus buruk = nilai penuh).

# Uji 2 — sampling juror
Z95 = 1.96                 # interval kepercayaan 95%
P_WORST = 0.5              # proporsi kasus-terburuk (varians maksimum)
BIAYA_JUROR_PER_BERKAS = [25, 50]  # ASUMSI: biaya review manusia ahli per
                           # berkas (30-60 mnt kerja ahli); dua titik uji.

# Uji 3 — slashing assessor (skala skor 0-100)
SIGMAJUJUR = 8.0           # ASUMSI: simpangan baku divergensi per berkas
                           # assessor jujur vs panel manusia (SD antar-penilai
                           # ahli pada rubric 0-100 lazim 5-10 poin).
SIGMALAZY = 18.0           # ASUMSI: assessor malas (nilai tanpa membaca,
                           # sebaran lebar tak berkorelasi ke berkas).
BIAS_ADVERSARIAL = 12.0    # ASUMSI: assessor adversarial menggelembungkan
FRAKSI_TARGET = 0.30       #   30% berkas sebesar +12 poin (kolusi parsial).
K_AUDIT = [25, 40, 50]     # ukuran sampel audit (berkas dinilai ulang).
TRIALS = 20_000
SEED = 20261209

# Uji 4 — guardian
SUKU_WAKTU = 0.06          # ASUMSI: biaya peluang dana tertahan 6%/tahun.
FRIKSI_LUNCUR_PER_HARI = 500  # ASUMSI: biaya friksi sponsor per hari
                           # peluncuran tertunda (koordinasi, jendela program).
PAUSE_HARI = 3             # 72 jam (blueprint §5).

# Uji 5 — auditor
BIAYA_AUDIT = 40           # ASUMSI: biaya satu re-assessment (±30 mnt ahli).
P_MENANG_JIKA_ERROR = 0.80  # ASUMSI: keberatan atas error material menang di
                           # jalur sengketa 80% dari waktu.
ERR_RATE = [0.01, 0.03, 0.05]  # ASUMSI: laju error material penilaian.
BERKAS_PER_ENGAGEMENT = {  # ASUMSI jumlah berkas (hanya DF=98 terverifikasi
    "Zcash (pool 5,87 jt)": 300,   # dari digest; sisanya asumsi eksplorasi
    "Deep Funding (350 rb)": 98,   # mengikuti pola template fee_sim_wide).
    "Pool 500 rb x2": 150,
    "Pool 100 rb x4": 60,
}
INTENSITAS_AUDIT = 0.20    # ASUMSI: auditor mengaudit 20% berkas per tahun.
POOL_AUDIT_TH1 = 12_440    # skim tahun-1 dasar Skema A (fee-model §2.4).

# Uji 6 — ambang belanja: saldo bebas Skema A dasar (fee-model §4)
SALDO = {"seed (bln 3)": 9_000, "bln 12": 51_180, "bln 24": 108_580,
         "bln 36": 165_980}


def fmt(x):
    return f"{x:,.0f}".replace(",", ".")


# ============================================================ UJI 1 =========
def biaya_manipulasi(lantai_gabungan, twap_hari, delta, g_true):
    """Model sederhana (semua ASUMSI di kepala berkas):
    - one-shot CPMM: geser harga relatif delta pada pasar sisi L/2.
    - biaya tahan: arus lawan selama jendela TWAP berdagang melawan
      penyerang pada harga menyimpang rata-rata delta/2.
    - rugi posisi: posisi neto penyerang (50% arus) terselesaikan g_true
      di bawah harga wajar bila proposal sungguh buruk bagi FGCF.
      Untuk proposal BELANJA, g_true = 0: belanja tidak mengubah fee
      bruto yang terkumpul, jadi harga tidak punya jangkar fundamental.
    """
    sisi = lantai_gabungan / 2
    one_shot = sisi * (math.sqrt(1 + delta) - 1) ** 2
    arus = TAU_TURNOVER * lantai_gabungan * twap_hari
    tahan = arus * delta / 2
    posisi = POSISI_FLOW * arus * g_true
    return one_shot + tahan + posisi, arus


def uji_manipulasi():
    print("=" * 78)
    print("UJI 1 — KETAHANAN MANIPULASI FUTARCHY")
    print("Aturan teruji (blueprint §5): TWAP 5 hari, materialitas 1%,")
    print("lantai likuiditas gabungan $100.000 sDAI.")
    print(f"Model ASUMSI: turnover arus lawan {TAU_TURNOVER:.0%}/hari dari")
    print("likuiditas gabungan; posisi neto penyerang 50% dari arus.")
    print("delta = celah relatif yang harus ditahan penyerang selama TWAP;")
    print("g = kerugian FGCF sejati akibat proposal (jangkar fundamental).")
    print("Proposal belanja: g = 0 (belanja tak mengubah fee bruto).")
    print("=" * 78)
    skenario = [
        ("DASAR blueprint: lantai 100 rb, TWAP 5, delta 1%", 100_000, 5, 0.01),
        ("  lantai 100 rb, TWAP 7, delta 1%", 100_000, 7, 0.01),
        ("  lantai 250 rb, TWAP 5, delta 1%", 250_000, 5, 0.01),
        ("  lantai 250 rb, TWAP 7, delta 1%", 250_000, 7, 0.01),
        ("  lantai 100 rb, TWAP 5, delta 3% (pasar jujur -2%)", 100_000, 5, 0.03),
        ("  lantai 250 rb, TWAP 7, delta 5% (materialitas 5%)", 250_000, 7, 0.05),
    ]
    for nama, F, W, d in skenario:
        print(f"\n{nama}")
        for g in (0.0, 0.05, 0.20):
            biaya, arus = biaya_manipulasi(F, W, d, g)
            rasio = {G: biaya / G for G in GAIN_ADOPSI}
            print(f"  g={g:>4.0%}: arus lawan {fmt(arus):>9} | biaya serang "
                  f"${fmt(biaya):>9} | biaya/gain: "
                  f"10 rb={rasio[10_000]:.2f}x 25 rb={rasio[25_000]:.2f}x "
                  f"50 rb={rasio[50_000]:.2f}x")
    print("\nLantai likuiditas yang DIBUTUHKAN agar biaya serang >= gain")
    print("(proposal belanja, g=0 — kasus tanpa jangkar):")
    for G in GAIN_ADOPSI:
        for W, d, label in ((5, 0.01, "TWAP 5, mat 1%"),
                            (7, 0.01, "TWAP 7, mat 1%"),
                            (7, 0.05, "TWAP 7, mat 5%"),
                            (14, 0.05, "TWAP 7 + tunda eksekusi 7 (pasar terbuka), mat 5%")):
            perlu = G / (TAU_TURNOVER * W * d / 2)
            print(f"  gain ${fmt(G):>7} | {label:<58} lantai perlu ${fmt(perlu):>10}")
    print("\nPaket usulan proposal belanja: lantai = max($250 rb, 12x nilai baris),")
    print("materialitas 5%, TWAP 7 hari + tunda eksekusi 7 hari (pasar terbuka):")
    for G in GAIN_ADOPSI:
        F = max(250_000, 12 * G)
        biaya, _ = biaya_manipulasi(F, 14, 0.05, 0.0)
        print(f"  baris ${fmt(G):>7}: lantai ${fmt(F):>9} -> biaya serang "
              f"${fmt(biaya):>9} = {biaya / G:.2f}x gain")


# ============================================================ UJI 2 =========
def moe(N, n):
    """Margin of error proporsi (95%, p=0,5) dengan koreksi populasi finit."""
    if n >= N:
        return 0.0
    var = P_WORST * (1 - P_WORST) / n * (N - n) / (N - 1)
    return Z95 * math.sqrt(var)


def n_perlu(N, e):
    n0 = Z95 ** 2 * P_WORST * (1 - P_WORST) / e ** 2
    return math.ceil(n0 / (1 + (n0 - 1) / N))


def anggaran_juror(pool):
    """Baris biaya juror fee-model §2.2: 0,30% pool, min 800, maks 20.000."""
    return min(20_000, max(800, 0.003 * pool))


def uji_sampling():
    print("\n" + "=" * 78)
    print("UJI 2 — SAMPLING PENILAIAN GRAMMAR DEEP (subset juror 10-15%)")
    print("Statistik: margin of error (MoE) proporsi berkas-di-atas-ambang,")
    print("kepercayaan 95%, p=0,5 (kasus terburuk), koreksi populasi finit.")
    print("=" * 78)
    for N in (98, 500, 2000):
        print(f"\nN = {N} berkas")
        for f in (0.10, 0.125, 0.15):
            n = max(1, round(N * f))
            print(f"  subset {f:>5.1%} (n={n:>4}): MoE = ±{moe(N, n):.1%}")
        for e in (0.05, 0.07, 0.10):
            n = n_perlu(N, e)
            print(f"  perlu MoE ±{e:.0%}: n = {n:>4} ({n / N:.0%} dari N)")
    print("\nBiaya subset vs review penuh (ASUMSI biaya per berkas):")
    for biaya in BIAYA_JUROR_PER_BERKAS:
        print(f" -- ${biaya}/berkas --")
        for N, target_e in ((98, 0.10), (500, 0.07), (2000, 0.07)):
            n = n_perlu(N, target_e)
            print(f"  N={N:>5}: subset n={n:>4} = ${fmt(n * biaya):>8} | "
                  f"penuh = ${fmt(N * biaya):>8} | hemat "
                  f"{(1 - n / N):.0%}")
    print("\nCek silang anggaran juror fee-model (0,30% pool, min 800, maks 20.000)")
    print("vs subset yang sanggup dibeli anggaran itu:")
    pasangan = [(350_000, 98), (500_000, 150), (100_000, 60), (5_870_000, 300)]
    for pool, N in pasangan:
        angg = anggaran_juror(pool)
        baris = f"  pool ${fmt(pool):>9}, N={N:>4}: anggaran ${fmt(angg):>7} ->"
        for biaya in BIAYA_JUROR_PER_BERKAS:
            n_beli = min(N, int(angg // biaya))
            baris += (f"  @${biaya}: n={n_beli} (MoE ±{moe(N, max(n_beli, 1)):.0%})"
                      if n_beli < N else f"  @${biaya}: sensus")
        print(baris)


# ============================================================ UJI 3 =========
def uji_slashing():
    print("\n" + "=" * 78)
    print("UJI 3 — KALIBRASI TOLERANSI SLASHING ASSESSOR (Monte Carlo)")
    print(f"ASUMSI: divergensi per berkas jujur ~ N(0, {SIGMAJUJUR:.0f}); malas ~")
    print(f"N(0, {SIGMALAZY:.0f}); adversarial: {FRAKSI_TARGET:.0%} berkas digeser")
    print(f"+{BIAS_ADVERSARIAL:.0f} poin. Statistik uji: MAD (rerata |divergensi|)")
    print("dan rerata bertanda (bias). Ambang = nilai harap jujur + 3 sigma.")
    print(f"Trials per sel: {TRIALS} (seed {SEED}).")
    print("=" * 78)
    rng = random.Random(SEED)
    e_abs_jujur = SIGMAJUJUR * math.sqrt(2 / math.pi)
    sd_abs_jujur = SIGMAJUJUR * math.sqrt(1 - 2 / math.pi)
    for k in K_AUDIT:
        tau_mad = e_abs_jujur + 3 * sd_abs_jujur / math.sqrt(k)
        tau_bias = 3 * SIGMAJUJUR / math.sqrt(k)
        hasil = {}
        for profil in ("jujur", "malas", "adversarial"):
            kena = 0
            for _ in range(TRIALS):
                if profil == "jujur":
                    d = [rng.gauss(0, SIGMAJUJUR) for _ in range(k)]
                elif profil == "malas":
                    d = [rng.gauss(0, SIGMALAZY) for _ in range(k)]
                else:
                    d = [(rng.gauss(BIAS_ADVERSARIAL, SIGMAJUJUR)
                          if rng.random() < FRAKSI_TARGET
                          else rng.gauss(0, SIGMAJUJUR)) for _ in range(k)]
                mad = sum(abs(x) for x in d) / k
                bias = sum(d) / k
                if mad > tau_mad or abs(bias) > tau_bias:
                    kena += 1
            hasil[profil] = kena / TRIALS
        print(f"\nk = {k} berkas audit: ambang MAD > {tau_mad:.1f} poin, "
              f"|bias| > {tau_bias:.1f} poin")
        print(f"  salah-slash assessor JUJUR : {hasil['jujur']:.2%}")
        print(f"  deteksi assessor MALAS     : {hasil['malas']:.2%}")
        print(f"  deteksi ADVERSARIAL parsial: {hasil['adversarial']:.2%}")
        dua = 1 - (1 - hasil['adversarial']) ** 2
        print(f"  deteksi adversarial dlm 2 ronde audit independen: {dua:.2%}")


# ============================================================ UJI 4 =========
def uji_guardian():
    print("\n" + "=" * 78)
    print("UJI 4 — EKONOMI GUARDIAN (pause 72 jam, bond 1.000 sDAI)")
    print("Kadaluarsa engagement dari fee-model/template: 8 engagement/thn")
    print("(Zcash + Deep Funding + 2x pool 500 rb + 4x pool 100 rb).")
    print(f"Kerusakan = nilai-waktu pool tertahan (ASUMSI {SUKU_WAKTU:.0%}/thn x")
    print(f"{PAUSE_HARI} hari) + friksi peluncuran tertunda (ASUMSI")
    print(f"${FRIKSI_LUNCUR_PER_HARI}/hari) bila ada peluncuran terjadwal.")
    print("Catatan: bond hangus masuk TREASURY, kerusakan ditanggung")
    print("sponsor/penerima — penerima kompensasi != pihak yang dirugikan.")
    print("=" * 78)
    skenario = [
        ("Tidak ada engagement berjalan", 0, False),
        ("Deep Funding berjalan (pool 350 rb)", 350_000, False),
        ("Deep Funding + peluncuran terjadwal", 350_000, True),
        ("Zcash berjalan (pool 5,87 jt)", 5_870_000, False),
        ("Zcash + peluncuran terjadwal", 5_870_000, True),
    ]
    for nama, pool, luncur in skenario:
        rusak = pool * SUKU_WAKTU * PAUSE_HARI / 365
        if luncur:
            rusak += FRIKSI_LUNCUR_PER_HARI * PAUSE_HARI
        usulan = min(10_000, max(2_500, 0.001 * pool))
        print(f"  {nama:<42} kerusakan ${fmt(rusak):>7} | bond 1.000 "
              f"menutup {1000 / rusak if rusak else float('inf'):.1f}x | "
              f"bond usulan ${fmt(usulan):>7} menutup "
              f"{usulan / rusak if rusak else float('inf'):.1f}x")
    print("\nAturan usulan: bond = max(2.500 sDAI, 0,1% x pool engagement")
    print("terbesar yang sedang berjalan), plafon 10.000 sDAI.")


# ============================================================ UJI 5 =========
def uji_auditor():
    print("\n" + "=" * 78)
    print("UJI 5 — KOMPATIBILITAS INSENTIF AUDITOR")
    print("Blueprint §4: auditor dibayar dari audit pool HANYA bila")
    print("keberatannya menang. Skim pool = 10% pct fee (fee-model §2.2);")
    print(f"pool tahun-1 dasar = ${fmt(POOL_AUDIT_TH1)} (fee-model §2.4).")
    print(f"ASUMSI: biaya/audit ${BIAYA_AUDIT}, P(menang|error) "
          f"{P_MENANG_JIKA_ERROR:.0%}, intensitas audit {INTENSITAS_AUDIT:.0%}"
          " dari berkas.")
    print("=" * 78)
    total_berkas = (300 + 98 + 2 * 150 + 4 * 60)
    n_audit = round(total_berkas * INTENSITAS_AUDIT)
    print(f"Total berkas/thn (ASUMSI per engagement, DF=98 terverifikasi): "
          f"{total_berkas}; audit/thn: {n_audit}")
    print(f"Deep Funding sendirian: skim ${fmt(700)} vs biaya dasar "
          f"{round(98 * INTENSITAS_AUDIT)} audit — pool WAJIB lintas-engagement")
    print("(sub-akun Treasury, fee-model §3.1) atau engagement kecil bangkrut.")
    desain = [
        ("Menang-saja B=1.000", 0, 1_000),
        ("Menang-saja B=1.667 (BEP pd e=3%)", 0, 1_667),
        ("Menang-saja B=2.500", 0, 2_500),
        ("Hibrida: dasar 36/audit + bonus 600", 36, 600),
    ]
    for nama, dasar, bonus in desain:
        print(f"\n{nama}:")
        for e in ERR_RATE:
            p_menang = e * P_MENANG_JIKA_ERROR
            ev = dasar + p_menang * bonus - BIAYA_AUDIT
            menang = n_audit * p_menang
            bayar = n_audit * dasar + menang * bonus
            status = "OK" if bayar <= POOL_AUDIT_TH1 else "MELEBIHI POOL"
            print(f"  e={e:.0%}: EV/audit ${ev:>7.1f} | kemenangan/thn "
                  f"{menang:>5.1f} | total bayar ${fmt(bayar):>8} "
                  f"(pool ${fmt(POOL_AUDIT_TH1)}) {status}")


# ============================================================ UJI 6 =========
def uji_ambang():
    print("\n" + "=" * 78)
    print("UJI 6 — AMBANG BELANJA 10.000 sDAI & ALLOWANCE EPOCH 30 HARI")
    print("Ambang blueprint §6: pembayaran tunggal > 10.000 sDAI wajib")
    print("baris anggaran FutarchyProposal. Blueprint TIDAK menetapkan")
    print("ukuran allowance epoch — itu kanal tak-tergovernansi sebenarnya.")
    print("=" * 78)
    print("\nAmbang 10.000 sebagai % saldo bebas Treasury (Skema A dasar):")
    for label, saldo in SALDO.items():
        usulan = min(10_000, 0.10 * saldo)
        allow = min(15_000, 0.25 * saldo)
        print(f"  {label:<16} saldo ${fmt(saldo):>8}: ambang tetap = "
              f"{10_000 / saldo:.0%} saldo | usulan min(10 rb, 10%) = "
              f"${fmt(usulan):>7} | allowance usulan min(15 rb, 25%) = "
              f"${fmt(allow):>7}")
    print("\nInventaris pembayaran tunggal > 10.000 pada tahun dasar")
    print("(dari arus fee-model; frekuensi = hitungan, bukan simulasi):")
    inventaris = [
        ("Penyemaian likuiditas pasar futarchy (lantai gabungan 100 rb)", 1),
        ("Batch bayar juror Zcash bila dibayar sekaligus (biaya 18-20 rb)", 1),
        ("Pembelian audit/infrastruktur besar (ASUMSI)", 2),
    ]
    total = 0
    for nama, n in inventaris:
        total += n
        print(f"  {nama:<62} {n}x/thn")
    print(f"  TOTAL proposal baris anggaran terpicu ambang: ±{total}x/tahun")
    print("  Siklus satu proposal >= 5 hari TWAP + jendela Reality.eth")
    print("  (±8-10 hari) -> beban governance 3-4x/tahun TIDAK menyumbat.")
    print("  Biaya juror per-juror (bukan batch) selalu < ambang: pembayaran")
    print("  ke juror individual pada pool terbesar pun ratusan sDAI.")


def main():
    uji_manipulasi()
    uji_sampling()
    uji_slashing()
    uji_guardian()
    uji_auditor()
    uji_ambang()
    print("\n" + "=" * 78)
    print("SELESAI — semua angka di atas adalah output program ini;")
    print("konstanta ASUMSI berlabel di kepala berkas feature_sim.py.")
    print("=" * 78)


if __name__ == "__main__":
    main()
