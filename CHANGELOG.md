# Changelog

## Unreleased

- Gemeinsamer Speicherbereich unter allen Nextcloud-Zugriffen: zeigt ausstehende
  Aenderungen fuer Kalender, Aufgaben, Kontakte und Ordner; jede Ressourcenkarte
  verlinkt dorthin. Eine gemeinsame Vorschau und Bestaetigung speichert die Auswahl
  zusammen. Die reine Erkennungsliste steht vor dem bearbeitbaren Bereich.

- Kalender-/Sammlungsfreigaben im Nextcloud-Setup zeigen Lesen, Schreiben und
  Komplett aus auch bei fehlenden Rechtebelegen. Gesperrte Stufen erhalten eine
  Erklaerung und eine direkte erneute Rechtepruefung. Die Pruefung vergibt keine
  Rechte; die bestehende Vorschau und explizite Speicherung bleiben erforderlich.

- Persönliche Flug-/Reisesuchen verwenden einen gemeinsamen, quellengebundenen
  Suchpfad für Mail, Kalender und den freigegebenen Nextcloud-Dateiindex.
  Explizite Quellenauswahl und Ausschlüsse werden durchgesetzt. Teilfehler
  bleiben sichtbar, ohne Treffer anderer Quellen zu unterdrücken. Antworten
  behalten Herkunft und mögliche Zeitwidersprüche; unvollständige Quellen
  erlauben keine Abwesenheitsbehauptung. Allgemeine Erklärfragen lösen keine
  solche private Suche aus. Keine Änderung der Schreibfreigaben oder des
  separaten Turn-Kontext-Lebenszyklus.

- Der Nextcloud-Setup-Reiter Rechnungen zeigt gelernte Datumsvorlagen mit Status,
  Prüfbeispielen und verständlichen Sperrgründen. Archivgebundene Übersicht mit
  Statusfilter, Seiten und Aktualisierung; fehlende oder veraltete Daten bleiben
  erkennbar. Die Anzeige verändert keine Vorlagen und benötigt keine neue Migration.

- Invoice dates can reuse archive/issuer/layout-scoped templates learned from
  document-grounded model results. Two independent verified dates and a complete
  retained-example replay are required before activation; counterexamples block
  the rule. Dry runs and diagnostics never train. Additive mail schema 7 stores
  bounded hashes/date observations without document text. Repeated invoice headers
  and abbreviated month dates such as 03-Aug-2026 now retain valid date evidence.

- Invoice filing now uses a verified invoice date independently of completeness. A date-only Ollama prompt resolves uncertain dates; CSV review columns preserve open fields and diagnostics without blocking dated filing. Legacy register headers remain compatible.

- Unklare Rechnungen erhalten nach PDF-Text und OCR eine begrenzte Zweitpruefung
  ueber das konfigurierte Ollama-Modell. Ein Rechnungs-Prompt verlangt woertliche
  Belegstellen; erfundene Werte, bekannte Widersprueche und unplausible Summen
  bleiben in Pruefung. Eindeutige lokale Ergebnisse benoetigen keinen Modellaufruf.
  Bestaetigte Belege werden nach Rechnungsdatum einsortiert; verbleibende Prueffaelle
  landen unter Pruefen. Diagnose zeigt Modellnutzung und Ergebnis ohne Rohtext.

- Rechnungserkennung schliesst Steuerkennnummern als Steuerbetragslabel aus und
  liest Betragswerte nicht aus einer folgenden Kennnummernzeile. Zusammengesetzte
  Rechnungsnummern mit einem vollstaendigen Datum bleiben ungeklärt statt bestaetigt.

- Signatur- und Attestierungsveröffentlichung wiederholt fehlgeschlagene
  Sigstore-Aufrufe begrenzt mit Wartezeiten. Dauerfehler blockieren weiterhin
  die Veröffentlichung; alle Signatur- und Herkunftsprüfungen bleiben erhalten.

- Explizit aktivierbare Rechnungs-Mailordner Offen, Pruefen, Verarbeitet und
  Fehler mit persistenter Warteschlange und an die Originalmail gebundener
  Klassifizierung. Verarbeitet erst nach allen PDF-/Registerschritten und
  bestaetigten Metadaten; bekannte Archivdateien werden erneut hashgeprueft.
  Der Setup-Tab zeigt Zuordnung und Aktivierungsstand. Keine Bestandsmigration.

- Erforderliche Agentenfreigaben sind direkt in Nextcloud Talk moeglich:
  konkrete Aktionsvorschau, Freigeben/Ablehnen mit einmaliger Kennung,
  Absender-/Raum-/Argumentbindung und weiterhin aktuelle Ressourcenrechte.
  Der Kontokanal wartet nicht mehr auf einen unerreichbaren Webdialog.
  Ein einfaches Ja gilt nur fuer eine eindeutig zugestellte Routineanfrage;
  sensible Aktionen und der Bot-Kanal verlangen die Kennung. Ablauf und
  Neustart fuehren zu keiner automatischen Wiederholung.

- Rechnungs-Setup mit kontogebundener Nextcloud-Ordnerauswahl, Aktivieren/Pausieren,
  Prozessbeobachtungen und Bestandsabgleich. Altbelege koennen nach einer
  driftgeschuetzten Vorschau lokal dem ausgewaehlten Archiv zugeordnet werden.
- Mail-Schema 6 trennt Rechnungen nach Konto und stabiler Archivordneridentitaet;
  alte Datensaetze und Auditverweise bleiben erhalten. Registerupdates verwenden
  bedingte Schreibzugriffe und schuetzen vorhandene Zeilen und manuelle Werte.
- Die abschliessende Rechnungsbestaetigung prueft auch nach einer Feldfusion die
  Betragsarithmetik erneut; widerspruechliche Summen bleiben in Pruefung.

- Nextcloud-Textdateien lassen sich bei bekanntem Pfad mit einem einzigen
  Lesewerkzeugaufruf abrufen. Starke ETag und Metadaten werden intern ermittelt;
  bedingter Download, Profilrechte und Virenscan bleiben verpflichtend.

- Nextcloud erhaelt einen kontrollierten Live-Lesepfad fuer vollstaendige
  UTF-8-Textdateien bis 256 KiB mit Profilpruefung, ETag-Bindung und Virenscan.
  Der Agenten-Hook blockiert erkannte reine Leseanfragen vor einem
  Nextcloud-Schreibdialog. Binaerdateien bleiben explizit nicht unterstuetzt.
  Der native Transport bewahrt UTF-8-Zeichen auch ueber Prozess-Ausgabebloecke hinweg.

- Mail-Diagnosen erzeugen keine unvollendeten Verarbeitungslaufe mehr in der
  Performance-Telemetrie. Die Erfassung beginnt nur bei einem ausdruecklichen
  Verarbeitungslauf und endet mit dessen Ergebnis. Echte Abbrueche und
  vorhandene historische Eintraege bleiben erhalten.

- Das Runtime-Image ersetzt `cross-spawn` 7.0.6 durch die integritaetsgebundene
  Version 7.1.1 wegen `CVE-2026-137199` und des nachfolgenden Herstellerfixes.
  Der Runtime-Build prueft Paketkopien, Aufloesung und Programmstart;
  die Image-Sicherheitspruefungen bleiben unveraendert.

- Die Nextcloud-Dateiuebersicht beruecksichtigt einzeln gepruefte Unterordner
  sofort und nach dem Neuladen. Sie trennt erfolgreiche, ungepruefte,
  fehlgeschlagene und veraltete Ordnerpruefungen von den Agentenfreigaben.
  Konto- und Ordneridentitaet sowie Pruefalter begrenzen den gespeicherten
  Diagnosebestand; eine erneute Ressourcenerkennung setzt ihn zurueck.
  Begrenzte Ziellisten veraendern nicht die Vollstaendigkeit der Ordnerpruefung.

- Die Nextcloud-Einrichtung buendelt Verbindung, Konto, Kalender,
  Aufgabenlisten, Adressbuecher, Dateien und Talk in der ersten Ansicht.
  Serveradresse und Anmeldedaten lassen sich dort bearbeiten; gespeicherte
  Passwoerter bleiben verborgen. Gesamtzahlen unterscheiden Serverrechte,
  gespeicherte Auswahl und wirksame Agentenrechte auch bei mehreren
  Ressourcenseiten. Dateiziele erfordern das konkrete Recht zum Erstellen von
  Dateien. Unvollstaendige, fehlgeschlagene und veraltete Pruefungen sowie
  Talk-Laufzeitbeobachtungen bleiben getrennt sichtbar. Bestehende Vorschau-
  und Bestaetigungsschritte gelten weiter.

- ClamAV prueft den aktuellen Herstellerstand fuer `main`, `daily` und
  `bytecode` statt Signaturen allein nach 48 Stunden zu sperren. Der einzelne
  Updater fragt alle fuenf Minuten per DNS nach; erkannte neue Versionen
  werden sofort ueber FreshClam geladen und vor Freigabe im Scanner belegt.
  Auch alte Signaturen bleiben bei frischem Hersteller-Gleichstand zulaessig.
  Fehlende, veraltete oder widerspruechliche Nachweise sperren weiterhin.
  Scanner-Cache und laufende Scans sind an die gesamte geladene Generation
  gebunden. Index-Doctor und Container-Health unterscheiden gespeicherten
  Index, Herstellerbeleg, installierte Datenbanken und geladenen Scannerstand.
  Deployment prueft den Hersteller vor dem Writer-Stopp und serialisiert
  Signaturupdates auch waehrend Installation und Rollback.
  Bestaetigte Signaturdateien erhalten bei Bedarf Leserechte fuer die bereits
  konfigurierte Scannergruppe, auch wenn FreshClam sie mit `0600` ersetzt.
  Bereits lesbare Dateien bleiben unveraendert; nach Rechteaenderungen werden
  Dateihashes und native Signaturpruefung vor Freigabe erneut bestaetigt.

- Der manuelle Mail-Probelauf im Chat erhaelt ein eigenes begrenztes
  Laufzeitbudget statt des allgemeinen 120-Sekunden-Limits. Sein gebundener
  Ergebnisnachweis bleibt waehrend des Probelaufs und kurz fuer die Antwort
  erhalten, ohne die urspruengliche Schreibfreigabe zu verlaengern. Abbruch und
  Watchdog beenden auch Unterprozesse; unvollstaendige Probelaufe bleiben
  fehlgeschlagen. Andere Werkzeuglimits und der Umfang von zwanzig Nachrichten
  bleiben unveraendert.

- Die Mail-Produktionsfreigabe verwendet fuer ihren unveraenderten
  Fuenf-Nachrichten-Probelauf ein eigenes begrenztes Laufzeitbudget statt des
  kuerzeren Vorpruefungs-Timeouts. Modellwiederholungen berechnen ihre Restzeit
  erneut; abgebrochene oder durch Modell-Timeouts unvollstaendige Probelaufe
  erzeugen keine Freigabe. Watchdog-Fehler unterscheiden Vorpruefung, Probelauf
  und Nachpruefung, halten den Fingerprint-Cooldown ein und beenden erfasste
  Kindprozesse begrenzt. Im Container beobachtet `jobs check` die Freigabe;
  ausschliesslich der Mail-Worker fuehrt deren Wiederherstellung aus.
  Index und Sync bleiben an ihre bisherigen
  Vollstaendigkeits- und Frischenachweise gebunden.

- Kalender ohne gesetzte Nextcloud-Eigenschaft `calendar-timezone` erhalten
  einen begrenzten zweiten Leseweg: Originaltermine und Serienexpansion werden
  ueber unveraenderte Objektidentitaeten und ETags verbunden. Einzeltermine
  behalten dadurch ihre urspruengliche UTC-, lokale oder Ganztagsbedeutung.
  Nicht belegbare Serien, parallele Aenderungen und Antwortlimits bleiben
  sichtbar unvollstaendig; die fehlende Eigenschaft wird nicht als Serverzeitzone
  interpretiert. Der Runtime-Build aktualisiert ausserdem den nicht mehr
  verfuegbaren Alpine-zstd-Pin auf `1.6.0-r1`.

- Die registrierte Leseabfrage `calendar today` prueft den heutigen lokalen Tag
  ueber alle ausgewaehlten Kalender samt Serienvorkommen. Zeitfenster,
  Ressourcenfehler, Vollstaendigkeit und Begrenzungen bleiben sichtbar. Nur ein
  vollstaendiger leerer Tagesbefund erlaubt eine entsprechende Negativauskunft;
  die allgemeine Kalenderliste und fremde oder veraltete Belege reichen nicht.
  Belegte Kalender-Zugriffsfehler koennen ohne irrtuemliche
  `negative-claim-not-authorized`-Sperre berichtet werden. Keine neue
  Schreibberechtigung oder produktive Aktivierung.

- Rechnungsstatus, Metadatenliste, Review und Audit bleiben nach der Anmeldung
  eines verwalteten Nextcloud-Kontos als reine Lesewege erreichbar. Eine fehlende
  Archivzuordnung wird getrennt ausgewiesen; automatische Ablage und externe
  Aenderungen bleiben an ihre bisherige Freigabe gebunden. Fehlende oder
  inkompatible Datenbanken werden bei diesen Abfragen nicht neu angelegt oder
  migriert. Fehler im nativen Live-Werkzeugkatalog liefern einen gebundenen,
  inhaltsfreien Fehlernachweis statt einer nachfolgenden allgemeinen
  `missing-current-evidence`-Meldung.

- Die Nextcloud-Einrichtung zeigt getrennte Pruefergebnisse fuer Benutzer,
  Kalender, Aufgabenlisten und Ordner: Inventurvollstaendigkeit, tatsaechlicher
  Metadaten-Lesezugriff, Fehler, Pruefgrenzen und Zeitpunkt bleiben sichtbar.
  Ein Agentenkonto kann alternativ mit Anmeldename und App-Passwort ueber die
  geschuetzte Einrichtung verbunden werden. Die explizite Kontobestaetigung,
  TLS-/Origingrenzen und ausschliessliche Speicherung im Setupowner bleiben
  erhalten; Zugangsdaten werden nicht dem Agentenchat uebergeben.

- Die Imagefreigabe aktualisiert DOMPurify auf die integritaetsgebundene Version
  3.4.17 fuer `GHSA-cg2g-xh64-v4q7`: sowohl das Runtimepaket als auch die bisher
  eingebettete Browserkopie. Der Browser verwendet beim aktualisierten
  Markdownmodul keine Offlinekopie aus einem aelteren Build. Das bestehende
  Vulnerability-Gate bleibt unveraendert; fehlgeschlagene Scans zeigen ihren
  konkreten Befund jetzt auch im CI-Log.

- Die Nextcloud-Einrichtung oeffnet ueber einen nativen Link in der
  OpenClaw-Oberflaeche. Der bisherige Link im Plugin-Iframe wurde durch dessen
  Sandbox blockiert. Ein auf exakte Ein- und Ausgabehashes gebundener Buildpatch
  ergaenzt nur diesen Einstieg und seine Browser-Cacheaktualisierung; Sandbox,
  Anmeldung und administrative Freigaben bleiben unveraendert.

- Entwicklung: OpenClaw erhaelt eine administrative Nextcloud-Einrichtung mit
  URL-first Login Flow v2, kontoweiter Ressourcenerkennung und einem gepairten
  Talk-Kontokanal ohne Botinstallation oder eingehenden Webhook. Mehrere
  Kalender, Aufgabenlisten und Adressbuecher werden gemeinsam gelesen;
  Schreibziele bleiben explizit per Ressourcen-ID ausgewaehlt. Secretstore,
  Operatornachweis, Deduplizierung und ungewisse Zustellungen sind abgesichert.
  Dies aktiviert keinen produktiven Dienst und verbindet kein echtes Konto.

- M18: Die Gesamtverbesserungs-Roadmap in
  `docs/AGENT_IMPROVEMENT_ROADMAP.md` trennt aktuelle Entwicklungsnachweise von
  historischer M16-Abnahme und produktiver Aktivierung.
- M18: Statische CLI-Einstiege laden den schweren Service-/Mailadaptergraphen
  erst bei tatsaechlicher Nutzung. Frische-Prozess-Regressionen schuetzen
  Hilfetext, Version, statischen Katalog, Schema und Pluginstatus vor
  unnoetigen Fachimporten und Zugriff auf konfigurierte Laufzeitdaten.
- M18: Coveragepruefungen verwerfen leere oder ungueltige Vertraege und
  fehlende/nicht-endliche Messwerte; `-q` ueberspringt das Risikogate nicht.
  Jeder Lauf prueft ausschliesslich seinen eigenen frischen Coveragebericht,
  bevor dieser am gemeinsamen Diagnosepfad veroeffentlicht wird.
  Promotionsaktionen pruefen den technischen Ready-Vertrag erneut und binden
  jede getrennte Freigabe an dessen unveraenderten Digest und eine gueltige
  Freigabezeit. Es werden keine Freigaben oder Releaseaktionen erzeugt.
- M18: Begrenzte Nextcloud-Dateiinventuren melden Teilabdeckung und entfernen
  keine lokalen Projektionen. URI-uebergreifende ETag-Gleichheit allein gilt
  nicht als Inhaltsidentitaet; Locator-Wiederverwendung benoetigt einen
  bedingten Download und passenden SHA-256. No-op am selben Locator bleibt
  downloadfrei; kein Datenbankschema wird migriert.
- M18: Unerwartete Ollama-Koordinatorfehler liefern `503 queue_unavailable`
  statt unkoordiniert zum Modell weiterzuleiten. Erteilte Reservierungen
  werden auch bei nachfolgenden Telemetriefehlern und Client-Abbruch freigegeben.
- M18: Native Einzelauftraege erlauben mehrere kataloggebundene vorbereitende
  Leseschritte innerhalb des unveraenderten Aufrufbudgets. Erkannte ungebundene
  Mehrfachziele werden vor Writes gestoppt; doppelte Kalenderkandidaten und
  reine Importvorschauen zaehlen nicht als weitere abgeschlossene Aktionen.
  Laufzustand und Genehmigungsnonces besitzen feste Mengen-/Altersgrenzen;
  abgelaufene Freigaben waehrend asynchroner Vorbereitung sowie parallele
  Wiederaufnahmen koennen keinen zweiten Schreibstart ausloesen.
- M18: Portfolioimporte pruefen endliche CSV-/XML-Zahlen und verwenden fuer
  Virenscan und Parser exakt denselben groessenbegrenzten Byte-Snapshot.
  Gefaehrliche freie Textfelder im Rechnungs-CSV erhalten am Exportboundary
  eine sichtbare `Text: `-Markierung. Originaldaten/Provenienz und negative
  numerische Betraege bleiben unveraendert.
- M17: Der vorbereitete, weiterhin deaktivierte Talk-Rueckkanal unterstuetzt
  jetzt HTTPS-URLs mit privater RFC1918-IP oder IPv6-ULA statt eines DNS-Namens.
  Die IP muss exakt der einzigen freigegebenen Webhook-Zieladresse entsprechen;
  Port 443, exakter Webhookpfad und vollstaendige TLS-/IP-SAN-Pruefung bleiben
  verpflichtend. Nextcloud selbst behaelt seine DNS-Basis-URL. Zertifikat,
  Vertrauensimport und produktive Aktivierung bleiben separate Betriebsschritte.
- M17: Der optionale Stackdienst `talk-proxy` integriert den digestgebundenen
  Caddy `2.11.7` und einen begrenzten Webhook-Guard in das bestehende signierte
  Proxy-Rollenimage. Er bleibt standardmaessig ausgeschaltet und publiziert
  nach separatem Opt-in nur HTTPS an der ausgewaehlten privaten Agent-IP.
  Nextcloud-Quell-IP, exakter POST-Pfad, Body-, Zeit-, Rate- und
  Parallelitaetsgrenzen bleiben fail-closed; bestehende Rollenlimits werden
  nicht erhoeht.
- Die private Talk-CA bleibt persistent in einem ausschliesslich vom Proxy
  gemounteten PKI-Verzeichnis. Nur ihr oeffentliches Rootzertifikat wird
  exportiert; Trustimport erfolgt nicht automatisch. Offlinebackup und
  Rollback erfassen CA und vorherigen Proxy-Laufzustand auch bei einer
  fehlgeschlagenen Erstaktivierung. Die Entwicklung installiert keine
  produktiven Zertifikate und aktiviert weder Proxy noch Talk-Kanal.

## 3.4.0-r29.0.6 – Sichere manuelle Originalmail-Weiterleitung

- Der native Agent-Werkzeugvertrag enthaelt einen getrennten
  `mail.forward-draft`-/`mail.forward-send`-Ablauf fuer exakt ausgewaehlte
  Nachrichten. Die vollstaendige Originalmail und alle Originalanhaenge werden
  als digestgebundene `original-message.eml.zip` weitergegeben.
- Vor Entwurf und Versand prueft ClamAV fail-closed die komplette Rohmail und
  jeden physischen Anhang; der Versand liest die Quelle erneut und bricht bei
  geaendertem SHA-256 vor SMTP ab.
- Das ZIP wird mit begrenztem Zusatzspeicher atomar in eine temporaere
  mode-0600-Datei geschrieben. Entwurf und Versand bleiben getrennt, und der
  Versand erfordert weiterhin eine native Einmalfreigabe.
