import io
import json
import shutil
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from warriorland_ai_doctor.archive import build_report, _safe_archive_name
from warriorland_ai_doctor.config import ScanConfig, SSHConfig, load_config
from warriorland_ai_doctor.models import DiscoveryResult
from warriorland_ai_doctor.scanner import inspect_jar, summarize_log_errors
from warriorland_ai_doctor.ssh_discovery import _valid_remote_name, scan_sftp


class DiagnosticTests(unittest.TestCase):
    def test_log_lines_are_grouped(self):
        log = """[12:00:00 ERROR]: Could not load plugin Example
[12:00:01 ERROR]: Could not load plugin Example
[12:00:02 WARN]: A warning
[12:00:03 INFO]: Server started
"""
        findings = summarize_log_errors(log)
        self.assertEqual(len(findings), 2)
        self.assertEqual(findings[0]["level"], "ERROR")
        self.assertEqual(findings[0]["count"], 2)
        self.assertEqual(findings[1]["level"], "WARNING")

    def test_config_accepts_sftp_mode(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.toml"
            config_path.write_text('''[scan]\nmode="sftp"\nserver_root="/home/container"\n[ssh]\nhost="example.test"\nusername="tester"\n''', encoding="utf-8")
            config = load_config(config_path)
            self.assertEqual(config.scan.mode, "sftp")
            self.assertEqual(config.ssh.host, "example.test")

    def test_config_rejects_relative_remote_root(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.toml"
            config_path.write_text('''[scan]\nmode="sftp"\nserver_root="relative/server"\n[ssh]\nhost="example.test"\nusername="tester"\n''', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(config_path)

    def test_unsafe_archive_members_are_rejected(self):
        self.assertIsNone(_safe_archive_name("../outside.txt"))
        self.assertIsNone(_safe_archive_name("/absolute.txt"))
        self.assertEqual(_safe_archive_name("logs/latest.log"), "logs/latest.log")

    def test_sftp_names_must_be_single_path_segments(self):
        self.assertTrue(_valid_remote_name("plugin.jar"))
        self.assertFalse(_valid_remote_name("../plugin.jar"))
        self.assertFalse(_valid_remote_name("folder/plugin.jar"))

    def test_plugin_jar_metadata_and_hash(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            jar_path = Path(temp_dir) / "Example.jar"
            with zipfile.ZipFile(jar_path, "w") as archive:
                archive.writestr("plugin.yml", "name: Example\nversion: 1.2.3\nmain: org.example.Main\napi-version: '1.21'\ndepend:\n  - Vault\n")
            plugin = inspect_jar(jar_path, jar_path.name, jar_path.stat().st_size)
            self.assertEqual(plugin.name, "Example")
            self.assertEqual(plugin.version, "1.2.3")
            self.assertIn("Vault", plugin.depend)
            self.assertEqual(len(plugin.sha256 or ""), 64)

    def test_sftp_mode_never_executes_remote_commands(self):
        class FakeSFTP:
            def __init__(self, jar_path):
                self.jar_path = jar_path
                self.files = {
                    "/srv/minecraft/logs/latest.log": (
                        b"This server is running Purpur version 1.21.11-2500\n"
                        b"[12:00:00 ERROR]: synthetic failure\n"
                        b"[12:00:01 ERROR]: synthetic failure\n"
                    ),
                }
                self.entries = {
                    "/srv/minecraft/plugins": [
                        SimpleNamespace(filename="Demo.jar", st_mode=stat.S_IFREG, st_size=jar_path.stat().st_size),
                        SimpleNamespace(filename="config.yml", st_mode=stat.S_IFREG, st_size=40),
                    ],
                }

            def lstat(self, path):
                if path == "/srv/minecraft/plugins":
                    return SimpleNamespace(st_mode=stat.S_IFDIR, st_size=0)
                if path == "/srv/minecraft/logs/latest.log":
                    return SimpleNamespace(st_mode=stat.S_IFREG, st_size=len(self.files[path]))
                raise FileNotFoundError(path)

            def listdir_attr(self, path):
                return self.entries.get(path, [])

            def get(self, remote, local):
                shutil.copyfile(self.jar_path, local)

            def file(self, path, mode):
                return io.BytesIO(self.files[path])

            def close(self):
                pass

        class FakeClient:
            def __init__(self, sftp):
                self.sftp = sftp
                self.closed = False

            def open_sftp(self):
                return self.sftp

            def exec_command(self, *args, **kwargs):
                raise AssertionError("SFTP-only režim nesmí spouštět vzdálené příkazy")

            def close(self):
                self.closed = True

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            jar_path = root / "Demo.jar"
            with zipfile.ZipFile(jar_path, "w") as archive:
                archive.writestr("plugin.yml", "name: Demo\nversion: 1.0\nmain: demo.Main\n")
            fake_sftp = FakeSFTP(jar_path)
            fake_client = FakeClient(fake_sftp)
            config = ScanConfig(mode="sftp", server_root="/srv/minecraft", max_log_bytes=4096)
            ssh_config = SSHConfig(host="host.example", username="test")
            with patch("warriorland_ai_doctor.ssh_discovery._connect", return_value=fake_client):
                result, payloads = scan_sftp(config, ssh_config)
            self.assertEqual(result.server_software, "Purpur 1.21.11-2500")
            self.assertIsNone(result.java_version)
            self.assertEqual(result.plugins[0].name, "Demo")
            self.assertEqual(result.log_findings[0]["count"], 2)
            self.assertIn("logs/latest.log.redacted.txt", payloads)
            self.assertTrue(fake_client.closed)

    def test_report_contains_read_only_marker_and_findings(self):
        result = DiscoveryResult(
            tool_version="0.2.0", scan_mode="sftp", scan_time_utc="2026-12-27T00:00:00+00:00", server_root="/home/container",
            log_findings=[{"level": "ERROR", "count": 2, "example": "Example failure"}],
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = build_report(result, {"logs/latest.log.redacted.txt": b"safe"}, Path(temp_dir))
            with zipfile.ZipFile(path) as archive:
                self.assertIn("report.md", archive.namelist())
                self.assertIn("logs/latest.log.redacted.txt", archive.namelist())
                report = archive.read("report.md").decode("utf-8")
                manifest = json.loads(archive.read("manifest.json"))
                self.assertIn("pouze čtecím", report)
                self.assertTrue(manifest["read_only"])
                self.assertFalse(manifest["ai_api_used"])


if __name__ == "__main__":
    unittest.main()
