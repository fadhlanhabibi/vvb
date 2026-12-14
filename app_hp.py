"""Analisis harga. Streamlit Cloud: file utama = app_hp.py. Alat edukasi, bukan saran investasi."""
import base64
import html
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import analyzer as A
import backtest as B

st.set_page_config(page_title="Analisis harga", page_icon="📈", layout="wide", initial_sidebar_state="collapsed")

TONE = {"g": "#22c55e", "r": "#ef4444", "a": "#f59e0b", "b": "#38bdf8", "n": "#94a3b8"}
CFG = {"displayModeBar": False}
PAGES = ["Kandidat", "Backtest", "Keputusan", "Teknikal", "Chart", "Day trade", "Proyeksi", "Berita"]

CSS = """<style>
.stApp{background:#0b1020;color:#e8ecf4}
[data-testid="stHeader"]{background:transparent}
.block-container{position:relative;z-index:2;max-width:1100px;padding:1rem 1rem 3rem}
#bg{position:fixed;inset:-12%;z-index:-1;background-size:100% 100%;filter:blur(30px) saturate(1.5);opacity:.8;transform:scale(1.3);pointer-events:none}
h1.ttl{margin:0;font-size:1.8rem;font-weight:800}
.sub{opacity:.65;font-size:.78rem;margin:2px 0 8px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin:8px 0}
.card,.hero{border:1px solid rgba(255,255,255,.10);border-left:5px solid var(--c,#475569);border-radius:14px;padding:12px 14px;backdrop-filter:blur(10px);background:rgba(15,23,42,.66)}
.hero{padding:18px 20px;margin:6px 0}
.kt{font-size:.72rem;letter-spacing:.05em;text-transform:uppercase;opacity:.75}
.kv{font-size:1.3rem;font-weight:700;line-height:1.3}
.kpx{font-size:2.1rem;font-weight:800}
.kdec{font-size:1.5rem;font-weight:800;color:var(--c)}
.ks{font-size:.84rem;opacity:.88;margin-top:2px}
.kf{font-size:.84rem;opacity:.92;padding:6px 0 2px;line-height:1.45}
details summary{cursor:pointer;font-size:.84rem;opacity:.9;margin-top:4px}
details.card{margin:8px 0}
.gauge{position:relative;height:10px;border-radius:99px;margin:14px 4px 6px;background:linear-gradient(90deg,#ef4444,#f59e0b,#22c55e)}
.gauge.f{background:linear-gradient(90deg,#22c55e,#94a3b8,#ef4444)}
.mark{position:absolute;top:-5px;width:4px;height:20px;background:#fff;border-radius:2px;box-shadow:0 0 6px #000}
.chip{display:inline-block;margin:3px 4px 0 0;padding:3px 10px;border-radius:99px;font-size:.8rem;font-weight:600;border:1px solid var(--c,#475569);background:rgba(255,255,255,.07)}
.badge{display:inline-block;padding:1px 9px;border-radius:99px;font-size:.78rem;font-weight:800;color:#04130a;background:var(--c,#94a3b8)}
.news a{color:#e8ecf4;text-decoration:none;font-weight:600}
[data-testid="stWidgetLabel"] p{color:#e8ecf4}
div[role="radiogroup"]{gap:6px;flex-wrap:wrap}
div[role="radiogroup"] label{background:rgba(15,23,42,.72);border:1px solid rgba(255,255,255,.14);padding:5px 14px;border-radius:99px;margin:0}
div[role="radiogroup"] label>div:first-child{display:none}
div[role="radiogroup"] label p{color:#e8ecf4;font-size:.9rem}
div[role="radiogroup"] label:has(input:checked){background:#38bdf8;border-color:#38bdf8}
div[role="radiogroup"] label:has(input:checked) p{color:#04202e;font-weight:700}
"""
for _k, _c in TONE.items():
    CSS += (f".card.{_k},.hero.{_k}{{--c:{_c};background:linear-gradient(135deg,{_c}30,rgba(15,23,42,.7))}}"
            f".chip.{_k}{{--c:{_c};background:{_c}2e}}.badge.{_k}{{--c:{_c}}}\n")
CSS += "</style>"


# ---------- Helper tampilan ----------
def h(s):
    st.markdown(s, unsafe_allow_html=True)


def esc(x):
    return html.escape(str(x))


def rp(v):
    return f"Rp {v:,.0f}"


def fp(v):
    return f"{v:+.1f}%"


def card(title, value="", sub="", tone="n", extra=""):
    v = f'<div class="kv">{value}</div>' if value != "" else ""
    s = f'<div class="ks">{sub}</div>' if sub else ""
    return f'<div class="card {tone}"><div class="kt">{esc(title)}</div>{v}{s}{extra}</div>'


def grid(cards):
    return '<div class="grid">' + "".join(cards) + "</div>"


def more(full, n=55):
    """Teks pendek; kalau panjang ada panah untuk membuka teks lengkap."""
    full = str(full)
    if len(full) <= n:
        return f'<div class="ks">{esc(full)}</div>'
    return f'<details><summary>{esc(full[:n].rstrip())}…</summary><div class="kf">{esc(full)}</div></details>'


def chips(vals, tone="n", prefix="Rp "):
    return "".join(f'<span class="chip {tone}">{prefix}{v:,}</span>' for v in vals)


