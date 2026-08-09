#!/usr/bin/env python3
"""Consent-gated, minimal local relationship-card storage.

The storage format is deliberately simple and portable. It tightens local permissions and
uses opaque filenames, but it is not encryption at rest. Never store high-sensitivity data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from privacy_guard import scan_text


SCHEMA_VERSION = "1.0"
ALLOWED_FIELDS = {
    "relationship_type",
    "address_terms",
    "closeness",
    "power_dynamic",
    "voice_preferences",
    "shared_memories",
    "boundaries",
    "literary_preferences",
    "notes",
}
VOICE_FIELDS = {"tone", "sentence_style", "common_phrases", "avoid"}
LITERARY_FIELDS = {"themes", "avoid"}
FORGETTABLE_LIST_FIELDS = {"address_terms", "shared_memories", "boundaries", "notes"}


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def card_id(alias: str) -> str:
    return hashlib.sha256(alias.encode("utf-8")).hexdigest()[:24]


def card_path(data_dir: Path, alias: str) -> Path:
    return data_dir / f"card-{card_id(alias)}.json"


def validate_alias(alias: str) -> list[str]:
    errors: list[str] = []
    if not alias.strip():
        errors.append("alias cannot be empty")
    if len(alias) > 40:
        errors.append("alias must be at most 40 characters")
    if any(character in alias for character in ("/", "\\", "\x00")):
        errors.append("alias cannot contain path separators")
    findings = scan_text(alias)
    if findings:
        errors.append("alias contains sensitive-data patterns; use a non-identifying nickname")
    return errors


def validate_string(value: Any, field: str, maximum: int = 300) -> list[str]:
    if not isinstance(value, str):
        return [f"{field} must be a string"]
    if len(value) > maximum:
        return [f"{field} must be at most {maximum} characters"]
    return []


def validate_string_list(value: Any, field: str, maximum_items: int = 20, maximum_length: int = 200) -> list[str]:
    if not isinstance(value, list):
        return [f"{field} must be a list"]
    errors: list[str] = []
    if len(value) > maximum_items:
        errors.append(f"{field} must contain at most {maximum_items} items")
    for index, item in enumerate(value):
        errors.extend(validate_string(item, f"{field}[{index}]", maximum_length))
    return errors


def validate_preferences(value: Any, field: str, allowed: set[str]) -> list[str]:
    if not isinstance(value, dict):
        return [f"{field} must be an object"]
    errors: list[str] = []
    unknown = sorted(set(value) - allowed)
    if unknown:
        errors.append(f"{field} contains unsupported fields: {', '.join(unknown)}")
    for key, item in value.items():
        full_name = f"{field}.{key}"
        if key == "sentence_style":
            errors.extend(validate_string(item, full_name, 300))
        else:
            errors.extend(validate_string_list(item, full_name, maximum_items=12, maximum_length=120))
    return errors


def validate_memories(value: Any) -> list[str]:
    if not isinstance(value, list):
        return ["shared_memories must be a list"]
    errors: list[str] = []
    if len(value) > 20:
        errors.append("shared_memories must contain at most 20 items")
    for index, memory in enumerate(value):
        prefix = f"shared_memories[{index}]"
        if not isinstance(memory, dict):
            errors.append(f"{prefix} must be an object")
            continue
        unknown = sorted(set(memory) - {"summary", "sensitivity", "confirmed"})
        if unknown:
            errors.append(f"{prefix} contains unsupported fields: {', '.join(unknown)}")
        errors.extend(validate_string(memory.get("summary"), f"{prefix}.summary", 300))
        if memory.get("sensitivity") not in {"low", "moderate"}:
            errors.append(f"{prefix}.sensitivity must be low or moderate")
        if memory.get("confirmed") is not True:
            errors.append(f"{prefix}.confirmed must be true")
    return errors


def validate_card_data(data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["card input must be a JSON object"]
    errors: list[str] = []
    unknown = sorted(set(data) - ALLOWED_FIELDS)
    if unknown:
        errors.append(f"unsupported fields: {', '.join(unknown)}")

    for field in ("relationship_type", "closeness", "power_dynamic"):
        if field in data:
            errors.extend(validate_string(data[field], field, 200))
    if "address_terms" in data:
        errors.extend(validate_string_list(data["address_terms"], "address_terms", 8, 80))
    if "boundaries" in data:
        errors.extend(validate_string_list(data["boundaries"], "boundaries", 20, 240))
    if "notes" in data:
        errors.extend(validate_string_list(data["notes"], "notes", 20, 240))
    if "voice_preferences" in data:
        errors.extend(validate_preferences(data["voice_preferences"], "voice_preferences", VOICE_FIELDS))
    if "literary_preferences" in data:
        errors.extend(validate_preferences(data["literary_preferences"], "literary_preferences", LITERARY_FIELDS))
    if "shared_memories" in data:
        errors.extend(validate_memories(data["shared_memories"]))

    serialized = json.dumps(data, ensure_ascii=False)
    findings = scan_text(serialized)
    if findings:
        categories = sorted({str(finding["category"]) for finding in findings})
        errors.append("card contains sensitive-data patterns: " + ", ".join(categories))
    return errors


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_data_dir(raw_path: str) -> Path:
    path = Path(raw_path).expanduser().resolve()
    if path == Path(path.anchor):
        raise ValueError("data directory cannot be a filesystem root")
    return path


def prepare_data_dir(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(data_dir, 0o700)
    except OSError:
        pass

    ignore_file = data_dir / ".gitignore"
    required_rule = "card-*.json"
    if not ignore_file.exists():
        ignore_file.write_text("*\n!.gitignore\n", encoding="utf-8")
    else:
        ignore_text = ignore_file.read_text(encoding="utf-8")
        ignore_lines = {line.strip() for line in ignore_text.splitlines() if line.strip() and not line.lstrip().startswith("#")}
        if "*" not in ignore_lines and required_rule not in ignore_lines:
            raise ValueError(f"Existing {ignore_file} does not ignore relationship cards")
    try:
        os.chmod(ignore_file, 0o600)
    except OSError:
        pass


def write_atomic(path: Path, data: dict[str, Any]) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    descriptor, temporary_name = tempfile.mkstemp(prefix=".card-", suffix=".tmp", dir=path.parent)
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary_path, 0o600)
        os.replace(temporary_path, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def load_card(data_dir: Path, alias: str) -> tuple[Path, dict[str, Any]]:
    path = card_path(data_dir, alias)
    if not path.exists():
        raise FileNotFoundError(f"No relationship card found for alias: {alias}")
    data = load_json(path)
    if data.get("card_id") != card_id(alias):
        raise ValueError("Card id does not match alias")
    return path, data


def save_command(args: argparse.Namespace) -> dict[str, Any]:
    alias_errors = validate_alias(args.alias)
    data = load_json(Path(args.input).expanduser())
    errors = alias_errors + validate_card_data(data)
    if errors:
        raise ValueError("; ".join(errors))

    data_dir = resolve_data_dir(args.data_dir)
    path = card_path(data_dir, args.alias)
    action = "update" if path.exists() else "create"
    preview = {
        "action": action,
        "alias": args.alias,
        "card_id": card_id(args.alias),
        "path": str(path),
        "fields": data,
        "encrypted_at_rest": False,
        "warning": "Local permission hardening is not encryption. Do not store high-sensitivity data.",
    }
    if not args.confirm:
        return {"saved": False, "confirmation_required": True, "preview": preview}

    prepare_data_dir(data_dir)
    existing_created_at = now_utc()
    if path.exists():
        existing = load_json(path)
        existing_created_at = str(existing.get("created_at", existing_created_at))
    stored = {
        "schema_version": SCHEMA_VERSION,
        "card_id": card_id(args.alias),
        "alias": args.alias,
        "created_at": existing_created_at,
        "updated_at": now_utc(),
        **data,
    }
    write_atomic(path, stored)
    return {"saved": True, "action": action, "path": str(path), "card_id": stored["card_id"]}


def show_command(args: argparse.Namespace) -> dict[str, Any]:
    data_dir = resolve_data_dir(args.data_dir)
    path, data = load_card(data_dir, args.alias)
    return {"path": str(path), "card": data, "encrypted_at_rest": False}


def list_command(args: argparse.Namespace) -> dict[str, Any]:
    data_dir = resolve_data_dir(args.data_dir)
    if not data_dir.exists():
        return {"data_dir": str(data_dir), "card_count": 0, "cards": []}
    cards: list[dict[str, Any]] = []
    for path in sorted(data_dir.glob("card-*.json")):
        try:
            data = load_json(path)
            cards.append(
                {
                    "alias": data.get("alias", "[unreadable]"),
                    "card_id": data.get("card_id"),
                    "updated_at": data.get("updated_at"),
                    "path": str(path),
                }
            )
        except (OSError, json.JSONDecodeError):
            cards.append({"alias": "[unreadable]", "path": str(path), "error": "invalid card"})
    return {"data_dir": str(data_dir), "card_count": len(cards), "cards": cards}


def delete_command(args: argparse.Namespace) -> dict[str, Any]:
    alias_errors = validate_alias(args.alias)
    if alias_errors:
        raise ValueError("; ".join(alias_errors))
    data_dir = resolve_data_dir(args.data_dir)
    path, data = load_card(data_dir, args.alias)
    preview = {"alias": data.get("alias"), "card_id": data.get("card_id"), "path": str(path)}
    if not args.confirm:
        return {"deleted": False, "confirmation_required": True, "preview": preview}
    path.unlink()
    return {"deleted": True, **preview, "recoverable_by_script": False}


def forget_command(args: argparse.Namespace) -> dict[str, Any]:
    if args.field not in FORGETTABLE_LIST_FIELDS:
        raise ValueError("field must be one of: " + ", ".join(sorted(FORGETTABLE_LIST_FIELDS)))
    if args.index < 0:
        raise ValueError("index must be zero or greater")
    data_dir = resolve_data_dir(args.data_dir)
    path, data = load_card(data_dir, args.alias)
    values = data.get(args.field)
    if not isinstance(values, list):
        raise ValueError(f"{args.field} is not present as a list")
    if args.index >= len(values):
        raise ValueError(f"index {args.index} is outside {args.field} (length {len(values)})")
    preview = {
        "alias": args.alias,
        "field": args.field,
        "index": args.index,
        "value_preview": "[MEMORY]" if args.field == "shared_memories" else "[VALUE]",
        "path": str(path),
    }
    if not args.confirm:
        return {"forgotten": False, "confirmation_required": True, "preview": preview}
    del values[args.index]
    data[args.field] = values
    data["updated_at"] = now_utc()
    write_atomic(path, data)
    return {"forgotten": True, **preview, "recoverable_by_script": False}


def add_data_dir(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--data-dir", required=True, help="Explicit user-approved local directory")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage minimal local relationship cards")
    subparsers = parser.add_subparsers(dest="command", required=True)

    save = subparsers.add_parser("save")
    save.add_argument("--alias", required=True)
    save.add_argument("--input", required=True, help="JSON file containing only allowed user-confirmed fields")
    save.add_argument("--confirm", action="store_true", help="Confirm the displayed save operation")
    add_data_dir(save)

    show = subparsers.add_parser("show")
    show.add_argument("--alias", required=True)
    add_data_dir(show)

    listing = subparsers.add_parser("list")
    add_data_dir(listing)

    delete = subparsers.add_parser("delete")
    delete.add_argument("--alias", required=True)
    delete.add_argument("--confirm", action="store_true")
    add_data_dir(delete)

    forget = subparsers.add_parser("forget")
    forget.add_argument("--alias", required=True)
    forget.add_argument("--field", required=True)
    forget.add_argument("--index", required=True, type=int)
    forget.add_argument("--confirm", action="store_true")
    add_data_dir(forget)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    commands = {
        "save": save_command,
        "show": show_command,
        "list": list_command,
        "delete": delete_command,
        "forget": forget_command,
    }
    try:
        result = commands[args.command](args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
