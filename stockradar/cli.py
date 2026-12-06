"""Příkazová řádka: python -m stockradar <příkaz>.

Každý příkaz, který mění data, na konci automaticky exportuje state/ (zdroj pravdy v gitu).
"""

import argparse
import json
import os
import sys
from datetime import date, timedelta

from stockradar import __version__
from stockradar.catalysts import date_text, upcoming_catalysts
from stockradar.companies import latest_xtb_check
from stockradar.config import BENCHMARK_SYMBOL, XTB_CHECK_MAX_AGE, db_path, state_dir, web_dir
from stockradar.data_quality import freshness_label
from stockradar.db import open_db, schema_version
from stockradar.enums import label
from stockradar.ledger import register_rows
from stockradar.lessons import seed_master_prompt_cases
from stockradar.snapshots import create_snapshot
from stockradar.state_io import TABLES, export_state, has_state, restore_state, unexported_tables
from stockradar.timeutil import parse_iso, to_iso, utcnow


def _table(headers: list[str], rows: list[list]) -> str:
    cells = [[("" if v is None else str(v)) for v in row] for row in rows]
    widths = [max([len(h)] + [len(r[i]) for r in cells]) for i, h in enumerate(headers)]
    fmt = " | ".join(f"{{:<{w}}}" for w in widths)
    lines = [fmt.format(*headers), "-+-".join("-" * w for w in widths)]
    lines += [fmt.format(*r) for r in cells]
    return "\n".join(lines)


def _fmt_num(value) -> str | None:
    if value is None:
        return None
    if abs(value) >= 1e9:
        return f"{value / 1e9:.2f}B"
    if abs(value) >= 1e6:
        return f"{value / 1e6:.1f}M"
    return f"{value:g}"


def _note(args, **kw) -> None:
    """Souhrn běhu do deníku (`system_runs`) — co příkaz udělal."""
    j = getattr(args, "journal", None)
    if isinstance(j, dict):
        j.update(kw)


def _refresh_hub(args, conn, cconn=None) -> None:
    """Po každém příkazu, který mění výstupy modulů: centrum důkazů → paměť (hub_runs) + web (stav/prehled).
    Selhání centra neshodí hlavní příkaz (jeho práce je hotová), ale zapíše se do deníku a ukáže v `system`."""
    from stockradar.hub import integrate
    from stockradar.site import write_prehled_doc
    try:
        if cconn is None:
            from stockradar.discovery import cache as dcache
            cconn = dcache.connect()
        res = integrate.refresh(conn, cconn)
        size = write_prehled_doc(res, web_dir())
        export_state(conn, state_dir())
        n = res["pocty"]
        print(f"Centrum: {n['firem']} firem (příležitost {n['PŘÍLEŽITOST']}, riziko {n['RIZIKO']}, rozpor {n['ROZPOR']}),"
              f" záznam {res['beh']['stav']} #{res['beh']['id']}, web {size // 1024} kB")
        _note(args, centrum=res["beh"]["stav"], centrum_beh=res["beh"]["id"])
    except Exception as exc:
        print(f"Centrum: CHYBA — {exc}")
        _note(args, centrum=f"CHYBA: {exc}"[:300])


def _open(create: bool = True):
    path = db_path()
    is_new = not path.exists()
    if is_new and not create:
        raise SystemExit(f"databáze {path} neexistuje — spusť nejdřív: python -m stockradar init")
    conn = open_db(path)
    if is_new and has_state(state_dir()):
        restore_state(conn, state_dir())
    return conn


def cmd_init(args) -> int:
    path = db_path()
    existed = path.exists()
    conn = _open()
    if existed:
        print(f"Databáze už existuje: {path} (schema v{schema_version(conn)})")
    elif has_state(state_dir()):
        print(f"Databáze vytvořena a obnovena ze {state_dir()}: {path}")
    else:
        print(f"Nová prázdná databáze: {path} (schema v{schema_version(conn)})")
        print("Historický stav nenalezen — state/ neexistuje (§71).")
    return 0


def cmd_restore(args) -> int:
    path = db_path()
    if not has_state(state_dir()):
        raise SystemExit(f"{state_dir()} neobsahuje žádný stav — není z čeho obnovit")
    if path.exists():
        path.unlink()
    conn = open_db(path)
    counts = restore_state(conn, state_dir())
    print(f"Obnoveno ze {state_dir()} do {path}:")
    for table, n in counts.items():
        print(f"  {table:<20} {n}")
    return 0


def cmd_export(args) -> int:
    conn = _open(create=False)
    counts = export_state(conn, state_dir())
    print(f"Exportováno do {state_dir()}: " + ", ".join(f"{t}={n}" for t, n in counts.items()))
    print("Nezapomeň commitnout state/ (zdroj pravdy projektu).")
    return 0


def cmd_seed_lessons(args) -> int:
    conn = _open()
    created = seed_master_prompt_cases(conn)
    print("Založeny případy §31: " + (", ".join(created) if created else "žádné nové (už existují)"))
    export_state(conn, state_dir())
    return 0


def cmd_snapshot(args) -> int:
    conn = _open(create=False)
    snapshot_id = create_snapshot(conn, label=args.label)
    export_state(conn, state_dir())
    print(f"Snapshot #{snapshot_id} vytvořen a exportován.")
    return 0


def _spy_age(conn) -> int | None:
    """Kolik dní je stará poslední cena S&P 500 (SPY) v price_bars; None = chybí úplně."""
    last = conn.execute("SELECT MAX(date) FROM price_bars WHERE symbol = ?", (BENCHMARK_SYMBOL,)).fetchone()[0]
    return (utcnow().date() - date.fromisoformat(last)).days if last else None


def cmd_ceny(args) -> int:
    """Jen ceny sledovaných firem, S&P 500 a kurzů (Yahoo) do price_bars — bez učení a predikcí.
    Na GitHubu se databáze skládá ze state/, kde ceny nejsou (jsou to stažitelná data): bez SPY by objevování,
    smart money i signály nic nezapsaly do ledgeru (první týdenní běh 2026-10-23)."""
    from stockradar.ingest import update_prices

    conn = _open()
    age = _spy_age(conn)
    if args.jen_kdyz_chybi and age is not None and age <= 4:
        print(f"Ceny: SPY je {age} dní staré — stahování přeskočeno.")
        _note(args, preskoceno=True, spy_dni=age)
        return 0
    res = update_prices(conn)
    age = _spy_age(conn)
    print(f"Ceny (Yahoo): {res['requested'] - len(res['errors'])}/{res['requested']} symbolů, chyb {len(res['errors'])};"
          f" SPY {'chybí' if age is None else f'{age} dní staré'}")
    for e in res["errors"][:5]:
        print(f"  ! {e}")
    _note(args, symbolu=res["requested"], chyb=len(res["errors"]), spy_dni=age)
    return 0 if age is not None and age <= 4 else 1