def gauge(pos, fair=False):
    pos = min(100, max(0, pos))
    cls = "gauge f" if fair else "gauge"
    return f'<div class="{cls}"><div class="mark" style="left:{pos:.0f}%"></div></div>'


def dtone(dec):
    return "g" if ("BUY" in dec or "LONG" in dec) else "r" if ("SELL" in dec or "JANGAN" in dec) else "a"


def stone(sig):
    return {"Bullish": "g", "Bearish": "r"}.get(sig, "n")


def ftone(p):
    return "g" if p <= -5 else "r" if p > 15 else "a" if p > 5 else "n"


def flabel(p):
    return ("di bawah wajar (murah)" if p <= -5 else "jauh di atas wajar (mahal)" if p > 15
            else "agak di atas wajar" if p > 5 else "sekitar harga wajar")


def hero(code, name, last, chg, dec, pct, extra=""):
    t = dtone(dec)
    col = TONE["g" if chg >= 0 else "r"]
    return (f'<div class="hero {t}"><div class="kt">{esc(code)} · {esc(name)}</div>'
            f'<div class="kpx">Rp {last:,.0f} <span style="font-size:1rem;color:{col}">{fp(chg)}</span></div>'
            f'<div class="kdec">{esc(dec)}</div><div class="ks">Skor teknikal {pct:+.0f}%</div>'
            f'{gauge((pct + 100) / 2)}{extra}</div>')


def fair_card(fv):
    if not fv.get("wajar"):
        return card("Harga wajar", "n/a", esc(fv.get("catatan") or "data tidak tersedia"), "n")
    p, t = fv["premium"], ftone(fv["premium"])
    note = (f"Metode {fv['metode']}." + (f" ⚠️ {fv['catatan']}." if fv.get("catatan") else "")
            + (f" Target analis Rp {fv['target']:,}." if fv.get("target") and fv["metode"] != "Target analis" else "")
            + " Hijau = di bawah wajar, merah = jauh di atas wajar. Perkiraan kasar dari data Yahoo.")
    arah = "di atas" if p > 0 else "di bawah"
    sub = (f'<span class="badge {t}">{fp(p)}</span> {flabel(p)}<br>'
           f'Harga sekarang {abs(p):.1f}% {arah} harga wajar')
    return card("Harga wajar", rp(fv["wajar"]), sub, t, gauge((p + 40) / 80 * 100, True) + more(note, 40))


def style(f, height):
    f.update_layout(height=height, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(15,23,42,.35)", margin=dict(l=4, r=4, t=8, b=4),
                    legend=dict(orientation="h", y=1.05), xaxis_rangeslider_visible=False, font=dict(size=11))
    f.update_xaxes(gridcolor="rgba(255,255,255,.06)")
    f.update_yaxes(gridcolor="rgba(255,255,255,.06)")
    return f


def lines(f, plan, sub=False):
    kw = dict(row=1, col=1) if sub else {}
    for v, c, t in [(plan["stop"], TONE["r"], f"SL {fp(plan['sl_pct'])}"), (plan["tp1"], TONE["g"], f"TP1 {fp(plan['tp1_pct'])}"),
                    (plan["tp2"], TONE["b"], f"TP2 {fp(plan['tp2_pct'])}")]:
        f.add_hline(y=v, line=dict(color=c, width=1, dash="dash"), annotation_text=t, annotation_position="top left",
                    annotation_font_color=c, **kw)


