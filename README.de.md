<!--
Schlüsselwörter: Luxtronik, Luxtronik 2.0, Wärmepumpe, Waermepumpe, Heat Pump,
Home Assistant, HACS, HACS Integration, Smart Home,
Alpha Innotec, Novelan, Buderus, Nibe, Roth, Elco, Wolf,
SG-Ready, Solar Boost, Energiemanagement, Solarüberschuss,
Modbus, Port 8889, Binärprotokoll,
Temperatursensor, Heizungssteuerung, Warmwasser, Brauchwasser,
Fußbodenheizung, Fussbodenheizung, Mehrschichtspeicher, Durchlauferhitzer,
Netzeinspeisung, Photovoltaik, PV Überschuss, evcc,
Nacht-Heizungspause, Badebooster, Bath Boost, heisses Bad, Warmwasser-Boost,
Warmwasser auf Knopfdruck, on-demand hot water,
Parameter-Sicherung, Parameter-Backup
-->

<p align="center">
  <img src="custom_components/luxtronik2_hass/brand/icon@2x.png" alt="Luxtronik 2.0 Logo" width="128">
</p>

# Luxtronik 2.0 — Home Assistant Integration

**Home Assistant ist der primäre, aktiv gepflegte Weg, dieses Projekt zu nutzen.** Dieses Repository enthält eine HACS-Custom-Integration, die direkt mit Luxtronik‑2.0‑Wärmepumpensteuerungen kommuniziert und sie als Home‑Assistant‑Entities bereitstellt. Ein separater Modbus‑TCP‑Proxy existiert nur noch als nicht gepflegter Legacy‑Nebenschauplatz für Nutzer, die explizit rohen Modbus‑Zugriff benötigen.

