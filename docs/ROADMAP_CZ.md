# Vývojový plán WarriorLand AI Doctor

## Aktuální stav: 0.3.0 – Live Monitoring

- Read-only Hostify Discovery přes lokální soubory nebo SFTP.
- Inventarizace JAR pluginů, Skriptů, konfigurací a logů.
- Inkrementální sledování \`latest.log\`.
- SQLite historie seskupených chyb a pozice čtení.
- Export diagnostických ZIP reportů pro ruční předání ChatGPT Go.

## Další milníky

### 0.4.0 – Diagnostická databáze
- Rozšířený model událostí a stavů.
- Rozpoznávání opakovaných výpadků a souvislostí v čase.
- Přehledy trendů a historie.
- Volitelné lokální upozornění v terminálu.

### 0.5.0 – Upozornění a administrace
- Webová administrace pro historii a čekající návrhy.
- Upozornění přes autorizované Discord DM, pokud bude možné použít řádně autorizovanou aplikaci.
- Evidence doručení a opakování nedoručených upozornění.

### 0.6.0 – Návrhy oprav
- Formát návrhu opravy s přesnými cestami a unified diff.
- Import návrhu z ChatGPT Go.
- Kontrola integrity a validace změn bez jejich nasazení.
- Oddělené schválení návrhu, nasazení a restartu.

### 0.7.0 – Bezpečné nasazování
- Zálohy před změnou.
- Nasazení pouze po výslovném schválení.
- Testovací validace a rollback.
- Restart Manager s limity a ochranou proti restartovací smyčce.

### 1.0.0 – Produkční vydání
- Bezpečnostní audit.
- Testování na oddělené kopii serveru.
- Dokumentace obnovy a nouzového vypnutí agenta.
- Produkční nasazení až po ověření kompatibility a přístupů Hostify.

## Pevná pravidla

- Žádné automatické restarty kvůli běžným ERROR/WARNING řádkům.
- Žádné opravy ani zápis do produkčního serveru bez schválení.
- Schválení návrhu není schválením nasazení.
- Nasazení a restart vyžadují oddělená potvrzení.
- Každá změna musí být zaznamenána a mít možnost rollbacku.
- Bez ChatGPT/API musí pokračovat diagnostika a monitoring.