- Die Alpine-3.22-Pins fuer Python und Zeitzonendaten folgen den aktuell
  verfuegbaren, weiterhin exakt festgelegten Revisionen. Der signierte
  `r29.0.4`-Kandidat brach deshalb vor Imageveroeffentlichung ab und wurde nie
  promotiert oder produktiv installiert.
- Der signierte `r29.0.5`-Kandidat wurde ebenfalls vor Registry-Publikation
  verworfen, nachdem der aktualisierte CVE-Scan `CVE-2026-90711` in der
  Upstream-Abhaengigkeit `proxy-addr 2.0.7` erkannte. `r29.0.6` ueberlagert sie
  reproduzierbar aus einem separaten integritaetsgebundenen Lockfile mit
  `proxy-addr 2.0.8`; die Critical-Policy bleibt ausnahmslos fail-closed.

## 3.4.0-r29.0.3 – Vollstaendige Terminfreigaben und CalDAV-Kompatibilitaet

- Terminfreigabemails enthalten die vollstaendige Originalmail wieder als
  `original-message.eml.zip`; der Versand erfolgt wie bei Weiterleitungen ohne
  nachgelagerte IMAP-Kopie im Gesendet-Ordner.
- Fuer Nextcloud bestimmte Kalenderobjekte enthalten keine `METHOD`-Eigenschaft
  mehr und erfuellen damit den CalDAV-Speichervertrag.
- Regressionstests pruefen den ZIP-Anhang samt Empfaenger und Reply-To sowie
  die METHOD-freie Kalendererstellung.

## 3.4.0-r29.0.2 – Sichere Worker-Startabnahme

- Frische Worker-Heartbeats mit `state=starting|waiting|queued`,
  `result=unknown` und ohne abgeschlossenen Lauf gelten waehrend der
  absichtlichen Startverzoegerung als `in-progress`.
- Bereits abgeschlossene fehlgeschlagene Laeufe bleiben weiterhin fail-closed
  sichtbar; die Korrektur verdeckt keine echte Workerstoerung.
- Der begrenzte Agent-CLI-Logtail aus r29.0.1 bleibt enthalten, und kein
  Runtime-Speicherlimit wird erhoeht.

## 3.4.0-r29.0.1 – Speichersicherer Agent-CLI-Status

- Der Container-Statuspfad liest wachsende Workerlogs nicht mehr vollstaendig in
  den Agent-CLI-Prozess, sondern nur noch einen seek-basierten 16-KiB-Tail.
- Die bestehende Diagnosegrenze von 8000 Zeichen bleibt erhalten und weist
  ausgelassene Bytes sichtbar aus.
- Ein Sparse-Log-Regressionstest und die Probe gegen das produktionsgrosse
  Supervisor-Log sichern den Fix ohne hoehere Runtime-Speicherlimits ab.

## 3.4.0-r29 – Belegte Agentenwerkzeuge, Mailindex und Betriebsstabilitaet

- Stabilisierung/M16.10: Die unabhaengige lokale Gesamtpruefung deckt Tests,
  Coverage, statische Analyse, Wheel, drei Rollenimages, SBOM, lokale
  Provenance, Secret-/CVE-Scan, reproduzierbare OCI-Exporte und die
  hermetischen M8-/M11- bis M15-Szenarien ab. Ein dabei gefundener
  checkoutgebundener Wheel-Testpfad und ein fehlendes Package-Budget wurden
  korrigiert. Die Abnahme bleibt ehrlich gesperrt, solange CI, r29-Identitaet,
  signierter Tag, Registry-Digests, Cosign und Rollbacksatz nicht belegt und die
  getrennten Promotionsfreigaben nicht erteilt sind.
- Stabilisierung/M16.6: Risikokritische Orchestrierungs-, Bridge-, Jobloop- und
  Connectorpfade besitzen direkte Verhaltenstests; Testcollection und
  Modulcoverage sind an den Vorhercommit gebunden. Reine Jobprofil- und
  Laufentscheidungen sind aus dem I/O-Loop extrahiert, waehrend Ruff- und
  mypy-Altlasten keine neuen Befunde zulassen.
- Stabilisierung/M16.5: Rollenlokale Cgroup-, Host-, OOM-, Exit- und
  Latenzevidenz trennt Container, Childprozess und Fremdlast. Bestehende
  Ressourcenlimits bleiben unveraendert; grosse Toolantworten werden erst nach
  vollstaendiger Erfassung digestgebunden begrenzt und verlieren sichtbar den
  Vollstaendigkeitsclaim.
- Stabilisierung/M16.4: Persistierte Nextcloud-, Kalender-, Aufgaben-,
  Adressbuch-, Deck- und Dateireferenzen werden nur noch ueber stabile ID,
  kanonische URL, Komponententyp, Rechte und Discovery-Fingerprint akzeptiert.
  Fehlende, doppelte, stale oder fuzzy Ressourcen bleiben fail-closed und
  erhalten einen expliziten Migrationsplan statt stiller Ersetzung.

- Stabilisierung/M16.9: Ein synthetisches Eval vergleicht Lexik,
  Thread-/Tagkontext, digestgebundene lokale Embeddings und Hybrid-Retrieval
  nach Precision, Recall, Abstention, Fehlklassifikation, Latenz, Rechen- und
  Speicheraufwand. Weil Hybrid-Recall nur bei sinkender Precision steigt,
  bleibt Semantic Search deaktiviert. Ein separater authentisierter
  AF_UNIX-RPC-Prototyp belegt geschlossene Tool-/Schema-/Approvalgrenzen,
  Replay-, Deadline-, Backpressure-, Crash- und Antwortgroessenbehandlung,
  bleibt aber ausserhalb von Toolkatalog, Compose und Produktivruntime.

- Stabilisierung/M16.8: Rechnungs-Audit und Einzelpreview weisen Originalhash,
  Scanner-/Extraktorversion, Feldprovenienz und Datumsrollen aus; abweichende
  Pfade werden nur als backup-, ETag- und SHA-gebundener No-overwrite-Plan
  dargestellt. Portfolio-Doctor trennt `off`, Konfigurationsgrenze, Mapping,
  Frische und Provider-Entitlement, sodass ein bewusst ausgeschalteter Job kein
  falscher Stackfehler ist und fehlende Daten nie durch erfundene Fallbacks
  ersetzt werden.

- Stabilisierung/M16.7: Neue Mailklassifikationen speichern vor spaeterem
  Feedback einen append-only, inhaltsarmen Feature-/Regel-/Modell-/Kombinations-
  Snapshot mit gehashten Sender-/Threadgruppen. Legacyfeedback ohne diesen
  Nachweis bleibt ausserhalb der belastbaren Komponentenmetriken. Die
  Evaluation berichtet Accuracy, Coverage, False Positive, False Negative und
  Abstention getrennt, nutzt einen sender-/threadbereinigten zeitlichen Holdout
  und priorisiert `relevant-not-forwarded` sowie `spam-forward-risk`, ohne
  Regeln automatisch zu aktivieren oder historische Mails zu verschieben.

- Stabilisierung/M16.3: Nextcloud-Dateien, CardDAV-Kontakte und CalDAV-Termine
  verwenden metadata-first ETag-Abgleich, eine abgeleitete Locator-Inventur
  und begrenzte, digestgebundene Wiederaufnahme. No-op stoppt vor Download,
  Parsing und Projektionswrite; Delete, eindeutiger Move, Cursorreset,
  Providerfehler und Crash bleiben fail-closed. Die bestehende Schedulerqueue
  besitzt feste Klassen von interaktiv bis background und gibt zwischen
  Sync-Batches das Lease frei, sodass zeitkritische Mailarbeit ohne Praemption
  anlaufen kann.
- Stabilisierung/M16.2: Scheduler, Containerworker, Mailtelemetrie, Jobstatus und
  Monitoring verwenden einen gemeinsamen inhaltsarmen Run-/Attempt-/Parent-
  und Jobvertrag sowie sieben geschlossene Resultatklassen. Leaseverlust,
  Crash und Retry bleiben als getrennte Attempts sichtbar, verschachtelte
  Mail-/Indexlaeufe werden im Gesamtbericht nicht doppelt gezaehlt. Nextcloud-
  No-ops erneuern den erfolgreichen Frischenachweis ohne erfundenen
  Datenwechsel; Alerts besitzen stabile Ursachen, belegte Aufloesung und eine
  kontrollierte Ablaufzeit.
- Stabilisierung/M16.1: Der maschinenlesbare Releasekandidat bleibt bis zur
  Gesamtabnahme explizit blockierter Draft. Ein neuer Validator bindet den
  spaeteren Quellcommit, `RELEASE.json`, signierten Tag, drei OCI-Rollen,
  SBOM/Provenance/Cosign und den signierten Rollbackrollensatz. Main-Promotion,
  Imageveroeffentlichung und Produktivdeployment besitzen getrennte Freigaben;
  die CI liest die Imageversion aus `RELEASE.json` statt aus einer zweiten
  hartcodierten Quelle.
- Stabilisierung/M16.0: Ein datenschutzarmer, schema- und regressionstestbarer
  Baseline-Harness bindet lokale Release-, Manifest-, Test-, Coverage-,
  Static-Analysis-, Komplexitaets- und synthetische Mailmessungen an den exakten
  Quellcommit. Mindestens drei Wiederholungen liefern p50/p95; nicht
  freigegebene Image-, Container- und Produktivmessungen bleiben sichtbar
  `not-measured`. Ein priorisiertes Risikoregister weist jedes offene Risiko
  einem Owner und Zielpaket zu, ohne Produktverhalten zu aendern.
- Kalender: Der Mail-/Kalender-Kompatibilitaetspfad laesst eine veraltete
  Kalender-ID nicht mehr die aktuelle zentrale VEVENT-Auswahl uebersteuern.
  Liefert die alte ID exakt null Treffer, darf ausschliesslich die bereits
  konfigurierte direkte Kalenderressource als exakter Fallback verwendet
  werden. Mehrdeutigkeit, fehlendes VEVENT oder fehlendes Create-Recht bleiben
  fail-closed; Doctor und Writepfad melden die tatsaechlich verwendete
  Ressourcen-ID.
- Agent/M15: Die argv-only Toolbridge prueft offene Kommando-Platzhalter nun
  ausschliesslich am registrierten Template, bevor Nutzerdaten eingesetzt
  werden. RFC-konforme Mail-IDs in spitzen Klammern und entsprechender
  Entwurfstext bleiben dadurch unveraenderte Einzelargumente und loesen bei
  `mail.reply-draft` nicht mehr faelschlich `unresolved-command-template` aus;
  unbekannte Template-Platzhalter bleiben fail-closed blockiert.
- Agent/M15: Der Abschlussguard blockiert nun auch angekündigte Mailversände und
  andere externe Schreibaktionen, wenn die aktuelle Nutzeranfrage lediglich den
  Status abfragt und deshalb keine turngebundene Aktionsverpflichtung existiert.
  Ein Modell darf damit nach einem fehlgeschlagenen oder nicht ausgeführten
  Versand keinen autonomen Wiederholungsversuch versprechen.
- Runtime/M15: Der periodische Mailindex-Reconcile erhält nun den bereits in
  Werkzeugvertrag und Scheduler festgelegten Laufzeitrahmen von 3600 Sekunden,
  auch wenn eine erhaltene produktive `.env` noch den obsoleten
  600-Sekunden-Schlüssel enthält. Ein nachweislich neuerer gemeinsamer
  Mail-Owner-Zyklus wird als transparenter `recovery_pending`-Zustand bewertet,
  sodass ein Reparaturimage nicht am älteren Fehler-Heartbeat zurückgerollt
  wird; ein Fehler desselben neuen Zyklus bleibt fail-closed. Tiefe Diagnosen
  lesen für `mail-index` jetzt das tatsächliche gemeinsame `mail.log`.
- Build/M15: Die weiterhin exakt gepinnten Alpine-3.22-Laufzeitpakete
  `ca-certificates` und `tzdata` folgen den im Upstream-Repository verfügbaren
  Revisionen, damit Rollenimages reproduzierbar gebaut, gescannt und signiert
  werden können.
- Agent/M15: Der native Approval-Resume behaelt jetzt die urspruengliche
  Run-/Toolcall-Bindung auch dann, wenn OpenClaw die Tool-Factory nach der
  Freigabe ohne denselben Laufkontext fortsetzt. Fehlende, abgelaufene oder
  verbrauchte Nonces liefern vor Prozessstart typisierte
  `approval-required`-Evidenz statt eines unstrukturierten Toolfehlers. Ein
  blosses `/approve` wird nicht mehr empfohlen; Chatfreigaben benoetigen die
  aktuelle Dialog-ID und `allow-once`.
- Der letzte Antwortschutz korreliert den Lauf ueber die Run-ID des
  `reply_payload_sending`-Events, auch wenn dessen Message-Kontext keine Run-ID
  traegt. Blockierte Kalenderablaeufe duerfen nicht mehr mit einer ungebundenen
  Ja/Nein-Retryfrage enden, sondern nennen den belegten Fehler und eine
  vollstaendige neue Handlungsanweisung.
- Mail/M15: Antwort- und neue Mailentwuerfe gelten nicht mehr als abgeschlossene
  Sendewirkung. Der vollstaendige Entwurf endet als `approval-required`; nur eine
  spaetere ausdrueckliche Versandanweisung darf den unveraenderten Draft ueber
  seinen eigenen nativen Allow-once-Dialog senden. Replay und stale Approval
  werden ohne Launcher- oder externe Write-Ausfuehrung blockiert.
- Agent/M15: Explizite Ausfuehrungswuensche erzeugen im nativen Plugin eine
  turngebundene Aktionsverpflichtung. `before_agent_finalize` erlaubt hoechstens
  eine Korrekturrunde; Zukunftsversprechen, Wartebitten, Schweigen und
  Meta-Ankuendigungen werden ohne belegten Terminalzustand fail-closed ersetzt.
- Kalender/M15: Der neue registrierte Mail-zu-Kalender-Pfad scannt eine exakt
  gebundene Raw-Mail samt physischen Anlagen, erzeugt eine deterministische
  read-only Vorschau mit Feldprovenienz und legt nach eigener Einzelfreigabe
  genau einen unveraenderten Kandidaten create-only an. Stale Digests,
  unvollstaendige Zeiten und unbekannte Zeitzonen werden blockiert.
- Kalender/M15: Ein Create gilt erst nach eindeutigem UID-/ETag-Read-back und
  Vergleich von Titel, Zeit, Ort und Beschreibung als erfolgreich. Mehrere
  Termine behalten getrennte Kandidatendigests, Approvals und ActionPlans;
  Teilerfolg ist kein Gesamtabschluss und loest keinen Remote-Rollback aus.
- Agent/M15: Die Zustandsmaschine erzwingt die Reihenfolge aus Mailauswahl,
  exaktem Lesen, vollstaendiger Vorschau und einzelnem Write. Direkte
  Step-Spruenge, Rueckfragen aus einem fremden Werkzeug sowie ein nur noch
  vorhandener, aber inhaltlich abweichender Kalendertermin werden fail-closed
  blockiert. Ein hermetischer Rollenimage-Test prueft den echten Pluginpfad mit
  Scripted Replies, Einmalfreigabe, Replay, Timeout, Netzfehler und Teilerfolg.

- Mailindex/Betrieb: Ein vollständig erfolgreicher No-op-Reconcile erneuert nun
  atomar den Frischenachweis der Root-Projektion, ohne Content, Partitionen,
  Parser, ClamAV, FTS oder Modell erneut auszuführen. Der Sync importiert den
  neu belegten Zeitstempel auch bei unveränderter kryptografischer Generation;
  dadurch bleibt der periodische Index im ruhigen Postfach suchfähig. Eine
  erstmalige asynchrone Containeraktivierung wird bis zum ersten Heartbeat als
  `starting` statt als falscher `timer-inactive`-Fehler quittiert. Bei dem
  absichtlich gemeinsam genutzten Mail-Owner belegt dessen frischer Heartbeat
  außerdem die Worker-Lebendigkeit, während der Reconcile in der
  Scheduler-Warteschlange steht; reine Queue-Wartezeit löst keinen Alarm aus.
- Mailindex/M14.8: Die lokale Suche berücksichtigt nur noch Dokumente der
  neuesten v2-Indexgeneration mit kanonischer `content_id`; historische
  Monolith-Dubletten ohne Locator können damit keinen aktuellen Treffer mehr in
  einen unvollständigen Serverfallback verwandeln. Treffer-Locators und das
  anschließende exakte Mail-Lesen werden bei konfiguriertem nativen Indexpfad
  über UID und UIDVALIDITY mit demselben strikt read-only IMAP-Connector
  geprüft. Der registrierte `mail index shadow`-Befehl läuft außerdem wieder
  über den Personal-Assistant-Handler statt über eine CLI ohne diesen Befehl.
- Runtime/M14.8: Bereits vollständig migrierte Knowledge-Datenbanken werden
  beim Start eines Diagnose- oder Suchprozesses nur noch durch read-only
  Schemaabfragen verifiziert. Ein parallel laufender regulärer Sync-Writer wird
  dadurch nicht mehr von erneutem DDL beziehungsweise `PRAGMA user_version`
  blockiert; unvollständige oder ältere Schemata durchlaufen unverändert den
  exklusiven Migrationspfad.
- Agent/M13: Die generierten Pluginmetadaten markieren ausschließlich reine
  read-only Werkzeuggruppen als `replaySafe`. Damit kann OpenClaw den einmaligen
  Evidenzguard-Korrekturlauf nach einer unvollständigen Mailsuche ausführen,
  statt eine unbelegte definitive Negativaussage nach einem vermeintlich
  seiteneffektbehafteten Toolaufruf zu finalisieren. Schreibwerkzeuge bleiben
  ausdrücklich nicht replay-sicher.
- Mailindex/M12-Rollout: Der Container-Sync liest den autoritativen, vom nativen
  IMAP-Backfill und Reconciler gepflegten v2-Pfad
  `search_backfill_v2/projection` statt der historischen partiellen
  `search_documents`-Projektion. Damit kann ein vollstaendig verifizierter
  Vollkonto-Backfill tatsaechlich transaktional in FTS und Locatorindex gelangen;
  fehlende, partielle, manipulierte oder veraltete Generationen bleiben
  fail-closed.
- Runtime/Nextcloud: Direkte registrierte `docker exec ... assistant.sh`-Aufrufe
  laden nun neben den fest gemounteten Rollenvariablen auch den atomar erzeugten
  öffentlichen CA-Vertrauenspfad. Insbesondere tiefe Jobchecks verwenden damit
  dieselbe TLS-Kette wie PID 1 und `agent-cli`, statt einen falschen
  `CERTIFICATE_VERIFY_FAILED`-Alarm zu erzeugen.
- Security/M14: Ein inhaltsfreier `mail index blocked`-Report bindet jeden
  Antivirusfund an Run, Quelle, Mailbox-ID und Raw-SHA-256. Das neue
  `mail.index.quarantine` verschiebt nach eigener expliziter Einzelfreigabe nur
  eine erneut bytegenau sowie ohne Cache als infiziert bestaetigte Nachricht in
  den fest konfigurierten Malware-Ordner. Policy, Mail-Owner-Lock, idempotenter
  ActionPlan und inhaltsfreies Audit bleiben verpflichtend; Bulk, Zielwahl,
  Hashkonflikt, unklarer Nachscan und automatischer Retry sind gesperrt.
- Mailindex/M14: `Agent/Virusverdacht` wird vor jedem Raw-Fetch aus Backfill und
  Reconcile ausgeschlossen und in Plan, Ergebnis, Status und autoritativer
  Coverage als `malware-quarantine-not-searchable` ausgewiesen. Nach
  freigegebenen Einzelquarantaenen ersetzt `mail index backfill --restart` nur
  den lokalen unvollstaendigen Checkpoint; normaler Resume und separate
  Jobfreigabe bleiben unveraendert.
- Betrieb/M14.8: Der produktive Canary belegte 68 Nachrichten und 14.203.451
  Byte. Der erste Vollbackfill blieb nach 7.876 Nachrichten, 985.296.943 Byte
  und sechs fail-closed infizierten Fundstellen kontrolliert unvollstaendig.
  Keine IMAP-/Providerflags wurden geschrieben und der Indexjob bleibt aus.

- Security/M14: Der vorhandene Signatur-Updater bleibt alleiniger Writer,
  während ein neuer non-root `clamd` ohne Netzwerk die Datenbank resident lädt.
  Gateway, Mailworker und Operator-CLI streamen Scanbytes über einen privaten,
  read-only gemounteten Unix-Socket; Clean, Malware, Socketfehler und
  Standalone-Fallback werden getrennt und ohne Inhaltsdaten diagnostiziert.
- Mailindex/M14: Backfill und Reconcile verlangen vor jedem Lauf einen gesunden
  Daemon mit frischer belegter Signaturidentität. Ein funktionierender, aber
  langsamer `clamscan`-Fallback bleibt für begrenzte Einzeloperationen erhalten,
  kann jedoch keine Indexbereitschaft oder vollständige Generation vortäuschen.
  Produktiver Canary, Vollbackfill und Jobaktivierung bleiben getrennt
  freizugebende M14.8-Betriebsaktionen.
