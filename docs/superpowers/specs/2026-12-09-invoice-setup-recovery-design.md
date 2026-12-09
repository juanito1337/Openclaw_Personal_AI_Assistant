# Rechnungsablage: Einrichtung und Wiederanlauf

Freigegebene Grundlage: Roadmap aus dem Gespraech vom 2026-12-09; Auftrag zur vollstaendigen Umsetzung einschliesslich frei waehlbarem Nextcloud-Zielordner.

## Ziel und Ansatz
Im bestehenden administrativen Nextcloud-Setup entsteht ein Rechnungsbereich. Das verbundene Konto und ein im Ordnerbrowser ausgewaehlter vorhandener Ordner bilden das Archivziel. Speichern und Aktivieren sind explizite Operatoraktionen. Die vorhandene Anmeldung, Zugriffspolitik, Virenpruefung, Extraktion und Registerlogik bleiben massgeblich. Eine separate Seite wurde als Alternative betrachtet, verteilt jedoch zusammengehoerige Einstellungen und ist nicht vorgesehen.

## Vertrag
- Archivbindung enthaelt Kontoidentitaet, Ressourcen-ID und stabile Ordneridentitaet sowie Pfad und Aktivierungszustand. Ein anderes Konto oder ersetzter Ordner darf die Bindung nicht erben.
- Ordnerauswahl erteilt keine zusaetzlichen allgemeinen Dateirechte. Engere Freigaben bleiben wirksam. Alle Archivoperationen muessen innerhalb des ausgewaehlten Ziels bleiben.
- UI zeigt gespeicherte Konfiguration, wirksame Freigabe und beobachteten Prozesszustand getrennt, jeweils mit Herkunft und Zeit. Unbekannt oder veraltet ist niemals erfolgreich.
- Prozess: Eingang, Virenpruefung, Extraktion, Plausibilitaet, PDF-Ablage, Jahresregister. Teilfehler und Wiederholbarkeit werden sichtbar.
- Historische Original-PDFs und manuelle Korrekturen bleiben erhalten. Bestandskorrekturen beruhen auf konkreter Vorschau; keine pauschalen Verschiebungen oder erfundenen Rechnungswerte.
- Aktuelle Auditdaten dienen nur als Ausgangspunkt; private Inhalte und Dateinamen werden nicht versioniert.
- Abnahme umfasst synthetische Regressionen, UI-Verhalten, kontrollierten echten Testbeleg, Deployment und aktuelle Mail-/Index-/Sync-Pruefung.

## Reihenfolge
1. Konto- und ordnergebundene Archivkonfiguration und Laufzeitpruefung.
2. Setup mit Ordnerbrowser und aktivieren/pausieren.
3. Wahrheitsgetreuer Prozessstatus und Teilfehler.
4. Bestandsabgleich und gezielte Reparaturvorschauen.
5. Belegte Qualitaetsverbesserung und Prueffallbedienung.
6. Release, Deployment und Live-Abnahme.
