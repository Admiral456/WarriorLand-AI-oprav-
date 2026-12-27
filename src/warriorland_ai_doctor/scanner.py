from __future__ import annotations

import hashlib
import os
import re
import subprocess
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .config import ScanConfig
from .models import DiscoveryResult, PluginInfo
from .redact import redact_text

SERVER_PATTERNS = [
    (re.compile(r"(?i)This server is running\\s+(Paper|Purpur)\\s+version\\s+([^\\s(]+)"), "software_version"),
    (re.compile(r"(?i)Starting minecraft server version\\s+([^\\s]+)"), "minecraft_version"),
    (re.compile(r"(?i)Running\\s+(Paper|Purpur)\\s+version\\s+([^\\s]+)"), "software_version"),
]
_CONFIG_SUFFIXES = (".yml", ".yaml", ".toml", ".json", ".conf", ".properties")


def _read_tail(path: Path, limit: int) -> str:
    try:
        with path.open("rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - limit))
            data = f.read(limit)
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


def _yaml_scalar(text: str, key: str) -> str | None:
    match = re.search(rf"(?m)^\\s*{re.escape(key)}\\s*:\\s*([^#\\r\\n]+)", text)
    return match.group(1).strip().strip('"\\'') if match else None


def _yaml_list(text: str, key: str) -> list[str]:
    match = re.search(rf"(?ms)^\\s*{re.escape(key)}\\s*:\\s*\\n((?:\\s+-[^\\r\\n]*\\n?)*)", text)
    if not match:
        scalar = _yaml_scalar(text, key)
        return [scalar] if scalar else []
    return [line.strip()[1:].strip().strip('"\\'') for line in match.group(1).splitlines() if line.strip().startswith("-")]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_jar(path: Path, display_name: str, size_bytes: int) -> PluginInfo:
    info = PluginInfo(file=display_name, size_bytes=size_bytes)
    try:
        info.sha256 = _sha256(path)
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            descriptor = "plugin.yml" if "plugin.yml" in names else "paper-plugin.yml" if "paper-plugin.yml" in names else None
            info.paper_plugin_descriptor = "paper-plugin.yml" in names
            if not descriptor:
                info.metadata_error = "V JAR nebyl nalezen plugin.yml ani paper-plugin.yml."
                return info
            descriptor_info = archive.getinfo(descriptor)
            if descriptor_info.file_size > 1_000_000:
                info.metadata_error = "Metadata pluginu překračují bezpečný limit 1 MB."
                return info
            raw = archive.read(descriptor).decode("utf-8", errors="replace")
            info.name = _yaml_scalar(raw, "name")
            info.version = _yaml_scalar(raw, "version")
            info.main = _yaml_scalar(raw, "main")
            info.api_version = _yaml_scalar(raw, "api-version")
            info.depend = _yaml_list(raw, "depend")
            info.softdepend = _yaml_list(raw, "softdepend")
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        info.metadata_error = f"Metadata nelze přečíst: {type(exc).__name__}"
    return info


def _find_recent_logs(root: Path, max_entries: int) -> list[Path]:
    logs_dir = root / "logs"
    if not logs_dir.is_dir():
        return []
    try:
        paths = [p for p in logs_dir.iterdir() if p.is_file() and not p.is_symlink() and (p.name.endswith(".log") or p.name.endswith(".log.gz"))]
        paths.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return paths[: min(5, max_entries)]
    except OSError:
        return []


def _find_files(root: Path, suffix: str, max_depth: int, max_entries: int) -> list[Path]:
    found: list[Path] = []
    base_depth = len(root.parts)
    for current, dirs, files in os.walk(root, followlinks=False):
        current_path = Path(current)
        depth = len(current_path.parts) - base_depth
        dirs[:] = [d for d in dirs if not (current_path / d).is_symlink()]
        if depth >= max_depth:
            dirs[:] = []
        for name in files:
            candidate = current_path / name
            if candidate.is_symlink():
                continue
            if name.lower().endswith(suffix.lower()):
                found.append(candidate)
                if len(found) >= max_entries:
                    return found
    return found


def _detect_server(log_text: str) -> tuple[str | None, str | None]:
    for pattern, kind in SERVER_PATTERNS:
        match = pattern.search(log_text)
        if match:
            if kind == "software_version":
                return f"{match.group(1)} {match.group(2)}", match.group(2)
            return None, match.group(1)
    return None, None


def summarize_log_errors(log_text: str, max_groups: int = 40) -> list[dict[str, object]]:
    """Group noteworthy log lines by a normalized message fingerprint."""
    counts: Counter[tuple[str, str]] = Counter()
    examples: dict[tuple[str, str], str] = {}
    timestamp = re.compile(r"^\\[[^]]{1,40}\\]\\s*")
    for raw_line in log_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        upper = line.upper()
        if "ERROR" in upper or "SEVERE" in upper or "EXCEPTION" in upper or "CAUSED BY:" in upper:
            level = "ERROR"
        elif "WARN" in upper:
            level = "WARNING"
        else:
            continue
        normalized = timestamp.sub("", line)
        normalized = re.sub(r"\\b\\d{4}-\\d{2}-\\d{2}[T ][0-9:.+-]+\\b", "<TIME>", normalized)
        normalized = re.sub(r"0x[0-9a-fA-F]+", "<ADDRESS>", normalized)
        normalized = re.sub(r"\\s+", " ", normalized)[:300]
        key = (level, normalized)
        counts[key] += 1
        examples.setdefault(key, redact_text(line[:500]))
    findings = [
        {"level": level, "count": count, "fingerprint": fingerprint, "example": examples[(level, fingerprint)]}
        for (level, fingerprint), count in counts.most_common(max_groups)
    ]
    return findings


def _java_version() -> tuple[str | None, str | None]:
    try:
        completed = subprocess.run(["java", "-version"], capture_output=True, text=True, timeout=8, check=False)
        text = (completed.stderr or completed.stdout).strip()
        if completed.returncode != 0 and not text:
            return None, f"java -version skončilo s návratovým kódem {completed.returncode}."
        return redact_text(text[:4000]), None
    except FileNotFoundError:
        return None, "Příkaz java nebyl nalezen v PATH tohoto počítače."
    except subprocess.TimeoutExpired:
        return None, "Příkaz java -version překročil časový limit."
    except OSError as exc:
        return None, f"Verzi Javy se nepodařilo zjistit: {type(exc).__name__}."


def scan_local(config: ScanConfig) -> tuple[DiscoveryResult, dict[str, bytes]]:
    root = Path(config.server_root).expanduser().resolve()
    result = DiscoveryResult(
        tool_version=__version__, scan_mode="local", scan_time_utc=datetime.now(timezone.utc).isoformat(),
        server_root=str(root),
    )
    payloads: dict[str, bytes] = {}
    if not root.is_dir():
        result.errors.append(f"Adresář serveru neexistuje nebo není dostupný: {root}")
        return result, payloads

    result.java_version, result.java_error = _java_version()
    result.java_detection_scope = "diagnostický počítač; nemusí odpovídat Javě běžícího Minecraft procesu"
    if result.java_error:
        result.warnings.append(result.java_error)

    plugins_dir = root / "plugins"
    plugin_jars: list[Path] = []
    if plugins_dir.is_dir():
        try:
            plugin_jars = sorted(p for p in plugins_dir.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() == ".jar")
        except OSError as exc:
            result.warnings.append(f"Nelze vypsat složku plugins: {type(exc).__name__}")
    else:
        result.warnings.append("Ve složce serveru nebyla nalezena složka plugins.")

    total_jar_bytes = 0
    for jar in plugin_jars[: config.max_entries]:
        try:
            size = jar.stat().st_size
            if size > config.max_jar_bytes or total_jar_bytes + size > config.max_total_jar_bytes:
                result.plugins.append(PluginInfo(file=jar.name, size_bytes=size, metadata_error="Přeskočeno kvůli nastavenému limitu velikosti JAR."))
                continue
            total_jar_bytes += size
            result.plugins.append(inspect_jar(jar, jar.name, size))
            result.files_examined += 1
        except OSError as exc:
            result.warnings.append(f"Nelze přečíst {jar.name}: {type(exc).__name__}")

    if plugins_dir.is_dir():
        config_names: list[str] = []
        visited = 0
        for current, dirs, files in os.walk(plugins_dir, followlinks=False):
            cur = Path(current)
            depth = len(cur.parts) - len(plugins_dir.parts)
            dirs[:] = [d for d in dirs if not (cur / d).is_symlink()]
            if depth >= config.max_depth:
                dirs[:] = []
            for name in files:
                visited += 1
                if visited > config.max_entries:
                    result.warnings.append("Sken konfigurací byl ukončen dosažením max_entries.")
                    break
                p = cur / name
                if p.is_symlink():
                    continue
                if name.lower().endswith(_CONFIG_SUFFIXES):
                    config_names.append(p.relative_to(root).as_posix())
            if visited > config.max_entries:
                break
        result.config_files = sorted(config_names)

        script_paths = _find_files(plugins_dir, ".sk", config.max_depth, min(config.max_entries, 1000))
        result.skript_files = [p.relative_to(root).as_posix() for p in script_paths]
        if config.include_script_contents:
            for path in script_paths:
                try:
                    if path.stat().st_size <= config.max_script_bytes:
                        text = path.read_text(encoding="utf-8", errors="replace")
                        payloads[f"scripts/{path.relative_to(root).as_posix()}.redacted.txt"] = redact_text(text).encode("utf-8")
                except OSError:
                    result.warnings.append(f"Nelze přečíst Skript: {path.name}")

    logs = _find_recent_logs(root, config.max_entries)
    result.log_files = [p.relative_to(root).as_posix() for p in logs]
    latest_log = root / "logs" / "latest.log"
    if latest_log.is_file() and not latest_log.is_symlink():
        raw_tail = _read_tail(latest_log, config.max_log_bytes)
        tail = redact_text(raw_tail)
        payloads["logs/latest.log.redacted.txt"] = tail.encode("utf-8")
        result.log_excerpt_file = "logs/latest.log.redacted.txt"
        result.server_software, result.server_version = _detect_server(tail)
        result.log_findings = summarize_log_errors(tail)
    else:
        result.warnings.append("Nebyl nalezen logs/latest.log.")

    result.files_examined += len(result.config_files) + len(result.skript_files) + len(result.log_files)
    return result, payloads
