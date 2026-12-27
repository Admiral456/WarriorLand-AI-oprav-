from __future__ import annotations

import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from .models import DiscoveryResult


def _md_cell(value: object) -> str:
    return str(value if value is not None else "—").replace("|", "\\|").replace("\`", "'").replace("\r", " ").replace("\n", " ")


def _safe_archive_name(name: str) -> str | None:
    candidate = PurePosixPath(name.replace("\\", "/"))
    if candidate.is_absolute() or not candidate.parts or any(part in {"", ".", ".."} for part in candidate.parts):
        return None
    if any("\x00" in part for part in candidate.parts):
        return None
    return str(candidate)


def build_report(result: DiscoveryResult, payloads: dict[str, bytes], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-UTC")
    output_path = output_dir / f"WarriorLand-AI-Doctor-Discovery-{stamp}.zip"
    data = result.to_dict()
    plugin_lines = []
    for plugin in result.plugins:
        plugin_lines.append(
            "| " + " | ".join(_md_cell(item) for item in [
                plugin.name or "Neznámý", plugin.version or "Neznámá", plugin.file,
                plugin.api_version or "—", (plugin.sha256 or "—")[:16], plugin.metadata_error or "OK",
            ]) + " |"
        )
    findings = result.log_findings
    finding_lines = [
        f"| {item.get('level', '—')} | {item.get('count', 0)} | {_md_cell(item.get('example', ''))} |"
        for item in findings[:40]
    ]
    warnings = "\n".join(f"- {item}" for item in result.warnings) or "- Žádná upozornění."
    errors = "\n".join(f"- {item}" for item in result.errors) or "- Žádné chyby při skenování."
    report = f"""# WarriorLand AI Doctor – Discovery report

- Verze nástroje: \`{result.tool_version}\`
- Režim: \`{result.scan_mode}\`
- Čas UTC: \`{result.scan_time_utc}\`
- Kořen serveru: \`{result.server_root}\`
- Java: \`{result.java_version or 'Nezjištěna'}\`
- Rozsah zjištění Javy: {result.java_detection_scope or 'Neuveden'}
- Software serveru: \`{result.server_software or 'Nezjištěn'}\`
- Verze Minecraft/serveru: \`{result.server_version or 'Nezjištěna'}\`
- Počet zjištěných JAR pluginů: **{len(result.plugins)}**
- Počet Skript souborů: **{len(result.skript_files)}**
- Počet konfiguračních souborů: **{len(result.config_files)}**
- Počet prozkoumaných položek: **{result.files_examined}**

## Pluginy

| Název | Verze | Soubor | API | SHA-256 (začátek) | Stav metadat |
|---|---|---|---|---|---|
{chr(10).join(plugin_lines) if plugin_lines else '| — | — | — | — | — | Pluginy nebyly nalezeny |'}

## Skripty

{chr(10).join(f'- \`{item}\`' for item in result.skript_files) if result.skript_files else '- Skripty nebyly nalezeny.'}

## Konfigurační soubory (pouze názvy)

{chr(10).join(f'- \`{item}\`' for item in result.config_files[:500]) if result.config_files else '- Konfigurační soubory nebyly nalezeny.'}

## Souhrn logů

| Úroveň | Počet | Ukázka |
|---|---:|---|
{chr(10).join(finding_lines) if finding_lines else '| — | 0 | V analyzované části logu nebyly rozpoznány řádky ERROR/WARNING/Exception. |'}

Poznámka: Souhrn je založen na textových vzorcích a není důkazem příčiny. Opakované zprávy jsou seskupené podle textu.

## Upozornění

{warnings}

## Chyby skenování

{errors}

## Bezpečnostní poznámky

- Tento report byl vytvořen pouze čtecím skenem.
- Nástroj v této verzi nic neupravuje, nemaže, nenahrává ani nerestartuje.
- V režimu \`local\` se Java zjišťuje na počítači, kde běží diagnostický nástroj; nemusí odpovídat Javě serveru.
- V režimu \`ssh\` se Java zjišťuje přes příkaz dostupný v SSH PATH; nemusí odpovídat Javě běžícího Minecraft procesu.
- V režimu \`sftp\` se žádné vzdálené příkazy nespouštějí a Java se nezjišťuje.
- Konfigurační soubory jsou v reportu uvedeny pouze názvem; jejich obsah se neexportuje.
- Logy a Skripty procházejí best-effort filtrem citlivých údajů. Před sdílením reportu je vždy ručně zkontroluj.
- Report může obsahovat interní názvy pluginů, cesty a technické informace o serveru.
"""
    prompt = """Jsi technický analytik Minecraft serveru WarriorLand. Analyzuj přiložený Discovery report, inventář pluginů, souhrn logů, redigovaný výpis logu a případné Skripty.

Bezpečnostní a provozní pravidla:
1. Nehádej verze ani příčiny, které nejsou podložené daty. U každého závěru uveď důkazy a míru jistoty.
2. Rozlišuj chyby serveru, pluginů, Skriptu, konfigurace a externích služeb. Seskup opakované chyby a hledej společnou příčinu.
3. Nežádej o hesla, tokeny, SSH klíče, webhooky ani jiné tajné údaje.
4. Nepředpokládej přístup k Hostify ani možnost spouštět příkazy.
5. U každého problému uveď závažnost, dopad na hráče, pravděpodobnou příčinu, důkazy, míru jistoty a chybějící podklady.
6. Pokud navrhuješ změnu souboru, uveď přesnou relativní cestu, vysvětlení a unified diff. Nevymýšlej řádky, které ve vstupu nejsou.
7. Výslovně uveď, zda by změna vyžadovala restart. Restart nikdy nepovažuj za automaticky schválený.
8. Nic nenasazuj a nepovažuj schválení návrhu za schválení nasazení.
9. Rozlišuj skutečné chyby od běžných varování, očekávaných hlášek a šumu.

Výstup v češtině: shrnutí, kritické problémy, ostatní problémy, vzájemné souvislosti, doporučené opravy, rizika, potřebné dodatečné podklady a seznam věcí, které nelze z dodaných dat potvrdit.
"""

    safe_payloads: dict[str, bytes] = {}
    rejected_payload_names: list[str] = []
    for name, content in payloads.items():
        safe_name = _safe_archive_name(name)
        if safe_name is None:
            rejected_payload_names.append(name[:120])
            continue
        safe_payloads[safe_name] = content

    manifest: dict[str, Any] = {
        "format": "wlai-discovery-2",
        "created_utc": result.scan_time_utc,
        "read_only": True,
        "files": sorted(safe_payloads),
        "rejected_unsafe_names": rejected_payload_names,
        "ai_api_used": False,
    }
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr("report.md", report)
        archive.writestr("analysis-prompt.txt", prompt)
        archive.writestr("inventory.json", json.dumps(data, ensure_ascii=False, indent=2))
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        for name, content in safe_payloads.items():
            archive.writestr(name, content)
    return output_path