def cmd_update(args) -> int:
    from stockradar.update import run_update

    conn = _open()
    result = run_update(conn, state_dir=state_dir(), web_dir=web_dir())
    print(f"UPDATE {result.get('data_day', '?')}  (běh #{result['run_id']})")
    for step, state in result["steps"].items():
        print(f"  {step:<22} {state}")
    if result.get("reason"):
        print(f"Model: {result['reason']}")
    for w in result["warnings"]:
        print(f"  ! {w}")
    print(f"Data pro web: {web_dir()}")
    from stockradar.discovery import cache as dcache
    from stockradar.hub.feedback import evaluate_research
    done = evaluate_research(conn, dcache.connect(), utcnow().date())
    print(f"  {'Vyhodnocení výzkumu':<22} {len(done)} nových" + "".join(
        f"\n    {d['symbol']}: {d['result']} ({d['in_direction_pct']:+.1f} % ve směru výzkumu)" for d in done))
    if done:
        export_state(conn, state_dir())
    from stockradar.discovery import diary
    snap = diary.safety_snapshot(conn, dcache.connect(), log=lambda m: None)
    fb = snap.get("zaloha") or {}
    print(f"  {'Snímek Nasdaq':<22} {snap['stav']} {snap.get('den') or snap.get('duvod') or ''}"
          + (f"\n  {'Záloha (Yahoo spark)':<22} {fb.get('stav')} " + ", ".join(f"{d['den']} {d['akcii']} akcií (shoda {d['shoda']})"
             for d in fb.get("dny") or []) if fb else ""))
    _note(args, den_dat=result.get("data_day"), beh=result["run_id"], varovani=len(result["warnings"]),
          kroky={k: str(v)[:60] for k, v in result["steps"].items()}, vyzkum_vyhodnoceno=len(done), snimek=snap["stav"],
          zaloha=fb.get("stav"))
    _refresh_hub(args, conn)
    _print_email_today(conn)
    return 0 if result["run_id"] else 1


def _print_live_calibration(conn) -> None:
    """Experiment N-5: živá kalibrace karet a pokrytí intervalu q20–q80 (statický × ACI)."""
    from stockradar.signals.calibration import live_calibration
    for model, c in live_calibration(conn).items():
        s, k = c["spolehlivost"], c["pokryti"]
        print(f"Kalibrace {model} (N-5): karet {s.get('karet')}, týdnů {s.get('tydnu')}; P(růst) průměr {s.get('predpoved_prumer')}"
              f" × skutečně {s.get('skutecnost')}; Brier {s.get('brier')} (základ {s.get('brier_zaklad')}, dovednost {s.get('dovednost')});"
              f" pokrytí q20–q80 statické {k.get('pokryti_staticke')} / ACI {k.get('pokryti_aci')} (cíl {k.get('cil')})")


def cmd_kalibrace(args) -> int:
    from datetime import date as _date
    conn = _open()
    _print_live_calibration(conn)
    from stockradar.signals.calibration import live_calibration
    for model, c in live_calibration(conn).items():
        for w in c["pokryti"].get("tydny", []):
            print(f"  {model} týden od {_date.fromordinal(w['tyden'] * 7 + 1)}: karet {w['karet']}, α {w['alfa']}, kvantil {w['kvantil']},"
                  f" pokrytí statické {w['pokryti_staticke']} / ACI {w['pokryti_aci']}")
        for b in c["spolehlivost"].get("tabulka", []):
            print(f"  {model} koš {b['kos']}: karet {b['karet']}, předpověď {b['predpoved']}, skutečnost {b['skutecnost']}")
    return 0


def _print_email_today(conn) -> None:
    from stockradar.contact import usage_summary
    today = utcnow().date().isoformat()
    day = next((d for d in usage_summary(conn, days=1)["dny"] if d["den"] == today), None)
    print("E-mail dnes: " + (f"{day['celkem']}× — " + ", ".join(f"{h} {n}×" for h, n in day["servery"].items())
                             if day else "nepoužit"))


def cmd_sources(args) -> int:
    """Obnoví SEC (fundamenty, filingy) a ClinicalTrials.gov v cache objevování."""
    from stockradar.discovery import cache as dcache
    from stockradar.sources import clinicaltrials, sec

    conn = _open()
    cconn = dcache.connect()
    log = lambda m: print(f"  {m}", flush=True)
    print("SEC EDGAR:", sec.refresh(cconn, log=log))
    print("ClinicalTrials.gov:", clinicaltrials.refresh(cconn, log=log))
    export_state(conn, state_dir())  # evidence použití e-mailu je součást stavu
    _print_email_today(conn)
    return 0