# ---------- Latar blur: gambar SVG dari data halaman yang sedang dibuka ----------
def bg(kind, **k):
    W, H = 1000, 600
    c = TONE[k.get("tone", "b")]
    clean = lambda v: pd.Series(np.asarray(v, float)).ffill().bfill().values

    def ys(v, lo, hi):
        return H - 110 - (np.asarray(v, float) - lo) / (hi - lo + 1e-9) * (H - 260)

    def pl(x, y, col, w=10, fill=False):
        pts = " ".join(f"{a:.0f},{b:.0f}" for a, b in zip(x, y))
        s = f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'
        return (f'<polygon points="0,{H} {pts} {W},{H}" fill="{col}" opacity=".28"/>' + s) if fill else s

    b = ""
    if kind == "line":
        v = clean(k["y"])
        b = pl(np.linspace(0, W, len(v)), ys(v, v.min(), v.max()), c, fill=True)
    elif kind == "intraday":
        v, w = clean(k["c"]), clean(k["v"])
        lo, hi = min(v.min(), w.min()), max(v.max(), w.max())
        x = np.linspace(0, W, len(v))
        b = pl(x, ys(v, lo, hi), c, fill=True) + pl(x, ys(w, lo, hi), TONE["a"], 7)
    elif kind == "candles":
        o, hh, ll, cl = [clean(k[i]) for i in ("o", "h", "l", "c")]
        lo, hi, step = ll.min(), hh.max(), W / len(o)
        for i in range(len(o)):
            col, x = (TONE["g"] if cl[i] >= o[i] else TONE["r"]), (i + .5) * step
            y1, y2 = ys(o[i], lo, hi), ys(cl[i], lo, hi)
            b += (f'<line x1="{x:.0f}" x2="{x:.0f}" y1="{ys(hh[i], lo, hi):.0f}" y2="{ys(ll[i], lo, hi):.0f}" stroke="{col}" stroke-width="7"/>'
                  f'<rect x="{x - step * .3:.0f}" y="{min(y1, y2):.0f}" width="{step * .6:.0f}" height="{max(abs(y1 - y2), 6):.0f}" fill="{col}"/>')
    elif kind == "bars":
        v = np.asarray(k["vals"], float)
        step, sc = W / len(v), (H * .36) / max(np.abs(v).max(), 1)
        for i, a in enumerate(v):
            col = TONE["g"] if a > 0 else TONE["r"] if a < 0 else TONE["n"]
            b += f'<rect x="{i * step + step * .15:.0f}" y="{H / 2 - max(a, 0) * sc:.0f}" width="{step * .7:.0f}" height="{max(abs(a) * sc, 8):.0f}" fill="{col}"/>'
    elif kind == "proj":
        hist, mid, lo_, hi_ = clean(k["hist"]), clean(k["mid"]), clean(k["lo"]), clean(k["hi"])
        lo, hi = min(hist.min(), lo_.min()), max(hist.max(), hi_.max())
        xh, xp = np.linspace(0, W * .62, len(hist)), np.linspace(W * .62, W, len(mid) + 1)
        up, dn = np.r_[hist[-1], hi_], np.r_[hist[-1], lo_]
        poly = (" ".join(f"{a:.0f},{y:.0f}" for a, y in zip(xp, ys(up, lo, hi))) + " "
                + " ".join(f"{a:.0f},{y:.0f}" for a, y in zip(xp[::-1], ys(dn[::-1], lo, hi))))
        b = (pl(xh, ys(hist, lo, hi), TONE["n"]) + f'<polygon points="{poly}" fill="{c}" opacity=".35"/>'
             + pl(xp, ys(np.r_[hist[-1], mid], lo, hi), c))
    elif kind == "bubbles":
        rs = np.random.RandomState(7)
        for s in (k.get("sent") or [0] * 7):
            col = TONE["g"] if s > 0 else TONE["r"] if s < 0 else TONE["n"]
            b += f'<circle cx="{rs.randint(80, 920)}" cy="{rs.randint(80, 520)}" r="{rs.randint(70, 150)}" fill="{col}" opacity=".6"/>'
    elif kind == "stairs":
        v = np.asarray(k["prices"], float)
        step = W / len(v)
        for i, a in enumerate(v):
            ht = 80 + a / max(v.max(), 1) * (H - 220)
            b += f'<rect x="{i * step + step * .1:.0f}" y="{H - 60 - ht:.0f}" width="{step * .8:.0f}" height="{ht:.0f}" fill="{c}" opacity=".8"/>'
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="none">'
           f'<rect width="{W}" height="{H}" fill="#0b1020"/>{b}</svg>')
    uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
    h(f'<div id="bg" style=\'background-image:url("{uri}")\'></div>')


# ---------- Data online (cache pendek; halaman refresh otomatis tiap 2,5 menit) ----------
@st.cache_data(ttl=120, show_spinner="Mengambil harga...")
def get_daily(c):
    return A.fetch_daily(c, "1y")


@st.cache_data(ttl=60, show_spinner="Mengambil data 15 menit...")
def get_intra(c):
    return A.fetch_intraday(c)


@st.cache_data(ttl=600, show_spinner="Mengambil berita...")
def get_news(c, n):
    return A.get_news(c, n)


@st.cache_data(ttl=3600)
def _info(c):
    r = A.fetch_info(c)
    if not r:
        raise RuntimeError("kosong")  # hasil kosong tidak disimpan di cache
    return r


def get_info(c):
    try:
        return _info(c)
    except Exception:
        return {}


@st.cache_data(ttl=3600)
def _fair(c, last):
    r = A.fair_value(c, last)
    if r.get("gagal"):
        raise RuntimeError(r["catatan"])  # kegagalan tidak disimpan di cache
    return r


def get_fair(c, last):
    try:
        return _fair(c, last)
    except Exception as e:
        return dict(wajar=None, catatan=str(e))


@st.cache_data(ttl=600, show_spinner=False)
def get_screen(codes, min_score, min_value):
    return A.screen(list(codes), min_score, min_value)


