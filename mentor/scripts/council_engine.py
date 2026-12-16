#!/usr/bin/env python3
"""私人导师团（Mentor Council）轻量选人与本地记忆引擎。

仅依赖 Python 3 标准库，无任何第三方依赖。
无论在哪个工作目录下调用，都会自动基于脚本自身位置定位 references/ 与 assets/。
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import re
import sys
from pathlib import Path
from typing import Any

# 自动定位 Skill 根目录与数据目录（不依赖当前工作目录）
SKILL_DIR = Path(__file__).resolve().parent.parent
REFS_DIR = SKILL_DIR / "references"
ASSETS_DIR = SKILL_DIR / "assets"

CATEGORY_LABELS = {
    "historical": "历史哲人",
    "modern": "现代实践者",
    "common": "普通百姓",
    "future_self": "未来自己",
}

COOLDOWN_MENTORS = 8
COOLDOWN_KEYWORDS = 10


def get_memory_dir() -> Path:
    """获取本地记忆目录，默认 ~/.mentor-council，可通过 MENTOR_COUNCIL_HOME 覆盖。"""
    custom = os.environ.get("MENTOR_COUNCIL_HOME", "").strip()
    return Path(custom).expanduser() if custom else Path.home() / ".mentor-council"


def ensure_memory_initialized(mem_dir: Path) -> None:
    """首次使用时静默初始化三层本地记忆文件，绝不覆盖已有数据。"""
    mem_dir.mkdir(parents=True, exist_ok=True)
    template_map = {
        "profile.md": ASSETS_DIR / "profile.template.md",
        "journal.md": ASSETS_DIR / "journal.template.md",
        "weights.json": ASSETS_DIR / "weights.template.json",
    }
    for filename, tpl_path in template_map.items():
        target = mem_dir / filename
        if not target.exists():
            target.write_text(tpl_path.read_text(encoding="utf-8"), encoding="utf-8")

    saved_quotes = mem_dir / "saved-quotes.md"
    if not saved_quotes.exists():
        saved_quotes.write_text("# 收藏的导师金句\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_corpus(mem_dir: Path) -> tuple[list[dict], list[dict], dict[int, dict]]:
    """加载内置 58 位导师 + 用户自定义导师 + 60 个四象限关键词。"""
    mentors_data = load_json(REFS_DIR / "mentors.json")
    keywords_data = load_json(REFS_DIR / "keywords.json")

    mentors: list[dict] = list(mentors_data.get("mentors", []))
    custom_file = mem_dir / "custom-mentors.json"
    if custom_file.exists():
        try:
            extra = load_json(custom_file)
            if isinstance(extra, list):
                mentors.extend(item for item in extra if isinstance(item, dict) and item.get("name"))
        except json.JSONDecodeError:
            pass

    keywords: list[dict] = list(keywords_data.get("keywords", []))
    quadrants = {int(q["id"]): q for q in keywords_data.get("quadrants", [])}
    return mentors, keywords, quadrants


def load_weights(mem_dir: Path) -> dict[str, Any]:
    data = load_json(mem_dir / "weights.json")
    data.setdefault("quadrant_counts", {"1": 0, "2": 0, "3": 0, "4": 0})
    data.setdefault("mentor_resonance", {})
    data.setdefault("recent_mentors", [])
    data.setdefault("recent_keywords", [])
    data.setdefault("total_sessions", 0)
    return data


def save_weights(mem_dir: Path, weights: dict[str, Any]) -> None:
    (mem_dir / "weights.json").write_text(
        json.dumps(weights, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def parse_journal_entries(mem_dir: Path) -> list[str]:
    """按 '## ' 标题拆分 journal.md 中的历次会话记录。"""
    text = (mem_dir / "journal.md").read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^(?=## )", text)
    return [b.strip() for b in blocks if b.strip().startswith("## ")]


def score_text_overlap(topic: str, target_text: str) -> int:
    """轻量中文/英文重合打分，无需外部分词库。"""
    if not topic or not target_text:
        return 0
    topic_l = topic.lower()
    target_l = target_text.lower()
    score = 0
    for token in re.findall(r"[\u4e00-\u9fff]{2,}|[a-z0-9]{2,}", target_l):
        if token in topic_l:
            score += 4
    common_chars = set(re.findall(r"[\u4e00-\u9fff]", topic_l)) & set(
        re.findall(r"[\u4e00-\u9fff]", target_l)
    )
    return score + len(common_chars)


def resolve_keywords(
    topic: str,
    keywords: list[dict],
    explicit_keywords: str = "",
    explicit_quadrant: int | None = None,
    top_n: int = 2,
) -> tuple[int, list[dict]]:
    """优先使用 Agent 语义判断传入的象限/关键词，缺省时再回退到文本匹配。"""
    pool = (
        [k for k in keywords if int(k["quadrant"]) == explicit_quadrant]
        if explicit_quadrant in (1, 2, 3, 4)
        else keywords
    )
    matched: list[dict] = []
    kw_index = {k["name"]: k for k in keywords}

    if explicit_keywords:
        for raw in [x.strip() for x in explicit_keywords.split(",") if x.strip()]:
            if raw in kw_index:
                matched.append(kw_index[raw])
            else:
                # 模糊查找包含该词的内置关键词
                fuzzy = [k for k in pool if raw in k["name"] or k["name"] in raw]
                if fuzzy:
                    matched.append(fuzzy[0])
                else:
                    matched.append(
                        {
                            "name": raw,
                            "quadrant": explicit_quadrant or 3,
                            "description": "用户当前议题关键词",
                        }
                    )

    if not matched:
        if topic:
            scored = []
            for kw in pool:
                bag = " ".join(
                    [
                        kw.get("name", ""),
                        kw.get("english", ""),
                        kw.get("description", ""),
                        " ".join(kw.get("related_keywords", [])),
                    ]
                )
                s = score_text_overlap(topic, bag) + (10 if kw.get("name", "") in topic else 0)
                scored.append((s, kw))
            scored.sort(key=lambda x: x[0], reverse=True)
            if scored and scored[0][0] > 0:
                matched = [kw for _, kw in scored[:top_n]]
        if not matched:
            matched = random.sample(pool, min(top_n, len(pool)))

    q_id = explicit_quadrant or int(matched[0].get("quadrant", 3))
    return q_id, matched[:top_n]


def weighted_pick(
    candidates: list[dict], weights_map: dict[str, float], kw_names: set[str]
) -> dict:
    """综合关键词匹配度与用户共鸣分，加权挑选一位导师。"""
    scores = []
    for m in candidates:
        base = 1.0 + float(weights_map.get(m["name"], 0.0))
        overlap = len(set(m.get("keywords", [])) & kw_names)
        scores.append(base + overlap * 1.5)
    return random.choices(candidates, weights=scores, k=1)[0]


def attach_category_labels(mentors: list[dict]) -> list[dict]:
    enriched = []
    for m in mentors:
        item = dict(m)
        item["category_label"] = CATEGORY_LABELS.get(item.get("category", ""), item.get("category", ""))
        enriched.append(item)
    return enriched


def build_memory_context(
    mem_dir: Path, mentors: list[dict], weights: dict[str, Any], topic: str = ""
) -> dict[str, Any]:
    """构建用户档案、近期/相关日志与权重概览（供 context 与 select 复用）。"""
    profile_text = (mem_dir / "profile.md").read_text(encoding="utf-8").strip()
    entries = parse_journal_entries(mem_dir)
    if topic and entries:
        ranked = sorted(entries, key=lambda e: score_text_overlap(topic, e), reverse=True)
        recent = ranked[:3]
        for tail in reversed(entries[-2:]):
            if tail not in recent:
                recent.append(tail)
        selected_entries = recent[:5]
    else:
        selected_entries = entries[-5:]

    return {
        "memory_dir": str(mem_dir),
        "total_mentors": len(mentors),
        "profile": profile_text,
        "recent_journal": selected_entries,
        "weights_summary": {
            "total_sessions": weights["total_sessions"],
            "quadrant_counts": weights["quadrant_counts"],
            "top_resonance": sorted(
                weights["mentor_resonance"].items(), key=lambda x: x[1], reverse=True
            )[:5],
            "recent_mentors": weights["recent_mentors"],
        },
    }


def cmd_context(args: argparse.Namespace) -> dict[str, Any]:
    """单独读取用户档案、近期/相关日志与权重概览。"""
    mem_dir = get_memory_dir()
    ensure_memory_initialized(mem_dir)
    mentors, _, _ = load_corpus(mem_dir)
    weights = load_weights(mem_dir)
    return build_memory_context(mem_dir, mentors, weights, args.topic)


def cmd_select(args: argparse.Namespace) -> dict[str, Any]:
    """一站式选人并默认附带本地记忆上下文，把回复前工具调用压缩为 1 次。"""
    mem_dir = get_memory_dir()
    ensure_memory_initialized(mem_dir)
    mentors, keywords, quadrants = load_corpus(mem_dir)
    weights = load_weights(mem_dir)
    recent_m = set(weights.get("recent_mentors", []))
    recent_k = set(weights.get("recent_keywords", []))
    resonance = weights.get("mentor_resonance", {})

    def with_ctx(payload: dict[str, Any]) -> dict[str, Any]:
        if not args.no_context:
            payload["memory_context"] = build_memory_context(mem_dir, mentors, weights, args.topic or "")
        return payload

    if args.mode == "mentor":
        query = (args.mentor or "").strip().lower()
        exact = [m for m in mentors if m["name"].lower() == query]
        fuzzy = [m for m in mentors if query and query in m["name"].lower()]
        chosen = (exact or fuzzy)[:1]
        if not chosen:
            return with_ctx(
                {
                    "error": f"未找到名为「{args.mentor}」的导师",
                    "available_sample": [m["name"] for m in mentors[:10]],
                }
            )
        q_id, matched_kws = resolve_keywords(
            args.topic or "", keywords, args.keyword or "", args.quadrant, top_n=2
        )
        return with_ctx(
            {
                "mode": "mentor",
                "quadrant": quadrants[q_id],
                "keywords": matched_kws,
                "mentors": attach_category_labels(chosen),
            }
        )

    if args.mode == "daily":
        if args.quadrant in (1, 2, 3, 4):
            q_id = args.quadrant
        else:
            counts = weights["quadrant_counts"]
            min_count = min(int(counts.get(str(q), 0)) for q in range(1, 5))
            least_qs = [q for q in range(1, 5) if int(counts.get(str(q), 0)) == min_count]
            q_id = random.choice(least_qs)

        q_kws = [kw for kw in keywords if int(kw["quadrant"]) == q_id]
        fresh_kws = [kw for kw in q_kws if kw["name"] not in recent_k] or q_kws
        chosen_kw = random.choices(
            fresh_kws, weights=[float(k.get("default_weight", 1.0)) for k in fresh_kws], k=1
        )[0]

        fresh_m = [m for m in mentors if m["name"] not in recent_m] or mentors
        chosen_m = weighted_pick(fresh_m, resonance, {chosen_kw["name"]})
        return with_ctx(
            {
                "mode": "daily",
                "quadrant": quadrants[q_id],
                "keywords": [chosen_kw],
                "mentors": attach_category_labels([chosen_m]),
            }
        )

    # 默认 council 模式：强制跨类别「认知碰撞」
    q_id, matched_kws = resolve_keywords(
        args.topic or "", keywords, args.keyword or "", args.quadrant, top_n=2
    )
    kw_names = {k["name"] for k in matched_kws}

    cat_order = ["modern", "common", "historical", "future_self"]
    random.shuffle(cat_order)
    picked: list[dict] = []
    picked_names: set[str] = set()

    for cat in cat_order:
        if len(picked) >= args.count:
            break
        pool = [m for m in mentors if m.get("category") == cat and m["name"] not in picked_names]
        fresh = [m for m in pool if m["name"] not in recent_m] or pool
        if fresh:
            chosen = weighted_pick(fresh, resonance, kw_names)
            picked.append(chosen)
            picked_names.add(chosen["name"])

    while len(picked) < args.count and len(picked_names) < len(mentors):
        rem = [m for m in mentors if m["name"] not in picked_names]
        chosen = weighted_pick(rem, resonance, kw_names)
        picked.append(chosen)
        picked_names.add(chosen["name"])

    return with_ctx(
        {
            "mode": "council",
            "topic": args.topic or "",
            "quadrant": quadrants[q_id],
            "keywords": matched_kws,
            "mentors": attach_category_labels(picked),
        }
    )


def cmd_record(args: argparse.Namespace) -> dict[str, Any]:
    """追加会话日志、可选收藏金句，并更新共鸣权重与冷却窗口。"""
    mem_dir = get_memory_dir()
    ensure_memory_initialized(mem_dir)
    weights = load_weights(mem_dir)

    today = dt.date.today().isoformat()
    kws = [x.strip() for x in (args.keywords or "").split(",") if x.strip()]
    mentors = [x.strip() for x in (args.mentors or "").split(",") if x.strip()]

    entry = (
        f"\n## {today} | {args.mode} | {args.topic}\n"
        f"- **象限**: Q{args.quadrant} | **关键词**: {', '.join(kws) or '无'}\n"
        f"- **出场导师**: {', '.join(mentors) or '无'}\n"
        f"- **核心洞察**: {args.insight.strip()}\n"
    )
    with (mem_dir / "journal.md").open("a", encoding="utf-8") as f:
        f.write(entry)

    if args.save_quote:
        speaker = args.resonance or (mentors[0] if mentors else "导师")
        quote_block = f"\n> {args.save_quote.strip()}\n> —— **{speaker}**（{today} · {args.topic}）\n"
        with (mem_dir / "saved-quotes.md").open("a", encoding="utf-8") as f:
            f.write(quote_block)

    q_key = str(args.quadrant)
    weights["quadrant_counts"][q_key] = int(weights["quadrant_counts"].get(q_key, 0)) + 1
    weights["total_sessions"] = int(weights.get("total_sessions", 0)) + 1

    recent_m = [m for m in weights["recent_mentors"] if m not in mentors] + mentors
    weights["recent_mentors"] = recent_m[-COOLDOWN_MENTORS:]
    recent_k = [k for k in weights["recent_keywords"] if k not in kws] + kws
    weights["recent_keywords"] = recent_k[-COOLDOWN_KEYWORDS:]

    if args.resonance:
        name = args.resonance.strip()
        cur = float(weights["mentor_resonance"].get(name, 0.0))
        weights["mentor_resonance"][name] = round(min(3.0, cur + 0.3), 2)

    save_weights(mem_dir, weights)
    return {"status": "ok", "total_sessions": weights["total_sessions"], "memory_dir": str(mem_dir)}


def cmd_reflect(_args: argparse.Namespace) -> dict[str, Any]:
    """统计四象限分布、盲区维度、共鸣导师排行与近期议题。"""
    mem_dir = get_memory_dir()
    ensure_memory_initialized(mem_dir)
    _, _, quadrants = load_corpus(mem_dir)
    weights = load_weights(mem_dir)

    counts = {int(k): int(v) for k, v in weights["quadrant_counts"].items()}
    distribution = [
        {"quadrant": q_id, "name": quadrants[q_id]["name"], "sessions": counts.get(q_id, 0)}
        for q_id in range(1, 5)
    ]
    min_val = min(d["sessions"] for d in distribution)
    blind_spots = [d["name"] for d in distribution if d["sessions"] == min_val]

    entries = parse_journal_entries(mem_dir)
    saved_text = (mem_dir / "saved-quotes.md").read_text(encoding="utf-8")
    saved_count = len(re.findall(r"(?m)^> —— ", saved_text))

    return {
        "total_sessions": weights["total_sessions"],
        "quadrant_distribution": distribution,
        "blind_spots": blind_spots,
        "top_resonance_mentors": sorted(
            weights["mentor_resonance"].items(), key=lambda x: x[1], reverse=True
        )[:5],
        "saved_quotes_count": saved_count,
        "recent_entries": entries[-5:],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="私人导师团（Mentor Council）选人与记忆引擎")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ctx = sub.add_parser("context", help="单独加载个人档案与相关历史记忆")
    p_ctx.add_argument("--topic", default="", help="当前讨论的议题或困惑")
    p_ctx.set_defaults(func=cmd_context)

    p_sel = sub.add_parser("select", help="一站式加载记忆并挑选导师与映射象限")
    p_sel.add_argument("--mode", choices=["council", "daily", "mentor"], default="council")
    p_sel.add_argument("--topic", default="", help="用户困惑或议题")
    p_sel.add_argument("--quadrant", type=int, choices=[1, 2, 3, 4], default=None, help="Agent 语义判断的象限 (1-4)")
    p_sel.add_argument("--keyword", default="", help="Agent 语义判断的关键词（逗号分隔）")
    p_sel.add_argument("--mentor", default="", help="1v1 模式指定的导师名")
    p_sel.add_argument("--count", type=int, default=3, help="圆桌模式导师人数（默认 3）")
    p_sel.add_argument("--no-context", action="store_true", help="仅返回选人结果，不附带记忆上下文")
    p_sel.set_defaults(func=cmd_select)

    p_rec = sub.add_parser("record", help="写回对话日志与共鸣权重")
    p_rec.add_argument("--mode", choices=["council", "daily", "mentor"], required=True)
    p_rec.add_argument("--topic", required=True, help="简短议题标题")
    p_rec.add_argument("--quadrant", type=int, choices=[1, 2, 3, 4], required=True)
    p_rec.add_argument("--keywords", default="", help="逗号分隔的关键词")
    p_rec.add_argument("--mentors", default="", help="逗号分隔的出场导师名")
    p_rec.add_argument("--insight", required=True, help="1~2 句核心洞察")
    p_rec.add_argument("--resonance", default="", help="用户表示最共鸣的导师名")
    p_rec.add_argument("--save-quote", default="", help="用户想收藏的金句文本")
    p_rec.set_defaults(func=cmd_record)

    p_ref = sub.add_parser("reflect", help="复盘四象限盲区与成长记忆")
    p_ref.set_defaults(func=cmd_reflect)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    result = args.func(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