- Deployment/M14: Der einmalige Socket-Initialisierer deaktiviert bei genau
  einer retained Logdatei explizit die Kompression des Docker-Logtreibers. Das
  verhindert einen vom Docker-Daemon abgelehnten Containerstart; ein
  Compose-Regressionstest sichert die zulässige Optionskombination. Beim ersten
  Rollback auf einen Vor-M14-Stack bleibt das bereits verifizierte M14-
  Maintenance-Image nun für `clamd` und seinen Socket-Initialisierer gemeinsam
  erhalten, statt den Initialisierer aus einem alten Image ohne das Skript zu
  starten. Nach dem expliziten `clamd`-Gesundheitscheck starten Gateway und
  Worker ohne erneutes Traversieren dieser One-shot-Abhängigkeit, sodass der
  aktive Socket weder entfernt noch neu initialisiert wird. Der Initialisierer
  normalisiert außerdem ein vom vorherigen Daemonlauf als `100:101` geerbtes
  Volume mit der bereits erlaubten `CHOWN`-Capability, bevor er dessen Modus
  setzt; eine Erweiterung um `FOWNER` ist nicht nötig.

- Mail/Agent: Die kontoweite Suche normalisiert nun auch die eng begrenzte
  deutsche Orts-/Namenspraeposition `am`, waehrend alle bedeutungstragenden
  Begriffe weiterhin gemeinsam erfuellt sein muessen. Dadurch verdeckt ein
  Suchtext wie `Praxis am Marktplatz` keinen vorhandenen Absender-/Betrefftreffer
  mehr. Ein synthetischer Verhaltensfall und der Antwortguard verhindern
  zugleich, dass ein unvollstaendiger Nulltreffer als definitive Abwesenheit
  formuliert wird.
- Mail/Agent: Die neue read-only Operation `mail.recent` ermittelt die letzten
  eingegangenen Nachrichten kontoweit aus ihren aktuellen IMAP-Ordnern. Sie
  bleibt damit auch korrekt, wenn Mail-Worker oder Mailclient den Posteingang
  bereits geleert haben, schliesst bekannte Gesendet-/Entwurfsordner aus und
  macht Teilfehler, Trunkierung, Sortierung und aktuelle Fundordner explizit.
- Mail/Agent: Der native Werkzeugvertrag routet Fragen nach den letzten oder
  zuletzt eingegangenen Mails ohne Pflichtargumente auf `mail.recent` statt auf
  eine unvollstaendige `INBOX`-Liste. `mail.list` bleibt auf einen vom Nutzer
  konkret genannten Ordner begrenzt; synthetische Regressionstests sichern
  Verschiebungen, globale Sortierung, Ordnerausschluesse und Fehlertransparenz.
  Der Produkt-CLI-Dispatcher fuehrt die Operation nun nachweislich ueber den
  registrierten internen Handler aus und faellt nicht mehr in den inkompatiblen
  Mail-Agent-Unterprozess zurueck.

- Agent/M13: Ein imageeigenes OpenClaw-Plugin exponiert 158 registrierte
  Katalogoperationen als 19 strukturierte Domaenenwerkzeuge. Argumente werden
  streng validiert und ausschliesslich als argv/stdin an den festen
  Personal-Assistant-Launcher uebergeben; rohe Fach-Execs, gepunktete Tool-IDs
  und generische Secretpfade werden technisch blockiert.
- Agent/M13: Ein deterministischer Router fordert fuer explizite Fachdomaenen
  aktuelle read-only Evidenz, ohne selbst Writes, Jobs oder Rechte ausloesen zu
  koennen. Local-write/Write behalten ihren bestehenden Vertrag und benoetigen
  eine an Turn, ToolCall, Operation, Argumentdigest und Ablaufzeit gebundene
  `allow-once`-Freigabe.
- Agent/M13: Der turnbezogene Evidenz- und Antwortguard verhindert unbelegte
  Produktversions-, Nulltreffer-, Zustands- und Schreiberfolgsbehauptungen. Nach
  genau einem Revisionsversuch ersetzt er die Antwort fail-closed. Ein
  synthetisches 16-Fall-Korpus, Generator-/Driftchecks und ein hermetischer
  OpenClaw-Pluginlauf sichern das Verhalten ohne produktive Daten oder Writes ab.
- Agent/M13: Die Plugininitialisierung ist mit dem synchronen OpenClaw-
  Discovery-Loader kompatibel und verwendet kein Top-Level-`await` mehr. Der
  hermetische Image-Test wertet den Runtime-Inspect nun inhaltlich aus und
  verlangt `loaded`, 19 registrierte Toolfabriken, fünf typisierte Hooks sowie
  eine leere Diagnoseliste; ein nur mit Exitcode 0 beendeter, intern jedoch
  fehlgeschlagener Pluginload kann dadurch nicht mehr grün bleiben.
- Agent/M13: Fabrikbasierte native Werkzeuge werden OpenClaw zusätzlich mit
  ihrem statischen Namen registriert. Damit sind unter anderem
  `personal_assistant_portfolio_read` und die übrigen 18 Domänenwerkzeuge im
  tatsächlichen Agentenlauf auswählbar. Der Image-Test vergleicht nun die
  veröffentlichten Runtime-Namen exakt mit dem generierten Vertrag und erkennt
  eine nur intern vorhandene, aber für den Agenten unsichtbare Toolfabrik.
- Agent/M13: Das weiterhin begrenzte OpenClaw-Profil `coding` nimmt das
  imageeigene Plugin nun explizit und ausschließlich über
  `tools.alsoAllow: ["personal-assistant-tools"]` hinzu. Dadurch passieren die
  19 registrierten Namen auch den effektiven Laufzeitfilter; fremde Plugins und
  Fachrechte werden nicht mitfreigeschaltet.
- Agent/M13: Die 19 nativen Domaenenwerkzeuge verwenden nun ein von lokalen
  Providern verlaesslich sichtbares, flaches JSON-Schema mit explizitem
  Operations-Discriminator und operationbezogenen Pflichtfeldsignaturen. Bei
  bekannter ISIN verlangt der Portfoliovertrag eindeutig
  `portfolio.mapping.suggest` mit `arguments.isin`; `mapping.discover` bleibt
  auf Namen/Ticker ohne bekannte ISIN begrenzt. Ein leerer, wiederholt
  fehlschlagender Mappingaufruf und Websuche als Ersatz werden dadurch nicht
  mehr als gueltiger Ablauf beschrieben.
- Agent/M13: Plugin-Freigaben verwenden die vom gepinnten OpenClaw-Gateway
  akzeptierten Schweregrade `warning` und `critical` statt der ungueltigen
  Werte `medium` und `high`. `allow-once`, Nonce-/Argumentbindung und
  fail-closed Timeout bleiben unveraendert.
- Agent/M13: Ungueltige native Toolargumente werden vor jedem CLI-Prozess als
  strukturierter `invalid-arguments`-Befund zurueckgegeben. Danach darf innerhalb
  desselben Laufs genau ein veraenderter und vollstaendiger Korrekturaufruf
  folgen; ein erneut ungueltiger Versuch wird vor der Ausfuehrung blockiert und
  ungueltige Writes erhalten keine Freigabe. Das verpflichtend
  aktivierte OpenClaw-`tools.loopDetection` warnt ab zwei Wiederholungen und
  blockiert einen unveraenderten Aufruf nach drei identischen No-Progress-
  Ergebnissen; der vierte identische Versuch wird nicht mehr ausgefuehrt.
  Damit kann ein Modellfehler nicht mehr dutzendfach denselben Connector
  aufrufen.
- Build: Die weiterhin exakten Alpine-3.22-Paketlocks fuer `jq` und `rsync`
  folgen den aktuell im gepinnten Repository verfuegbaren Revisionen, damit der
  Rollenbuild den M13-Runtimefix reproduzierbar erzeugen kann.

- Agent/Nextcloud: Der Skill-Trigger nennt Nextcloud-Dateien, Cloud-Dokumente,
  WebDAV und Rechnungsarchive jetzt explizit. Der Agent muss den registrierten
  nativen Connector zuerst ueber `nextcloud list`, bei Rechnungen ueber
  `invoices status`/`invoices files` und bei Inhaltsbegriffen ergaenzend ueber
  `search` verwenden; er darf nicht mehr vorab nach lokalem Mount, Hostpfad, API,
  weiterem Skill oder Upload fragen. Die Live-Dateiliste kennzeichnet
  tiefenbegrenzte Ergebnisse nun maschinenlesbar als unvollstaendig, statt einen
  falschen Nulltreffer zu ermoeglichen.

- Mailindex/M12: Das explizit freigegebene `--max-runtime`-Budget von Canary,
  Backfill und Reconcile wird nun bis zur nativen IMAP-Sitzung durchgereicht.
  Der enge Capability-Probe behaelt sein unabhaengiges 120-Sekunden-Limit;
  dadurch kann ein 600-Sekunden-Canary nicht mehr nach 120 Sekunden mit
  `IMAP-Gesamtlaufzeitlimit erreicht` abbrechen.
- Mailindex/M12: Trifft der planmaessige Mail-Worker waehrend eines manuellen
  Canary auf die belegte Single-Writer-Sperre, wird genau dieser bekannte
  Exitcode kontrolliert vertagt. Es startet kein Reconcile und der erwartete
  Sperrkonflikt erzeugt keinen falschen Mail-Dienstausfall; alle anderen
  Fehlercodes bleiben unveraendert sichtbar.
- Mailindex/M12: Ein strikt read-only nativer IMAP-Inventory-Connector liefert
  vollständige LIST-/UID-Snapshots, UIDVALIDITY, UIDNEXT, gezielte
  `BODY.PEEK`-Nachweise und abgestufte Ordneridentität. Sein Port kann keine
  IMAP-Schreiboperation ausdrücken; TLS, fester Secret-Mount, Laufzeitlimits und
  inhaltsfreie Fehlerkategorien bleiben fail-closed.
- Mailindex/M12: Backfill und Reconcile wählen den Connector typisiert. Ein
  externer Move, Copy oder Delete wird aus vollständigen Snapshots abgeleitet;
  bereits gescannter und geparster Inhalt bleibt erhalten. Ohne serverseitigen
  Objektnachweis wird höchstens der neue Kandidat einmal gehasht, nicht erneut
  klassifiziert, per OCR verarbeitet, in FTS aufgebaut oder eingebettet.
- Mailindex/M12: Capability-Probe, enger Ordner-Canary, technischer
  Shadowvergleich und der standardmäßig ausgeschaltete `mail-index`-Job sind
  registrierte Werkzeuge. Der Job läuft nach gesonderter Aktivierung seriell im
  vorhandenen Mail-Owner und besitzt eigenen Sollzustand und Heartbeat.
- Agent/M12: Jede Hybrid- und lokale Mail-Suche liefert ein maschinenlesbares
  Urteil `matches`, `no-match` oder `inconclusive`. Nur `no-match` erlaubt eine
  definitive Negativaussage; Teilscan, Stale-Status, Filtergrenze, Ordnerfehler
  oder Trunkierung verbieten sie explizit.
- Abnahme/M12: CI führt zusätzlich eine isolierte native
  Inventory-/Move-/Copy-/Delete-Integration im unveränderlichen Rollenimage aus.
  Produktiver Capability-Probe, Canary, Vollbackfill und Jobstart bleiben
  getrennte Betriebsstufen; diese Entwicklung verändert weder `/srv/openclaw`
  noch ein produktives Postfach oder einen Jobzustand.
- CI/M12: Der gehärtete Integrationscontainer läuft mit der numerischen UID/GID
  des unprivilegierten Runner-Benutzers; State-Tmpfs und Ergebnis-Mount besitzen
  damit denselben Schreibvertrag. Root-Ausführung bleibt verboten, während der
  Abnahmenachweis auf lokalen Hosts und GitHub-Runnern reproduzierbar entsteht.
- Betrieb/M12: Der Container-Jobstatus unterscheidet den logischen
  `mail-index`-Sollzustand vom gemeinsam genutzten Mail-Worker. Ein laufender
  Mail-Owner bei bewusst ausgeschaltetem Index gilt damit korrekt als
  `mail=ON` und `mail-index=OFF`, statt den gesicherten Rollout mit einem
  falschen `unexpected-on` abzubrechen.

- Container/ClamAV: Die weiterhin hart begrenzte Maintenance-Rolle erhaelt 2 GiB
  statt 512 MiB Arbeitsspeicher. Damit kann `freshclam` eine vollstaendige neue
  Signaturdatenbank im gesicherten Rolloutfenster validieren, ohne vom
  Container-Memory-Limit mit Signal 9 beendet zu werden; Download-, TLS-,
  Datenbanktest-, Backup- und Rollback-Gates bleiben unveraendert fail-closed.

- Sicherheit/Agentenrouting: OpenClaws generische Dateiwerkzeuge werden bei
  jedem Containerstart mit `tools.fs.workspaceOnly=true` auf den kontrollierten
  Workspace begrenzt. Der Skill und die Live-Capabilities verbieten nun
  ausdruecklich, nach einem Fachfehler `secrets.env`, Secret-Mounts oder deren
  Elternverzeichnisse zu lesen, aufzulisten oder per Shell zu durchsuchen.
  `missing_environment` wird ausschliesslich ueber das registrierte
  Status-/Doctor-Werkzeug und ohne Secretwerte diagnostiziert.

- Betrieb: Das releaseweite Profil `operations.profile = "standard"` wird jetzt
  bei jedem Prozessstart nach den persistenten Instanzwerten angewendet. Bereits
  aktivierte und eindeutig ausgewaehlte Mail-, Workspace-, Kalender-, Aufgaben-,
  Kontakt- und Deck-Ressourcen stellen dadurch ihre normalen nicht-destruktiven
  Werkzeuge sofort bereit, auch wenn eine alte `tools.toml` noch einzelne
  `allow_* = false`-Schalter enthaelt. Deaktivierte oder nicht ausgewaehlte
  Ressourcen, Credentials, Registry-/Serverrechte und konkrete Action-/UID-/
  ETag-Freigaben werden nicht erfunden oder erweitert; `restricted` bleibt die
  ausdrueckliche Betreiber-Notbremse.

- Container-Diagnosen ueber einen direkt gestarteten `assistant.sh` laden die
  bereits gemounteten rollenbezogenen Env-Dateien nun mit demselben strikten
  Parser wie PID 1. Dadurch melden Gateway-Checks via `docker exec` nicht mehr
  faelschlich fehlende Nextcloud-Zugangsdaten; Mount-, Rollen- und
  Schreibschutzgrenzen bleiben unveraendert.

- Rechnungen/Nextcloud: Das neue registrierte read-only Werkzeug `invoices
  files --limit 100` listet den tatsaechlich konfigurierten Remote-
  Rechnungsordner ueber den nativen Nextcloud-WebDAV-Connector. Skillrouting,
  Live-Toolkatalog und Verhaltensregression unterscheiden nun Remote-Dateien
  vom Rechnungsregister und verhindern die falsche Diagnose, es gebe wegen
  eines lokalen Workspace-Pfads keinen Nextcloud-Zugriff oder es muesse ein
  weiterer Skill installiert werden.
- Betrieb: Das einmalige, `agent-cli`-gebundene Profil `setup
  standard-operations --yes` aktiviert die normalen nicht-destruktiven
  Funktionen aller bereits eindeutig konfigurierten und berechtigungsgeprueften
  Ressourcen gemeinsam. Kalender-, Aufgaben- und Kontaktupdates benoetigen damit
  keine technischen Einzelfreigaben mehr; konkrete externe Aenderungen behalten
  ihre UID-/ETag-, Erwartungs- und Nutzerfreigaben, waehrend Loeschen,
  Ueberschreiben, Teilen, Massenaktionen, Credentials, Jobs und unbestaetigter
  Mailversand geschuetzt bleiben.
- Betrieb: Fehlende lokale Standardrechte blockieren das Profil nicht mehr trotz
  vorhandener Serverrechte. Der Profilbefehl prueft den exakt ausgewaehlten
  Workspace per Depth-0-WebDAV sowie Kalender, Aufgaben und Kontakte per
  CalDAV/CardDAV read-only und registriert nur aktuell bestaetigte Rechte. Eine
  fehlende, mehrdeutige oder unzureichend berechtigte Ressource bricht weiterhin
  vor der gemeinsamen Aktivierung ab; Ressourcenwahl, Server-ACLs und externe
  Daten bleiben unveraendert.
- Tasks: Das Agentenrouting schliesst bestehende Nextcloud-Aufgaben jetzt ueber
  die registrierte UID-/ETag-geschuetzte `tasks update --status COMPLETED`-
  Operation ab. Deaktivierte Updaterechte liefern einen separaten
  `agent-cli`-Setupplan; der absichtlich schreibgeschuetzte Gateway-Workspace wird
  nicht mehr als zu reparierender Backupfehler behandelt und eine interne Notiz
  gilt nie als Remote-Erfolg.
- CI: Der isolierte Containerjob erzeugt den synthetischen M11-Abnahmenachweis
  jetzt mit seinem durch `actions/setup-python` bereitgestellten Interpreter.
  Er setzt nicht mehr faelschlich die `.venv` eines anderen Jobs voraus.
- Mail search: Raw `himalaya` and shell-filter searches are now explicitly
  prohibited by the always-loaded agent contract. The runtime exposes a
  fail-closed guard at the public binary path while registered Assistant and
  worker calls use the verified internal Himalaya binary. This prevents a
  default-folder `envelope list | grep` miss from being reported as an empty
  whole-account result.

## Unreleased – M11 Mail-Suchindex

### Fail-closed Serverfallback nach produktiver M11-Gegenpruefung

- Der Himalaya-1.2-Pfad behandelt technisch erfolgreiche leere Backendqueries
  nicht mehr als autoritativen Vollkonto- oder Bodynachweis. Nulltreffer bleiben
  mit expliziten `filter_limitations` und `complete=false` fail-closed.
- Wenn die Providerquery keine Nachricht liefert, durchsucht ein bounded
  read-only Envelope-Fallback alle lesbaren Ordner nach Absendername,
  Adresse/Domain und Betreff. Dadurch werden positive Metadatentreffer auch nach
  externen Moves, etwa nach `Agent/Weitergeleitet`, wiedergefunden.
- Suchantworten nennen Providervertrag, Metadatenlimit, verwendete Matchfelder
  und fehlende Bodyverifikation. Natuerliche Verknuepfungen wie `Hass und Hatje`
  werden ohne das bedeutungslose Bindewort als Suchterme behandelt.
- Verhaltensregressionen bilden den falsch leeren Providerpfad, eine verschobene
  synthetische Mail, echte Nulltreffer und die Weitergabe aller Grenzen durch den
  Hybridpfad nach. Produktive Mails, Jobs, Konfiguration und `/srv/openclaw`
  bleiben unveraendert.

### M3-CI-Korrektur nach M11.8

- Der Layout-v3-Split versieht die getrennten Core- und Wissensdatenbanken nach
  der atomaren Tabellenbereinigung wieder mit ihrer jeweiligen SQLite-
  Schemaversion. Dadurch kann der isolierte M3-Statuslauf ein frisch aus einer
  kombinierten Datenbank migriertes Layout mit Wissensschema 5 korrekt als
  getrenntes Core-Schema 1 und Wissensschema 5 oeffnen.
- Ein Regressionstest prueft beide Schemaversionen und das anschliessende
  schreibfaehige Wiedereroeffnen ueber die produktive `AssistantStorage`-
  Pfadtrennung. Produktive Daten, Container und `/srv/openclaw` bleiben
  unberuehrt.

### M11.8 Gesamtabnahme und kontrollierte Rolloutgrenze

- Ein eigener hermetischer Compose-Stack prueft den zusammenhaengenden M11-Pfad
  mit synthetischem Fake-IMAP, ClamAV clean/found/error, Projektionspublisher,
  Sync-Worker, FTS, Fake-Embeddings und Gateway. Inkrementelle Mail, Move, Copy,
  Delete, Quarantaene, Ordnerrename, UIDVALIDITY, Netzverlust und SIGKILL/Restart
  werden ohne Hostports, Secrets, Produktivmounts oder externe Konten abgenommen.
- Die synthetischen M11.0-/M11.4-/M11.5-/M11.6-Benchmarks werden in einem
  inhaltsfreien M11.8-Bericht zusammengefuehrt. CI und Containerworkflow bewahren
  diesen sowie den inhaltsfreien Integrationsbericht als Artefakte auf.
- Ein Regressionstest behebt, dass korrekt tombstonte historische Contents nach
  einem autoritativen Delete die aktive Locatorabdeckung dauerhaft vergifteten.
  Retained History bleibt erhalten, zaehlt aber nicht mehr als aktives
  Suchdokument.
- Wheel- und Imageguards erkennen nun auch eigenstaendige Vektor-/Embedding- und
  Mailindex-Artefakte. Die zentrale Abnahmedokumentation trennt synthetische
  Entwicklungsabnahme, echtes semantisches Zielhardwaremodell und produktiven
  backup-/canary-/rollbackgesicherten Rollout.
- M11.8 fuehrt keinen produktiven Backfill, keine Reconciliation, keinen Jobstart,
  keine Mailaktion, keine Modellaktivierung, keine Main-Promotion, kein Tagging
  und keine Installation aus. Die fehlende autoritative UID-/UIDVALIDITY-/stabile
  Ordner-ID-Semantik des aktuellen Connectors bleibt produktiv blockierend.

### M11.7 Agentengerechte Hybrid-Suche und Live-Locator

- Der kompatible Einstieg `mail search` verwendet im Standardmodus den lokalen
  Index nur bei nachgewiesener Vollstaendigkeit, Autoritaet, Frische,
  FTS-Verfuegbarkeit und aktueller Locatorabdeckung. Alle anderen Zustaende
  fallen sichtbar auf die bestehende Serverabfrage zurueck; unvollstaendige
  Ergebnisse duerfen keine Abwesenheit belegen.
