"""Harga wajar. Streamlit Cloud: file utama = app_wajar.py. Alat edukasi, bukan saran investasi."""
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import plotly.graph_objects as go
import streamlit as st

import analyzer as A
import valuasi as V
from ui_kit import *  # noqa: F401,F403  (komponen blok berwarna, latar blur, gaya)

st.set_page_config(page_title="Harga wajar", page_icon="💎", layout="wide", initial_sidebar_state="collapsed")
PAGES = ["Di bawah wajar", "Keystat", "Harga wajar", "Kalkulator rugi"]

FMT = {"EPS": "Rp {:,.0f}", "BVPS": "Rp {:,.0f}", "PER": "{:.1f}x", "PBV": "{:.2f}x", "ROE %": "{:.1f}%", "ROA %": "{:.1f}%",
       "Margin laba %": "{:.1f}%", "Margin operasi %": "{:.1f}%", "DER x": "{:.2f}x", "Current ratio": "{:.2f}",
       "Dividen %": "{:.2f}%", "Omzet tumbuh %": "{:+.1f}%", "Market cap (Rp T)": "Rp {:,.1f} T", "Posisi 52 mgg %": "{:.0f}%"}
ARTI = {"EPS": "Laba bersih per saham (12 bulan terakhir). Negatif = perusahaan rugi.",
        "BVPS": "Nilai buku (ekuitas) per saham. Negatif = ekuitas minus.",
        "PER": "Berapa kali laba tahunan yang dibayar pasar. Rendah = murah, tapi pastikan labanya konsisten.",
        "PBV": "Harga dibanding nilai buku. Di bawah 1x = harga lebih murah dari nilai bukunya.",
        "ROE %": "Laba dibanding modal pemegang saham. Makin tinggi makin efisien; di bawah 8% tergolong rendah.",
        "ROA %": "Laba dibanding total aset.", "Margin laba %": "Porsi laba bersih dari omzet.",
        "Margin operasi %": "Porsi laba operasi dari omzet.",
        "DER x": "Utang dibanding ekuitas. Di atas 2x berisiko (bank wajar lebih tinggi).",
        "Current ratio": "Aset lancar dibanding utang jangka pendek. Di bawah 1 = likuiditas ketat.",
        "Dividen %": "Dividen setahun dibanding harga sekarang.", "Omzet tumbuh %": "Pertumbuhan omzet terbaru.",
        "Market cap (Rp T)": "Nilai pasar perusahaan dalam triliun rupiah.",
        "Posisi 52 mgg %": "0% = di harga terendah 52 minggu, 100% = di tertinggi."}


def tone_ks(k, v):
    if v is None:
        return "n"
    r = {"PER": lambda x: "g" if x < 10 else "n" if x <= 20 else "a" if x <= 30 else "r",
         "PBV": lambda x: "g" if x < 1 else "n" if x <= 3 else "a" if x <= 5 else "r",
         "ROE %": lambda x: "g" if x >= 15 else "n" if x >= 8 else "a" if x >= 0 else "r",
         "ROA %": lambda x: "g" if x >= 5 else "n" if x >= 2 else "a" if x >= 0 else "r",
         "Margin laba %": lambda x: "g" if x >= 10 else "n" if x >= 3 else "a" if x >= 0 else "r",
         "Margin operasi %": lambda x: "g" if x >= 10 else "n" if x >= 3 else "a" if x >= 0 else "r",
         "DER x": lambda x: "g" if x <= 0.5 else "n" if x <= 1.5 else "a" if x <= 3 else "r",
         "Current ratio": lambda x: "g" if x >= 1.5 else "n" if x >= 1 else "a",
         "Dividen %": lambda x: "g" if x >= 3 else "n",
         "Omzet tumbuh %": lambda x: "g" if x >= 10 else "n" if x >= 0 else "a" if x >= -10 else "r",
         "EPS": lambda x: "g" if x > 0 else "r", "BVPS": lambda x: "g" if x > 0 else "r"}
    return r.get(k, lambda x: "n")(v)