[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.1%2B-41BDF5.svg)](https://www.home-assistant.io/)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Wenn du eine Luxtronik‑2.0‑Wärmepumpe von **Alpha Innotec, Novelan, Buderus, Nibe, Roth, Elco oder Wolf** besitzt, installiere die HACS‑Integration weiter unten — das ist der unterstützte Weg.

[English version → README.md](README.md)

---

## Drei Pfade

Dieses Projekt unterstützt drei Integrationspfade mit klar unterschiedlichem Reifegrad. Wähle den Pfad, der zu deinem Setup passt.

### Pfad 1: HACS Home Assistant Integration — ✅ Unterstützt

**Das ist der primäre Anwendungsfall und der einzige aktiv gepflegte Pfad.**

- Installation als HACS *Custom Repository* mit `https://github.com/notDIRK/luxtronik2-hass`
- Config‑Flow‑Oberfläche — nur die IP‑Adresse der Wärmepumpe eintragen, kein YAML
- **31+ Entities** verfügbar: Temperaturen, Betriebsmodi, Leistung, Status, Sollwerte, SG‑Ready, Wärmemengenzähler
- Funktioniert mit Home Assistant **2024.1+** (getestet auf 2026.4.x)
- Python 3.12+ Laufzeit (entspricht HA Core)
- Spricht direkt mit der Wärmepumpe über die `luxtronik`-Bibliothek — keine zusätzlichen Dienste, keine Modbus‑Schicht

**Installation:**

1. In Home Assistant → HACS → Integrationen → ⋮ Menü → *Benutzerdefinierte Repositories*
2. `https://github.com/notDIRK/luxtronik2-hass` mit Kategorie **Integration** hinzufügen
3. **Luxtronik 2.0 (Home Assistant)** installieren
4. Home Assistant neu starten
5. Einstellungen → Geräte & Dienste → *Integration hinzufügen* → nach **Luxtronik 2.0** suchen
6. IP‑Adresse deiner Wärmepumpensteuerung eingeben

### Pfad 2: Legacy Modbus TCP Proxy — ⚠️ Experimentell

**Nicht gepflegter Legacy‑Nebenschauplatz.** Dieser existierte als eigenständiger Proxy vor der HACS‑Integration. Er wird nicht mehr aktiv gepflegt und lebt in einem separaten **archivierten** Repository.

Nutze diesen Pfad **nur**, wenn du explizit rohen Modbus‑TCP‑Zugriff brauchst — zum Beispiel für die Integration mit `evcc` oder einem anderen Modbus‑only‑Tool, das Home Assistant nicht ansprechen kann.

- Repository: [notDIRK/luxtronik2-modbus-proxy](https://github.com/notDIRK/luxtronik2-modbus-proxy) (archiviert, schreibgeschützt)
- Status: ⚠️ Experimentell — keine Bugfixes, keine neuen Features, kein Support
- Technologie: Python‑Proxy, der das Luxtronik‑Binärprotokoll (Port 8889) nach Modbus TCP (Port 502) übersetzt

Falls du den Proxy aktuell **zusammen mit** der HACS‑Integration betreibst, solltest du vollständig auf Pfad 1 migrieren — die Integration deckt alle Entities ab, die der Proxy bereitgestellt hat, und vermeidet den Single‑Connection‑Engpass.

### Pfad 3: Home Assistant Add‑on — 📋 Geplant für v1.3

Ein vollwertiges Home‑Assistant‑Add‑on (für HA OS und Supervised‑Installationen) ist **für v1.3 geplant**. Es wird die Integration als Supervisor‑Add‑on paketieren, sodass HA‑OS‑Nutzer es ohne HACS installieren können.

Dieser Pfad ist **noch nicht verfügbar**. Den Fortschritt kannst du in den Repository‑Meilensteinen verfolgen.

---

## Funktionen (Pfad 1 — HACS‑Integration)

- **Lese‑Sensoren**: Vor‑/Rücklauftemperatur, Außentemperatur, Warmwassertemperatur, Betriebsstunden, Wärmemengenzähler (Heizung, Warmwasser, Gesamt in kWh), Heizleistung (thermisch), Fehlerzustände, SG‑Ready‑Status
- **Steuer‑Entities**: Heizmodus, Warmwassermodus, SG‑Ready‑Modus, Temperatur‑Sollwerte
- **[Badebooster (Bath Boost)](#badebooster-bath-boost)**: Warmwasser auf Knopfdruck mit Fortschrittsanzeige — [Details unten](#badebooster-bath-boost)
- **[Smart Energy](#smart-energy)**: Solar Boost + Nacht-Heizungspause — [Details unten](#smart-energy)
- **Schreibratenbegrenzung** zum Schutz der Steuerung vor Befehlsfluten
- **Single‑Connection‑sicher**: respektiert die One‑TCP‑Connection‑Beschränkung von Luxtronik 2.0 über Connect‑per‑Call + asyncio‑Lock
- **Englische und deutsche Übersetzungen** eingebaut
- **[Diagnosedaten-Download](#diagnosedaten-bitte-an-issues-anhängen)**: JSON-Abzug aller Rohwerte der Steuerung per Klick — für Fehlermeldungen und Wünsche nach neuen Sensoren
- **Stabile Entity‑IDs**: Entities verwenden das Gerätenamen‑Präfix `luxtronik_2_0_*` — sie ändern sich nicht, wenn die Integration umbenannt wird

### Dashboard-Vorschau

![Dashboard-Beispiel mit allen Luxtronik 2.0 Entities](docs/images/dashboard-demo.png)

### Dashboard einrichten

Ein fertiges Dashboard-YAML ist in diesem Repository enthalten. So richtest du es ein:

1. In Home Assistant: **Einstellungen → Dashboards → Dashboard hinzufügen**
2. Name vergeben (z.B. "Waermepumpe") und Icon wählen (`mdi:heat-pump`)
3. Neues Dashboard öffnen → **⋮** (oben rechts) → **Dashboard bearbeiten** → **⋮** → **Roher Konfigurationseditor**
4. Den gesamten Inhalt durch das YAML aus [`docs/examples/dashboard-waermepumpe.yaml`](docs/examples/dashboard-waermepumpe.yaml) ersetzen
5. In Zeile 11 `your-heatpump-ip` durch die tatsächliche IP-Adresse deiner Wärmepumpe ersetzen
6. **Speichern** klicken, dann **Fertig**

Das Dashboard zeigt Betriebsstatus, Temperaturen, Pumpenzustaende, Betriebsstunden, Sollwerte, Smart Energy Steuerung und einen 24-Stunden-Netz-Verlaufsgraphen — alles mit den stabilen `luxtronik_2_0_*` Entity-IDs.

**Zwei Dashboard-Sprachen verfuegbar:**

| Sprache | Datei | Beschreibung |
|---------|-------|-------------|
| **Deutsch** | [dashboard-waermepumpe.yaml](docs/examples/dashboard-waermepumpe.yaml) | Alle Beschriftungen auf Deutsch |
| **English** | [dashboard-heatpump-en.yaml](docs/examples/dashboard-heatpump-en.yaml) | All labels and descriptions in English |
| **Badebooster** | [dashboard-bath-boost.yaml](docs/examples/dashboard-bath-boost.yaml) | Einzelne Kachel mit Fortschrittsanzeige (zu jedem Dashboard hinzufuegbar) |

Waehle das Dashboard passend zu deiner Home Assistant Spracheinstellung.

---

## Badebooster (Bath Boost)

**Ein Knopf fuer ein heisses Bad.** Druecke den Badebooster-Button und die Waermepumpe heizt sofort den Warmwasserspeicher auf eine hoehere Zieltemperatur auf. Sobald die Temperatur erreicht ist, wird alles automatisch auf Normal zurueckgestellt.

**Schnellstart:**
1. Finde den **Badebooster**-Button auf der Geraeteseite (Geraete & Dienste > Luxtronik 2.0 > Geraet)
2. Druecke ihn — fertig. Die Waermepumpe heizt sofort auf.
3. Verfolge den Fortschritt im **Badebooster Status**-Sensor

**So funktioniert es:**

| Schritt | Was passiert |
|---------|-------------|
| Button gedrueckt | Warmwassermodus wechselt auf „Party" (erzwingt sofortiges Aufheizen), Solltemperatur wird auf Zielwert angehoben |
| Aufheizen laeuft | Status-Sensor zeigt „Aktiv" mit aktueller Temperatur, Fortschritt in % und geschaetzter Restzeit |
| Ziel erreicht | Modus wechselt automatisch zurueck auf „Automatik", Solltemperatur wird auf Normal zurueckgestellt |

**Standardtemperaturen:**

| Einstellung | Standard | Bereich | Wo aendern |
|-------------|----------|---------|------------|
| Zieltemperatur | 65,0 °C | 40–70 °C | Einstellungen > Luxtronik 2.0 > Konfigurieren > Badebooster |
| Normaltemperatur | 55,5 °C | 30–65 °C | Einstellungen > Luxtronik 2.0 > Konfigurieren > Badebooster |

**Erzeugte Entities:**

| Entity | Typ | Beschreibung |
|--------|-----|-------------|
| `button.luxtronik_2_0_badebooster` | Button | Druecken zum Starten |
| `sensor.luxtronik_2_0_badebooster_status` | Sensor | Zeigt „Aktiv" oder „Bereit" mit Fortschritts-Attributen |

Der Status-Sensor liefert waehrend des Boosts diese Attribute: `current_temperature`, `target_temperature`, `progress_percent`, `estimated_remaining_minutes`, `activated_at`.

**Dashboard-Kachel:** Eine fertige Dashboard-Kachel liegt unter [`docs/examples/dashboard-bath-boost.yaml`](docs/examples/dashboard-bath-boost.yaml). Siehe [Dashboard einrichten](#dashboard-einrichten) fuer das Hinzufuegen von Kacheln.

> **Hinweis:** Der Badebooster hat Vorrang vor Solar Boost. Wenn Solar Boost aktiv ist und du den Badebooster drueckst, gewinnt deine manuelle Anfrage.

---

## Smart Energy

Zwei optionale Automatisierungsfunktionen fuer Waermepumpen mit **Mehrschichtspeicher und Warmwasser-Durchlauferhitzer**. Beide koennen unabhaengig aktiviert werden ueber **Einstellungen → Geraete & Dienste → Luxtronik 2.0 → Konfigurieren**.

### Solar Boost

Erhoeht automatisch die Warmwasser-Solltemperatur wenn die Solaranlage ueberschuessigen Strom ins Netz einspeist — kostenlose Solarenergie wird im Speicher gespeichert statt sie zu verkaufen.

- **Ausloeser:** Netzeinspeisung uebersteigt konfigurierbaren Schwellwert (Standard: 1500 W)
- **Aktion:** Warmwasser-Soll wird von Normal (Standard: 55,5 °C) auf Boost-Temperatur angehoben (Standard: 65,0 °C)
- **Mindestlaufzeit:** Einmal aktiviert, bleibt der Boost fuer eine konfigurierbare Dauer aktiv (Standard: 30 Min.) um schnelles Ein/Aus bei Wolkendurchzug zu vermeiden
- **Netz-Sensor Konvention:** Positive Werte = Netzbezug (Verbrauch), negative Werte = Einspeisung (Verkauf). Beispiel: `sensor.grid_total = -2000` bedeutet 2000 W Einspeisung
- **Spike-Schutz:** Eine 60-Sekunden-Entprellung verhindert Fehlausloesungen durch kurze Netz-Spitzen (z.B. wenn der Kompressor stoppt und kurzzeitig Einspeisung entsteht)

#### Warmwasser-Hysterese

Ihr Luxtronik-Regler hat eine **WW-Hysterese**-Einstellung (typisch 5 K), die bestimmt, wann die Warmwasseraufheizung tatsaechlich startet. Der Regler beginnt erst mit dem Aufheizen, wenn die Speichertemperatur um den Hysteresewert unter die Solltemperatur sinkt.

**Beispiel:** Bei einer Solltemperatur von 55,5 °C und 5 K Hysterese startet der Regler die Aufheizung erst bei **50,5 °C** (55,5 - 5,0 = 50,5).

Das ist fuer Solar Boost wichtig, weil:
- Solar Boost erhoeht die Solltemperatur (z.B. auf 65 °C), aber die Waermepumpe startet erst bei 60 °C (bei 5 K Hysterese)
- Wenn der Speicher bereits 58 °C hat, wird die Solltemperatur erhoeht, aber keine Aufheizung gestartet — der Solarueberschuss wird weiter ins Netz eingespeist
- **Waehle eine Boost-Temperatur, die die Waermepumpe tatsaechlich erreicht.** Pruefe, welche Warmwassertemperatur deine Waermepumpe in der Praxis hoechstens erreicht (z. B. etwa 60,5 °C). Liegt die Boost-Temperatur darueber, liegt der Speicher fast immer unter „Soll − Hysterese", und der Verdichter startet immer wieder fuer kurze Laeufe. Beispiel: Boost 65 °C mit 5 K Hysterese startet bei jedem Unterschreiten von 60 °C neu. Eine Boost-Temperatur auf oder knapp unter dem erreichbaren Maximum vermeidet das.

**Automatisch:** Die Integration liest den WW-Hysteresewert direkt aus dem Regler (Parameter 74, `ID_Einst_BWS_Hyst_akt`) — keine manuelle Konfiguration noetig. Der Sensor `sensor.luxtronik_2_0_luxtronik_ww_hysteresis` wird bei jedem Abfragezyklus aktualisiert (Standard: 30s). Das Dashboard berechnet und zeigt die effektive Starttemperatur automatisch an.

**Dashboard-Visualisierung:**

| Symbol | Bedeutung |
|--------|-----------|
| 🔌 **Netzbezug: 1078 W** | Strom aus dem Netz (positiver Wert) |
| ☀️ **Einspeisung: 2000 W** | Strom ins Netz (negativer Wert) |
| 🟢 Boost-Bedingung erfuellt | Einspeisung > Schwellwert |
| 🟡 Unter Schwellwert | Einspeisung vorhanden aber unter Schwellwert |
| 🔴 Kein Solarueberschuss | Netzbezug |

### Nacht-Heizungspause

Schaltet die Fussbodenheizung nachts automatisch ab, damit der Heizkreis den Speicher nicht ueber Nacht abkuehlt. So bleibt genuegend Warmwasser fuer den Morgen erhalten — entscheidend bei Systemen wo Fussbodenheizung und Warmwasser denselben Speicher teilen.

- **Standard-Zeitfenster:** 18:00 – 09:00 (konfigurierbar)
- **Aktion:** Heizmodus wird waehrend des Zeitfensters auf „Aus" gesetzt, ausserhalb auf „Automatik" zurueckgestellt
- **Warum:** Bei einem Mehrschichtspeicher mit Warmwasser-Durchlauferhitzer kann die Fussbodenheizung den Speicher ueber Nacht entleeren — morgens steht dann kein Warmwasser mehr zur Verfuegung

### Konfiguration

Alle Funktionen werden im Options-Flow der Integration konfiguriert:

1. **Einstellungen → Geraete & Dienste → Luxtronik 2.0 → Konfigurieren**
2. **Solar Boost**, **Nacht-Heizungspause** oder **Badebooster** aus dem Menue waehlen
3. Funktion aktivieren und Schwellwerte/Temperaturen/Zeiten anpassen
4. Das Dashboard zeigt Toggle-Schalter, Netz-Status und einen 24-Stunden-Verlaufsgraphen

Smart-Energy-Schalter koennen auch zur Laufzeit ueber die Switch-Entities umgeschaltet werden (`switch.luxtronik_2_0_solar_boost`, `switch.luxtronik_2_0_nacht_heizungspause`).

**Laufzeit-Status-Attribute:** Die Schalter zeigen Live-Statusinformationen als State-Attribute:

| Schalter | Attribut | Beispiel | Beschreibung |
|----------|----------|----------|-------------|
| Solar Boost | `boost_active` | `true` | Ob der Boost gerade die Solltemperatur anhebt |
| Solar Boost | `boost_activated_at` | `2026-04-13T09:19:06` | Wann das System den Boost zuletzt aktiviert hat |
| Solar Boost | `boost_running_since` | `2h 15min` | Wie lange der aktuelle Boost laeuft |
| Nacht-Pause | `pause_active` | `true` | Ob die Fussbodenheizung gerade pausiert |
| Nacht-Pause | `pause_window` | `18:00 – 09:00` | Das konfigurierte Pausen-Zeitfenster |

### Verhalten bei Neustart

Solar Boost, Nacht-Heizungspause und Badebooster aendern Einstellungen **am Waermepumpen-Regler**. Diese Einstellungen bleiben am Regler stehen, auch wenn Home Assistant nicht laeuft. Seit v1.2.7 sorgt die Integration dafuer, dass bei Neustart, Stopp oder Absturz von Home Assistant nichts haengen bleibt:

| Situation | Was die Integration tut |
|-----------|-------------------------|
| **Home Assistant faehrt herunter oder startet neu** | Vor dem Stopp wird das Warmwasser-Soll auf die Normaltemperatur zurueckgesetzt, der Heizmodus wieder auf „Automatik" gestellt und ein laufender Badebooster beendet. |
| **Start: Warmwasser-Soll steht noch auf der Solar-Boost-Temperatur** (z. B. nach einem Absturz) | Der Boost wird uebernommen und sofort geprueft: genug Ueberschuss → er laeuft weiter; kein Ueberschuss → die Normaltemperatur wird wiederhergestellt. Ist der Netz-Sensor noch nicht verfuegbar, passiert das, sobald er seinen ersten Wert meldet. |
| **Start: Heizmodus „Aus" und Nacht-Heizungspause aktiviert** | Wird als laufende Pause behandelt: Innerhalb des Nachtfensters laeuft sie weiter, ausserhalb geht die Heizung zurueck auf „Automatik". |
| **Start: Party-Modus mit der Badebooster-Zieltemperatur** | Normalmodus und Normaltemperatur werden wiederhergestellt. Der Boost laeuft nicht weiter. Wenn du noch Warmwasser brauchst, druecke den Knopf erneut. |

**Eigene Einstellungen bleiben unangetastet.** Beim Start uebernimmt die Integration nur Werte, die sie selbst schreibt, und nur, solange die Funktion aktiviert ist. Sie aendert zum Beispiel nicht: Heizung „Aus" im Sommer bei deaktivierter Nacht-Heizungspause, ein von Hand gesetztes Soll, das von der Boost-Temperatur abweicht, oder Party-Modus mit einem anderen Soll als dem Badebooster-Ziel.

> **Vor v1.2.7:** Wurde Home Assistant waehrend eines aktiven Solar Boost neu gestartet, blieb das Soll auf der Boost-Temperatur (z. B. 65 °C), bis der naechste Boost-Zyklus endete. Die Waermepumpe heizte dann weiter Warmwasser mit Netzstrom, auch nachts. Blieb der Heizmodus „Aus" aus der Nachtpause stehen, blieb die Fussbodenheizung aus. Falls du betroffen warst, pruefe nach dem Update einmal Warmwasser-Soll und Heizmodus.

---

## Waermemengenzaehler

Die Integration liest die Luxtronik-Waermemengenzaehler direkt aus der Steuerung. Diese Sensoren sind standardmaessig aktiviert und zeigen die gesamte thermische Energie seit Inbetriebnahme.

| Sensor | Luxtronik Index | Beschreibung |
|--------|----------------|-------------|
| `sensor.luxtronik_2_0_luxtronik_heat_quantity_heating` | calc 151 (ID_WEB_WMZ_Heizung) | Thermische Energie fuer Raumheizung (kWh) |
| `sensor.luxtronik_2_0_luxtronik_heat_quantity_hot_water` | calc 152 (ID_WEB_WMZ_Brauchwasser) | Thermische Energie fuer Warmwasser (kWh) |
| `sensor.luxtronik_2_0_luxtronik_heat_quantity_total` | calc 154 (ID_WEB_WMZ_Seit) | Gesamte thermische Energie seit Inbetriebnahme (kWh) |

Diese Werte verwenden die `ENERGY`-Geraeteklasse mit `TOTAL_INCREASING`-Statusklasse und sind damit kompatibel mit dem HA Energie-Dashboard fuer Langzeitauswertungen.

Das Dashboard enthaelt eine eigene Kachel mit allen drei Zaehlern.

## Voraussetzungen

- Home Assistant **2024.1** oder neuer
- Eine im LAN erreichbare Luxtronik‑2.0‑Wärmepumpensteuerung
- Die IP‑Adresse der Wärmepumpe

## Kompatible Wärmepumpen

Alle Wärmepumpen mit Luxtronik‑2.0‑Steuerung, unter anderem Modelle von:

- Alpha Innotec
- Novelan
- Buderus (ausgewählte Modelle)
- Nibe (ausgewählte Modelle)
- Roth
- Elco
- Wolf

Wenn dein Gerät älter als Luxtronik 2.1 ist und keinen Firmware‑Upgrade‑Pfad hat, ist diese Integration für dich.

### Warmwasser-Sollwert und Firmware

Je nach Firmware der Steuerung steht der Warmwasser-Sollwert in Parameter 2
(`ID_Einst_BWS_akt`, z. B. ältere Alpha-Innotec-Firmware) oder in Parameter 105
(`ID_Soll_BWS_akt`, z. B. Novelan V3.92.x). Ab v1.2.10 erkennt die Integration das
automatisch: Sie vergleicht beide mit dem Sollwert, den die Steuerung als aktiv meldet
(Calculation 18). Die Entität *Warmwasser-Solltemperatur*, Solar Boost und Badebooster
nutzen alle den erkannten Parameter. Lassen die Werte der Steuerung keine eindeutige
Entscheidung zu, **schreibt die Integration den Sollwert nicht** und meldet eine Warnung
im Log. Dann bitte ein Issue mit [Diagnosedatei](#diagnosedaten-bitte-an-issues-anhängen) öffnen.

## Migration von v1.1

Falls du zuvor die alte `luxtronik2_modbus_proxy`‑HACS‑Integration (v1.1) verwendet hast, siehe **[MIGRATION.md](MIGRATION.md)** für die schrittweise Anleitung. Deine sichtbaren Entity‑IDs bleiben beim Upgrade stabil, weil sie vom Gerätenamen‑Slug abgeleitet werden, nicht vom Integrations‑Domain.

## Support

- Probleme: [GitHub Issues](https://github.com/notDIRK/luxtronik2-hass/issues)
- Diskussionen: [GitHub Discussions](https://github.com/notDIRK/luxtronik2-hass/discussions)

### Diagnosedaten (bitte an Issues anhängen)

Ab v1.2.9 unterstützt die Integration die eingebaute Diagnose-Funktion von Home Assistant:
**Einstellungen → Geräte & Dienste → Luxtronik 2.0 → ⋮ → Diagnosedaten herunterladen.**

Die JSON-Datei enthält:

- alle Rohwerte (Parameter und Calculations) der letzten Abfrage — auch Indizes,
  die die `luxtronik`-Bibliothek nicht benennt (Abschnitt `unknown_calculations`)
- jede Entität der Integration mit angezeigtem Zustand **und** dem Rohwert der
  Steuerung dahinter (`source`, `lux_index`, `raw`) — so lässt sich „die Kachel
  zeigt einen falschen Wert" bis zum genauen Feld der Steuerung zurückverfolgen
- Firmware-Version der Steuerung und Status der letzten Abfrage

**Automatisch geschwärzt:** der eingetragene Host, die Netzwerkeinstellungen der
Steuerung (IP-Adresse, Subnetzmaske, Broadcast, Gateway, Server-Adresse der
Fernwartung), Webserver- und Timer-Passwort sowie die Seriennummer — als Rohwert
und als Entitäts-Zustand. Felder, die die Bibliothek nicht benennen kann, werden
ebenfalls geschwärzt, wenn ihr Wert wie eine private IP-Adresse aussieht. Bitte **v1.2.9 oder neuer** verwenden: v1.2.8 hat diese
Felder noch nicht geschwärzt. Die Datei entsteht nur auf deinen Klick und wird nur geteilt,
wenn du sie selbst an dein GitHub-Issue anhängst.

Bei fehlenden Sensoren (z. B. elektrische Leistungsaufnahme): Datei **bei laufendem
Verdichter** herunterladen und den Wert notieren, den das Display der Steuerung in
dem Moment anzeigt — so lässt sich der Rohwert eindeutig zuordnen.

## Unterstütze das Projekt ⭐

Wenn dir diese Integration nützt, **[gib dem Repository einen Stern](https://github.com/notDIRK/luxtronik2-hass)** — das ist das klarste Signal, dass sie genutzt wird, und hilft, den Pflegeaufwand zu rechtfertigen. Optional kannst du die eingebaute, opt‑in und vollständig anonyme [Analytics](https://www.home-assistant.io/integrations/analytics/) von Home Assistant aktivieren (**Einstellungen → System → Allgemein**), um das Home‑Assistant‑Projekt allgemein zu unterstützen.

## Lizenz

[MIT](LICENSE) — passend zum Ökosystem der `luxtronik`‑Bibliothek.

## Danksagung

- [`luxtronik`](https://github.com/Bouni/python-luxtronik)‑Bibliothek von Bouni — der Binärprotokoll‑Client, auf dem diese Integration aufbaut
- Die Home‑Assistant‑Community
