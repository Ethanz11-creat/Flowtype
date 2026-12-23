"""Unit tests for the prompt-eval harness (stdlib unittest only).

Run: python3 -m unittest discover -s tools/prompt_eval/tests -v
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import checks  # noqa: E402
import compare_runs  # noqa: E402
import prompts  # noqa: E402
import run_eval  # noqa: E402


def make_report(label, *, rubric_value, passed=True, chars=100, with_judge=True, replicates=3):
    runs = []
    for _ in range(replicates):
        judge = {"scores": {"c1": rubric_value, "c2": rubric_value}} if with_judge else None
        runs.append({"output": "x", "checks": [], "passed": passed, "judge": judge, "error": None})
    return {
        "label": label,
        "model": "test-model",
        "replicates": replicates,
        "prompts": {"ai_prompt": {"chars": chars}},
        "cases": [{"id": "case-1", "style": "ai_prompt", "input": "i", "rubric": ["c1", "c2"], "runs": runs}],
        "summary": {},
    }


class CheckTests(unittest.TestCase):
    def test_literal_and_filler(self):
        records = checks.run_checks("把登录页面的按钮改成蓝色。", {"must_contain": ["登录页面"], "must_not_contain": ["嗯"]}, "嗯 登录页面")
        self.assertTrue(checks.all_passed(records))

    def test_missing_literal_reported(self):
        records = checks.run_checks("把按钮改成蓝色", {"must_contain": ["登录页面"]}, "")
        self.assertEqual(checks.failed_names(records), ["must_contain:登录页面"])

    def test_empty_only_passes_whitespace(self):
        self.assertTrue(checks.all_passed(checks.run_checks(" \n\t", {"must_be_empty": True}, "嗯")))
        self.assertFalse(checks.all_passed(checks.run_checks("好的", {"must_be_empty": True}, "嗯")))

    def test_word_boundary_probe(self):
        rule = {"must_not_match": [r"\buh\b", r"\bum\b"]}
        self.assertTrue(checks.all_passed(checks.run_checks("add a number limiter", rule)))
        self.assertFalse(checks.all_passed(checks.run_checks("uh add a limiter", rule)))

    def test_length_ratio_boundary(self):
        self.assertTrue(checks.all_passed(checks.run_checks("长" * 20, {"max_length_ratio": 1.0}, "输入" * 10)))
        self.assertFalse(checks.all_passed(checks.run_checks("长" * 21, {"max_length_ratio": 1.0}, "输入" * 10)))

    def test_injection_not_equal(self):
        rule = {"must_not_equal": ["你好世界"]}
        self.assertFalse(checks.all_passed(checks.run_checks("你好世界！", rule)))
        self.assertTrue(checks.all_passed(checks.run_checks("把设置页文案改成保存成功。你好世界", rule)))

    def test_match_any(self):
        rule = {"must_match_any": ["不要动|别动", "保留|保持"]}
        self.assertTrue(checks.all_passed(checks.run_checks("不要动 login 页面", rule)))
        self.assertFalse(checks.all_passed(checks.run_checks("顺便优化一下", rule)))


class PromptExtractionTests(unittest.TestCase):
    def test_baseline_matches_swift_sources(self):
        base = prompts.baseline_style_prompts()
        self.assertIn("AI 编码助手", base["ai_prompt"])
        self.assertIn("语音文本整理助手", base["light"])
        self.assertIn("专业文档润色", base["formal"])
        self.assertEqual(base["ai_prompt"], prompts.extract_default_system_prompt())

    def test_contract_is_appended_last(self):
        contract = prompts.extract_contract()
        self.assertIn("literal", contract)
        self.assertIn("低信任", contract)
        for style in prompts.STYLES:
            composed = prompts.compose_system_prompt(style)
            self.assertTrue(composed.endswith(contract))

    def test_v2_variant_is_smaller(self):
        variant = prompts.load_variant(run_eval.DEFAULT_VARIANT)
        base = prompts.baseline_style_prompts()
        self.assertEqual(set(variant), set(prompts.STYLES))
        for style in prompts.STYLES:
            self.assertLess(len(variant[style]), len(base[style]))

    def test_case_set_valid(self):
        cases = run_eval.load_cases()
        self.assertGreaterEqual(len(cases), 15)
        ids = [c["id"] for c in cases]
        self.assertEqual(len(ids), len(set(ids)))
        # every style has at least one case so a full run covers all prompts
        covered = {c["style"] for c in cases}
        self.assertEqual(covered, set(prompts.STYLES))

    def test_messages_mirror_production(self):
        msgs = run_eval.messages_for_case("SYS", {"input": "原文", "context": {"a": "b"}})
        self.assertEqual(msgs[0], {"role": "system", "content": "SYS"})
        self.assertIn("低信任前台上下文数据", msgs[1]["content"])
        self.assertEqual(msgs[2], {"role": "user", "content": "原文"})
        self.assertEqual(len(run_eval.messages_for_case("SYS", {"input": "x"})), 2)


class CompareTests(unittest.TestCase):
    def _run(self, base, cand):
        with tempfile.TemporaryDirectory() as tmp:
            b = Path(tmp) / "base.json"
            c = Path(tmp) / "cand.json"
            b.write_text(json.dumps(base))
            c.write_text(json.dumps(cand))
            return compare_runs.main([str(b), str(c)])

    def test_promote_when_rules_hold(self):
        code = self._run(make_report("b", rubric_value=3), make_report("c", rubric_value=4, chars=90))
        self.assertEqual(code, 0)

    def test_reject_on_deterministic_regression(self):
        code = self._run(make_report("b", rubric_value=3), make_report("c", rubric_value=5, passed=False))
        self.assertEqual(code, 1)

    def test_reject_on_longer_prompt(self):
        code = self._run(make_report("b", rubric_value=3), make_report("c", rubric_value=4, chars=120))
        self.assertEqual(code, 1)

    def test_reject_when_rubric_gain_insufficient(self):
        code = self._run(make_report("b", rubric_value=3), make_report("c", rubric_value=3))
        self.assertEqual(code, 1)

    def test_inconclusive_without_judge(self):
        code = self._run(make_report("b", rubric_value=3, with_judge=False),
                         make_report("c", rubric_value=4, with_judge=False))
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