def cmd_discover(args) -> int:
    from stockradar.discovery import cache as dcache
    from stockradar.discovery import download, engine, listings, store
    from stockradar.sources import clinicaltrials, sec

    conn = _open()
    cconn = dcache.connect()
    log = lambda m: print(f"  {m}", flush=True)
    if args.universe:
        counts = listings.build_universe(cconn, log=log)
        print("Seznam firem: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    if args.download:
        print("Stahování cen:", download.run(log=log))
    if not args.no_sources:
        print("SEC EDGAR:", sec.refresh(cconn, log=log))
        print("ClinicalTrials.gov:", clinicaltrials.refresh(cconn, log=log))
    print("GLOBAL DISCOVERY …")
    from stockradar.sources import xtb
    checker = xtb.Checker(cconn)          # žebříček raket na webu jen z nabídky XTB (rozhodnutí uživatele 2026-10-05)
    result = engine.run_discovery(cconn, news_events=args.news, news_winners=args.news_winners, log=log,
                                  xtb_check=checker.check)
    xsum = checker.summary()
    print(f"XTB: {xsum['dotazu']} dotazů na xtb.com, {xsum['z_cache']} z cache, chyb {xsum['chyb']}")
    _note(args, xtb_nedostupne=xsum["nedostupne"])
    run_id = store.save_run(conn, result)
    created, notes = store.record_candidates(conn, cconn, result, run_id)
    rockets, rnotes = store.record_rockets(conn, cconn, result.get("rakety_6m") or {}, run_id)
    export_state(conn, state_dir())
    st = result["statistika"]
    print(f"Běh #{run_id}: {st['firem_s_daty']} firem, {st['zemi']} zemí, {st['oboru']} oborů, "
          f"rakety {st['rakety']}, titulků {st['dokumentu_titulku']}")
    print(f"Do ledgeru zapsáno {len(created)} kandidátů (týden/3 měsíce) a {len(rockets)} predikcí raket na 6 měsíců.")
    for n in notes + rnotes:
        print(f"  ! {n}")
    _note(args, beh=run_id, firem=st["firem_s_daty"], rakety=st["rakety"], do_ledgeru=len(created) + len(rockets))
    _refresh_hub(args, conn, cconn)
    _print_email_today(conn)
    print("Data pro web se obnoví při příštím `update`.")
    return 0


def cmd_smart_money(args) -> int:
    """Smart money: insideři (SEC Form 4), politici (Sněmovna, Senát), 13D/13G, buybacky → test + aktuální signály."""
    from stockradar.discovery import cache as dcache
    from stockradar.smartmoney import report, sources
    from stockradar.smartmoney import store as sm_store
    from stockradar.sources import sec

    conn = _open()
    cconn = dcache.connect()
    log = lambda m: print(f"  {m}", flush=True)
    if not args.no_download:
        print("SEC insider:", sources.fetch_insiders(cconn, log=log))
        today = date.today()
        print("SEC index:", sec.fetch_index(cconn, start=date(2021, 1, 1), end=today, log=log))
        print("SEC buybacky:", sec.fetch_annual(cconn, log=log))
        print("Sněmovna:", sources.fetch_house(cconn, years=[today.year - 1, today.year], log=log))
        senate = sources.fetch_senate(cconn, start=f"01/01/{today.year - 1}", log=log)
        print("Senát:", senate)
        _note(args, senat=senate.get("stav") or "OK", senat_duvod=senate.get("duvod"))
        if senate.get("stav") != "BLOKOVÁNO":
            sources.senate_roles(cconn, start=f"01/01/{today.year - 1}")
    result = report.run(cconn, conn, log=log, csv_dir=db_path().parent)
    run_id = sm_store.save_run(conn, result)
    created, notes = sm_store.record_signals(conn, cconn, result, run_id)
    export_state(conn, state_dir())
    print(f"Běh smart money #{run_id}: {len(result['aktualni']['top'])} signálů, do ledgeru {len(created)}")
    for n in notes:
        print(f"  ! {n}")
    _note(args, beh=run_id, signalu=len(result["aktualni"]["top"]), do_ledgeru=len(created))
    _refresh_hub(args, conn, cconn)
    _print_email_today(conn)
    return 0


def cmd_funds(args) -> int:
    """Nejsilnější sázky fondů (SEC 13F, výzkum E4): nové čtvrtletní sady → studie událostí + aktuální seznam."""
    from stockradar.discovery import bestideas
    from stockradar.discovery import cache as dcache
    from stockradar.sources import sec13f

    conn = _open()
    cconn = dcache.connect()
    log = lambda m: print(f"  {m}", flush=True)
    new = 0
    if not args.no_download:
        today = date.today()
        months = [f"{y}{m:02d}" for y in range(2021, today.year + 1) for m in (3, 6, 9, 12) if (y, m) <= (today.year, today.month)]
        print("SEC Fails-to-Deliver (CUSIP → symbol):", sec13f.download_cusip_map(cconn, months, log=log))
        res = sec13f.download(cconn, log=log)
        new = res["baliku"]
        print("SEC 13F:", res)
    last = conn.execute("SELECT run_at FROM fund_runs ORDER BY id DESC LIMIT 1").fetchone()
    if last and not new and not args.force:
        print(f"Žádná nová čtvrtletní sada 13F od posledního běhu ({last[0]}) → studie se nepočítá znovu (--force přepočítá).")
        _note(args, preskoceno=True, duvod="žádná nová sada 13F")
        return 0
    result = bestideas.run(cconn, conn, log=log)
    run_id = bestideas.save_run(conn, result)
    export_state(conn, state_dir())
    cur = result["aktualni"]
    g3 = "G3 G1 u firem < 2 mld. USD"
    g = result["tabulka"][g3]["6m"]
    print(f"Běh fondů #{run_id}: verdikt hlavní hypotézy {result['verdikt']}; malé firmy nad kontrolou {g.get('nad_kontrolou_prumer')} "
          f"(t {g.get('t_mesice')}, Newey-West {result['robustnost'][g3]['t_newey_west']}); "
          f"aktuální sázky na malé firmy k {cur['obdobi']}: {len(cur['seznam'])}")
    _note(args, beh=run_id, verdikt=result["verdikt"], obdobi=cur["obdobi"], akcii=len(cur["seznam"]), novych_sad=new)
    _refresh_hub(args, conn, cconn)
    _print_email_today(conn)
    return 0


def cmd_rakety(args) -> int:
    """Raketový deník: denní snímek trhu → rakety a propady 1 / 5 / 10 / 21 dní → příčina (SEC, AUTO z titulků) →
    co následovalo; denní přehled trhu a sektorů; historická studie jednou týdně. Zápis ověřené příčiny (--pricina)."""
    from stockradar.discovery import cache as dcache
    from stockradar.discovery import diary, market_day, moves, news
    from stockradar.site import write_pohyby_doc

    conn = _open()
    if args.pricina:
        cid = diary.record_cause(conn, args.pricina, code=args.kod, status="NEOVĚŘENO" if args.neovereno else "OVĚŘENO",
                                 summary=args.text, source=args.zdroj, source_url=args.url, published_on=args.datum,
                                 scheduled=None if args.predem is None else bool(args.predem), pre_signals=args.predzvesti)
        export_state(conn, state_dir())
        write_pohyby_doc(conn, web_dir())
        print(f"Příčina #{cid} zapsána k pohybu #{args.pricina}")
        _note(args, pricina=cid)
        _refresh_hub(args, conn, None)
        return 0
    if args.nacvik:                                   # N-28: jen nácvik záložní cesty snímku, nic se neukládá
        res = diary.drill_fallback(diary.reference_closes(conn))
        print("Nácvik zálohy snímku (Yahoo spark):", res)
        _note(args, nacvik=res.get("stav"), nacvik_shoda=res.get("shoda"))
        return 0 if res.get("stav") in ("OK", "PŘESKOČENO") else 1
    cconn = dcache.connect()
    log = lambda m: print(f"  {m}", flush=True)
    reference = diary.reference_closes(conn)          # závěry z Yahoo s datem → ze kterého dne snímek opravdu je
    diary.repair_snapshots(cconn, reference, log=log)
    snap = {"stav": "VYPNUTO"} if args.bez_snimku else diary.take_snapshot(cconn, reference=reference, log=log)
    snap = diary.with_fallback(cconn, snap, reference, log=log)          # N-25: záloha z Yahoo spark při výpadku
    print("Snímek trhu:", snap)
    jumps = diary.refresh_big_jumps(cconn, log=log)   # v0.17.30: skok ≥ 2,9× ze zálohy bez objemu → objem z Yahoo
    if jumps.get("skoku"):
        print("Skoky bez objemu (záloha):", jumps)
    gaps = diary.refresh_missing_days(cconn, log=log)  # v0.17.31: chybějící den mezi snímky → ceny z Yahoo
    if gaps.get("nesouladu"):
        print("Chybějící den mezi snímky:", gaps)
    found, stats = diary.scan(cconn)
    new = diary.record_new(conn, found, today=date.today(), auto=None if args.bez_zprav else news.explain_event,
                           top_auto=args.zpravy, log=log)
    print(f"Řad {stats['rad']}, přeskočeno kvůli splitu / chybě dat {stats['split_nebo_chyba']}, starých {stats['stara_data']};"
          f" raket {stats['raket']}, propadů {stats['propadu']}, nových epizod {len(new)}")
    for r in new[:15]:
        m = {k: v for k, v in r["moves"].items() if v is not None and k in r["okna"]}
        auto = (r.get("auto") or {}).get("hlavni_pricina") or "–"
        print(f"  #{r['id']} {'↑' if r['smer'] > 0 else '↓'} {r['symbol']:<6} {(r['nazev'] or '')[:36]:<36} "
              + " ".join(f"{k} {v * 100:+.0f} %" for k, v in m.items()) + f" · AUTO: {auto}")
    sec_res = {"stav": "VYPNUTO"} if args.bez_sec else moves.attach_sec(conn, cconn, log=log)
    print("Podání u SEC:", sec_res)
    payouts = moves.check_payouts(conn, log=log)          # N-23: výplaty a splity u poklesů ≥ 30 % za den (Yahoo)
    print("Výplaty a splity (N-23):", payouts, "· pozastaveno (formulář 25 / 8-K 3.01):", len(moves.paused_moves(conn)))
    corp = {"stav": "VYPNUTO"} if args.bez_sec else moves.check_corporate_actions(conn, log=log)   # N-27: text podání (stín)
    print("Text příznaků (N-27, stín):", corp, "·", moves.n27_shadow(conn))
    outc = moves.record_outcomes(conn, cconn)
    print("Co následovalo (5 / 20 / 60 dní):", outc)
    brief = market_day.run(conn, cconn, fetch=None if args.bez_zprav else news.fetch_headlines, log=log)
    print("Přehled trhu a sektorů:", brief)
    study = None if args.bez_historie else moves.history_study(conn, cconn, force=args.historie_znovu, log=log)
    if study:
        g = study["skupiny"]
        print(f"Historická studie: {study['pohybu']} pohybů {study.get('obdobi')}; raket {g.get('rakety', {}).get('pohybu')},"
              f" propadů {g.get('propady', {}).get('pohybu')}")
        for key in ("rakety", "propady"):
            for row in (g.get(key) or {}).get("tabulka", [])[:1] + [r for r in (g.get(key) or {}).get("tabulka", [])
                                                                   if r["skupina"].startswith(("s emisí", "s výsledky", "malé"))]:
                cells = ", ".join(f"{h}: {row[h]['median_proti_trhu']:+.1f} % proti trhu, dál {row[h]['pokracovalo'] * 100:.0f} %"
                                  for h in ("5d", "20d", "60d") if row.get(h, {}).get("median_proti_trhu") is not None)
                print(f"  {key} · {row['skupina']} ({row['pohybu']}): {cells}")
    else:
        print("Historická studie: beze změny (přepočet jednou týdně, --historie-znovu vynutí)")
    export_state(conn, state_dir())
    size = write_pohyby_doc(conn, web_dir())
    print(f"Web stav_pohyby.json: {size // 1024} kB")
    _note(args, raket=stats["raket"], propadu=stats["propadu"], novych=len(new), snimek=snap.get("stav"),
          zaloha=(snap.get("zaloha") or {}).get("stav"),
          split=stats["split_nebo_chyba"], sec=sec_res.get("zapsano"), sec_dotazu=sec_res.get("dotazu"),
          vysledku=outc.get("zapsano"), prehled=brief.get("stav"), studie=bool(study),
          vyplaty_chyba_dat=payouts.get("chyba_dat"), pozastaveno=len(moves.paused_moves(conn)),
          n27_dotazu=corp.get("dotazu"), chybejici_den=gaps.get("doplneno"))
    _refresh_hub(args, conn, cconn)
    _print_email_today(conn)
    return 0


def cmd_signals(args) -> int:
    """Signální engine na 14 dní: karta pravděpodobností, důvěra, NEVÍM; zamčený test jen jednou na konfiguraci."""
    from stockradar.discovery import cache as dcache
    from stockradar.signals import model as sm_model
    from stockradar.signals import run as srun
    from stockradar.signals import store as sstore
    from stockradar.site import write_signals_doc
    from stockradar.smartmoney import current

    conn = _open()
    cconn = dcache.connect()
    log = lambda m: print(f"  {m}", flush=True)
    age = _spy_age(conn)
    if age is None or age > 7:            # trh, drift a vyhodnocení stojí na S&P 500 (pád 2026-10-23 bez SPY)
        print(f"Signály BLOKOVÁNO: ceny S&P 500 (SPY) {'chybí' if age is None else f'jsou {age} dní staré'}"
              " — nejdřív `python -m stockradar ceny` (nebo `update`); nic se nezapsalo.")
        _note(args, blokovano="chybí ceny S&P 500")
        return 1
    if not args.force:                    # neopakovat výpočet bez důvodu (stejná data, stejná verze, žádný nový vstup)
        from stockradar.hub.registry import signals_unchanged
        why = signals_unchanged(conn, cconn, srun.MODELS)
        if why:
            print(f"Signály PŘESKOČENY: {why}. Přepočet vynutíš přepínačem --force.")
            _note(args, preskoceno=why)
            return 0
    recent = None
    if not args.no_download:
        try:   # čtvrtletní sady SEC končí s odstupem → čerstvé nákupy insiderů z openinsider (sekundární přehled Form 4)
            from datetime import date as _date
            last = cconn.execute("SELECT MAX(filing_date) FROM insider_tx").fetchone()[0]
            start = _date.fromisoformat(last) if last else _date.today().replace(day=1)
            recent = current.fetch_purchases_between(start, _date.today(), log=log)
            print(f"openinsider: {len(recent)} nákupů od {start}")
        except Exception as exc:
            print(f"openinsider nedostupný: {exc}")
    if not args.no_download:              # ceny komodit pro kauzální znaky modelu na 6 měsíců (Yahoo, zdarma)
        from stockradar.causal import data as cdata
        cdata.download(cconn, log=log)
    from stockradar.sources import xtb
    checker = xtb.Checker(cconn)          # do žebříčku jen akcie z nabídky XTB (rozhodnutí uživatele 2026-10-05)
    res = srun.run(cconn, conn, log=log, with_news=not args.no_news, recent_insiders=recent, workers=args.workers,
                   xtb_check=checker.check)
    data = res.pop("_data")
    xsum = checker.summary()
    print(f"XTB: {xsum['dotazu']} dotazů na xtb.com, {xsum['z_cache']} z cache, {xsum['z_cache_starsi']} ze staršího"
          f" ověření, chyb {xsum['chyb']}" + (" — XTB NEDOSTUPNÉ, firmy bez dřívějšího ověření neověřeny" if xsum["nedostupne"] else ""))
    evaluated = sstore.evaluate_forecasts(conn, data)
    runs = {}
    for name, r in res["modely"].items():
        r["vysledky_karet"] = sstore.scorecard(conn, r["obchodnich_dni"])
        r["nove_vyhodnoceno"] = len(evaluated)
        r = srun.clean(r)
        run_id = sstore.save_run(conn, r, name, r["konfigurace"])
        ids = sstore.save_forecasts(conn, run_id, r["karty"])
        runs[name] = run_id
        d = r["dnes"]["rozhodnuti"]
        t = r["zamceny_test"]
        print(f"{name} (běh #{run_id}): {len(ids)} nových karet; dnes RŮST {d['RŮST']}, POKLES {d['POKLES']},"
              f" NEVÍM {d['NEVÍM']}; zamčený test ({t.get('_stav')}): AUC růst {t.get('up5', {}).get('auc')},"
              f" pokles {t.get('down5', {}).get('auc')}")
    export_state(conn, state_dir())
    sizes = write_signals_doc(conn, web_dir())
    print(f"Vyhodnoceno dřívějších karet: {len(evaluated)}; web: " + ", ".join(f"{k} {v // 1024} kB" for k, v in sizes.items()))
    _print_live_calibration(conn)
    _note(args, behy=runs, vyhodnoceno=len(evaluated), xtb_dotazu=xsum["dotazu"], xtb_nedostupne=xsum["nedostupne"])
    _refresh_hub(args, conn, cconn)
    _print_email_today(conn)
    return 0


def cmd_causal(args) -> int:
    """Kauzální radar: komodity → citlivost oborů → test řetězců (zamčený jednou) → události → karty → web."""
    from datetime import date as _date

    from stockradar.causal import chains, data as cdata, events, memo, radar
    from stockradar.causal import store as cstore
    from stockradar.discovery import cache as dcache
    from stockradar.signals import model as sm
    from stockradar.site import write_causal_doc
    from stockradar.sources import xtb

    conn = _open()
    cconn = dcache.connect()
    log = lambda m: print(f"  {m}", flush=True)
    if not args.no_download:
        cdata.download(cconn, log=log)
    comm = cdata.load(cconn)
    ex, data_end, from_memo = memo.load_or_build(cconn, log=log)     # ceny akcií se mění týdně → většinou z paměti
    if not data_end:                      # prázdná cache (nový server, v0.16.0): bez cen akcií nic nepočítat ani nezapisovat
        print("Kauzální radar BLOKOVÁNO: v cache objevování nejsou ceny akcií (nejdřív `discover --download`);"
              " test řetězců se nezapsal, karty ani predikce nevznikly.")
        _note(args, blokovano="chybí ceny akcií v cache")
        return 1
    weekly = ex.weekly
    periods = {"UCENI": (0, sm.TRAIN_END), "VALIDACE": sm.VAL, "TEST": sm.TEST}
    st = chains.study(ex, periods, log=log)
    reg = cstore.record_study(conn, st, periods)
    today = _date.fromordinal(data_end)
    gd_error = None
    try:
        gd = events.gdacs(_date.today())
    except Exception as exc:
        log(f"GDACS nedostupný: {exc}")
        gd, gd_error = [], str(exc)[:160]
    links = events.link_gdacs(gd)
    pulses = {} if args.no_news else {c: events.news_pulse(c, _date.today()) for c in comm}
    secs = [dict(r) for r in cconn.execute("SELECT symbol, name, industry, market_cap_usd FROM securities"
                                           " WHERE symbol NOT LIKE '%.%'")]
    checker = xtb.Checker(cconn)
    hist: dict[str, list[int]] = {}
    seen_days = {_date.today().isoformat()}                 # jeden běh za den, dnešní běhy se do základu nepočítají
    for r in conn.execute("SELECT run_at, result_json FROM causal_runs ORDER BY id DESC LIMIT 200"):
        if r[0][:10] in seen_days:
            continue
        seen_days.add(r[0][:10])
        for cid, n in (json.loads(r[1]).get("pulsy") or {}).items():     # počty zpráv u VŠECH komodit, ne jen karet
            if n is not None:
                hist.setdefault(cid, []).append(n)
        if len(seen_days) > 31:
            break
    res = radar.build(ex, comm, today, gdacs_links=links, pulses=pulses, securities=secs, study=st,
                      xtb_check=checker.check, pulse_history=hist, as_of=_date.today())
    res["test_retezcu"] = reg
    res["pulsy"] = {c: p.get("pribehu_7d") for c, p in pulses.items()}
    res["gdacs"] = {"udalosti": len(gd), "navazane_komodity": sorted(links)} | ({"chyba": gd_error} if gd_error else {})
    evaluated = cstore.evaluate(conn, weekly)
    res["vysledky"] = cstore.scorecard(conn)
    run_id = cstore.save_run(conn, res)
    ids = cstore.save_forecasts(conn, run_id, res)
    export_state(conn, state_dir())
    size = write_causal_doc(conn, web_dir())
    t = (reg.get("zamceny_test") or {}).get("empiricke") or {}
    print(f"Kauzální radar (běh #{run_id}): karet {len(res['karty'])}, příležitostí {len(res['prilezitosti'])}, "
          f"nových predikcí {len(ids)}, vyhodnoceno {len(evaluated)}; GDACS {len(gd)} výstrah; "
          f"test řetězců za 13 týdnů {(t.get('13t') or {}).get('prumer')} (t {(t.get('13t') or {}).get('t')}); web {size // 1024} kB")
    _note(args, beh=run_id, karet=len(res["karty"]), prilezitosti=len(res["prilezitosti"]), predikci=len(ids),
          vyhodnoceno=len(evaluated), rady_z_pameti=from_memo, gdacs=gd_error or len(gd),
          xtb_nedostupne=checker.summary()["nedostupne"])
    _refresh_hub(args, conn, cconn)
    _print_email_today(conn)
    return 0


def cmd_hub(args) -> int:
    """Centrum: důkazy ze všech modulů → spolehlivost rolí → pohled na firmu, rozpory, kontroly → paměť + web."""
    conn = _open(create=False)
    _refresh_hub(args, conn)
    from stockradar.hub import integrate
    last = integrate.last_run(conn)
    if last:
        summ = last[1]
        for c in summ.get("kontroly", []):
            print(f"  [{c['uroven']}] {c['text']}")
        for z in (summ.get("zmeny") or [])[:15]:
            print(f"  změna: {z['ticker']} {z['z']} → {z['na']}")
    if args.firma:
        from stockradar.discovery import cache as dcache
        res = integrate.build(conn, dcache.connect(), utcnow().date())
        for tic in [t.strip().upper() for t in args.firma.split(",")]:
            d = next((x for x in res["firmy"] if x["ticker"] == tic), None)
            if d is None:
                print(f"\n{tic}: žádný modul o firmě nic neříká")
                continue
            print(f"\n{tic} {d['nazev'] or ''} — {d['souhrn']}")
            for line in d["retez"]:
                print(f"   · {line}")
            for r in d["rozpory"]:
                print(f"   ROZPOR: {r}")
            for l in d["pouceni"]:
                print(f"   POUČENÍ {l['klic']}: {l['bod']}")
            for k in d["kontrola"]:
                print(f"   KONTROLA: {k}")
            if d["poradi"]:
                print("   Pořadí v modelech: " + ", ".join(f"{m} {p}" for m, p in d["poradi"].items()))
    return 0


def cmd_system(args) -> int:
    """Celý systém na jedné obrazovce: moduly a jejich stavy, zdroje, spolehlivost rolí, deník, poslední centrum."""
    from stockradar.discovery import cache as dcache
    from stockradar.hub import feedback, integrate, registry

    conn = _open(create=False)
    cconn = dcache.connect()
    rel = feedback.reliability(conn)
    ov = registry.overview(conn, cconn, rel)
    print(f"SYSTÉM v{__version__} (schema v{schema_version(conn)}) — " + ", ".join(f"{k} {v}" for k, v in ov["pocty"].items()))
    print()
    print(_table(["Modul", "Stav", "Příkaz", "Poslední výstup", "Proč"],
                 [[m["nazev"][:44], m["stav"], m["prikaz"][:26], (m.get("posledni") or "–")[:16], m["duvod"][:90]]
                  for m in ov["moduly"]]))
    print()
    print(_table(["Zdroj", "Stav", "Detail"], [[z["zdroj"], z["stav"], z["detail"][:100]] for z in ov["zdroje"]]))
    print()
    print(_table(["Role modulu", "Stav", "Přísně (t≥3, BY)", "Váha", "t", "Důkaz", "Živě (n/týdnů)"],
                 [[r["nazev"][:46], r["stav"], (r.get("prisne") or {}).get("stav", "–"), r["vaha"], r["t"], r["typ"][:38],
                   f"{r['zive']['n']}/{r['zive']['tydnu']}"] for r in rel.values()]))
    print()
    last = integrate.last_run(conn)
    if last:
        s = last[1]
        print(f"CENTRUM (běh #{last[0]}, {s['den']}): " + ", ".join(f"{k} {v}" for k, v in s["pocty"].items()))
        for c in s.get("kontroly", []):
            print(f"  [{c['uroven']}] {c['text']}")
    else:
        print("CENTRUM: zatím neběželo (python -m stockradar hub)")
    print()
    print("DENÍK (posledních 10 běhů)")
    rows = [[j["id"], j["prikaz"], j["zacatek"][:16], j["trvani_s"], j["stav"], (j["chyba"] or json.dumps(j["souhrn"], ensure_ascii=False))[:80]]
            for j in ov["denik"][:10]]
    print(_table(["#", "Příkaz", "Začátek (UTC)", "s", "Stav", "Souhrn / chyba"], rows) if rows else "(prázdný — deník se plní od v0.10.0)")
    return 0


def cmd_research(args) -> int:
    """Ruční výzkum jako trvalý důkaz (se zdrojem a platností). Bez --entita jen vypíše platné záznamy."""
    from stockradar.hub.evidence import add_research

    conn = _open(create=False)
    if args.entita:
        ids = [add_research(conn, entity_type=args.typ, entity=e.strip(), kind=args.druh, direction=args.smer,
                            horizon_days=args.horizont, summary=args.text, source=args.zdroj, source_url=args.url,
                            published_on=args.datum, valid_until=args.platnost,
                            status="NEOVĚŘENO" if args.neovereno else "OVĚŘENO")
               for e in args.entita.split(",") if e.strip()]
        export_state(conn, state_dir())
        print(f"Zapsáno {len(ids)} záznamů výzkumu: #{', #'.join(map(str, ids))}")
        _note(args, zapsano=ids)
        _refresh_hub(args, conn)
        return 0
    today = utcnow().date().isoformat()
    rows = [[r["id"], r["entity_type"], r["entity"], r["kind"], r["direction"], r["published_on"], r["valid_until"], r["status"],
             r["summary"][:70]] for r in conn.execute("SELECT * FROM research_evidence WHERE valid_until >= ? ORDER BY id", (today,))]
    print(_table(["#", "Typ", "Entita", "Druh", "Směr", "Zveřejněno", "Platí do", "Stav", "Shrnutí"], rows) if rows
          else "Žádný platný ruční výzkum.")
    return 0


def cmd_email(args) -> int:
    from stockradar.contact import email, usage_summary
    conn = _open(create=False)
    summ = usage_summary(conn, days=args.days)
    print("E-mail: " + ("nastaven (data/kontakt.txt nebo STOCKRADAR_CONTACT_EMAIL)" if email() else "NENASTAVEN"))
    print("Posílá se jen na: " + ", ".join(summ["povolene_servery"]))
    print(f"Celkem od začátku: {summ['celkem_od_zacatku']} dotazů")
    rows = [[r["day"], r["host"], r["purpose"], r["requests"], r["first_at"][11:16], r["last_at"][11:16]]
            for r in summ["detail"]]
    print(_table(["Den", "Server", "Účel", "Dotazů", "Od (UTC)", "Do (UTC)"], rows) if rows else "(za období nepoužit)")
    return 0


def cmd_otisk(args) -> int:
    """Otisk běhu pro srovnání souběhu GitHub × Claude (N-13) — GitHub ho ukládá do zprávy běhu."""
    from pathlib import Path
    from stockradar import provoz
    conn = _open(create=False)
    fp = provoz.fingerprint(conn, web_dir())
    out = Path(args.ven) if args.ven else None
    text = json.dumps(fp, ensure_ascii=False, indent=1)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
        print(f"Otisk běhu: {out} (den dat {fp['den_dat']}, predikcí {len(fp['predikce'])}, vyhodnocení"
              f" {len(fp['vyhodnoceni'])}, karet {len(fp['karty'])})")
    else:
        print(text)
    return 0


def cmd_porovnani(args) -> int:
    """Srovnání poslední zprávy GitHubu s naším stavem podle kritérií N-13 (jen čte větev provoz-zprava)."""
    from pathlib import Path
    from stockradar import provoz
    from stockradar.config import PROJECT_ROOT
    conn = _open(create=False)
    gh = provoz.fetch_github(PROJECT_ROOT)
    if gh is None:
        print("Zpráva GitHubu zatím nemá otisk běhu (otisk.json) — srovnání až po prvním běhu s v0.17.3.")
        _note(args, stav="BEZ OTISKU")
        return 0
    cl = provoz.fingerprint(conn, web_dir(), day=gh.get("den"))
    res = provoz.compare(gh, cl)
    md = provoz.report_md(res, gh, cl)
    out = Path(args.ven) if args.ven else PROJECT_ROOT / "docs" / "provoz" / f"srovnani_{gh.get('den')}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(md)
    print(f"Uloženo: {out}")
    _note(args, splneno=res["splneno"], problemy=len(res["problemy"]), den=gh.get("den"))
    return 0


def cmd_diag(args) -> int:
    from stockradar.diag import run_checks, to_json, worst
    from stockradar.discovery import cache as dcache

    conn = _open(create=False)
    checks = run_checks(conn, state_dir=state_dir(), web_dir=web_dir(), cache_conn=dcache.connect())
    if args.json:
        print(to_json(checks))
    else:
        print(_table(["Úroveň", "Kontrola", "Detail"], [[c["uroven"], c["kontrola"], c["detail"]] for c in checks]))
        print(f"\nCelkově: {worst(checks)}")
    _note(args, celkove=worst(checks), chyby=[c["kontrola"] for c in checks if c["uroven"] == "CHYBA"],
          varovani=[c["kontrola"] for c in checks if c["uroven"] == "VAROVÁNÍ"])
    return 1 if worst(checks) == "CHYBA" else 0


def cmd_status(args) -> int:
    conn = _open(create=False)
    now = utcnow()
    print(f"GLOBAL FUTURE WINNERS / STOCK RADAR  v{__version__}  (schema v{schema_version(conn)})")
    print(f"Čas: {to_iso(now)}  DB: {db_path()}")
    print()
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
    print("Záznamy: " + ", ".join(f"{t}={n}" for t, n in counts.items()))
    pending = unexported_tables(conn, state_dir())
    if pending:
        print(f"POZOR: neexportované změny v {', '.join(pending)} — spusť `python -m stockradar export`")
    print()

    rows = []
    for c in conn.execute("SELECT * FROM companies ORDER BY radar_status, name"):
        listings = conn.execute("SELECT * FROM listings WHERE company_id = ? AND valid_to IS NULL ORDER BY id",
                                (c["id"],)).fetchall()
        if not listings:
            rows.append([c["name"], "—", c["country"], label(c["radar_status"]), label(c["category"]),
                         label(c["verdict"]), "NEOVĚŘENO"])
        for l in listings:
            xtb = latest_xtb_check(conn, l["id"], as_of=now)
            if xtb is None:
                xtb_text = "NEOVĚŘENO"
            else:
                xtb_text = label(xtb["status"]) + (f" ({xtb['instruments']})" if xtb["instruments"] else "")
                if now - parse_iso(xtb["checked_at"]) > XTB_CHECK_MAX_AGE:
                    xtb_text += " — kontrola zastaralá"
            rows.append([c["name"], f"{l['ticker']}:{l['exchange']}", c["country"], label(c["radar_status"]),
                         label(c["category"]), label(c["verdict"]), xtb_text])
    print("FIRMY NA RADARU")
    print(_table(["Firma", "Listing", "Země", "Radar", "Kat.", "Verdikt", "XTB"], rows) if rows else "(žádné)")
    print()

    soon = upcoming_catalysts(conn, today=now.date(), within_days=args.days)
    print(f"KATALYZÁTORY V PŘÍŠTÍCH {args.days} DNECH")
    if soon:
        print(_table(["Firma", "Typ", "Datum", "Popis"],
                     [[k["company_name"], k["type_code"], date_text(k), k["description"]] for k in soon]))
    else:
        print("(žádné zapsané)")
    print()

    week_ago = to_iso(now - timedelta(days=7))
    changes = conn.execute(
        "SELECT s.*, c.name FROM status_changes s JOIN companies c ON c.id = s.company_id"
        " WHERE s.changed_at >= ? ORDER BY s.changed_at DESC, s.id DESC", (week_ago,)).fetchall()
    print("ZMĚNY VERDIKTŮ ZA 7 DNÍ")
    if changes:
        print(_table(["Kdy", "Firma", "Pole", "Původně", "Nově", "Důvod"],
                     [[s["changed_at"], s["name"], s["field"], label(s["old_value"]), label(s["new_value"]),
                       s["reason"]] for s in changes]))
    else:
        print("(žádné)")
    print()
    main_pick = conn.execute(
        "SELECT p.made_at, l.ticker FROM predictions p JOIN listings l ON l.id = p.listing_id"
        " WHERE p.is_main_pick = 1 AND p.mode = 'LIVE' ORDER BY p.made_at DESC LIMIT 1").fetchone()
    print("POSLEDNÍ MAIN PICK: " + (f"{main_pick['ticker']} ({main_pick['made_at']})" if main_pick else "ŽÁDNÝ"))
    return 0


def cmd_ledger(args) -> int:
    conn = _open(create=False)
    rows = register_rows(conn)
    if not rows:
        print("Prediction ledger je prázdný — zatím nebyla zapsána žádná predikce.")
        return 0
    print("REGISTER (§28) — predikce")
    print(_table(
        ["#", "Ticker", "Datum nalezení", "Cena", "Market cap", "Katalyzátor", "Datum", "SETUP", "Rocket",
         "Verdikt", "XTB", "Data"],
        [[r["id"], r["ticker"], r["made_at"][:10], f"{r['price']:g} {r['currency']}", _fmt_num(r["market_cap"]),
          r["catalyst_text"], r["catalyst_date_text"], r["score_overall_setup"], r["score_rocket"],
          label(r["verdict"]) + (" ★MAIN" if r["is_main_pick"] else ""), label(r["xtb_status"]),
          freshness_label(r["price_freshness"]) + (" BACKTEST" if r["mode"] == "BACKTEST" else "")]
         for r in rows]))
    print()
    print("REGISTER (§28) — vyhodnocení")
    print(_table(
        ["#", "Ticker", "Cena při predikci", "+7d", "+14d", "+30d", "Max", "Min", "Výsledek"],
        [[r["id"], r["ticker"], f"{r['price']:g}", r["price_7d"], r["price_14d"], r["price_30d"],
          r["period_max"], r["period_min"], label(r["result"]) if r["result"] else "čeká"] for r in rows]))
    return 0


def cmd_lessons(args) -> int:
    conn = _open(create=False)
    rows = conn.execute("SELECT * FROM lessons ORDER BY id").fetchall()
    if not rows:
        print("Žádná poučení. Případy z §31 založíš: python -m stockradar seed-lessons")
        return 0
    for r in rows:
        print(f"[{r['outcome_type']}] {r['title']}")
        for item in json.loads(r["lessons_json"]):
            print(f"   - {item}")
        if r["model_correction"]:
            print(f"   Oprava modelu: {r['model_correction']}")
        print(f"   Zdroj: {r['source']}")
        print()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stockradar", description="Global Future Winners / Stock Radar")
    parser.add_argument("--version", action="version", version=f"stockradar {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="vytvoří DB (obnoví ze state/, pokud existuje)").set_defaults(func=cmd_init)
    sub.add_parser("restore", help="smaže pracovní DB a sestaví ji znovu ze state/").set_defaults(func=cmd_restore)
    sub.add_parser("export", help="zapíše DB do state/ (pak commit)").set_defaults(func=cmd_export)
    sub.add_parser("seed-lessons", help="založí učební případy z §31").set_defaults(func=cmd_seed_lessons)
    p_status = sub.add_parser("status", help="přehled radaru, katalyzátorů a změn")
    p_status.add_argument("--days", type=int, default=45, help="horizont katalyzátorů (default 45 dní, §1)")
    p_status.set_defaults(func=cmd_status)
    sub.add_parser("ledger", help="historický register predikcí (§28)").set_defaults(func=cmd_ledger)
    sub.add_parser("kalibrace", help="živá kalibrace karet a pokrytí intervalu (experiment N-5)").set_defaults(func=cmd_kalibrace)
    sub.add_parser("update", help="denní běh: ceny, vyhodnocení, učení, predikce, web (§54)").set_defaults(
        func=cmd_update)
    p_disc = sub.add_parser("discover", help="globální objevování vítězů, vzorů a sektorů (Growth Engine)")
    p_disc.add_argument("--universe", action="store_true", help="znovu stáhnout seznamy firem (USA, ASX, JPX, Wikipedie)")
    p_disc.add_argument("--download", action="store_true", help="stáhnout/obnovit historii cen (dlouhé, ~1 h)")
    p_disc.add_argument("--news", type=int, default=120, help="kolik raket vysvětlit ze zpráv")
    p_disc.add_argument("--news-winners", type=int, default=40, help="kolik dnešních vítězů vysvětlit ze zpráv")
    p_disc.add_argument("--no-sources", action="store_true", help="neobnovovat SEC a ClinicalTrials.gov")
    p_disc.set_defaults(func=cmd_discover)
    sub.add_parser("lessons", help="učební případy a poučení (§30, §31)").set_defaults(func=cmd_lessons)
    sub.add_parser("sources", help="obnoví SEC EDGAR a ClinicalTrials.gov (cache objevování)").set_defaults(func=cmd_sources)
    p_sm = sub.add_parser("smart-money", help="nákupy insiderů, politiků, velké podíly a buybacky: test + signály")
    p_sm.add_argument("--no-download", action="store_true", help="nestahovat nová data (jen analýza)")
    p_sm.set_defaults(func=cmd_smart_money)
    p_ce = sub.add_parser("ceny", help="jen ceny sledovaných firem, S&P 500 a kurzů (bez učení a predikcí)")
    p_ce.add_argument("--jen-kdyz-chybi", action="store_true", help="stáhnout jen, když SPY chybí nebo je starší 4 dnů")
    p_ce.set_defaults(func=cmd_ceny)
    p_rk = sub.add_parser("rakety", help="raketový deník: rakety a propady 1 / 5 / 10 / 21 dní, příčiny (SEC, titulky, ručně), co následovalo, přehled trhu")
    p_rk.add_argument("--bez-snimku", action="store_true", help="nestahovat denní snímek Nasdaq")
    p_rk.add_argument("--nacvik", action="store_true", help="jen nácvik záložní cesty snímku (1 dotaz Yahoo spark, N-28)")
    p_rk.add_argument("--bez-zprav", action="store_true", help="bez automatické příčiny z titulků")
    p_rk.add_argument("--zpravy", type=int, default=30, help="u kolika největších nových pohybů hledat titulky (výchozí 30)")
    p_rk.add_argument("--bez-sec", action="store_true", help="bez dotazů na podání u SEC")
    p_rk.add_argument("--bez-historie", action="store_true", help="bez týdenní historické studie")
    p_rk.add_argument("--historie-znovu", action="store_true", help="přepočítat historickou studii hned")
    p_rk.add_argument("--pricina", type=int, default=None, help="ID pohybu (rakety / propadu), ke kterému se zapisuje ověřená příčina")
    p_rk.add_argument("--kod", default=None, help="kód příčiny (FDA, CLINICAL, ACQUISITION, EARNINGS, CONTRACT, FINANCING, LEGAL, DELISTING, …, JINE, CHYBA_DAT)")
    p_rk.add_argument("--predem", type=int, choices=(0, 1), default=None, help="1 = termín byl znám předem, 0 = nebyl")
    p_rk.add_argument("--predzvesti", default=None, help="co bylo vidět předem (fakta)")
    p_rk.add_argument("--text", default=None, help="shrnutí příčiny: FAKT se zdrojem")
    p_rk.add_argument("--zdroj", default=None)
    p_rk.add_argument("--url", default=None, help="https:// primární zdroj (8-K, tisková zpráva, FDA, SEC)")
    p_rk.add_argument("--datum", default=None, help="den zveřejnění zdroje YYYY-MM-DD")
    p_rk.add_argument("--neovereno", action="store_true", help="příčina z neprimárního zdroje / nepotvrzená")
    p_rk.set_defaults(func=cmd_rakety)
    p_fu = sub.add_parser("funds", help="nejsilnější sázky fondů (SEC 13F): nové sady → studie + aktuální seznam")
    p_fu.add_argument("--no-download", action="store_true", help="nestahovat nové sady (jen analýza)")
    p_fu.add_argument("--force", action="store_true", help="přepočítat i bez nové sady (po změně kódu)")
    p_fu.set_defaults(func=cmd_funds)
    p_sig = sub.add_parser("signals", help="signály na 14 dní, 1 měsíc a 6 měsíců: P(+5 %%), P(−5 %%), důvěra, NEVÍM; přísný test")
    p_sig.add_argument("--no-download", action="store_true", help="bez stažení čerstvých nákupů insiderů")
    p_sig.add_argument("--no-news", action="store_true", help="bez titulků (novost a kvalita informací)")
    p_sig.add_argument("--workers", type=int, default=4, help="počet procesů pro učení")
    p_sig.add_argument("--force", action="store_true", help="přepočítat i bez nových dat (jinak se běh přeskočí)")
    p_sig.set_defaults(func=cmd_signals)
    p_cau = sub.add_parser("causal", help="kauzální radar: událost → komodita → obory → firmy (+ test řetězců)")
    p_cau.add_argument("--no-download", action="store_true", help="bez stažení cen komodit")
    p_cau.add_argument("--no-news", action="store_true", help="bez zpráv o narušení (Google News)")
    p_cau.set_defaults(func=cmd_causal)
    p_hub = sub.add_parser("hub", help="centrum: důkazy ze všech modulů, spolehlivost, pohled na firmu, rozpory, kontroly")
    p_hub.add_argument("--firma", default=None, help="vypsat důkazní řetězec firem (např. VLO,MSFT)")
    p_hub.set_defaults(func=cmd_hub)
    sub.add_parser("system", help="stav celého systému: moduly, zdroje, spolehlivost, deník").set_defaults(func=cmd_system)
    p_ot = sub.add_parser("otisk", help="otisk běhu pro srovnání souběhu GitHub × Claude (N-13)")
    p_ot.add_argument("--ven", default=None, help="soubor JSON (jinak výpis)")
    p_ot.set_defaults(func=cmd_otisk)
    p_po = sub.add_parser("porovnani", help="srovná poslední zprávu GitHubu se stavem Claude (N-13)")
    p_po.add_argument("--ven", default=None, help="soubor Markdown (jinak docs/provoz/srovnani_DEN.md)")
    p_po.set_defaults(func=cmd_porovnani)
    p_res = sub.add_parser("research", help="ruční výzkum se zdrojem jako trvalý důkaz (bez --entita jen výpis)")
    p_res.add_argument("--entita", default=None, help="ticker(y) oddělené čárkou, nebo obor / komodita")
    p_res.add_argument("--typ", default="firma", choices=["firma", "obor", "komodita", "trh"])
    p_res.add_argument("--druh", default="kontext", choices=["prilezitost", "riziko", "katalyzator", "kontext"])
    p_res.add_argument("--smer", type=int, default=0, choices=[-1, 0, 1])
    p_res.add_argument("--horizont", type=int, default=90, help="dní")
    p_res.add_argument("--text", default="", help="shrnutí: fakt se zdrojem; úsudek označ jako úsudek")
    p_res.add_argument("--zdroj", default="", help="název zdroje")
    p_res.add_argument("--url", default="", help="https:// adresa zdroje")
    p_res.add_argument("--datum", default=None, help="den zveřejnění YYYY-MM-DD")
    p_res.add_argument("--platnost", default=None, help="platí do YYYY-MM-DD (jinak datum + horizont)")
    p_res.add_argument("--neovereno", action="store_true", help="zdroj je sekundární / fakt není potvrzen")
    p_res.set_defaults(func=cmd_research)
    p_email = sub.add_parser("email", help="kolikrát a kde byl použit e-mail uživatele")
    p_email.add_argument("--days", type=int, default=14)
    p_email.set_defaults(func=cmd_email)
    p_diag = sub.add_parser("diag", help="diagnostika: čerstvost dat, vyhodnocení, uložení, web, e-mail")
    p_diag.add_argument("--json", action="store_true")
    p_diag.set_defaults(func=cmd_diag)
    p_snap = sub.add_parser("snapshot", help="historický snapshot stavu (§53)")
    p_snap.add_argument("--label", default=None)
    p_snap.set_defaults(func=cmd_snapshot)
    return parser


# Příkazy, které se zapisují do deníku (`system_runs`): mění data nebo kontrolují systém. Čistě čtecí příkazy
# (status, ledger, system, email…) a obnova ze state/ se nezapisují — deník nemá měnit stav jen tím, že se díváme.
JOURNALED = {"porovnani", "update", "ceny", "discover", "smart-money", "funds", "rakety", "signals", "causal", "sources", "hub", "research", "diag", "snapshot",
             "seed-lessons"}


def _journal(args, started, status: str, error: str | None = None) -> None:
    if not db_path().exists():
        return
    try:
        from stockradar.hub.registry import record_run
        conn = open_db(db_path())
        params = {k: v for k, v in vars(args).items() if k not in ("func", "journal", "command")}
        record_run(conn, args.command, params, started, status, getattr(args, "journal", {}), error)
        export_state(conn, state_dir())
    except Exception as exc:          # deník nesmí shodit hotovou práci
        print(f"Deník: zápis selhal ({exc})", file=sys.stderr)


class QuietPipe:
    """Standardní výstup, který po zavření roury (`… | head -1`) další text tiše zahodí. Příkaz tak doběhne celý
    a deník běhů nezapíše CHYBU jen proto, že čtenář výstupu skončil dřív (rakety 2026-10-13, hub 2026-10-14)."""

    def __init__(self, inner):
        self.inner, self.broken = inner, False

    def _closed(self) -> None:
        self.broken = True
        try:                                           # ať ani závěrečný flush interpretu nevyhodí chybu
            os.dup2(os.open(os.devnull, os.O_WRONLY), self.inner.fileno())
        except (OSError, ValueError, AttributeError):
            pass

    def write(self, text: str) -> int:
        if not self.broken:
            try:
                return self.inner.write(text)
            except BrokenPipeError:
                self._closed()
        return len(text)

    def flush(self) -> None:
        if not self.broken:
            try:
                self.inner.flush()
            except BrokenPipeError:
                self._closed()

    def __getattr__(self, name):
        return getattr(self.inner, name)


def main(argv: list[str] | None = None) -> int:
    if not isinstance(sys.stdout, QuietPipe):
        sys.stdout = QuietPipe(sys.stdout)
    args = build_parser().parse_args(argv)
    if args.command not in JOURNALED or (args.command == "research" and not args.entita):
        return args.func(args)
    started = utcnow()
    args.journal = {}
    try:
        rc = args.func(args)
    except BaseException as exc:
        _journal(args, started, "CHYBA", f"{type(exc).__name__}: {exc}")
        raise
    status = "PŘESKOČENO" if args.journal.get("preskoceno") else "OK" if rc == 0 else "CHYBA"
    _journal(args, started, status, None if rc == 0 else f"návratový kód {rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
