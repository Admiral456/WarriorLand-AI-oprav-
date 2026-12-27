# Bezpečnost a hranice WarriorLand AI Doctor

## Režim 0.3.0

Verze 0.3.0 je diagnostický a monitorovací nástroj pouze pro čtení. Neobsahuje vzdálený zápis, opravování souborů, restartování serveru, správu Discordu ani automatické AI API požadavky.

- `local`: čte serverovou kopii na diagnostickém počítači.
- `sftp`: čte vzdálené soubory přes SFTP; nevykonává shell příkazy.
- `ssh`: Discovery používá pouze pevně dané read-only dotazy; průběžný monitor se i v tomto režimu připojuje pouze přes SFTP.

## Přístupové údaje

- Preferuj SSH klíč před heslem.
- Neznámý SSH host key je odmítnut.
- Heslo zadané interaktivně se neukládá do konfigurace.
- SSH privátní klíč nevkládej do složky projektu ani reportu.
- Používej účet s přístupem pouze k souborům daného Minecraft serveru.

## Diagnostické reporty

Report může obsahovat názvy pluginů, verze, SHA-256 JAR, názvy konfigurací, redigované Skripty, část `latest.log`, absolutní cestu ke kořeni serveru a technické detaily prostředí. Obsah běžných konfiguračních souborů se neexportuje. Redakce je best-effort a není zárukou odstranění všech tajemství. Před sdílením report vždy ručně zkontroluj.

## Databáze monitoringu

SQLite databáze `wlai-data/events.sqlite3` obsahuje lokální offsety čtení a souhrny chyb. Neobsahuje automaticky celé logy, ale ukázkové řádky chyb mohou obsahovat interní informace. Databázi nezveřejňuj a přidej ji do záloh pouze podle vlastních zásad ochrany dat.

## GitHub repozitář

Repozitář je v době vydání veřejný. Nikdy do něj necommituj produkční `config.toml`, logy, ZIP reporty, SQLite databáze, SSH klíče, hesla, tokeny ani webhooky. Používej pouze ukázkovou konfiguraci bez skutečných údajů.

## Produkční provoz

Nástroj nezískává ani neobchází oprávnění hostingu. Verze 0.3.0 server nijak neupravuje, nezastavuje a nerestartuje. Při nedostupnosti souborů se sken přeruší nebo vypíše upozornění; nesmí se pokoušet o změnu oprávnění.