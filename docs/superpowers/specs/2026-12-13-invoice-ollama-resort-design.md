# Automatischer Ollama-Fallback für Rechnungen

Freigegebene Richtung: Nutzerpräzisierung vom 2026-12-13. Nach uneindeutiger lokaler Identifizierung muss das vorhandene KI-Modell mit einem Rechnungs-Prompt prüfen; anschließend wird der passende Ablageordner bestimmt.

## Ablauf
PDF-Text, erforderliche OCR und regelbasierte Validierung bleiben zuerst. Nur wenn das finale Ergebnis nicht confirmed ist, folgt höchstens ein begrenzter Aufruf über den konfigurierten Ollama-Koordinator. Der Prompt bekommt ausschließlich PDF-/OCR-Text, die bisherigen Feldwerte und Prüfgründe. Das Modell liefert strukturierte Feldvorschläge mit wörtlichen Fundstellen; unbekannte Werte bleiben leer. Es erhält keine Schreibwerkzeuge und bestimmt keinen beliebigen Dateipfad.

Der Code prüft die Fundstellen und Normalisierung, bestehende gesicherte Werte, Feldrollen, Währung und Betragsarithmetik. Widersprüche bleiben sichtbar. Ein Modellfehler oder Timeout lässt den Beleg in review. Vollständig geprüfte Rechnungen erhalten Jahr/Monat nach Rechnungsdatum; weiterhin unklare Belege werden unter Pruefen einsortiert. Modellnutzung, Ausgang und technische Grenzen sind diagnosefähig, ohne Rohtext in technische Logs aufzunehmen.

## Umfang und Alternativen
Der Nutzer hat den normalen Erfassungsprozess gewählt, statt nur eines einmaligen Reparaturskripts für elf Belege. Ein Modellaufruf bei jedem Beleg wurde verworfen, weil eindeutige lokale Ergebnisse ausreichen. Ungeprüfte Modellantworten sind keine Grundlage für Dateioperationen. Bestehende Archiv- und Registerschutzmechanismen bleiben bestehen. Die elf bekannten PDFs dienen als lesende Abnahmefälle; historische Pfadänderungen benötigen den noch fehlenden dedizierten Migrationspfad und werden nicht als Nebenwirkung der Diagnose ausgeführt.

## Grenzen
Kein neues Modell, kein externer Dienst, keine allgemeine Aktivierung der pausierten Rechnungsautomatik. Keine rekonstruierten Werte aus Dateinamen oder Mailtext. Der bereits erklärte Verzicht auf eine zusätzliche Nextcloud-Sicherung bleibt berücksichtigt. Die absichtlich gelöschte Rechnung wird nicht wiederhergestellt.
