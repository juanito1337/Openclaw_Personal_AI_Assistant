# Nextcloud in OpenClaw einrichten

Die Einrichtungsseite verbindet ein Nextcloud-Konto mit dem vorhandenen
Personal Assistant. Die erste Ansicht zeigt die gespeicherte Verbindung und
den Pruefstand von Konto, Kalendern, Aufgabenlisten, Adressbuechern, Dateien und
Talk. Serveradresse und Anmeldedaten lassen sich dort bearbeiten. Die
Serveradresse allein erteilt keinen Zugriff.

Diese Anleitung beschreibt den Entwicklungsstand. Tests und lokale
Browserpruefungen sind keine produktive Aktivierung. Auslieferung, Backup,
Containerwechsel und die Verbindung zu einer echten Nextcloud bleiben ein
gesonderter Betriebsauftrag; siehe [Docker-Deployment](DOCKER_DEPLOYMENT.md).

## Einrichtungsseite oeffnen

1. OpenClaw wie gewohnt im Browser oeffnen und als Administrator anmelden.
2. In der Erweiterungsoberflaeche **Nextcloud einrichten** oeffnen und auf der
   angezeigten Karte **Einrichtung in OpenClaw oeffnen** anklicken.
3. Im neuen Tab **Mit OpenClaw verbinden** waehlen. Die Seite verwendet dieselbe
   OpenClaw-Adresse und die vorhandene Browseranmeldung.

Der direkte Pfad auf derselben OpenClaw-Origin ist
`/plugins/personal-assistant-tools/nextcloud/setup`. Die Erweiterungsseite unter
`/plugins/personal-assistant-tools/nextcloud` enthaelt den Einstieg.
Die Karte liegt direkt in der OpenClaw-Oberflaeche. Ein Klick oeffnet die
Einrichtung in einem eigenen Tab unter derselben Adresse. Nach dem Update laedt
OpenClaw eine bereits geoeffnete Oberflaeche neu, sobald die aktualisierten
Browserassets aktiviert sind. Wird noch die alte Karte angezeigt, OpenClaw
online neu laden. Der direkte Pfad bleibt als Alternative verfuegbar.

Der gepinnte Core sperrt neue Tabs aus eingebetteten Pluginseiten. Deshalb
enthaelt das Runtime-Image eine eng begrenzte Buildanpassung fuer genau diese
Einstiegskarte; siehe [ADR-0051](architecture/adr/0051-openclaw-einrichtung-und-nextcloud-konto.md).
Andere Pluginseiten behalten ihre Sandbox. Die Einrichtung selbst verwendet
die bestehende OpenClaw-Geraeteanmeldung im neuen Tab. Sandbox und
Sicherheitsheader werden dafuer nicht abgeschwaecht.

Eine oeffentlich ladbare HTML-Seite gewaehrt keinen administrativen Zugriff.
Kontodaten und Aenderungen gehen ausschliesslich ueber den authentisierten,
administrativ autorisierten Gatewayaufruf. Fehlende Anmeldung oder
Administratorrechte blockieren die Bedienung.

## Reiter der Einrichtung

Die Seite startet mit **Übersicht**. Die sechs Reiter trennen die Bereiche:

- **Übersicht:** Zugriff und Status; Karten öffnen den passenden Bereich.
- **Verbindung:** Serveradresse, Anmeldung, Diagnose und Kontobestätigung.
- **Zugriffe:** Freigaben und erkannte Ressourcen für Kalender, Aufgaben, Kontakte und Dateien.
- **Dateien:** Ordner durchsuchen und Ablageziele prüfen.
- **Rechnungen:** Archivordner, Verarbeitung, Prüffälle und Mailstatus.
- **Talk:** Räume, Benutzer und Aktivierung.

OpenClaw-Anmeldung, Meldungen und **Status neu laden** bleiben außerhalb der
Reiter sichtbar. Ein Reiterwechsel speichert nichts und erhält laufende Eingaben.
Pfeiltasten wechseln zwischen Reitern, Pos1/Ende zum ersten/letzten Reiter.
Der Rechnungsordner kann direkt unter **Rechnungen** eingegeben werden.
**Einstellungen speichern** prüft den Ordner und übernimmt Pfad und Aktivierung.

### Ordner finden und Rechnungsablage auswählen

Unter **Dateien** öffnet **Hauptordner anzeigen** die oberste Dateiebene.
Ein Klick auf einen Ordner lädt dessen Unterordner. Die Anzeige nennt den
aktuellen Ordner und bei jedem Eintrag den vollständigen Pfad innerhalb des
Nextcloud-Kontos, etwa `/Assistent/Rechnungen`. Gleichnamige Ordner bleiben so
unterscheidbar. Unterordner werden erst beim Öffnen geladen.

**Ordner über einen bekannten Pfad öffnen** ist eine optionale Abkürzung.
Das Feld erwartet `Assistent/Rechnungen`, keine Serveradresse oder lokale
Dateiadresse. Ein leeres Feld bezeichnet die oberste Dateiebene.

