#!/usr/bin/env python3
"""Negative regression tests for the script-writing skill validator."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "scripts"))

import validate_skill  # noqa: E402
project_contracts = validate_skill.project_contracts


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

    def prepare_compact_p6_controller(self) -> None:
        path = self.skill_root / "SKILL.md"
        text = path.read_text(encoding="utf-8")
        compact_heading = "## P6 阶段入口"
        if compact_heading in text:
            return

        old_heading = "## P6 任务入口与纵向创作闭环"
        if old_heading not in text:
            self.fail("Expected a recognized P6 controller heading in test fixture.")

        compact_intro = (
            "## P6 阶段入口\n\n"
            "P6 的任务契约与专业方法见 [P6 阶段页的任务入口与纵向创作闭环](references/P6-剧本创作.md#p6-任务入口与纵向创作闭环)。\n\n"
        )
        text = text.replace(old_heading, compact_intro.rstrip(), 1)
        path.write_text(text, encoding="utf-8")

    def test_unmodified_skill_package_passes(self) -> None:
        self.assertEqual(self.errors(), [])

    def test_skill_keeps_compact_p6_task_index_without_detailed_routes(self) -> None:
        text = (self.skill_root / "SKILL.md").read_text(encoding="utf-8")
        if "## P6 阶段入口" not in text:
            # This PR is intentionally based on main before D09-01 merges.
            # The compact-controller assertions run again on PR #40's merge result.
            self.assertIn("## P6 任务入口与纵向创作闭环", text)
            return
        start = text.index("## P6 阶段入口")
        end = text.index("\n## P7/Finalize", start)
        controller = text[start:end]
        for task_id in (
            "P6-T01", "P6-T02", "P6-T03", "P6-T04",
            "P6-T05", "P6-T06", "P6-T07", "P6-T08",
        ):
            self.assertEqual(controller.count(task_id), 1)
        self.assertIn("[P6 阶段页的任务入口与纵向创作闭环](references/P6-剧本创作.md#p6-任务入口与纵向创作闭环)", controller)
        self.assertNotIn("P6-M1-L01", controller)
        self.assertNotIn("P6-V-READ 必读路由", controller)

    def test_p6_controller_paths_resolve_to_draft_and_final_archive_map(self) -> None:
        self.assertEqual(self.errors(), [])

    def test_p6_archive_mapping_rejects_missing_draft_target(self) -> None:
        self.edit(
            "references/产物目录结构.md",
            "`P6-剧本创作/底稿/分集/E001-剧本.md`",
            "`P6-剧本创作/底稿/分集/E099-剧本.md`",
        )
        self.assertTrue(
            any(
                "SKILL.md output path for P6 is not listed in the artifact map" in error
                and "P6-剧本创作/底稿/分集/E001-剧本.md" in error
                for error in self.errors()
            )
        )

    def test_p6_path_compatibility_does_not_relax_other_stages(self) -> None:
        self.assertFalse(
            validate_skill.output_path_is_mapped(
                "P5",
                "P5-单元规划/分集/E001-单元大纲.md",
                "底稿：P5-单元规划/底稿/分集/E001-单元大纲.md；定稿/ 后归档",
            )
        )

    def test_p6_stage_page_link_accepts_current_display_text(self) -> None:
        self.prepare_compact_p6_controller()
        text = (self.skill_root / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("[P6 阶段页的任务入口与纵向创作闭环](references/P6-剧本创作.md#p6-任务入口与纵向创作闭环)", text)
        self.assertEqual(self.errors(), [])

    def test_validator_rejects_wrong_p6_stage_page_link_target(self) -> None:
        self.prepare_compact_p6_controller()
        self.edit(
            "SKILL.md",
            "[P6 阶段页的任务入口与纵向创作闭环](references/P6-剧本创作.md#p6-任务入口与纵向创作闭环)",
            "[references/P6-剧本创作.md](references/P7-剧本验收.md)",
        )
        self.assertTrue(any("SKILL.md must link the authoritative P6 stage page" in e for e in self.errors()))

    def test_validator_rejects_missing_p6_stage_page_link(self) -> None:
        self.prepare_compact_p6_controller()
        self.edit(
            "SKILL.md",
            "[P6 阶段页的任务入口与纵向创作闭环](references/P6-剧本创作.md#p6-任务入口与纵向创作闭环)",
            "P6 阶段页",
        )
        self.assertTrue(any("SKILL.md must link the authoritative P6 stage page" in e for e in self.errors()))

    def test_validator_rejects_missing_controller_task_entry(self) -> None:
        self.edit(
            "SKILL.md",
            "`P6-T06`；",
            "`P6-T06-MISSING`；",
        )
        self.assertTrue(any("SKILL.md must index stable P6 task entry exactly once: P6-T06" in e for e in self.errors()))

    def test_missing_professional_resource_is_detected(self) -> None:
        (self.skill_root / "references" / "scene-dramaturgy.md").unlink()
        self.assertTrue(any("Missing complete P6 professional resource" in e for e in self.errors()))

    def test_missing_stable_method_heading_is_detected(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "#### `P6-M7-L02`｜既有 P5 叙事信息台账的实际状态同步",
            "#### `P6-M7-LXX`｜错误标题",
        )
        self.assertTrue(any("P6 stage page must define exactly one stable method heading" in e for e in self.errors()))

    def test_broken_professional_resource_link_is_detected(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "](scene-dramaturgy.md)",
            "](missing-scene-resource.md)",
        )
        self.assertTrue(any("Broken Markdown link" in e for e in self.errors()))

    def test_p6_task_resource_cannot_be_replaced_by_a_global_link(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "对白精修读[对白写作](dialogue-writing.md)。",
            "对白精修见下文。",
        )
        self.assertIn(
            "P6 stage task P6-T04 is missing a resource link: dialogue-writing.md.",
            self.errors(),
        )

    def test_missing_controller_route_is_detected(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "按影响执行 `P6-M7-L03`",
            "触发事实或承接影响时回归",
        )
        self.assertTrue(any("P6 stage task route P6-T07 is missing: P6-M7-L03" in e for e in self.errors()))

    def test_missing_diagnostic_only_boundary_is_detected(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "交定位证据、根因、影响与修复方向，默认只读",
            "交定位证据、根因、影响与修复方向，可修改",
        )
        self.assertTrue(any("P6 stage task route P6-T02 is missing: 默认只读" in e for e in self.errors()))

    def test_missing_p7_independent_review_boundary_is_detected(self) -> None:
        self.edit(
            "references/P7-剧本验收.md",
            "P6-V-READ 是作者交稿前自检，不能替代 `P7` 独立验收。",
            "P6-V-READ 可以替代 P7 独立验收。",
        )
        self.assertTrue(any("P7 must preserve the independent-review boundary" in e for e in self.errors()))

    def test_p6_task_modes_and_direct_entry_are_explicit(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        for phrase in (
            "创作质量闭环",
            "`P6-T02`",
            "意见处置",
            "获授权修订后的复核/回归",
            "综合创作质量评价",
            "局部请求直接进入目标任务",
        ):
            self.assertIn(phrase, text)

    def test_p7_is_read_only_final_acceptance_not_script_revision(self) -> None:
        text = (self.skill_root / "SKILL.md").read_text(encoding="utf-8")
        row = next(line for line in text.splitlines() if line.startswith("| P7 |"))
        self.assertIn("独立只读定稿验收", row)
        self.assertIn("不创作、不润色、不重构、不修订", row)
        self.assertNotIn("授权后更新 P6-SCRIPT", row)

    def test_p7_official_name_and_acceptance_template_are_consistent(self) -> None:
        text = (self.skill_root / "references" / "P7-剧本验收.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# P7｜剧本验收"))
        self.assertIn("templates/剧本验收报告.md", text)
        self.assertNotIn("templates/审查报告.md", text)
        template = (self.skill_root / "templates" / "剧本验收报告.md").read_text(encoding="utf-8")
        self.assertTrue((self.skill_root / "templates" / "剧本验收报告.md").is_file())
        self.assertFalse((self.skill_root / "templates" / "审查报告.md").exists())
        for field in (
            "报告 ID（P7-REVIEW-{SCOPE}-{VERSION}）",
            "稿件产物 ID",
            "稿件版本",
            "验收范围",
            "委托/交付要求版本及状态",
            "P0-SPEC 版本及状态",
            "P4 总纲版本及批准状态",
            "对应 P5 单元大纲版本及批准状态",
            "实际读取覆盖",
            "总体结论",
            "唯一被验收版本",
        ):
            self.assertIn(field, template)

    def test_p6_stage_page_separates_creation_quality_from_p7_acceptance(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        self.assertIn("`P6` 负责文学剧本正文及创作质量闭环", text)
        self.assertIn("`P7` 对明确版本独立只读验收委托和批准依据的符合性", text)
        self.assertIn("Finalize 办理作者明确批准后的版本锁定与归档", text)

    def test_p7_does_not_reintroduce_creative_quality_review(self) -> None:
        text = (self.skill_root / "references" / "P7-剧本验收.md").read_text(encoding="utf-8")
        self.assertIn("不负责评价剧本艺术表达优劣", text)
        self.assertIn("纯粹审美偏好或“可以更精彩”等建议不作为验收不符合项", text)
        self.assertNotIn("故事与戏剧质量：", text)
        self.assertNotIn("用户授权修订后，限定修改范围，修改剧本本身", text)

    def test_p7_review_method_does_not_edit_script(self) -> None:
        text = (self.skill_root / "references" / "P7-剧本验收.md").read_text(encoding="utf-8")
        self.assertIn("P7 只核对当前明确版本与外部批准依据之间是否符合", text)
        self.assertIn("不负责评价剧本艺术表达优劣", text)
        self.assertIn("P7 只报告问题及验收结论，不直接改写剧本", text)
        self.assertNotIn("用户授权修订后，限定修改范围，修改剧本本身", text)

    def test_dialogue_resource_uses_stable_method_ids_not_implementation_batches(self) -> None:
        text = (self.skill_root / "references" / "dialogue-writing.md").read_text(encoding="utf-8")
        self.assertIn("按本资源的具体方法标题定位根因", text)
        self.assertNotIn("I06", text)
        self.assertNotIn("I07", text)

    def test_p6_m4_l07_route_matches_resource_scope(self) -> None:
        stage = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        resource = (self.skill_root / "references" / "action-performance.md").read_text(encoding="utf-8")
        self.assertIn("## P6-M4-L07｜视听行动取舍、专业协同精修与整场回查", resource)
        self.assertIn("取舍与整场回查用 `P6-M4-L07-L01`、`P6-M4-L07-L02`", stage)

    def test_professional_route_rejects_method_group_as_execution_target(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "动机追溯用 `P6-M2-L01-L04`",
            "动机追溯用 `P6-M2-L01`",
        )
        self.assertTrue(
            any("must call an executable method from character-conflict.md: P6-M2-L01." in e
                for e in self.errors())
        )

    def test_removed_volume_and_timing_methods_are_not_part_of_p6(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        skill = (self.skill_root / "SKILL.md").read_text(encoding="utf-8")
        removed_module_id = "P6-" + "M6"
        self.assertNotIn(removed_module_id, text)
        self.assertNotIn(removed_module_id, skill)
        self.assertIn("已批准且可机械检查的硬性规格由 `P6-V-HARD` 校验", text)
        self.assertIn("正文字符数、对白字符数等可直接统计的数据", text)
        self.assertNotIn("对白朗读估值", text)
        self.assertIn("不折算成时长数据", text)
        self.assertNotIn("并行关系的计时", text)

    def test_m7_is_triggered_by_actual_scope_and_reuses_existing_ledger(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        self.assertIn("仅核对本次正文实际涉及/影响的事项", text)
        self.assertIn("项目已经建立 `P5-NARRATIVE-LEDGER`", text)
        self.assertIn("不创建、不补造、不强行执行", text)
        self.assertIn("不自动升级为全量连续性审查", text)
        self.assertNotIn("九类连续性状态核验", text)

    def test_timing_and_volume_are_not_routed_as_professional_methods(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        task_table = text.split("## P6 任务入口与纵向创作闭环", 1)[1].split("## P6-M｜写作方法", 1)[0]
        self.assertIn("P6-V-HARD", task_table)
        self.assertIn("P6-M7-L01", task_table)
        self.assertNotIn("表演时长", text)
        self.assertNotIn("体量核算", text)
        self.assertIn("动作节拍用 `P6-M4-L04-L01`", text)
        self.assertIn("P6-M3-L01-L02", text)

    def test_duplicate_project_ledger_prohibition_is_detected(self) -> None:
        path = self.skill_root / "SKILL.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\n新增连续性台账\n", encoding="utf-8")
        self.assertTrue(any("must not introduce a duplicate state system" in e for e in self.errors()))


    def test_p6_v_read_defines_evidence_based_creative_quality_review(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        for phrase in (
            "冻结被审查稿件的唯一版本",
            "正文证据",
            "对应专业方法",
            "问题表现",
            "根因",
            "严重程度",
            "隔离上下文中独立审读",
            "不得虚构派发或审稿结果",
            "未完整读取不得宣称全稿审查或综合评价",
        ):
            self.assertIn(phrase, text)

    def test_p6_v_read_opinion_disposition_does_not_grant_edit_authority(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        for phrase in ("接受：", "部分接受：", "不采纳：", "待作者决定：", "意见处置不是改稿授权"):
            self.assertIn(phrase, text)
        self.assertIn("只有另行明确授权修改范围后才进入正文修改", text)

    def test_p6_v_read_revision_regression_checks_original_and_side_effects(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        for phrase in (
            "原问题是否由新正文证据实际关闭",
            "是否出现新的戏剧或连续性问题",
            "未受影响正文保持不变",
            "恢复原始任务范围",
        ):
            self.assertIn(phrase, text)

    def test_p6_v_read_comprehensive_evaluation_is_scoped_and_evidence_based(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        self.assertIn("按实际通读范围与适用的专业方法", text)
        self.assertIn("附正文证据", text)
        self.assertIn("成立/基本成立但有局部问题/存在实质问题/未评价", text)
        self.assertIn("不得据此宣称委托/总纲/单元大纲一致性", text)

    def test_skill_separates_self_check_from_review_disposition_and_evaluation(self) -> None:
        text = (self.skill_root / "references" / "P6-剧本创作.md").read_text(encoding="utf-8")
        for phrase in (
            "### `P6-V-READ`｜作者通读、自检与交稿符合性",
            "用户明确要求时，按实际通读范围",
            "意见处置不是改稿授权",
            "隔离上下文中独立审读",
            "未完整读取不得宣称全稿审查或综合评价",
            "转 `P7`",
        ):
            self.assertIn(phrase, text)

    def test_validator_rejects_missing_p6_independent_review_contract(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "不得以同一上下文中的角色化自评冒充独立审稿",
            "多专业视角是多个真实独立审查主体",
        )
        self.assertTrue(any("不得以同一上下文中的角色化自评冒充独立审稿" in e for e in self.errors()))

    def test_validator_rejects_missing_review_disposition_authority_boundary(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "意见处置不是改稿授权",
            "意见处置自动授权改稿",
        )
        self.assertTrue(any("creative review contract: 意见处置不是改稿授权" in e for e in self.errors()))


    def test_validator_rejects_missing_initial_diagnosis_dimension(self) -> None:
        self.edit("references/P6-剧本创作.md", "| 可执行性 |", "| 可读性 |")
        self.assertTrue(any("initial diagnosis must route this dimension exactly once: 可执行性"
                            in error for error in self.errors()))

    def test_validator_rejects_nesting_independent_editorial_round(self) -> None:
        self.edit(
            "references/P6-剧本创作.md",
            "\n### 多视角独立审稿\n",
            "\n#### 多视角独立审稿\n",
        )
        self.assertTrue(any("standalone editorial task section" in error for error in self.errors()))

    def test_p7_freezes_version_scope_and_approved_acceptance_baseline(self) -> None:
        text = (self.skill_root / "references" / "P7-剧本验收.md").read_text(encoding="utf-8")
        for phrase in (
            "稿件的唯一产物 ID、版本标识",
            "验收范围",
            "委托、P0-SPEC、`P4` 总纲、适用 `P5` 单元大纲",
            "硬性约束、目标值、参考值",
            "不得以抽样、摘要或局部样本推断全稿通过",
        ):
            self.assertIn(phrase, text)

    def test_p7_findings_require_body_and_approved_basis_evidence(self) -> None:
        text = (self.skill_root / "references" / "P7-剧本验收.md").read_text(encoding="utf-8")
        for phrase in (
            "正文与批准依据不一致",
            "批准依据自身冲突/缺项",
            "制作可行性风险",
            "尚无法验证",
            "纯审美建议",
            "稿件产物 ID/版本",
            "依据文件及条款/节点",
            "实际差异",
            "严重度",
        ):
            self.assertIn(phrase, text)

    def test_p7_conditional_or_failed_acceptance_cannot_enter_finalize(self) -> None:
        text = (self.skill_root / "references" / "P7-剧本验收.md").read_text(encoding="utf-8")
        self.assertIn("只有“通过”结论可以交接至 Finalize", text)
        self.assertIn("均须先关闭阻断项", text)
        self.assertIn("`P7` 通过也不等于作者批准定稿", text)

    def test_finalize_requires_matching_p7_pass_and_explicit_author_approval(self) -> None:
        text = (self.skill_root / "references" / "Finalize-定稿归档.md").read_text(encoding="utf-8")
        for phrase in (
            "P7-REVIEW-{SCOPE}-{VERSION}",
            "验收结论为“通过”",
            "稿件产物 ID、版本和范围必须与",
            "作者针对该目标产物及版本的明确批准记录",
            "P7 的“通过”不是作者批准",
            "缺少 P7 通过报告",
            "不得进入 FINAL 定稿归档",
            "不重新执行 P7",
            "不重做 P6 创作质量审查",
        ):
            self.assertIn(phrase, text)

    def test_skill_routes_acceptance_and_author_approval_to_separate_stages(self) -> None:
        text = (self.skill_root / "SKILL.md").read_text(encoding="utf-8")
        start = text.index("### P7/Finalize 必读路由")
        end = text.index("\n## ", start)
        routes = text[start:end].splitlines()
        for intent, target in (
            ("定稿验收", "references/P7-剧本验收.md"),
            ("锁定归档", "references/Finalize-定稿归档.md"),
        ):
            line = next(line for line in routes if line.startswith(f"- **{intent}**"))
            self.assertIn(f"]({target})", line)
        p7_row = next(line for line in text.splitlines() if line.startswith("| P7 |"))
        finalize_row = next(line for line in text.splitlines() if line.startswith("| Finalize |"))
        self.assertIn("独立只读定稿验收", p7_row)
        self.assertIn("P7-REVIEW", finalize_row)
        self.assertIn("作者明确批准", finalize_row)

    def test_validator_rejects_missing_p7_finalize_gate(self) -> None:
        self.edit(
            "references/P7-剧本验收.md",
            "只有“通过”结论可以交接至 Finalize",
            "所有验收结论均可交接至 Finalize",
        )
        self.assertTrue(any("只有“通过”结论可以交接至 Finalize" in e for e in self.errors()))

    def test_validator_rejects_finalize_without_p7_pass_and_author_approval(self) -> None:
        self.edit(
            "references/Finalize-定稿归档.md",
            "P7 的“通过”不是作者批准",
            "P7 的“通过”即视为作者批准",
        )
        self.assertTrue(any("P7 的“通过”不是作者批准" in e for e in self.errors()))

    def test_validator_rejects_missing_p7_finalize_natural_language_route(self) -> None:
        self.edit(
            "SKILL.md",
            "- **定稿验收**：",
            "- **创作质量审查**：",
        )
        self.assertTrue(any("acceptance route: 定稿验收" in e for e in self.errors()))


    def test_project_finalize_gate_accepts_only_exact_matching_p7_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "script.md").write_text("script", encoding="utf-8")
            (root / "review.md").write_text(
                "- 报告 ID：P7-REVIEW-E001-v2\n"
                "- 稿件产物 ID：P6-SCRIPT-E001\n"
                "- 稿件版本：v2\n"
                "- 验收范围：E001\n"
                "- 总体结论：通过\n"
                "- 唯一被验收版本：v2\n",
                encoding="utf-8",
            )
            target = project_contracts.Artifact("FINALIZE-TARGET", "script.md", "APPROVED", "v2", "E001")
            script = project_contracts.Artifact("P6-SCRIPT-E001", "script.md", "APPROVED", "v2", "E001")
            review = project_contracts.Artifact("P7-REVIEW-E001-v2", "review.md", "REVIEW", "r1", "E001")
            errors: list[str] = []
            resolved = project_contracts.check_finalize_gate(
                root,
                {target.artifact_id: target, script.artifact_id: script, review.artifact_id: review},
                errors,
            )
            self.assertEqual(errors, [])
            self.assertEqual(resolved, (target, script, review))

    def test_project_finalize_gate_rejects_report_id_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "script.md").write_text("script", encoding="utf-8")
            (root / "review.md").write_text(
                "- 报告 ID：P7-REVIEW-E001-v1\n"
                "- 稿件产物 ID：P6-SCRIPT-E001\n"
                "- 稿件版本：v2\n"
                "- 验收范围：E001\n"
                "- 总体结论：通过\n"
                "- 唯一被验收版本：v2\n",
                encoding="utf-8",
            )
            target = project_contracts.Artifact("FINALIZE-TARGET", "script.md", "APPROVED", "v2", "E001")
            script = project_contracts.Artifact("P6-SCRIPT-E001", "script.md", "APPROVED", "v2", "E001")
            review = project_contracts.Artifact("P7-REVIEW-E001-v2", "review.md", "REVIEW", "r1", "E001")
            errors: list[str] = []
            project_contracts.check_finalize_gate(
                root,
                {target.artifact_id: target, script.artifact_id: script, review.artifact_id: review},
                errors,
            )
            self.assertTrue(any("当前匹配数：0" in error for error in errors))

    def test_project_finalize_gate_rejects_p7_report_for_different_script_scope(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "script.md").write_text("script", encoding="utf-8")
            (root / "review.md").write_text(
                "- 报告 ID：P7-REVIEW-E001-v2\n"
                "- 稿件产物 ID：P6-SCRIPT-E001\n"
                "- 稿件版本：v2\n"
                "- 验收范围：E002\n"
                "- 总体结论：通过\n"
                "- 唯一被验收版本：v2\n",
                encoding="utf-8",
            )
            target = project_contracts.Artifact("FINALIZE-TARGET", "script.md", "APPROVED", "v2", "E001")
            script = project_contracts.Artifact("P6-SCRIPT-E001", "script.md", "APPROVED", "v2", "E001")
            review = project_contracts.Artifact("P7-REVIEW-E001-v2", "review.md", "REVIEW", "r1", "E001")
            errors: list[str] = []
            project_contracts.check_finalize_gate(
                root,
                {target.artifact_id: target, script.artifact_id: script, review.artifact_id: review},
                errors,
            )
            self.assertTrue(any("当前匹配数：0" in error for error in errors))

    def test_project_finalize_gate_rejects_conditional_p7_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "script.md").write_text("script", encoding="utf-8")
            (root / "review.md").write_text(
                "- 报告 ID：P7-REVIEW-E001-v2\n"
                "- 稿件产物 ID：P6-SCRIPT-E001\n"
                "- 稿件版本：v2\n"
                "- 验收范围：E001\n"
                "- 总体结论：附条件通过/待补证\n",
                encoding="utf-8",
            )
            target = project_contracts.Artifact("FINALIZE-TARGET", "script.md", "APPROVED", "v2", "E001")
            script = project_contracts.Artifact("P6-SCRIPT-E001", "script.md", "APPROVED", "v2", "E001")
            review = project_contracts.Artifact("P7-REVIEW-E001-v2", "review.md", "REVIEW", "r1", "E001")
            errors: list[str] = []
            project_contracts.check_finalize_gate(
                root,
                {target.artifact_id: target, script.artifact_id: script, review.artifact_id: review},
                errors,
            )
            self.assertTrue(any("当前匹配数：0" in error for error in errors))

    def test_project_finalize_gate_rejects_target_version_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "script.md").write_text("script", encoding="utf-8")
            target = project_contracts.Artifact("FINALIZE-TARGET", "script.md", "APPROVED", "v3", "E001")
            script = project_contracts.Artifact("P6-SCRIPT-E001", "script.md", "APPROVED", "v2", "E001")
            errors: list[str] = []
            project_contracts.check_finalize_gate(
                root, {target.artifact_id: target, script.artifact_id: script}, errors
            )
            self.assertTrue(any("路径、版本和范围完全匹配" in error for error in errors))

    def test_project_finalize_gate_rejects_unapproved_target(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "script.md").write_text("script", encoding="utf-8")
            target = project_contracts.Artifact("FINALIZE-TARGET", "script.md", "REVIEW", "v2", "E001")
            script = project_contracts.Artifact("P6-SCRIPT-E001", "script.md", "APPROVED", "v2", "E001")
            errors: list[str] = []
            project_contracts.check_finalize_gate(
                root, {target.artifact_id: target, script.artifact_id: script}, errors
            )
            self.assertTrue(any("作者明确批准" in error for error in errors))


    def test_project_finalize_checklist_requires_matching_report_and_author_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "final-check.md").write_text(
                "- 目标稿件产物 ID：P6-SCRIPT-E001\n"
                "- 目标稿件版本：v2\n"
                "- 定稿范围：E001\n"
                "- 对应 P7-REVIEW ID：P7-REVIEW-E001-v2\n"
                "- P7 验收结论：通过\n"
                "- 作者明确批准记录：作者于 2026-12-15 明确批准 P6-SCRIPT-E001 v2，范围 E001。\n",
                encoding="utf-8",
            )
            target = project_contracts.Artifact("FINALIZE-TARGET", "script.md", "APPROVED", "v2", "E001")
            script = project_contracts.Artifact("P6-SCRIPT-E001", "script.md", "APPROVED", "v2", "E001")
            review = project_contracts.Artifact("P7-REVIEW-E001-v2", "review.md", "REVIEW", "r1", "E001")
            checklist = project_contracts.Artifact("FINAL-CHECK", "final-check.md", "FINAL", "f1", "E001")
            errors: list[str] = []
            project_contracts.check_finalize_checklist(
                root,
                {checklist.artifact_id: checklist},
                target,
                script,
                review,
                errors,
            )
            self.assertEqual(errors, [])


    def test_project_finalize_checklist_rejects_author_record_without_exact_scope(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "final-check.md").write_text(
                "- 目标稿件产物 ID：P6-SCRIPT-E001\n"
                "- 目标稿件版本：v2\n"
                "- 定稿范围：E001\n"
                "- 对应 P7-REVIEW ID：P7-REVIEW-E001-v2\n"
                "- P7 验收结论：通过\n"
                "- 作者明确批准记录：作者明确批准 P6-SCRIPT-E001 v2。\n",
                encoding="utf-8",
            )
            target = project_contracts.Artifact("FINALIZE-TARGET", "script.md", "APPROVED", "v2", "E001")
            script = project_contracts.Artifact("P6-SCRIPT-E001", "script.md", "APPROVED", "v2", "E001")
            review = project_contracts.Artifact("P7-REVIEW-E001-v2", "review.md", "REVIEW", "r1", "E001")
            checklist = project_contracts.Artifact("FINAL-CHECK", "final-check.md", "FINAL", "f1", "E001")
            errors: list[str] = []
            project_contracts.check_finalize_checklist(
                root, {checklist.artifact_id: checklist}, target, script, review, errors
            )
            self.assertTrue(any("ID、版本和范围" in error for error in errors))


    def test_project_finalize_checklist_rejects_missing_author_approval_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "final-check.md").write_text(
                "- 目标稿件产物 ID：P6-SCRIPT-E001\n"
                "- 目标稿件版本：v2\n"
                "- 定稿范围：E001\n"
                "- 对应 P7-REVIEW ID：P7-REVIEW-E001-v2\n"
                "- P7 验收结论：通过\n"
                "- 作者明确批准记录：\n",
                encoding="utf-8",
            )
            target = project_contracts.Artifact("FINALIZE-TARGET", "script.md", "APPROVED", "v2", "E001")
            script = project_contracts.Artifact("P6-SCRIPT-E001", "script.md", "APPROVED", "v2", "E001")
            review = project_contracts.Artifact("P7-REVIEW-E001-v2", "review.md", "REVIEW", "r1", "E001")
            checklist = project_contracts.Artifact("FINAL-CHECK", "final-check.md", "FINAL", "f1", "E001")
            errors: list[str] = []
            project_contracts.check_finalize_checklist(
                root, {checklist.artifact_id: checklist}, target, script, review, errors
            )
            self.assertTrue(any("作者明确批准记录" in error for error in errors))

    def test_project_p7_requires_approved_commission_and_outline(self) -> None:
        self.assertEqual(
            project_contracts.INPUTS["P7"],
            ("P0-SPEC", "P4-OUTLINE", "P6-SCRIPT-*", "P5-UNIT-*"),
        )
        self.assertEqual(
            project_contracts.APPROVED_INPUTS["P7"],
            ("P0-SPEC", "P4-OUTLINE", "P5-UNIT-*"),
        )

    def test_validator_rejects_missing_approved_p7_baseline_inputs(self) -> None:
        self.edit(
            "scripts/validate_project.py",
            '"P7": ("P0-SPEC", "P4-OUTLINE", "P5-UNIT-*"),',
            '"P7": ("P5-UNIT-*",),',
        )
        self.assertTrue(any('P7\": (\"P0-SPEC\", \"P4-OUTLINE\", \"P5-UNIT-*\")' in error for error in self.errors()))


class ProjectReadinessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def inspect(self, index: str = "00-项目索引.md", registry: str | None = None):
        return project_contracts.inspect_project(self.root, index, registry)

    def test_status_cli_accepts_no_stage_on_an_empty_project(self) -> None:
        result = subprocess.run(
            [sys.executable, project_contracts.__file__, "--root", str(self.root), "--project-status"],
            capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertTrue(result.stdout.startswith("PROJECT_STATE=UNINITIALIZED\n"))
        self.assertIn("先执行 P0", result.stdout)
        self.assertEqual(list(self.root.iterdir()), [])
        errors = project_contracts.validate(self.root, "P6", "entry", "00-项目索引.md", None, None)
        self.assertEqual(errors, self.inspect().errors)

    def test_missing_root_is_distinct_from_uninitialized_directory(self) -> None:
        state = project_contracts.inspect_project(self.root / "missing", "00-项目索引.md", None)
        self.assertEqual(state.state, "INVALID_ROOT")

    def test_existing_json_registry_and_custom_paths_use_same_parser(self) -> None:
        (self.root / "index.md").write_text("# Project\n", encoding="utf-8")
        template = REPOSITORY_ROOT / "skills" / "script-writing" / "templates" / "项目产物注册表.json"
        shutil.copyfile(template, self.root / "entries.json")
        state = self.inspect("index.md", "entries.json")
        self.assertEqual(state.state, "INITIALIZED", state.errors)
        self.assertTrue(state.uses_json)

    def test_legacy_index_is_recognized_without_a_json_registry(self) -> None:
        (self.root / "00-项目索引.md").write_text(
            "| 产物 ID | 权威路径/链接 | 状态 |\n"
            "|---|---|---|\n"
            "| P0-SPEC | project-spec.md | DRAFT |\n",
            encoding="utf-8",
        )
        state = self.inspect()
        self.assertEqual(state.state, "INITIALIZED", state.errors)
        self.assertFalse(state.uses_json)
        self.assertIn("P0-SPEC", state.registry)
        errors = project_contracts.validate(self.root, "P6", "entry", "00-项目索引.md", None, None)
        self.assertTrue(any("缺少必需输入登记：P5-UNIT-*" in error for error in errors))

    def test_missing_companion_and_corrupt_registry_are_unavailable(self) -> None:
        json_path = self.root / "00-项目索引.json"
        json_path.write_text("{invalid", encoding="utf-8")
        self.assertEqual(self.inspect().state, "INDEX_UNAVAILABLE")
        (self.root / "00-项目索引.md").write_text("# Project\n", encoding="utf-8")
        state = self.inspect()
        self.assertEqual(state.state, "INDEX_UNAVAILABLE")
        self.assertIn("JSON 无法读取", state.errors[0])
        self.assertEqual(self.inspect(registry="missing.json").state, "INDEX_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
