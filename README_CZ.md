# WarriorLand AI Doctor 0.3.0 – Discovery & Live Monitoring

WarriorLand AI Doctor je externí diagnostický nástroj pro Minecraft server WarriorLand. Verze 0.3.0 přidává průběžné sledování `latest.log` a lokální SQLite historii. Stále jde o **pouze čtecí nástroj**.

## Funkce 0.3.0

- Inventarizace JAR pluginů, Skriptů, konfigurací a logů.
- SFTP-only připojení bez spouštění vzdálených shell příkazů.
- SSH režim používá pouze dva pevně definované read-only dotazy: `java -version` a `uname -srm`.
- SHA-256 kontrolní součet JAR pluginů.
- Seskupování opakovaných ERROR/WARNING hlášení.
- Best-effort anonymizace běžných hesel, tokenů, webhooků a privátních klíčů.
- ZIP diagnostický report určený k ručnímu předání ChatGPT Go.
- Nový příkaz `monitor`: průběžně čte nové řádky z `latest.log` a ukládá výskyt chyb do SQLite.
- Nový příkaz `events`: zobrazí uloženou historii skupin chyb.
- Monitoring funguje lokálně i přes SFTP. V režimu `ssh` se monitoring záměrně připojuje pouze přes SFTP a nevykonává shell příkazy.

## Co tato verze nedělá

- nic neupravuje, nemaže ani nenahrává na Minecraft server,
- nespouští Minecraft příkazy,
- nerestartuje ani nezastavuje server,
- neprovádí automatické opravy,
- neposílá data do žádného AI API,
- nevytváří Discord bota ani neposílá Discord DM.

## Požadavky

- Python 3.11 nebo novější.
- Pro `ssh` a `sftp`: Paramiko (instalace přes extra `.[ssh]`).
- SQLite je součástí standardní knihovny Pythonu.

## Instalace

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -e ".[ssh]"
```

Linux/macOS:

```bash
source .venv/bin/activate
python -m pip install -e '.[ssh]'
```

## Vytvoření konfigurace

```bash
wlai-doctor init-config
```

Nastav `config.toml` podle Hostify údajů. Doporučený režim je `sftp`, protože nevyžaduje shell. `server_root` musí být skutečná absolutní cesta na Hostify ke složce, ve které jsou adresáře `plugins` a `logs`. Host, port a uživatelské jméno vyplň přesně podle SFTP údajů Hostify. Cestu ani port neodhaduj.

## Jednorázová diagnostika

```bash
wlai-doctor discover --config config.toml
```

ZIP report vznikne ve složce `wlai-reports`. Před sdílením jej vždy ručně zkontroluj.

## Průběžné sledování logu

Základní spuštění (každých 5 sekund):

```bash
wlai-doctor monitor --config config.toml
```

Pouze jedna kontrola:

```bash
wlai-doctor monitor --config config.toml --once
```

Při prvním spuštění začne monitoring standardně na konci aktuálního logu, aby neposílal staré chyby jako nové. Chceš-li jednorázově zpracovat log od začátku:

```bash
wlai-doctor monitor --config config.toml --once --from-start
```

Interval lze nastavit v rozsahu 1 až 300 sekund:

```bash
wlai-doctor monitor --config config.toml --interval 10
```

Historie je ukládána lokálně do `wlai-data/events.sqlite3`. Přehled uložených skupin:

```bash
wlai-doctor events --db ./wlai-data/events.sqlite3 --limit 30
```

Monitoring je pouze čtecí. SQLite databáze se ukládá na diagnostickém počítači, nikoli do Minecraft serveru. Při restartu agenta pokračuje od uloženého offsetu. Pokud `latest.log` bude zkrácen nebo se změní jeho rozpoznaný podpis, čtení se znovu nastaví na začátek souboru.

## Rozdíl mezi režimy

- `local`: skenuje serverové soubory dostupné na tomto počítači.
- `sftp`: čte vzdálené soubory přes SFTP; nespouští vzdálené příkazy.
- `ssh`: Discovery navíc spustí pouze pevně dané neškodné dotazy `java -version` a `uname -srm`; příkaz `monitor` i zde používá pouze SFTP.

## SSH host key a přihlašování

Nástroj odmítá neznámý SSH host key. Před prvním připojením musí být fingerprint Hostify ověřen nezávislým důvěryhodným způsobem a host key uložen do souboru `known_hosts`. Nepovoluj automatické přijímání neznámých klíčů. Preferuj SSH klíč. Pokud použiješ heslo, zadává se interaktivně a neukládá se do konfigurace.

## Bezpečnost reportu a GitHubu

Filtr citlivých údajů je pouze best-effort a nemůže zaručit odstranění všech tajemství. Před sdílením reportu jej ručně zkontroluj. Nesdílej SSH klíče, hesla, tokeny, webhooky ani přihlašovací údaje.

GitHub repozitář je v době vydání této verze veřejný. Do něj nikdy neukládej produkční `config.toml`, logy, reporty, SQLite databáze, SSH klíče, hesla, tokeny ani webhooky. Používej pouze `config.example.toml` s fiktivními hodnotami.

SHA-256 pluginů slouží k identifikaci přesně skenovaných JAR souborů; samo o sobě nepotvrzuje jejich bezpečnost.

**Verze 0.3.0 je pouze diagnostický a monitorovací nástroj. Není to autonomní správce serveru a nemá oprávnění provádět změny.**