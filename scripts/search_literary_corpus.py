#!/usr/bin/env python3
"""Search the bundled public-domain literary seed corpus without network access."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


DEFAULT_CORPUS = Path(__file__).resolve().parent.parent / "references" / "literary-seed.jsonl"

SYNONYMS: dict[str, tuple[str, ...]] = {
    "生日": ("庆祝", "生命", "成长", "珍惜"),
    "毕业": ("告别", "成长", "前途", "新开始"),
    "退休": ("长辈", "新阶段", "年龄", "生命力"),
    "朋友": ("友情", "知己", "相知", "同行"),
    "友情": ("朋友", "知己", "相知", "陪伴"),
    "爱情": ("伴侣", "亲密", "长久", "思念"),
    "家人": ("亲情", "陪伴", "归属", "共同时间"),
    "父母": ("家人", "亲情", "养育", "支持"),
    "长辈": ("家人", "年龄", "照护", "退休"),
    "老师": ("师友", "学习", "引路", "毕业"),
    "兄弟姐妹": ("家人", "故乡", "异地", "共同时间"),
    "感谢": ("珍惜", "回赠", "陪伴", "互助"),
    "道歉": ("遗憾", "边界", "克制", "不施压"),
    "和解": ("修复", "边界", "不施压", "新开始"),
    "告别": ("离别", "前路", "异地", "珍惜"),
    "安慰": ("陪伴", "接纳", "困难", "不施压"),
    "哀悼": ("失去", "回忆", "无常", "克制"),
    "鼓励": ("成长", "韧性", "行动", "希望"),
    "慰问": ("安慰", "陪伴", "失去", "不施压"),
    "轻松": ("日常", "朋友", "笑声", "问候"),
    "异地": ("思念", "共同时间", "距离", "重逢"),
    "克制": ("含蓄", "留白", "沉静", "不施压"),
    "浪漫": ("爱情", "亲密", "温柔", "诗意"),
}


def normalize(value: str) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", value.lower())


def load_corpus(path: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
            required = {"id", "author", "work", "text", "themes", "verification_status", "public_domain"}
            missing = sorted(required - set(entry))
            if missing:
                raise ValueError(f"Entry {entry.get('id', line_number)} missing fields: {', '.join(missing)}")
            if entry["verification_status"] != "verified" or entry["public_domain"] is not True:
                continue
            entries.append(entry)
    ids = [entry["id"] for entry in entries]
    if len(ids) != len(set(ids)):
        raise ValueError("Corpus contains duplicate ids")
    return entries


def query_terms(query: str) -> list[str]:
    raw_terms = [term for term in re.split(r"[\s,，、;/；]+", query.strip()) if term]
    expanded: list[str] = []
    for term in raw_terms:
        expanded.append(term)
        expanded.extend(SYNONYMS.get(term, ()))
    return list(dict.fromkeys(normalize(term) for term in expanded if normalize(term)))


def list_values(entry: dict[str, Any], field: str) -> list[str]:
    value = entry.get(field, [])
    return value if isinstance(value, list) else [str(value)]


def score_entry(entry: dict[str, Any], terms: list[str], include_high_cliche: bool) -> tuple[float, list[str]]:
    fields = {
        "themes": (list_values(entry, "themes"), 6.0),
        "relationships": (list_values(entry, "relationships"), 5.0),
        "occasions": (list_values(entry, "occasions"), 5.0),
        "tone": (list_values(entry, "tone"), 3.0),
        "text": ([str(entry.get("text", ""))], 1.5),
        "adaptation_note": ([str(entry.get("adaptation_note", ""))], 1.5),
        "caution": ([str(entry.get("caution", ""))], 0.5),
    }
    score = 0.0
    reasons: list[str] = []
    for term in terms:
        for field, (values, weight) in fields.items():
            normalized_values = [normalize(value) for value in values]
            if any(term == value for value in normalized_values):
                score += weight
                reasons.append(f"{field}:{term}")
            elif any(term in value for value in normalized_values):
                score += weight * 0.6
                reasons.append(f"{field}~{term}")
    risk = entry.get("cliche_risk", "low")
    if risk == "high" and not include_high_cliche:
        score -= 2.5
    elif risk == "medium":
        score -= 0.5
    return score, list(dict.fromkeys(reasons))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Search the local literary seed corpus")
    parser.add_argument("--query", help="Abstract themes only; do not include private information")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--corpus", default=str(DEFAULT_CORPUS))
    parser.add_argument("--include-high-cliche", action="store_true")
    parser.add_argument("--validate-only", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        corpus_path = Path(args.corpus).expanduser().resolve()
        entries = load_corpus(corpus_path)
        if args.validate_only:
            print(json.dumps({"valid": True, "entry_count": len(entries), "corpus": str(corpus_path)}, ensure_ascii=False, indent=2))
            return 0
        if not args.query:
            raise ValueError("--query is required unless --validate-only is used")
        if not 1 <= args.limit <= 20:
            raise ValueError("--limit must be between 1 and 20")
        terms = query_terms(args.query)
        if not terms:
            raise ValueError("Query contains no searchable terms")
        ranked: list[dict[str, Any]] = []
        for entry in entries:
            score, reasons = score_entry(entry, terms, args.include_high_cliche)
            if score <= 0:
                continue
            result = dict(entry)
            result["score"] = round(score, 2)
            result["match_reasons"] = reasons
            ranked.append(result)
        ranked.sort(key=lambda item: (-float(item["score"]), item.get("cliche_risk", "low"), item["id"]))
        print(
            json.dumps(
                {
                    "query_terms": terms,
                    "result_count": min(len(ranked), args.limit),
                    "results": ranked[: args.limit],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