- `mail-hybrid-rrf-v1` fusioniert lexikalische, optionale semantische,
  strukturierte und Threadsignale deterministisch mit offengelegten Teilranks.
  Semantische Einzeltreffer bleiben ausdruecklich Kandidaten ohne Faktenstatus;
  Modell-, Proxy- oder Vektorfehler degradieren auf belegte Lexik.
- Die neuen read-only Werkzeuge `mail index status` und `mail index doctor`
  pruefen Generation, Coverage, Alter, FTS, Locator, SQLite und Embeddings. Plan,
  Backfill und Reconciliation behalten ihre getrennten Wirkungs- und
  Freigabevertraege.
- Positive lokale Treffer werden begrenzt gegen IMAP revalidiert. Ein eindeutiger
  externer Move kann neu aufgeloest werden, mehrere Kopien oder ein
  verschwundener Locator werden als Konflikt behandelt. `mail read` verlangt
  Ordner, Mailbox-ID und den unveraenderten erwarteten Betreff erneut.
- Die Suchantwort weist Vollstaendigkeit, Coverage, Frische, Generation,
  semantischen Zustand, Fallback, Ordnerfehler, Filtergrenzen und Trunkierung
  aus. Suchtext, Trefferinhalt und Modellantwort bleiben unvertrauenswuerdige
  Daten und koennen keine Aktion ausloesen.
- M11.7 startet keinen produktiven Indexlauf oder Job, zieht und aktiviert kein
  Modell und veraendert weder produktive Maildaten noch `/srv/openclaw`.

### M11.6 Versionierte lokale Embeddings und semantisches Retrieval

- `mail-embedding-v1` bindet Float32-Vektoren an Raw-SHA-256, normalisierten
  Retrievaltext und dessen Version, Chunkposition, Modellname, vollen
  Modelldigest und Dimension. Ordner, UID, Locator, Quarantaene und Occurrence
  sind bewusst kein Teil des Cachekeys; Move, Kopie und Quarantaenewechsel
  erzeugen deshalb keine neue Modellanfrage.
- Wissensschema 5 speichert Embeddings mit Fremdschluesseln zu Dokument und
  Chunk. Echte Inhaltsaenderungen invalidieren den alten Vektor, Modellwechsel
  erzeugen einen getrennten Cache und begrenzte Laeufe werden ohne Wiederholung
  vorhandener Chunks fortgesetzt.
- Reale Anfragen verwenden ausschliesslich `/api/embed` des vorhandenen
  Ollama-Prioritaetsproxies: Aufbau als `background`, Abfrage als `interactive`
  mit expliziten Queue-/Upstreamlimits. Vor einer Messung muss `/api/tags` den
  vollstaendigen Digest eines bereits installierten Modells bestaetigen.
- Die erste lokale Vektorsuche berechnet exakte Kosinusaehnlichkeit und meldet
  Score, Distanz, Rankingversion und Modellprovenienz. Kandidaten sind keine
  Fakten. Queue-Full, Timeout, Proxyausfall, falsche Dimension, NaN/Infinity,
  Nullvektor und korrupte Speicherung degradieren sichtbar, waehrend FTS
  verfuegbar bleibt.
- Der reproduzierbare Zwei-Profil-Benchmark misst Recall@5/10, MRR, nDCG@10,
  p50/p95, Cold/Warm-, Queue-, RAM- und Plattenfelder nur auf synthetischen
  Daten. Er ist explizit nicht aktivierungsfaehig. Der Entwicklungsproxy war
  nicht erreichbar; daher wurden keine realen Modellwerte behauptet, kein
  Modell gepullt oder gewaehlt und kein Job beziehungsweise M11.7 aktiviert.

### M11.5 Konservative Threads und begrenzter Kontext

- Der Wissensindex erzeugt einen versionierten, azyklischen Threadgraphen primaer
  aus eindeutigen `Message-ID`-, `In-Reply-To`- und `References`-Beziehungen.
  Fehlende, mehrdeutige, kaputte, selbstbezogene und zyklische Header bleiben
  sichtbar und koennen keine erfundene Elternbeziehung erzeugen.
- Ein 21-Tage-Fallback verlangt einen erkannten deutschen/englischen
  Reply-/Forward-Prefix und reziproke bekannte Teilnehmer. Er greift nur ohne
  Header-Evidenz, bleibt unsicher und schliesst leere, Newsletter-, Digest-,
  Rechnungs- und Zahlungsbetreffe aus.
- Thread-/Memberdaten liegen getrennt von Dokument, Occurrence und Locator. Reine
  Mailclient-Moves behalten die Threadidentitaet und schreiben kein Body-FTS neu.
- `mail search-local --context-limit 0..6` liefert kleine chronologische,
  deduplizierte Kontextfenster. Kontext ist mit `query_match=false` und
  `evidence_for_query=false` von Trefferzahl, Matchmetriken und Querybeleg
  getrennt.
- `mail-retrieval-text-v1` reduziert konservativ wiederholte Zitate, Signaturen
  und bekannte Disclaimer nur im Rankingtext. Originalchunks und zitierbare
  Snippets bleiben unveraendert.
- Die M11.0-Goldkorpusmessung reproduziert 10 Threads und 3 verknuepfte Paare bei
  Pair-Precision/Recall 1,0 und null Fehlverknuepfungen. M11.5 aktiviert weder
  semantische Suche, produktive Suchpraeferenz noch einen Job.

### M11.4 Sichere lokale Lexik und belegte Tags

- Das neue read-only Werkzeug `mail search-local` durchsucht den validierten
  Wissensindex mit einer begrenzten, selbst gequoteten FTS-Query. Phrasen,
  Prefixe, Unicode, E-Mail-Adressen, Bindestriche, Rechnungsnummern und
  Sonderzeichen sind verhaltensgeprueft; rohe FTS-Operatoren werden nie direkt
  ausgefuehrt.
- Absender-/Teilnehmer-, Zeitraum-, Ordner-, Kategorie-, Review-, Anlagen- und
  Tagfilter greifen vor Ranking und Limit. Feldgetrenntes BM25 gewichtet Betreff,
  Absender und Body mit 8/4/1, weist Phrase-/Absenderboosts aus und verwendet
  bewusst keinen verborgenen Recency-Boost.
- Mehrere passende Chunks werden vor dem Ergebnislimit zu genau einer Mail
  gruppiert. Query-zentrierte Snippets sind auf 320 Zeichen begrenzt und
  entfernen HTML-, ANSI- und Steuerzeichen statt sie auszufuehren.
- Geschlossene lokale Tags speichern Quelle, Version, Konfidenz, Evidenz,
  Aktivstatus und Unsicherheit. Modellvorschlaege und deklarierte Tags ohne
  Evidenz bleiben inaktiv. Aktuelle Ordner-/Quarantaene-Tags folgen Locatorn,
  ohne bei einem Move Body-FTS oder Klassifikation neu zu berechnen.
- Backfill und Reconciliation uebernehmen vorhandene typisierte Kategorie-,
  Review-, Rechnungs-, Bestell- und Kalenderfakten ueber eine query-only
  Verbindung aus der Mail-Owner-Datenbank. Der Projektionsvertrag lehnt freie
  oder nicht kanonisierte Tags ab; dabei wird weder ein Modell aufgerufen noch
  die Mail-Datenbank migriert.
- Treffer weisen Generation, Coverage, Alter und Autoritaet aus. Nur eine
  frische, vollstaendige autoritative Generation darf lokale Abwesenheit
  belegen. Query, Adressen und Snippets erscheinen nicht in Metriken oder
  Benchmarkartefakten.
- Der synthetische M11.4-Vergleich verbessert Recall@10 von 0,4833 auf 0,6500
  und entfernt Chunkduplikate. Die hoehere p50/p95/p99-Latenz von
  0,9342/2,5405/3,0160 ms ist gegen M11.0 sichtbar dokumentiert; M11.4 schaltet
  weder produktive Suchpraeferenz noch Job, IMAP-Zugriff oder Semantik um.

### M11.3 Transaktionale inkrementelle Reconciliation

- `mail index reconcile ... --yes` fuehrt nach expliziter lokaler Freigabe einen
  begrenzten, IMAP-read-only Vollabgleich autoritativer Ordnergenerationen aus.
  Nur ein in allen Ordnern vollstaendiger Lauf darf Root, Locatorwechsel,
  Tombstones und Cursor publizieren; Teilscan, Netzfehler, Limit, ClamAV-Block
  und Crash bewahren den letzten vollstaendigen Stand.
- Content, physische Occurrence und aktuelle/historische Locator bleiben
  getrennt. Belegte Moves, Ordnerrenames und Quarantaenewechsel verwenden
  Parsertext, Chunks, FTS und Embeddings wieder. Mehrdeutige Identitaet erlaubt
  nur einen begrenzten Raw-SHA-Nachweis; ClamAV wiederholt sich nur bei neuem
  beziehungsweise geaendertem Content oder neuer Scanneridentitaet.
- Copy, Move, Copy/Delete-Ueberlappung, einzelne/letzte entfernte Occurrence,
  Wiederkehr und UIDVALIDITY-Reset besitzen deterministische, getestete
  Semantik. Technische Metriken enthalten weder Body, Betreff noch Adresse.
- Der Sync-Worker uebernimmt eine vollstaendige v2-Generation samt Sync-Cursor
  in einer SQLite-Transaktion. Reine Locatoraenderungen schreiben keine
  FTS-Zeilen neu; ein Commitfehler rollt Daten und Cursor gemeinsam zurueck.
- Generation-Retention schuetzt aktive und letzte verifizierte Rollbackgeneration
  und entfernt keine Mailquelle oder Wissensdatenbank. Die Scheduler-Allowlist
  `mail-index` ist vorbereitet, aber nicht als produktiver Job aktivierbar.
- Himalaya 1.2 liefert weiterhin keinen belegten UID-/UIDVALIDITY-/stabilen
  Ordnervertrag. Der operative Reconciler bricht deshalb ehrlich mit
  `authoritative-connector-required` ab. Kein Job, produktiver Indexlauf, neues
  Ranking, Tagging oder M11.4-Verhalten wurde aktiviert.

### M11.2 Begrenzter, wiederaufnehmbarer Vollkonto-Backfill

- `mail index plan` inventarisiert alle lesbaren Ordner, Quarantaenestatus und
  die tatsaechlich belegten Connectorfaehigkeiten schreibfrei. `mail index
  backfill ... --yes` ist davon als explizit freizugebender lokaler Writevertrag
  getrennt und veraendert weder IMAP-Nachrichten noch Flags oder Ordner.
- Der Backfill arbeitet seitenweise mit festen Seiten-, Nachrichten-, Byte-,
  Einzelmail-, Laufzeit- und Request-Intervallgrenzen. Eine Partition wird vor
  dem zugehoerigen Checkpoint publiziert; Crash oder Neustart wiederholen
  hoechstens die letzte deterministische Seite und erzeugen keine doppelten
  Occurrences.
- Vollstaendige Raw-Mails und jede physische Anlage passieren den bestehenden
  scanneridentitaetsgebundenen ClamAV-Cache. Fund, Scannerfehler, Decodefehler
  oder Groessenlimit blockieren Bodyindexierung fail-closed und hinterlassen im
  Checkpoint nur Hash, Locator und typisierten inhaltsfreien Status.
- Himalaya 1.2 belegt Paging und Raw-Fetch, aber keine UIDVALIDITY-, UIDNEXT-,
  MODSEQ-, CONDSTORE-, QRESYNC- oder IDLE-Semantik. Der dokumentierte
  Page-Number-/Mailbox-ID-plus-Raw-Hash-Fallback bleibt deshalb bewusst
  `complete=false` und nicht autoritativ; er erfindet keinen IMAP-Cursor.
- Die v2-Ergebnisse liegen bis zu M11.3 getrennt unter
  `search_backfill_v2/projection` und ersetzen nicht die aktive v1-Projektion.
  M11.2 startet keinen produktiven Backfill, keinen Job und kein neues Ranking.

### M11.1 Versionierter Suchdaten- und Identitaetsvertrag

- Das neue, noch nicht produktiv aktivierte Projektionsschema v2 trennt
  content-adressierte Mailinhalte von Occurrences und veraenderlichen Locatorn,
  verwendet wiederverwendbare Ordnerpartitionen und publiziert Generationen nur
  ueber ein atomar ersetztes, checksumgebundenes Root-Manifest.
- Message-ID bleibt Nachweis und Threadsignal statt Deduplizierungsschluessel.
  Raw-SHA-256, Content-/Occurrence-/Locator-Identitaeten, Copy/Move/Delete,
  UIDVALIDITY-Reset, Ordnerrename, Coverage und Tombstones sind fail-closed
  definiert und regressionserprobt.
- Projektion v1 bleibt lesbar und kann wiederholbar in ein separates,
  ausdruecklich unvollstaendiges v2-Staging republiziert werden. Das additive
  Wissensschema 2 erhaelt bestehende Dokumente, Chunks, FTS und Sync-Historie und
  bereitet Generationen, Locator, Tags, Threadkanten und Embeddingversionen vor.
- `In-Reply-To` und `References` werden tolerant, dedupliziert und begrenzt
  eingelesen. M11.1 aktiviert weder Vollkonto-Backfill noch neue Suche, Ranking,
  Jobs oder produktive Migration und veraendert keine Rollen-/Mountgrenze.

### M11.0 Baseline und synthetischer Goldkorpus

- Der bestehende ordnerweise IMAP-Suchpfad und der lokale SQLite-FTS5-Pfad sind
  mit 13 ausschliesslich synthetisch erzeugten deutsch/englischen EMLs, 13
  Goldqueries, Fake-IMAP und temporaeren Datenbanken reproduzierbar vermessen.
- Verhaltensregressionen frieren Mehrordnersuche, globales Limit, Nulltreffer,
  Ordnerfehler, Trunkierung, FTS-Queryfallback, Chunk-Duplikate, nicht
  query-zentrierte Snippets und fehlende Live-Locator ein.
- Ein synthetischer Zeitraumfall und das gemessene Indexalter weisen explizit
  nach, dass der heutige freie Suchstring noch keinen strukturierten Datumsfilter
  oder Vollkonto-Frischevertrag besitzt.
- No-op, neue Mail, Kopie, externer Client-Move, Quarantaenewechsel und
  UIDVALIDITY-Reset werden als heute nicht inkrementell getrackte Zustaende
  sichtbar ausgewiesen. Weder produktive Maildaten noch `/srv/openclaw`, Jobs,
  Schema, Suchranking, CLI oder Konfiguration wurden veraendert.

## 3.4.0-r28 – Sichere Containerarchitektur, Mail- und Rechnungsqualitaet

Vollstaendige Release-, Upgrade-, Abnahme- und Rollbackhinweise stehen in
[`docs/RELEASE_3_4_0_R28.md`](docs/RELEASE_3_4_0_R28.md). Dieser kumulative
Release umfasst die zuvor einzeln abgenommenen Architekturmilestones M0 bis M8,
die Mail-Qualitaetsarbeiten M9, die Rechnungsqualitaetsarbeiten M10 sowie die beim
Live-Test belegten Rollen- und Diagnosekorrekturen. Die Git-Promotion und ein
produktives Deployment bleiben getrennte Vorgaenge.

### M10 Rechnungsqualitaet und sichere Neubewertung

- Unvollstaendige Portfoliobewertungen liefern jetzt einen stabilen Fehlercode,
  den bestaetigten Symbol-/MIC-/Provider-Ticker, den letzten Kurszeitpunkt und
  eine begrenzte registrierte Diagnosefolge. Der Agent darf einen kritisch alten
  Kurs nicht mehr als mutmasslichen Mapping- oder Providerfehler auslegen,
  Ticker-Alternativen erfinden oder eine Websuche als Ersatzkurs anbieten.
- Der `monitor-worker` kann Core-, Wissens- und Mail-SQLite nun auch auf den
  absichtlich read-only gemounteten Rollenpfaden oeffnen. Geschlossene
  WAL-Datenbanken werden nebenwirkungsfrei als immutable gelesen; ein vorhandenes
  WAL wird nie ausgeblendet und bleibt fail-closed Teil der konsistenten Sicht.
- Ein erfolgreich beobachteter Fachfehler bleibt als Fachfehler sichtbar, laesst
  den Container-Supervisor selbst aber nicht mehr mit Exitcode 1 aussteigen. Echte
  Supervisor-, Scheduler-, Relay- oder Alarmzustellungsfehler bleiben
  fail-closed. Das durch cgroup-Zaehlung belegte 512-MiB-OOM fuer die
  OpenClaw-CLI wurde durch ein dokumentiertes 1-GiB-Limit behoben.
- Die Kursfrische fuer `XLON` verwendet jetzt die Londoner Ortszeit und das
  Handelsfenster 08:00 bis 16:30. Ein belegter Vortagesschluss wird vor
  Boersenoeffnung nicht mehr faelschlich als kritischer BAE-Kursfehler gewertet;
  nach Oeffnung bleibt derselbe veraltete Kurs sichtbar `degraded`.
- Interne Zustandsmeldungen laufen ueber eine begrenzte persistente Queue und
  werden ausschliesslich im Gateway-Container ueber akzeptiertes Loopback
  zugestellt. Die OpenClaw-Schutzpruefung fuer unverschluesseltes Non-Loopback-
  WebSocket bleibt aktiv; Supervisor, Portfolio und Monitor benoetigen kein
  Gateway-Credential mehr.
- Der Container-Supervisor ist fuer Mail nur Beobachter und oeffnet keinen
  schreibgeschuetzten oder fremden Mail-State. Die einzige erlaubte automatische
  Dry-Run-Freigabe laeuft vor dem produktiven Zyklus beim alleinigen Mail-Writer,
  prueft `auto_recoverable` und Production-Gate erneut und behaelt den
  30-Minuten-Cooldown fuer echte Fehler bei.
- Der produktive Nextcloud-Sync respektiert jetzt die Rollenmatrix: Der
  `sync-worker` fuehrt Live-Discovery ohne Persistierung der read-only
  Core-Registry aus und schreibt ausschliesslich in Wissensindex und
  Koordination. Ein echter Syncfehler bleibt mit seiner Originalursache sichtbar
  und fuehrt deterministisch zu `degraded`, ohne durch einen unzulaessigen
  Schreibversuch in der Core-Auditdatenbank verdeckt zu werden.
- Der signierte Test-Rollout prueft die ClamAV-Maintenance-Rolle jetzt bereits
  vor dem Writer-Stopp durch echte Programmstarts und einen begrenzten
  zertifikatsgeprueften libcurl-TLS-Handshake. Eine defekte oder temporaer nicht
  nutzbare Maintenance-Laufzeit bricht damit ohne Produktionsunterbrechung ab;
  derselbe Verhaltenscheck laeuft im Image-Smoke der CI.
- M10.0 friert die aktuelle Rechnungsqualitaet mit einem vollstaendig
  synthetischen deutsch/englischen Evaluationskorpus ein, ohne Extraktion,
  Produktivdaten oder Reprocessing zu veraendern.
- M10.1 weist Export, produktiven Backfill und Korrektur entsprechend ihrer
  wirklichen SQLite- und Nextcloud-Wirkung aus. Eine neue Exportvorschau rendert
  nur im Speicher; Direktaufrufe ohne `--dry-run` oder erforderliches `--yes`
  scheitern vor einer Schreibwirkung.
- Der verwaltete Jahresregisterpfad wird durch Verhaltensregressionen fuer ETag-
  Konflikt, SHA-Abweichung, Schemafehler und fehlgeschlagenen Remote-Upload
  abgesichert. Alte `--nextcloud`-Aufrufe bleiben kompatibel, erteilen aber keine
  Schreibfreigabe.
- M10.2 ersetzt untypisierte Rechnungsnummern- und Rechnungsdatums-Treffer durch
  belegte Kandidaten mit Quelle, Normalisierung, Evidenztyp und Ausschlussgrund.
  Kunden-, Bestell-, Liefer-, Vertrags-, Telefon-, Steuer-, Tracking- und
  IBAN-Felder sowie Leistungs-, Liefer-, Bestell-, Zahlungs- und
  Faelligkeitsdaten werden explizit getrennt; Konflikte bleiben `review`.
- Ein Dateiname kann nur einen bereits beschrifteten Dokumentwert stuetzen.
  Dateinamen allein, datumsfoermige Rechnungsnummern und unbeschriftete Zahlen
  bestaetigen kein Feld. Ein neuer sanitiserter 12-Faelle-Korpus steigert die
  Nummernabdeckung von 0,50 auf 1,00 bei unveraendert 1,00 Praezision und null
  False-confirmed.
- M10.3 ersetzt die unabhaengige Groesstwert-Heuristik durch belegte Rollen fuer
  Zahlbetrag, Brutto, Netto, Steuerbetrag, Steuersatz, Zwischensumme, Rabatt,
  Abschlag, Gutschrift und Einzelpreis. Prozentwerte sind nie Geld; deutsche und
  englische Zahlenformate sowie EUR, USD, GBP und CHF werden deterministisch
  normalisiert.
- Brutto, Netto und Steuer muessen innerhalb von zwei Cent zusammenpassen.
  Mehrere unvereinbare Summen, Steuer groesser als Brutto, Vorzeichen- und
  Waehrungskonflikte sowie positive mehrdeutige Guthaben erzeugen typisierte
  `amount:*`-Reviewgruende. Mailbetreff, Dateiname und Ollama bleiben als
  Betragsquelle ausgeschlossen.
