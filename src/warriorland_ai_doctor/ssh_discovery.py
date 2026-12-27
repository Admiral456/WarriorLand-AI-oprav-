from __future__ import annotations

import getpass
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from stat import S_ISDIR, S_ISREG, S_ISLNK

from . import __version__
from .config import ScanConfig, SSHConfig
from .models import DiscoveryResult, PluginInfo
from .redact import redact_text
from .scanner import _detect_server, inspect_jar, summarize_log_errors


_CONFIG_SUFFIXES = (".yml", ".yaml", ".toml", ".json", ".conf", ".properties")


def _connect(ssh_cfg: SSHConfig):
    try:
        import paramiko  # type: ignore
    except ImportError as exc:
        raise RuntimeError("SSH/SFTP režim vyžaduje Paramiko. Nainstaluj: pip install -e '.[ssh]'") from exc

    password = getpass.getpass("SSH heslo (nebude uloženo): ") if ssh_cfg.auth == "password" else None
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    known_hosts = Path(ssh_cfg.known_hosts).expanduser()
    if known_hosts.exists():
        client.load_host_keys(str(known_hosts))
    # Unknown host keys are rejected; never auto-trust a first connection.
    client.set_missing_host_key_policy(paramiko.RejectPolicy())

    kwargs = {
        "hostname": ssh_cfg.host,
        "port": ssh_cfg.port,
        "username": ssh_cfg.username,
        "timeout": ssh_cfg.connect_timeout_seconds,
        "banner_timeout": ssh_cfg.connect_timeout_seconds,
        "auth_timeout": ssh_cfg.connect_timeout_seconds,
        "look_for_keys": ssh_cfg.auth == "key",
        "allow_agent": ssh_cfg.auth == "key",
    }
    if ssh_cfg.auth == "password":
        kwargs["password"] = password
    else:
        key_file = Path(ssh_cfg.key_file).expanduser()
        if key_file.exists():
            kwargs["key_filename"] = str(key_file)
    try:
        client.connect(**kwargs)
    except Exception:
        client.close()
        raise
    return client


def _valid_remote_name(name: str) -> bool:
    # SFTP filenames are single path segments. Reject suspicious values defensively.
    return bool(name) and name not in {".", ".."} and "/" not in name and "\\\\" not in name and "\\x00" not in name


