#!/usr/bin/env python3
"""Offline scanner and redactor for common sensitive-data patterns.

This utility deliberately does not attempt to infer identity or personality. It catches
high-confidence patterns that should rarely appear in a private-letter workflow.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Rule:
    category: str
    risk: str
    replacement: str
    pattern: re.Pattern[str]
    priority: int


RULES: tuple[Rule, ...] = (
    Rule(
        "credential_or_secret",
        "critical",
        "[SECRET]",
        re.compile(
            r"(?i)(?:\bsk-[a-z0-9_-]{16,}\b|\b(?:api[_ -]?key|access[_ -]?token|"
            r"bearer[_ -]?token|password|密码|验证码)\s*[:=：]\s*[^\s,，;；]{6,}|"
            r"\bbearer\s+[a-z0-9._~+/-]{16,})"
        ),
        100,
    ),
    Rule(
        "cn_identity_number",
        "critical",
        "[CN_ID]",
        re.compile(r"(?<!\d)\d{6}(?:18|19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[0-9Xx](?!\d)"),
        95,
    ),
    Rule(
        "bank_card_like_number",
        "critical",
        "[CARD_NUMBER]",
        re.compile(r"(?<!\d)(?:\d[ -]?){15,18}\d(?!\d)"),
        90,
    ),
    Rule(
        "email",
        "high",
        "[EMAIL]",
        re.compile(r"(?i)(?<![\w.+-])[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+(?![\w.-])"),
        80,
    ),
    Rule(
        "mainland_cn_phone",
        "high",
        "[PHONE]",
        re.compile(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)"),
        80,
    ),
    Rule(
        "international_phone_like",
        "high",
        "[PHONE]",
        re.compile(r"(?<!\w)\+\d{1,3}[ -]?(?:\d[ -]?){7,13}\d(?!\w)"),
        70,
    ),
    Rule(
        "wechat_or_messaging_id",
        "high",
        "[MESSAGING_ID]",
        re.compile(r"(?i)(?:微信(?:号|ID)?|wechat(?:\s*id)?|telegram|whatsapp)\s*[:：=]\s*[a-z0-9_-]{5,}"),
        65,
    ),
    Rule(
        "labeled_birth_date",
        "high",
        "[BIRTH_DATE]",
        re.compile(r"(?i)(?:出生日期|生日|date of birth|dob)\s*[:：=]\s*(?:19|20)\d{2}[-/.年](?:0?[1-9]|1[0-2])[-/.月](?:0?[1-9]|[12]\d|3[01])日?"),
        60,
    ),
    Rule(
        "labeled_real_name",
        "moderate",
        "[NAME]",
        re.compile(r"(?i)(?:真实姓名|姓名|full name|legal name)\s*[:：=]\s*[\u4e00-\u9fff·]{2,12}|(?:full name|legal name)\s*[:=]\s*[A-Z][A-Za-z' -]{2,40}"),
        55,
    ),
    Rule(
        "precise_address_like",
        "high",
        "[ADDRESS]",
        re.compile(
            r"(?:北京市|上海市|天津市|重庆市|[\u4e00-\u9fff]{2,8}(?:省|自治区|特别行政区))?"
            r"[\u4e00-\u9fff]{2,10}(?:市|区|县)[\u4e00-\u9fff0-9]{2,30}"
            r"(?:路|街|道|巷|弄|小区|大厦|号楼|栋)\s*\d{1,5}(?:号|室|层|单元)?"
        ),
        50,
    ),
)


def read_text(text: str | None, input_path: str | None) -> str:
    if text is not None and input_path is not None:
        raise ValueError("Use only one of --text or --input")
    if input_path is not None:
        return Path(input_path).read_text(encoding="utf-8")
    if text is not None:
        return text
    return sys.stdin.read()


def line_and_column(text: str, offset: int) -> tuple[int, int]:
    line = text.count("\n", 0, offset) + 1
    previous_newline = text.rfind("\n", 0, offset)
    column = offset + 1 if previous_newline < 0 else offset - previous_newline
    return line, column


def scan_text(text: str) -> list[dict[str, object]]:
    candidates: list[tuple[int, int, Rule]] = []
    for rule in RULES:
        for match in rule.pattern.finditer(text):
            candidates.append((match.start(), match.end(), rule))

    candidates.sort(key=lambda item: (item[0], -item[2].priority, -(item[1] - item[0])))
    selected: list[tuple[int, int, Rule]] = []
    for start, end, rule in candidates:
        if any(not (end <= kept_start or start >= kept_end) for kept_start, kept_end, _ in selected):
            continue
        selected.append((start, end, rule))

    findings: list[dict[str, object]] = []
    for start, end, rule in sorted(selected, key=lambda item: item[0]):
        line, column = line_and_column(text, start)
        findings.append(
            {
                "category": rule.category,
                "risk": rule.risk,
                "line": line,
                "column": column,
                "start": start,
                "end": end,
                "preview": rule.replacement,
            }
        )
    return findings


def redact_text(text: str, findings: Iterable[dict[str, object]]) -> str:
    rule_by_category = {rule.category: rule for rule in RULES}
    redacted = text
    ordered = sorted(findings, key=lambda item: int(item["start"]), reverse=True)
    for finding in ordered:
        start = int(finding["start"])
        end = int(finding["end"])
        category = str(finding["category"])
        replacement = rule_by_category[category].replacement
        redacted = redacted[:start] + replacement + redacted[end:]
    return redacted


def write_private(path_string: str, content: str, force: bool) -> None:
    output = Path(path_string).expanduser()
    if output.exists() and not force:
        raise FileExistsError(f"Refusing to overwrite existing file: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    try:
        os.chmod(output, 0o600)
    except OSError:
        pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Scan or redact common sensitive-data patterns offline")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("scan", "redact"):
        sub = subparsers.add_parser(command)
        source = sub.add_mutually_exclusive_group()
        source.add_argument("--text")
        source.add_argument("--input")
        sub.add_argument("--output", help="Write result to a new local file")
        sub.add_argument("--force", action="store_true", help="Allow overwriting --output")
        sub.add_argument("--fail-on-findings", action="store_true")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        text = read_text(args.text, args.input)
        findings = scan_text(text)
        if args.command == "scan":
            result = json.dumps(
                {"finding_count": len(findings), "findings": findings},
                ensure_ascii=False,
                indent=2,
            )
        else:
            result = redact_text(text, findings)

        if args.output:
            write_private(args.output, result + ("\n" if not result.endswith("\n") else ""), args.force)
        else:
            print(result)
        if args.fail_on_findings and findings:
            return 2
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
