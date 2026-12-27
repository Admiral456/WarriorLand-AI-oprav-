# Změny – WarriorLand AI Doctor

## 0.3.0 – Live Monitoring (vývojová větev develop)

- Přidán inkrementální monitor `latest.log` pro lokální i SFTP režim.
- Přidána lokální SQLite historie skupin chyb a pozice čtení.
- Monitor pokračuje po restartu diagnostického procesu od uloženého offsetu.
- Přidáno rozpoznání zkrácení logu a změny podpisu souboru.
- Přidány příkazy `monitor` a `events`.
- Přidáno pět testů pro počáteční offset, dělení řádků, slučování opakování a zkrácení logu.
- Přidáno GitHub Actions CI pro Python 3.11, 3.12 a 3.13.
- Všechny funkce zůstávají read-only; nejsou implementovány opravy ani restarty.

## 0.2.0 – Hostify Discovery

- Přidán SFTP-only režim bez spouštění vzdálených shell příkazů.
- Rozšířeno seskupování opakovaných ERROR/WARNING hlášení z `latest.log`.
- Přidán SHA-256 kontrolní součet každého prozkoumaného JAR pluginu.
- Rozšířeno maskování známých typů tokenů a privátních klíčů.
- Přidána validace limitů a vzdálených cest.
- Přidána ochrana před podezřelými názvy souborů při SFTP skenu a zápisu ZIP reportu.
- Zpřesněno upozornění, že zjištěná verze Javy nemusí být Java běžícího Minecraft procesu.
- Rozšířeny automatické testy na SFTP-only průchod, ZIP report a detekci logů.

## 0.1.0 – první Discovery základ

- Čtecí inventarizace JAR pluginů, Skriptů, konfigurací a `latest.log`.
- SSH/SFTP připojení a ZIP report pro ChatGPT Go.
- Základní filtrování běžných citlivých údajů.