- Auf dem neuen synthetischen 15-Faelle-Korpus steigen Praezision und Abdeckung
  fuer Brutto, Netto, Steuer und Waehrung jeweils auf 1,0000; False-confirmed
  sinkt von 5 auf 0. Die historische M10.0-Baseline bleibt separat erhalten.
- M10.4 startet lokale OCR nur fuer unbrauchbare Pflichtfelder. Das unveraenderte
  Zwei-Seiten-Budget liest bei langen PDFs die vorderen Seiten plus Schlussseite;
  PDF-Groesse, Gesamtzeit, DPI, Renderdaten und Ausgabe sind separat begrenzt.
- Native und OCR-Kandidaten werden feldweise fusioniert. Glaubwuerdige
  Abweichungen koennen nicht mehr durch eine hohe Gesamtkonfidenz bestaetigt
  werden, sondern erzeugen `fusion:<feld>-conflict` und bleiben `review`.
- Technische Ergebnisse nennen Extraktor-/Regelversion, lokale Engines,
  OCR-Sprachen, Scanneridentitaet, Seiten, Laufzeiten und Ressourcenzaehler, ohne
  Dokumentwerte oder OCR-Text in diesem Telemetrieabschnitt zu wiederholen.
- M10.5 fuehrt eine registrierte, zwingend schreibfreie Reprocessing-Vorschau
  getrennt vom Legacy-Backfill ein. `review` und `unclassified` sind exakt
  waehlbar; bestaetigte und manuell korrigierte Zeilen bleiben hart ausgeschlossen.
- Quell-, Register-, Pfad-, Empfangs- und neu erkanntes Rechnungsjahr werden
  getrennt ausgegeben. Begrenzte Alt-/Neu-Evidenz, typisierte Konflikte und die
  Bewertungen `improved`, `unchanged`, `regressed` oder `still-review` enthalten
  weder PDF-/OCR-Rohtext noch Zugangsdaten.
- Ein deterministischer Vorschau-Digest bindet PDF-Hash, aktuellen Datensatz,
  Extraktorversion und stabilen Neuvorschlag. SQLite wird read-only geoeffnet;
  Nextcloud-PDFs werden nur gelesen, ClamAV verwendet einen temporaeren Cache und
  Register sowie Audit werden nicht geoeffnet. M10.5 besitzt keinen Apply-Pfad.
- M10.6 fuehrt die registrierte Einzeluebernahme fuer exakt einen PDF-Hash und
  den unveraenderten Preview-Digest ein. `--yes` ist an den ausdruecklichen
  Approval-Vertrag `explicit-user-single-invoice-reprocess` gebunden; eine Bulk-
  oder freie Auswahl existiert nicht.
- Vor dem lokalen Commit werden Original-PDF, Datensatzfingerprint, Status,
  manueller Schutz, Extraktorversion, Vorschlagsdigest, Verbesserung und
  Betragsarithmetik erneut fail-closed geprueft. Das PDF und sein Archivpfad
  bleiben read-only und unveraendert.
- Eine additive, wiederholbare Schema-4-Migration speichert genau eine lokale
  Aenderung zusammen mit einem inhaltsfreien Extraktionsaudit. Dieses enthaelt
  nur Fingerprints, Version, Approval, Status, Jahre, Claim, Versuch und Ergebnis,
  aber keine PDF-/OCR-Texte, Mailinhalte, Pfade oder Zugangsdaten.
- Betroffene alte und neue Jahresregister werden ausschliesslich ueber den
  bestehenden ETag-/SHA-/Schemavertrag abgeglichen. Remote-Konflikte und Ausfaelle
  bleiben als lokaler Teilerfolg sichtbar und koennen mit demselben unveraenderten
  Hash/Digest idempotent wiederaufgenommen werden; ein Claim begrenzt Konkurrenz.
- M10.7 fuehrt `invoices audit` als registrierten, strikt read-only
  Bestandsblick ein. Status, Pflichtfeldluecken, Plausibilitaet,
  Extraktorversionen, Quelljahre und Pfadabweichungen werden nur aggregiert;
  Dokumentwerte, Identifier und Pfade bleiben ausgeschlossen.
- Unklassifizierte Legacy-Zeilen, Review, bestaetigte Werte und manuelle
  Korrekturen werden getrennt dargestellt. Review-PDFs ausserhalb `Pruefen`
  bleiben ein sichtbarer Zaehler; weder Invoice-Move noch eine allgemeine
  Nextcloud-Verschiebefreigabe wurden eingefuehrt.
- Der Agentenvertrag erzwingt Status -> Audit -> einzelne read-only Vorschau ->
  Darstellung der exakten Aenderung -> separaten ausdruecklichen Auftrag fuer
  Apply. Fehlende Werte duerfen nicht aus Erinnerung, Dateiname, Mailtext oder
  Ollama entstehen und `--yes` wird nie autonom ergaenzt.
- M10.8 fuehrt alle drei sanitisierten Feldqualitaetsvergleiche und die
  M10.0- bis M10.7-Einzelabnahmen zusammen. Toolwirkungen, Wheel, drei
  Rollenimages, Rootfs-Hygiene, Compose, ETag-/Remote-Teilfehler und Recovery
  bilden einen reproduzierbaren Abschlussvertrag; ein produktiver Rollout ist
  davon getrennt und wurde nicht ausgefuehrt.
- Die fruehere synthetische PDF-Fixture wird deterministisch nur noch im
  temporaeren Testverzeichnis erzeugt. Git-Hygiene sowie Wheel-/Image-Scanner
  lehnen PDF-Dateien jetzt explizit ab; produktive Dokumente, Register,
  Datenbanken, Logs und Secrets bleiben aus Quellbaum und Artefakten entfernt.
- Der separate M10-Rolloutvertrag verlangt signierte Digests, Single Writer,
  lokales Backup plus externen Nextcloud-Snapshot, read-only Baseline, genau eine
  angezeigte Canary-Vorschau, eine neue Einzelfreigabe, Nachmessung und getrennte
  lokale/externe Recovery.
- Die dynamische M10.8-Abnahme erkannte den aus dem Alpine-3.22-Repository
  entfernten Python-Pin `3.12.13-r0`. Das Runtime-Image verwendet nun den
  aufloesbaren Pin `3.12.14-r0`; der Supply-Chain-Lock und eine Regression
  verhindern eine unbemerkte Dockerfile-Abweichung.
- 659 pytest-Items, davon mindestens 595 unittest-kompatibel, sichern M10.4 mit
  63,45 Prozent Branch-einbezogener Gesamt-Coverage ab.
- 671 pytest-Items, davon 607 unittest-kompatibel und weiterhin 13 freie
  Rechnungs-pytest-Tests, sichern M10.5 mit 63,70 Prozent branch-einbezogener
  Gesamt-Coverage ab.
- 680 pytest-Items, davon 616 unittest-kompatibel und weiterhin 13 freie
  Rechnungs-pytest-Tests, sichern M10.6 mit 63,85 Prozent branch-einbezogener
  Gesamt-Coverage ab. Alle Apply-, Konflikt- und Migrationstests sind hermetisch;
  es wurde kein produktiver Apply ausgefuehrt.
- 688 pytest-Items, davon 624 unittest-kompatibel und weiterhin 13 freie
  Rechnungs-pytest-Tests, sichern M10.7 mit 64,10 Prozent branch-einbezogener
  Gesamt-Coverage hermetisch ab. Produktive SQLite, PDFs, Nextcloud, Register,
  Jobs und `/srv/openclaw` wurden nicht verwendet.
- 694 pytest-Items, davon 630 unittest-kompatibel und weiterhin 13 freie
  Rechnungs-pytest-Tests, schliessen M10.8 mit 64,09 Prozent branch-einbezogener
  Gesamt-Coverage ab. Das isoliert installierte Wheel bestand dieselben 694 Tests
  plus 80 Subtests; produktive Systeme wurden nicht verwendet.

### M9 Mail-Qualitaet und Review-Triage

- Die erste M9-Aktivierung kann den exakt freigegebenen Zielordner
  `Agent/Relevant` nun nach verifiziertem Backup und Writer-Stopp, aber vor dem
  Produktsmoke konfigurieren und create-only anlegen. Abweichende bestehende
  Ziele, fehlende Freigabe und unklare IMAP-Ergebnisse bleiben fail-closed; es
  werden keine bestehenden Mails verschoben.
- Jeder neue Reviewfall erhaelt einen migrationssicheren Grund aus einer
  geschlossenen Taxonomie. Originalentscheidung, Konfidenz, Quelle und
  Schwellenergebnis bleiben nachvollziehbar; uneindeutige Altdaten werden nicht
  nachtraeglich erfunden.
- Registrierte read-only Werkzeuge liefern inhaltsfreie Review-Aggregate,
  begrenzte Metadaten und eine evidenzgebundene Neueinschaetzung genau einer Mail.
  Die einzige Korrekturaktion verlangt aktuellen Ordner, Mailbox-ID, erwarteten
  Betreff, festes Urteil und ausdrueckliche Freigabe; Bulk, freies Ziel, Loeschen
  und Versand bleiben ausgeschlossen.
- Sicher relevante, nicht weitergeleitete neue Nachrichten werden fachlich von
  allgemeiner Unsicherheit getrennt. `Agent/Relevant` wird nur nach Vorschau und
  expliziter Ordnerfreigabe verwendet; der historische Reviewbestand wird nicht
  automatisch verschoben.
- Versionierte Betreffnormalisierung erkennt wechselnde Datums-, Zeit-, Betrags-,
  Rechnungs-, Bestell-, Tracking- und Lang-ID-Anteile. Walk-forward-Auswertung
  verhindert Eigenvorhersage; Version 2 wird automatisch ausgeschlossen, sobald
  sie verpasste relevante Mail oder Spam-Weiterleitungsrisiko verschlechtert.
- Der Mailworker veroeffentlicht eine checksumgebundene, atomare Suchprojektion.
  Der Sync-Worker validiert die vollstaendige und aktuelle Quellgeneration vor
  dem ersten Indexwrite und oeffnet die Mail-SQLite/WAL-Domaene nicht mehr.
- Fehlende konfigurierte Kalender liefern einen exakten, read-only
  Discovery-Schritt ohne automatische Auswahl oder Rechteaenderung. Ungueltige
  Termindaten bleiben als fachliche Terminpruefung von Infrastrukturfehlern
  getrennt.
- 610 pytest-Items, davon 557 unittest-kompatibel und 13 zuvor separat
  ausgelassene freie Rechnungs-Tests, bilden die neue Collection-Untergrenze.
  Der Gesamtcheck misst 62,03 Prozent Branch-einbezogene Coverage und meldet
  keine neuen Ruff- oder mypy-Befunde.

### M8 End-to-End-Recovery, Skills und Releaseabschluss

- Providergebundene Aktiensuche kombiniert einen allowlist-begrenzten EODHD-
  Screener mit EODHD-Fundamental- und EOD-Historie. Vier versionierte,
  deterministische Mehrfaktormodelle legen Kennzahlen, Gewichte, Datenabdeckung,
  Blocker und Urteilsgrenzen offen; unvollstaendige oder alte Evidenz endet mit
  `abstain` statt einem erfundenen Vorschlag. Ollama darf Ergebnisse erklaeren,
  aber weder Fakten noch Scores oder Kandidaten erzeugen.
- Eine append-only Investmentphilosophie speichert nur ausdruecklich bestaetigte
  Profilversionen. Begruendetes Feedback ist an reale Research-Kandidaten gebunden
  und erzeugt lediglich gekennzeichnete Lernbeobachtungen mit Stichprobengroesse.
  Kritik und Lob werden nur gegen bestaetigte Konzentrationsgrenzen, vollstaendige
  EUR-Bewertung und belegte Sektordaten ausgegeben; automatische Profil-,
  Watchlist-, Job- oder Orderaenderungen bleiben ausgeschlossen.

- EODHD-Tarifablehnungen fuer Screener oder Fundamentals brechen nicht mehr mit
  einem Python-Traceback ab. HTTP 402/403 wird jetzt als nicht wiederholbarer,
  strukturierter `provider-entitlement-denied`-Fehler mit Endpunkt und sicherer
  Folgeaktion gespeichert; der Research-Lauf endet nachvollziehbar mit
  `decision=abstain` und verwendet keine Modell- oder Kursdaten als Ersatz.

- EUR ist jetzt die feste Berichtswährung aller aktuellen Portfolio-Werte.
  `portfolio quotes get` liefert fuer Fremdwaehrungskurse zusaetzlich den
  zeitgestempelten `price_eur`; `portfolio valuation` rechnet Boersenkurs,
  gegebenenfalls fremdwaehrigen Einstieg, Positionswert, Einstand und Gewinn
  deterministisch in EUR um und erzeugt nur noch eine EUR-Gesamtsumme. Benoetigte
  EUR-FX-Paare werden auch fuer aktivierte Watchlist-Werte aktualisiert. Fehlende
  oder kritisch alte Wechselkurse bleiben fail-closed und verhindern eine
  scheinbar vollstaendige Bewertung.

- Londoner EODHD-Kurse mit GBP-Mapping werden vor Speicherung von Pence in Pfund
  normalisiert. BAE Systems `2270` GBX erscheint damit als `22.70 GBP`; ein
  erneuter Abruf repariert auch einen bereits unter demselben Providerzeitstempel
  gespeicherten unskalierten Kurs.

- Portfolio-Mappingvorschlaege liefern jetzt die vollstaendige, shell-sicher
  gequotete Folgeaktion `portfolio watchlist add ... --yes`. Der Agent darf diese
  nach der expliziten Freigabe nur unveraendert ausfuehren und kann nicht mehr den
  nicht existierenden Befehl `portfolio mapping add` ableiten. Londoner
  Anzeigesymbole mit abschliessendem Punkt werden fuer EODHD kanonisiert; `BA.`
  wird korrekt als `BA.LSE` statt `BA..LSE` abgerufen und neu gespeichert.

- Neue Watchlist-Wertpapiere koennen mit `portfolio mapping suggest --query`
  direkt anhand von Firmenname oder Symbol bei EODHD gesucht werden. Der Agent
  muss Jan nicht mehr zuerst nach einer ISIN fragen. Nur eine eindeutige
  providerseitige Identitaet wird weiterverarbeitet; mehrdeutige Treffer bleiben
  read-only und fail-closed. Die gefundene ISIN durchlaeuft weiterhin exakte
  EODHD-Verifikation, MIC-Allowlist, begrenzte Ollama-Auswahl und eine separate
  ausdrueckliche Freigabe. `LSE`/`XLON` ist fuer Londoner Heimatnotierungen
  registriert.

- Der neue read-only Befehl `portfolio mapping suggest --isin` sucht die exakte
  ISIN bei EODHD und laesst Ollama nur einen providerseitig gelieferten
  Kandidaten samt allowlistetem MIC auswaehlen. Erfundenes Modelloutput wird
  verworfen; gespeichert wird weiterhin erst nach separater ausdruecklicher
  Freigabe ueber `portfolio watchlist add ... --yes`. Kombinierte US-Suchergebnisse
  werden vor dem Ollama-Aufruf mit den serverseitigen EODHD-Filtern fuer NASDAQ
  und NYSE auf den kanonischen MIC `XNAS` beziehungsweise `XNYS` eingegrenzt. Ist
  genau ein primaerer Providerkandidat eindeutig, erhaelt Ollama nur diesen einen
  Kandidaten und ein darauf begrenztes JSON-Schema; ein inhaltlich bestaetigendes,
  aber formal `uncertain` gesetztes Modellresultat kann nicht mehr entstehen.

- Fehlgeschlagene Portfolio-Statusabfragen zeigen Konfigurationsblocker wie einen
  fehlenden EODHD-Schluessel bereits direkt an. Der Agent muss vor seiner Antwort
  Doctor und tiefen Jobcheck auswerten, alle unabhaengigen Ursachen nennen und
  eine konkrete genehmigungspflichtige Mapping-Aktion anbieten. Holdings koennen
  leere Symbol/MIC-Felder nicht mehr als bestaetigtes Mapping ausgeben.

- Unqualifizierte Versionsfragen werden im Agenten- und Skillvertrag eindeutig
  auf das verifizierte Produktrelease des OpenClaw Local Personal Assistant
  geroutet. Die eingebettete OpenClaw-Core-/Plugin-/CLI-Version darf nicht mehr
  als Produktidentitaet ausgegeben werden; ein CLI-Regressionstest belegt die
  Release-Antwort aus `RELEASE.json`.

- Container-Runtime-Wurzeln werden vor der alten Workspace-Pfadpruefung
  aufgeloest. Dadurch blockieren bereits migrierte Pfade unter
  `/var/lib/openclaw` weder Portfolio noch Doctor und Jobs. Der Agent fuehrt
  registrierte Portfolio-Mappings, Kurspruefungen und freigegebene Jobaktionen
  selbst aus, statt Jan `docker exec`-Befehle zu delegieren.
- Das Gateway ueberlagert die persistenten Mail- und Personal-Assistant-
  Konfigurationsordner read-only. Werkzeugfehler koennen dadurch nicht mehr per
  Datei-/Shell-Fallback in `tools.toml` umgangen werden; ausdrueckliche Setups
  bleiben auf die kurzlebige `agent-cli`-Rolle begrenzt. Layout-Init repariert
  ausschliesslich die fuenf mount-eigenen Datenpfade und erhaelt alle fachlichen
  Ressourcen- und Berechtigungswerte (ADR-0015).
- Layout-Init setzt bei einem vorhandenen Ollama-Provider fehlende explizite
  Modell-/Agenten-Timeouts auf 1800/3600 Sekunden, ohne Betreiberwerte zu
  ueberschreiben. Der registrierte Ollama-Livecheck verwendet aus Gateway- und
  Workerrollen den privaten Proxy-Health-Endpunkt und benoetigt dort keine
  serverseitige Upstream-Umgebung mehr.
- Der automatische Rollback normalisiert von Docker als root erzeugte
  Bind-Mount-Quellpfade vor dem lokalen `rsync`-Restore. Ein fehlgeschlagener
  Kandidaten-Smoke bleibt dadurch nicht mehr vor dem Neustart des verifizierten
  vorherigen Stacks stehen.
- Ein hermetischer, intern vernetzter Compose-Stack prueft Fake-IMAP/SMTP,
  WebDAV/CardDAV/CalDAV, Ollama, Marktdaten, ClamAV-Fixtures, ETag-Konflikt,
  Netzwerkverlust, Containercrash und einen exklusiven Mailwriter ohne produktive
  Konten, Secrets, Hostports oder Mounts.
- Der lokale Recovery-Drill sichert und restauriert r26.1, den aktuellen Stand und
  ein fehlgeschlagenes Upgrade bytegenau; RTO/RPO und die nicht abgedeckten
  Remotegrenzen werden maschinenlesbar und im Recoveryvertrag dokumentiert.
- Ein fehlender externer Restore-Hook bricht vor dem Containerstop ab. Scheitert
  ein vorhandener Hook zur Laufzeit, startet der verifizierte alte lokale Stand
  trotzdem, waehrend der unklare Remotezustand und Rollbackfehler sichtbar bleiben.
- `AGENTS.md` ist auf dauerhafte Invarianten konzentriert. Der kurze
  Personal-Assistant-Skill routet in Domaenenreferenzen; alle 136 Toolbefehle,
  Modi, Wirkungen, Approvals, Version und Testanker werden aus dem typisierten
  Katalog generiert und in CI gegen Drift geprueft.
- Releasecheckliste, Single-Writer-Canary und ADR-0012 schliessen die technische
  Roadmap ab. Ein produktives Deployment und ein echter externer Snapshot-Restore
  bleiben separate ausdrueckliche Operationsauftraege.
- Die Publish-CI trennt Rollen-, Supply-Chain-, M3- und M4-Abnahmen in einzeln
  benannte Schritte. Dynamische Vertragsfehler nennen die verletzte Invariante;
  die SIGTERM-Abnahme synchronisiert auf einen nachweisbar installierten Handler.
- M3 inspiziert restriktiven containerseitigen State UID-unabhaengig ueber einen
  read-only Pruefmount, statt CI-Hostzugriff mit einem fehlenden Pfad zu verwechseln.
- Das M4-Signalfixture macht nur seinen oeffentlichen read-only Layoutmarker fuer
  eine abweichende Image-UID lesbar und prueft diesen Fall als echtes Skriptverhalten.
- Die Memory-Abnahme unterscheidet Kernel-OOM-Kill, kontrollierten Allocator-
  `MemoryError` und fachfremde Prozessfehler, ohne die 64-MiB-Grenze zu lockern.
- Die Imagefreigabe publiziert SLSA-v1-Provenance und SPDX-SBOM nun Registry-nativ
  mit keyless Cosign. Damit bleibt der Attestierungsvertrag auch im privaten,
  benutzereigenen GitHub-Repository vollstaendig pruefbar, ohne die dort nicht
  verfuegbare GitHub-Attestation-API oder eine unnoetige Jobberechtigung.
- Das Deployment benoetigt kein unbelegtes Host-Cosign mehr: Signaturen und
  Attestierungen werden mit dem digest-gepinnten, read-only Cosign-Container aus
  dem Supply-Chain-Lock und read-only Registry-Anmeldung geprueft.