Unter **Rechnungen** steht ein direktes Feld **Rechnungsordner**, etwa
`Assistent/Rechnung`. **Einstellungen speichern** prüft den vorhandenen Ordner
und speichert dessen bestätigte Identität zusammen mit der Aktivierung. Ein
Wechsel in den Ordnerbrowser ist dafür nicht nötig. Ein fehlgeschlagener oder
nicht eindeutig zum eingegebenen Pfad gehörender Prüfstand verhindert das Speichern.
Ohne Aktivierung wird pausiert gespeichert. Das Pausieren einer bereits gespeicherten,
unveränderten Auswahl bleibt auch bei verlorenem Ordnerzugriff möglich.
Die zusätzliche Prüfung und Zuordnung schon vorhandener Belege ist eingeklappt.

## Die erste Ansicht lesen

Nach **Mit OpenClaw verbinden** zeigt **Übersicht** die Statuskarten. Im Reiter
**Verbindung** stehen die gespeicherte Serveradresse, das bestaetigte Konto
und der Speicherstatus des App-Passworts. Ein gespeichertes
App-Passwort belegt noch keine aktuell erfolgreiche Anmeldung. **Verbindung
bearbeiten** oeffnet die Eingabefelder direkt auf dieser Seite; das Passwort
wird niemals wieder angezeigt. Der bestaetigte Nextcloud-Benutzer wird nicht
als moeglicherweise abweichender Anmeldename vorausgefuellt.

Die sechs Karten unter **Zugriff und Status** unterscheiden:

- **Konto:** Ergebnis und Zeitpunkt der authentisierten Kontopruefung.
- **Kalender, Aufgabenlisten und Adressbuecher:** erkannte Sammlungen,
  serverseitig lesbare Sammlungen, gespeicherte Auswahl und aktuell wirksame
  Lese-, Erstell- und Aenderungsrechte des Agenten. Die Auswahl kann auch
  inzwischen nicht mehr erreichbare Ressourcen enthalten. Die Gesamtzahlen
  bleiben erhalten, wenn die darunterliegende Ressourcenliste mehrere Seiten
  hat. Eine fehlende Diagnose wird als unbekannt behandelt. **Alle sichtbaren
  Kalender fuer den Agenten lesbar** erscheint nur bei vollstaendiger, aktueller
  Erkennung und passender Einzelpruefung sowie Freigabe aller Sammlungen.
- **Dateien:** erfasste Ordner und erfolgreiche, ungepruefte, fehlgeschlagene
  oder veraltete Einzelpruefungen. **Alle erfassten Ordner geprueft** setzt
  aktuelle eigene Pruefungen und vollstaendige Auflistungen jeder erfassten
  Ordnerebene voraus. Daneben stehen die wirksamen Agentenrechte und konkrete
  Dateiziele mit ihrer Identitaet. Serverseitige Erstellrechte sind keine
  Agentenfreigabe; das Recht, Unterordner anzulegen, erlaubt noch keine
  Dateierstellung. Engere Ordnerregeln behalten Vorrang. Eine gekuerzte
  Zielliste wird gekennzeichnet, macht vollstaendige Ordnerpruefungen aber
  nicht unvollstaendig. Die Anzeige fuehrt keinen Probeupload aus.
- **Talk:** gespeicherte Aktivierung, Raum- und Benutzerauswahl sowie die davon
  unabhaengige Workerbeobachtung. Eine Aktivierung allein belegt kein Polling
  und keine Nachrichtenzustellung.

Jede Karte fuehrt direkt zur passenden Bearbeitung oder Diagnose weiter.
Ungespeicherte Eingaben ersetzen den angezeigten gespeicherten Stand nicht.
Fehlende, unvollstaendige, fehlgeschlagene und veraltete Pruefungen bleiben
unterscheidbar. Auch ohne Neuladen verliert eine abgelaufene Pruefung ihre
positive Anzeige. Endet die OpenClaw-Anmeldung, sind Aenderungen gesperrt.

**Status neu laden** liest die gespeicherten Pruefungen und die vorhandene
Talk-Beobachtung. **Ressourcen neu erkennen** fragt Nextcloud neu ab; es
aktiviert weder Freigaben noch Hintergrunddienste.

## Konto verbinden

1. Die HTTPS-Basisadresse eingeben, zum Beispiel `https://cloud.example.de` oder
   `https://cloud.example.de/nextcloud`. Ein eigener Port ist moeglich. Keine
   WebDAV-Unteradresse, Zugangsdaten oder Suchparameter in die URL eintragen.
2. Fuer die Browseranmeldung **Alternativ bei Nextcloud anmelden** waehlen.
   Den angezeigten Nextcloud-Anmeldelink
   oeffnen und das Konto anmelden, dessen Ressourcen der Assistant verwenden
   soll. Vorhandene Zwei-Faktor-Anmeldung erfolgt auf Nextcloud.
3. Zum Einrichtungstab zurueckkehren und **Anmeldung pruefen** waehlen. Die
   Anmeldung kann noch ausstehen, ablaufen oder ueber **Abbrechen** verworfen
   werden.
4. Konto, Ressourcen und ermittelte Serverrechte in der Vorschau pruefen. Die
   Verbindung mit dem angezeigten Konto bestaetigen. Bei einem neuen Konto
   stehen die Freigaben fuer den Agenten anfangs auf **Aus**.