# ---------- Halaman ----------
def pg_kandidat(codes):
    res = st.session_state.get("sc")
    ok = res is not None and len(res[0]) > 0
    bg("stairs", prices=res[0]["Harga"].tolist() if ok else [3, 5, 8, 12, 17, 23, 30], tone="g")
    h(grid([card("Kandidat naik", "Termurah → termahal",
                 more("Hanya saham dengan skor teknikal tinggi, tren naik, RSI belum jenuh beli, proyeksi 5 hari naik, dan cukup likuid. "
                      "Jika daftar lebih dari 150 saham, hanya 150 dengan transaksi terbesar yang dianalisis. Ini filter momentum, belum teruji akurasinya, bukan jaminan naik.", 60), "g")]))
    c1, c2 = st.columns(2)
    ms = c1.slider("Skor teknikal minimum (%)", 15, 60, 25, key="ms")
    mv = c2.slider("Nilai transaksi min/hari (Rp miliar)", 0, 50, 1, key="mv")
    if st.button("🔍 Cari kandidat naik", type="primary", key="go"):
        with st.spinner("Menganalisis semua saham di daftar..."):
            st.session_state["sc"] = get_screen(tuple(codes), ms, mv * 1e9)
            st.session_state["sc_t"] = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%H:%M")
        st.rerun(scope="fragment")
    if res is None:
        h(grid([card("Belum dijalankan", "", "Tekan tombol di atas untuk mencari kandidat.", "n")]))
        return
    df, n_ok, n_err = res
    gagal = f", {n_err} gagal diambil" if n_err else ""
    h(f'<div class="sub">Dijalankan {st.session_state.get("sc_t", "")} WIB · {n_ok} saham dianalisis, {len(df)} lolos{gagal}</div>')
    if not len(df):
        h(grid([card("Tidak ada yang lolos", "", "Lebih baik tanpa sinyal daripada sinyal lemah.", "a")]))
        return
    out = []
    for r in df.to_dict("records"):
        p = r.get("Vs wajar %")
        has = p is not None and pd.notna(p)
        t = ftone(p) if has else "n"
        fair = (f'<div class="ks">Wajar {rp(r["Harga wajar"])} · <span class="badge {t}">{fp(p)}</span> '
                f'{flabel(p)}</div>') if has else '<div class="ks">Harga wajar: n/a</div>' + more(r.get("Catatan wajar") or "tidak ada data", 40)
        out.append(f'<div class="card {t}"><div class="kt">{esc(r["Kode"])} · skor {r["Skor %"]:+.0f}%</div>'
                   f'<div class="kv">Rp {r["Harga"]:,}</div><div class="ks">Zona beli {r["Zona beli"]}</div>'
                   f'<span class="chip g">TP1 {r["TP1"]}</span><span class="chip g">TP2 {r["TP2"]}</span>'
                   f'<span class="chip r">SL {r["Stop loss"]}</span>{fair}</div>')
    h(grid(out))
    h(grid([card("Cara baca", "", more("Warna kartu = posisi harga terhadap harga wajar: hijau di bawah wajar, merah jauh di atas wajar. "
                                      "Persen TP/SL dihitung dari titik tengah zona beli.", 60), "n")]))


def pg_keputusan(code, name, r):
    d, p = r["d"], r["plan"]
    last, chg = float(d.Close.iloc[-1]), (d.Close.iloc[-1] / d.Close.iloc[-2] - 1) * 100
    bg("line", y=d.Close.tail(120).values, tone=dtone(r["decision"]))
    h(hero(code, name, last, chg, r["decision"], r["pct"]))
    if r["decision"] in ("SELL", "STRONG SELL"):
        h(grid([card("Sinyal bearish", "", more("Zona BUY hanya untuk menunggu pantulan ke support, bukan sinyal beli sekarang. "
                                               "Jika sudah punya, zona SELL adalah area keluar.", 60), "a")]))
    rr = p["rr"]
    h(grid([card("Zona BUY", f"Rp {p['buy'][0]:,} – {p['buy'][1]:,}", f"acuan entry {rp(p['entry'])}", "g"),
            card("Take profit 1", rp(p["tp1"]), f"{fp(p['tp1_pct'])} dari entry", "g"),
            card("Take profit 2", rp(p["tp2"]), f"{fp(p['tp2_pct'])} dari entry", "g"),
            card("Stop loss", rp(p["stop"]), f"{fp(p['sl_pct'])} dari entry", "r"),
            card("Zona SELL", f"Rp {p['sell'][0]:,} – {p['sell'][1]:,}", "area ambil untung / keluar", "a"),
            card("Risk / Reward", f"{rr:.2f}", "ke TP1", "g" if rr >= 1.5 else "a" if rr >= 1 else "r"),
            fair_card(get_fair(code, round(last)))]))
    bull = sorted([x for x in r["rows"] if x["skor"] > 0], key=lambda x: -x["skor"])[:3]
    bear = sorted([x for x in r["rows"] if x["skor"] < 0], key=lambda x: x["skor"])[:3]
    li = lambda rows: "".join(f'<div class="ks">• {esc(x["indikator"])}: {esc(x["nilai"])}</div>' for x in rows) or '<div class="ks">tidak ada</div>'
    h(grid([card("Pendukung naik", f"{len(bull)} sinyal", "", "g", li(bull)),
            card("Pendukung turun", f"{len(bear)} sinyal", "", "r", li(bear))]))
    info = get_info(code)
    if info:
        fmt = lambda v: f"{v:,.2f}" if isinstance(v, (int, float)) else v
        body = "".join(f'<span class="chip">{esc(k)}: {esc(fmt(v))}</span>' for k, v in info.items())
        h(f'<details class="card n"><summary>Data fundamental</summary><div class="kf">{body}</div></details>')


def score_fig(rows):
    names, vals = [x["indikator"] for x in rows][::-1], [x["skor"] for x in rows][::-1]
    f = go.Figure(go.Bar(x=vals, y=names, orientation="h", text=[f"{v:+.1f}" for v in vals], textposition="outside",
                         marker_color=[TONE["g"] if v > 0 else TONE["r"] if v < 0 else TONE["n"] for v in vals]))
    f.update_yaxes(automargin=True)
    return style(f, 28 * len(rows) + 50)


