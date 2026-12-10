"""Mesin valuasi: keystat, harga wajar, dan kalkulator saham rugi. Alat edukasi, bukan saran investasi."""
import numpy as np


def _g(i, k):
    v = i.get(k)
    return None if v is None or (isinstance(v, float) and v != v) else v


def _pct(v):
    return None if v is None else v * 100


def bulk_liquid(codes, n):
    """[(kode, harga terakhir, nilai transaksi/hari)] untuk n saham paling likuid, lewat satu unduhan massal."""
    import yfinance as yf
    codes = list(codes)
    try:
        raw = yf.download([c + ".JK" for c in codes], period="2mo", interval="1d", group_by="ticker",
                          auto_adjust=False, threads=True, progress=False)
    except Exception:
        return []
    out = []
    for c in codes:
        try:
            x = raw[c + ".JK"].dropna(subset=["Close"])
            v, p = float((x.Close * x.Volume).tail(20).mean()), float(x.Close.iloc[-1])
            if v == v and p > 0:
                out.append((c, p, v))
        except Exception:
            pass
    return sorted(out, key=lambda t: -t[2])[:n]


def keystat(i, price, usd=False):
    """Angka kunci dari data Yahoo. usd=True: laporan dalam USD, angka per saham tidak dipakai."""
    eps, bv = (None, None) if usd else (_g(i, "trailingEps"), _g(i, "bookValue"))
    der, div = _g(i, "debtToEquity"), _g(i, "dividendRate")
    hi, lo, cap = _g(i, "fiftyTwoWeekHigh"), _g(i, "fiftyTwoWeekLow"), _g(i, "marketCap")
    return {
        "EPS": eps, "BVPS": bv,
        "PER": price / eps if eps and eps > 0 else None,
        "PBV": price / bv if bv and bv > 0 else None,
        "ROE %": _pct(_g(i, "returnOnEquity")), "ROA %": _pct(_g(i, "returnOnAssets")),
        "Margin laba %": _pct(_g(i, "profitMargins")), "Margin operasi %": _pct(_g(i, "operatingMargins")),
        "DER x": der / 100 if der is not None else None,
        "Current ratio": _g(i, "currentRatio"),
        "Dividen %": div / price * 100 if (div and price and not usd) else None,
        "Omzet tumbuh %": _pct(_g(i, "revenueGrowth")),
        "Market cap (Rp T)": cap / 1e12 if cap and not usd else None,
        "Posisi 52 mgg %": (price - lo) / (hi - lo) * 100 if hi and lo and hi > lo and not usd else None,
    }


def nilai(info, price, per_target=15.0, ke=0.12, g=0.04):
    """Harga wajar = median dari Graham Number, PER wajar, dan PBV wajar (rumus Gordon dari ROE)."""
    r = dict(status="ok", catatan="", metode={}, referensi={}, wajar=None, low=None, high=None, premium=None, cek=[])
    cur, fin = info.get("currency"), info.get("financialCurrency")
    usd = bool(fin and cur and fin != cur)
    r["ks"] = ks = keystat(info, price, usd)
    eps, bv = _g(info, "trailingEps"), _g(info, "bookValue")
    if usd:
        return {**r, "status": "usd", "catatan": f"Laporan keuangan dalam {fin}, nilai per saham tidak bisa dibandingkan dengan harga rupiah"}
    if eps is None and bv is None:
        return {**r, "status": "kosong", "catatan": "Laba dan nilai buku kosong di Yahoo"}
    if not eps or eps <= 0:
        return {**r, "status": "rugi", "catatan": "Laba per saham negatif atau nol (rugi)"}
    if not bv or bv <= 0:
        return {**r, "status": "rugi", "catatan": "Nilai buku (ekuitas) negatif"}
    m = {"Graham Number": (22.5 * eps * bv) ** 0.5, f"PER wajar {per_target:g}x": eps * per_target}
    roe = _g(info, "returnOnEquity")
    if roe and roe > 0:
        m["PBV wajar (dari ROE)"] = bv * max(0.3, min(3.0, (roe - g) / (ke - g)))
    r["metode"] = m
    tgt = _g(info, "targetMeanPrice")
    r["referensi"] = {"Target analis": tgt} if tgt else {}
    vals = list(m.values())
    r["wajar"], r["low"], r["high"] = float(np.median(vals)), min(vals), max(vals)
    r["premium"] = (price / r["wajar"] - 1) * 100  # minus = harga di bawah wajar (murah)
    bank = info.get("sector") == "Financial Services"
    ocf = _g(info, "operatingCashflow")
    r["cek"] = [("Laba positif", True, f"EPS {eps:,.0f}"),
                ("ROE minimal 8%", None if ks["ROE %"] is None else ks["ROE %"] >= 8,
                 "n/a" if ks["ROE %"] is None else f"{ks['ROE %']:.1f}%"),
                ("DER maksimal 2x", None if (bank or ks["DER x"] is None) else ks["DER x"] <= 2,
                 "bank: tidak dinilai" if bank else ("n/a" if ks["DER x"] is None else f"{ks['DER x']:.2f}x")),
                ("Arus kas operasi positif", None if ocf is None else ocf > 0,
                 "n/a" if ocf is None else f"Rp {ocf / 1e9:,.0f} M")]
    return r


def runway_bulan(kas, ocf):
    """Berapa bulan kas bertahan jika arus kas operasi negatif. inf = tidak membakar kas."""
    if kas is None or ocf is None:
        return None
    return float("inf") if ocf >= 0 else kas / (-ocf / 12)


def kalkulator(price, revps, margin, growth, years, per, disc, ps, bvps):
    """Harga wajar spekulatif untuk saham rugi: asumsikan laba normal di masa depan, lalu diskontokan ke hari ini.
    Semua persen berupa pecahan (0.05 = 5%)."""
    def skenario(m, gr, pe):
        return revps * (1 + gr) ** years * m * pe / (1 + disc) ** years
    sk = {"Pesimis": skenario(margin * 0.5, max(growth - 0.05, 0), max(per - 4, 5)),
          "Dasar": skenario(margin, growth, per),
          "Optimis": skenario(margin * 1.5, growth + 0.04, per + 3)}
    tertimbang = 0.25 * sk["Pesimis"] + 0.5 * sk["Dasar"] + 0.25 * sk["Optimis"]
    out = dict(skenario=sk, wajar=tertimbang, premium=(price / tertimbang - 1) * 100 if tertimbang > 0 else None,
               ps=revps * ps, bv=bvps * 0.5 if bvps and bvps > 0 else None, margin_butuh=None)
    base = revps * (1 + growth) ** years * per
    if base > 0:
        out["margin_butuh"] = price * (1 + disc) ** years / base  # margin laba agar harga sekarang dianggap wajar
    return out
