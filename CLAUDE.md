# Pokyny pro každou novou session (§56, §63, §71)

> **2026-12-06: RADAR VYPNUT rozhodnutím uživatele** („Vypni global radar Stock … Zastav to“). Naplánované rutiny Claude i workflow na GitHubu jsou vypnuté, `data/kontakt.txt` smazán. Nic nespouštěj, nestahuj, nedotazuj weby ani SEC a e-mail nepoužívej, dokud to uživatel výslovně znovu nepovolí.

Projekt: Global Future Winners / Stock Radar. Specifikace: `docs/MASTER_PROMPT.md` (radar katalyzátorů) a
`docs/MASTER_PROMPT_GROWTH_ENGINE.md` (globální objevování vítězů, vzorů a sektorů). Uživatel komunikuje česky.
Webový přehled: artifact v `web/dashboard.json` (stránka `web/index.html`, data v jeho db dokumentech `stav/*`).

## Na začátku každé session — nejdřív stav, pak práce

1. Přečti `PROJECT_STATE.md` (zdroj pravdy) a podle potřeby `ROADMAP.md`, `CHANGELOG.md`.
2. Spusť `python -m stockradar init && python -m stockradar status`, `python -m stockradar ledger` a
   `python -m stockradar system` (moduly, zdroje, spolehlivost rolí, deník běhů — co je ověřené, co selhalo).
3. Pokud stav nejde načíst, řekni to uživateli otevřeně. Nikdy si nevymýšlej předchozí výsledky.

## Rozhodnutí uživatele (2026-10-02, doplněno 2026-10-03)

- Jen **bezplatné** zdroje dat. Placené API nepoužívat.
- **XTB není povinná podmínka** doporučení (stav se jen informativně zapisuje; `config.REQUIRE_XTB_FOR_BUY = False`).
- Fokus: řetězec AI → elektřina → jádro (SMR, palivo) → fúze → síť; dohody Google a dalších Big Tech; raketový potenciál.
- Web se aktualizuje denně, ukazuje staré predikce a jejich vyhodnocení; model se sám přeučuje podle výsledků.
- 2026-10-03: **e-mail smí být použit, pokud pomůže**, ale uživatel musí vědět, kolikrát denně a na jakých stránkách.
  Posílá se jen přes `stockradar.contact.http_get` (povolené jen www.sec.gov a data.sec.gov), každé použití se zapíše
  do `email_usage` (state/) a hlásí se v denní zprávě i na webu. E-mail je jen v `data/kontakt.txt` (mimo git); když
  v novém kontejneru chybí, vytvoř ho z e-mailu účtu uživatele.
- 2026-10-03: uživatel chce, aby Claude dělal vše sám a **průběžně zlepšoval kód** (i bez pokynu), aby uměl předpovědět
  firmy s růstem desítek až stovek procent za ~6 měsíců. Využívej všechny dostupné bezplatné zdroje ve všech sektorech.
  Web má být jednoduchý (rakety, výsledky, energie, model, sektory, zdroje).
- 2026-10-05: **hlavní obrazovka = žebříček**: záložky „Do 14 dní / Do 1 měsíce / Do 6 měsíců“, v každé TOP 20 firem
  (jakýkoli sektor a země) seřazených podle modelu, první = nejsilnější kandidát; detail až po rozkliknutí firmy.
  Vše ostatní (testy, rakety, smart money, výsledky, energie, sektory, zdroje) zůstává sbalené v „Další analýzy“.
  Data: dokument `stav/zebricek` (14 dní a 1 měsíc z `signals`, 6 měsíců z modelu raket v `discover`).
- 2026-10-05 (2): **v žebříčku jen akcie, které nabízí XTB** — broker uživatele nenabízí např. australské a japonské
  akcie. Ověřuje se na xtb.com (`stockradar/sources/xtb.py`, cache 30 dní) PŘED zařazením; jen skutečná akcie (ne CFD).
  Ledger a modely se nemění (měří se model, ne broker); XTB dál NENÍ podmínkou predikcí v ledgeru.
- 2026-10-06: **kauzální radar** (SVĚT → UDÁLOST → KOMODITA → OBORY → FIRMY, 1.–4. řád, „je to v ceně?“, scénáře,
  důkazní řetězec) a cíl **„další Microsoft“ = firma s šancí na ~+40 % za 6 měsíců** (model SIGNAL_6M, záložka
  „Do 6 měsíců“ s přepínačem Velké firmy). Zpráva: `docs/CAUSAL_2026-10-06.md`. Poctivě: model spolehlivě varuje před
  pádem, vítěze bez vyššího rizika vybrat neumí — u každé firmy vždy šance i riziko.