def pg_teknikal(r):
    rows, lv = r["rows"], r["lv"]
    bg("bars", vals=[x["skor"] for x in rows])
    nb, nr = sum(x["skor"] > 0 for x in rows), sum(x["skor"] < 0 for x in rows)
    h(grid([card("Skor total", f"{r['pct']:+.0f}%", esc(r["decision"]), dtone(r["decision"])),
            card("Bullish", str(nb), "indikator", "g"), card("Bearish", str(nr), "indikator", "r"),
            card("Netral", str(len(rows) - nb - nr), "indikator", "n")]))
    st.plotly_chart(score_fig(rows), config=CFG)
    h(grid([card(x["indikator"], f'{x["sinyal"]} ({x["skor"]:+.1f})', esc(x["nilai"]), stone(x["sinyal"]), more(x["penjelasan"], 50))
            for x in rows]))
    h(grid([card("Support", "", "", "g", chips(lv["support"], "g")), card("Resisten", "", "", "r", chips(lv["resistance"], "r")),
            card("High / Low 60 hari", f"{lv['high']:,} / {lv['low']:,}", "", "n")]))
    fib = "".join(f'<span class="chip">{esc(k)} {v:,}</span>' for k, v in lv["fib"].items())
    pv = "".join(f'<span class="chip">{esc(k)} {v:,}</span>' for k, v in lv["pivot"].items())
    h(f'<details class="card n"><summary>Pivot & Fibonacci</summary><div class="kf">{pv}<br>{fib}</div></details>')
    h(grid([card("Cara baca skor", "", more(">=35% STRONG BUY, >=15% BUY, -15..15% HOLD, <=-15% SELL, <=-35% STRONG SELL. "
                                           "Skor = jumlah skor indikator dibagi skor maksimum.", 50), "n")]))


def price_fig(d, plan, n=110):
    d = d.tail(n)
    f = make_subplots(rows=4, cols=1, shared_xaxes=True, row_heights=[.52, .12, .16, .2], vertical_spacing=.02)
    f.add_trace(go.Candlestick(x=d.index, open=d.Open, high=d.High, low=d.Low, close=d.Close, name="Harga",
                               increasing_line_color=TONE["g"], decreasing_line_color=TONE["r"]), 1, 1)
    for col, clr in [("SMA20", TONE["a"]), ("SMA50", TONE["b"])]:
        f.add_trace(go.Scatter(x=d.index, y=d[col], name=col, line=dict(width=1.4, color=clr)), 1, 1)
    f.add_trace(go.Scatter(x=d.index, y=d.BBu, line=dict(width=0), showlegend=False, hoverinfo="skip"), 1, 1)
    f.add_trace(go.Scatter(x=d.index, y=d.BBl, fill="tonexty", fillcolor="rgba(148,163,184,.12)", line=dict(width=0), name="Bollinger"), 1, 1)
    f.add_shape(type="rect", x0=d.index[-35], x1=d.index[-1], y0=plan["buy"][0], y1=plan["buy"][1],
                fillcolor="rgba(34,197,94,.25)", line_width=0, row=1, col=1)
    lines(f, plan, sub=True)
    f.add_trace(go.Bar(x=d.index, y=d.Volume, name="Volume", marker_color=[TONE["g"] if c >= o else TONE["r"] for c, o in zip(d.Close, d.Open)]), 2, 1)
    f.add_trace(go.Scatter(x=d.index, y=d.RSI, name="RSI", line=dict(color=TONE["b"], width=1.5)), 3, 1)
    f.add_hrect(y0=30, y1=70, fillcolor="rgba(148,163,184,.10)", line_width=0, row=3, col=1)
    f.add_trace(go.Bar(x=d.index, y=d.MACDh, name="MACD hist", marker_color=[TONE["g"] if v >= 0 else TONE["r"] for v in d.MACDh]), 4, 1)
    f.add_trace(go.Scatter(x=d.index, y=d.MACD, name="MACD", line=dict(color=TONE["a"], width=1.2)), 4, 1)
    f.add_trace(go.Scatter(x=d.index, y=d.MACDs, name="Signal", line=dict(color=TONE["n"], width=1.2)), 4, 1)
    f.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    return style(f, 700)


def pg_chart(r):
    d, lv, p = r["d"], r["lv"], r["plan"]
    t = d.tail(45)
    bg("candles", o=t.Open.values, h=t.High.values, l=t.Low.values, c=t.Close.values)
    h(grid([card("Support terdekat", rp(lv["support"][0]), "", "g"), card("Resisten terdekat", rp(lv["resistance"][0]), "", "r"),
            card("Volatilitas harian (ATR)", rp(d.ATR.iloc[-1]), "rata-rata gerak per hari", "n")]))
    st.plotly_chart(price_fig(d, p), config=CFG)
    h(grid([card("Cara baca chart", "", more("Kotak hijau = zona BUY. Garis putus-putus: merah stop loss, hijau TP1, biru TP2. "
                                            "Area abu = Bollinger Band. Panel bawah: volume, RSI, MACD.", 50), "n")]))


