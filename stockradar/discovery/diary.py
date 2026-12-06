"""Raketový deník (zadání uživatele 2026-10-13, propady a jednodenní skoky od v0.17.0 — zadání 2026-10-23):
velké pohyby akcií za 1 / 5 / 10 / 21 obchodních dní → příčina (SEC, titulky, ruční ověření) → co následovalo.

Data: týdenní ceny z Yahoo (cache objevování) + denní snímek Nasdaq screeneru (1 dotaz denně, všechny americké akcie:
poslední závěr, změna, objem). Z „poslední cena − změna“ je i předchozí závěr → kontrola návaznosti: když nesedí na cenu
z Yahoo o víc než 25 %, jde skoro jistě o split nebo chybu dat (poučení CHYBA-DAT-REVERSE-SPLIT) a firma se přeskočí.

Raketa: ≥ +25 % za 1, ≥ +30 % za 5, ≥ +40 % za 10 nebo ≥ +50 % za 21 obchodních dní. Propad: zrcadlově v logaritmech
(−20 % / −23 % / −29 % / −33 %, stejně jako zrcadlové propady v objevování). Likvidní (medián obratu 20 dní ≥ 1 mil. USD)
a cena ≥ 1 USD (u propadu cena na začátku okna). Epizoda = jedna firma a jeden směr v okně 21 kalendářních dní
(týdenní a měsíční raketa téže firmy je jeden příběh; raketa a pak propad jsou dva).
Příčina: AUTO z titulků Google News (neověřeno) → ruční ověření z primárního zdroje (8-K, tisková zpráva, FDA, SEC)
v tabulce `rocket_causes`. Příčina je známá až po pohybu, proto sama nic nepředpovídá — slouží ke studiu předzvěstí
a toho, co následuje po raketě (hypotéza H-R1, docs/agent_vyzkum/README.md).
"""

import json
import math
import re
import statistics
from datetime import date, datetime, timedelta, timezone

from stockradar.discovery import cache as dcache
from stockradar.discovery import news
from stockradar.timeutil import to_iso, utcnow

UP = {"1d": (1, 0.25), "5d": (5, 0.30), "10d": (10, 0.40), "21d": (21, 0.50)}
DOWN = {k: (n, 1 / (1 + th) - 1) for k, (n, th) in UP.items()}      # −20 % / −23 % / −29 % / −33 %
WINDOWS = {1: UP, -1: DOWN}
MIN_TURNOVER, MIN_PRICE = 1_000_000, 1.0
MAX_GAP = 0.25                 # nesoulad předchozího závěru se snímkem → split / chyba dat
EPISODE_DAYS = 21
CODES = {c[0] for c in news.CAUSES} | {"JINE", "CHYBA_DAT"}
SNAP_SCHEMA = """
CREATE TABLE IF NOT EXISTS nasdaq_snap (
    day         TEXT NOT NULL,
    symbol      TEXT NOT NULL,
    close       REAL NOT NULL,
    prev_close  REAL,
    volume      REAL,
    mcap        REAL,
    name        TEXT,
    fetched_at  TEXT NOT NULL,
    PRIMARY KEY (day, symbol)
);
"""
try:
    from zoneinfo import ZoneInfo
    _NY = ZoneInfo("America/New_York")
except Exception:          # bez tzdata: letní čas USA jako výchozí odhad
    _NY = timezone(timedelta(hours=-4))


def session_day(now: datetime) -> date | None:
    """Poslední UKONČENÝ obchodní den v New Yorku; None během obchodování (snímek by měl cenu uprostřed dne)."""
    ny = now.astimezone(_NY)
    t = ny.hour * 60 + ny.minute
    if ny.weekday() < 5 and 9 * 60 + 30 <= t < 16 * 60 + 15:
        return None
    d = ny.date() if ny.weekday() < 5 and t >= 16 * 60 + 15 else ny.date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _num(s) -> float | None:
    try:
        return float(str(s).replace("$", "").replace(",", "").replace("%", ""))
    except (TypeError, ValueError):
        return None


def parse_snapshot(rows: list[dict]) -> list[tuple]:
    """Řádky screeneru → (symbol, close, prev_close, volume, mcap, name); bez ceny se přeskočí."""
    out = []
    for r in rows:
        sym = (r.get("symbol") or "").strip()
        close = _num(r.get("lastsale"))
        if not sym or "^" in sym or not close or close <= 0:
            continue
        chg = _num(r.get("netchange"))
        prev = close - chg if chg is not None and close - chg > 0 else None
        out.append((sym.replace("/", "-"), close, prev, _num(r.get("volume")), _num(r.get("marketCap")), r.get("name")))
    return out


def reference_closes(main_conn, *, days: int = 20) -> dict[str, dict[str, float]]:
    """Denní závěry amerických akcií ze sledovaných firem (price_bars, Yahoo s datem) — podle nich se pozná, ze kterého
    dne snímek screeneru opravdu je."""
    since = (utcnow().date() - timedelta(days=days)).isoformat()
    out: dict[str, dict[str, float]] = {}
    for sym, day, close in main_conn.execute("SELECT symbol, date, close FROM price_bars WHERE date >= ? AND close > 0", (since,)):
        if "." not in sym and "=" not in sym and not sym.startswith("^"):
            out.setdefault(sym, {})[day] = close
    return out


