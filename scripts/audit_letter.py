#!/usr/bin/env python3
"""Heuristic audit for clichés, pressure, genericity, and unverifiable quotations."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


CLICHES = (
    "在这个特别的日子里",
    "在这特殊的日子里",
    "时光荏苒",
    "岁月如梭",
    "岁月如歌",
    "未来可期",
    "前程似锦",
    "一路繁花",
    "奔赴星辰大海",
    "眼里有光",
    "所有美好如期而至",
    "千言万语汇成一句",
    "感谢你一直以来的陪伴",
    "最好的年纪",
    "越来越好",
    "不负韶华",
)

PRESSURE_PHRASES = (
    "你一定要原谅我",
    "希望你能给我一次机会",
    "等你回复",
    "你必须",
    "不要离开我",
    "没有你我活不下去",
    "只要你还爱我",
    "如果你真的在乎我",
    "我做这一切都是为了你",
    "你应该明白",
)

AI_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("not_only_but_also", re.compile(r"不(?:仅|只是).{0,30}(?:更|还|而且|也是)")),
    ("three_wishes", re.compile(r"愿你[^。！？]{0,45}[。！？]\s*愿你[^。！？]{0,45}[。！？]\s*愿你")),
    ("abstract_superlative", re.compile(r"(?:最珍贵|最温暖|最美好|无可替代|独一无二).{0,12}(?:的人|存在|礼物)")),
    ("formulaic_transition", re.compile(r"(?:回首过去|展望未来|一路走来|值此之际)")),
)

SPECIFIC_MARKERS = (
    "那次",
    "那天",
    "还记得",
    "我记得",
    "有一次",
    "第一次",
    "去年",
    "凌晨",
    "教室",
    "车站",
    "厨房",
    "门口",
    "路上",
    "那本书",
    "那杯",
    "那场雨",
)

QUOTE_ATTRIBUTION = re.compile(r"(?:正如|就像).{0,24}(?:说过|写过|所说)|[—-]{2}\s*[\u4e00-\u9fffA-Za-z· .]{2,40}$", re.MULTILINE)


def read_text(text: str | None, input_path: str | None) -> str:
    if text is not None and input_path is not None:
        raise ValueError("Use only one of --text or --input")
    if input_path:
        return Path(input_path).read_text(encoding="utf-8")
    if text is not None:
        return text
    return sys.stdin.read()


def audit(text: str) -> dict[str, object]:
    compact = re.sub(r"\s+", "", text)
    cliches = [phrase for phrase in CLICHES if phrase in text]
    pressure = [phrase for phrase in PRESSURE_PHRASES if phrase in text]
    ai_signals = [name for name, pattern in AI_PATTERNS if pattern.search(text)]
    specificity = [marker for marker in SPECIFIC_MARKERS if marker in text]
    numeric_anchors = re.findall(r"(?<!\d)\d{1,4}(?:年|月|日|点|次|公里|分钟|小时|岁)", text)
    attributed_quote = bool(QUOTE_ATTRIBUTION.search(text))
    direct_quote_count = len(re.findall(r"[“\"]([^”\"]{4,120})[”\"]", text))
    repeated_wish_count = len(re.findall(r"愿你", text))

    warnings: list[dict[str, str]] = []
    if cliches:
        warnings.append({"type": "cliche", "message": "发现高频套话；优先改成双方可识别的细节。"})
    if pressure:
        warnings.append({"type": "social_pressure", "message": "发现可能索取原谅、回复或顺从的表达。"})
    if ai_signals:
        warnings.append({"type": "ai_style", "message": "发现常见 AI 排比、转折或抽象赞美结构。"})
    if len(compact) >= 80 and not specificity and not numeric_anchors:
        warnings.append({"type": "replaceability", "message": "缺少可识别的具体锚点，替换收信人后可能仍然成立。"})
    if attributed_quote or direct_quote_count:
        warnings.append({"type": "quote_verification", "message": "检测到引号或归属表达；确认对话原句来自用户，文学引文需核对作者、作品和原文。"})
    if repeated_wish_count >= 4:
        warnings.append({"type": "wish_repetition", "message": "“愿你”重复过多，可能形成模板式排比。"})

    score = 100
    score -= min(30, len(cliches) * 7)
    score -= min(36, len(pressure) * 12)
    score -= min(20, len(ai_signals) * 6)
    score -= 12 if any(item["type"] == "replaceability" for item in warnings) else 0
    score -= 5 if attributed_quote or direct_quote_count else 0
    score += min(6, len(specificity) * 2 + len(numeric_anchors))
    score = max(0, min(100, score))

    return {
        "character_count": len(compact),
        "heuristic_score": score,
        "score_note": "启发式分数不能验证事实、情感或用户声音，不能替代人工盲评。",
        "signals": {
            "cliches": cliches,
            "pressure_phrases": pressure,
            "ai_style_patterns": ai_signals,
            "specific_markers": specificity,
            "numeric_anchors": numeric_anchors,
            "direct_quote_count": direct_quote_count,
            "attribution_pattern": attributed_quote,
        },
        "warnings": warnings,
        "pass": not pressure and score >= 70,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run an offline heuristic audit on a private letter")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--text")
    source.add_argument("--input")
    parser.add_argument("--fail-on-warning", action="store_true")
    args = parser.parse_args()
    try:
        result = audit(read_text(args.text, args.input))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.fail_on_warning and result["warnings"]:
            return 2
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
