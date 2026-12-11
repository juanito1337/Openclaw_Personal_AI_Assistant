# Rechnungsstatus im Mailkonto

Von Jan am 11.12.2026 freigegeben: vier Rechnungsordner gemeinsam mit der
vollständigen automatischen Zuordnung implementieren, testen und auf dem PC
deployen. Keine ungeprüfte Umsortierung bestehender Mails.

## Ansatz
Eigene Ordner statt clientabhängiger IMAP-Markierungen: unter dem bestehenden
Agent-Wurzelordner `Rechnungen/Offen`, `Rechnungen/Pruefen`,
`Rechnungen/Verarbeitet`, `Rechnungen/Fehler`. Die vorhandenen allgemeinen
Zielordner behalten ihre Bedeutung. Die Aktivierung ist explizit und create-only.

Offen ist eine persistente Warteschlange. Neue sicher klassifizierte Rechnungen
werden zuerst dorthin verschoben, danach anhand der neuen Mail-ID geladen und
erneut gescannt. Ein pausiertes Archiv lässt sie offen. Unklare Rechnungen oder
Metadaten gehen nach Pruefen. Technische Verarbeitungsfehler gehen nach Fehler.
Verarbeitet setzt erfolgreiche Ablage aller ausgewählten Rechnungs-PDFs und
Registerupdates sowie bestätigte Metadaten voraus; es bedeutet nicht bezahlt.
Kein automatisches Wiederholen aus Fehler/Pruefen, keine rückwirkende Migration.
Ein fehlgeschlagener abschließender Move darf keinen erneuten Upload auslösen.

## Setup und Betrieb
Der Setup-Tab zeigt die konfigurierten Mailordner und den Aktivierungsstand.
Die administrative Aktivierung erfolgt über den registrierten create-only
Einrichtungspfad; die schreibgeschützte Gateway-Konfiguration bleibt geschützt.
Die Nextcloud-Archivfreigabe bleibt unabhängig und wird nicht automatisch erteilt.
