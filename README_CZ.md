# WarriorLand AI Doctor 0.2.0 – Hostify Discovery

Druhá vývojová verze projektu WarriorLand AI Doctor. Tato verze je záměrně **pouze čtecí**: inventarizuje JAR pluginy, Skripty, konfigurační soubory a logy, vytváří souhrn chybových hlášení a ZIP report pro ruční předání do ChatGPT Go.

## Novinky 0.2.0

- Nový režim \`sftp\`: připojí se přes SFTP a **nespouští žádné vzdálené shell příkazy**.
- Režim \`ssh\` zůstává k dispozici pro pevně definované read-only dotazy \`java -version\` a \`uname -srm\`.
- U každého JAR pluginu se počítá SHA-256 kontrolní součet.
- Logy se seskupují do opakujících se skupin \`ERROR\` a \`WARNING\`.
- Základní filtry citlivých údajů byly rozšířeny o běžné GitHub/AWS/Slack tokeny a bloky privátních klíčů.
- Ověřují se rozsahy limitů v konfiguraci.
- ZIP export odmítá nebezpečné názvy položek.
- Report jasně uvádí, odkud byla zjištěna verze Javy; lokální/SSH verze nemusí odpovídat běžícímu Minecraft procesu.

## Co tato verze záměrně nedělá

- nic neupravuje, nemaže ani nenahrává na server,
- nespouští Minecraft příkazy,
- nerestartuje ani nezastavuje server,
- neprovádí automatické opravy,
- neposílá data do žádného AI API,
- nevytváří Discord bota ani neposílá Discord DM.

## Požadavky

- Python 3.11 nebo novější.
- Pro \`ssh\` a \`sftp\`: volitelný balíček Paramiko.
- Pro \`local\` režim není potřeba žádná externí Python knihovna.

## Instalace

Rozbal ZIP na počítači, který má přístup k Hostify, a v kořenové složce spusť:

\`\`\`bash
python -m venv .venv
\`\`\`

Windows PowerShell:

\`\`\`powershell
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -e ".[ssh]"
\`\`\`

Linux/macOS:

\`\`\`bash
source .venv/bin/activate
python -m pip install -e '.[ssh]'
\`\`\`

## Vytvoření konfigurace

\`\`\`bash
wlai-doctor init-config
\`\`\`

Pokud příkaz ještě není dostupný:

\`\`\`bash
python -m warriorland_ai_doctor init-config
\`\`\`

## Doporučení pro Hostify

Doporučuji nejdříve použít \`mode = "sftp"\`. Tento režim pouze čte soubory a nesnaží se spouštět příkazy přes SSH shell.

V \`config.toml\` nastav:

\`\`\`toml
[scan]
mode = "sftp"
server_root = "/SKUTECNA/CESTA/K/SERVERU"
output_dir = "./wlai-reports"

[ssh]
host = "HOSTIFY_HOST_NEBO_IP"
port = 22
username = "TVUJ_UZIVATEL"
auth = "key"
key_file = "~/.ssh/id_ed25519"
known_hosts = "~/.ssh/known_hosts"
\`\`\`

\`server_root\` musí být skutečná absolutní cesta na Hostify ke složce, ve které jsou adresáře \`plugins\` a \`logs\`. Cestu ověř ve správci souborů Hostify nebo ve svém SSH terminálu. Nepoužívej odhadnutou cestu. Host, uživatelské jméno a port přepiš přesně podle SFTP údajů z Hostify; nepředpokládej, že port musí být 22.

Potom spusť:

\`\`\`bash
wlai-doctor discover --config config.toml
\`\`\`

ZIP report vznikne ve složce \`wlai-reports\`.

### Rozdíl mezi režimy

- \`local\`: skenuje serverové soubory dostupné na tomto počítači. Verze Javy je verze diagnostického počítače.
- \`sftp\`: čte vzdálené soubory pomocí SFTP; nespouští vzdálené příkazy. Verzi Javy nezjišťuje.
- \`ssh\`: používá stejné SFTP čtení a navíc spustí pouze pevně dané neškodné dotazy \`java -version\` a \`uname -srm\`. Java z SSH PATH nemusí být Java, se kterou běží Minecraft proces.

## Ověření SSH host key

Nástroj odmítá neznámý SSH host key. Před prvním připojením musí být fingerprint Hostify ověřen nezávislým důvěryhodným způsobem a host key uložen do souboru \`known_hosts\`. Nepovoluj automatické přijímání neznámých klíčů.

Pokud použiješ \`auth = "password"\`, heslo se zadává interaktivně a neukládá se do konfigurace. Preferuj SSH klíč.

## Bezpečnost reportu

Report přikládá redigovaný výpis logu a redigované Skripty; obsah konfiguračních souborů se neexportuje. Filtr citlivých údajů je pouze best-effort a nemůže zaručit odstranění všech tajemství. Před nahráním ZIP do ChatGPT jej ručně zkontroluj. Nesdílej SSH klíče, hesla, tokeny, webhooky ani přihlašovací údaje.

SHA-256 pluginů slouží k identifikaci přesně skenovaných JAR souborů; samo o sobě nepotvrzuje jejich bezpečnost.

## Další vývoj

- Validace konkrétního Paper/Purpur buildu a plugin závislostí.
- Přesnější parsování logů podle pluginů.
- Auditní databáze a monitoring v reálném čase.
- Upozornění přes autorizované Discord DM.
- Schvalování oprav a samostatné schválení restartů.
- Opravný systém s rollbackem – až po samostatném bezpečnostním testování.

**Verze 0.2.0 je pouze diagnostický nástroj. Není to autonomní správce serveru a nemá oprávnění provádět změny.**

> Bezpečnost: tento GitHub repozitář je v době importu veřejný. Nikdy sem neukládej skutečný \`config.toml\`, logy z produkčního serveru, diagnostické ZIP reporty, SSH klíče, hesla, tokeny ani webhooky.