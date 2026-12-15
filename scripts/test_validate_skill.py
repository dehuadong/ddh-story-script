#!/usr/bin/env python3
"""Negative regression tests for the script-writing skill validator."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "scripts"))

import validate_skill  # noqa: E402


class SkillValidatorNegativeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.skill_root = Path(self.temp_dir.name) / "script-writing"
        shutil.copytree(REPOSITORY_ROOT / "skills" / "script-writing", self.skill_root)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def errors(self) -> list[str]:
        return validate_skill.validate(self.skill_root)

    def edit(self, relative_path: str, old: str, new: str) -> None:
        path = self.skill_root / relative_path
        text = path.read_text(encoding="utf-8")
        if old not in text:
            self.fail(f"Test fixture anchor not found in {relative_path}: {old}")
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_unmodified_skill_package_passes(self) -> None:
        self.assertEqual(self.errors(), [])

    def test_missing_professional_resource_is_detected(self) -> None:
        (self.skill_root / "references" / "scene-dramaturgy.md").unlink()
        self.assertTrue(any("Missing complete P6 professional resource" in e for e in self.errors()))

    def test_missing_stable_method_heading_is_detected(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "#### `P6-M6-L02`｜叙事密度、晚进与早出",
            "#### `P6-M6-LXX`｜叙事密度、晚进与早出",
        )
        self.assertTrue(any("P6 must define exactly one stable method heading" in e for e in self.errors()))

    def test_broken_professional_resource_link_is_detected(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "](scene-dramaturgy.md)",
            "](missing-scene-resource.md)",
        )
        self.assertTrue(any("Broken Markdown link" in e for e in self.errors()))

    def test_missing_controller_route_is_detected(self) -> None:
        self.edit(
            "SKILL.md",
            "涉及共享表演节拍、顺序行动/反应/沉默/转场及估算/实测边界时必读并执行 P6-M6-L03。",
            "删除了共享表演节拍路由。",
        )
        self.assertTrue(any("SKILL.md is missing mandatory M6/M7/self-check routing" in e for e in self.errors()))

    def test_missing_diagnostic_only_boundary_is_detected(self) -> None:
        self.edit(
            "SKILL.md",
            "用户只要求诊断时仅交付证据与修复方向、不改稿",
            "用户要求诊断时可以改稿",
        )
        self.assertTrue(any("SKILL.md P6 natural-language routing is missing" in e for e in self.errors()))

    def test_missing_p7_independent_review_boundary_is_detected(self) -> None:
        self.edit(
            "references/P7-审稿修订.md",
            "P6-V-READ 是作者交稿前自检，不能替代本阶段独立审查。",
            "P6-V-READ 可以替代本阶段独立审查。",
        )
        self.assertTrue(any("P7 must preserve the independent-review boundary" in e for e in self.errors()))

    def test_duplicate_project_ledger_prohibition_is_detected(self) -> None:
        path = self.skill_root / "SKILL.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\n新增连续性台账\n", encoding="utf-8")
        self.assertTrue(any("must not introduce a duplicate state system" in e for e in self.errors()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
