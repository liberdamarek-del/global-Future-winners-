# PROJECT_STATE — zdroj pravdy projektu (§48)

> **2026-12-06: projekt VYPNUT na pokyn uživatele.** Zastaveny běžící výpočty, vypnuty 3 naplánované rutiny (denní, výzkum, týdenní) a 4 workflow na GitHubu; smazán `data/kontakt.txt`. E-mail 6. 12. před vypnutím: 70× (data.sec.gov 66×, www.sec.gov 4×). Secret `STOCKRADAR_CONTACT_EMAIL` na GitHubu zůstává (proxy nedovolí smazat), nic ho nepoužívá. Rozpracované (neukončené): týdenní běh 5. 12., validace N-38 (U-16), report výzkumu 6. 12.

**Aktualizováno:** 2026-12-06 · **Verze:** v0.17.31 · **Schema DB:** v14 · **Audit:** [docs/AUDIT_2026-10-03.md](docs/AUDIT_2026-10-03.md) · **Smart money:** [docs/SMART_MONEY_2026-10-05.md](docs/SMART_MONEY_2026-10-05.md) · **Signály 14 dní / 1 měsíc + žebříček:** [docs/SIGNALS_2026-10-05.md](docs/SIGNALS_2026-10-05.md) · **Kauzální radar + 6 měsíců:** [docs/CAUSAL_2026-10-06.md](docs/CAUSAL_2026-10-06.md) · **Architektura a propojení:** [docs/ARCHITEKTURA_2026-10-07.md](docs/ARCHITEKTURA_2026-10-07.md) · **Výzkumný deník:** [docs/VYZKUM.md](docs/VYZKUM.md)
**Specifikace:** [docs/MASTER_PROMPT.md](docs/MASTER_PROMPT.md) + [docs/MASTER_PROMPT_GROWTH_ENGINE.md](docs/MASTER_PROMPT_GROWTH_ENGINE.md) · **Web:** viz [web/dashboard.json](web/dashboard.json)

> Nikdy nepředpokládej, že modul funguje jen proto, že ho někdo napsal. Stav HOTOVO = existuje test, který prošel.

---

## Rozhodnutí uživatele (2026-10-02 … 2026-10-07)

- Pouze **bezplatné** zdroje dat.
- **XTB není povinná podmínka** (stav XTB se jen informativně zapisuje).
- Fokus: AI → elektřina → jádro/fúze → palivo → síť, dohody Google a dalších Big Tech, raketový potenciál.
- Web aktualizovaný denně: staré predikce + vyhodnocení, nové predikce, model se sám přeučuje.
- ~~E-mail zatím nikam~~ → 2026-10-03: e-mail smí být použit, pokud pomůže; uživatel musí vědět, kolikrát denně
  a kde. Používá se jen pro SEC EDGAR (www.sec.gov, data.sec.gov), každé použití v `email_usage` + web + denní zpráva.
- 2026-10-03: Claude dělá vše sám a průběžně zlepšuje kód; cíl = předpovědět firmy s růstem desítek až stovek %
  za ~6 měsíců; využít všechny dostupné zdroje; jednodušší web.
- 2026-10-05: hlavní obrazovka = **žebříček TOP 20** v záložkách „Do 14 dní / Do 1 měsíce / Do 6 měsíců“ (jakýkoli
  sektor a země, první = nejsilnější kandidát), detail po rozkliknutí firmy; ostatní analýzy zůstávají sbalené.
- 2026-10-05 (2): v žebříčku **jen akcie, které nabízí XTB** (broker uživatele nemá např. australské a japonské
  akcie); ověřuje se na xtb.com před zařazením. Ledger se nemění (XTB dál není podmínkou predikcí).
- 2026-10-06: kauzální radar (svět → událost → komodita → obory → firmy) a „další Microsoft“ = firma s šancí na
  ~+40 % za 6 měsíců (model SIGNAL_6M). Zpráva [docs/CAUSAL_2026-10-06.md](docs/CAUSAL_2026-10-06.md).
- 2026-10-11: **web ukazuje v každé sekci nejvýš 10 firem** (dřív TOP 20); modely, ledger a centrum dál pracují s TOP 20. Dlouhé záznamy (výsledky predikcí, celý řetězec) prvních 10 + „Zobrazit všech“.
- 2026-10-11: **autonomní režim** — samostatně zkoumat, vytvářet hypotézy, experimentovat, učit se z výsledků a pravidelně hlásit zjištění; deník [docs/VYZKUM.md](docs/VYZKUM.md). Hranice: bez obcházení blokací, bez psaní do veřejných diskusí, zamčené testy jen jednou.
- 2026-10-07: systém = **propojená síť specializovaných částí** (předávají si kontext, kontrolují se, učí se ze zpětné
  vazby), paměť běhů a výsledků, žádné opakované výpočty bez důvodu, stavy HOTOVO/OVĚŘENO, ROZPRACOVÁNO, BLOKOVÁNO,
  NEOVĚŘENO, CHYBA; postup POZOROVAT → POCHOPIT → PROPOJIT → ANALYZOVAT → NAVRHNOUT → IMPLEMENTOVAT → OTESTOVAT →
  VYHODNOTIT. Zpráva [docs/ARCHITEKTURA_2026-10-07.md](docs/ARCHITEKTURA_2026-10-07.md).

- 2026-10-23: **provoz na GitHubu bez Claude** (GitHub Actions + GitHub Pages, [docs/GITHUB_PROVOZ.md](docs/GITHUB_PROVOZ.md)): denní
  běh po–pá a týdenní objevování v sobotu běží samy zdarma, stránka v obyčejném prohlížeči; části s AI (ruční ověřování zpráv,
  zlepšování kódu, výzkum agenta) se vypouštějí; týden souběhu s rutinami Claude (režim `stin` v `provoz/github.json`, GitHub nic
  necommituje), pak rutiny Claude vypnout a režim `ostry`; e-mail pro SEC v secretu GitHubu `STOCKRADAR_CONTACT_EMAIL`.
