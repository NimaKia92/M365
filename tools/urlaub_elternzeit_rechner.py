#!/usr/bin/env python3
"""Rechner: Urlaubsanspruch und nahtloser Übergang Urlaub -> Elternzeit.

Grundlage: BUrlG (Urlaub) und BEEG (Elternzeit), gesetzlicher Mindestanspruch.
Eine Betriebsvereinbarung oder der Arbeitsvertrag kann günstiger sein; dann
--jahresurlaub entsprechend setzen. Feiertage werden NICHT berücksichtigt.

Beispiel:
  python3 urlaub_elternzeit_rechner.py --eintritt 2019-03-01 --jahr 2027 \
      --tage-pro-woche 5 --resturlaub-vorjahr 4 --genommen 6 \
      --urlaub-start 2027-02-01 --urlaub-tage 15 --geburt 2027-03-10
"""
import argparse
from datetime import date, timedelta


def parse(d):
    return date.fromisoformat(d)


def werktage_add(start, n, tage_pro_woche):
    """Gibt den n-ten Arbeitstag ab start (inklusive) zurück (ohne Feiertage)."""
    erlaubt = set(range(tage_pro_woche)) if tage_pro_woche < 6 else set(range(6))
    if tage_pro_woche == 5:
        erlaubt = set(range(5))
    cur = start
    gezaehlt = 0
    while True:
        if cur.weekday() in erlaubt:
            gezaehlt += 1
            if gezaehlt == n:
                return cur
        cur += timedelta(days=1)


def jahresanspruch(eintritt, jahr, jahresurlaub, wartezeit_erfuellt_bis=None):
    """Anteiliger Urlaub für das Jahr (BUrlG §4, §5)."""
    if eintritt.year < jahr:
        volle_monate = 12
        wartezeit_ende = date(eintritt.year, eintritt.month, eintritt.day)
        # Wartezeit: 6 Monate
        m = eintritt.month + 6
        y = eintritt.year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        wartezeit_ende = date(y, m, min(eintritt.day, 28))
        if date(jahr, 1, 1) >= wartezeit_ende:
            return float(jahresurlaub), "voller Anspruch"
        # Wartezeit läuft im Jahr noch -> Teilurlaub 1/12 je volle Monate
        monate = max(0, 12 - (wartezeit_ende.month - 1)) if wartezeit_ende.year == jahr else 0
        return jahresurlaub * monate / 12, "Teilurlaub (Wartezeit)"
    # Eintritt im Jahr selbst
    monate = 12 - eintritt.month + (1 if eintritt.day == 1 else 0)
    monate = max(0, min(12, monate))
    return jahresurlaub * monate / 12, "Teilurlaub (Eintritt im Jahr)"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--eintritt", required=True, help="Eintrittsdatum YYYY-MM-DD")
    p.add_argument("--jahr", type=int, required=True, help="Urlaubsjahr")
    p.add_argument("--jahresurlaub", type=float, default=None,
                   help="Jahresurlaub in Arbeitstagen (Standard: 20 bei 5-Tage-Woche, sonst 24 bei 6)")
    p.add_argument("--tage-pro-woche", type=int, default=5, choices=[5, 6])
    p.add_argument("--resturlaub-vorjahr", type=float, default=0.0,
                   help="Übertrag aus dem Vorjahr (Verfall i. d. R. 31.03.)")
    p.add_argument("--genommen", type=float, default=0.0, help="bereits genommene Urlaubstage")
    p.add_argument("--urlaub-start", help="geplanter erster Urlaubstag YYYY-MM-DD")
    p.add_argument("--urlaub-tage", type=float, default=None,
                   help="Anzahl zu nehmender Urlaubstage (Standard: alle verbleibenden)")
    p.add_argument("--geburt", help="Geburtsdatum des Kindes YYYY-MM-DD (für Elternzeit-Frist)")
    a = p.parse_args()

    eintritt = parse(a.eintritt)
    jahresurlaub = a.jahresurlaub if a.jahresurlaub is not None else (20 if a.tage_pro_woche == 5 else 24)
    anspruch, grund = jahresanspruch(eintritt, a.jahr, jahresurlaub)
    gesamt = anspruch + a.resturlaub_vorjahr
    verbleibend = gesamt - a.genommen

    print(f"Jahresanspruch {a.jahr}: {anspruch:.1f} Tage ({grund})")
    print(f"+ Resturlaub Vorjahr: {a.resturlaub_vorjahr:.1f}")
    print(f"- bereits genommen: {a.genommen:.1f}")
    print(f"= verbleibend: {verbleibend:.1f} Tage")
    print("Hinweis: Resturlaub verfällt i. d. R. am 31.03. des Folgejahres (BUrlG §7 Abs. 3).")

    if a.urlaub_start:
        start = parse(a.urlaub_start)
        n = a.urlaub_tage if a.urlaub_tage is not None else verbleibend
        n_int = int(n)
        if n_int < 1:
            print("Keine Urlaubstage zu nehmen.")
            return
        letzter = werktage_add(start, n_int, a.tage_pro_woche)
        ez_start = letzter + timedelta(days=1)
        # Lückenlos: nächster Tag. Wochenende ist Elternzeit-Beginn nur bei passendem Datum.
        print(f"\nUrlaub: {start} bis {letzter} ({n_int} Arbeitstage, ohne Feiertage)")
        print(f"Nahtloser Elternzeit-Beginn: {ez_start} ({ez_start.strftime('%A')})")
        antrag = ez_start - timedelta(weeks=7)
        print(f"Antrag auf Elternzeit spätestens bis: {antrag} (7 Wochen vorher, schriftlich, BEEG §16)")
        if n > verbleibend:
            print(f"ACHTUNG: {n} Tage geplant, aber nur {verbleibend:.1f} verfügbar.")
        if n_int < verbleibend:
            print(f"Resturlaub nach dieser Planung: {verbleibend - n_int:.1f} Tage (verfallen, sofern nicht übertragbar/genehmigt)")

    if a.geburt:
        g = parse(a.geburt)
        try:
            frist = g.replace(year=g.year + 3)
        except ValueError:
            frist = g.replace(year=g.year + 3, day=28)
        print(f"\nElternzeit endet spätestens am 3. Geburtstag des Kindes: {frist} (BEEG §15)")
        print("Hinweis: Bis zu 24 Monate davon können mit Zustimmung des Arbeitgebers auf die Zeit bis zum 8. Geburtstag übertragen werden.")

    print("\nHinweis: Vor Elternzeit-Beginn ggf. Mutterschutz (6 Wochen vor / 8 Wochen nach Geburt) zu berücksichtigen.")
    print("Elternzeit-Kürzung des Urlaubs (BEEG §17): 1/12 je voller Monat Elternzeit, nur wenn der Arbeitgeber kürzt.")


if __name__ == "__main__":
    main()
