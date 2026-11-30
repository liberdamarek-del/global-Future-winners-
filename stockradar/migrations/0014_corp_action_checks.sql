-- 0014_corp_action_checks.sql — v0.17.29 (N-27, experiment týdne od 30. 11. 2026): text formuláře 25 a 8-K 3.01.
-- N-23 pozastavuje každý pohyb s formulářem 25 nebo 8-K 3.01 v okně; živě od 10. 11. bylo správně jen 1 ze 7 příznaků
-- (upozornění burzy, warranty a práva, spojení se SPAC). N-27 přečte text podání a určí, zda jde o kmenovou akcii /
-- stažení z burzy (pozastavit), nebo o jinou třídu či upozornění burzy (nepozastavit). Ve stínu: statistiky se nemění,
-- klasifikace se jen ukládá k vyhodnocení (4 týdny, přesnost ≥ 50 % a záchyt všech chyb dat). Jen přidávání.
CREATE TABLE corp_action_checks (
    id           INTEGER PRIMARY KEY,
    event_id     INTEGER NOT NULL REFERENCES rocket_events(id),
    form         TEXT NOT NULL,
    url          TEXT NOT NULL,
    verdikt      TEXT NOT NULL CHECK (verdikt IN ('KMENOVA', 'JINA_TRIDA', 'UPOZORNENI', 'VYRAZENI', 'NEJASNE', 'CHYBA')),
    pozastavit   INTEGER NOT NULL CHECK (pozastavit IN (0, 1)),
    duvod        TEXT NOT NULL,
    citace       TEXT,
    recorded_at  TEXT NOT NULL
);
CREATE INDEX ix_corp_action_checks_event ON corp_action_checks(event_id, id);
CREATE TRIGGER corp_action_checks_no_update BEFORE UPDATE ON corp_action_checks
BEGIN
    SELECT RAISE(ABORT, 'kontrola korporátní akce je historický záznam — přidej nový');
END;
CREATE TRIGGER corp_action_checks_no_delete BEFORE DELETE ON corp_action_checks
BEGIN
    SELECT RAISE(ABORT, 'kontrola korporátní akce se nemaže');
END;