- Die Memory-Abnahme protokolliert den aufgebauten Speicherdruck schrittweise und
  erkennt einen runtime-spezifischen SIGKILL nur zusammen mit dem exakten Limit,
  leerem Docker-State-Fehler und unvollstaendiger Allokation als cgroup-Nachweis.
- Das Deployment gleicht den persistierten Runtime-Typ vor Aenderungen mit
  tatsaechlich laufenden Docker-/systemd-Writern ab, verifiziert den Writerstop und
  vererbt den automatischen Rollback auch in Compose-Shellfunktionen.
- Layoutmigrationen komprimieren getrennte SQLite-Datenbanken explizit auf dem
  State-Dateisystem, ersetzen sie erst nach Quick-Check atomar und entfernen
  bekannte unveroeffentlichte Stagingreste nach einem Fehler.
- Der Uebergang vom Legacy-systemd-Betrieb deaktiviert aktivierte Writer-Timer
  nun explizit, statt sie nur zu stoppen. Scheitert danach das vorbereitende
  Backup, wird die zuvor aufgezeichnete Aktivierungsmenge wiederhergestellt.
- Der Ollama-Prioritaetsproxy akzeptiert seinen nicht publizierten Wildcard-
  Listener ausschliesslich in der Containerrolle; Hostbetrieb und beliebige
  Nicht-Loopback-Adressen bleiben gesperrt. Der Image-Smoke startet nun den echten
  Proxy mit einem isolierten Fake-Upstream und prueft dessen Healthcheck.
- Brave und Signal werden versions- und integrity-gepinnt in das signierte
  Runtime-Image gebaut. Die Legacy-Migration ersetzt ihre Hostpfade durch
  read-only Imagepfade, synchronisiert den generierten Pluginindex auf den exakten
  Imagevertrag und entfernt nur im Staging alte ausfuehrbare npm-Payloads;
  unbekannte State-Plugins brechen fail-closed ab. `OPENCLAW_NIX_MODE=1` sperrt
  Install und Update zur Laufzeit.
- Der Layout-3-Init normalisiert jetzt die aktive Instanzkonfiguration statt nur
  die spaeter inaktive Legacy-Kopie auf den internen Ollama-Proxy; Migration und
  Neustart sind durch einen Verhaltensregressionstest abgedeckt.
- Mail-Kalender und -Kontakte verwenden die native, release-eigene
  CalDAV/CardDAV-Bruecke. Der breite workspace-lokale Nextcloud-Community-Skill
  wird nicht mehr ausgefuehrt; Kalenderauswahl ist exakt und mehrdeutige Auswahl
  bricht vor dem create-only `If-None-Match`-Write ab (ADR-0013).
- Container-Healthchecks und die Ollama-CLI loesen release-eigene Skripte jetzt
  aus `OPENCLAW_IMAGE_ROOT` statt aus dem beschreibbaren Workspace auf. Eine
  veraltete Kalender-Ressourcen-ID bleibt als explizite Konfigurationsdrift
  sichtbar und wird nicht still auf einen nur vermeintlich passenden Share
  umgebogen (ADR-0013).
- Der egress-lose Supervisor prueft den Ollama-Proxy jetzt als Client ueber dessen
  festen internen Health-Endpunkt. Er benoetigt weder die nur fuer den Proxyserver
  bestimmte `OLLAMA_PRIORITY_UPSTREAM`-Konfiguration noch zusaetzliche Mounts oder
  Netzwerkrechte; Unit- und Rollenimage-Smokes bilden den Live-Testfehler nach.
- Die Container-Migration und jeder Layout-3-Start normalisieren nun auch die
  globale sowie agentenspezifische Gateway-Modellkonfiguration vom nativen
  Loopback-Prioritaetsproxy auf `ollama-proxy:11435`. Abweichende Provider werden
  nicht still ueberschrieben; Migration, Neustart und Idempotenz sind durch echte
  JSON-Verhaltenspruefungen abgedeckt.
- Abgeschlossene OpenClaw-Profile bleiben mit `IDENTITY.md`, `SOUL.md`, `USER.md`
  und Setupstatus an der aktiven Layout-3-Instanzwurzel. Bereits falsch
  quarantinierte Profile werden nur ueber eine passende OpenClaw-SHA-256-
  Attestierung wiederhergestellt; bearbeitete oder abgeschlossene aktive Profile
  gewinnen fail-closed (ADR-0014).
- Der release-eigene Agentenvertrag aus `AGENTS.md` und `HEARTBEAT.md` wird in
  Layout 3 an der tatsaechlich gemounteten Instanzwurzel statt im inaktiven
  Legacy-Workspace publiziert. Der `personal-assistant`-Skill wird ueber die
  read-only OpenClaw-Zusatzwurzel `skills.load.extraDirs` registriert. Ein echter
  OpenClaw-Container-Smoke-Test verlangt, dass der Skill als bereit erkannt wird.
- Der Personal-Assistant-Skill erkennt nun auch umgangssprachliche Domaenenfragen
  wie "meine Aktien" und erzwingt fuer alle registrierten Domaenen den passenden
  Status-/Listen-/Suchpfad vor Gedächtnis-, Workspace- oder Shell-Suche. Ein
  gueltig leeres Ergebnis, eine deaktivierte Capability und ein Werkzeugfehler
  duerfen nicht mehr als derselbe Zustand beantwortet werden.
- Tool-IDs und CLI-Syntax sind im Skill nun unmissverstaendlich getrennt. Die
  Intent-Tabelle nennt ausfuehrbare Befehlssuffixe; der generierte Vertrag verbietet
  gepunktete IDs als `assistant.sh`-Argument und dokumentiert den installierten
  Container-Launcher explizit.
- Aktuelle Kursanfragen pruefen nun zuerst die Kursfrische, fuehren bei gueltiger
  Konfiguration den registrierten Refresh aus und werten erst danach Kurs oder
  Depotwert aus. Rollen-Worker schreiben ihr CLI-Log in das beschreibbare
  Koordinationsverzeichnis, statt am schreibgeschuetzten Core-Mount zu scheitern.

### M7 Reproduzierbare und attestierte Image-Lieferkette

- OpenClaw-Quellimage, Node-/Python-Alpine-Basisimages sowie Syft, Trivy und Cosign
  sind per Digest gepinnt; direkte Alpine-Pakete sowie Version, Archiv- und
  Binary-Pruefsumme des offiziellen Himalaya-amd64-Artefakts sind fail-closed
  festgelegt.
- Aus demselben Release entstehen ein voller Runtime-Target sowie deutlich
  schmalere Proxy- und ClamAV-Maintenance-Targets. Tests, Deployment, Legacy,
  Entwicklungsdokumente, Secrets und Laufzeitdaten bleiben aus allen Images.
- GitHub Actions sind commit-gepinnt und besitzen minimale Jobberechtigungen.
  CI erzeugt und prueft je Rolle SPDX-SBOM, SLSA-Provenance, kritischen CVE- und
  Secret-Scan, OCI-Identitaet sowie keyless Cosign-Signatur.
- Das Deployment akzeptiert drei unveraenderliche Digests und verifiziert Signatur,
  SLSA-/SPDX-Attestierungen, Release, Rolle und exakten Git-Commit vor dem Stoppen
  des laufenden Stacks; Backup und Rollback bewahren den kompletten Rollensatz.
- Zwei saubere No-Cache-Builds, Rollen-Smokes, Rootfs-Artefaktscan,
  Signatur-Negativtest, Vulnerability-Policy und reproduzierbare Groessen-/Start-/
  RAM-Messungen bilden die M7-Abnahme.
- Die bytegleichen OCI-Doppelbuilds und die M6/M7-Baseline dokumentieren 0
  kritische CVEs, 11,53 bis 94,50 Prozent kleinere Rollenimages sowie die bewusst
  akzeptierte, sichtbar weitergemessene Kaltstart-/RAM-Regression des Alpine-Pfads.

### M6 Evidenzbasierte Bereinigung und Legacy-Ausstieg

- Ein deterministisches Komponenten-Inventar klassifiziert alle Pythonmodule,
  Shell-Einstiege, Skills, systemd-Units, Migrationen und Dokumente samt Owner,
  Aufrufern, Tests, Coverage-Snapshot, Git-Datum und Rollbackrelevanz.
- Der alte Mail-Skill, ein doppelter Nextcloud-Listenwrapper, der ungenutzte
  Mail-Dateiclient sowie drei nicht aufgerufene Einmal-Konfigurationsmigrationen
  wurden mit maschinenlesbarer Nutzungs- und Ersatzpfad-Evidenz entfernt.
- Native systemd-Artefakte sind aus dem aktiven Deploymentbaum in ein
  fehlgeschlossenes, SHA-verifiziertes Kompatibilitaetspaket unter
  `legacy/systemd/` verschoben. Die Rueckfallfaehigkeit bleibt bis zur M8-
  Recovery-Entscheidung erhalten.
- Direkte Upgrades beginnen verbindlich bei `3.4.0-r26.1`; ein neutrales Fixture
  prueft den aktuellen Konfigurationsparser. Datenbank- und Container-State-
  Migrationen bleiben unveraendert verpflichtend.
- Aktive Hilfe und Nextcloud-Status verwenden nur registrierten Job-Controller
  beziehungsweise den zentralen ActionPlan-Dateiconnector. Positive und negative
  M6-Regressionspruefungen sichern Paketdrift und entfernte Oberflaechen.

### M5 Modulare Anwendungsdienste und Toolvertrag

- Alle 124 stabilen Toolprojektionen und die Top-Level-CLI-Hilfe sind als Golden
  Contracts fixiert; Modi, externe Wirkung, Approval und Fehlercodes werden
  regressionsgeprueft.
- Der zentrale 959-Zeilen-Registry-Builder ist durch typisierte Domaenenkataloge
  mit Handler-, Schema-, Doku- und Testankern sowie eine kleine Live-Projektion
  ersetzt. Die Befehlsreferenz wird deterministisch daraus erzeugt und in CI
  validiert.
- `tools list --catalog` und `capabilities --schema` funktionieren ohne
  Konfiguration oder Secrets. Live-Capabilities sind explizit als konfigurierte
  Instanzsicht getrennt.
- CLI-Domaenenhandler, ein eigener Portfolio-Importparser sowie neutrale
  Contracts/Ports reduzieren zentrale Dispatcher. Der konkrete Mailadapter wird
  nur am Bootstrap zusammengesetzt; Core-Rueckimporte und interne Importzyklen sind
  automatisiert verboten.
- Policy-Negativtests bestaetigen, dass M5 weder Berechtigungen noch externe
  Schreib-, Approval- oder Loeschvertraege erweitert.

### M4 Rollenbezogene Container-Haertung

- Hostnetzwerk entfernt: internes `backend`, begrenztes `egress`, nur Gateway auf
  `127.0.0.1:18789`; allein der Ollama-Proxy besitzt die in ADR-0008 dokumentierte
  Host-Gateway-Ausnahme.
- Alle Rollen laufen mit read-only Rootfs, `cap_drop: ALL`,
  `no-new-privileges`, explizit nicht-root, sicheren tmpfs-Pfaden, PID-/CPU-/
  RAM-Grenzen und begrenzter lokaler Logrotation.
- Ganze Config-/Secretwurzeln sind durch einzelne rollenbezogene Dateimounts
  ersetzt. Der Entry Point parst eine Schluessel-Whitelist als Daten und fuehrt
  weder Env-Dateien noch fremden Shellcode aus.
- Der isolierte ClamAV-Updater laeuft als `clamav` ohne Capabilities; Vollstaendigkeit,
  Frische und Scanner-/Signaturidentitaet werden fail-closed geprueft.
- Liveness, Readiness und fachlicher Jobzustand sind getrennt. Heartbeats bewahren
  wiederholte Fehler und behandeln bewusst deaktivierte Jobs als beobachtbar ready.
- Ein maschinenlesbarer M4-Vertrag sowie statische und isolierte Docker-Tests pruefen
  Mounts, Secrets, Netznegative, Signale, Rootfs, PID/OOM und Ressourcenlimits.

### M3 Datenbesitz, Mountgrenzen und Nebenlaeufigkeit

- State-Layout 3 trennt Instanz, Gateway/Sessions, Mail, Orders, Portfolio,
  Monitoring, Wissensindex, Core/ActionPlan, Security und bewusst geteilte
  Koordination; die alte kombinierte Assistant-DB wird verlustfrei aufgeteilt.
- Ein einmaliger `layout-init` besitzt den universellen State-Mount; Fachworker
  erhalten nur ihre in `state-access.json` beschriebenen `ro`/`rw`-Teilbaeume.
- Die Migration prueft Schreibbarkeit, UID, Freiplatz und SQLite-Integritaet, sichert
  Datenbanken ueber die SQLite-Backup-API, publiziert gestagt/atomar und besitzt
  einen SHA-verifizierten, traversal-sicheren Restorepfad.
- ActionPlan-Erzeugung ist unter Mehrprozesslast atomar idempotent. Scheduler-WAL,
  Owner/Token-Leases und Crash-Recovery bleiben als bewusst kleine gemeinsame
  Koordinationsgrenze in ADR-0007 dokumentiert.
- Reale Parallel-, Lock-, SIGKILL-, Full-/Read-only-Disk-, Backup-/Restore- und
  Compose-Mounttests sowie ein `strace`-Zugriffsauditor sichern M3 ab.

### M2 Unveraenderlicher Code und eindeutige Release-Ausfuehrung

- Gateway, Proxy, Worker und agent-cli starten Shell- und Python-Code nur noch aus
  `/opt/openclaw-agent`; beschreibbarer Workspace-Code wird weder ausgefuehrt noch
  fuer Python-Imports verwendet.
- Compose setzt das Container-Root-Dateisystem read-only und stellt nur ein
  gehaertetes temporaeres `/tmp` sowie die expliziten persistenten Mounts bereit.
- Die idempotente State-Layoutmigration 1 -> 2 sichert und entfernt alten
  synchronisierten Releasecode, bewahrt Konfiguration, Datenbanken, Sessions,
  Korrekturhistorie und lokale Dokumente und exponiert nur notwendige
  Agentenanweisungen/Skills als Image-Links.
- Deployments pruefen die Layoutgrenzen des Zielimages vor dem Stoppen des laufenden
  Stacks; Downgrades auf unbeschriftete Vor-M2-Images brechen fail-closed ab.
- Status und Doctor melden und verifizieren Release-Manifest, VERSION, OCI-/Source-
  Revision sowie reale Python-, Shell- und Worker-Pfade.
- Fixture- und Containerregressionstests pruefen Manipulationen im State-Workspace,
  read-only Imagecode, parallele Starts, fehlgeschlagene Migration, Idempotenz und
  Versions-/Revisionsabweichungen.

### M1 Architekturvertrag, ADRs und Git-Arbeitsweise

- `docs/architecture/README.md` ist der verbindliche Einstieg fuer Systemkontext,
  Container- und Komponentenansicht; Rollen-, Daten- und Trust-Boundary-Matrizen
  dokumentieren technische Ist-Rechte und bekannte Isolationsluecken.
- Sechs nummerierte ADRs entscheiden modularen Monolith, Single Writer,
  SQLite-Datenowner, unveraenderlichen Code, Legacy-Rollback-Untergrenze und den
  maschinenlesbaren Toolvertrag. Offene Folgefragen bleiben sichtbar.
- `CONTRIBUTING.md` und `SECURITY.md` definieren Branch-, Commit-, PR-, Review-,
  Migrations-, Release- und Schwachstellenregeln.
- Systemd-zentrierte Architektur- und alte Git-/Security-/Migrationsdokumente sind
  als nicht normative Historie archiviert; README und Kompatibilitaetslinks zeigen
  auf den aktuellen Containervertrag.
- Ein in `check-repo.sh` integrierter Dokumentationscheck prueft interne Links,
  eindeutige Owner, Releaseverweise, Zwei-Link-Erreichbarkeit und Rollen-/Datenmatrix.

### M0 Baseline, Testvollstaendigkeit und Integritaet

- pytest ist der einheitliche lokale und CI-Test-Runner. Er fuehrt die bisherigen
  349 unittest-Tests und die zuvor ausgelassenen 13 freien Rechnungs-Tests aus;
  getrennte Collection-Waechter verhindern unbemerkte Verkleinerungen.
- Gepinnte Ruff-, mypy-, ShellCheck-, Hadolint-, Coverage- und Build-Pruefungen,
  Compose-Validierung, `git diff --check` und Python-Kompilierung sind Bestandteil
  von `check-repo.sh` und GitHub Actions.
- Ein deterministischer Generator/Verifier deckt die exakte Git-Quellmenge ab und
  bindet `SOURCE_MANIFEST.sha256` in Release-Verifikation, Repository-Check und CI
  ein; positive und negative Regressionstests sichern alle Fehlerklassen.
- Wheel-Build, frische Installation, CLI-/Release-/Testprobe sowie Image-Build und
  Artefaktpruefung sind automatisiert. Die reproduzierbare M0-Messung dokumentiert
  Coverage, Typaltlasten, Modul-/Funktionsgroessen und CI-Containerkennzahlen.
- M0 aendert keine produktiven Container-Mounts, Netzwerke, Berechtigungen,
  Jobzustaende oder fachliche Schreiblogik.
- Die unabhaengige M0-Pruefung ersetzte die globale Ruff-E501-Ausnahme durch eine
  quellzeilengebundene, nicht wachsende Baseline und erweiterte die echten
  Collection-/Manifest-Regressionen.
- Die Artefaktpruefung blockiert nun auch produktive `.env`-Varianten,
  Laufzeitdatenbaeume, lokale virtuelle Umgebungen sowie Schluessel- und
  Zugangsdaten ausserhalb von `/opt/openclaw-agent`; Publish-Images werden vor dem
  Push geprueft.
- Rekursive Dockerignore-Regeln und eine enge Bereinigung nach dem Paketbau halten
  Python-Caches, `build/` und `*.egg-info` aus dem Laufzeitimage. Der dynamische
  Rootfs-Scan sowie der isolierte Container-CLI-Kaltstart sind lokal bestaetigt.

## 3.4.0-r27.2.5 – Robuste Mail-Suche und kontrollierte Kursabrufe

- Erfolgreiche Himalaya-Suchen ohne Treffer werden als vollstaendige leere
  Trefferliste behandelt; nichtleere ungueltige JSON-Ausgaben bleiben Fehler.
- Regressionstests decken leere Suchausgaben, kaputtes JSON und den optionalen
  Container-Smoke-Test fuer einen serverseitigen Nulltreffer ab.
- Depotpositionen und aktivierte Watchlist-Werte werden weiterhin zu einer
  eindeutigen Zielmenge zusammengefuehrt und nun ausdruecklich getestet.
- Der bezahlte EODHD-Zugang wird mit 15-Minuten-Intervall dokumentiert. HTTP
  401, 402 und 403 loesen bis zum naechsten UTC-Tag einen automatischen
  Cooldown aus, statt alle 15 Minuten erneut beim Anbieter anzufragen.
- Der Doctor liest seine Versionsidentitaet aus dem autoritativen
  `RELEASE.json`, statt eine veraltete Paketkonstante auszugeben.

## 3.4.0-r27.2.4 – Waehrungssichere aktuelle Depotbewertung

- Ein EODHD-Kursrefresh nimmt benoetigte FX-Paare wie `EURUSD.FOREX` in
  denselben begrenzten Batch wie die Aktienkurse auf und speichert Kurs,
  Quellzeit, Empfangszeit und Provider versioniert in der Portfolio-Datenbank.
- Der neue read-only Befehl `portfolio valuation` berechnet je Position den
  aktuellen Kurs in Originalwaehrung, den FX-konvertierten Kurs in der
  DKB-Snapshotwaehrung, Depotwert, Einstandswert und Gewinn/Verlust sowie
  konsistente Waehrungssummen.
- Fehlende, kritisch veraltete oder unplausibel zeitgestempelte Aktien-/FX-Kurse
  brechen die Gesamtbewertung fail-closed ab; Teilwerte werden nicht als
  vollstaendiger Depotgewinn summiert.
- Tool-Registry, Skill, Betriebsvertrag und Befehlsreferenz verpflichten den
  Agenten bei aktuellen Gewinnfragen auf das deterministische
  Bewertungswerkzeug statt auf manuelle EUR/USD-Arithmetik.
- Regressionstests pruefen EODHD-Aktien/FX-Batching, die Kehrwertumrechnung von
  EURUSD, korrekte EUR-Positionen und den Abbruch ohne erforderlichen FX-Kurs.

## 3.4.0-r27.2.3 – Bestaendige EODHD-Zuordnung bei neuen DKB-Snapshots

- Ein neuer DKB-Depotsnapshot darf die Waehrung einer bereits bestaetigten
  EODHD-Symbol-/MIC-Zuordnung nicht mehr mit der DKB-Snapshotwaehrung
  ueberschreiben.
- `portfolio holdings` zeigt `quote_currency` erst nach bestaetigter
  Marktdatenzuordnung; `currency` bleibt weiterhin die Waehrung der importierten
  DKB-Snapshotwerte.
- Ein Regressionstest bildet die kritische Reihenfolge DKB-Import,
  EODHD-Zuordnung und spaeterer neuer DKB-Snapshot ab.

## 3.4.0-r27.2.2 – Getrennte Snapshot- und Kurswaehrung

