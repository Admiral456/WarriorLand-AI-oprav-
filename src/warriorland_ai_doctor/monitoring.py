"""Read-only incremental Minecraft log monitoring with SQLite history."""
from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Callable, Iterator

from .config import AppConfig
from .scanner import summarize_log_errors


@dataclass(frozen=True)
class MonitorFinding:
    level: str
    fingerprint: str
    example: str
    occurrences: int


class EventStore:
    """Small local SQLite store for log offsets and grouped error history."""

    def __init__(self, path: Path):
        self.path = path.expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        db = self._connect()
        try:
            with db:
                yield db
        finally:
            db.close()

    def _initialize(self) -> None:
        with self._connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS monitor_state (
                    source TEXT PRIMARY KEY,
                    byte_offset INTEGER NOT NULL,
                    file_signature TEXT NOT NULL,
                    pending_text TEXT NOT NULL DEFAULT '',
                    updated_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS log_events (
                    fingerprint TEXT PRIMARY KEY,
                    level TEXT NOT NULL,
                    example TEXT NOT NULL,
                    occurrences INTEGER NOT NULL,
                    first_seen_utc TEXT NOT NULL,
                    last_seen_utc TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_log_events_last_seen
                    ON log_events(last_seen_utc DESC);
                """
            )

    def process_chunk(
        self,
        source: str,
        file_size: int,
        file_signature: str,
        read_at: Callable[[int, int], bytes],
        *,
        start_at_end: bool = True,
        max_chunk_bytes: int = 256_000,
    ) -> list[MonitorFinding]:
        """Read only newly appended bytes, group errors, and persist the cursor."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connection() as db:
            row = db.execute(
                "SELECT byte_offset, file_signature, pending_text FROM monitor_state WHERE source = ?",
                (source,),
            ).fetchone()
            if row is None:
                offset = file_size if start_at_end else 0
                db.execute(
                    "INSERT INTO monitor_state(source, byte_offset, file_signature, pending_text, updated_utc) VALUES (?, ?, ?, '', ?)",
                    (source, offset, file_signature, now),
                )
                if start_at_end:
                    return []
                pending_text = ""
            else:
                offset = int(row["byte_offset"])
                pending_text = str(row["pending_text"] or "")
                old_signature = str(row["file_signature"] or "")
                if file_size < offset or (old_signature and file_signature and old_signature != file_signature):
                    # latest.log was truncated/replaced. Start reading the new file from byte zero.
                    offset = 0
                    pending_text = ""

            if offset > file_size:
                offset = 0
                pending_text = ""
            amount = min(max(0, file_size - offset), max_chunk_bytes)
            if amount <= 0:
                db.execute(
                    "UPDATE monitor_state SET byte_offset = ?, file_signature = ?, pending_text = ?, updated_utc = ? WHERE source = ?",
                    (offset, file_signature, pending_text, now, source),
                )
                return []

            chunk = read_at(offset, amount)
            if not chunk:
                return []
            new_offset = offset + len(chunk)
            decoded = pending_text + chunk.decode("utf-8", errors="replace")
            pieces = decoded.splitlines(keepends=True)
            next_pending = ""
            if pieces and not pieces[-1].endswith(("\n", "\r")):
                next_pending = pieces.pop()
            if len(next_pending) > 16_384:
                next_pending = next_pending[-16_384:]
            complete_lines = [line.rstrip("\r\n") for line in pieces if line.strip()]
            findings_raw = summarize_log_errors("\n".join(complete_lines)) if complete_lines else []
            created: list[MonitorFinding] = []
            for item in findings_raw:
                level = str(item.get("level", "UNKNOWN"))
                fingerprint_text = str(item.get("fingerprint", item.get("example", "")))
                fingerprint = hashlib.sha256(f"{level}\0{fingerprint_text}".encode("utf-8")).hexdigest()
                count = int(item.get("count", 0))
                example = str(item.get("example", ""))[:1000]
                db.execute(
                    """INSERT INTO log_events(fingerprint, level, example, occurrences, first_seen_utc, last_seen_utc)
                       VALUES (?, ?, ?, ?, ?, ?)
                       ON CONFLICT(fingerprint) DO UPDATE SET
                         occurrences = log_events.occurrences + excluded.occurrences,
                         example = excluded.example,
                         last_seen_utc = excluded.last_seen_utc""",
                    (fingerprint, level, example, count, now, now),
                )
                created.append(MonitorFinding(level, fingerprint, example, count))
            db.execute(
                """UPDATE monitor_state
                   SET byte_offset = ?, file_signature = ?, pending_text = ?, updated_utc = ?
                   WHERE source = ?""",
                (new_offset, file_signature, next_pending, now, source),
            )
            return created

    def list_events(self, limit: int = 50) -> list[dict[str, object]]:
        limit = max(1, min(int(limit), 500))
        with self._connection() as db:
            rows = db.execute(
                "SELECT level, example, occurrences, first_seen_utc, last_seen_utc FROM log_events ORDER BY last_seen_utc DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]


def _local_signature(path: Path, size: int) -> str:
    digest = hashlib.sha256()
    try:
        digest.update(str(path.stat().st_ino).encode("ascii", errors="ignore"))
        if size >= 128:
            with path.open("rb") as handle:
                digest.update(handle.read(128))
    except OSError:
        pass
    return digest.hexdigest()


def _sftp_signature(sftp, path: PurePosixPath, size: int) -> str:
    if size < 128:
        return ""
    digest = hashlib.sha256()
    try:
        with sftp.file(str(path), "rb") as handle:
            digest.update(handle.read(128))
    except OSError:
        pass
    return digest.hexdigest()


def run_monitor(
    config: AppConfig,
    db_path: Path,
    *,
    interval_seconds: int = 5,
    once: bool = False,
    from_start: bool = False,
    on_findings: Callable[[list[MonitorFinding]], None] | None = None,
) -> None:
    """Monitor local or SFTP latest.log. SSH mode deliberately uses SFTP only."""
    if not 1 <= interval_seconds <= 300:
        raise ValueError("Interval monitoringu musí být v rozsahu 1 až 300 sekund.")
    store = EventStore(db_path)
    callback = on_findings or (lambda findings: None)
    root = config.scan.server_root
    if config.scan.mode == "local":
        log_path = Path(root).expanduser() / "logs" / "latest.log"
        source = f"local:{log_path.resolve()}"
        while True:
            if not log_path.exists() or log_path.is_symlink() or not log_path.is_file():
                raise FileNotFoundError(f"Není dostupný běžný soubor {log_path}.")
            stat = log_path.stat()
            signature = _local_signature(log_path, stat.st_size)

            def read_at(offset: int, amount: int) -> bytes:
                with log_path.open("rb") as handle:
                    handle.seek(offset)
                    return handle.read(amount)

            findings = store.process_chunk(source, stat.st_size, signature, read_at, start_at_end=not from_start)
            if findings:
                callback(findings)
            if once:
                return
            time.sleep(interval_seconds)
    else:
        from .ssh_discovery import _connect

        ssh_cfg = config.ssh
        client = _connect(ssh_cfg)
        sftp = None
        try:
            sftp = client.open_sftp()
            log_path = PurePosixPath(root) / "logs" / "latest.log"
            source = f"sftp:{ssh_cfg.host}:{ssh_cfg.port}:{log_path}"
            while True:
                stat = sftp.lstat(str(log_path))
                if stat.st_mode & 0o170000 != 0o100000:
                    raise OSError(f"{log_path} není běžný soubor.")
                size = int(stat.st_size or 0)
                signature = _sftp_signature(sftp, log_path, size)

                def read_at(offset: int, amount: int) -> bytes:
                    with sftp.file(str(log_path), "rb") as handle:
                        handle.seek(offset)
                        return handle.read(amount)

                findings = store.process_chunk(source, size, signature, read_at, start_at_end=not from_start)
                if findings:
                    callback(findings)
                if once:
                    return
                time.sleep(interval_seconds)
        finally:
            if sftp is not None:
                sftp.close()
            client.close()
