#!/usr/bin/env python3
"""Search original writing-structure cards without using private text or network access."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


DEFAULT_CARDS = Path(__file__).resolve().parent.parent / "references" / "writing-structure-cards.jsonl"

SYNONYMS: dict[str, tuple[str, ...]] = {
    "父母": ("爸妈", "家书", "支持", "长辈"),
    "爸妈": ("父母", "家书", "支持"),
    "老师": ("导师", "教师节", "毕业", "影响"),
    "朋友": ("友情", "同频", "陪伴", "问候"),
    "伴侣": ("爱情", "异地", "周年", "未来"),
    "异地": ("距离", "联系", "重逢", "坚持"),
    "生日": ("庆祝", "成长", "存在", "品质"),
    "感谢": ("支持", "影响", "陪伴", "小事"),
    "道歉": ("责任", "修复", "边界", "和解"),
    "和解": ("修复", "邀请", "疏远", "边界"),
    "安慰": ("慰问", "陪伴", "不施压", "困难"),
    "哀悼": ("失去", "慰问", "陪伴", "不施压"),
    "鼓励": ("努力", "困难", "希望", "下一步"),
    "毕业": ("成长", "前路", "告别", "老师"),
    "退休": ("新生活", "工作影响", "身份", "长辈"),
    "幽默": ("轻松", "玩笑", "日常", "认真"),
}


def normalize(value: str) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", value.lower())


def load_cards(path: Path) -> list[dict[str, Any]]:
    required = {
        "id",
        "name",
        "purpose",
        "beats",
        "themes",
        "relationships",
        "occasions",
        "tone",
        "question_prompt",
        "avoid",
        "original",
    }
    cards: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                card = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
            missing = sorted(required - set(card))
            if missing:
                raise ValueError(f"Card {card.get('id', line_number)} missing fields: {', '.join(missing)}")
            if card["original"] is not True:
                raise ValueError(f"Card {card['id']} must be marked original")
            for field in ("beats", "themes", "relationships", "occasions", "tone", "avoid"):
                if not isinstance(card[field], list) or not card[field]:
                    raise ValueError(f"Card {card['id']} field {field} must be a non-empty list")
            cards.append(card)
    ids = [card["id"] for card in cards]
    if len(ids) != len(set(ids)):
        raise ValueError("Structure cards contain duplicate ids")
    return cards


def query_terms(query: str) -> list[str]:
    raw_terms = [term for term in re.split(r"[\s,，、;/；]+", query.strip()) if term]
    expanded: list[str] = []
    for term in raw_terms:
        expanded.append(term)
        expanded.extend(SYNONYMS.get(term, ()))
    return list(dict.fromkeys(normalize(term) for term in expanded if normalize(term)))


def values(card: dict[str, Any], field: str) -> list[str]:
    value = card.get(field, [])
    return [str(item) for item in value] if isinstance(value, list) else [str(value)]


def score_card(card: dict[str, Any], terms: list[str]) -> tuple[float, list[str]]:
    fields = {
        "themes": (values(card, "themes"), 6.0),
        "relationships": (values(card, "relationships"), 5.0),
        "occasions": (values(card, "occasions"), 5.0),
        "tone": (values(card, "tone"), 3.0),
        "name": ([str(card["name"])], 2.0),
        "purpose": ([str(card["purpose"])], 1.5),
        "beats": (values(card, "beats"), 1.0),
    }
    score = 0.0
    reasons: list[str] = []
    for term in terms:
        for field, (field_values, weight) in fields.items():
            normalized_values = [normalize(value) for value in field_values]
            if any(term == value for value in normalized_values):
                score += weight
                reasons.append(f"{field}:{term}")
            elif any(term in value for value in normalized_values):
                score += weight * 0.6
                reasons.append(f"{field}~{term}")
    return score, list(dict.fromkeys(reasons))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Search the local original writing-structure cards")
    parser.add_argument("--query", help="Abstract themes only; do not include private information")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--cards", default=str(DEFAULT_CARDS))
    parser.add_argument("--validate-only", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        cards_path = Path(args.cards).expanduser().resolve()
        cards = load_cards(cards_path)
        if args.validate_only:
            print(
                json.dumps(
                    {"valid": True, "card_count": len(cards), "cards": str(cards_path)},
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        if not args.query:
            raise ValueError("--query is required unless --validate-only is used")
        if not 1 <= args.limit <= 20:
            raise ValueError("--limit must be between 1 and 20")
        terms = query_terms(args.query)
        if not terms:
            raise ValueError("Query contains no searchable terms")
        ranked: list[dict[str, Any]] = []
        for card in cards:
            score, reasons = score_card(card, terms)
            if score <= 0:
                continue
            result = dict(card)
            result["score"] = round(score, 2)
            result["match_reasons"] = reasons
            ranked.append(result)
        ranked.sort(key=lambda item: (-float(item["score"]), item["id"]))
        print(
            json.dumps(
                {"query_terms": terms, "result_count": min(len(ranked), args.limit), "results": ranked[: args.limit]},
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