def _scan_sftp_tree(scan: ScanConfig, ssh_cfg: SSHConfig, mode: str, allow_shell: bool) -> tuple[DiscoveryResult, dict[str, bytes]]:
    client = _connect(ssh_cfg)
    root = PurePosixPath(scan.server_root)
    result = DiscoveryResult(
        tool_version=__version__, scan_mode=mode, scan_time_utc=datetime.now(timezone.utc).isoformat(),
        server_root=str(root),
    )
    payloads: dict[str, bytes] = {}
    sftp = None
    try:
        if allow_shell:
            # Commands are fixed, read-only probes; no command is accepted from config or report data.
            for command, label, stream in [
                ("java -version", "java_version", "stderr"),
                ("uname -srm", "platform_info", "stdout"),
            ]:
                try:
                    _stdin, stdout, stderr = client.exec_command(command, timeout=ssh_cfg.connect_timeout_seconds, get_pty=False)
                    channel = stdout.channel
                    channel.settimeout(ssh_cfg.connect_timeout_seconds)
                    output_bytes = stderr.read(4096) if stream == "stderr" else stdout.read(4096)
                    output = output_bytes.decode("utf-8", errors="replace").strip()
                    if output:
                        if label == "java_version":
                            result.java_version = redact_text(output)
                            result.java_detection_scope = "java -version dostupné v SSH PATH; nemusí odpovídat Javě běžícího Minecraft procesu"
                        else:
                            result.platform_info = redact_text(output)
                except Exception as exc:
                    result.warnings.append(f"Nepodařilo se zjistit {label}: {type(exc).__name__}")
        else:
            result.java_detection_scope = "nezjištěno: SFTP-only režim nespouští vzdálené příkazy"
            result.warnings.append("Běží SFTP-only režim. Verzi Javy nelze zjistit bez vzdáleného shellu; software a verze serveru se zkusí určit z logu.")

        sftp = client.open_sftp()
        plugin_dir = root / "plugins"
        try:
            plugin_dir_stat = sftp.lstat(str(plugin_dir))
            if S_ISLNK(plugin_dir_stat.st_mode) or not S_ISDIR(plugin_dir_stat.st_mode):
                result.warnings.append(f"Složka {plugin_dir} není běžný adresář; sken byl přeskočen.")
                entries = []
            else:
                entries = sftp.listdir_attr(str(plugin_dir))
        except OSError as exc:
            result.warnings.append(f"Nelze číst {plugin_dir}: {type(exc).__name__}")
            entries = []

        total_jar_bytes = 0
        with tempfile.TemporaryDirectory(prefix="wlai-ssh-") as temp_dir:
            for index, entry in enumerate(entries[: scan.max_entries]):
                if not _valid_remote_name(entry.filename):
                    result.warnings.append("SFTP vrátilo neplatný název souboru; položka byla přeskočena.")
                    continue
                if not entry.filename.lower().endswith(".jar") or not S_ISREG(entry.st_mode) or S_ISLNK(entry.st_mode):
                    continue
                size = int(entry.st_size or 0)
                if size > scan.max_jar_bytes or total_jar_bytes + size > scan.max_total_jar_bytes:
                    result.plugins.append(PluginInfo(file=entry.filename, size_bytes=size, metadata_error="Přeskočeno kvůli nastavenému limitu velikosti JAR."))
                    continue
                total_jar_bytes += size
                # Use generated local names rather than remote filenames to prevent local path tricks.
                local_jar = Path(temp_dir) / f"plugin-{index}.jar"
                try:
                    sftp.get(str(plugin_dir / entry.filename), str(local_jar))
                    result.plugins.append(inspect_jar(local_jar, entry.filename, size))
                    result.files_examined += 1
                except Exception as exc:
                    result.plugins.append(PluginInfo(file=entry.filename, size_bytes=size, metadata_error=f"JAR nelze analyzovat: {type(exc).__name__}"))

            config_names: list[str] = []
            visited = 0
            script_count = 0
            queue: list[tuple[PurePosixPath, int]] = [(plugin_dir, 0)]
            while queue and visited < scan.max_entries:
                folder, depth = queue.pop(0)
                try:
                    children = sftp.listdir_attr(str(folder))
                except OSError:
                    continue
                for child in children:
                    visited += 1
                    if visited > scan.max_entries:
                        break
                    if not _valid_remote_name(child.filename) or S_ISLNK(child.st_mode):
                        continue
                    path = folder / child.filename
                    if S_ISDIR(child.st_mode) and depth < scan.max_depth:
                        queue.append((path, depth + 1))
                    elif S_ISREG(child.st_mode):
                        rel = str(path.relative_to(root))
                        low = child.filename.lower()
                        if low.endswith(_CONFIG_SUFFIXES):
                            config_names.append(rel)
                        if low.endswith(".sk") and script_count < min(scan.max_entries, 1000):
                            result.skript_files.append(rel)
                            script_count += 1
                            if scan.include_script_contents and int(child.st_size or 0) <= scan.max_script_bytes:
                                try:
                                    with sftp.file(str(path), "rb") as handle:
                                        data = handle.read(scan.max_script_bytes + 1)
                                    if len(data) <= scan.max_script_bytes:
                                        safe_rel = rel.replace("\\\\", "/")
                                        payloads[f"scripts/{safe_rel}.redacted.txt"] = redact_text(data.decode("utf-8", errors="replace")).encode("utf-8")
                                except OSError:
                                    result.warnings.append(f"Nelze přečíst Skript: {rel}")
            result.config_files = sorted(config_names)
            if visited >= scan.max_entries:
                result.warnings.append("Sken složky plugins dosáhl limitu max_entries.")

            latest = root / "logs" / "latest.log"
            try:
                latest_stat = sftp.lstat(str(latest))
                if S_ISLNK(latest_stat.st_mode) or not S_ISREG(latest_stat.st_mode):
                    result.warnings.append("logs/latest.log není běžný soubor; export byl přeskočen.")
                else:
                    result.log_files.append(str(latest.relative_to(root)))
                    with sftp.file(str(latest), "rb") as handle:
                        handle.seek(max(0, int(latest_stat.st_size or 0) - scan.max_log_bytes))
                        data = handle.read(scan.max_log_bytes)
                    log_text = redact_text(data.decode("utf-8", errors="replace"))
                    payloads["logs/latest.log.redacted.txt"] = log_text.encode("utf-8")
                    result.log_excerpt_file = "logs/latest.log.redacted.txt"
                    result.server_software, result.server_version = _detect_server(log_text)
                    result.log_findings = summarize_log_errors(log_text)
            except OSError:
                result.warnings.append("Na serveru nebyl nalezen nebo dostupný logs/latest.log.")

        result.files_examined += len(result.config_files) + len(result.skript_files) + len(result.log_files)
    finally:
        if sftp is not None:
            sftp.close()
        client.close()
    return result, payloads


def scan_ssh(scan: ScanConfig, ssh_cfg: SSHConfig) -> tuple[DiscoveryResult, dict[str, bytes]]:
    """SSH + SFTP discovery. Executes only fixed, read-only environment probes."""
    return _scan_sftp_tree(scan, ssh_cfg, mode="ssh", allow_shell=True)


def scan_sftp(scan: ScanConfig, ssh_cfg: SSHConfig) -> tuple[DiscoveryResult, dict[str, bytes]]:
    """SFTP-only discovery. Does not execute any remote shell command."""
    return _scan_sftp_tree(scan, ssh_cfg, mode="sftp", allow_shell=False)