def chipks(ks, keys=("PER", "PBV", "ROE %", "DER x", "Dividen %")):
    return "".join(f'<span class="chip {tone_ks(k, ks[k])}">{k.replace(" %", "").replace(" x", "")} {FMT[k].format(ks[k])}</span>'
                   for k in keys if ks.get(k) is not None)


def verdict(p):
    return ("DI BAWAH WAJAR (murah)" if p <= -5 else "SEKITAR WAJAR" if p <= 5 else "AGAK DI ATAS WAJAR" if p <= 15
            else "JAUH DI ATAS WAJAR (mahal)")


# ---------- Data online ----------
@st.cache_data(ttl=120, show_spinner="Mengambil harga...")
def get_daily(c):
    return A.fetch_daily(c, "1y")


@st.cache_data(ttl=3600)
def _info(c):
    i, err = A._info(c)
    if i is None:
        raise RuntimeError(err)  # kegagalan tidak disimpan di cache
    return i


def get_info(c):
    try:
        return _info(c), None
    except Exception as e:
        return None, str(e)


def bar_fig(names, vals, price, extra_colors=None):
    f = go.Figure(go.Bar(x=vals, y=names, orientation="h", text=[rp(v) for v in vals], textposition="outside",
                         marker_color=extra_colors or [TONE["g"] if v > price else TONE["r"] for v in vals]))
    f.add_vline(x=price, line=dict(color="#ffffff", dash="dash"), annotation_text=f"Harga {rp(price)}")
    f.update_yaxes(automargin=True, autorange="reversed")
    return style(f, 62 * len(names) + 90)