- DKB-Einstiegskurs, Bewertungskurs und Snapshot-Gewinne behalten ihre eigene
  Importwaehrung, auch wenn die bestaetigte EODHD-Zuordnung fuer ein
  US-Wertpapier in USD notiert.
- `portfolio holdings` gibt die DKB-Waehrung als `currency` und die
  Marktdatenwaehrung separat als `quote_currency` aus, damit der Agent keine
  EUR-Einstandswerte direkt mit USD-Kursen verrechnet.
- Bereits importierte identische DKB-Dateien koennen die Snapshot-Waehrung
  idempotent anhand derselben geprueften SHA-256 nachtragen.

## 3.4.0-r27.2.1 – Optionale DKB-Gewinnfelder

- Leere Werte in den vorhandenen DKB-Spalten `Absoluter Gewinn` oder
  `Relativer Gewinn` werden als unbekannt bewahrt und blockieren nicht mehr den
  gesamten Depotimport.
- Einstiegskurs, Bewertungskurs, Stückzahl, ISIN und die übrigen Pflichtdaten
  bleiben strikt validiert; ungültige nichtleere Gewinnwerte bleiben sichtbare
  Importfehler.
- Ein Regressionstest bildet den produktiv beobachteten DKB-Leerwert ab.

## 3.4.0-r27.2 – Vollstaendige Portfolio-Werkzeuge und DKB-Snapshotwerte

- Ein eigener read-only Befehl `portfolio quotes get --isin` liefert einen
  gespeicherten Einzelkurs mit Waehrung, Provider, Quellzeit und Frische, ohne
  dass der Agent SQLite direkt lesen oder eine Websuche improvisieren muss.
- Der Personal-Assistant-Skill, die Tool-Registry, der Betriebsvertrag und die
  Befehlsreferenz enthalten jetzt die vollstaendige Portfolio-Matrix
  einschliesslich Doctor, Watchlist-Aenderungen, Refresh/Force, Kursmarken und
  Jobsteuerung. Ungueltige Optionen wie `quotes status --detailed` und der
  erfundene Pfad `portfolio setup` werden ausdruecklich ausgeschlossen.
- Strikte DKB-CSV-Imports bewahren Einstiegskurs, Bewertungskurs, absoluten und
  relativen Gewinn sowie Assetklasse im unveraenderlichen Depot-Snapshot und
  geben diese Werte ueber `portfolio holdings` aus.
- Bereits importierte identische DKB-Dateien koennen die neuen Snapshotfelder
  sicher anhand derselben ClamAV-geprueften SHA-256 nachtragen, ohne einen
  zweiten Import oder eine neue Position anzulegen.
- Portfolio-Intervalle von 15, 30, 60, 90 und 120 Minuten werden kontrolliert
  unterstuetzt. Fuer ein kostenloses Kontingent mit 20 Aufrufen pro Tag ist 90
  Minuten der konservative Startwert; passende Frischegrenzen werden gesetzt.
- Regressionstests gleichen alle registrierten Portfolio-Werkzeuge gegen Skill
  und Betriebsvertrag ab und pruefen Einzelkursausgabe, DKB-Kennzahlen,
  idempotentes Backfill sowie das 90-Minuten-Setup.

### Serverseitige Mail-Suche

- `mail search` filtert jetzt direkt auf dem IMAP-Server ueber alle lesbaren
  Ordner, einschliesslich Review-Ordnern. Absender, Betreff und Textinhalt
  werden beruecksichtigt; alte Nachrichten verschwinden nicht mehr hinter der
  normalen Listen-Seitengroesse.
- Mehrteilige Suchanfragen verknuepfen bis zu zwoelf eindeutige Suchwoerter mit
  UND, wobei jedes Wort in Absender, Betreff oder Text vorkommen darf.
- Die Rueckgabe kennzeichnet mit `complete`, `folder_errors` und
  `results_may_be_truncated`, ob alle Ordner erfolgreich und ohne moegliche
  Trefferbegrenzung durchsucht wurden. Der Agent darf bei Teilfehlern oder
  erreichtem Limit nicht behaupten, eine Mail existiere nicht.
- Ein vollstaendiges Suchversagen, eine leere Ordnerliste und ueberlange
  Anfragen werden als sichtbare Fehler gemeldet statt als falsches
  Nulltreffer-Ergebnis.
- CLI-Hilfe, Tool-Registry, Personal-Assistant-Skill, Betriebsanweisung und
  Dokumentation beschreiben dieselbe Suchsemantik. Regressionstests decken alte
  Archivmails, Unicode-Namen, Teilausfaelle, Trefferlimits und die
  Agenten-Exposition ab.
- Die Aenderung wird erst mit einem neu gebauten und geprueften Container-Image
  aktiv. Nach dem Deployment ist ein Gateway-Neustart beziehungsweise eine neue
  Agentensitzung erforderlich, damit der aktualisierte Skillkontext geladen
  wird.

### DKB-CSV-Depotimport aus Nextcloud

- Der Portfolio-Monitor importiert neben Portfolio-Performance-XML jetzt das
  strikt validierte DKB-Depot-CSV-Format mit UTF-8/BOM, Semikolon-Trennung,
  deutschem Zahlenformat, Stichtag, Depotnummer, WKN, ISIN, Waehrung und
  Stueckzahl.
- Lokale CSVs bleiben auf den kontrollierten Portfolio-Importordner begrenzt.
  Alternativ kann eine exakt ausgewaehlte Datei direkt unter
  `Assistent/Finanzen/Portfolio/` aus Nextcloud gelesen werden.
- Nextcloud-Snapshots verwenden unveraenderliche, datierte Dateinamen. Das
  Datum im Namen muss mit dem einzigen CSV-Stichtag uebereinstimmen; alte
  Snapshots werden nie ueberschrieben.
- Download und Import sind groessenbegrenzt, an den zuvor gelisteten ETag
  gebunden, ClamAV-geprueft, SHA-256-idempotent und erfordern vor jedem
  produktiven `--yes`-Import einen Dry-Run.
- Tool-Registry, CLI, Skill, Betriebsvertrag, Dokumentation und Regressionstests
  beschreiben denselben sicheren Ablauf. Beliebige Broker-CSV-Layouts bleiben
  bewusst gesperrt.

## Test-Branch – Transaktionale Container-Remigration und sicherer Rollback

- Remigrationen sichern den bestehenden `/srv/openclaw`-Zustand vor dem
  Publish und stellen ihn bei einem Teilfehler wieder her.
- Ein expliziter Gateway-Auth-Modus bevorzugt ein passendes Legacy-Secret;
  unpassende alte Container-Secrets blockieren eine sichere Remigration nicht
  mehr und bleiben über den verifizierten Vorzustand wiederherstellbar.
- Release-Backups verknüpfen das Legacy-Migrationsarchiv mit Pfad,
  Archivmitglied und SHA-256. Ein unvollständiger Legacy-Workspace wird daraus
  wiederhergestellt, bevor ein Rollback die aktuellen Container stoppt.
- Test-Deployments prüfen Docker-Zugriff und vollständige Git-Revision, ohne
  Gruppenrechte selbst zu verändern.
- Vor und nach dem Start der Container wird geprüft, dass kein alter
  systemd-Writer aktiv oder per Timer aktiviert ist.
- Ein harmloses `systemctl reset-failed` für eine noch nicht geladene Unit macht
  einen anschließend erfolgreichen `jobs on`-Vorgang nicht mehr fälschlich
  fehlerhaft.

## Test-Branch – Image-verwaltete Tool-Standards und neue Mailentwuerfe

- Neue Mails koennen mit `mail compose-draft` vollstaendig vorbereitet und erst
  nach separater ausdruecklicher Freigabe mit `mail compose-send --yes`
  versendet werden.
- Direkte Mail-Suche, Lesen, Antwortentwuerfe und Versand werden nun korrekt an
  den Personal-Assistant-Core statt an das alte Mail-CLI geroutet.
- Releaseeigene Tool- und Policy-Standards liegen im unveraenderlichen Image.
  Lokale TOML-Dateien bleiben installationsbezogene Overrides; Sicherheits- und
  Genehmigungsregeln werden additiv zusammengefuehrt.
- Die direkte Mail-Einrichtung erteilt `read`, `move` und `forward` nur nach
  ausdruecklicher `--approve-permissions`-Freigabe.
- Container-Smoke-Tests pruefen die registrierten Faehigkeiten und den
  Compose-CLI-Einstieg, ohne eine Mail zu versenden.

## 3.4.0-r27.1 – Einheitliche EODHD-Depotkurse fuer US und Xetra

- EODHD ersetzt Twelve Data als einzigen Portfolio-Marktdatenanbieter und liefert US- sowie Xetra-Werte ueber denselben kontrollierten Live/Delayed-Endpunkt.
- Bis zu 20 bestaetigte Instrumente werden in einer begrenzten EODHD-Anfrage gebuendelt; RHM/XETR wird sicher zu RHM.XETRA und bestaetigte US-MICs werden zu `.US` uebersetzt.
- Der EODHD-Schluessel liegt getrennt als `PORTFOLIO_EODHD_API_KEY` im Host-Secrets-Verzeichnis; URL, Token und verkettete HTTP-Fehler werden aus Ausgaben und Tracebacks ferngehalten.
- Alte Twelve-Data-Konfiguration wird nach dem Update fail-closed deaktiviert und niemals stillschweigend mit einem anderen Anbieter oder alten Secret weiterverwendet.
- Kursfrische wird je Instrument anhand der Xetra- beziehungsweise US-Handelszeit bewertet; gespeicherte historische Kurse und Depot-Snapshots bleiben erhalten.
- Portfolio-Setup, Tool-Registry, Skill, Befehlsreferenz und Betriebsvertrag beschreiben EODHD, 15-Minuten-Abruf und die typische 15- bis 20-minuetige Kursverzoegerung konsistent.
- Regressionstests pruefen EODHD-Batchantworten, Secret-Redaktion, sichere Legacy-Deaktivierung und die vollstaendige Agenten-Exposition.

## 3.4.0-r27.0.1 – Container-Migrations- und Betriebsfixes

- Die Container-Migration schreibt aktive absolute Workspace-Pfade in openclaw.json sowie den produktiven TOML-Konfigurationen sicher von der nativen Home-Struktur auf /home/node/.openclaw/workspace um.
- Himalaya-Zugangsdaten werden bei einer Live-Migration aus secret-tool in geschuetzte Dateien unter /srv/openclaw/secrets uebernommen; der Container liest sie anschliessend ohne Desktop-Keyring.
- Oeffentliche lokale CA-Zertifikate unter /srv/openclaw/config/ca werden beim Containerstart automatisch mit dem System-Truststore zu einem Laufzeit-Bundle fuer Python, Requests und Node.js kombiniert.
- Der ClamAV-Updater besitzt einen eigenen Healthcheck fuer main-, daily- und bytecode-Signaturen und erbt nicht mehr versehentlich den Gateway-Port-Check.
- Eine fehlende Mail-Agent-Nextcloud-Sektion wird nur bei vollstaendig vorhandenen Nextcloud-Zugangsdaten automatisch und idempotent ergaenzt.
- calendar create wird in Tool-Registry, Skill und Dokumentation ausdruecklich ohne --yes beschrieben; ein Regressionstest verhindert die erneute Erzeugung des ungueltigen Schalters.
- refresh-deployment.sh aktualisiert Compose- und Deployment-Skripte aus einem Git-Checkout, ohne die produktive .env oder aktive lokale Hooks zu ueberschreiben.
- Die GHCR-Standardreferenz, Docker-only-Ausgangswerte und die fuer diese eingeschraenkte Nextcloud-Installation optionale externe Hook-Pflicht wurden an den produktiven Betrieb angepasst.

## 3.4.0-r27.0 – Containerbetrieb mit verifiziertem Backup, Produkttest und Rollback

- Der komplette Agent laeuft aus einem unveraenderlichen Docker-Image auf Basis des offiziellen OpenClaw-Images; Code und Abhaengigkeiten werden von Konfiguration, Geheimnissen und persistenten Laufzeitdaten getrennt.
- Der bestehende Live-Zustand kann einmalig nach /srv/openclaw migriert werden; alte systemd-Writer werden dabei gestoppt, waehrend der urspruengliche Live-Ordner als zusaetzliche Rueckfallebene erhalten bleibt.
- Vor jedem Imagewechsel werden alle Writer gestoppt, SQLite-Datenbanken geprueft, State, Konfiguration und Secrets archiviert, die Pruefsumme validiert und eine testweise Wiederherstellung ausgefuehrt.
- Eine neue Version startet zuerst nur Gateway und Ollama-Prioritaetsproxy, fuehrt danach einen begrenzten Dry-Run und optional einen schreibenden Produktivlauf aus und aktiviert die Hintergrundworker erst nach erfolgreichem Smoke-Test.
- Bei einem Fehler stellt rollback.sh den vorherigen lokalen Datenstand und das vorherige Image automatisch wieder her; fuer externe IMAP-, Nextcloud-, CardDAV- und CalDAV-Aenderungen sind verpflichtende Backup- und Restore-Hooks vorgesehen.
- Mail-, Sync- und Supervisor-Zeitplaene laufen ohne systemd als getrennte Container-Worker und respektieren weiterhin den im Agenten gespeicherten ON/OFF-Sollzustand.
- OPENCLAW_WORKSPACE wird nun in allen relevanten Pfaden respektiert, damit der persistente Workspace ausserhalb des Images liegt und derselbe Quellstand lokal, in Tests und im Container reproduzierbar verwendet wird.
- Eine GitHub-Actions-Pipeline testet den Quellstand und veroeffentlicht getaggte Images mit Commit- und Release-Tag in die private GitHub Container Registry.

## 3.4.0-r26.4 – Agent erkennt Kalender-, Aufgaben- und Kontaktwerkzeuge korrekt

- Der installierte `personal-assistant`-Skill wurde auf den aktuellen Funktionsstand gebracht und beschreibt Kalender, Aufgaben und Kontakte nicht mehr faelschlich als ausschliesslich create-only.
- Bei Fragen nach anstehenden Terminen oder offenen Aufgaben muss der Agent zuerst `calendar status/list` beziehungsweise `tasks status/list` verwenden, statt die Funktion ohne Pruefung zu verneinen.
- Widerspruechliche spaetere Abschnitte in `AGENTS.md` wurden entfernt; die Betriebsanweisung stimmt nun mit R26.3-Backend, CLI und Tool-Registry ueberein.
- Kalender- und Aufgaben-Konfigurationswerkzeuge zeigen fuer den ausdruecklich gewuenschten Schreibzugriff konsistent `--allow-update --yes`.
- CLI-Hilfetexte unterscheiden klar zwischen neuem Anlegen und ETag-geschuetztem Aktualisieren bestehender Objekte.
- Ein Regressionstest verhindert kuenftig veraltete Skill-Versionen, create-only-Falschbehauptungen und fehlende List-/Update-Werkzeuge.
- Nach der Installation muss der OpenClaw-Gateway-Prozess neu gestartet oder eine neue Agentensitzung begonnen werden, damit der aktualisierte Skillkontext geladen wird.

## 3.4.0-r26.3 – ETag-geschuetztes Bearbeiten von Kalenderterminen und Aufgaben

- `calendar list` und `calendar search` liefern bestehende VEVENTs mit exakter UID; `calendar update` bearbeitet nur einen eindeutig ausgewaehlten Eintrag.
- `tasks update` aendert eine bestehende VTODO-Aufgabe oder setzt sie kontrolliert auf `COMPLETED`; Titel, Start, Faelligkeit, Beschreibung, Prioritaet, Kategorien, Status und Fortschritt sind einzeln aktualisierbar.
- Kalender- und Aufgabenupdates muessen bei der jeweiligen Konfiguration mit `--allow-update --yes` bewusst aktiviert werden und benoetigen live bestaetigte CalDAV-Update-Rechte.
- Jeder PUT verwendet `If-Match` mit der unmittelbar zuvor gelesenen ETag. Parallele Aenderungen fuehren zu einem sichtbaren Konflikt statt zu stillem Ueberschreiben.
- Teilaktualisierungen erhalten UID, Teilnehmer, Alarme, Zeitzonen, Wiederholungsregeln, Ausnahmen und unbekannte iCalendar-Eigenschaften.
- Wiederkehrende Termine und Aufgaben sind standardmaessig gesperrt und benoetigen eine gesonderte ausdrueckliche Serienfreigabe.
- Jede Aenderung laeuft als auditierter ActionPlan mit exakter UID sowie optionalen Erwartungswerten. Loeschen, Massenbearbeitung und Verschieben zwischen Sammlungen bleiben verboten.

## 3.4.0-r26.2 – ETag-geschuetztes Bearbeiten von CardDAV-Kontakten

- `contacts update` bearbeitet genau einen zuvor per `contacts search` oder `contacts list` gefundenen Kontakt anhand seiner exakten UID.
- Schreibzugriffe muessen bei der Adressbuchkonfiguration mit `--allow-update --yes` bewusst aktiviert werden und benoetigen live bestaetigte CardDAV-Update-Rechte.
- Der aktuelle Kontakt wird unmittelbar vor der Aenderung gelesen; der PUT verwendet `If-Match` mit der aktuellen ETag und bricht bei einer parallelen Aenderung mit Konflikt ab.
- Teilaktualisierungen ersetzen nur explizit genannte Felder. UID, Anschrift, Geburtstag, Foto und unbekannte vCard-Erweiterungen bleiben erhalten.
- Wiederholte `--email`- oder `--phone`-Optionen ersetzen die jeweilige komplette Liste; `--clear-*` leert das Feld bewusst.
- E-Mail-Dubletten, unerwartet geaenderte Ausgangsdaten und unbeabsichtigte Namenskollisionen werden vor dem Schreibzugriff blockiert.
- Jede Kontaktaktualisierung ist ein auditierter, freigabepflichtiger ActionPlan. Kontakt-Loeschen, Merge und automatische Massenupdates bleiben verboten.

## 3.4.0-r26.1 – Robuste Ollama-JSON-Antworten und konservative Batch-Laufzeiten

- `done_reason = length` wird als abgeschnittene Modellantwort erkannt und getrennt von normal fehlerhaftem JSON behandelt.
- Einzelantworten erhalten genau einen Schema-Retry mit 1024 statt 512 Ausgabetokens.
- Abgeschnittene Batches werden in kleinere Gruppen geteilt; derselbe grosse Batch wird nicht nochmals mit `format=json` generiert.
- Standardmaessig werden hoechstens drei Mails pro Batch und nur eine Mail-Modellgruppe gleichzeitig verarbeitet.
- Split-Retries erhalten 300 Sekunden und koennen bis zu sicheren Einzelanfragen heruntergeteilt werden.
- Der Hintergrund-Burst des Mail-Agenten ist deaktiviert; der zweite Prioritaetsslot bleibt fuer interaktive Agentenanfragen verfuegbar.
- Die R26-Rechnungsablage und das Nextcloud-Jahresregister bleiben unveraendert enthalten.

## 3.4.0-r26 – Zuverlaessige Rechnungsablage und Nextcloud-Jahresregister

- Native PDF-Textschichten haben Vorrang; OCR wird nur noch als Fallback bei unbrauchbarem Text oder unsicherem Rechnungsdatum ausgefuehrt.
- Ein sicher erkanntes Rechnungsdatum bestimmt die Nextcloud-Ablage unter Jahr und Monat unabhaengig von fehlenden Zusatzdaten.
- Nur ein unsicheres Rechnungsdatum fuehrt nach `Pruefen`; unvollstaendige Betrags-, Firmen-, Nummern- oder Kategoriedaten bleiben als CSV-Pruefstatus im normalen Jahresordner.
- Pro Jahr existiert ausschliesslich `<Rechnungsordner>/<YYYY>/Rechnungen_<YYYY>.csv` in Nextcloud; eine produktive lokale Registerkopie wird nicht mehr erzeugt.
- Jede neue, korrigierte oder erneut erkannte Dublettenrechnung synchronisiert das Jahresregister. Fehler werden nicht still uebersprungen.
- Die kontrollierte CSV-Ersetzung prueft Pfad, Jahr, Schema und SHA-256 und verwendet ETag-Vorbedingungen gegen parallelen Datenverlust. Alle anderen Ueberschreibverbote bleiben bestehen.
- Die R26-Konfigurationsmigration aktiviert Metadaten und Jahresregister, erzwingt den Semikolon-Standard und entfernt den veralteten lokalen `register_dir`-Eintrag atomar.
- Installer und Rollback sichern den bisherigen Stand und entfernen keine produktiven Rechnungsdaten oder PDFs.

## 3.4.0-r25 – Prioritaetsgesteuerter Zwei-Slot-Betrieb fuer Gemma

- Zwei echte parallele Modellslots im lokalen Ollama-Prioritaetsproxy.
- Automatische Mailarbeit nutzt normalerweise hoechstens einen Slot; der zweite Hintergrundslot ist nur im Aufholbetrieb und ohne Vordergrundverkehr zulaessig.
- Interaktive und normale Agentenanfragen werden vor neu beginnender Hintergrundarbeit eingeplant.
- Unabhaengige Mailgruppen koennen parallel klassifiziert werden; Ergebnisreihenfolge und sichere Fallbacks bleiben stabil.
- Standard-Mailkontext 16384 Tokens, `keep_alive = "1h"`, Einzel-Timeout 600 Sekunden und Batch-Timeout 300 Sekunden.
- Atomare, idempotente R25-Konfigurationsmigration mit vollstaendigem Rollback.
- Telemetrie zeigt aktive Slots, maximale Slotzahl und beobachtete Parallelitaet.