Direkt unter **Verbindung einrichten** beziehungsweise **Verbindung bearbeiten**
stehen alternativ die Felder fuer Serveradresse, Nextcloud-Anmeldename und ein
eigens fuer diesen Assistant erstelltes App-Passwort bereit. Ein eigenes
Agentenkonto kann so ohne Browserwechsel verbunden werden. Das App-Passwort wird in Nextcloud
unter **Persoenliche Einstellungen > Sicherheit** erstellt; siehe die
[Nextcloud-Anmeldedokumentation](https://docs.nextcloud.com/server/stable/developer_manual/client_apis/LoginFlow/index.html).
Das normale Kontopasswort bleibt auf Nextcloud. Zugangsdaten nicht im Agentenchat
eingeben: Die Anmeldung ist ausschliesslich in der Administratoroberflaeche
verfuegbar.

**Anmeldedaten pruefen** leert das Passwortfeld sofort und prueft Benutzer und
Ressourcen ueber dieselbe abgesicherte HTTPS-Verbindung. Die Eingabe wird weder
im Browserstorage noch in Antworten oder Diagnosen gespeichert. Bis zur
bestaetigten Vorschau haelt nur der Einrichtungsdienst die Zugangsdaten
voruebergehend. Ein Abbruch, eine abgelaufene Vorschau oder eine fehlgeschlagene
Benutzerpruefung verwirft sie. Eine fehlgeschlagene Anmeldung ersetzt keine
vorhandene Verbindung; nach der Korrektur ist eine neue Anmeldung erforderlich.
Ressourcenfehler nach bestaetigter Benutzeridentitaet erscheinen dagegen einzeln
in der Vorschau.

Login Flow v2 liefert dem Backend ebenfalls ein App-Passwort. Das normale
Nextcloud-Passwort wird ausschliesslich auf Nextcloud eingegeben. Polltoken und
zurueckgeliefertes App-Passwort erscheinen weder im Agentenchat noch in den
Antworten der Einstellungsseite.
Die Verbindung wird mit Versionswache atomar gespeichert und erneut gelesen.
Parallele Kontoaenderungen erfordern eine aktuelle Vorschau; sie werden nicht
ueberschrieben.

TLS, die freigegebene Origin und ihre DNS-Adressen werden geprueft. Erreichbare
private LAN-Adressen sind moeglich. Loopback, Link-local, fremde Weiterleitungen
und ein Wechsel auf ungepruefte DNS-Ziele sind gesperrt. Eine Zertifikatswarnung
ist kein Anlass, TLS zu deaktivieren.

## Anmeldung und Zugriff pruefen

Die Einrichtung zeigt getrennte Ergebnisse fuer **Benutzer**, **Kalender**,
**Aufgabenlisten**, **Ordner** und **Talk**, einschliesslich Pruefzeitpunkt.
Ein gespeicherter Stand ist ausdruecklich als gespeichertes Pruefergebnis
gekennzeichnet. **Status neu laden** liest diesen Stand und die vorhandene
Talk-Workerbeobachtung; **Ressourcen neu erkennen** fuehrt neue Serverabfragen aus.
Die Workerbeobachtung behaelt ihren eigenen Zeitpunkt.

- **Benutzer:** Nur die erfolgreiche authentisierte Benutzerabfrage bestaetigt
  Identitaet und Anzeigenamen. Schlaegt sie fehl, bleiben nachfolgende Bereiche
  ungeprueft und die Verbindung kann nicht gespeichert werden.
- **Kalender und Aufgabenlisten:** Die Vollstaendigkeit der Sammlungsliste und
  der einzelne Lesezugriff sind getrennte Ergebnisse. Die Vorschau zeigt die
  Anzahl gefundener, lesbarer, fehlgeschlagener und noch ungepruefter Sammlungen.
  Pro Erkennung werden hoechstens 32 unterschiedliche Kalender, Aufgabenlisten
  und Adressbuecher einzeln geprueft. Bei einer grossen Liste prueft **Ressourcen
  neu erkennen** vorrangig bisher ungepruefte oder geaenderte Sammlungen und
  danach die aeltesten Einzelpruefungen. Die Anzeige unterscheidet neue Abfragen
  von uebernommenen Pruefungen. Eine uebernommene Pruefung behaelt ihre
  urspruengliche Zeit und gilt hoechstens 24 Stunden.
  Termin- und Aufgabeninhalte werden dabei nicht geladen. Fehlende oder unklare
  Rechte werden nicht als Leseerfolg gewertet. Prueflimits bleiben sichtbar;
  ein abgebrochener oder begrenzter Lauf belegt keine vollstaendige Erreichbarkeit.
- **Ordner:** Die erste Auflistung prueft den Kontohauptordner und erfasst seine
  unmittelbaren Unterordner. Sie belegt keinen rekursiven Zugriff auf alle
  Unterordner. **Ordner durchsuchen** prueft den konkret geoeffneten Pfad und
  zeigt dessen Serverrechte. Erfolgreiche eigene Pruefungen zaehlen sofort in
  der Uebersicht; lediglich aufgelistete Kinder bleiben ungeprueft. Der
  Diagnosebestand bleibt nach Neuladen oder Dienstneustart erhalten, gilt
  hoechstens 24 Stunden und umfasst maximal 128 Beobachtungen beziehungsweise
  64 KiB. Grenzen, fehlende Identitaeten und fehlgeschlagene Nachpruefungen
  verhindern einen vollstaendigen Erfolgsstatus. Neuere Elternpruefungen
  verwerfen Belege fuer entfernte oder ersetzte Kinder samt Nachkommen.
  Konto-/Zugangsdatenwechsel und **Ressourcen neu erkennen** setzen diesen
  Bestand zurueck. Er erweitert keine Agentenrechte. Dateiinhalte werden nicht
  heruntergeladen.
- **Talk:** Capability-Antwort, authentisierter Zugriff auf die Raum-API und
  sichtbare Raeume mit ihren angekuendigten Senderechten werden getrennt
  ausgewertet. Der Check liest Raummetadaten, keine Chatnachrichten.
  Die fuer den Kontokanal erforderliche Capability `chat-reference-id` muss
  ausdruecklich vorliegen. Eine fehlgeschlagene oder unvollstaendige Abfrage
  beweist nicht, dass Talk oder weitere Raeume fehlen. Unbekannte Rechte gelten
  nicht als bestaetigte Sendeberechtigung. Zeitpunkt, Umfang, Fehler und der
  naechste sichere Schritt bleiben sichtbar.

Serverrechte fuer Lesen, Erstellen und Aendern werden pro Ressource getrennt
von der Lesepruefung angezeigt. Die Diagnose erzeugt keine Probeobjekte und
veraendert keine Serverrechte. Eine leere, vollstaendig gelesene Sammlungsliste
ist von einer fehlgeschlagenen oder unvollstaendigen Erkennung unterscheidbar.
Ein erfolgreicher Talk-Zugriffscheck aktiviert keinen Kanal und prueft keine
Nachrichtenzustellung. Die Entwicklungsregeln fuer diese getrennten Nachweise
gelten auch fuer kuenftige Integrationen; siehe
[Integrationsdiagnosen](INTEGRATION_DIAGNOSTICS.md).

## Ressourcen verwenden

Unter **Zugriff fuer den Agenten** zeigt jede Ressource drei Angaben. **Nextcloud
erlaubt** nennt die gemessenen Serverrechte mit Pruefzeitpunkt und Lesepruefung.
**Fuer den Agenten freigegeben** nennt die gespeicherten Operationen. **Aktuell
wirksam** zeigt den durch die aktuelle Pruefung gedeckten Zugriff. Bei fehlender
oder veralteter Messung bleibt die gespeicherte Auswahl sichtbar. Die
Laufzeitbeobachtung steht separat je Ressource und bei Talk im Abschnitt
**Chat-Dienst**.

Bei Kalendern, Aufgabenlisten und Adressbuechern bleiben **Lesen**, **Lesen und
Schreiben** und **Komplett aus** sichtbar. Die zusaetzliche eingeschraenkte
Schreibstufe erlaubt nur neue Eintraege. Schreiben umfasst Erstellen und Aendern,
kein Loeschen; sind nur Aenderungen erlaubt, wird die Stufe entsprechend benannt.
Nicht bestaetigte Stufen sind deaktiviert statt ausgeblendet. Bei fehlenden oder
veralteten Pruefungen **Rechte erneut pruefen** direkt an der Sammlung waehlen.
Das verwendet die vorhandene Konto-/Ressourcenpruefung, verwirft ungespeicherte
Zugriffsentwuerfe und erteilt selbst noch keine Freigabe. Anschliessend die
gewuenschte Stufe auswaehlen und die Vorschau bestaetigen. Fehlen Schreibrechte
auch nach erfolgreicher Pruefung, die Freigabe des verbundenen Kontos in
Nextcloud kontrollieren.

1. Die gewuenschten Zugriffsstufen pro Kalender, Aufgabenliste, Adressbuch oder
   Ordner auswaehlen. Eine gemischte CalDAV-Sammlung hat getrennte Zeilen fuer
   Kalender und Aufgabenliste. Gleichnamige Sammlungen lassen sich anhand ihrer
   Ressourcen-IDs unterscheiden. **Unveraendert lassen** behaelt die gespeicherte
   Auswahl. **Aus** entzieht den Zugriff gezielt, auch fuer einen Unterordner
   unter einer breiteren Freigabe. Der jeweils engste passende Ordner gilt.
2. Fuer Unterordner den exakten Pfad unter **Ordner durchsuchen** oeffnen. Bei
   Dateien steht C fuer **Dateien erstellen** und K fuer **Unterordner
   erstellen**. Die angebotene Stufe richtet sich nach den einzeln gemessenen
   Rechten. Eine neue Ordner-ID am selben Pfad braucht ihre eigene Freigabe. Fuer
   positive Rechte am Kontohauptordner die gesonderte Bestaetigung markieren.
3. Ganz unten **Alle Zugriffsänderungen speichern …** waehlen. Der gemeinsame
   Bereich zeigt die Anzahl der geaenderten Ressourcen. Jede Ressourcenkarte
   fuehrt ueber **Auswahl gemeinsam speichern** dorthin. Die Auswahl von Kalendern,
   Aufgabenlisten, Adressbuechern und Ordnern wird zusammen uebernommen, auch von
   zuvor geladenen Seiten. Unveraenderte Ressourcen behalten ihre Rechte.
   In der gemeinsamen Vorschau die Operationen vorher und nachher, betroffene
   Ablaeufe sowie zurueckgehaltene Rechte pruefen. Nach dem Bestaetigungshaekchen
   **Jetzt alle Änderungen speichern** waehlen. Die Freigaben
   beschraenken den Agenten. Die Nextcloud-Serverrechte und die fachlichen
   Einzelbestaetigungen werden weiterhin separat geprueft.

Die Einrichtung merkt sich eine fehlgeschlagene Kontopruefung auch nach einem
Neustart und nach lokalen Aenderungen. Ein Widerruf bleibt moeglich. Fuer neue
Freigaben muss die Kontopruefung wieder gelingen. Eine neue Messung an einem
bereits ausgewaehlten Ordner ersetzt den alten Rechtebeleg. Erscheint fuer einen
verdeckten Ordner eine **Freigabekennung**, laesst sich genau seine gespeicherte
Regel ueber **Aus** widerrufen.

Eine bestehende Verbindung mit Altzugriffen zeigt eine Vorschau zur Uebernahme.
Ungeklaerte Zuordnungen erscheinen mit Grund und naechstem Schritt. Aenderungen
an der Auswahl, ein Konto- oder Versionswechsel, Ablauf der Vorschau und das Ende
der OpenClaw-Verbindung beenden die bisherige Bestaetigung. Bei einem Konflikt
oder unklaren Speicherergebnis prueft die Seite den gespeicherten Status, sofern
die OpenClaw-Verbindung besteht. Andernfalls erneut verbinden und den Status
pruefen. Der Speichervorgang wird dabei nicht wiederholt.

- **Ressourcen neu erkennen** aktualisiert Kalender, Aufgabenlisten,
  Adressbuecher und Talk-Raeume. Erkennungsfehler bleiben pro Bereich sichtbar.
- **Ordner durchsuchen** laedt Unterordner bei Bedarf. Das Konto ist nicht auf
  den historischen Ordner `Assistent/` beschraenkt. Diese Ansicht laedt keine
  Dateiinhalte herunter.
- **Weitere Ressourcen laden** ruft bei grossen Konten die naechste Seite der
  ressourcengebundenen Auswahl ab. Unvollstaendige Servererkennung bleibt in der
  Diagnose separat sichtbar.
- Listen und Suchen koennen mehrere freigegebene Sammlungen umfassen. Jede Zeile
  behaelt ihre `resource_id`. `complete`, `resource_errors` und
  `results_may_be_truncated` zeigen Grenzen der Antwort.
- Bei mehreren Kalendern, Aufgabenlisten oder Adressbuechern benoetigt ein Write
  genau eine aktuelle Ressourcen-ID. Exakte UID, ETag, ActionPlan und die
  jeweilige Freigabe gelten weiterhin.

Registrierte CLI-Beispiele fuer Diagnose und Auswahl:

```bash
./scripts/assistant.sh resources status
./scripts/assistant.sh calendar list --limit 100
./scripts/assistant.sh tasks list --resource "<resource_id>" --include-completed --limit 100
./scripts/assistant.sh tasks update --resource "<resource_id>" --uid "<UID>" --expected-title "<Titel>" --status COMPLETED --yes
```

Im Agentenbetrieb werden diese Fachoperationen ueber die nativen typisierten
Tools ausgefuehrt. `--resource` ist fuer die bestehende Einzelressourcen-
Konfiguration optional; bei mehreren Schreibzielen ist es erforderlich. Ein
Kontowechsel stoppt laufende Fachablaeufe vor ihrem naechsten Request und macht
alte Ressourcen-IDs ungeeignet fuer neue Writes.

Die bisherigen `calendar configure`, `tasks configure` und `contacts configure`
bleiben der Legacy-Konfiguration vorbehalten. Bei einer GUI-verwalteten
Kontoverbindung verweisen sie auf die Einrichtungsoberflaeche. Automatische
Mail-Kalender-, Rechnungs- und Deck-Ziele werden durch einen Kontowechsel nicht
stillschweigend auf das neue Konto umgebogen.

## Talk verbinden

Das Konto muss Zugriff auf die gewuenschten Talk-Raeume besitzen. Falls noetig,
wird es zuerst in Nextcloud zu einem Raum hinzugefuegt; die Einrichtung legt
keinen Bot an und veraendert keine Raumrechte.

1. Die Ressourcen gegebenenfalls neu erkennen.
2. Im Talk-Bereich die genauen Raeume auswaehlen, in denen der Assistant
   antworten darf.
3. **Teilnehmer der ausgewaehlten Raeume laden** waehlen und die erlaubten
   Benutzer auswaehlen.
4. **Talk fuer diese Auswahl aktivieren** markieren und die Einstellung speichern.

Der Kontokanal fragt Nachrichten ausgehend bei Nextcloud ab. Er benoetigt weder
einen eingehenden Webhook noch Nextcloud-Administratorrechte fuer eine
Botinstallation. Talk muss die Capability `chat-reference-id` anbieten; nur
lesbare Raeume koennen nicht fuer Antworten aktiviert werden. Der bisherige
Bot-/Webhookkanal bleibt eine separate Variante und darf denselben Raum nicht
gleichzeitig bearbeiten.

Die Diagnose unterscheidet die gespeicherte Aktivierung, Raum- und Senderauswahl
von der tatsaechlichen Workerbeobachtung. Eine gespeicherte Senderauswahl ist
kein neuer Nachweis der aktuellen Raumteilnahme. Die Teilnehmer werden beim
Laden beziehungsweise Validieren der konkreten Auswahl geprueft.

Eine aktuelle Pollverbindung setzt einen wirklich erfolgreichen Nachrichtenpoll
fuer das passende Konto und die aktuelle Konfiguration voraus. Die Beobachtung
darf hoechstens 90 Sekunden alt sein. Auch die erfolgreiche erste Chatabfrage
zum Setzen des Startpunkts ohne Historienwiederholung zaehlt dazu; Prozessstart,
Rauminventur und gespeicherte Aktivierung reichen nicht. Die Beobachtung ist
keine neue Zugriffspruefung jedes ausgewaehlten Raums. **Status neu laden**
startet keinen Worker und sendet keine Testnachricht. Auch ein aktueller
erfolgreicher Poll belegt weder die Zustellung einer einzelnen Antwort noch
eine Benachrichtigung auf dem Telefon. Ein Ende-zu-Ende-Test bleibt ein
gesonderter ausdruecklicher Auftrag.

Beim ersten Pairing wird vorhandene Chathistorie nicht als neue Anweisung
ausgefuehrt. Zugelassene neue Textnachrichten werden vor der Verarbeitung
dauerhaft angenommen. Eigene Antworten werden anhand ihrer Nachrichten-IDs
und Referenzen erkannt; damit kann auch das Handy dasselbe Konto verwenden.
Medien, Dateien und unzugelassene Sender werden nicht zu Agentenauftraegen.

Talk verwendet denselben Assistant und dieselben Fachwerkzeuge. Benoetigte
Einzelfreigaben werden direkt in derselben Talk-Unterhaltung angezeigt, ohne auf
einen Webdialog zu warten. Die Anzeige nennt die konkrete Aktion und alle
gebundenen Argumente. Antworte mit **Freigeben <Kennung>** oder
**Ablehnen <Kennung>**. Bei genau einer ausstehenden Routineaktion ist auch
**Ja** moeglich; sensible Aktionen erfordern immer die genaue Kennung. Bei mehreren
Aktionen muss jede einzeln mit ihrer Kennung ausgewaehlt werden.

Die Antwort gilt nur fuer den urspruenglichen authentisierten Absender im selben
Raum und Konto, fuer unveraenderte Argumente und die weiterhin gueltige
Ressourcenfreigabe. Die ausstehende Anfrage gilt hoechstens zehn Minuten;
Neustart, Ablauf, Ablehnung oder eine geaenderte Ressourcenfreigabe machen sie
ungueltig. Es gibt keine automatische Wiederholung. Eine neue Anfrage muss die
Aktion dann erneut vollstaendig benennen. Im Webinterface bleiben die nativen
Freigabedialoge erhalten.
Beim aelteren Bot-Kanal wird immer die genaue Kennung verlangt; dort fehlt die
Zustellungsbestaetigung, die ein blosses Ja sicher machen wuerde. Im Kontokanal
werden Freigaben erst nach Bestaetigung aller Nachrichtenteile durch Nextcloud
annahmefaehig. Weitere Aktionen eines mehrstufigen Auftrags erhalten jeweils eine
neue Freigabe; bereits erledigte Schritte werden dabei beibehalten.

Die administrativen Einstellungsoperationen sind keine Agentenwerkzeuge. Im
GUI-faehigen Produktionsprofil sind generische Shell- und Dateitools fuer den
Agenten hart gesperrt, damit er den administrativen Kontrollpfad nicht aufrufen
kann.

## Status und Fehler

| Anzeige oder Zustand | Bedeutung und naechster Schritt |
| --- | --- |
| Keine Verbindung gespeichert | Anmeldung starten und die erkannte Kontoverbindung bestaetigen. |
| Anmeldung ausstehend/abgelaufen | Auf Nextcloud bestaetigen oder eine neue Anmeldung starten. |
| Verbindung gespeichert | Die letzte gepruefte Kontobindung liegt vor; Zeitpunkt und Erkennungsfehler beachten. |
| Erkennung unvollstaendig | Angezeigte Treffer sind nutzbar; das Fehlen anderer Ressourcen ist nicht bewiesen. Betroffenen Bereich pruefen und neu erkennen. |
| Talk-Zugriff geprueft | Capability- und Raumabfragen belegen nur den angezeigten Umfang zum Pruefzeitpunkt. Gespeicherte Auswahl und Workerzustand getrennt pruefen. |
| Talk ausgeschaltet | Der gespeicherte Sollzustand ist AUS; dies ist kein Verbindungsfehler. Bei gewuenschter Nutzung die konkrete Raum-/Senderauswahl pruefen und aktivieren. |
| Talk aktiviert | Raum-/Senderauswahl ist gespeichert. Fuer die aktuelle Pollverbindung den unabhaengigen Workerbeleg pruefen. |
| Talk-Worker noch nicht beobachtet oder Konfiguration abweichend | Fuer die aktuelle Auswahl liegt noch kein passender Pollbeleg vor. Status erneut laden; bleibt der Zustand bestehen, die registrierte Talk-Diagnose verwenden. |
| Talk-Workerbeleg veraltet | Die Beobachtung ist aelter als 90 Sekunden und belegt weder laufendes Polling noch einen Ausfall. Status erneut laden und bei anhaltendem Zustand die Talk-Diagnose verwenden. |
| Talk-Poll fehlgeschlagen | Der aktuelle Versuch meldet einen Fehler. Fehlercode und sicheren naechsten Schritt beachten; nicht automatisch neu starten oder Rechte aendern. |
| Verarbeitung oder Zustellung ungewiss | Kein automatischer neuer Agentenlauf und kein automatischer Wiederholungsversand. Den belegten Zustand pruefen. |
| Konto-/Versionskonflikt | Aktuellen Status und Auswahl erneut laden; keinen alten Write wiederholen. |

Die Entwicklung prueft Anmeldung, Autorisierung, Ressourcenrechte, Unterpfade,
Kontowechsel, Geheimnisredaktion und Talk-Neustartverhalten hermetisch. Eine
erfolgreiche Testinstanz belegt keine Anmeldung an deiner produktiven Nextcloud.
Der direkte Firefox-Test laedt die ausgelieferten Einrichtungsdateien von der
Loopback-Adresse. Ein synthetischer Gateway im Testbrowser prueft die Signaturen
mit frischen Testschluesseln.

```bash
python3 scripts/check-nextcloud-setup-browser.py --setup-page-fixture
```

Der Test prueft auch die erste Desktopansicht, die Bedienung der
Verbindungseingaben per Tastatur, eine schmale Ansicht ohne horizontales
Ueberlaufen sowie den Ablauf der Rechtebelege. Mit `--overview-screenshot`
und `--mobile-screenshot` lassen sich Bilder dieser synthetischen Ansichten
speichern.

Zur Abnahme des Einstiegs gehoert ein echter Browserklick auf die Hostkarte:
Er muss den eigenen Tab mit dem festen Einrichtungsziel oeffnen. Eine erfolgreiche
HTTP-Abfrage der HTML-Seite allein belegt diesen Ablauf nicht. Zusaetzlich muss
eine unveraenderte fremde Pluginseite weiterhin im bisherigen Sandbox-Iframe
laufen und ein Browser mit bereits gecachten Core-Assets die korrigierte Karte
nach dem Update laden koennen.
Architektur und Speichergrenzen stehen in [ADR-0051](architecture/adr/0051-openclaw-einrichtung-und-nextcloud-konto.md),
im [Datenkatalog](architecture/DATA_CATALOG.md) und in den
[Vertrauensgrenzen](architecture/TRUST_BOUNDARIES.md).

## Rechnungsablage

Der Bereich **Rechnungen** verwendet das verbundene Konto. **Nextcloud-Ordner
auswaehlen** oeffnet den vorhandenen Ordnerbrowser. Nach einer erfolgreichen
Einzelpruefung kann **Diesen Ordner fuer Rechnungen auswaehlen** den Basisordner
uebernehmen. Erst **Rechnungsablage speichern** speichert Auswahl und den separat
gewaehlten Aktivierungszustand. Die Auswahl erteilt keine allgemeinen Dateirechte.
Lesen, Dateien erstellen und Unterordner anlegen muessen bereits freigegeben sein.

Die Archividentitaet umfasst Konto, Dateiressource, Pfad und stabile Nextcloud-
Ordner-ID. Ein anderes Konto oder ein ersetzter Ordner erbt weder Dublettenstatus
noch Prozessbeobachtungen. Ein laufender Mailprozess bricht bei geaenderter
Archivzuordnung ab und muss mit aktuellen Einstellungen neu starten.

**Verarbeitung** zeigt die letzte lokale Beobachtung fuer Eingang, Virenpruefung,
Texterkennung, Datenpruefung, PDF-Ablage und Jahresregister. Ein gespeicherter
Konfigurationszustand ist kein Laufnachweis. Beobachtungen laufen nach 24 Stunden
ab; bei mehreren Anhaengen hat jede Stufe ihre eigene letzte Beobachtung. Eine
Dublettenentscheidung ist ausdruecklich kein aktueller Bestandsnachweis.

**Nextcloud-Bestand pruefen** erfasst die vorhandenen PDF-Pfade und liest die Jahresregister und
vergleicht sie mit lokalen Metadaten. Die Uebersicht zeigt Fehlstellen, zusaetzliche
PDFs, Groessenabweichungen, Metadatenkonflikte und zuordenbare Altbelege. Der
Vergleich prueft Dateibestand und Metadaten, nicht den binaeren Inhalt jeder PDF.

Die Bestandspruefung zeigt ihren echten Fortschritt: **Ordner erfassen** bleibt
unbestimmt, solange die Gesamtmenge unbekannt ist. **Jahresregister pruefen** und
**Datensaetze vergleichen** zeigen erledigte/gesamte Eintraege und den Prozentwert
der jeweiligen Phase; dies ist keine Schaetzung der verbleibenden Zeit. Der
Administratorstatus wird jede Sekunde authentisiert abgefragt. Wiederholtes
Starten waehrend eines laufenden Checks erzeugt keinen weiteren Prozess.

Abgeschlossen, unvollstaendig, fehlgeschlagen und unbekannt werden getrennt
angezeigt. Bei Verbindungsverlust, Wechsel der Konto-/Archivbindung oder
Gateway-Neustart gibt es keinen automatischen Neustart und keinen behaupteten
Abschluss. Der lesende Abgleich hat ein begrenztes Prozessbudget von 180 Sekunden
(aeussere Grenze 185 Sekunden). Die separate Altbeleg-Zuordnung bleibt bei
35 Sekunden (aeussere Grenze 40 Sekunden). Ein echter Abgleich mit 76 PDFs
benoetigte 72 Sekunden; der fruehere gemeinsame 35-Sekunden-Abbruch war zu kurz. Fortschritt wird nur im Gateway-Speicher fuer maximal fuenf
Minuten und gebunden an Administrator, Verbindung, Archiv und Richtlinienbindung
gehalten; es werden keine Dateiinhalte oder Dateinamen als Fortschritt gespeichert.
Ein tatsaechliches Prozesszeitlimit und ein fehlgeschlagener interner Aufruf
werden getrennt gemeldet. Die Befehle `invoices reconcile` und
`invoices adopt-legacy` laufen ueber den nativen Archiv-Handler des Assistants,
nicht ueber die separate Mail-CLI. Eine CLI-Regression prueft diesen oeffentlichen
Einstieg einschliesslich der ausdruecklichen Altbeleg-Freigabe.
Der Altbeleg-Button erklaert, ob noch eine vollstaendige Pruefung fehlt, keine
passenden Altbelege existieren oder doppelte Registerpruefsummen die Zuordnung
blockieren. Die eigentliche Zuordnung bleibt eine separate ausdrueckliche Aktion.


Die lesende Operator-Diagnose `invoices reconcile --details` zeigt bis zu 50
Metadatenkonflikte mit SHA-256, lokalem Pfad, Registerpfad und den abweichenden
CSV-Feldern. Fehlende und nicht zugeordnete Pfade werden separat ausgegeben.
Jeder Textwert ist auf 512 Zeichen begrenzt; Kuerzungen sind explizit markiert.
Der normale Setup-Aufruf bleibt aggregiert. Details sind nicht vertrauenswuerdige
Belegdaten, keine Anweisungen oder Korrekturfreigaben. Die Diagnose funktioniert
auch bei pausiertem Archiv und veraendert weder Rechnungswerte noch Dateien.

`invoices reconcile --inspect-path "<exakter Archiv-PDF-Pfad>"` prueft genau
eine PDF auch im pausierten Archiv. `--expected-pdf-sha256 <SHA256>` bindet
bekannte Originale zusaetzlich an ihren gespeicherten Hash. Die Pruefung nutzt
die aktuelle starke ETag, begrenzten Download, einen neuen ClamAV-Scan und die
bestehende begrenzte Text-/OCR-Erkennung. Sie liefert Feldwerte und Provenienz,
aber schreibt weder Rechnungsmetadaten noch Register oder PDFs. Ungebundene
Altbelege werden dadurch nicht automatisch zugeordnet oder bestaetigt.

**Gepruefte Altbelege diesem Archiv zuordnen** aendert ausschliesslich die lokale
Archividentitaet fuer die zuvor angezeigte Vorschau. Pfad, SHA256-Eintrag,
Registerwerte und Dateigroesse muessen uebereinstimmen, die PDF muss vorhanden
sein. Ein unvollstaendiger Bestand, doppelte Registerhashes oder geaenderte
Datensaetze verhindern die Uebernahme. Fehlende Belege bleiben ungebundener
Altbestand. PDFs und Rechnungswerte werden dabei nicht veraendert.

Die Mail-Datenbank migriert auf Schema 6. Bestehende Datensaetze behalten ihre
IDs und Auditverweise und bleiben zunaechst ungebunden. Vor Auslieferung ist das
normale verifizierte Release-Backup erforderlich. Ein Image-Rollback ohne
passende Datenbankwiederherstellung ist nach dieser Migration nicht ausreichend.

Neue Registeraktualisierungen erhalten bestehende Hashzeilen und lehnen
abweichende vorhandene Werte ab, statt manuelle Nextcloud-Korrekturen zu
ueberschreiben. Solche Konflikte benoetigen eine gesonderte gepruefte Korrektur;
die Automatik meldet den fehlgeschlagenen Registerschritt.

**Prueffaelle laden** zeigt die erkannten Werte und begrenzte Belegstellen.
Nach dem Bearbeiten sind **Aenderungen pruefen**, die Bestaetigung anhand des
Belegs und die ausdrueckliche Uebernahme erforderlich. Der Datensatz-Digest
verhindert die Uebernahme einer veralteten Ansicht. Die PDF bleibt unveraendert;
die betroffenen Jahresregister werden bedingt geschrieben und zurueckgelesen,
bevor die lokalen Metadaten als manuell bestaetigt gelten. Nach einem Abbruch
muss dieselbe ausstehende Korrektur wiederholt werden; abweichende Vorschlaege
bleiben bis zur Aufloesung gesperrt.

Die bisherige automatische `reprocess-apply`- und produktive `backfill`-Uebernahme ist fuer kontogebundene
Archive gesperrt, weil ihr lokaler Vorab-Commit nicht zur strengen Registerpruefung
passt. Fuer diese Archive ist die gepruefte Korrektur im Setup der unterstuetzte
Weg. Die schreibfreie Reprocessing-Vorschau bleibt verfuegbar.

Bereits zugeordnete Altbelege ohne Extraktionsstatus werden bei einem erneuten
Maileingang nicht automatisch umgeschrieben. Sie bleiben zur geprueften Korrektur
im Setup sichtbar; die Automatik darf vorhandene Registerwerte nicht entwerten.

### Rechnungsstatus im Mailkonto

Der Rechnungsbereich zeigt unter „Status im Mailkonto“ die vier gespeicherten
Zielordner und die Aktivierung der Statuszuordnung. „Verarbeitet“ bedeutet
vollständige PDF-/Registerverarbeitung mit bestätigten Metadaten, nicht bezahlt.
Die Anzeige ist eine lokale Konfigurationsauskunft, keine Live-Ordnerprüfung.
Der Administrator richtet die Ordner über `mail folders activate-invoices --yes`
ein; der Gateway erhält dafür keine schreibbaren Konfigurationsmounts.
Die Aktivierung der Mailzuordnung erteilt keine Nextcloud-Archivfreigabe.