# ---------- Halaman: pemindai ----------
def run_scan(universe, n):
    cand = V.bulk_liquid(list(universe), n)
    if not cand:
        st.session_state["wj"] = dict(rows=[], skip=[], blocked=False, n=0, t="", err="Gagal mengambil harga massal dari Yahoo. Coba lagi beberapa menit.")
        return
    bar = st.progress(0.0, text="Mengambil data fundamental...")
    rows, skip, blocked = [], [], False
    for k, (c, price, nilai) in enumerate(cand):
        bar.progress((k + 1) / len(cand), text=f"{c} ({k + 1}/{len(cand)})")
        info, err = A._info(c)
        if info is None:
            if "membatasi" in (err or "") or "Too Many" in (err or ""):
                blocked = True
                break
            skip.append((c, "gagal"))
            continue
        v = V.nilai(info, price)
        if v["status"] != "ok":
            skip.append((c, v["status"]))
        else:
            rows.append(dict(kode=c, nama=universe[c], harga=price, v=v, bank=info.get("sector") == "Financial Services"))
        time.sleep(0.25)
    bar.empty()
    st.session_state["wj"] = dict(rows=rows, skip=skip, blocked=blocked, n=len(cand), err="",
                                  t=datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%H:%M"))


def pg_scan(universe):
    res = st.session_state.get("wj")
    bg("stairs", prices=[r["harga"] for r in res["rows"]] if res and res["rows"] else [3, 5, 8, 12, 17, 23, 30], tone="g")
    h(grid([card("Saham di bawah harga wajar", "Pemindai",
                 more("Harga wajar = median dari Graham Number, PER wajar, dan PBV wajar (dari ROE). Hanya saham berlaba positif yang bisa "
                      "dinilai; yang rugi atau berekuitas minus dicatat terpisah dan bisa dihitung di Kalkulator rugi.", 60), "g")]))
    c1, c2, c3 = st.columns(3)
    n = c1.slider("Jumlah saham dipindai", 20, 150, 40, 10, key="wn")
    mos = c2.slider("Diskon minimal (%)", 0, 50, 15, key="wmos")
    roe_min = c3.slider("ROE minimal (%)", 0, 20, 8, key="wroe")
    urut = st.radio("Urutkan", ["Diskon terbesar", "Harga termurah"], horizontal=True, key="wurut")
    if st.button("🔍 Pindai saham di bawah wajar", type="primary", key="wgo"):
        run_scan(universe, n)
        st.rerun(scope="fragment")
    if res is None:
        h(grid([card("Belum dijalankan", "", "Tekan tombol di atas. Pemindaian mengambil data satu per satu, jadi butuh sekitar 1-2 menit.", "n")]))
        return
    if res["err"]:
        h(grid([card("Gagal", "", esc(res["err"]), "r")]))
        return
    lolos = []
    for r in res["rows"]:
        v, ks = r["v"], r["v"]["ks"]
        if -v["premium"] >= mos and (ks["ROE %"] is None or ks["ROE %"] >= roe_min) and (r["bank"] or ks["DER x"] is None or ks["DER x"] <= 2):
            lolos.append(r)
    lolos.sort(key=(lambda r: r["v"]["premium"]) if urut == "Diskon terbesar" else (lambda r: r["harga"]))
    blok = f" · Yahoo membatasi akses, hasil sebagian" if res["blocked"] else ""
    h(f'<div class="sub">Dijalankan {res["t"]} WIB · {res["n"]} saham likuid dipindai · {len(res["rows"])} bisa dinilai · '
      f'{len(lolos)} lolos filter · {len(res["skip"])} tidak bisa dinilai{blok}</div>')
    if not lolos:
        h(grid([card("Tidak ada yang lolos", "", "Coba turunkan diskon minimal atau ROE minimal.", "a")]))
    out = []
    for r in lolos:
        v = r["v"]
        p = v["premium"]
        out.append(f'<div class="card {ftone(p)}"><div class="kt">{esc(r["kode"])} · {esc(r["nama"])}</div>'
                   f'<div class="kv">Rp {r["harga"]:,.0f}</div>'
                   f'<div class="ks">Wajar {rp(v["wajar"])} · <span class="badge {ftone(p)}">diskon {-p:.0f}%</span></div>'
                   f'<div class="ks">Kisaran wajar {v["low"]:,.0f} - {v["high"]:,.0f}</div>{chipks(v["ks"])}</div>')
    h(grid(out))
    if res["skip"]:
        warna = {"rugi": "r", "usd": "a", "kosong": "n", "gagal": "n"}
        cp = "".join(f'<span class="chip {warna[s]}">{c} · {s}</span>' for c, s in res["skip"])
        h(f'<details class="card a"><summary>Tidak bisa dinilai ({len(res["skip"])}): rugi / ekuitas minus / laporan USD / data kosong</summary>'
          f'<div class="kf">{cp}<br>Saham yang rugi bisa dihitung perkiraannya di menu Kalkulator rugi.</div></details>')


# ---------- Halaman: keystat ----------
def pg_keystat(code, name, price, info, err):
    if info is None:
        bg("line", y=[1, 2, 1.5, 2.5, 2], tone="a")
        h(grid([card("Data fundamental tidak tersedia", "", esc(err), "r")]))
        return
    cur, fin = info.get("currency"), info.get("financialCurrency")
    usd = bool(fin and cur and fin != cur)
    ks = V.keystat(info, price, usd)
    sk = {"g": 1, "n": 0, "a": -.5, "r": -1}
    bg("bars", vals=[sk[tone_ks(k, v)] for k, v in ks.items() if v is not None] or [0, 0, 0])
    h(grid([card(f"{code} · {name}", rp(price), f"{esc(info.get('sector') or 'sektor n/a')} · {esc(info.get('industry') or '')}", "b")]))
    if usd:
        h(grid([card("Laporan keuangan dalam " + str(fin), "", "Angka per saham (EPS, BVPS, PER, PBV) tidak ditampilkan karena beda mata uang dengan harga.", "a")]))
    h(grid([card(k, FMT[k].format(v), "", tone_ks(k, v), more(ARTI[k], 45)) for k, v in ks.items() if v is not None]))
    kosong = [k for k, v in ks.items() if v is None]
    if kosong:
        h(f'<details class="card n"><summary>Tidak tersedia / tidak berlaku ({len(kosong)})</summary><div class="kf">{", ".join(kosong)}. '
          f'PER dan PBV kosong jika laba atau nilai buku negatif.</div></details>')
    h(grid([card("Catatan", "", more("Data dari Yahoo Finance, bisa terlambat atau keliru. Cocokkan dengan laporan keuangan resmi atau Stockbit.", 45), "n")]))


# ---------- Halaman: harga wajar ----------
def pg_wajar(code, name, price, info, err, d):
    bg("line", y=d.Close.tail(120).values, tone="b")
    if info is None:
        h(grid([card("Data fundamental tidak tersedia", "", esc(err), "r")]))
        return
    c1, c2, c3, c4 = st.columns(4)
    per = c1.slider("PER wajar (x)", 8, 25, 15, key="vper")
    ke = c2.slider("Imbal hasil minimal (%)", 8, 20, 12, key="vke")
    gg = c3.slider("Pertumbuhan jangka panjang (%)", 0, 8, 4, key="vg")
    mos = c4.slider("Margin of safety (%)", 0, 40, 20, key="vmos")
    v = V.nilai(info, price, float(per), ke / 100, gg / 100)
    if v["status"] != "ok":
        h(grid([card("Harga wajar tidak bisa dihitung", v["status"].upper(), esc(v["catatan"]), "r" if v["status"] == "rugi" else "a",
                     more("Gunakan menu Kalkulator rugi untuk perkiraan berbasis asumsi (spekulatif).", 40))]))
        h(grid([card("Angka yang ada", "", "", "n", chipks(v["ks"], ("ROE %", "Margin laba %", "Margin operasi %", "DER x", "Omzet tumbuh %")))]))
        return
    p, t = v["premium"], ftone(v["premium"])
    h(f'<div class="hero {t}"><div class="kt">{esc(code)} · {esc(name)}</div><div class="kpx">Rp {price:,.0f}</div>'
      f'<div class="kdec">{verdict(p)}</div><div class="ks">Harga wajar {rp(v["wajar"])} · harga sekarang {abs(p):.1f}% '
      f'{"di atas" if p > 0 else "di bawah"} wajar</div>{gauge((p + 40) / 80 * 100, True)}</div>')
    cards = [card("Harga wajar (median)", rp(v["wajar"]), f"kisaran {v['low']:,.0f} - {v['high']:,.0f}", t),
             card(f"Harga beli maks (MOS {mos}%)", rp(v["wajar"] * (1 - mos / 100)),
                  "sudah di bawah batas" if price <= v["wajar"] * (1 - mos / 100) else "harga masih di atas batas", "g" if price <= v["wajar"] * (1 - mos / 100) else "a")]
    arti = {"Graham": "Akar dari 22.5 x EPS x BVPS. Rumus konservatif, kurang cocok untuk perusahaan tumbuh cepat.",
            "PER": "EPS dikali PER wajar yang kamu pilih.", "PBV": "Nilai buku dikali PBV wajar (ROE - g) / (imbal hasil - g), dibatasi 0.3-3x."}
    for k, val in v["metode"].items():
        vs = (val / price - 1) * 100
        cards.append(card(k, rp(val), f"{fp(vs)} dari harga sekarang", "g" if val > price else "r", more(arti[k.split()[0]], 45)))
    h(grid(cards))
    names, vals = list(v["metode"]) + list(v["referensi"]), list(v["metode"].values()) + list(v["referensi"].values())
    st.plotly_chart(bar_fig(names, vals, price), config=CFG)
    ok = sum(1 for _, s, _ in v["cek"] if s)
    h(grid([card(n, ("LOLOS" if s else "TIDAK" if s is False else "n/a"), esc(det), "g" if s else "r" if s is False else "n") for n, s, det in v["cek"]]))
    h(grid([card("Cek kualitas", f"{ok} dari {len(v['cek'])} lolos", more("Murah belum tentu bagus (value trap). Pastikan laba, ROE, utang, dan arus kas sehat sebelum menganggapnya menarik.", 45), "g" if ok >= 3 else "a")]))


# ---------- Halaman: kalkulator saham rugi ----------
def pg_kalk(code, name, price, info, d):
    info = info or {}
    sh = info.get("sharesOutstanding")
    tot_rev = info.get("totalRevenue")
    revps0 = info.get("revenuePerShare") or (tot_rev / sh if tot_rev and sh else 0.0)
    kas, ocf = info.get("totalCash"), info.get("operatingCashflow")
    bvps0 = info.get("bookValue") or 0.0
    cur = (info.get("profitMargins") or 0.0) * 100
    k = lambda s: f"k_{s}_{code}"
    h(grid([card("Kalkulator saham rugi / minus", code, more("Untuk perusahaan rugi, harga wajar berbasis laba tidak ada. Kalkulator ini memakai ASUMSI: kapan perusahaan "
                                                                "kembali laba, berapa margin normalnya. Angkanya spekulatif dan sangat bergantung asumsi.", 50), "a")]))
    a1, a2, a3 = st.columns(3)
    pr = a1.number_input("Harga sekarang (Rp)", value=float(price), min_value=0.0, key=k("pr"))
    revps = a2.number_input("Omzet per saham (Rp)", value=float(revps0), min_value=0.0, key=k("rev"))
    bvps = a3.number_input("Nilai buku per saham (Rp, boleh minus)", value=float(bvps0), key=k("bv"))
    b1, b2, b3 = st.columns(3)
    kas_m = b1.number_input("Kas total (Rp miliar)", value=float((kas or 0) / 1e9), key=k("kas"))
    ocf_m = b2.number_input("Arus kas operasi setahun (Rp miliar, minus = membakar kas)", value=float((ocf or 0) / 1e9), key=k("ocf"))
    b3.number_input("Margin laba saat ini (%) - hanya informasi", value=float(cur), key=k("cur"))
    s1, s2, s3 = st.columns(3)
    gr = s1.slider("Pertumbuhan omzet per tahun (%)", 0, 30, 8, key=k("g"))
    yr = s2.slider("Tahun menuju laba normal", 1, 7, 3, key=k("y"))
    mg = s3.slider("Margin laba normal (%)", 1, 20, 5, key=k("m"))
    s4, s5, s6 = st.columns(3)
    pe = s4.slider("PER normal (x)", 5, 20, 12, key=k("pe"))
    dr = s5.slider("Tingkat diskonto (%)", 8, 30, 15, key=k("d"))
    ps = s6.slider("P/S wajar (x)", 0.1, 3.0, 0.6, 0.1, key=k("ps"))
    if revps <= 0:
        bg("bars", vals=[0, 0, 0])
        h(grid([card("Omzet per saham kosong", "", "Isi omzet per saham dari laporan keuangan (omzet setahun dibagi jumlah saham beredar).", "a")]))
        return
    r = V.kalkulator(pr, revps, mg / 100, gr / 100, yr, float(pe), dr / 100, ps, bvps)
    sk = r["skenario"]
    bg("bars", vals=[(s / pr - 1) * 100 for s in sk.values()] if pr else [0, 0, 0])
    p = r["premium"]
    h('<div class="hero a"><div class="kt">PERKIRAAN SPEKULATIF</div>'
      f'<div class="kpx">{rp(r["wajar"])}</div><div class="kdec">{("harga sekarang " + f"{abs(p):.0f}% " + ("di atas" if p > 0 else "di bawah") + " perkiraan") if p is not None else "n/a"}</div>'
      '<div class="ks">Rata-rata tertimbang skenario (25% pesimis, 50% dasar, 25% optimis). Bukan harga wajar pasti.</div></div>')
    h(grid([card("Pesimis", rp(sk["Pesimis"]), f"{fp((sk['Pesimis'] / pr - 1) * 100)} dari harga", "r", more("Margin separuh, pertumbuhan lebih rendah, PER lebih kecil.", 40)),
            card("Dasar", rp(sk["Dasar"]), f"{fp((sk['Dasar'] / pr - 1) * 100)} dari harga", "a", more("Sesuai asumsi yang kamu pilih.", 40)),
            card("Optimis", rp(sk["Optimis"]), f"{fp((sk['Optimis'] / pr - 1) * 100)} dari harga", "g", more("Margin 1,5x, pertumbuhan lebih tinggi, PER lebih besar.", 40))]))
    ref = [card("Berdasar omzet (P/S)", rp(r["ps"]), f"{fp((r['ps'] / pr - 1) * 100)} dari harga", "g" if r["ps"] > pr else "r", more("Omzet per saham dikali P/S wajar.", 40))]
    ref.append(card("Berdasar aset (50% nilai buku)", rp(r["bv"]) if r["bv"] else "n/a", "ekuitas minus: tidak berlaku" if not r["bv"] else f"{fp((r['bv'] / pr - 1) * 100)} dari harga",
                    "g" if (r["bv"] or 0) > pr else "n", more("Nilai buku dikali 0,5 karena perusahaan sedang bermasalah.", 40)))
    mb = r["margin_butuh"]
    if mb is not None:
        ref.append(card("Margin yang dibutuhkan", f"{mb * 100:.1f}%", f"agar harga sekarang dianggap wajar dalam {yr} tahun",
                        "g" if mb * 100 <= 5 else "a" if mb * 100 <= 12 else "r", more("Makin kecil makin masuk akal. Di atas 12% biasanya terlalu optimis kecuali bisnisnya memang bermargin tinggi.", 40)))
    rw = V.runway_bulan(kas_m * 1e9, ocf_m * 1e9)
    if rw is not None:
        ref.append(card("Ketahanan kas", "aman (kas tidak terbakar)" if rw == float("inf") else f"{rw:.0f} bulan",
                        "arus kas operasi positif" if rw == float("inf") else "sebelum kas habis jika tren sama",
                        "g" if rw == float("inf") or rw >= 24 else "a" if rw >= 12 else "r",
                        more("Di bawah 12 bulan: risiko tinggi menambah modal (dilusi) atau gagal bayar.", 40)))
    h(grid(ref))
    st.plotly_chart(bar_fig(list(sk) + ["P/S", "Aset"], list(sk.values()) + [r["ps"], r["bv"] or 0], pr), config=CFG)
    h(grid([card("Peringatan", "", more("Saham rugi berisiko tinggi: bisa tidak pernah kembali laba, terkena dilusi, atau delisting. Jangan jadikan kalkulator ini satu-satunya dasar keputusan.", 45), "r")]))


# ---------- Rangka halaman ----------
h(CSS)
h('<h1 class="ttl">Harga wajar</h1>')
page = st.radio("Menu", PAGES, horizontal=True, label_visibility="collapsed", key="page")
upl = st.session_state.get("upl")
universe = A.load_universe(upl.getvalue().decode("utf-8", "ignore") if upl else None)
c1, c2 = st.columns([5, 2])
if page != "Di bawah wajar":
    code = c1.selectbox("Saham", list(universe), format_func=lambda c: f"{c} - {universe[c]}", label_visibility="collapsed", key="code")
else:
    code = st.session_state.get("code")
    code = code if code in universe else next(iter(universe))
if c2.button("🔄 Refresh"):
    st.cache_data.clear()
    A._INFO.clear()
    A._BLOCK[0] = 0.0
    st.rerun()


@st.fragment(run_every=150)
def body(page, code, uni):
    jam = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%H:%M:%S")
    h(f'<div class="sub">Diperbarui {jam} WIB · otomatis tiap 2,5 menit · data Yahoo Finance (tertunda ~10 menit)</div>')
    if page == "Di bawah wajar":
        return pg_scan(uni)
    try:
        d = get_daily(code)
    except Exception as e:
        bg("line", y=[1, 2, 1.5, 2.5, 2], tone="a")
        h(grid([card("Gagal memuat harga", "", esc(e), "r")]))
        return
    price = float(d.Close.iloc[-1])
    info, err = get_info(code)
    if page == "Keystat":
        pg_keystat(code, uni[code], price, info, err)
    elif page == "Harga wajar":
        pg_wajar(code, uni[code], price, info, err, d)
    else:
        pg_kalk(code, uni[code], price, info, d)


body(page, code, universe)

with st.expander("⚙️ Daftar saham syariah sendiri (opsional)"):
    st.file_uploader("Unggah .txt/.csv berisi kode saham", type=["txt", "csv"], key="upl")
    st.caption("Daftar bawaan dari daftar_saham.py; cocokkan dengan Daftar Efek Syariah OJK terbaru.")
h(grid([card("Peringatan", "", more("Alat edukasi, bukan saran investasi. Harga wajar adalah perkiraan kasar dari data Yahoo; cek laporan keuangan resmi sebelum bertransaksi.", 60), "a")]))