def day_fig(x, n=60):
    i, p = x["intra"].tail(n), x["plan"]
    lab = list(i.index.strftime("%d %H:%M"))
    f = go.Figure(go.Candlestick(x=lab, open=i.Open, high=i.High, low=i.Low, close=i.Close, name="15m",
                                 increasing_line_color=TONE["g"], decreasing_line_color=TONE["r"]))
    for col, clr in [("VWAP", "#c084fc"), ("EMA9", TONE["a"]), ("EMA21", TONE["b"])]:
        f.add_trace(go.Scatter(x=lab, y=i[col], name=col, line=dict(width=1.4, color=clr)))
    f.add_hrect(y0=p["entry"][0], y1=p["entry"][1], fillcolor="rgba(34,197,94,.25)", line_width=0)
    lines(f, p)
    f.update_xaxes(type="category", nticks=8)
    return style(f, 470)


def pg_day(code, name, d):
    try:
        x = A.day_trade(get_intra(code), d)
    except Exception as e:
        bg("line", y=d.Close.tail(60).values, tone="a")
        h(grid([card("Day trade belum tersedia", "", esc(e), "a")]))
        return
    p, i = x["plan"], x["intra"]
    t0 = i[i.Tgl == x["today"]].Open.iloc[0]
    bg("intraday", c=i.Close.tail(60).values, v=i.VWAP.tail(60).values, tone=dtone(x["decision"]))
    h(hero(code, name, x["last"], (x["last"] / t0 - 1) * 100, x["decision"], x["pct"],
           '<div class="ks">Perubahan dihitung dari harga buka hari ini.</div>'))
    atas = x["last"] > x["vwap"]
    h(grid([card("Zona entry", f"Rp {p['entry'][0]:,} – {p['entry'][1]:,}", "pullback ke VWAP/EMA21", "g"),
            card("Take profit 1", rp(p["tp1"]), f"{fp(p['tp1_pct'])} dari entry", "g"),
            card("Take profit 2", rp(p["tp2"]), f"{fp(p['tp2_pct'])} dari entry", "g"),
            card("Stop loss", rp(p["stop"]), f"{fp(p['sl_pct'])} dari entry", "r"),
            card("VWAP", rp(x["vwap"]), "harga di atas VWAP = pembeli dominan" if atas else "harga di bawah VWAP = penjual dominan",
                 "g" if atas else "r"),
            card("Opening range 30 mnt", f"{x['orange'][0]:,} – {x['orange'][1]:,}", "", "n")]))
    st.plotly_chart(day_fig(x), config=CFG)
    h(grid([card(y["indikator"], f'{y["sinyal"]} ({y["skor"]:+.1f})', esc(y["nilai"]), stone(y["sinyal"]), more(y["penjelasan"], 50))
            for y in x["rows"]]))
    pv = "".join(f'<span class="chip">{esc(k)} {v:,}</span>' for k, v in x["pivots"].items())
    h(f'<details class="card n"><summary>Pivot hari sebelumnya</summary><div class="kf">{pv}</div></details>')
    h(grid([card("Catatan", "", more("Data intraday gratis tertunda ~10 menit. Untuk eksekusi cepat pakai harga real-time di aplikasi sekuritas.", 50), "n")]))


def pg_proyeksi(r):
    d, pr = r["d"], r["proj"]
    last = float(d.Close.iloc[-1])
    up = pr["Proyeksi"].iloc[-1] > last
    bg("proj", hist=d.Close.tail(40).values, mid=pr["Proyeksi"].values, lo=pr["Batas bawah"].values, hi=pr["Batas atas"].values,
       tone="g" if up else "r")
    h(grid([card("Arah proyeksi 5 hari", fp((pr["Proyeksi"].iloc[-1] / last - 1) * 100), "naik" if up else "turun", "g" if up else "r"),
            card("Rentang hari ke-5", f"Rp {pr['Batas bawah'].iloc[-1]:,} – {pr['Batas atas'].iloc[-1]:,}", "perkiraan kasar", "n")]))
    hist = d.Close.tail(30)
    f = go.Figure(go.Scatter(x=list(range(-len(hist) + 1, 1)), y=hist.values, name="Harga", line=dict(color=TONE["n"], width=2)))
    xs = list(pr["Hari ke"])
    f.add_trace(go.Scatter(x=xs, y=pr["Batas atas"], line=dict(width=0), showlegend=False, hoverinfo="skip"))
    f.add_trace(go.Scatter(x=xs, y=pr["Batas bawah"], fill="tonexty", fillcolor="rgba(56,189,248,.2)", line=dict(width=0), name="Rentang"))
    f.add_trace(go.Scatter(x=[0] + xs, y=[last] + list(pr["Proyeksi"]), name="Proyeksi", line=dict(color=TONE["g" if up else "r"], width=2.5)))
    f.update_layout(xaxis_title="Hari (0 = terakhir)")
    st.plotly_chart(style(f, 340), config=CFG)
    h(grid([card(row["Tanggal"].strftime("%a %d %b"), rp(row["Proyeksi"]),
                 f"{row['Batas bawah']:,} – {row['Batas atas']:,} · {fp((row['Proyeksi'] / last - 1) * 100)}",
                 "g" if row["Proyeksi"] >= last else "r") for _, row in pr.iterrows()]))
    h(grid([card("Cara hitung", "", more("Tren regresi linear 20 hari (diredam) + bobot skor teknikal; rentang = ±0.8 x ATR x akar(hari). "
                                        "Estimasi kasar, tidak memperhitungkan libur bursa, berita, atau auto reject.", 50), "n")]))