- 2026-10-23 (2): **analyzovat, proč akcie vyletěly nebo spadly** (i +100 % za den) a proč se hýbal sektor, co po pohybu
  následuje — ne je kupovat; nejdřív projít existující kód a nestavět nic dvakrát (v0.17.0: rozšířený raketový deník).

## Provoz na GitHubu (v0.16.0)

| Položka | Stav |
|---|---|
| Workflows denní / týdenní / testy | OVĚŘENO — denní i týdenní běh na GitHubu prošly (23. 10.); v týdenním chyběly ceny S&P 500 → nic do ledgeru, signály spadly — opraveno v0.17.0 (`ceny`), ověří příští sobota |
| Stránka na GitHub Pages | OVĚŘENO — zapnutá, po každém běhu projde kontrolou v Chromiu |
| Dostupnost zdrojů z GitHubu | OVĚŘENO 23. 10.: Yahoo (13 097 řad), Nasdaq, SEC, ClinicalTrials.gov, Senát (305 výkazů), openinsider, **xtb.com (63 dotazů, 0 chyb)**; Sněmovna NEOVĚŘENO (chyběl `pdftotext`, doplněn v0.17.0); SEC sady Form 4 2026Q2/Q3 v nové složce (opraveno v0.17.0) |
| Režim | `stin` od 2026-10-23 (souběh s rutinami Claude) |

## Stav analýz