- 2026-10-07: systém = **propojená síť specializovaných částí** (centrum `stockradar/hub/`): každý modul předává důkazy
  (entita, role, směr, horizont, zdroj, stav), spolehlivost role se počítá ze zamčených testů a živých výsledků,
  pohled na firmu hledá rozpory, poučení a stará data; deník běhů `system_runs`, paměť centra `hub_runs`, ruční výzkum
  `research_evidence`. Stavy HOTOVO/OVĚŘENO, ROZPRACOVÁNO, BLOKOVÁNO, NEOVĚŘENO, CHYBA. Neopakovat výpočty bez důvodu.
  Postup u každé změny: POZOROVAT → POCHOPIT → PROPOJIT → ANALYZOVAT → NAVRHNOUT → IMPLEMENTOVAT → OTESTOVAT →
  VYHODNOTIT. Zpráva `docs/ARCHITEKTURA_2026-10-07.md`.

- 2026-10-11: **web ukazuje v každé sekci nejvýš 10 firem** (`site.WEB_TOP`; žebříčky 14 dní / 1 měsíc / 6 měsíců,
  rakety, smart money, události); modely, ledger a centrum dál pracují s TOP 20 (měření se nemění). Výsledky predikcí
  a celý řetězec: prvních 10 + „Zobrazit všech“.
- 2026-10-11: **autonomní režim** — Claude samostatně zkoumá, vytváří hypotézy (předem), experimentuje (validace →
  zamčený test jednou), zapisuje úspěchy i neúspěchy do `docs/VYZKUM.md` a poučení do `lessons`, pravidelně hlásí
  zjištění. Neobchází blokace webů, nepíše do veřejných diskusí, nevydává se za člověka; o schválení žádá jen u
  nevratných kroků, peněz nebo nových oprávnění.

## Provoz na GitHubu (rozhodnutí uživatele 2026-10-23, v0.16.0)

Denní běh a týdenní objevování běží i na GitHub Actions (`.github/workflows/radar-denni.yml`, `radar-tyden.yml`) a stránka
na GitHub Pages (`tools/github_beh.py`; `web/index.html` slouží artefaktu i Pages). Režim `provoz/github.json`: `stin` =
GitHub nic necommituje (zapisují rutiny níže), `ostry` = GitHub je jediný zapisovatel state/ a rutiny Claude musí být
vypnuté. Uživatel rozhodl: týden souběžně, pak `ostry` a rutiny vypnout; části s AI (ruční výzkum, zlepšování kódu,
výzkum agenta) se v automatickém provozu vypouštějí. E-mail pro SEC je v secretu `STOCKRADAR_CONTACT_EMAIL`.
Popis: `docs/GITHUB_PROVOZ.md`.

## Denní úloha (rutina, po–pá večer)

1. `git pull origin ccr-07430f55-or3jhd`, pak `python -m stockradar init` a `python -m stockradar update`
   (ceny z Yahoo, vyhodnocení predikcí +7/+14/+30/+90/+180/+365 dní včetně raket, učení modelu, nové predikce,
   export `state/`, data pro web), pak `python -m stockradar causal` (komodity, GDACS, zprávy → kauzální radar,
   vyhodnocení kauzálních predikcí). Centrum (`hub`) se po obou obnoví samo. Pak `python -m stockradar diag`: každou
   CHYBU oprav (kód + test), VAROVÁNÍ vyřeš, pokud jde (např. katalyzátor po termínu → ověř a `set_catalyst_status`).
   Podívej se na rozpory centra (`python -m stockradar hub`) a ověř je výzkumem.
2. Krátký výzkum (WebSearch): novinky u firem s katalyzátorem do 45 dní; nové energetické dohody Google,
   Microsoft, Amazon, Meta; nová IPO v řetězci. Zapisuj JEN ověřené se zdrojem (URL) a datem:
   `stockradar.universe.add_relationship`, `add_tracked_company`, `stockradar.catalysts.add_catalyst`,
   proběhlé katalyzátory `set_catalyst_status(..., "OCCURRED")`. Odhad termínu = okno (ESTIMATED/UNCERTAIN).
   Ostatní ověřené zprávy (riziko / příležitost firmy nebo oboru) jako trvalý důkaz:
   `python -m stockradar research --entita VLO,MPC --druh riziko --smer -1 --horizont 120 --datum RRRR-MM-DD
   --zdroj "…" --url https://… --text "FAKT: … ÚSUDEK (neověřeno): …"`.
   Když jsi něco zapsal, spusť `python -m stockradar update` znovu.
3. Web: `ArtifactData` `list` kolekce `stav` (kvůli `version`), pak `batch` se `set` pro každý soubor
   `data/web/stav_*.json` (aktualni, predikce, retezec, objevy, smartmoney, signaly, zebricek, zebricek6m, kauzalni, prehled,
   pohyby a archivní části predikcí `predikce_a1`, `predikce_a2` … — od v0.17.25) s `if_version` (URL v `web/dashboard.json`).
