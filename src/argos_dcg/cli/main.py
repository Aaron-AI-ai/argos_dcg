"""Safe local maintenance CLI."""

from __future__ import annotations

import argparse
import json
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path

from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.domain.errors import ArgosError, ConfigurationError
from argos_dcg.observability.logging import configure_logging
from argos_dcg.security.crypto import AesGcmCipher
from argos_dcg.security.startup import StartupValidator
from argos_dcg.settings import AppSettings, load_settings

logger = logging.getLogger(__name__)


def _repository(settings: AppSettings) -> SQLiteRepository:
    if settings.encryption_key is None:
        raise ConfigurationError("encryption key is required for this command")
    cipher = AesGcmCipher.from_base64(
        settings.encryption_key.get_secret_value(),
        key_id=settings.security.encryption_key_id,
    )
    repository = SQLiteRepository(settings.storage.database_path, cipher)
    repository.initialize()
    return repository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Argos DCG maintenance")
    parser.add_argument("--config", type=Path, default=Path("config/default.toml"))
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("generate-key", help="print a new base64 AES-256 key once")
    subcommands.add_parser("check-config", help="validate safe startup requirements")
    subcommands.add_parser("migrate", help="apply and verify schema migrations")
    subcommands.add_parser("health", help="show database health without secrets")
    subcommands.add_parser("audit-verify", help="verify the hash-linked audit chain")
    backup = subcommands.add_parser("backup", help="create a new consistent backup file")
    backup_target = backup.add_mutually_exclusive_group(required=True)
    backup_target.add_argument("--target", type=Path)
    backup_target.add_argument("--target-directory", type=Path)
    retention = subcommands.add_parser("retention", help="delete eligible raw data")
    retention.add_argument("--before", required=True, help="aware ISO 8601 cutoff")
    return parser


def run(args: argparse.Namespace) -> int:
    if args.command == "generate-key":
        print(AesGcmCipher.generate_base64_key())
        return 0
    settings = load_settings(args.config)
    if args.command == "check-config":
        assessment = StartupValidator().validate(settings)
        print(assessment.model_dump_json())
        return 0 if assessment.ready else 2
    repository = _repository(settings)
    if args.command == "migrate":
        print(json.dumps({"schema_version": repository.schema_version()}))
    elif args.command == "health":
        print(json.dumps(repository.health_probe(), sort_keys=True))
    elif args.command == "audit-verify":
        verified, first_mismatch = repository.verify_audit()
        print(json.dumps({"verified": verified, "first_mismatch": first_mismatch}))
        return 0 if verified else 3
    elif args.command == "backup":
        target = args.target
        if args.target_directory is not None:
            timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            target = args.target_directory / f"argos-{timestamp}-{uuid.uuid4().hex[:8]}.backup"
        if target is None:
            raise ValueError("backup target is required")
        print(json.dumps({"backup": str(repository.backup(target))}))
    elif args.command == "retention":
        cutoff = datetime.fromisoformat(args.before.replace("Z", "+00:00"))
        if cutoff.tzinfo is None:
            raise ValueError("retention cutoff must be timezone-aware")
        print(json.dumps(repository.prune_raw(cutoff=cutoff.astimezone(UTC)), sort_keys=True))
    return 0


def main() -> None:
    configure_logging(service="maintenance")
    args = build_parser().parse_args()
    try:
        raise SystemExit(run(args))
    except ArgosError as error:
        logger.error(
            error.safe_message,
            extra={"safe_context": {"error_category": error.category.value}},
        )
        raise SystemExit(1) from None
    except (OSError, ValueError) as error:
        logger.error(
            "maintenance command failed",
            extra={"safe_context": {"type": type(error).__name__}},
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