| Položka | Stav |
|---|---|
| Firmy na radaru | 46 veřejných firem v 11 článcích řetězce AI → elektřina + Holtec (před IPO) + 9 případů z §31 |
| Dohody Big Tech | 22 se zdrojem (11× Google, 4× Meta, 2× Amazon, 2× Microsoft, 3 ostatní) |
| Katalyzátory | 8 (žádný s ověřeným přesným datem; odhady jako okno) |
| Predikce v ledgeru | 35 živých: #35 SO (energie, update běh #7, 2026-10-05), 5 nových raket na 6 měsíců z běhu objevování #4 (2026-10-05: PNR.AX, 4DX.AX, MGNX, ELS.AX, KOS; ostatní z TOP 10 už v ledgeru byly), 12 smart money z 2026-10-05 (#18–#29; WATCH „lépe než S&P 500 za 6 m“; WIX #19 neplatná — poučení SM-ESPP-FLIP-WIX) a 17 starších: 7 energetických (HPS-A.TO, VST, RR.L, 6501.T, DJT, FLR, NKT; „lépe než S&P 500 za 30 dní“) a 10 raket na 6 měsíců z 2026-10-03 (8338.T, MLX.AX, DSV.TO, PDI.AX, NXL.AX, IRWD, SBC, 010950.KS, 7389.T, 8550.T; cíl +50 % do 2027-04-01) |
| MAIN PICK | ŽÁDNÝ (nikdo nesplnil skóre ≥ 70 a šanci ≥ 55 %) |
| Model | verze vah 3 (2026-10-05: Trend 120 dní 0,68 → 0,58, malá firma 0,13 → 0,05, objem 0,08 → 0,02); původně verze 1; test mimo vzorek (03–09/2026): IC +0,07, TOP 5 porazilo S&P 500 v 45 % případů |
| Učení energetického modelu (N-18; v0.17.8 zavedeno, **v0.17.12 vráceno**) | zkušební týden 2.–6. 11.: denní změna vah 0,006 (kritérium ≤ 0,01 splněno), ale 2 nové verze vah (kritérium ≤ 1 nesplněno; v24 z posunu stejným směrem 3 dny, ne ze šumu) → podle předem daného pravidla zpět `PANEL_PHASES = 1`; kód fází zůstává. Přehrání 20 dní ukázalo menší šum (0,040 → 0,005), o zavedení ale rozhodlo živé kritérium |
| Dny svíček Yahoo (v0.17.9, 2026-11-02) | den svíčky se určuje v časové zóně burzy (`exchangeTimezoneName`), ne dnešním `gmtoffset`. Po konci letního času 1. 11. posunul starý převod všechny letní svíčky futures a měn o den dřív (víkendové dny, chybějící pátky) → nesedělo odečtení přechodu kontraktu (ocel 28. 10. +4,0 % se neodečetlo). Akcie, indexy a VIX nepostižené (ověřeno na 17 symbolech). Komodity znovu staženy, poučení #29 (+ oprava #30) |
| GDACS — identifikace klienta (v0.17.10, 2026-11-03) | firewall GDACS od 3. 11. odmítá falešný prohlížeč „Mozilla/5.0“ (HTML místo JSON → radar bez výstrah, 6 karet místo 16); klient se nově představuje jako automatický skript (bez e-mailu), API odpovídá. Žádné obcházení: skript se přestal vydávat za prohlížeč |
| Deník — ticker po fúzi (v0.17.11, 2026-11-04) | změna názvu ve snímku Nasdaq + skok ceny > 25 % = jiný cenný papír pod stejným tickerem → řada se nepoužije (SUPN 3. 11.: falešný propad −33 % po fúzi s Indivior, výměna 1,5401:1). Na 5 900 řadách zachyceno jen SUPN; poučení #31 |
| Screener Nasdaq — dohled (v0.17.13, 2026-11-07) | `diary.snapshot_lag`: obchodní dny bez platného snímku → zdroj v `system` (CHYBA od 2 dní) a kontrola v `diag` (VAROVÁNÍ 2–4, CHYBA ≥ 5). 5.–6. 11. API vracelo zamrzlé ceny z 5. 11.; deník snese mezeru 7 dní, pak by hlásil stará data |
| Ocel — výrobní země (2026-11-07) | OVĚŘENO z worldsteel, World Steel in Figures 2026 (2025: Čína 52,0 %, Indie 8,9 %, USA 4,4 %, Japonsko 4,4 %, Rusko 3,7 %, Jižní Korea 3,4 %); dříve NEOVĚŘENO |
| Zlato a stříbro — výrobní země (2026-11-21) | OVĚŘENO z USGS MCS 2026 (těžba 2025 odhad): zlato Čína 11,5 %, Rusko 9,4 %, Austrálie 8,5 %, Kanada 6,1 %, USA 4,8 %, Ghana 4,5 %; stříbro Mexiko 24,2 %, Peru 13,8 %, Čína 13,1 %, Bolívie 5,8 %, Chile 5,4 %, Polsko 5,0 %. NEOVĚŘENO zůstávají plyn, měď, sója, káva, kakao, bavlna, pomerančová šťáva |
| Smart money — úpis bez poznámky (v0.17.14, 2026-11-07) | nákup jiného insidera ve stejný den za cenu doložené emise (±0,2 %) = PASIVNÍ úpis, ne nákup na trhu (SBLK: Plakantonaki 15. 9. za 28,27 USD jako Zagariho doložený úpis) |
| Model raket — mřížka panelu (v0.17.15, 2026-11-07) | dny panelu na pevné kalendářní mřížce (`rocket.PANEL_EPOCH`), ne od začátku cache; 7. 11. GitHub × Claude: posun o týden → jiné řazení na validaci → TOP 10 raket 0,0 (signály 1,0). Platí od běhu 14. 11. |
| Deník — korporátní akce (N-23, v0.17.16, 2026-11-10) | pohyby s formulářem 25 / 8-K 3.01 v okně mimo „co následovalo“ do ručního ověření (`moves.paused_moves`, přepínač `FLAG_CORP_ACTIONS`); u poklesů ≥ 30 % za den dotaz na výplaty a splity z Yahoo → CHYBA_DAT (NEOVĚŘENO). Přehrání: zachyceny SUPN, SITC, CDLR (+ ARI), pozastaveny 2 ze 42 ověřených. Živě 4 týdny: každá chyba dat zachycena, falešné pozastavení ≤ 10 % příznaků |
| Deník — výpadek screeneru (v0.17.16, 2026-11-10) | HTTP 403 od screeneru Nasdaq už `rakety` nezastaví (stav BLOKOVÁNO, blokace se neobchází); 10. 11. poprvé 403 |
| Deník — záloha snímku z Yahoo spark (N-25, v0.17.17, 2026-11-11) | při odmítnutí screeneru (403) nebo zastaralých cenách závěry z Yahoo spark pro symboly posledního snímku, uloží se jen den se shodou ≥ 95 % se závěry sledovaných firem; objem NULL → neutrální objem, skok ≥ 2,9× bez objemu vynechán. 11. 11.: 9. a 10. 11. doplněny (97/97, 97/98), 68 nových pohybů. Přepínač `diary.SPARK_FALLBACK` |
| Deník — nácvik zálohy (N-28, v0.17.20, 2026-11-14) | `rakety --nacvik` týdně (1 dotaz spark, 20 firem, nic se neukládá), diag hlídá stáří nácviku (≤ 8 dní) a počet dní ze zálohy; 14. 11. OK 20/20 |
| Výzkum agenta — evidence úkolů (N-22, v0.17.22, 2026-11-16) | `docs/agent_vyzkum/ukoly.json` + diag VAROVÁNÍ u úkolu po termínu; experiment do 14. 12. (≥ 80 % do termínu, žádný > 3 dny bez odložení) |
| Ceny Yahoo — ochrana před odpovědí z mezipaměti (v0.17.23, 2026-11-18) | `yahoo.is_stale` (po konci obchodování +15 min je poslední cena z doby před koncem téhož dne) → v `update_prices` jeden opakovaný dotaz po 5 s; co zůstane, jde do varování běhu. 18. 11.: 40 ze 148 symbolů mělo dopolední svíčku, 24 s rozdílem > 1 % |
| Centrum — rozsah platnosti poučení (N-34, v0.17.24, 2026-11-21) | `lesson_scope` (migrace 0013, jen přidávání): poučení se k firmě přiloží jen, když je PLATI a odpovídá model i řazení role (`hub.integrate.in_scope`, řazení raket z posledního `discovery_runs`); diag VAROVÁNÍ u poučení bez rozsahu nebo se změněným řazením. Audit 21. 11.: #13 a #19 (čisté skóre raket) MIMO_ROZSAH, 8 dalších PLATI, nové #37 k řazení vydrzi_asym. Přiložení mimo rozsah 83 → 0 (celkem 362 → 279) |
| Web — archivní části predikcí (v0.17.25, 2026-11-21) | `site.split_predictions`: nejnovější predikce v `stav/predikce` (≤ 110 kB), starší v `stav/predikce_a1` … (≤ 150 kB, seznam v `archiv`), stránka je spojí; bez limitu 300 predikcí. 21. 11.: 108 kB + 46 kB (dřív 153 kB z 170 kB, limit by padl 28. 11.) |
| Smart money — výpadek openinsider (v0.17.26, 2026-11-22) | dotaz na přehled nákupů 2× s pauzou 15 s; trvalý výpadek = aktuální signály v běhu nejsou, `zdroj_stav` BLOKOVÁNO, studie se dopočítají (GitHub 21. 11.: TimeoutError shodil celý běh). Workflow: `diag … \|\| true`, aby CHYBA nezastavila `otisk.json` (srovnání N-32 za 21. 11. proto chybí) |
| Deník — opožděné výkazy NT (N-29, v0.17.27, 2026-11-23) | index SEC ukládá NT 10-Q / 10-K / 20-F (15 091 podání 2021–2026), skupina „s opožděným výkazem (NT)“ v historické studii. H-R2 nepotvrzena těsně: propady za posledních 12 měsíců, 20 dní, rozdíl −12,5 p. b., t −1,98 (kritérium t ≤ −2); 60 dní popisně −22,9 p. b. (t −5,6). Bez role v centru |
| Kauzální radar — přísnější scénář ze zpráv (v0.17.28, 2026-11-28) | scénář „narušení nabídky“ bez cenového šoku jen s ≥ 2 příběhy z hlavních výrobců a bez týdenního pohybu ceny proti scénáři ≥ 2 σ (podnět: „zlato ↑“ 27. 11. z 1 příběhu z 11 a zlato −9,5 % za týden); ověření výrobci mědi z USGS MCS 2026; zamčený test řetězců beze změny |
| Deník — text příznaků korporátní akce (N-27, v0.17.29, 2026-11-30, stín) | u příznaků N-23 se čte třída cenného papíru ve formuláři 25 a oddíl 3.01 v 8-K (upozornění burzy / jiná třída = nepozastavit); tabulka `corp_action_checks` (migrace 0014); statistiky beze změny, dokud `N27_ACTIVE = False`; popisně na 7 živých příznacích by uvolnil 5 falešných a ponechal AREC a NANO; vyhodnocení na nových příznacích za 4 týdny |
| Deník — chybějící den mezi snímky (v0.17.31, 2026-12-06) | když chybí snímek (nespuštěný běh) a předchozí závěr dalšího snímku nesedí, stáhnou se ceny z Yahoo chart; připojí se jen při potvrzení staré ceny i chybějícího dne (dřív se řada vyřadila jako split: SLGL a SMMT 30. 11.) |
| Deník — skok ze záložního snímku bez objemu (v0.17.30, 2026-12-01) | skok ≥ 2,9× ze zálohy Yahoo spark dostane objem z Yahoo chart a o splitu rozhodne skutečný objem; dřív se takový skok vynechal (30. 11. tak chyběla raketa SLGL +254 %) |
| Energetický radar — TOP 5 (2026-11-02) | test mimo vzorek nyní t −2,12 (úspěšnost 29 %, −5,7 % proti S&P 500) → centrum CHYBA „horší než náhoda“. Není to N-18 (1 i 5 fází dávají 29 %); jde o posun testovacího okna. Přes 5 posunů okna: t −1,18 až −2,12, průměr −1,63, ve všech pod S&P 500 (−1,3 až −5,7 %). Závěr: výhodu nemá, spíš zaostává; hranici −2 překračuje jen jeden posun. Hodnocení se dnes nemění |
| XTB | žebříček jen z nabídky XTB (ověřeno na xtb.com 2026-10-05); ledger bez podmínky XTB, u predikcí v ledgeru se XTB nezapisuje |

