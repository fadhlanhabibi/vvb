"""Komponen tampilan bersama (blok berwarna, latar blur). Dipakai app_wajar.py."""
import base64
import html

import numpy as np
import pandas as pd
import streamlit as st

TONE = {"g": "#22c55e", "r": "#ef4444", "a": "#f59e0b", "b": "#38bdf8", "n": "#94a3b8"}
CFG = {"displayModeBar": False}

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