4. `git add state/ && git commit && git push -u origin ccr-07430f55-or3jhd`.
5. Uživateli česky 2–4 věty: nové predikce, nově vyhodnocené (HIT/MISS; u raket zda přišlo +50 %), změna vah modelu,
   důležitá novinka a **kolikrát a kde byl dnes použit e-mail** (`python -m stockradar email --days 1`).
   Nikdy neobchoduj a nic neslibuj („určitě +100 %“ je zakázáno, §37).

## Denní výzkum agenta a raketový deník (každý den 14:13 Praha, od 2026-10-13)

Zadání uživatele 2026-10-13: dlouhodobě a samostatně zkoumat nové přístupy k agentům (plánování, paměť, nástroje,
experimenty, učení ze zpětné vazby, sebehodnocení) a převádět je na měřitelné návrhy pro Stock Radar; plus raketový
deník (rakety za týden / 14 dní / měsíc → ověřená příčina z internetu → předzvěsti a „co bude po raketě“ pro model).
Od v0.17.0 (zadání 2026-10-23: proč akcie vyletěla nebo spadla a proč se hýbal sektor) deník sleduje i propady a jednodenní
skoky, ke každému pohybu sám přidá podání u SEC (typ podání), měří co následovalo (5 / 20 / 60 dní), jednou týdně počítá
historickou studii a denně přehled trhu a sektorů (`python -m stockradar rakety`, web `stav/pohyby`). Ruční ověření příčiny
(`--pricina`) zůstává nejvyšší úrovní důvěry; propady se ověřují stejně jako rakety.
Přesný postup, schéma a kritéria: `docs/agent_vyzkum/README.md`. Evidence: `smery.json`, `zdroje.jsonl`,
`navrhy.jsonl` (jen přidávat), `reporty/RRRR-MM-DD.md`; formát hlídá `tests/unit/test_agent_research.py`.
Každý běh vychází z předchozích záznamů, neopakuje stejná zjištění (URL / klíč), výslovně píše „nic nového“, když nic
není, a nejvýš jeden experiment týdně opravdu zavede (vratně, s testem, metrika předem).
Každý nový test hypotézy (experiment, skupina, t) se zapisuje do `docs/testy_hypotez.jsonl` — z něj se počítá přísné
pravidlo (t ≥ 3 a Benjamini–Yekutieli, `hub/multitest.py`; experiment N-1 do 2027-01-06, zatím nerozhoduje o vahách).

## Globální objevování (Growth Engine, týdně v sobotu)

- `python -m stockradar discover --universe --download` — seznamy firem (Nasdaq screener, ASX, JPX, Wikipedie),
  5 let cen (Yahoo, ~13 000 firem, ~75 min), SEC EDGAR (fundamenty, filingy; s e-mailem, evidováno) a
  ClinicalTrials.gov, rakety, kontrolní skupina, test předvídatelnosti, příčiny z Google News, sektorové vlny,
  **model raket na 6 měsíců** (`discovery/rocket.py`) → `discovery_runs` + ledger (predikce raket s cílem +50 %,
  zdroj DISCOVERY, automatické katalyzátory z klinických studií). Potom `python -m stockradar update`
  (data pro web včetně `stav/objevy`) a zápis 4 dokumentů `stav/*` do artifactu.
- **Smart money (každou sobotu po objevování):** `python -m stockradar smart-money` — nová data SEC Form 4 (čtvrtletní
  sady), Sněmovna, Senát, 13D/13G, buybacky → test, SMART MONEY SCORE, 10 signálů ověřených ve Form 4 do ledgeru
  (strategie SMART_MONEY, WATCH 6 m) + dokument `stav/smartmoney` pro web (pak `update` a zápis 5 dokumentů `stav/*`).
  Verdikt VYSOKÁ jen při typu nákupu s výhodou potvrzenou v učení i testu (t ≥ 2). Zpráva: `docs/SMART_MONEY_*.md`.
- **Fondy 13F (každou sobotu po smart money, nová data jen čtvrtletně):** `python -m stockradar funds` — nové sady SEC
  Form 13F (+ Fails-to-Deliver pro CUSIP → symbol, e-mail evidován) → nejsilnější sázky správců (20–500 pozic),
  studie událostí a aktuální sázky na malé firmy (< 2 mld. USD) do centra (role `FONDY_13F:sazka`, váha nejvýš 0,5).
  Bez nové sady se přeskočí. Výzkum E4 v `docs/VYZKUM.md`: potvrzeno, ale malé (+1–2 % za 6 m) a rakety nenajde.
