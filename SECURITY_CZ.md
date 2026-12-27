# Bezpečnost a hranice WarriorLand AI Doctor 0.2.0

## Režim 0.2.0

Toto vydání je pouze čtecí diagnostický nástroj. Neobsahuje modul pro zápis na server, opravy, restartování, správu Discordu ani vzdálené příkazy z reportu.

- \`local\`: čte serverovou kopii na počítači, kde běží nástroj.
- \`sftp\`: čte vzdálené soubory přes SFTP; nevykonává shell příkazy.
- \`ssh\`: čte soubory přes SFTP a navíc vykonává pouze pevně definované dotazy \`java -version\` a \`uname -srm\`.

## Přístupové údaje

- Preferuj SSH klíč před heslem.
- Neznámý SSH host key je odmítnut. Nezapínej automatické přijímání neznámých klíčů.
- Heslo zadané interaktivně se neukládá do konfigurace.
- SSH privátní klíč nevkládej do složky projektu ani do reportu.
- Používej účet s přístupem pouze k souborům daného Minecraft serveru.

## Diagnostické ZIP reporty

Report může obsahovat:
- názvy pluginů, verze a SHA-256 JAR,
- názvy konfiguračních souborů,
- redigované Skripty,
- konec \`latest.log\`,
- absolutní cestu ke kořeni serveru a technické detaily prostředí.

Obsah běžných konfiguračních souborů se v této verzi neexportuje. Redakce je best-effort a není zárukou odstranění všech tajemství. Před sdílením report vždy ručně zkontroluj.

## Produkční provoz

Nespouštěj sken proti jiným serverům než WarriorLand bez jejich souhlasu. Nástroj nezískává ani neobchází oprávnění hostingu. Pokud SFTP účet nemá přístup k určité složce, tato složka se přeskočí a report uvede upozornění.