def pg_berita(code, name):
    try:
        news = get_news(code, name)
    except Exception as e:
        bg("bubbles")
        h(grid([card("Berita gagal dimuat", "", esc(e), "a")]))
        return
    bg("bubbles", sent=[n["sentimen"] for n in news])
    tot = sum(n["sentimen"] for n in news)
    t = "g" if tot > 0 else "r" if tot < 0 else "n"
    h(grid([card("Sentimen judul berita", "positif" if tot > 0 else "negatif" if tot < 0 else "netral", f"skor {tot:+d} dari {len(news)} berita", t,
                 more("Hanya membaca kata kunci pada judul, tidak memahami isi. Baca beritanya sebelum mengambil keputusan.", 40))]))
    out = []
    for n in news:
        tt = {1: "g", -1: "r", 0: "n"}[n["sentimen"]]
        link = n["link"] if str(n["link"]).startswith("https://") else ""
        title = f'<a href="{esc(link)}" target="_blank" rel="noopener">{esc(n["judul"])}</a>' if link else esc(n["judul"])
        out.append(f'<div class="card {tt} news"><div class="kt">{esc(n["sumber"])} · {esc(n["tanggal"])}</div><div class="ks">{title}</div></div>')
    h('<div class="grid" style="grid-template-columns:1fr">' + "".join(out) + "</div>")


def pg_backtest(codes):
    res = st.session_state.get("bt")
    ok = bool(res and res.get("trades"))
    bg("bars", vals=[t["ret"] for t in res["trades"][:60]] if ok else [1, -1, 1, 1, -1, 1, 1])
    h(grid([card("Backtest", "Uji aturan Kandidat naik",
                 more("Aturan dijalankan hari demi hari pada data lalu tanpa melihat masa depan. Masuk di harga buka hari berikutnya (atau antri di zona beli), "
                      "keluar di TP1, stop loss, atau batas hari. Biaya beli 0,15% dan jual 0,25% sudah dihitung.", 60), "b")]))
    c1, c2, c3 = st.columns(3)
    bln = c1.slider("Periode (bulan)", 1, 6, 3, key="bbl")
    hold = c2.slider("Maks. hari menahan", 3, 10, 5, key="bhd")
    n = c3.slider("Jumlah saham diuji", 20, 150, 60, 10, key="bn")
    c4, c5 = st.columns(2)
    ms = c4.slider("Skor teknikal minimum (%)", 15, 60, 25, key="bms")
    mode = c5.radio("Cara masuk", ["Beli di buka besok", "Antri di zona beli"], key="bmode")
    if st.button("▶️ Jalankan backtest", type="primary", key="bgo"):
        bar = st.progress(0.0, text="Mengambil data historis...")
        data = B.bulk_history(A.top_liquid(list(codes), n))
        if not data:
            st.session_state["bt"] = dict(err="Gagal mengambil data historis dari Yahoo. Coba lagi beberapa menit lagi.")
        else:
            st.session_state["bt"] = B.jalankan(data, bln, hold, ms, 1e9, "limit" if "Antri" in mode else "open",
                                                cb=lambda q, t, c: bar.progress(q / t, text=f"Menganalisis {c} ({q}/{t})"))
        bar.empty()
        st.rerun(scope="fragment")
    if res is None:
        h(grid([card("Belum dijalankan", "", "Tekan tombol di atas. Prosesnya sekitar 1-2 menit.", "n")]))
        return
    if res.get("err"):
        h(grid([card("Gagal", "", esc(res["err"]), "r")]))
        return
    r, b = res["ringkas"], res["base"]
    h(f'<div class="sub">Sinyal {res["mulai"]} s/d {res["akhir"]} · {res["n_stok"]} saham · maks. {res["hold"]} hari · '
      f'{res["sinyal"]} sinyal, {r.get("n", 0)} transaksi selesai, {res["tak_terisi"]} tidak terisi</div>')
    if not r.get("n"):
        h(grid([card("Tidak ada transaksi", "", "Tidak ada sinyal pada periode ini. Coba periode lebih panjang atau skor minimum lebih rendah.", "a")]))
        return
    lo, hi = r["ci"]
    unggul = r["avg"] > 0 and b.get("n") and lo > b["winrate"]
    t = "a" if r["n"] < 30 else "g" if unggul else "r" if r["avg"] < 0 else "a"
    kata = ("Sampel terlalu kecil (kurang dari 30 transaksi), belum bisa disimpulkan" if r["n"] < 30 else
            "Ada indikasi lebih baik dari masuk acak, tetapi belum bukti" if unggul else
            "Rata-rata rugi setelah biaya" if r["avg"] < 0 else "Belum terbukti lebih baik dari masuk acak")
    h(f'<div class="hero {t}"><div class="kt">Win rate ({r["n"]} transaksi)</div><div class="kpx">{r["winrate"]:.0f}%</div>'
      f'<div class="kdec">{kata}</div><div class="ks">Rentang kepercayaan 95%: {lo:.0f}% - {hi:.0f}% · rata-rata per transaksi {fp(r["avg"])} setelah biaya</div></div>')
    pf = "tak terhingga" if r["pf"] == float("inf") else f"{r['pf']:.2f}"
    cards = [card("Rata-rata untung / rugi", f"{fp(r['avg_win'])} / {fp(r['avg_loss'])}", f"median {fp(r['med'])}", "g" if r["avg"] > 0 else "r"),
             card("Profit factor", pf, "total untung dibagi total rugi", "g" if r["pf"] > 1.3 else "a" if r["pf"] > 1 else "r"),
             card("Cara keluar", f"TP {r['tp']:.0f}% · SL {r['sl']:.0f}%", f"habis waktu {r['waktu']:.0f}%", "n"),
             card("Target rata-rata", f"TP +{np.mean([x['tp_pct'] for x in res['trades']]):.1f}% / SL {np.mean([x['sl_pct'] for x in res['trades']]):.1f}%",
                  "win rate harus dibaca bersama ukuran TP dan SL", "n")]
    if b.get("n"):
        cards.append(card("Pembanding: masuk acak", f"win {b['winrate']:.0f}% · rata-rata {fp(b['avg'])}", f"{b['n']} simulasi dengan TP/SL yang sama", "n"))
    h(grid(cards))
    tr = res["trades"]
    f = go.Figure(go.Scatter(x=list(range(1, len(tr) + 1)), y=np.cumsum([x["ret"] for x in tr]), line=dict(color=TONE["b"], width=2.5), fill="tozeroy",
                             fillcolor="rgba(56,189,248,.15)"))
    f.update_layout(xaxis_title="Transaksi ke-", yaxis_title="Jumlah persen kumulatif")
    st.plotly_chart(style(f, 300), config=CFG)
    baris = "".join(f'<tr><td>{esc(x["kode"])}</td><td>{x["tgl"]}</td><td>{x["entry"]:,.0f}</td><td>{x["keluar"]:,.0f}</td><td>{esc(x["alasan"])}</td>'
                    f'<td style="color:{TONE["g" if x["ret"] > 0 else "r"]}">{fp(x["ret"])}</td></tr>' for x in tr[-25:][::-1])
    h('<details class="card n"><summary>25 transaksi terakhir</summary><div class="kf" style="overflow-x:auto"><table style="width:100%;font-size:.8rem">'
      f'<tr><th>Kode</th><th>Sinyal</th><th>Masuk</th><th>Keluar</th><th>Cara</th><th>Hasil</th></tr>{baris}</table></div></details>')
    h(grid([card("Batasan penting", "", more("1) Daftar saham = daftar syariah sekarang (bias survivor). 2) Periode pendek, hasil sangat bergantung kondisi pasar. "
                                             "3) Harga bisa tidak terisi persis seperti simulasi, dan TP/SL sehari dianggap kena SL dulu. "
                                             "4) Tidak menguji harga wajar karena Yahoo tidak menyimpan data fundamental historis.", 60), "a")]))


