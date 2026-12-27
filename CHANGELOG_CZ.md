# Změny – WarriorLand AI Doctor

## 0.2.0 – Hostify Discovery

- Přidán SFTP-only režim bez spouštění vzdálených shell příkazů.
- Rozšířeno seskupování opakovaných ERROR/WARNING hlášení z \`latest.log\`.
- Přidán SHA-256 kontrolní součet každého prozkoumaného JAR pluginu.
- Rozšířeno maskování známých typů tokenů a privátních klíčů.
- Přidána validace limitů a vzdálených cest.
- Přidána ochrana před podezřelými názvy souborů při SFTP skenu a zápisu ZIP reportu.
- Zpřesněno upozornění, že zjištěná verze Javy nemusí být Java běžícího Minecraft procesu.
- Rozšířeny automatické testy na SFTP-only průchod, ZIP report a detekci logů.

## 0.1.0 – první Discovery základ

- Čtecí inventarizace JAR pluginů, Skriptů, konfigurací a \`latest.log\`.
- SSH/SFTP připojení a ZIP report pro ChatGPT Go.
- Základní filtrování běžných citlivých údajů.