## 3.4.0-r24 – Begrenzte Ollama-Laufzeiten und belastbare Mail-Telemetrie

- Queue-Wartezeit und Modelllaufzeit werden getrennt begrenzt und ausgewertet.
- Ein Timeout fuehrt hoechstens zu einem begrenzten Split-Versuch; rekursive Langzeit-Retries sind ausgeschlossen.
- Der automatische Mail-Drain besitzt 40 Minuten Gesamtbudget mit drei Minuten Sicherheitsreserve und beendet sich kontrolliert vor `TimeoutStartSec=50min`.
- Fortschritt, laufende Modellversuche und Abbruchgrund werden bereits waehrend des Laufs datensparsam gesichert.
- Lebende Inflight-Laeufe werden nicht mehr als unterbrochen gewertet oder von Parallelstarts ueberschrieben.
- Auswertungen deduplizieren alte Mehrfacheintraege derselben `run_id`.
- Der Prioritaetsproxy meldet `queue_timeout` und `upstream_timeout` maschinenlesbar und begrenzt Upstream-Aufrufe standardmaessig.

## 3.4.0-r23.4 - CardDAV-Kontakte lesen und create-only aus Mails anlegen

- `contacts discover` listet erreichbare CardDAV-Adressbuecher read-only mit stabiler `resource_id` und Live-Rechten.
- Ein Adressbuch wird nur nach ausdruecklicher Auswahl konfiguriert; Kontakte koennen live aufgelistet und durchsucht werden.
- `contacts create` legt neue vCards mit `If-None-Match: *` create-only an; Update und Loeschen bleiben gesperrt.
- `contacts from-mail --dry-run` liest genau eine ausgewaehlte Mail, scannt sie lokal und erzeugt einen konservativen Kontaktvorschlag aus Absender und Signatur.
- Exakte E-Mail-Dubletten werden nicht erneut angelegt, Namenskollisionen erfordern Freigabe und no-reply-Absender werden blockiert.

## 3.4.0-r23.3 - Garantierte plausible Deck-Faelligkeitsdaten

- Jede aus einer Mail erzeugte agentenverwaltete Bestellkarte erhaelt ein nichtleeres `dueDate`.
- Prioritaet: Retourenfrist, erwartete Lieferung/Zustellung, Bestelldatum, Mail-Eingangsdatum und erst zuletzt das lokale Verarbeitungsdatum.
- Datumsquelle und Konfidenz werden in der lokalen Bestelldatenbank sowie im verwalteten Kartenbereich dokumentiert.
- Bereits vorhandene plausible Deck-Daten bleiben bei spaeteren Mailereignissen unveraendert.
- Neue Vorschau und kontrollierter Backfill ergaenzen nur fehlende Daten agentenverwalteter Karten.

## 3.4.0-r23.2 - Deck-Datum aus dem echten Mail-Eingang

- Routine-Mail-Karten im Bestell-Deck verwenden den Eingangszeitpunkt der ersten Quellmail als Deck-Datum.
- Mail-Header-Datum und serverseitiger Eingangszeitpunkt werden getrennt behandelt.
- Spaetere Statusmails veraendern das urspruengliche Deck-Datum nicht.
- Bestehende Bestelldatenbanken werden additiv migriert.

## 3.4.0-r23.1 – Produktionsinstaller ohne pytest-Abhängigkeit

- Produktive Installation benötigt kein pytest mehr.
- Standardbibliotheks- und Laufzeit-Smoke-Checks ersetzen die verpflichtende Entwickler-Testsuite.
- Optionale Volltests bleiben über `OPENCLAW_INSTALL_RUN_TESTS=1` verfügbar.
- Kumulativ installierbar von R22.4 und R23.

## 3.4.0-r23 – Sichere Rechnungs-OCR und fortlaufendes Jahresregister

- PDF-Textschicht zuerst; Tesseract-OCR nur bei niedriger Textqualitaet, fehlenden Pflichtfeldern oder geringer Konfidenz.
- Rechnungsdatum wird nur aus expliziten Rechnungsdatumsfeldern bestaetigt; Leistungs-, Liefer-, Bestell- und Faelligkeitsdatum werden ausgeschlossen.
- Text/OCR-Widersprueche bei Datum, Nummer oder Bruttobetrag erzwingen `Pruefen` statt stiller Uebernahme.
- Atomisches Jahresregister als UTF-8-BOM/CSV mit Semikolon, Dezimalkomma, Rechnungsnummer, Rechnungssteller, Kategorie, Netto, USt und Brutto.
- Kontrollierter Nextcloud-Backfill fuer bestehende Archive mit Read-Scope, Virenscan, Dry-Run und ausdruecklichem `--yes`.
- Registrierte Agentenwerkzeuge fuer Status, Liste, Prueffaelle, Korrektur, lokalen Export, create-only Nextcloud-Export und Backfill.

## 3.4.0-r22.4 – CalDAV-Discovery fuer Kalender und Aufgabenlisten

- `calendar discover` listet erreichbare VEVENT-Kalender read-only mit stabiler `resource_id`, Komponenten und Serverrechten.
- `tasks discover` listet erreichbare VTODO-Aufgabenlisten read-only; reine Aufgabenlisten und kombinierte Kalender werden korrekt unterschieden.
- `calendar configure --resource ... --yes` und `tasks configure --resource ... --yes` konfigurieren nur eine zuvor live entdeckte Ressource.
- Vor der Konfiguration werden VEVENT/VTODO sowie Lese- und Anlegerechte des Servers geprueft.
- Discovery veraendert weder `tools.toml` noch `resources.toml`; die Auswahl bleibt eine ausdrueckliche Nutzerentscheidung.

## 3.4.0-r22.3 – Robustes Nicht-Spam-Gegenlernen und Herkunftsnachweis

- INBOX-Restore wird mit Herkunft und vorherigem Status als explizites Nicht-Spam-Feedback gespeichert.
- Nicht-Spam wirkt nur auf dasselbe Absender-/Betreffmuster, nicht pauschal auf alle Mails eines Absenders.
- Spam-Gegenbelege blockieren erneute Spamzuordnung, ohne Routine- oder Wichtig-Muster zu ueberschreiben.
- Neues read-only Werkzeug `mail learning not-spam` zeigt Herkunft und Feedback-ID ohne Mailinhalte.
- Der Spam-Restore-Regressionsfall laeuft mit explizit sauberem Antivirus-Test reproduzierbar durch.

## 3.4.0-r22.2 – Sichere Musterentscheidungen und belastbare Originalklassifikation

- Routine/Spam erst nach zwei konsistenten Mustertreffern.
- Relevante Muster werden bereits nach einem eindeutigen Treffer schuetzend beruecksichtigt.
- Unveraenderlicher Originalentscheidungs-Snapshot vor Nutzerkorrekturen.
- Keine scheinbare 100-Prozent-Modellgenauigkeit aus korrigierten Altzeilen.
- Kategorienmetriken, Konfusionsmatrix und stabile Konflikt-IDs.

## 3.4.0-r22.1 – Robuste Migration bestehender Lernhistorie

- Fehlende Lernspalten werden vor dem Index `idx_feedback_subject_pattern` angelegt.
- Vorhandene `feedback`-Datensaetze bleiben erhalten; Betreffmuster und Korrekturordner werden aus den bisherigen Feldern rueckbefuellt.
- Der Installer erstellt ein konsistentes SQLite-Backup und prueft die Migration zuerst auf einer Datenbankkopie.
- `PRAGMA quick_check`, Spalten- und Indexpruefung muessen erfolgreich sein, bevor Dienste neu gestartet werden.
- Neuer Regressionstest bildet eine produktive R20.2/R22-Altdatenbank mit `PRAGMA user_version=1` nach.

## 3.4.0-r22 – Lernqualitaet, Konfliktanalyse und pseudonymisierte Evaluation

- Chronologische Walk-forward-Evaluation verhindert, dass eine Korrektur sich selbst als Treffer bewertet.
- Die neue Musterlogik wird gegen die alte pauschale Absenderlogik und gespeicherte Originalklassifikationen verglichen.
- Gefaehrliche Fehler wie relevante Mail als Routine/Spam und Spam als relevant werden separat gezaehlt.
- Ein aggregierter Qualitaetsbericht zeigt Datenbasis, Abdeckung, Genauigkeit, gemischte Absender und Musterkonflikte ohne Mailinhalte.
- Optionaler lokaler Datensatzexport pseudonymisiert Absender, Domain, Betreffmuster und Message-Key per nicht gespeichertem Export-Schluessel.
- Der Export enthaelt keine Mailtexte, Rohbetreffe, E-Mail-Adressen oder Message-IDs und wird mit Dateimodus 0600 geschrieben.


## 3.4.0-r21 – Musterbasiertes Mail-Lernen und dynamische Korrekturordner

- Nutzerkorrekturen wirken auf Absender plus normalisiertes Betreffmuster statt pauschal auf den gesamten Absender.
- Absender mit verschiedenen korrigierten Mailtypen werden als gemischt erkannt und nicht durch eine Absenderregel erzwungen.
- Aehnliche Korrekturen werden mit Typ-Label und privacy-sicheren Merkmalen als nachvollziehbare Modellbeispiele bereitgestellt.
- Dynamische Korrektur-Unterordner koennen nur nach ausdruecklichem Nutzerauftrag angelegt oder als Lernquelle deaktiviert werden.
- Neue registrierte Agentenwerkzeuge zeigen Feedback, gemischte Absender, Musterkonflikte und Lernordner an.
- Es findet kein Modell-Fine-Tuning statt; alle Lernentscheidungen bleiben sofort nachvollziehbar und rueckgaengig.


## 3.4.0-r20.2 – Verbindliche Versions- und Updatekenntnis

- `RELEASE.json` ist die einzige maschinenlesbare Laufzeitquelle fuer die installierte Version.
- Neue registrierte Befehle `assistant.sh version --verify`, `--history` und `--since`.
- `assistant status` und `assistant doctor` liefern die verifizierte Release-Identitaet.
- AGENTS.md verpflichtet den Agenten, Versionsangaben niemals aus Erinnerung oder Paketnamen abzuleiten.
- Installer erkennt den vorherigen Stand, setzt Installationszeit/ID erst nach erfolgreichem Dateiaustausch und sendet ein OpenClaw-Updateereignis.
- README, AGENTS.md und CHANGELOG werden gegen die aktuelle Release-Version geprueft.

## 3.4.0-r20.1 – Stabiler Wiederanlauf und vollstaendige Agentensteuerung

- Mail-Timer und Mail-Interface werden vor dem sicheren Wiederherstellungs-Dry-Run geordnet gestoppt.
- Echte Prozesssperre wird geprueft; temporaere Lock-Konflikte erhalten keinen 30-Minuten-Cooldown.
- Ollama- und Performancebefehle sind als stabile `assistant.sh`-Werkzeuge registriert.
- Installer stellt Timer wieder her, ohne Supervisor und Mail-Interface gleichzeitig zu starten.

## 3.4.0-r20 – Zentrale Ollama-Priorisierung

- Lokaler, nur an Loopback gebundener Ollama-Prioritaetsproxy fuer alle Agentenfunktionen.
- Direkte OpenClaw-Anfragen und explizite Mail-Tool-Aufrufe erhalten Vorrang vor automatischer Mailklassifikation.
- Single-Flight-Ausfuehrung schuetzt das grosse lokale Modell vor konkurrierenden Kontexten und VRAM-Ueberlastung.
- Nicht-praemptiv: laufende Modellantworten werden nicht abgebrochen; nur neue Aufrufe werden geordnet.
- Starvation-Schutz, Queue-Limits, Zeitgrenzen, Streaming-Durchleitung und defensive Fail-open-Logik.
- Supervisor ueberwacht Proxy und Ollama-Upstream; systemd startet den Proxy nach Fehlern neu.
- R18-Telemetrie erfasst nun zusaetzlich die Wartezeit in der Ollama-Warteschlange.
- Technische Unit- und Skriptnamen bleiben aus Kompatibilitaetsgruenden unveraendert; fachlich ist `mail-agent.service` das Mail-Interface des OpenClaw-Agenten.

## 3.4.0-r17 – Automatische sichere Mail-Freigabe

- Maschinenlesbarer `mail-agent production-check` fuer die produktive Sicherheitsfreigabe.
- Supervisor erkennt Exit-Status 4 durch fehlenden oder veralteten Dry-Run-Fingerprint.
- Automatischer, auf fuenf Mails begrenzter Dry-Run nur wenn alle Pflicht-Health-Checks erfolgreich sind.
- JSON-Ergebnis, Fehlerfreiheit und Production-Gate werden vor dem normalen Dienststart erneut geprueft.
- Kein `--force`; keine automatische Aenderung von Zugangsdaten, Regeln, Berechtigungen oder Virenschutz.
- 30-Minuten-Cooldown nach fehlgeschlagenem Auto-Dry-Run gegen Wiederholungsschleifen.
- OpenClaw-Ereignis meldet sowohl erfolgreiche als auch fehlgeschlagene automatische Wiederherstellung.

## 3.4.0-r16 – Job-Supervisor und Selbstheilung

- Persistenter Sollzustand fuer Hintergrundjobs mit `ON`, bewusstem `OFF` und unerwartetem Fehlerzustand.
- Registrierte Befehle `jobs status/check/alerts/on/restart/off`.
- Fuenf-Minuten-Supervisor fuer systemd-Timer und fehlgeschlagene Dienste.
- Sofortiges OpenClaw-Systemereignis bei neuen oder behobenen Betriebsalerts, ohne wiederholten Alarm fuer unveraenderte Fehler.
- Heartbeat-Vertrag fuer verbindliche Fehlerdiagnose und Meldung statt unbelegter Arbeitsbehauptungen.
- Produktive Mail-Preflight-Reparatur fuer ausschliesslich fehlende konfigurierte `Agent/...`-Ordner.
- Expliziter Standard-ON-Schalter installiert fehlende paketierte User-Units und startet Mailautomatik sicher.

## 3.4.0-r14 – Nextcloud Deck Bestellmonitor

- Offizieller Nextcloud-Deck-REST-Connector fuer Boards, Spalten und Karten.
- Lokale Bestelldatenbank mit Ereignishistorie, Deduplizierung und Sync-Retry.
- Mailklassifizierung extrahiert Bestellbestaetigung, Versand, Tracking, Zustellung, Retoure, Erstattung und Storno.
- Automatische Aktualisierung ausschliesslich agentenverwalteter Deck-Karten.
- Historischer Backfill aus lokalen Mail-Snapshots mit Dry-Run.
- Neue Agentenwerkzeuge `deck discover`, `orders status/list/sync` und `mail orders-import`.
- Keine Loeschungen, keine Board-Freigaben und keine Aenderung manueller Karten.

## 3.4.0-r12

- Added registered direct `calendar status` and `calendar create` agent tools.
- Added create-only event generation with ISO-8601 validation and Europe/Berlin defaults.
- Added narrow configured-tool approval without weakening the global calendar policy.
- Added deterministic UID/idempotency and remote CalDAV verification before duplicate claims.
- Kept event update, overwrite and delete hard-disabled.
- Added direct calendar setup, Doctor evidence, documentation and regression tests.
- Fixed central tool rewriting so ClamAV configuration is preserved during later setup changes.

## 3.4.0-r7

- added provider spam/quarantine folders as first-class mail sources
- made every normal mail run reserve a bounded share for quarantine review
- added explicit `assistant.sh mail spam-review` and central source setup
- kept obvious spam and ordinary routine mail in provider quarantine
- rescued relevant, appointment, uncertain and unambiguous invoice messages
- treated manual restore from provider spam to INBOX as not-spam feedback
- added source-folder diagnostics, productive-run gating and regression tests

## 3.4.0-r6

- defined the Personal Assistant as the only agent and the mail pipeline as a registered tool/subsystem
- added a machine-readable tool registry and `assistant.sh tools list`
- exposed mail operations through `assistant.sh mail ...`
- added restricted Nextcloud file listing without a local filesystem mount
- routed invoice PDF uploads through ActionPlan, policy, idempotency and audit
- added create-only invoice archive under `Assistent/Rechnungen/YYYY/MM`
- added trusted owner calendar-command mails with sender allowlist and exact subject prefix
- preserved explicit calendar create permission during later Nextcloud discovery
- added central `personal_assistant/tools.toml` configuration and setup command
- added regression tests for tool visibility, invoice ActionPlans, calendar command approval and discovery permissions

## 3.4.0

- introduced Personal Assistant core while retaining the stable mail agent
- added central secrets file and compatibility loading of legacy mail secrets
- added dynamic Resource Registry and machine-readable capability manifest
- added policy engine with hard-denied and approval-required actions
- added ActionPlan/outbox storage, idempotency, approval, execution, and audit
- added direct restricted Nextcloud WebDAV, CardDAV, CalDAV, and VTODO providers
- added Nextcloud discovery and resource persistence
- added incremental SQLite FTS5 knowledge index
- added mail search snapshots for newly processed messages
- added indexing for mail metadata, Nextcloud files, contacts, and calendar events
- added DOCX/XLSX/text extraction and optional local `pdftotext` extraction
- added central setup, resources, search, settings, actions, and diagnostics CLI
- added independent optional knowledge-sync systemd timer
- retained all 3.3.1 mail safety and delivery-uncertain protections

## 3.4.0-r8 - Nextcloud workspace tools

- Treats `Assistent/` as the durable Personal-Assistant workspace.
- Adds registered `nextcloud mkdir`, `write-text`, `upload` and `move` tools.
- Restricts uploads to `personal_assistant/data/workspace_outbox/`.
- Adds `files.mkdir` and `files.move` ActionPlan executors and policy checks.
- Adds an explicit `organize` resource permission for move/rename operations.
- Preserves create-only semantics and WebDAV `Overwrite: F`.
- Keeps delete, overwrite and sharing hard-denied.
- Adds workspace setup, Doctor status, documentation and regression tests.

## 3.4.0-r9

- Nextcloud-Workspace-Idempotenz gegen den realen Remote-Zustand verifiziert.
- Fehlende, lokal bereits abgeschlossene create-only Ziele werden sicher erneut erzeugt.
- Inhaltskonflikte werden ohne Ueberschreiben als Fehler markiert.
- Moves pruefen Quelle und Ziel vor einer Dublettenmeldung.

## 3.4.0-r10

- added evidence-based Personal Assistant monitoring with a 0-100 operational score
- separated core, mail reliability, classification quality, Nextcloud freshness,
  ActionPlan, knowledge-index and runtime component scores
- added explicit confidence, evidence, limitations and recommendations
- added local snapshot history and trend detection in a separate monitoring database
- added optional live Nextcloud latency and systemd unit checks
- exposed monitoring through the central agent tool registry
- added an optional hourly monitoring systemd timer
- kept monitoring read-only except for local snapshot storage

## 3.4.0-r11

- Added shared host ClamAV integration with `clamdscan` and optional `clamscan` fallback.
- Added fail-closed scanning of complete RFC822 mail and every physical attachment.
- Added a second antivirus gate directly before invoice uploads to Nextcloud.
- Added antivirus scanning for controlled Nextcloud workspace uploads and generic upload ActionPlans.
- Added `Agent/Virusverdacht` quarantine folder without automatic deletion.
- Added SHA-256 plus scanner/signature-aware scan cache and local audit database.
- Added agent tools `security antivirus doctor`, `self-test`, and `scan`.
- Added host installation helper and monitoring evidence for antivirus health.

## 3.4.0-r13

- direktes Nextcloud-Aufgabenwerkzeug auf Basis von CalDAV VTODO
- `tasks status`, `tasks list` und create-only `tasks create`
- Fälligkeit, Start, Priorität, Beschreibung und Kategorien
- Live-Prüfung der VTODO-Unterstützung des konfigurierten Kalenders
- ActionPlan, Policy, Audit, deterministische UID und Remote-Dublettenprüfung
- Löschen und Überschreiben bleiben verboten


## 3.4.0-r15 – Kontrolliertes Mail-Verschieben
Der Agent darf nach expliziter Einrichtung einzelne, eindeutig per Mail-ID ausgewaehlte Nachrichten zwischen vorhandenen Ordnern verschieben. Papierkorb, Spam/Junk, Virusverdacht, Loeschen, EXPUNGE und Ordneraenderungen bleiben gesperrt.

## r18 - Performance-Telemetrie ohne Funktionsaenderung

- Privacy-sichere Laufzeitmessung fuer Mail-Agent-Laeufe eingefuehrt.
- Ollama-Servermetriken (`total_duration`, `load_duration`, Prompt-/Eval-Tokens und -Dauer) werden erfasst.
- Phasen fuer Preflight, Mailabruf, Export, Virenscan, Parsing, Klassifikation, Routing, Verschieben und ausgewaehlte Datenbankschreibvorgaenge werden gemessen.
- Externe Prozesse werden ausschliesslich als feste Kategorien ohne Argumente protokolliert.
- Neue Auswertung: `./scripts/mail-agent.sh performance --limit 20`.
- Telemetrie ist fail-open, lokal, auf 20 MB begrenzt und veraendert keine produktive Entscheidung.

- Rechnungssteller werden nur aus expliziten Feldern oder plausiblen Firmenkoepfen uebernommen; Woerter wie `Lieferant` innerhalb eines Firmennamens gelten nicht als Feldbezeichner.
