#!/usr/bin/env python3
"""Structural safeguards for the D06 test-only screenplay fixture corpus."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "d06-screenplay"


class D06FixtureTests(unittest.TestCase):
    def read(self, name: str) -> str:
        path = FIXTURES / name
        self.assertTrue(path.is_file(), f"Missing D06 test fixture: {path}")
        return path.read_text(encoding="utf-8")

    def test_fixture_corpus_is_explicitly_test_only(self) -> None:
        readme = self.read("README.md")
        self.assertIn("TEST-ONLY", readme)
        self.assertIn("不是作品项目", readme)
        self.assertIn("不得复制到作品项目交付目录", readme)

    def test_nine_screenplay_cases_have_before_after_text_and_methods(self) -> None:
        text = self.read("P6-九类正文样本.md")
        ids = re.findall(r"^## (D06-P6-\d{2})｜", text, flags=re.M)
        self.assertEqual(ids, [f"D06-P6-{i:02d}" for i in range(1, 10)])
        self.assertGreaterEqual(text.count("### 初稿（有意构造的问题）"), 9)
        self.assertGreaterEqual(text.count("### 测试副本修订稿"), 9)
        self.assertGreaterEqual(text.count("### 证据与根因"), 3)
        self.assertIn("目标方法", text)
        self.assertIn("修订核验", text)
        for method in ("P6-M1", "P6-M2", "P6-M3", "P6-M4", "P6-M5", "P6-M7"):
            self.assertIn(method, text)

    def test_four_task_modes_cover_permission_boundaries(self) -> None:
        text = self.read("P6-四种任务模式.md")
        for mode in ("模式 A", "模式 B", "模式 C", "模式 D"):
            self.assertIn(mode, text)
        for contract in ("只读", "授权", "before/after", "接受意见", "不自动"):
            self.assertIn(contract, text)

    def test_p7_fixture_has_simulated_approved_baselines_and_versions(self) -> None:
        text = self.read("P7-测试基准与验收样本.md")
        self.assertIn("TEST-ONLY / SIMULATED", text)
        for artifact in ("TEST-COMMISSION-v1", "TEST-P4-OUTLINE-v1", "TEST-P5-UNIT-E001-v1"):
            self.assertIn(artifact, text)
        self.assertIn("版本：v1", text)
        self.assertIn("版本：v2", text)
        self.assertIn("预期结论：不通过", text)
        self.assertIn("预期结论：通过", text)
        self.assertIn("P7 只读权限测试", text)

    def test_finalize_approval_is_explicitly_simulated(self) -> None:
        text = self.read("Finalize-模拟批准记录.md")
        self.assertIn("TEST-ONLY / SIMULATED", text)
        self.assertIn("模拟作者批准记录", text)
        self.assertIn("不得把本记录作为任何用户作品的作者批准", text)

    def test_execution_matrix_does_not_claim_unrun_tests_passed(self) -> None:
        text = self.read("D06-执行矩阵.md")
        self.assertEqual(text.count("| 已完成（见样本与执行记录） |"), 16)
        self.assertIn("P6-任务模式执行记录.md", text)
        self.assertIn("P7-验收验证记录.md", text)
        self.assertIn("Finalize-测试验证记录.md", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