def data_day(rows, reference: dict[str, dict[str, float]], *, tol: float = 0.0015) -> tuple[str | None, int, int]:
    """Ze kterého obchodního dne ceny snímku jsou: závěr firmy se porovná se závěry z Yahoo; vyhraje den, na který sedí
    nejvíc firem. Vrací (den, shod, porovnaných firem)."""
    from collections import Counter
    votes, compared = Counter(), 0
    for r in rows:
        ref = reference.get(r[0])
        if not ref:
            continue
        compared += 1
        for day, c in ref.items():
            if abs(r[1] / c - 1) < tol:
                votes[day] += 1
    if not votes:
        return None, 0, compared
    day, n = votes.most_common(1)[0]
    return day, n, compared


SNAP_LAG_WARN, SNAP_LAG_ERROR = 2, 5   # obchodní dny bez platného snímku: varování / chyba (deník snese mezeru 7 dní)


def snapshot_lag(main_conn, cache_conn, *, benchmark: str = "SPY") -> dict:
    """Kolik obchodních dní (podle SPY v hlavní DB) po posledním uloženém snímku Nasdaq chybí platný snímek. 5.–6. 11.
    2026 vracelo API screeneru ceny zamrzlé z průběhu 5. 11.; kontrola je správně odmítla, ale v přehledu zdrojů ani
    v diag to vidět nebylo (v0.17.13)."""
    cache_conn.executescript(SNAP_SCHEMA)
    last = cache_conn.execute("SELECT MAX(day) FROM nasdaq_snap").fetchone()[0]
    days = [r[0] for r in main_conn.execute("SELECT date FROM price_bars WHERE symbol = ? ORDER BY date", (benchmark,))]
    missing = None if not days else sum(1 for d in days if last is None or d > last)
    stav = ("ROZPRACOVÁNO" if missing is None else "CHYBA" if missing >= SNAP_LAG_ERROR
            else "VAROVÁNÍ" if missing >= SNAP_LAG_WARN else "OK")
    return {"posledni": last, "obchodni_den": days[-1] if days else None, "chybi": missing, "stav": stav}


def _trusted(day, n, compared) -> bool:
    return day is not None and n >= 3 and n >= 0.6 * compared


def repair_snapshots(cache_conn, reference: dict, *, log=print) -> list[str]:
    """Snímky s cenami jiného dne, než nesou (screener vydá závěr dne D až ráno D+1 — večerní běh tak dřív zapsal
    ceny z D−1 pod D, 2026-10-23): přejmenovat na skutečný den, nebo smazat, když ten už je. Cache, ne historie."""
    cache_conn.executescript(SNAP_SCHEMA)
    fixes = []
    for (label,) in cache_conn.execute("SELECT DISTINCT day FROM nasdaq_snap ORDER BY day DESC LIMIT 15").fetchall():
        rows = [tuple(r) for r in cache_conn.execute("SELECT symbol, close FROM nasdaq_snap WHERE day = ?", (label,))]
        day, n, comp = data_day(rows, reference)
        if not _trusted(day, n, comp) or day == label:
            continue
        with cache_conn:
            if cache_conn.execute("SELECT 1 FROM nasdaq_snap WHERE day = ? LIMIT 1", (day,)).fetchone():
                cache_conn.execute("DELETE FROM nasdaq_snap WHERE day = ?", (label,))
                fixes.append(f"{label}: ceny jsou z {day}, který už je → smazáno")
            else:
                cache_conn.execute("UPDATE nasdaq_snap SET day = ? WHERE day = ?", (day, label))
                fixes.append(f"{label}: ceny jsou z {day} → přejmenováno")
    for f in fixes:
        log(f"Snímek {f}")
    return fixes