# ---------- Rangka halaman ----------
h(CSS)
h('<h1 class="ttl">Analisis harga</h1>')
page = st.radio("Menu", PAGES, horizontal=True, label_visibility="collapsed", key="page")
upl = st.session_state.get("upl")
universe = A.load_universe(upl.getvalue().decode("utf-8", "ignore") if upl else None)
c1, c2 = st.columns([5, 2])
if page not in ("Kandidat", "Backtest"):
    code = c1.selectbox("Saham", list(universe), format_func=lambda c: f"{c} - {universe[c]}", label_visibility="collapsed", key="code")
else:
    code = st.session_state.get("code")
    code = code if code in universe else next(iter(universe))
if c2.button("🔄 Refresh"):
    st.cache_data.clear()
    st.rerun()


@st.fragment(run_every=150)
def body(page, code, label, codes):
    jam = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%H:%M:%S")
    h(f'<div class="sub">Diperbarui {jam} WIB · otomatis tiap 2,5 menit · data Yahoo Finance (tertunda ~10 menit)</div>')
    if page == "Kandidat":
        return pg_kandidat(codes)
    if page == "Backtest":
        return pg_backtest(codes)
    if page == "Berita":
        return pg_berita(code, label)
    try:
        d = get_daily(code)
        r = A.analyze(d)
    except Exception as e:
        bg("line", y=[1, 2, 1.5, 2.5, 2], tone="a")
        h(grid([card("Gagal memuat data", "", esc(e), "r")]))
        return
    if page == "Keputusan":
        pg_keputusan(code, label, r)
    elif page == "Teknikal":
        pg_teknikal(r)
    elif page == "Chart":
        pg_chart(r)
    elif page == "Day trade":
        pg_day(code, label, r["d"])
    elif page == "Proyeksi":
        pg_proyeksi(r)


body(page, code, universe[code], tuple(universe))

with st.expander("⚙️ Daftar saham syariah sendiri (opsional)"):
    st.file_uploader("Unggah .txt/.csv berisi kode saham", type=["txt", "csv"], key="upl")
    st.caption("Daftar bawaan hanya contoh; cocokkan dengan Daftar Efek Syariah OJK terbaru.")
h(grid([card("Peringatan", "", more("Alat edukasi, bukan saran investasi. Indikator teknikal tidak menjamin hasil; gunakan stop loss dan atur ukuran posisi sesuai risiko.", 60), "a")]))