- **Signály na 14 dní, 1 měsíc a 6 měsíců (každou sobotu po smart money):** `python -m stockradar signals` — tři modely
  (SIGNAL_14D: ±5 % za 10 obchodních dní; SIGNAL_1M: ±10 % za 20 dní; SIGNAL_6M: +40 % / −25 % za 126 dní, řazení podle
  šance na +40 %, velké firmy zvlášť, POKLES mezi vítěze nepatří), každý s vlastním zamčeným testem; žebříček TOP 20
  řazený podle šance na růst jen u akcií, kde model vidí víc růstu než poklesu (pravidlo vybrané na validaci). Karta pravděpodobností
  (P(+5 %), P(−5 %), P(lépe než obor), P(prudký pohyb), očekávaný pohyb, důvěra, RŮST / POKLES / NEVÍM), tržní režim
  na úrovni celého trhu, analogie, novost a kvalita zpráv, mechanismy „událost → dodavatelé“. Protokol TRAIN /
  VALIDATION / LOCKED TEST / POST / LIVE je pevný (`signals/model.py`); zamčený test se pro konfiguraci vyhodnotí
  jen jednou (`model_evaluations`) — NIKDY ho nepouštěj znovu změnou dat ani prahů; nová konfigurace = nový pokus,
  počet pokusů je vidět na webu. Karty jdou do `signal_forecasts` (append-only), vyhodnotí se po 10 obchodních dnech.
  Znaky celého trhu (VIX, sazby, S&P 500) nepatří do modelu akcií — jen do `regime.market_view` (nezávislé dvoutýdny).
  Bez nových cen akcií se `signals` přeskočí (deník: PŘESKOČENO); `--force` jen po změně kódu modelu.
- **Zlepšování (každou sobotu po objevování):** podívej se na `diag`, vyhodnocené predikce v ledgeru a test modelu
  raket; vyber jedno konkrétní zlepšení z plánu v `docs/AUDIT_2026-10-03.md` (kapitola 3) nebo z nových chyb,
  implementuj ho s testem, `python -m pytest`, zapiš do CHANGELOG a PROJECT_STATE, commit + push. Výsledek modelu
  nikdy „nevylepšuj“ výběrem podle testovacích dat; nové pravidlo musí být předem dané a ověřené mimo vzorek.
- Příkazy uživatele (§62 Growth Engine): „NAJDI VÍTĚZE“, „NAJDI VZORY“, „NAJDI NOVÝ SEKTOR“, „NAJDI DALŠÍ VÍTĚZE“,
  „NAJDI SKRYTÉ VÍTĚZE“, „PROVEĎ GLOBAL DISCOVERY“, „NAJDI DALŠÍ NEBIUS“ — vycházej z posledního `discovery_runs`
  (nebo spusť nový běh) a doplň ruční výzkum se zdroji. Příčiny z titulků jsou AUTO, dokud je neověříš.
- Poctivost: vždy uváděj počty (firem, zemí, raket, titulků), základní četnost a kontrolu směru (rakety vs propady).

## Pravidla práce s daty

- Do DB zapisuj jen ověřené údaje se zdrojem a časovou značkou. Neověřené = `NEOVERENO`.
- Datum katalyzátoru: přesné jen `VERIFIED` se zdrojem; jinak `ESTIMATED`/`UNCERTAIN` s oknem.
- Historické predikce se nikdy nemění. Nový názor = nová predikce nebo `change_status` s důvodem.
- Po změnách přes Python API spusť `python -m stockradar export` a commitni `state/`.
- E-mail uživatele jen přes `stockradar.contact` (SEC EDGAR); nikdy v kódu, gitu, commitech ani jiných dotazech.
  Každé použití se eviduje (`email_usage`) — uživatel chce vědět, kolikrát denně a kde (rozhodnutí 2026-10-03).
- Příkazy „AKTUALIZACE“, „NAJDI RAKETU NA 14 DNÍ“, „NAJDI DALŠÍ NVIDIA“, „NAJDI DALŠÍ CAPR“ jsou definovány v §73–§76.

## Pravidla vývoje

- Před novým modulem zkontroluj, zda podobná funkce už neexistuje (§64). Nový modul zapoj do centra: sběrač v
  `hub/evidence.py`, role a její test v `hub/feedback.py`, záznam v `hub/registry.py` (příkaz, kadence, vstupy) a
  příkaz do `cli.JOURNALED`. Žádná slepá část.
- Schéma se mění jen novou migrací `stockradar/migrations/NNNN_*.sql`; existující migrace nepřepisuj.
- Po změně: `python -m pytest`, aktualizuj `PROJECT_STATE.md` a `CHANGELOG.md`, zvyš `__version__`.
- Moduly ve stavu HOTOVO nepřepisuj bez důvodu, testu a záznamu v CHANGELOG (§65).
- Změna stránky: uprav `web/index.html` a publikuj ho na URL z `web/dashboard.json` (stejná adresa).