def take_snapshot(cache_conn, *, now: datetime | None = None, fetch=None, reference: dict | None = None, log=print) -> dict:
    """Uloží denní snímek (jen mimo obchodní hodiny) pod dnem, ze kterého ceny opravdu jsou: podle `reference` (závěry
    z Yahoo), jinak podle hodin. Stejné ceny jako minulý snímek = svátek / zastaralá data → neukládá se."""
    cache_conn.executescript(SNAP_SCHEMA)
    now = now or utcnow()
    day = session_day(now)
    if day is None:
        return {"stav": "PŘESKOČENO", "duvod": "trh v New Yorku právě obchoduje — snímek až po závěru"}
    if not reference and cache_conn.execute("SELECT 1 FROM nasdaq_snap WHERE day = ? LIMIT 1", (day.isoformat(),)).fetchone():
        return {"stav": "UŽ JE", "den": day.isoformat()}
    if fetch is None:
        from stockradar.discovery import listings
        fetch = lambda: json.loads(listings._get(listings.NASDAQ_SCREENER))["data"]["rows"]
    try:
        raw = fetch()
    except (OSError, ValueError, KeyError, TypeError) as e:     # HTTPError ⊂ URLError ⊂ OSError; JSON ⊂ ValueError
        # 10. 11. 2026: screener vrátil HTTP 403 a celý deník spadl → výpadek zdroje se zapíše, zbytek deníku poběží.
        # Blokace se neobchází (žádné opakování s jinými hlavičkami); mezeru hlídá snapshot_lag v diag.
        code = getattr(e, "code", None)
        return {"stav": "BLOKOVÁNO" if code in (401, 403, 429) else "CHYBA",
                "duvod": f"screener Nasdaq: {type(e).__name__} {code or ''} {str(e)[:120]}".strip()}
    rows = parse_snapshot(raw)
    if reference:
        actual, n, comp = data_day(rows, reference)
        if _trusted(actual, n, comp):
            if actual != day.isoformat():
                log(f"Snímek: screener ukazuje závěr z {actual}, ne z {day} — ukládá se pod {actual}")
            day = date.fromisoformat(actual)
        elif comp >= 3:
            return {"stav": "NEOVĚŘENO", "duvod": f"ceny screeneru nesedí na žádný den z Yahoo ({n} z {comp} firem)"}
        if cache_conn.execute("SELECT 1 FROM nasdaq_snap WHERE day = ? LIMIT 1", (day.isoformat(),)).fetchone():
            return {"stav": "UŽ JE", "den": day.isoformat()}
    last = cache_conn.execute("SELECT MAX(day) FROM nasdaq_snap").fetchone()[0]
    if last:
        prev = {s: c for s, c in cache_conn.execute("SELECT symbol, close FROM nasdaq_snap WHERE day = ?", (last,))}
        common = [r for r in rows if r[0] in prev]
        if common and sum(1 for r in common if abs(prev[r[0]] - r[1]) < 1e-9) / len(common) > 0.95:
            return {"stav": "PŘESKOČENO", "duvod": f"ceny shodné se snímkem {last} (svátek nebo nová data ještě nejsou)"}
    stamp = to_iso(utcnow())
    with cache_conn:
        cache_conn.executemany("INSERT OR REPLACE INTO nasdaq_snap VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                               [(day.isoformat(), *r, stamp) for r in rows])
    log(f"Snímek Nasdaq {day}: {len(rows)} akcií")
    return {"stav": "OK", "den": day.isoformat(), "akcii": len(rows)}


# ------------------------------------------------------------------ N-25: záloha snímku z Yahoo spark (v0.17.17)
SPARK_FALLBACK = True     # přepínač
SPARK_MIN_GAP = 2         # zapnout až při ≥ 2 obchodních dnech bez platného snímku (podle závěrů sledovaných firem)
SPARK_MATCH = 0.95        # záložní snímek musí sedět na závěry z Yahoo chart u ≥ 95 % porovnaných firem
SPARK_PAUSE = 0.3         # s mezi dotazy (~330 dotazů ≈ 2–3 min)
SPLIT_JUMP = 2.9
JUMP_REFRESH_LIMIT = 30   # nejvýš tolik dotazů Yahoo chart za běh (bez e-mailu)


def refresh_big_jumps(cache_conn, *, fetch=None, limit: int = JUMP_REFRESH_LIMIT, pause: float = 0.3, log=print) -> dict:
    """v0.17.30: záložní snímek (N-25) nemá objem, a tak se skok ≥ 2,9× za den vynechával jako možný neupravený split —
    30. 11. 2026 tak deník minul skutečnou raketu SLGL (+254 %, výsledky fáze 3). U takových symbolů se stáhne měsíc
    denních cen z Yahoo chart a NOVÉ dny (po konci uložené řady) se k řadě připojí i s objemem. Rozhodnutí split ×
    raketa pak udělá `unadjusted_split` podle skutečného objemu; nesoulad Yahoo × snímek za týž den hlídá merge_series."""
    import time
    from stockradar.sources import yahoo
    fetch = fetch or (lambda sym: yahoo.fetch_chart(sym, "1mo"))
    cache_conn.executescript(SNAP_SCHEMA)
    last = cache_conn.execute("SELECT MAX(day) FROM nasdaq_snap").fetchone()[0]
    out = {"stav": "OK", "skoku": 0, "doplneno": 0, "chyb": 0, "zbyva": 0}
    if not last:
        return {**out, "stav": "BEZ SNÍMKU"}
    rows = cache_conn.execute("SELECT symbol, close FROM nasdaq_snap WHERE day = ? AND volume IS NULL", (last,)).fetchall()
    for sym, close in rows:
        bars = dcache.load_series(cache_conn, sym)
        if bars is None or not bars.closes or bars.closes[-1] <= 0 or not close or close / bars.closes[-1] < SPLIT_JUMP:
            continue
        out["skoku"] += 1
        if out["doplneno"] + out["chyb"] >= limit:
            out["zbyva"] += 1
            continue
        try:
            q = fetch(sym)
        except Exception as e:  # noqa: BLE001 — výpadek zdroje: symbol zůstane vynechaný jako dřív
            out["chyb"] += 1
            log(f"Skok {sym}: Yahoo chart selhal ({str(e)[:60]})")
            continue
        end = bars.days[-1]
        new = [(d, c, v) for d, c, v in q.bars if date.fromisoformat(d).toordinal() > end and c]
        if not new:
            continue
        old = [(date.fromordinal(d).isoformat(), c, v) for d, c, v in zip(bars.days, bars.closes, bars.volumes)]
        dcache.store_series(cache_conn, sym, bars.currency, old + new, source="Yahoo Finance chart API (doplnění skoku)",
                            fetched_at=to_iso(utcnow()))
        out["doplneno"] += 1
        log(f"Skok {sym} {bars.closes[-1]:.4g} → {close:.4g}: doplněno {len(new)} dní z Yahoo i s objemem")
        if pause:
            time.sleep(pause)
    return out


GAP_WINDOW = 31           # dní zpět od posledního snímku, kde se hledá chybějící den mezi snímky


def refresh_missing_days(cache_conn, *, fetch=None, limit: int = JUMP_REFRESH_LIMIT, pause: float = 0.3,
                         window: int = GAP_WINDOW, log=print) -> dict:
    """v0.17.31: když mezi dvěma snímky chybí obchodní den (plánovaný běh GitHubu se 30. 11. a 2. 12. 2026 nespustil),
    „předchozí závěr“ dalšího snímku nesedí na poslední uloženou cenu a merge_series celou řadu vyřadí jako možný split.
    Tak deník po obnově cache minul obě největší rakety 30. 11. (SLGL +254 %, SMMT +92 %, obě výsledky fáze 3).
    U symbolů s takovým nesouladem (jen ze snímků, bez načítání všech řad) se stáhne měsíc denních cen z Yahoo chart.
    Nové dny se připojí jen při dvojím potvrzení: (a) Yahoo za poslední uložený den sedí na uloženou cenu (žádná úprava
    o split mezi zdroji) a (b) Yahoo den před snímkem sedí na jeho „předchozí závěr“ (nesoulad vysvětlí chybějící den).
    Jinak zůstane symbol vynechaný jako dřív (skutečný split nebo jiná chyba dat)."""
    import time
    from stockradar.sources import yahoo
    fetch = fetch or (lambda sym: yahoo.fetch_chart(sym, "1mo"))
    cache_conn.executescript(SNAP_SCHEMA)
    last = cache_conn.execute("SELECT MAX(day) FROM nasdaq_snap").fetchone()[0]
    out = {"stav": "OK", "nesouladu": 0, "doplneno": 0, "nepotvrzeno": 0, "chyb": 0, "zbyva": 0}
    if not last:
        return {**out, "stav": "BEZ SNÍMKU"}
    since = (date.fromisoformat(last) - timedelta(days=window)).isoformat()
    prev_row: dict[str, tuple] = {}
    cand: dict[str, list] = {}                        # symbol → snímky, jejichž předchozí závěr nesedí na předchozí snímek
    mcap: dict[str, float] = {}
    for sym, day, close, prev, cap in cache_conn.execute(
            "SELECT symbol, day, close, prev_close, mcap FROM nasdaq_snap WHERE day >= ? ORDER BY symbol, day", (since,)):
        p = prev_row.get(sym)
        prev_row[sym] = (day, close)
        mcap[sym] = cap or 0.0
        if "." in sym or not p or not prev or not p[1] or p[1] <= 0:
            continue
        if abs(prev / p[1] - 1) > MAX_GAP:
            cand.setdefault(sym, []).append((date.fromisoformat(day).toordinal(), prev))
    # větší firmy dřív: při limitu dotazů nemají drobné tituly po zpětném splitu přednost před SMMT (8 mld. USD)
    for sym, gaps in sorted(cand.items(), key=lambda kv: (-mcap.get(kv[0], 0.0), kv[0])):
        bars = dcache.load_series(cache_conn, sym)
        if bars is None or not bars.closes:
            continue
        after = [g for g in gaps if g[0] > bars.days[-1]]
        if not after:
            continue                                  # řada už dny snímků pokrývá → rozhodne kontrola téhož dne
        sd, snap_prev = after[0]                      # první nesoulad po konci uložené řady (ten merge_series odmítne)
        out["nesouladu"] += 1
        if out["doplneno"] + out["nepotvrzeno"] + out["chyb"] >= limit:
            out["zbyva"] += 1
            continue
        try:
            q = fetch(sym)
        except Exception as e:  # noqa: BLE001 — výpadek zdroje: symbol zůstane vynechaný jako dřív
            out["chyb"] += 1
            log(f"Chybějící den {sym}: Yahoo chart selhal ({str(e)[:60]})")
            continue
        ybars = [(date.fromisoformat(d).toordinal(), c, v) for d, c, v in q.bars if c]
        end, end_close = bars.days[-1], bars.closes[-1]
        same = [c for d, c, _ in ybars if d == end]
        before = [c for d, c, _ in ybars if end < d < sd]
        ok_old = bool(same) and end_close > 0 and abs(same[0] / end_close - 1) <= MAX_GAP
        ok_gap = bool(before) and abs(before[-1] / snap_prev - 1) <= MAX_GAP
        if pause:
            time.sleep(pause)
        if not (ok_old and ok_gap):
            out["nepotvrzeno"] += 1
            log(f"Chybějící den {sym}: Yahoo nepotvrdil (stará cena {'OK' if ok_old else 'nesedí'}, "
                f"den před snímkem {'OK' if ok_gap else 'chybí / nesedí'}) → vynecháno jako dřív")
            continue
        new = [(date.fromordinal(d).isoformat(), c, v) for d, c, v in ybars if d > end]
        old = [(date.fromordinal(d).isoformat(), c, v) for d, c, v in zip(bars.days, bars.closes, bars.volumes)]
        dcache.store_series(cache_conn, sym, bars.currency, old + new,
                            source="Yahoo Finance chart API (doplnění chybějícího dne)", fetched_at=to_iso(utcnow()))
        out["doplneno"] += 1
        log(f"Chybějící den {sym}: předchozí závěr {snap_prev:.4g} ≠ {end_close:.4g}, doplněno {len(new)} dní z Yahoo")
    return out


def fallback_snapshot(cache_conn, reference: dict, *, now: datetime | None = None, fetch=None, pause: float = SPARK_PAUSE,
                      min_gap: int = SPARK_MIN_GAP, log=print) -> dict:
    """Když screener Nasdaq odmítá dotazy nebo vrací zastaralé ceny (5.–11. 11. 2026), stáhnou se závěry posledních 5 dní
    pro symboly posledního platného snímku z Yahoo spark (20 na dotaz, bez e-mailu). Ukládá se jen den, který sedí na
    závěry sledovaných firem; objem chybí (NULL = poznávací znak zálohy) → kontroly podle objemu se pro ten den
    vynechají (merge_series)."""
    if not SPARK_FALLBACK:
        return {"stav": "VYPNUTO"}
    cache_conn.executescript(SNAP_SCHEMA)
    now = now or utcnow()
    today = session_day(now)
    if today is None:
        return {"stav": "PŘESKOČENO", "duvod": "trh v New Yorku právě obchoduje"}
    last = cache_conn.execute("SELECT MAX(day) FROM nasdaq_snap").fetchone()[0]
    if last is None:
        return {"stav": "PŘESKOČENO", "duvod": "zatím žádný snímek, ze kterého vzít seznam akcií"}
    missing = sorted({d for ref in reference.values() for d in ref if last < d <= today.isoformat()})
    if len(missing) < min_gap:
        return {"stav": "NEPOTŘEBA", "chybi": len(missing)}
    base = {r[0]: (r[1], r[2]) for r in cache_conn.execute("SELECT symbol, mcap, name FROM nasdaq_snap WHERE day = ?", (last,))}
    if fetch is None:
        from stockradar.sources import yahoo
        fetch = yahoo.fetch_spark
    import time
    syms, series, errors = sorted(base), {}, 0
    for k in range(0, len(syms), 20):
        try:
            series.update(fetch(syms[k:k + 20]))
        except Exception as e:  # noqa: BLE001 — jednotlivý výpadek nevadí, rozhodne shoda níže
            errors += 1
            if errors >= 10:
                return {"stav": "CHYBA", "duvod": f"Yahoo spark: {errors} chyb, poslední {str(e)[:80]}"}
        if pause:
            time.sleep(pause)
    stamp, saved = to_iso(utcnow()), []
    for day in missing:
        rows = []
        for sym, bars in series.items():
            idx = {d: i for i, (d, _) in enumerate(bars)}
            if day in idx:
                i = idx[day]
                rows.append((sym, bars[i][1], bars[i - 1][1] if i > 0 else None, None, *base.get(sym, (None, None))))
        compared = [r for r in rows if day in reference.get(r[0], {})]
        ok = sum(1 for r in compared if abs(r[1] / reference[r[0]][day] - 1) < 0.0015)
        if len(compared) < 3 or ok < SPARK_MATCH * len(compared):
            log(f"Záložní snímek {day}: shoda se závěry {ok} z {len(compared)} — neukládá se")
            continue
        with cache_conn:
            cache_conn.executemany("INSERT OR IGNORE INTO nasdaq_snap VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                   [(day, *r, stamp) for r in rows])
        saved.append({"den": day, "akcii": len(rows), "shoda": f"{ok}/{len(compared)}"})
        log(f"Záložní snímek (Yahoo spark) {day}: {len(rows)} akcií, shoda se závěry {ok} z {len(compared)}")
    return {"stav": "OK" if saved else "NEOVĚŘENO", "zdroj": "Yahoo spark", "dny": saved, "symbolu": len(series),
            "dotazu": (len(syms) + 19) // 20, "chyb": errors}


DRILL_SYMBOLS = 20
DRILL_MAX_AGE = 8        # dní: starší nácvik = VAROVÁNÍ v diag (N-28)


def drill_fallback(reference: dict, *, fetch=None, n: int = DRILL_SYMBOLS) -> dict:
    """N-28 (v0.17.20): nácvik záložní cesty snímku — jeden dotaz Yahoo spark na nejvýš `n` sledovaných firem a shoda
    posledního společného dne se závěry z Yahoo chart (≥ SPARK_MATCH). Nic se neukládá do nasdaq_snap. Zřídka
    používaná cesta se jinak pozná jako nefunkční až při skutečném výpadku (SRE kniha Google, Z-20261111-2)."""
    syms = sorted(s for s, ref in reference.items() if ref and s.isalpha())[:n]
    if not syms:
        return {"stav": "PŘESKOČENO", "duvod": "žádné závěry sledovaných firem"}
    if fetch is None:
        from stockradar.sources import yahoo
        fetch = yahoo.fetch_spark
    try:
        series = fetch(syms)
    except Exception as e:  # noqa: BLE001 — výsledek nácviku je právě tohle
        return {"stav": "CHYBA", "duvod": f"{type(e).__name__}: {str(e)[:100]}"}
    compared = ok = 0
    for sym in syms:
        bars = dict(series.get(sym) or [])
        common = sorted(set(bars) & set(reference.get(sym) or {}))
        if common:
            compared += 1
            ok += abs(bars[common[-1]] / reference[sym][common[-1]] - 1) < 0.0015
    if compared < 3:
        return {"stav": "CHYBA", "duvod": f"Yahoo spark vrátil použitelná data jen pro {compared} z {len(syms)} firem"}
    return {"stav": "OK" if ok >= SPARK_MATCH * compared else "CHYBA", "shoda": f"{ok}/{compared}", "symbolu": len(syms)}


def fallback_days(cache_conn, *, today: date | None = None, days: int = 30) -> int:
    """Kolik dní snímku za posledních `days` dní pochází ze zálohy (objem NULL u všech řádků dne)."""
    cache_conn.executescript(SNAP_SCHEMA)
    since = ((today or utcnow().date()) - timedelta(days=days)).isoformat()
    return cache_conn.execute("SELECT COUNT(*) FROM (SELECT day FROM nasdaq_snap WHERE day >= ? GROUP BY day"
                              " HAVING SUM(volume IS NOT NULL) = 0)", (since,)).fetchone()[0]


def with_fallback(cache_conn, snap: dict, reference: dict, *, now: datetime | None = None, spark=None, log=print) -> dict:
    """Po neúspěšném snímku screeneru záloha z Yahoo spark: při odmítnutí / chybě zdroje už od 1 chybějícího dne
    (víme, že snímek nepřijde), při zastaralých cenách až od SPARK_MIN_GAP dnů (N-25)."""
    if snap.get("stav") in ("OK", "UŽ JE", "VYPNUTO") or "obchoduje" in (snap.get("duvod") or ""):
        return snap
    gap = 1 if snap.get("stav") in ("BLOKOVÁNO", "CHYBA") else SPARK_MIN_GAP
    fb = fallback_snapshot(cache_conn, reference, now=now, fetch=spark, min_gap=gap, log=log)
    return {**snap, "zaloha": fb}


def safety_snapshot(main_conn, cache_conn, *, now: datetime | None = None, fetch=None, log=print) -> dict:
    """Snímek i z večerního `update`: 29. 10. se ranní deník spustil až po otevření trhu v New Yorku a závěr 28. 10. by
    chyběl natrvalo. Ukládá se pod dnem, ze kterého ceny opravdu jsou; chyba sítě denní běh nezastaví."""
    try:
        reference = reference_closes(main_conn)
        repair_snapshots(cache_conn, reference, log=log)
        snap = take_snapshot(cache_conn, now=now, fetch=fetch, reference=reference, log=log)
        return with_fallback(cache_conn, snap, reference, now=now, log=log)
    except Exception as e:  # noqa: BLE001 — záchranný krok
        return {"stav": "CHYBA", "duvod": f"{type(e).__name__}: {str(e)[:100]}"}


_NAME_NOISE = re.compile(r"(?i)\b(common|ordinary|stock|shares?|class [a-z]|inc|corp(oration)?|ltd|limited|plc|"
                         r"holdings?|co|company|group|n\.?v|s\.?a|ads|american depositary)\b|[^a-z0-9 ]")


def _norm_name(name: str | None) -> str:
    return " ".join(_NAME_NOISE.sub(" ", (name or "").lower()).split())


def merge_series(days, closes, volumes, snaps: list[tuple]) -> tuple[list, list, list, str | None]:
    """Yahoo řada + dny snímků po jejím konci. snaps = [(den_ordinal, close, prev_close, volume[, název])] seřazené
    podle dne. Vrací (dny, ceny, objemy, problém); problém = důvod, proč řadu nepoužít (split, stará data, jiný
    cenný papír pod stejným tickerem — SUPN 2026-11-03: po fúzi s Indivior nese ticker nová firma, výměna 1,5401:1,
    v datech falešný propad −33 %)."""
    d, c, v = list(days), list(closes), list(volumes)
    recent = dict(zip(d[-40:], c[-40:]))
    last_name = None
    for snap in snaps:
        day, close, prev, vol = snap[:4]
        name = snap[4] if len(snap) > 4 else None
        changed = bool(name and last_name and _norm_name(name) != _norm_name(last_name))
        old_name, last_name = last_name, name or last_name
        if d and day <= d[-1]:
            # týž den v obou zdrojích: Yahoo někdy upraví zpětný split jen u části dnů (DKI 1:50 k 22. 10. 2026)
            y = recent.get(day)
            if y and y > 0 and abs(close / y - 1) > MAX_GAP:
                return d, c, v, f"Yahoo {y:.4g} a Nasdaq {close:.4g} za týž den nesedí — pravděpodobně split / chyba dat"
            continue
        if not d or day - d[-1] > 7:
            return d, c, v, "stará data — mezi cenami z Yahoo a snímkem je mezera"
        if prev and c[-1] > 0 and abs(prev / c[-1] - 1) > MAX_GAP:
            return d, c, v, f"předchozí závěr {prev:.4g} nesedí na {c[-1]:.4g} — pravděpodobně split / chyba dat"
        if changed and c[-1] > 0 and abs(close / c[-1] - 1) > MAX_GAP:
            return d, c, v, (f"název „{old_name}“ → „{name}“ a cena {c[-1]:.4g} → {close:.4g} — jiný cenný papír pod "
                             "stejným tickerem (fúze / přejmenování), chyba dat")
        if vol is None and c[-1] > 0 and close / c[-1] >= SPLIT_JUMP:
            # záložní snímek bez objemu (N-25): kontrolu neupraveného splitu podle objemu nejde udělat → raději vynechat
            return d, c, v, f"skok {c[-1]:.4g} → {close:.4g} bez údaje o objemu (záložní snímek) — možný neupravený split"
        if vol is None:                               # neutrální objem (medián 20 dní), aby obrat a filtry nezkreslila 0
            known = [x for x in v[-20:] if x and x > 0]
            vol = statistics.median(known) if known else 0.0
        d.append(day); c.append(close); v.append(vol or 0.0)
    return d, c, v, None


def anchor(closes, i: int, k: int) -> float:
    """Kotva okna k dní: medián tří závěrů kolem dne i − k, ne jediný den — jednodenní výkyv v kotvě nesmí vyrobit pohyb
    (STFS 2026-10-21: 3,62 → 2,90 → 3,66 USD, 21denní „raketa“ +51 % jen z propadu v kotvě; bez něj +19 %). Okno 1 den
    kotví na včerejším závěru — jednodenní skok je definován proti předchozímu dni."""
    if k == 1 or i - k - 1 < 0:
        return closes[i - k]
    return statistics.median(closes[i - k - 1:i - k + 2])


def detect_at(days, closes, volumes, i: int, direction: int = 1) -> dict | None:
    """Splněná okna jednoho směru ke dni `i` (nebo None). Stejná funkce slouží živému deníku (poslední den) i historické
    studii (každý den) — pravidla jsou tak v obou stejná."""
    if i < 21 or closes[i] <= 0:
        return None
    moves, hit, k_max, starts = {}, [], 0, {}
    for name, (k, th) in WINDOWS[direction].items():
        base = anchor(closes, i, k)
        moves[name] = closes[i] / base - 1 if base > 0 else None
        m = moves[name]
        if m is not None and (m >= th if direction > 0 else m <= th):
            hit.append(name)
            starts[name] = days[i - k]
            k_max = k                                 # nejdelší splněné okno určuje začátek
    if not hit:
        return None
    if (closes[i] if direction > 0 else closes[i - k_max]) < MIN_PRICE:
        return None
    turn = statistics.median(closes[j] * volumes[j] for j in range(i - 19, i + 1))
    if turn < MIN_TURNOVER:
        return None
    usual = statistics.median(volumes[j] for j in range(i - 20, i))
    return {"smer": direction, "okna": hit, "moves": moves, "start": days[i - k_max], "starty": starts, "end": days[i],
            "cena": closes[i], "obrat": turn, "rel_objem": volumes[i] / usual if usual > 0 else None}


def same_story(hit: dict, last_end: int | None) -> bool:
    """Patří detekce k předchozí epizodě stejného směru? Ano do 21 kalendářních dní od jejího konce — a i později, dokud
    všechna splněná okna ještě začínají před jejím koncem (21 obchodních dní je ~30 kalendářních: měsíční okno by jinak
    tentýž skok po 22 dnech zapsalo podruhé)."""
    if last_end is None:
        return False
    if hit["end"] - last_end <= EPISODE_DAYS:
        return True
    starts = list((hit.get("starty") or {}).values()) or [hit["start"]]
    return all(s < last_end for s in starts)


def detect(days, closes, volumes, direction: int = 1) -> dict | None:
    """Splněná okna k poslednímu dni řady (nebo None)."""
    return detect_at(days, closes, volumes, len(closes) - 1, direction)


def strength(r: dict) -> float:
    """Velikost pohybu v logaritmech (raketa +100 % = propad −50 %) přes splněná okna — pořadí pro titulky a web."""
    return max(abs(math.log1p(r["moves"][k])) for k in r["okna"] if r["moves"].get(k) is not None and r["moves"][k] > -1)


def unadjusted_split(closes, volumes, i: int, *, lookback: int = 21, until: int | None = None) -> bool:
    """Skok aspoň 2,9× za den, po kterém se obchoduje méně než polovina běžného počtu kusů = skoro jistě neupravený
    zpětný split, ne raketa (FRGT 2026-10-19: split 1:10, v datech „+558 % za týden“, objem pak 0,1× běžného; v den
    splitu samotném bývá objem vysoký). Skutečná raketa má objem i po skoku vysoký. Rozhoduje medián objemu ode dne
    skoku do `until` (živě do dneška; historie smí kvůli chybám dat hledět 5 dní dopředu). Doplňuje
    `winners.reverse_split_points`, které chce poměr přesně na násobku splitu."""
    end = i if until is None else until
    for k in range(max(21, i - lookback + 1), i + 1):
        a = closes[k - 1]
        if a > 0 and closes[k] / a >= 2.9:
            usual = statistics.median(volumes[k - 20:k])
            after = statistics.median(volumes[k:end + 1])
            if usual > 0 and after <= 0.5 * usual:
                return True
    return False


def glitch(closes, *, lookback: int = 40, drop: float = 0.2, back: float = 0.3, within: int = 5) -> bool:
    """Chyba dat typu „propad a návrat“: cena během dne klesne aspoň 5× a do `within` dnů se vrátí aspoň na 30 %
    původní úrovně. U skutečných akcií prakticky nenastává; vzniká, když zdroj upraví zpětný split jen u části dnů
    (VWAV 2026-10-16: 9,06 → 0,53 → 0,38 → 7,32 kolem splitu 1:20; detektor splitu to nepoznal kvůli objemům)."""
    n = len(closes)
    for k in range(max(1, n - lookback), n):
        a, b = closes[k - 1], closes[k]
        if a > 0 and b / a <= drop and any(closes[j] / a >= back for j in range(k + 1, min(n, k + 1 + within))):
            return True
    return False


def scan(cache_conn, symbols: set[str] | None = None) -> tuple[list[dict], dict]:
    """Rakety a propady ke dni posledního snímku (americké akcie)."""
    cache_conn.executescript(SNAP_SCHEMA)
    snaps: dict[str, list[tuple]] = {}
    for day, sym, close, prev, vol, name in cache_conn.execute(
            "SELECT day, symbol, close, prev_close, volume, name FROM nasdaq_snap ORDER BY day"):
        snaps.setdefault(sym, []).append((date.fromisoformat(day).toordinal(), close, prev, vol, name))
    from stockradar.discovery.bestideas import is_fund
    from stockradar.discovery.study import anomalous
    from stockradar.discovery.winners import adjust_reverse_splits
    meta = {r[0]: (r[1], r[2], r[3]) for r in cache_conn.execute("SELECT symbol, name, market_cap_usd, industry FROM securities")}
    stats = {"rad": 0, "split_nebo_chyba": 0, "stara_data": 0, "fondy": 0, "raket": 0, "propadu": 0}
    found = []
    for bars in dcache.iter_series(cache_conn):
        sym = bars.symbol
        if "." in sym or (symbols is not None and sym not in symbols):
            continue
        stats["rad"] += 1
        name, cap, industry = meta.get(sym, (None, None, None))
        if is_fund(name, industry):                   # uzavřené fondy nejsou firmy (DHY)
            stats["fondy"] += 1
            continue
        if anomalous(bars) or glitch(bars.closes):    # kontrola kvality jako v objevování (NFE) + propad a návrat (VWAV)
            stats["split_nebo_chyba"] += 1
            continue
        bars, _ = adjust_reverse_splits(bars)         # neupravené zpětné splity (poučení CHYBA-DAT-REVERSE-SPLIT)
        d, c, v, problem = merge_series(bars.days, bars.closes, bars.volumes, snaps.get(sym, []))
        if problem:
            stats["stara_data" if "stará data" in problem else "split_nebo_chyba"] += 1
            continue
        for direction in (1, -1):
            hit = detect(d, c, v, direction)
            if hit and direction > 0 and unadjusted_split(c, v, len(c) - 1):
                stats["split_nebo_chyba"] += 1
                continue
            if hit:
                if snaps.get(sym) and snaps[sym][-1][0] == d[-1] and snaps[sym][-1][3] is None:
                    hit["rel_objem"] = None               # záložní snímek bez objemu (N-25)
                found.append({"symbol": sym, "nazev": name, "mcap": cap, "obor": industry, **hit})
    stats["raket"] = sum(1 for r in found if r["smer"] > 0)
    stats["propadu"] = len(found) - stats["raket"]
    found.sort(key=lambda r: -strength(r))
    return found, stats


def record_new(conn, found: list[dict], *, today: date, auto=None, top_auto: int = 10, log=print) -> list[dict]:
    """Zapíše nové epizody (firma bez pohybu stejného směru v posledních 21 dnech); u prvních `top_auto` (podle síly
    pohybu) příčinu z titulků (AUTO)."""
    new = []
    for r in found:
        r.setdefault("smer", 1)
        last = conn.execute("SELECT MAX(end_day) FROM rocket_events WHERE symbol = ? AND direction = ?",
                            (r["symbol"], r["smer"])).fetchone()[0]
        if same_story(r, date.fromisoformat(last).toordinal() if last else None):
            continue
        new.append(r)
    for i, r in enumerate(new):
        info = None
        if auto is not None and i < top_auto:
            try:
                info = auto(r["nazev"] or r["symbol"], date.fromordinal(r["start"]), date.fromordinal(r["end"]), symbol=r["symbol"])
            except Exception as exc:              # zprávy nesmí shodit zápis raket
                info = {"stav": "DATA NEDOSTUPNÁ", "duvod": str(exc)[:120]}
        m = r["moves"]
        with conn:
            cur = conn.execute(
                "INSERT INTO rocket_events (symbol, name, detected_on, start_day, end_day, windows, move_5d, move_10d, move_21d,"
                " price, turnover_usd, market_cap_usd, auto_cause, auto_json, recorded_at, direction, move_1d, rel_volume)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (r["symbol"], r["nazev"], today.isoformat(), date.fromordinal(r["start"]).isoformat(),
                 date.fromordinal(r["end"]).isoformat(), ",".join(r["okna"]), m.get("5d"), m.get("10d"), m.get("21d"),
                 r["cena"], r["obrat"], r["mcap"], (info or {}).get("kod"),
                 json.dumps(_slim(info), ensure_ascii=False) if info else None, to_iso(utcnow()),
                 r["smer"], m.get("1d"), r.get("rel_objem")))
        r["id"] = cur.lastrowid
        r["auto"] = info
    up = sum(1 for r in found if r.get("smer", 1) > 0)
    log(f"Raketový deník: {up} raket, {len(found) - up} propadů, nových epizod {len(new)}")
    return new


def _slim(info: dict) -> dict:
    keep = ("stav", "hlavni_pricina", "kod", "planovany_termin", "titulku_pred", "titulku_behem")
    out = {k: info.get(k) for k in keep if k in info}
    out["titulky"] = [{"datum": h.get("datum"), "titulek": (h.get("titulek") or "")[:140], "zdroj": h.get("zdroj")}
                      for h in (info.get("titulky") or [])[:3]]
    out["signaly_predem"] = [s.get("pricina") for s in (info.get("signaly_predem") or [])]
    return out


def record_cause(conn, event_id: int, *, code: str, status: str, summary: str, source: str, source_url: str,
                 published_on: str, scheduled: bool | None = None, pre_signals: str | None = None) -> int:
    """Ověřená (nebo výslovně neověřená) příčina rakety / propadu z primárního zdroje."""
    if code not in CODES:
        raise ValueError(f"kód příčiny musí být jeden z {sorted(CODES)}")
    if conn.execute("SELECT 1 FROM rocket_events WHERE id = ?", (event_id,)).fetchone() is None:
        raise ValueError(f"raketa #{event_id} neexistuje")
    date.fromisoformat(published_on)
    with conn:
        cur = conn.execute(
            "INSERT INTO rocket_causes (event_id, cause_code, status, scheduled, pre_signals, summary, source, source_url,"
            " published_on, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (event_id, code, status, None if scheduled is None else int(scheduled), pre_signals, summary, source, source_url,
             published_on, to_iso(utcnow())))
    return cur.lastrowid


def recent(conn, *, days: int = 30, today: date | None = None) -> list[dict]:
    """Rakety a propady posledních `days` dní s poslední zapsanou příčinou (pro centrum, web a report)."""
    since = ((today or utcnow().date()) - timedelta(days=days)).isoformat()
    out = []
    for r in conn.execute("SELECT * FROM rocket_events WHERE end_day >= ? ORDER BY end_day DESC, id DESC", (since,)):
        c = conn.execute("SELECT * FROM rocket_causes WHERE event_id = ? ORDER BY id DESC LIMIT 1", (r["id"],)).fetchone()
        out.append({**dict(r), "pricina": dict(c) if c else None})
    return out
