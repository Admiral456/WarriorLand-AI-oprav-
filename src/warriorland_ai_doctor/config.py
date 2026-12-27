from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ScanConfig:
    mode: str = "local"  # local, ssh, sftp
    server_root: str = "./minecraft-server"
    output_dir: str = "./wlai-reports"
    max_depth: int = 8
    max_entries: int = 5000
    max_log_bytes: int = 1_000_000
    max_script_bytes: int = 250_000
    max_jar_bytes: int = 80_000_000
    max_total_jar_bytes: int = 500_000_000
    include_script_contents: bool = True


@dataclass
class SSHConfig:
    host: str = ""
    port: int = 22
    username: str = ""
    auth: str = "key"  # key or password; passwords are prompted, never stored
    key_file: str = "~/.ssh/id_ed25519"
    known_hosts: str = "~/.ssh/known_hosts"
    connect_timeout_seconds: int = 12


@dataclass
class AppConfig:
    scan: ScanConfig
    ssh: SSHConfig


def load_config(path: Path) -> AppConfig:
    with path.open("rb") as handle:
        raw = tomllib.load(handle)
    scan_raw = raw.get("scan", {})
    ssh_raw = raw.get("ssh", {})
    scan = ScanConfig(**{k: v for k, v in scan_raw.items() if k in ScanConfig.__dataclass_fields__})
    ssh = SSHConfig(**{k: v for k, v in ssh_raw.items() if k in SSHConfig.__dataclass_fields__})

    if scan.mode not in {"local", "ssh", "sftp"}:
        raise ValueError("scan.mode musí být 'local', 'ssh' nebo 'sftp'.")
    if not scan.server_root or (scan.mode in {"ssh", "sftp"} and not scan.server_root.startswith("/")):
        raise ValueError("V SSH/SFTP režimu musí být server_root absolutní vzdálená cesta začínající '/'.")
    if not 1 <= scan.max_depth <= 32:
        raise ValueError("max_depth musí být v rozsahu 1 až 32.")
    if not 1 <= scan.max_entries <= 100_000:
        raise ValueError("max_entries musí být v rozsahu 1 až 100000.")
    if not 1024 <= scan.max_log_bytes <= 20_000_000:
        raise ValueError("max_log_bytes musí být v rozsahu 1024 až 20000000.")
    if not 1024 <= scan.max_script_bytes <= 2_000_000:
        raise ValueError("max_script_bytes musí být v rozsahu 1024 až 2000000.")
    if not 1024 <= scan.max_jar_bytes <= 500_000_000:
        raise ValueError("max_jar_bytes musí být v rozsahu 1024 až 500000000.")
    if not 1024 <= scan.max_total_jar_bytes <= 2_000_000_000:
        raise ValueError("max_total_jar_bytes musí být v rozsahu 1024 až 2000000000.")
    if scan.mode in {"ssh", "sftp"} and (not ssh.host or not ssh.username):
        raise ValueError("Pro SSH/SFTP režim vyplň [ssh].host a [ssh].username.")
    if not 1 <= ssh.port <= 65535:
        raise ValueError("ssh.port musí být v rozsahu 1 až 65535.")
    if ssh.auth not in {"key", "password"}:
        raise ValueError("ssh.auth musí být 'key' nebo 'password'.")
    if not 3 <= ssh.connect_timeout_seconds <= 60:
        raise ValueError("ssh.connect_timeout_seconds musí být v rozsahu 3 až 60.")
    return AppConfig(scan=scan, ssh=ssh)
