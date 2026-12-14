"""Backtest aturan 'Kandidat naik' pada data harian historis. Alat edukasi, bukan saran investasi.
Tanpa melihat masa depan: sinyal di hari t hanya memakai data sampai penutupan t, masuk di hari t+1."""
import math

import numpy as np
import pandas as pd

import analyzer as A


def bulk_history(codes, period="1y"):
    """{kode: DataFrame OHLCV harian} lewat satu unduhan massal."""
    import yfinance as yf
    try:
        raw = yf.download([c + ".JK" for c in codes], period=period, interval="1d", group_by="ticker",
                          auto_adjust=False, threads=True, progress=False)
    except Exception:
        return {}
    out = {}
    for c in codes:
        try:
            x = raw[c + ".JK"][["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
            x = x[x.Volume > 0]
            if x.index.tz is not None:
                x.index = x.index.tz_localize(None)
            if len(x) >= 120:
                out[c] = x
        except Exception:
            pass
    return out


def wilson(w, n, z=1.96):
    """Rentang kepercayaan 95% untuk win rate."""
    if n == 0:
        return 0.0, 0.0
    p, d = w / n, 1 + z * z / n
    c, m = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d, (c + m) / d


def _sinyal(d, i, min_score):
    """Aturan Kandidat naik pada hari i (data sampai i saja). Mengembalikan (skor, rencana) atau None."""
    x = d.iloc[i]
    if not (x.EMA9 > x.EMA21 and x.Close > x.SMA20 and x.MACDh > 0 and 45 <= x.RSI < 70):
        return None  # pra-saring cepat; syarat yang sama dengan is_strong_up
    s = d.iloc[:i + 1]
    rows = A.signals(s)
    pct = 100 * sum(r["skor"] for r in rows) / sum(r["maks"] for r in rows)
    r = dict(d=s, pct=pct, proj=A.project(s, pct))
    if not A.is_strong_up(r, min_score):
        return None
    return pct, A.trade_plan(s, A.levels(s), A._decision(pct))


def _trade(O, H, L, C, i, tp_pct, sl_pct, zona_atas, hold, mode, bf, sf):
    """Simulasi satu transaksi. Masuk hari i+1; keluar di TP, SL, atau penutupan hari ke-`hold`.
    Jika TP dan SL tersentuh di hari yang sama, dianggap SL lebih dulu (konservatif)."""
    j = i + 1
    if j + hold > len(C):
        return None  # belum cukup hari untuk menyelesaikan transaksi
    if mode == "limit":
        if L[j] > zona_atas:
            return "tak_terisi"
        entry = min(O[j], zona_atas)
    else:
        entry = O[j]
    tp = max(A.rnd(entry * (1 + tp_pct / 100)), entry + A.tick(entry))
    sl = min(A.rnd(entry * (1 - abs(sl_pct) / 100)), entry - A.tick(entry))
    keluar, alasan, k = None, "waktu", j + hold - 1
    for q in range(j, j + hold):
        if L[q] <= sl:
            keluar, alasan, k = min(O[q], sl), "SL", q
            break
        if H[q] >= tp:
            keluar, alasan, k = max(O[q], tp), "TP", q
            break
    if keluar is None:
        keluar = C[j + hold - 1]
    ret = keluar * (1 - sf) / (entry * (1 + bf)) - 1
    return dict(entry=float(entry), keluar=float(keluar), alasan=alasan, hari=k - j + 1, ret=float(ret * 100),
                tp=float(tp), sl=float(sl))


def ringkas(tr):
    n = len(tr)
    if not n:
        return dict(n=0)
    ret = np.array([t["ret"] for t in tr])
    win = ret > 0
    lo, hi = wilson(int(win.sum()), n)
    gp, gl = ret[win].sum(), -ret[~win].sum()
    al = [t["alasan"] for t in tr]
    return dict(n=n, winrate=win.mean() * 100, ci=(lo * 100, hi * 100), avg=float(ret.mean()), med=float(np.median(ret)),
                avg_win=float(ret[win].mean()) if win.any() else 0.0, avg_loss=float(ret[~win].mean()) if (~win).any() else 0.0,
                pf=float(gp / gl) if gl > 0 else float("inf"), tp=al.count("TP") / n * 100, sl=al.count("SL") / n * 100,
                waktu=al.count("waktu") / n * 100)


def jalankan(data, bulan=3, hold=5, min_score=25, min_value=1e9, mode="open", bf=0.0015, sf=0.0025, cb=None):
    """Backtest semua saham di `data` selama `bulan` bulan terakhir. Satu posisi per saham pada satu waktu."""
    prep = {c: A.add_indicators(df) for c, df in data.items()}
    end = max(d.index[-1] for d in prep.values())
    start = end - pd.DateOffset(months=bulan)
    trades, elig, arr, tak, sinyal_n = [], [], {}, 0, 0
    for q, (c, d) in enumerate(prep.items(), 1):
        if cb:
            cb(q, len(prep), c)
        O, H, L, C = (d[k].values for k in ("Open", "High", "Low", "Close"))
        arr[c] = (O, H, L, C)
        nilai = (d.Close * d.Volume).rolling(20).mean().values
        busy = -1
        for i in range(70, len(d) - hold):
            if d.index[i] < start or not nilai[i] >= min_value:
                continue
            elig.append((c, i))
            if i <= busy:
                continue
            sg = _sinyal(d, i, min_score)
            if sg is None:
                continue
            sinyal_n += 1
            pct, p = sg
            t = _trade(O, H, L, C, i, p["tp1_pct"], p["sl_pct"], p["buy"][1], hold, mode, bf, sf)
            if t == "tak_terisi":
                tak += 1
            elif t:
                busy = i + t["hari"]
                trades.append(dict(kode=c, tgl=d.index[i].date(), skor=float(pct), tp_pct=float(p["tp1_pct"]),
                                   sl_pct=float(p["sl_pct"]), **t))
    base = []
    if trades:  # pembanding: masuk acak dengan TP/SL rata-rata yang sama
        tpm, slm = np.mean([t["tp_pct"] for t in trades]), np.mean([t["sl_pct"] for t in trades])
        for c, i in elig:
            O, H, L, C = arr[c]
            t = _trade(O, H, L, C, i, tpm, slm, 0, hold, "open", bf, sf)
            if isinstance(t, dict):
                base.append(t)
    return dict(trades=trades, ringkas=ringkas(trades), base=ringkas(base), tak_terisi=tak, sinyal=sinyal_n,
                n_stok=len(prep), mulai=start.date(), akhir=end.date(), hold=hold, mode=mode, bulan=bulan)