## Globální objevování (Growth Engine) — první běh 2026-10-02

| Položka | Stav |
|---|---|
| Rozsah | 13 110 firem v seznamu, 12 158 s historií ≥ 1 rok, 61 zemí, 374 oborů, data 2021-10-04 → 2026-10-02; 22 řad vyřazeno jako chyba dat |
| Rakety | 18 653 týdenních (≥ +30 %), 10 434 měsíčních (≥ +50 %), 13 063 tříměsíčních (≥ +50 %), 4 046 šestiměsíčních (≥ +100 %) |
| Předvídatelnost | Velikost pohybu ANO (AUC 0,87–0,89), směr NE: horní 1 % má i víc propadů a horší medián než trh; asymetrie směrovou výhodu nedala |
| Příčiny | 58 ze 120 největších týdenních raket vysvětleno z titulků (AUTO); udrželo se málo — výjimkou klinická data (3/4) |
| Ručně ověřeno | ABVX (fáze 3, +586 %), SBET (ETH treasury) → lekce MECH-KLINICKA-DATA, MECH-KRYPTO-TREASURY |
| Známé případy po datu tréninku | Nebius horní 2,7 %, CAPR horní 12,5 %, Moderna horní 12 % (5 dní před raketou) |
| Ledger | 0 kandidátů týden/3 měsíce (brána směrové výhody); 10 predikcí raket na 6 měsíců (běh #2) |
| Web dokument `stav/objevy` | 22 kB (výtah; limit kontroly 170 kB kvůli zvětšení na serveru ×1,4–1,5) |

## Model raket na 6 měsíců (v0.4.0, běh objevování #2, 2026-10-03)

| Položka | Stav |
|---|---|
| Cíl | cena během 126 obchodních dní aspoň 2 dny po sobě ≥ +50 %; zrcadlově propad ≤ −33 % |
| Data | panel 352 075 vzorků (každých 14 dní), cena/objem + sektorová vlna + SEC fundamenty a filingy (5 430 US firem) + klinické studie (496 firem) |
| Test mimo vzorek | učení 2022-04..2024-12, test 2025-07..2026-04: všechny akcie raketa 16,7 % / propad 16,0 % / medián +1,8 %; horní 1 % (raketa − propad) 25,1 % / 17,6 % / +0,3 % |
| Přínos SEC + studií | AUC 0,7325 vs 0,7307 jen z ceny — malý |
| Verdikt | mírná výhoda v četnosti raket, ne ve směru → predikce WATCH se šancí na raketu i propad; vyhodnotí je ledger |
| Stabilita (v0.4.1) | šance na raketu v horním 1 % 1,5–2,4× vyšší než u všech akcií ve 3 obdobích (2024-H1, 2025-H1, 2025-H2–2026); medián lepší jen v 2025-H1 |
| Kvalita dat (v0.4.1) | 26 řad s neupraveným reverse splitem se před analýzou upraví (DHY, WCT …) |
| Evidence e-mailu | 2026-10-03: 174 dotazů (první stažení SEC), 2026-10-04: 40 (týdenní obnova); po opravě v0.4.1 týdně ~20 |

## Smart money (v0.5.0, běh #3, 2026-10-05)

| Položka | Stav |
|---|---|
| Data | SEC Form 3/4/5 sady 2021Q4–2026Q1 (32 555 aktivních nákupů insiderů, 1 058 automatických 10b5-1, 347 „koupil a do 10 dní prodal“), Sněmovna 7 771 + Senát 1 248 nákupů, 3 496 × 13D, 31 995 × 13G, 8 511 firmo-let buybacků |
| Metoda | vstup den po zveřejnění; 1 t–12 m; S&P 500 + kontrola ze stejného oboru (pevný výběr); aktivní − pasivní ve stejném měsíci; učení 2021–24 / test 2025–26 |
| Výsledek | opakovatelný vzorec NEPOTVRZEN: insideři po propadu +5,7 % (t 4,9) v učení → −5,1 % (t −2,3) v testu; politici −1,6 % (t −0,7); Pelosi vs QQQ 6 m medián −0,5 %, 48 % porazilo (n 25); 13D −8,0 % (t −4,3); buybacky bez efektu |
| Skóre | test 2025–26: odliší jen nejslabší pětinu (0–20) |
| Signály | 10 ověřených ve Form 4 (SBLK, GRNT, BLX, INR = STŘEDNÍ; NOMD, PRE, CC, KMPR, ELAN, AVBC = NÍZKÁ); žádná VYSOKÁ |
| Web | sekce Smart money, dokument `stav/smartmoney` (~37 kB) |
| Form 4 — úpis (v0.17.7, 2026-10-31) | poznámky Form 4 se čtou: úpis v emisi s kódem P (SBLK 15. 9. 2026, paralelní nabídka v Athénách) = PASIVNÍ, ne aktivní nákup; platí od běhu #8 |
| NEOVĚŘENO | Trump (OGE 278-T jsou skeny), 13F, short interest, oznámení buybacků z 8-K, EPS, zisk opcí |

## Signály na 14 dní (v0.6.0, běhy #1–#2, 2026-10-05)

| Položka | Stav |
|---|---|
| Výstup | karta: P(+5 %), P(−5 %), P(flat), P(lépe než obor), P(±10 %), očekávaný pohyb + rozpětí, důvěra 0–100, RŮST / POKLES / NEVÍM, analogie, katalyzátor, novost a kvalita zpráv, skóre složek |
| Protokol | TRAIN ≤ 2024-06-28 · VALIDATION 2024-07-19…2025-06-27 · LOCKED TEST 2025-07-18…2026-03-27 (jednou, konfigurace `a1b0f2e61e6c56cc`, pokus č. 1) · POST od 2026-04-17 · LIVE `signal_forecasts` |
| Data | 168 586 vzorků = 24 942 nezávislých (týden × obor), 198 týdnů; trh 108 dvoutýdnů |
| Zamčený test | AUC +5 % 0,60 · −5 % 0,69 · ±10 % 0,83 · obor 0,53; RŮST bez výhody (+0,6 %, šum 65 %); POKLES −0,9 % (šum 10 %) |
| Dnes | 3 673 akcií: RŮST 0, POKLES 193, NEVÍM 3 480; trh NEVÍM |
| NEVÍM / NEOVĚŘENO | konsenzus analytiků, short interest, opční toky, zprávy jako prediktor, mechanismy (nestabilní), mispricing (nepotvrzen), akcie mimo USA |

## Žebříček na hlavní stránce (v0.8.0, signály běhy #13–#14, objevování #5, 2026-10-05)

| Horizont | Zdroj | Dnes (data k 2026-10-02) |
|---|---|---|
| Do 14 dní | SIGNAL_14D, TOP 20 z 3 673 US akcií, jen z nabídky XTB | 1. TGTX, 2. KMX, 3. CRH (na XTB jako CRH.UK); prověřeno 21, vyřazen 1 (EOLS); šance +5 % u všech 32 % (základ 23 %); silných signálů RŮST 0; Vistra celkově 370. |
| Do 1 měsíce | SIGNAL_1M (zamčený test: AUC +10 % 0,64, −10 % 0,74; směr nepotvrzen), TOP 20 z nabídky XTB | 1. SND, 2. TGTX, 3. INSW; prověřeno 21, vyřazen 1 (FBRT); šance +10 % 25 % (základ 17 %); Vistra celkově 642. |
| Do 6 měsíců | model raket (celý svět); web: TOP z nabídky XTB, ledger: TOP 10 modelu beze změny | 19 firem (z prvních 151 v pořadí modelu; HBM.TO a HBM = jedna firma): 1. MGNX, 2. KOS, 3. IRWD, 4. Lasertec (6K8.DE), 5. Frontline (FRO.NO); model sám vede PDI.AX, MLX.AX, PNR.AX (XTB je nenabízí) |
| Pravidlo řazení | vybrané na validaci; při shodě šance menší riziko poklesu | průměrný výnos TOP 20 proti týdnu ≈ 0 → vyšší šance na velký růst, ne jistota |

## Kauzální radar a model na 6 měsíců (v0.9.0, 2026-10-06)

| Položka | Stav |
|---|---|
| Komodity | 26 z Yahoo (10/2021–10/2026); cukr Yahoo nevrací; GDELT blokován (HTTP 429) |
| Citlivost | 125 oborů USA × 26 komodit, beta za 78 týdnů jen z minulosti; 456 vazeb s \|t\| ≥ 2 z 3 250 |
| Test řetězců (`b3e10705103a8221`, zamčený test jednou) | v ceně do 4 týdnů +2,9 % (t 3,8); potom 13 týdnů +0,9 % (t 0,5) → bez zpožděné výhody; logika 2.–3. řádu opačný směr (t −2,4) |
| Radar | běhy #1–#5: dnes 10 karet (3 cenové šoky: železná ruda, ocel, dolar; 7 GDACS = sledovat), 2 příležitosti (dolar ↑ → těžaři zlata a kovů ↓, v ceně 75–80 %); predikce jen při shodě dat a logiky |
| SIGNAL_6M (`5703f7e451f2ff54`) | zamčený test: AUC +40 % 0,68, −25 % 0,75; dolní desetina −25 % v 57 % (t −4,0); horní desetina bez výhody |
| Dnes (data k 2026-10-02) | všechny: KOS, ACDC, PUMP, NESR, DK…; velké: DINO, MPC, VLO, TWLO, QXO…; riziko pádu: LWLG, BW, SUNE, FCUV, HUT…; MSFT 2 457. z 3 673 |
| Vzorec uživatele (základna u supportu) | 1 412 případů: medián 3 m +1,5 % vs +2,1 % → bez výhody |
| Firmy u příležitosti (v0.14.1, 2026-10-14) | jen firmy s VLASTNÍ citlivostí na komoditu (beta za 78 týdnů, stejný znak jako obor, \|t\| ≥ 2); dřív největší firmy oboru podle Nasdaq → DRYBULK ukazoval General Dynamics a výletní lodě (RCL, VIK). Teď FRO, SBLK, CDLR; kukuřice → maso žádná firma. Centrum dává důkaz radaru jen těmto firmám (rozpory 15 → 6). v0.14.3: samotné zprávy spustí scénář „narušení nabídky“ jen u hlavních výrobních zemí (zlatý důl v Súdánu → jen SLEDOVAT). v0.15.2: zprávový puls počítá jen titulky, které komoditu zmiňují v tržním nebo výrobním smyslu (cena, důl, nabídka, export, stávka…; název zdroje se nečte) — loď „HMM Platinum“ a kůň „Platinum Attack“ 20. 10. spustily falešnou příležitost platina → těžaři (predikce z běhu #20 zůstává v knize) |
| Přechod kontraktu (v0.17.6, 2026-10-31) | živé karty odečtou skok řady Yahoo `=F` při přechodu na další kontrakt u komodit s ověřeným pravidlem CME (prasata, ocel HRC, železná ruda); prasata −24 % → −14 %, ocel +10 % → +6 % za 4 týdny. Týdenní řady testu řetězců beze změny (otisk `b3e10705103a8221`). Ostatní komodity zatím bez úpravy |

## Propojený systém (v0.10.0, 2026-10-07) — `python -m stockradar system`

| Položka | Stav |
|---|---|
| Moduly (registr) | HOTOVO/OVĚŘENO 3 (signály, smart money, fondy 13F), HOTOVO 4 (ceny, XTB, centrum, vyhodnocení predikcí), NEOVĚŘENO 4 (energie, objevování, kauzální radar, ruční výzkum) |
| Ověřené role mimo vzorek | varování 1 měsíc (t 3,7), varování 6 měsíců (t 4,0), aktivní nákup insiderů (t 2,7 proti podobným akciím), nejsilnější sázka fondu u malé firmy (t 2,6 po korekci; efekt +1,9 % za 6 m, váha nejvýš 0,5) |
| Neověřené role | výběry 14 d / 1 m / 6 m, rakety 6 m, kauzální příležitosti, energetika TOP 5, ruční výzkum |
| Centrum (běh #2) | 151 firem, 307 důkazů: příležitost 103 (téměř vše neověřené), riziko 28, rozpor 7 (DINO, MPC, VLO, DK, ASM, HBM, LAC), nevím 13 |
| Ruční výzkum | #1–#8: G7 uvolňuje až 100 mil. barelů ropy a nafty → tlak na marže rafinérií (DINO, MPC, VLO, PSX, PBF, DK, CVI, PARR), platí do 2027-02-03 |
| Zpětná vazba | 0 vyhodnocených, 236 čeká; první vyhodnocení 2026-10-09; živé výsledky přebijí testy od 30 případů v 6 týdnech |
| Zdroje BLOKOVÁNO | GDELT (HTTP 429), xtb.com (HTTP 403 od 2026-10-11); cukr Yahoo od 2026-10-07 vrací (27 komodit; zamčený test řetězců zůstává z 2026-10-06 podle protokolu) |
| Týden 2026-10-11 | objevování #6 (12 173 firem, 61 zemí, 5 predikcí raket WATCH: SATL, IAU.TO, ANNX, EQ, 8377.T), smart money #4 (10 signálů), signály #18–#20 (data k 2026-10-09), ledger +7 dní: 4 HIT / 2 MISS vůči S&P 500 |

## HOTOVO (ověřeno testy — 216 testů prošlo 2026-10-23)

| Modul | Co dělá | Testy |
|---|---|---|
| `migrations/0001_initial.sql` | Schéma v1, pravidla MASTER PROMPTu v triggerech/CHECK | `tests/unit/*` |
| `migrations/0002_energy_radar.sql` | Řetězec, dohody, cache cen, verze a běhy modelu, benchmark; zrušena DB brána XTB | `test_ledger.py`, `test_universe.py` |
| `db.py`, `companies.py`, `catalysts.py`, `ledger.py`, `lessons.py`, `snapshots.py`, `state_io.py` | Jádro z v0.1.0; ledger nově s benchmarkem (nadvýnos vůči S&P 500) a volitelnou XTB bránou | unit + integrace |
| `sources/yahoo.py`, `ingest.py` | Bezplatné denní ceny, objemy a kurzy (Yahoo chart API), cache `price_bars` | `test_update_pipeline.py` (offline) + ostrý běh 53/53 symbolů |
| `universe.py` | Výzkum: uzly řetězce, firmy, dohody, katalyzátory se zdroji; API pro denní výzkum | `test_universe.py` |
| `model.py` | 9 faktorů, učení vah z historie (IC, bez look-ahead), kalibrace, test mimo vzorek, verze modelu | `test_model.py` |
| `update.py` | Denní běh: ceny → vyhodnocení → učení → skóre → predikce → snapshot → export → web | `test_update_pipeline.py` |
| `site.py` | Data pro web (11 dokumentů `stav/*` včetně `zebricek` a od v0.17.0 `pohyby`, limit 170 kB kvůli serveru; v každé sekci nejvýš 10 firem — `WEB_TOP`) | `test_update_pipeline.py`, `test_discovery_pipeline.py` |
| `web/index.html` | Webový přehled (artifact s db): hlavní stránka = žebříček se záložkami, ostatní v „Další analýzy“ | syntax check; vykreslení desktop/mobil (Playwright); čtení dat ověřeno na úrovni `view` |
| `cli.py` | + `update`, `discover`, `sources`, `email`, `diag` | `tests/end_to_end/test_cli.py` |
| `contact.py`, `migrations/0004` | E-mail jen pro SEC, evidence každého použití (nemazatelná) | `tests/unit/test_sources.py` |
| `sources/sec.py`, `sources/clinicaltrials.py`, `discovery/fundamentals.py` | SEC + ClinicalTrials.gov, znaky k danému dni bez look-ahead | `tests/unit/test_sources.py` |
| `discovery/rocket.py`, `discovery/store.record_rockets` | Model raket na 6 měsíců, test mimo vzorek, ledger, automatické katalyzátory ze studií | `test_rocket.py`, `test_discovery_pipeline.py` |
| `update.evaluate_predictions` | Vyhodnocení raket podle cíle (HIT/MISS/zatím nerozhodnuto) i mimo energetický vesmír | `test_rocket.py` |
| `sources/xtb.py` | Nabídka XTB: symbol na domácí burze, pak jméno firmy (CRH → CRH.UK, Lasertec → 6K8.DE); akcie / CFD / NE; cache `xtb_offer` 30 dní; po 5 chybách sítě stop | `tests/unit/test_xtb.py` (6) |
| `causal/*`, `migrations/0007` | Kauzální radar: komodity, graf řetězců, citlivost bez pohledu do budoucnosti, test řetězců se zamčeným testem, GDACS + zprávy, karty, predikce a vyhodnocení | `tests/unit/test_causal.py` (15) |
| `diag.py` | Diagnostika (čerstvost, zpožděná vyhodnocení, web, e-mail) | `test_cli.py` |
| `signals/*`, `migrations/0006` | Signály na 14 dní a 1 měsíc + žebříček TOP 20: režim, panel, protokol se zamčeným testem, modely podle režimu, kalibrace, důvěra a NEVÍM, analogie, zprávy, mechanismy | `tests/unit/test_signals.py` (14) |
| `hub/*`, `migrations/0008` | Centrum důkazů, spolehlivost rolí, pohled na firmu s rozpory a poučeními, registr modulů a zdrojů, deník běhů, ruční výzkum | `tests/unit/test_hub.py` (10) |
| `causal/memo.py` | Paměť výpočtů (týdenní řady, citlivosti) podle otisku dat; `signals` bez nových dat se přeskočí | `test_hub.py`, ostrý běh (56 s → 0,5 s, shodný výsledek) |
| `smartmoney/*`, `migrations/0005` | Smart money: zdroje (SEC, Sněmovna, Senát), typy transakcí, event study, skóre, aktuální signály ověřené ve Form 4, ledger, web | `tests/unit/test_smartmoney.py` (8) |
| `hub/multitest.py`, `docs/testy_hypotez.jsonl` | Experiment N-1: registr testů hypotéz (592 testů: E1–E4, celá studie smart money, všechna vyhodnocení modelů) + přísné pravidlo (t ≥ 3, BY q ≤ 0,10) vedle stávajícího; 2026-10-15 prošla jen varování 1 m a 6 m, nákup insiderů už ne (q 0,24); vyhodnocení 2027-01-06 | `tests/unit/test_multitest.py` (5) |
| `lessons.py`, `migrations/0013` | Poučení (jen přidávání) a jejich rozsah platnosti PLATI / MIMO_ROZSAH / NAHRAZENO (N-34) | `tests/unit/test_hub.py` |
| `migrations/0014`, `discovery/moves.py` (N-27) | Kontroly textu formuláře 25 a 8-K 3.01 u příznaků korporátní akce (jen přidávání, stín) | `tests/unit/test_moves.py` |
| `discovery/diary.py`, `migrations/0010`, `0012` | Raketový deník: denní snímek Nasdaq, rakety **a propady** 1 / 5 / 10 / 21 dní (v0.17.0) s kontrolou dat (vč. „propad a návrat“ u napůl upravených splitů, v0.14.4), AUTO příčina, ověřené příčiny z primárních zdrojů (`python -m stockradar rakety`) | `tests/unit/test_diary.py` (8), `test_moves.py` |
| `discovery/moves.py`, `sources/sec.py` (submissions) | v0.17.0: podání u SEC ke každému pohybu (typ podání a body 8-K, odkaz), výsledek 5 / 20 / 60 dní proti S&P 500, historická studie 5 let se stejnými pravidly (týdně; výsledky v [docs/VYZKUM.md](docs/VYZKUM.md) E5), shoda AUTO / SEC s ověřenými příčinami; ověřeno během na GitHubu 23. 10. (60 dotazů SEC bez chyby) | `tests/unit/test_moves.py` |
| `discovery/market_day.py` | v0.17.0: denní přehled trhu a sektorů (pohyb vážený hodnotou, šíře, tahouni, komodity s vazbou z kauzálního radaru, titulky AUTO) → `market_days`, web `stav/pohyby` | `tests/unit/test_moves.py` |
| `sources/sec13f.py`, `discovery/bestideas.py`, `migrations/0009` | Fondy 13F (výzkum E4): čtvrtletní sady SEC → nejsilnější sázky správců, studie událostí, aktuální sázky na malé firmy do centra (`python -m stockradar funds`) | `tests/unit/test_sec13f.py` (7), `test_hub.py` |
| `sources/usaspending.py`, `discovery/contracts.py` | Výzkumný nástroj E3: federální zakázky USA → studie událostí (výsledek NEOVĚŘENO, do modelu nezapojeno) | `tests/unit/test_contracts.py` (4) |

## ROZPRACOVÁNO

| Co | Stav |
|---|---|
| Experiment N-13 (od 2026-10-26) | souběh GitHub × Claude: `otisk` (GitHub do zprávy běhu) + `porovnani` (kritéria předem, zpráva docs/provoz/); vyhodnocení po 5 obchodních dnech se stejným dnem dat; o přepnutí rozhoduje uživatel |
| Týden 2026-10-24 | objevování #8: 12 296 firem, 61 zemí; 4 predikce raket (#62 DLXY a #63 FRGT z rozbitých cen → oprava v0.17.1); smart money #6: 10 signálů (PNI = fond → oprava), Senát BLOKOVÁNO (HTTP 403); signály: RŮST 0 ve všech horizontech, POKLES 790 / 640 / 420; kauzální radar #26–27: DRYBULK ↓ → rejdaři ↓ (predikce #36), GDACS CHYBA (vypršení spojení) |
| Denní rutina | `trig_014DLvB7z2E2pdZPBQ9W1WVp`, po–pá 22:47 (Praha): `update` + `causal` (centrum se obnoví samo) + diag + výzkum (`research`) + web (10 dokumentů včetně `stav/prehled`), spouští se do session 01DgCocSAmUmZvDnxF2gb7wH |
| Experiment N-5 (od 2026-10-19) | živá kalibrace karet a pokrytí q20–q80 statické × ACI (`python -m stockradar kalibrace`); start: P(+5 %) 0,30 × skutečně 0,15, pokrytí 43 % (cíl 60 %), 1 týden; 2026-10-24 (2 týdny, 90 karet 14 dní): P(+5 %) 0,30 × skutečně 0,18, Brier 0,163 × základ 0,149 (dovednost −0,09), pokrytí statické 44 % × ACI 56 %; vyhodnocení po 8 a 16 týdnech |
| Živá zpětná vazba | Role se zatím hodnotí jen z testů; první živé výsledky 2026-10-09, spolehlivé po ~30 případech v 6 týdnech |
| Vyhodnocení ručního výzkumu | v0.15.0: směrový výzkum o firmách se po horizontu měří proti S&P 500 (`research_outcomes`, krok v `update`); první horizont končí 2027-02-03, do té doby role VÝZKUM = NEOVĚŘENO |
| Kauzální radar mezi sobotami | VYŘEŠENO 2026-10-11 (v0.11.0): šok komodity z denních cen k dni běhu |
| Denní výzkum agenta + raketový deník | `trig_01TjbvgR2D2sxxoToNXQU3Sr`, každý den 14:13 (Praha): výzkum nových přístupů k agentům → `docs/agent_vyzkum/` (směry, zdroje, návrhy, reporty); raketový deník `python -m stockradar rakety` (v0.13.0) + ověření příčin u 5 největších nových raket |
| Týdenní objevování + zlepšování | `trig_01FbMAHzeDTDMQMvqonAW29k`, sobota 9:41 (Praha): `system` + `discover --universe --download` (+ SEC, studie, rakety) + `smart-money` + `signals` (14 dní, 1 měsíc, 6 měsíců; bez nových cen přeskočí) + `update` + `causal` + `diag` + `hub` + jedno zlepšení kódu s testem + web (10 dokumentů) |
| Učení z ledgeru (H3) | Energetický model se učí z historie cen, ne z vlastních výsledků — plán P2.1 |
| Kroky běhu v `model_runs` (M3) | Ukládají se před koncem běhu |

## BLOKOVÁNO

| Co | Proč | Co je potřeba |
|---|---|---|
| GDELT (světové zprávy) | HTTP 429 ze sdílené adresy serveru | jiný server nebo jiný bezplatný zdroj; zatím Google News RSS |
| xtb.com (nabídka brokera) ze serveru Claude | od 2026-10-11 firewall F5 odmítá dotazy z našeho serveru (HTTP 403); **z GitHubu funguje** (23. 10.: 63 dotazů, 0 chyb) | po přepnutí na režim `ostry` se ověřuje z GitHubu; do té doby poslední známé ověření s datem |
| Tržní kapitalizace mimo USA a data výsledků z Yahoo | `quote`/`quoteSummary` vyžadují crumb, odsud HTTP 401/429 | US firmy: kapitalizace ze SEC (akcie × cena); ostatní odhad z obratu |
| Senát USA (eFD, hlášení obchodů) | od 2026-10-24 HTTP 403 už na úvodní stránce; neobcházíme | používají se dříve stažená hlášení; přehled zdrojů ukazuje BLOKOVÁNO (v0.17.4: stav už nezmizí po 50 dalších bězích) |

## NEOVĚŘENO

| Co | Poznámka |
|---|---|
| Kalibrace pravděpodobností | Energie: spočítaná na stejné historii, na které se model učil → optimistická. Rakety: šance = četnost v testu mimo vzorek (horký trh 2025–26, může přeceňovat). Pravdu ukáže ledger. |
| Klinické studie v historii | Dnešní datum dokončení (look-ahead u 2 znaků) — přínos v testu malý |
| Faktor „Dohoda s Big Tech“ | Na historii IC −0,05 (málo firem s dohodou); model mu váhu snížil na 0,07. |
| Faktor „Katalyzátor do 45 dní“ | Jen 3 historická data — váha je skoro celá apriorní. |
| Růst `state/` | `model_runs` ~16 kB denně; při ~6 MB/rok zvážit kompresi nebo týdenní agregaci. |
| Identita firem §31 | Odvozeno z tickerů. |
| Váhy důvěry v centru | Průhledné pravidlo (t / 4, neověřené 0,1, stará data polovina), ne naučený model. |
| Obor firmy pro kauzální radar | Ze seznamu Nasdaq; občas nepřesný (HF Sinclair = „natural gas distribution“), proto se výzkum rafinérií zapsal po firmách. |
| Federální zakázky USA (E3) | 874 událostí 2021–2026; zakázka ≥ 10 % hodnoty firmy jen 6× → nelze ověřit; žádná skupina se stabilní výhodou ([docs/VYZKUM.md](docs/VYZKUM.md)) |

## DEPRECATED

| Co | Proč |
|---|---|
| DB trigger `predictions_xtb_gate` | Zrušen migrací 0002 na pokyn uživatele (XTB není podmínka). Python brána zůstává volitelná. |
| Tabulky `sec_filings`, `sec_shares`, sloupec `listings.sec_cik` (migrace 0002) | Nikdy nepoužité; SEC data jsou v cache objevování (`data/market_cache.db`). Migrace se nepřepisují. |

---

## Jak se pracuje se stavem

1. `python -m stockradar init` — pracovní DB z `state/` (DB ani cache cen nejsou v gitu); `python -m stockradar system`
   ukáže stav všech modulů, zdrojů, spolehlivost rolí a deník běhů.
2. `python -m stockradar update` — denní běh (stáhne ceny, při prázdné cache 5 let historie); pak `diag`.
3. Výzkum přes Python API (`universe.add_relationship`, `add_tracked_company`, `catalysts.add_catalyst`); zprávy, které
   nejsou dohoda ani katalyzátor, přes `python -m stockradar research --entita … --url …` (fakt a úsudek odděleně).
4. `python -m stockradar status` nesmí hlásit neexportované změny; commit `state/`.
5. Web: zapsat `data/web/stav_*.json` do db dokumentů artifactu (viz `CLAUDE.md`, Denní úloha).
