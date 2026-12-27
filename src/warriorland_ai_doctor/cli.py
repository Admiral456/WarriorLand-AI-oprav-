from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .archive import build_report
from .config import load_config
from .monitoring import EventStore, run_monitor
from .scanner import scan_local

CONFIG_TEMPLATE = '''# WarriorLand AI Doctor 0.3 – pouze čtecí diagnostika a monitoring
# local = testovací kopie; ssh = SSH + SFTP; sftp = pouze SFTP bez shell příkazů.

[scan]
mode = "sftp"
server_root = "/CESTA/K/MINECRAFT/SERVERU"
output_dir = "./wlai-reports"
max_depth = 8
max_entries = 5000
max_log_bytes = 1000000
max_script_bytes = 250000
max_jar_bytes = 80000000
max_total_jar_bytes = 500000000
include_script_contents = true

[ssh]
host = ""
port = 22
username = ""
auth = "key"                     # "key" nebo "password"; heslo se zadává při spuštění
key_file = "~/.ssh/id_ed25519"
known_hosts = "~/.ssh/known_hosts"
connect_timeout_seconds = 12
'''


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wlai-doctor", description="WarriorLand AI Doctor – read-only discovery")
    parser.add_argument("--version", action="version", version=f"WarriorLand AI Doctor {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init-config", help="Vytvoří ukázkový config.toml")
    init.add_argument("--path", default="config.toml")

    discover = sub.add_parser("discover", help="Provede pouze čtecí inventarizaci serveru a vytvoří ZIP report")
    discover.add_argument("--config", default="config.toml")
    discover.add_argument("--output", default=None, help="Volitelné přepsání výstupní složky")

    monitor = sub.add_parser("monitor", help="Průběžně sleduje latest.log a ukládá historii do SQLite")
    monitor.add_argument("--config", default="config.toml")
    monitor.add_argument("--db", default="./wlai-data/events.sqlite3")
    monitor.add_argument("--interval", type=int, default=5, help="Interval kontroly v sekundách (1–300)")
    monitor.add_argument("--once", action="store_true", help="Provede pouze jednu kontrolu")
    monitor.add_argument("--from-start", action="store_true", help="Při prvním spuštění přečte log od začátku")

    events = sub.add_parser("events", help="Vypíše uložené skupiny chyb z SQLite")
    events.add_argument("--db", default="./wlai-data/events.sqlite3")
    events.add_argument("--limit", type=int, default=30)
    return parser


def main() -> int:
    args = _parser().parse_args()
    if args.command == "init-config":
        path = Path(args.path).expanduser()
        if path.exists():
            print(f"Soubor už existuje, nebyl přepsán: {path}")
            return 2
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(CONFIG_TEMPLATE, encoding="utf-8")
        print(f"Vytvořena ukázková konfigurace: {path}")
        return 0

    if args.command == "events":
        try:
            store = EventStore(Path(args.db))
            rows = store.list_events(args.limit)
            if not rows:
                print("V databázi zatím nejsou zaznamenané chyby.")
                return 0
            for row in rows:
                print(f"[{row['level']}] {row['occurrences']}× | {row['last_seen_utc']} | {row['example']}")
            return 0
        except Exception as exc:
            print(f"Chyba: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    try:
        config_path = Path(args.config).expanduser()
        config = load_config(config_path)
        print(f"WarriorLand AI Doctor {__version__} – pouze čtecí režim")
        print("Nebudou prováděny změny souborů, opravy ani restarty.")
        if args.command == "monitor":
            def show_findings(findings):
                for finding in findings:
                    print(f"[{finding.level}] nově {finding.occurrences}× | {finding.example}", flush=True)

            print(f"Monitoruji latest.log každých {args.interval} s. Databáze: {Path(args.db).expanduser()}")
            print("První spuštění začne na konci logu; pro historický sken použij --from-start.")
            run_monitor(
                config,
                Path(args.db),
                interval_seconds=args.interval,
                once=args.once,
                from_start=args.from_start,
                on_findings=show_findings,
            )
            return 0

        if config.scan.mode == "local":
            result, payloads = scan_local(config.scan)
        elif config.scan.mode == "ssh":
            from .ssh_discovery import scan_ssh
            result, payloads = scan_ssh(config.scan, config.ssh)
        else:
            from .ssh_discovery import scan_sftp
            result, payloads = scan_sftp(config.scan, config.ssh)

        output_dir = Path(args.output).expanduser() if args.output else Path(config.scan.output_dir).expanduser()
        report_path = build_report(result, payloads, output_dir)
        errors = sum(1 for finding in result.log_findings if finding.get("level") == "ERROR")
        warnings = sum(1 for finding in result.log_findings if finding.get("level") == "WARNING")
        print(f"\nReport vytvořen: {report_path.resolve()}")
        print(f"Pluginy: {len(result.plugins)} | Skripty: {len(result.skript_files)} | Konfigurace: {len(result.config_files)}")
        print(f"Server: {result.server_software or result.server_version or 'neidentifikován'}")
        print(f"Java: {'zjištěna' if result.java_version else 'nezjištěna'}")
        print(f"Skupiny logů: {len(result.log_findings)} | ERROR skupiny: {errors} | WARNING skupiny: {warnings}")
        print("\nZkontroluj report před případným sdílením v ChatGPT.")
        return 0 if not result.errors else 1
    except KeyboardInterrupt:
        print("\nMonitoring ukončen uživatelem.")
        return 130
    except Exception as exc:
        print(f"Chyba: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
