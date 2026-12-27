from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class PluginInfo:
    file: str
    size_bytes: int
    name: str | None = None
    version: str | None = None
    main: str | None = None
    api_version: str | None = None
    depend: list[str] = field(default_factory=list)
    softdepend: list[str] = field(default_factory=list)
    paper_plugin_descriptor: bool = False
    sha256: str | None = None
    metadata_error: str | None = None


@dataclass
class DiscoveryResult:
    tool_version: str
    scan_mode: str
    scan_time_utc: str
    server_root: str
    java_version: str | None = None
    java_error: str | None = None
    java_detection_scope: str | None = None
    server_version: str | None = None
    server_software: str | None = None
    platform_info: str | None = None
    resource_info: str | None = None
    plugins: list[PluginInfo] = field(default_factory=list)
    skript_files: list[str] = field(default_factory=list)
    config_files: list[str] = field(default_factory=list)
    log_files: list[str] = field(default_factory=list)
    log_excerpt_file: str | None = None
    log_findings: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    files_examined: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
