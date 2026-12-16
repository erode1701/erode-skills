"""/mentor 私人导师团自动化测试套件（仅依赖 Python 标准库 unittest）。"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "mentor"
ENGINE = SKILL_DIR / "scripts" / "council_engine.py"


def run_engine(args: list[str], mem_dir: Path, cwd: Path | None = None) -> dict:
    env = os.environ.copy()
    env["MENTOR_COUNCIL_HOME"] = str(mem_dir)
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, str(ENGINE), *args],
        cwd=str(cwd or REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


class TestMentorSkill(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.mem_dir = Path(self._tmp.name) / "mem"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_cross_cwd_and_lazy_init(self) -> None:
        """1. 无论在哪个工作目录运行，都能正确定位语料并静默初始化本地记忆。"""
        out = run_engine(["context", "--topic", "职业焦虑"], self.mem_dir, cwd=Path(tempfile.gettempdir()))
        self.assertEqual(out["total_mentors"], 58)
        for name in ("profile.md", "journal.md", "saved-quotes.md", "weights.json"):
            self.assertTrue((self.mem_dir / name).exists(), f"缺少初始化文件: {name}")

    def test_select_oneshot_includes_memory_context(self) -> None:
        """2. select 默认一站式附带 memory_context，减少一次工具调用；--no-context 可关闭。"""
        out = run_engine(
            ["select", "--mode", "council", "--topic", "要不要跳槽", "--count", "3"],
            self.mem_dir,
        )
        self.assertIn("memory_context", out)
        self.assertEqual(out["memory_context"]["total_mentors"], 58)
        self.assertIn("profile", out["memory_context"])
        self.assertIn("weights_summary", out["memory_context"])

        slim = run_engine(["select", "--mode", "daily", "--no-context"], self.mem_dir)
        self.assertNotIn("memory_context", slim)

    def test_semantic_quadrant_and_keyword_override(self) -> None:
        """3. Agent 传入语义象限与关键词时，精准命中目标象限并仍保持跨类别认知碰撞。"""
        out = run_engine(
            [
                "select",
                "--mode",
                "council",
                "--topic",
                "最近上班像行尸走肉，每天睁眼就烦",
                "--quadrant",
                "4",
                "--keyword",
                "意义,自由",
                "--count",
                "3",
            ],
            self.mem_dir,
        )
        self.assertEqual(out["quadrant"]["id"], 4)
        self.assertEqual([k["name"] for k in out["keywords"]], ["意义", "自由"])
        self.assertEqual(len({m["category"] for m in out["mentors"]}), 3)

    def test_council_cognitive_clash(self) -> None:
        """4. 圆桌模式强制选出 3 位不同类别导师，并附带中文类别标签。"""
        out = run_engine(
            ["select", "--mode", "council", "--topic", "想辞职创业但担心现金流", "--count", "3"],
            self.mem_dir,
        )
        mentors = out["mentors"]
        self.assertEqual(len(mentors), 3)
        self.assertEqual(len({m["category"] for m in mentors}), 3)
        for m in mentors:
            self.assertIn(m["category_label"], {"历史哲人", "现代实践者", "普通百姓", "未来自己"})

    def test_daily_quadrant_balance(self) -> None:
        """5. 今日一信优先选择访问次数最少的象限以消除盲区。"""
        run_engine(["context"], self.mem_dir)
        weights_file = self.mem_dir / "weights.json"
        w = json.loads(weights_file.read_text(encoding="utf-8"))
        w["quadrant_counts"] = {"1": 3, "2": 2, "3": 4, "4": 0}
        weights_file.write_text(json.dumps(w, ensure_ascii=False), encoding="utf-8")

        out = run_engine(["select", "--mode", "daily"], self.mem_dir)
        self.assertEqual(out["quadrant"]["id"], 4)
        self.assertEqual(len(out["mentors"]), 1)

    def test_mentor_exact_and_fuzzy_lookup(self) -> None:
        """6. 1v1 模式支持精确匹配、模糊匹配（如未来自己）与未命中优雅报错。"""
        out1 = run_engine(["select", "--mode", "mentor", "--mentor", "苏轼"], self.mem_dir)
        self.assertEqual(out1["mentors"][0]["name"], "苏轼")

        out2 = run_engine(["select", "--mode", "mentor", "--mentor", "10年后"], self.mem_dir)
        self.assertEqual(out2["mentors"][0]["name"], "10年后的你")

        out3 = run_engine(["select", "--mode", "mentor", "--mentor", "不存在的人"], self.mem_dir)
        self.assertIn("error", out3)

    def test_record_persistence_cooldown_and_reflect(self) -> None:
        """7. 日志追加不覆写、金句收藏、共鸣加权上限 3.0、冷却窗口与复盘统计。"""
        rec = run_engine(
            [
                "record",
                "--mode",
                "council",
                "--topic",
                "大厂内卷与健康取舍",
                "--quadrant",
                "1",
                "--keywords",
                "健康,金钱",
                "--mentors",
                "苏轼,纳瓦尔,大厂程序员",
                "--insight",
                "先守住睡眠底线，再在 48 小时内算清 6 个月应急现金流。",
                "--resonance",
                "大厂程序员",
                "--save-quote",
                "身体是所有 0 前面的那个 1。",
            ],
            self.mem_dir,
        )
        self.assertEqual(rec["total_sessions"], 1)

        for i in range(12):
            run_engine(
                [
                    "record",
                    "--mode",
                    "daily",
                    "--topic",
                    f"日常反思-{i}",
                    "--quadrant",
                    "2",
                    "--keywords",
                    f"关键词{i}",
                    "--mentors",
                    f"导师{i}",
                    "--insight",
                    "保持觉察。",
                    "--resonance",
                    "大厂程序员",
                ],
                self.mem_dir,
            )

        weights = json.loads((self.mem_dir / "weights.json").read_text(encoding="utf-8"))
        self.assertEqual(weights["mentor_resonance"]["大厂程序员"], 3.0)
        self.assertLessEqual(len(weights["recent_mentors"]), 8)
        self.assertLessEqual(len(weights["recent_keywords"]), 10)

        ref = run_engine(["reflect"], self.mem_dir)
        self.assertEqual(ref["total_sessions"], 13)
        self.assertEqual(ref["saved_quotes_count"], 1)
        self.assertIn("成长与认知", ref["blind_spots"])
        self.assertIn("终极与哲思", ref["blind_spots"])

        ctx = run_engine(["context", "--topic", "健康"], self.mem_dir)
        self.assertIn("大厂内卷与健康取舍", ctx["recent_journal"][0])

    def test_custom_mentor_merge(self) -> None:
        """8. 支持通过 ~/.mentor-council/custom-mentors.json 无代码扩展导师。"""
        run_engine(["context"], self.mem_dir)
        custom = [
            {
                "id": "custom_001",
                "name": "我爷爷",
                "category": "common",
                "field": "人生长辈",
                "keywords": ["家庭", "耐心"],
                "personality": "朴实沉稳",
                "tone": "温和缓慢",
                "background": "干了一辈子木工的老人。",
            }
        ]
        (self.mem_dir / "custom-mentors.json").write_text(
            json.dumps(custom, ensure_ascii=False), encoding="utf-8"
        )

        ctx = run_engine(["context"], self.mem_dir)
        self.assertEqual(ctx["total_mentors"], 59)
        sel = run_engine(["select", "--mode", "mentor", "--mentor", "我爷爷"], self.mem_dir)
        self.assertEqual(sel["mentors"][0]["name"], "我爷爷")

    def test_roster_compact_fallback_index(self) -> None:
        """9. 无脚本降级索引 roster.md 必须覆盖全部 58 位导师与 4 个象限，且严格控体积。"""
        roster = (SKILL_DIR / "references" / "roster.md").read_text(encoding="utf-8")
        mentors = json.loads((SKILL_DIR / "references" / "mentors.json").read_text(encoding="utf-8"))["mentors"]
        self.assertLess(len(roster), 4000, "roster.md 体积过大，失去省 Token 意义")
        for q_label in ("Q1", "Q2", "Q3", "Q4"):
            self.assertIn(q_label, roster)
        for m in mentors:
            self.assertIn(m["name"], roster, f"roster.md 漏掉了导师: {m['name']}")

    def test_skill_manifest_and_slash_frontmatter(self) -> None:
        """10. 检查 /mentor 斜杠命令 frontmatter、argument-hint 与插件清单。"""
        skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill_md.startswith("---\n"))
        fm_block = skill_md.split("---\n", 2)[1]
        self.assertIn("name: mentor", fm_block)
        self.assertIn("argument-hint:", fm_block)
        self.assertIn("short-description:", fm_block)
        self.assertLessEqual(len(fm_block), 1024)

        manifest = json.loads(
            (REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["name"], "erode-skills")
        self.assertIn("./mentor", manifest["plugins"][0]["skills"])


if __name__ == "__main__":
    unittest.main()
