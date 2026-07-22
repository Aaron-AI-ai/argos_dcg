from __future__ import annotations

import base64
import json
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace

import pytest

from argos_dcg.cli import main as cli
from argos_dcg.domain.errors import ArgosError, ErrorCategory

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "default.toml"


def _ready_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ARGOS_ENVIRONMENT", "development")
    monkeypatch.setenv("ARGOS_ALLOW_DEVELOPMENT_AUTH", "true")
    monkeypatch.setenv("ARGOS_ENCRYPTION_KEY", base64.b64encode(bytes(range(32))).decode())
    monkeypatch.setenv("ARGOS_DATABASE_PATH", str(tmp_path / "cli.db"))


def _args(*values: str) -> Namespace:
    return cli.build_parser().parse_args(["--config", str(CONFIG), *values])


def test_cli_key_and_startup_assessment(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.run(_args("generate-key")) == 0
    assert len(base64.b64decode(capsys.readouterr().out.strip())) == 32
    monkeypatch.delenv("ARGOS_ENCRYPTION_KEY", raising=False)
    assert cli.run(_args("check-config")) == 2
    assessment = json.loads(capsys.readouterr().out)
    assert "encryption_key_missing" in assessment["reasons"]


def test_cli_database_commands_and_backup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _ready_environment(monkeypatch, tmp_path)
    assert cli.run(_args("migrate")) == 0
    assert json.loads(capsys.readouterr().out)["schema_version"] == 1
    assert cli.run(_args("health")) == 0
    assert json.loads(capsys.readouterr().out)["ready"] is True
    assert cli.run(_args("audit-verify")) == 0
    assert json.loads(capsys.readouterr().out)["verified"] is True

    explicit = tmp_path / "explicit.backup"
    assert cli.run(_args("backup", "--target", str(explicit))) == 0
    assert explicit.is_file()
    assert json.loads(capsys.readouterr().out)["backup"] == str(explicit)
    directory = tmp_path / "backups"
    directory.mkdir()
    assert cli.run(_args("backup", "--target-directory", str(directory))) == 0
    generated = Path(json.loads(capsys.readouterr().out)["backup"])
    assert generated.parent == directory and generated.is_file()

    assert cli.run(_args("retention", "--before", "2026-01-01T00:00:00Z")) == 0
    deleted = json.loads(capsys.readouterr().out)
    assert {"candles", "orderbooks", "tickers", "trades"} <= set(deleted)
    with pytest.raises(ValueError, match="timezone-aware"):
        cli.run(_args("retention", "--before", "2026-01-01T00:00:00"))


def test_cli_repository_requires_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ARGOS_ENCRYPTION_KEY", raising=False)
    with pytest.raises(ArgosError, match="encryption key"):
        cli.run(_args("health"))


@pytest.mark.parametrize(
    "error",
    (
        ArgosError(ErrorCategory.INVALID_INPUT, "safe failure"),
        ValueError("unsafe detail must not be rendered"),
    ),
)
def test_cli_main_maps_expected_failures_to_exit_one(
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
) -> None:
    parser = SimpleNamespace(parse_args=lambda: Namespace(command="health"))
    monkeypatch.setattr(cli, "build_parser", lambda: parser)

    def fail(_args: Namespace) -> int:
        raise error

    monkeypatch.setattr(cli, "run", fail)
    with pytest.raises(SystemExit) as captured:
        cli.main()
    assert captured.value.code == 1
