#!/usr/bin/env python3
"""Check the skill package definition and local references, not project scripts."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPOSITORY_ROOT / "skills" / "script-writing"
PROJECT_SCRIPTS = SKILL_ROOT / "scripts"
sys.path.insert(0, str(PROJECT_SCRIPTS))

import validate_project as project_contracts


EXPECTED_STAGES = (
    "P0-立项与素材.md",
    "P1-素材分析.md",
    "P2-创作定位与改编.md",
    "P3-故事构建.md",
    "P4-故事总纲.md",
    "P5-单元规划.md",
    "P6-剧本创作.md",
    "P7-剧本验收.md",
)
EXPECTED_STAGE_DIRS = (
    "P0-立项与素材/",
    "P1-素材分析/",
    "P2-创作定位与改编/",
    "P3-故事构建/",
    "P4-故事总纲/",
    "P5-单元规划/",
    "P6-剧本创作/",
    "P7-剧本验收/",
)
REQUIRED_REFERENCES = (
    "剧本格式规范.md",
    "产物目录结构.md",
    "输入定位与读取.md",
    "Finalize-定稿归档.md",
    "阶段瞄点使用.md",
    "scene-dramaturgy.md",
    "character-conflict.md",
    "narrative-emotion.md",
    "action-performance.md",
    "dialogue-writing.md",
)
INPUT_CONTRACTS = {
    "P0-立项与素材.md": ("CHAT-REQUEST", "PROJECT-INDEX", "P0-SOURCES", "SRC-{SOURCE_ID}"),
    "P1-素材分析.md": ("P0-SPEC", "P0-SOURCES", "SRC-{SOURCE_ID}"),
    "P2-创作定位与改编.md": ("P0-SPEC", "P1-ANALYSIS", "CHAT-REQUEST"),
    "P3-故事构建.md": ("P0-SPEC", "P2-DECISIONS", "CHAT-REQUEST"),
    "P4-故事总纲.md": ("P3-STORY", "P0-SPEC", "P4-OUTLINE"),
    "P5-单元规划.md": ("P4-OUTLINE", "P0-SPEC", "P5-UNIT-{UNIT_ID}"),
    "P6-剧本创作.md": ("P5-UNIT-{UNIT_ID}", "P0-SPEC", "P4-OUTLINE", "P6-SCRIPT-{UNIT_ID}", "P5-NARRATIVE-LEDGER"),
    "P7-剧本验收.md": ("P6-SCRIPT-{UNIT_ID}", "P4-OUTLINE", "P5-UNIT-{UNIT_ID}", "P0-SPEC", "P5-NARRATIVE-LEDGER"),
}
OUTPUT_CONTRACTS = {
    "P0-立项与素材.md": ("P0-SPEC", "PROJECT-INDEX", "P0-SOURCES"),
    "P1-素材分析.md": ("P1-ANALYSIS",),
    "P2-创作定位与改编.md": ("P2-DECISIONS",),
    "P3-故事构建.md": ("P3-STORY",),
    "P4-故事总纲.md": ("P4-OUTLINE", "P4-CHAR-{CHAR_ID}", "WORLD-KB-INDEX", "PEOPLE-REL-INDEX"),
    "P5-单元规划.md": ("P5-UNIT-{UNIT_ID}", "P5-SCENES-{UNIT_ID}", "P5-NARRATIVE-LEDGER"),
    "P6-剧本创作.md": ("P6-SCRIPT-WHOLE", "P6-SCRIPT-{UNIT_ID}"),
    "P7-剧本验收.md": ("P7-REVIEW-{SCOPE}-{VERSION}",),
}
PHASE_LAYERS = {
    "P0-立项与素材.md": ("L1", "L2", "L3", "L4", "L5"),
    "P1-素材分析.md": ("L1", "L2"),
    "P2-创作定位与改编.md": ("L1", "L2", "L3", "L4"),
    "P3-故事构建.md": ("L1", "L2"),
    "P4-故事总纲.md": ("L2", "L4"),
    "P5-单元规划.md": ("L2", "L3", "L4"),
    "P6-剧本创作.md": (),
    "P7-剧本验收.md": ("L2", "L3", "L4", "L5"),
}
INTERNAL_MARKERS = {
    "P0-立项与素材.md": ("P0-D-PROFILE", "P0-D-REGISTRY", "P0-D-SOURCE", "P0-G-READY"),
    "P1-素材分析.md": ("P1-M-ANALYSIS", "P1-D-SOURCE", "P1-D-SOURCE-LEDGER", "P1-M-COVERAGE"),
    "P2-创作定位与改编.md": ("P2-D-ADAPT", "P2-M-DECISION", "P2-D-RECORD"),
    "P3-故事构建.md": ("P3-M-STORY", "P3-D-SCOPE"),
    "P4-故事总纲.md": ("P4-D-BASELINE", "P4-M-OUTLINE", "P4-D-STATE"),
    "P5-单元规划.md": ("P5-D-UNIT-MAP", "P5-M-SEGMENT", "P5-D-UNIT-LEDGER"),
    "P6-剧本创作.md": ("P6-M1", "P6-M2", "P6-M3", "P6-M4", "P6-M5", "P6-M6", "P6-M7", "P6-V-MACHINE", "P6-V-READ"),
    "P7-剧本验收.md": ("P7-V-REGRESSION", "P7-M-REVIEW", "P7-D-FINDINGS"),
}
CONTROL_INPUTS = {
    "P0": ("CHAT-REQUEST", "PROJECT-INDEX"),
    "P1": ("P0-SPEC", "P0-SOURCES", "SRC-{SOURCE_ID}"),
    "P2": ("P0-SPEC", "P1-ANALYSIS", "CHAT-REQUEST"),
    "P3": ("P0-SPEC", "P2-DECISIONS", "CHAT-REQUEST"),
    "P4": ("P3-STORY", "P0-SPEC"),
    "P5": ("P4-OUTLINE", "P0-SPEC", "P5-UNIT-{UNIT_ID}"),
    "P6": ("P5-UNIT-{UNIT_ID}", "P4-OUTLINE", "P6-SCRIPT-{UNIT_ID}", "P0-SPEC", "P5-NARRATIVE-LEDGER"),
    "P7": ("P6-SCRIPT-{UNIT_ID}", "P4-OUTLINE", "P5-UNIT-{UNIT_ID}", "P0-SPEC", "P5-NARRATIVE-LEDGER"),
    "Finalize": ("FINALIZE-TARGET",),
}
PHASE_TEMPLATES = {
    "P0": ("项目规格卡.md", "项目索引.md", "项目产物注册表.json", "素材来源清单.md"),
    "P1": ("素材分析.md",),
    "P2": ("改编决策表.md",),
    "P3": ("故事方案.md",),
    "P4": ("故事总纲.md", "人物档案.md"),
    "P5": ("单元大纲.md", "分场提纲.md", "叙事信息台账.md"),
    "P6": ("剧本正文.md",),
    "P7": ("剧本验收报告.md",),
    "Finalize": ("定稿检查单.md",),
}
MARKDOWN_LINK = re.compile(r"\]\((?P<target>[^)\s]+)(?:\s+[^)]*)?\)")
TEMPLATE_REFERENCE = re.compile(chr(96) + r"(?P<target>templates/[^" + chr(96) + r"]+)" + chr(96))


def table_cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip("|").split("|")]


def output_path_is_mapped(stage: str, expected_path: str, mapped_path: str) -> bool:
    """Check controller output routes against the authoritative stage artifact map.

    P6's controller path is a stable logical location. The artifact map resolves
    that location to the current draft path and documents its later Finalize
    migration to the parallel final directory.
    """
    if expected_path in mapped_path:
        return True
    p6_prefix = "P6-剧本创作/"
    if stage != "P6" or not expected_path.startswith(p6_prefix):
        return False
    relative_path = expected_path[len(p6_prefix):]
    draft_path = f"`{p6_prefix}底稿/{relative_path}`"
    return draft_path in mapped_path and "定稿/" in mapped_path


def validate(skill_root: Path) -> list[str]:
    errors: list[str] = []
    skill_file = skill_root / "SKILL.md"
    if not skill_file.is_file():
        return [f"Missing SKILL.md: {skill_file}"]

    skill_text = skill_file.read_text(encoding="utf-8-sig")
    frontmatter_match = re.match(
        r"\A---\r?\n(?P<body>.*?)\r?\n---(?:\r?\n|\Z)",
        skill_text,
        flags=re.DOTALL,
    )
    if not frontmatter_match:
        errors.append("SKILL.md must start with a YAML frontmatter block.")
        frontmatter = ""
    else:
        frontmatter = frontmatter_match.group("body")

    name_match = re.search(r"(?m)^name:\s*([a-z0-9-]+)\s*$", frontmatter)
    if not name_match:
        errors.append("Frontmatter must contain a lowercase hyphen-case name.")
    elif name_match.group(1) != skill_root.name:
        errors.append(
            f"Frontmatter name '{name_match.group(1)}' does not match "
            f"folder name '{skill_root.name}'."
        )

    description_match = re.search(r"(?m)^description:\s*(\S.*)$", frontmatter)
    if not description_match:
        errors.append("Frontmatter must contain a non-empty description.")
    elif len(description_match.group(1).strip().strip("\"'")) > 1024:
        errors.append("Frontmatter description exceeds 1024 characters.")

    for stage_file in EXPECTED_STAGES:
        stage_path = skill_root / "references" / stage_file
        if not stage_path.is_file():
            errors.append(f"Missing stage method: references/{stage_file}")
            continue
        stage_text = stage_path.read_text(encoding="utf-8-sig")
        required_headings = ("职责", "输入", "产物契约")
        if stage_file == "P6-剧本创作.md":
            required_headings += ("P6-M｜写作方法", "检查与产物")
        else:
            required_headings += ("执行方法",)
        for required_heading in required_headings:
            if not re.search(rf"(?m)^##\s+{required_heading}\s*$", stage_text):
                errors.append(f"{stage_file} is missing the {required_heading} section.")
        if not re.search(r"(?m)^##\s+(确认与交接|交接与完成|完成检查)\s*$", stage_text):
            errors.append(f"{stage_file} is missing a handoff/completion section.")
        if not re.search(r"(?m)^###\s+输入定位契约\s*$", stage_text):
            errors.append(f"{stage_file} is missing its input locator contract.")
        stage_code = stage_file.split("-", 1)[0]
        for layer in PHASE_LAYERS[stage_file]:
            if not re.search(rf"(?m)^###\s+{stage_code}-{layer}｜", stage_text):
                errors.append(f"{stage_file} is missing its stage-local {stage_code}-{layer} route.")
        for marker in INTERNAL_MARKERS[stage_file]:
            if not re.search(rf"(?m)^###\s+`?{re.escape(marker)}`?｜", stage_text):
                errors.append(f"{stage_file} is missing its internal semantic marker heading {marker}.")
        for input_id in INPUT_CONTRACTS.get(stage_file, ()):
            if input_id not in stage_text:
                errors.append(f"{stage_file} input contract is missing {input_id}.")
        for output_id in OUTPUT_CONTRACTS.get(stage_file, ()):
            if output_id not in stage_text:
                errors.append(f"{stage_file} artifact contract is missing {output_id}.")
        stage_code = stage_file.split("-", 1)[0]
        if not re.search(r"(?m)^##\s+阶段验证命令（文件化项目必须执行）\s*$", stage_text):
            errors.append(f"{stage_file} is missing its mandatory project-validation command section.")
        for phase in (("output", "handoff") if stage_code == "P0" else ("entry", "output", "handoff")):
            if f"--stage {stage_code} --phase {phase}" not in stage_text:
                errors.append(f"{stage_file} is missing the {stage_code}/{phase} project-validation command.")

    for reference in REQUIRED_REFERENCES:
        if not (skill_root / "references" / reference).is_file():
            errors.append(f"Missing required reference: references/{reference}")

    finalize_method = skill_root / "references" / "Finalize-定稿归档.md"
    if finalize_method.is_file():
        finalize_text = finalize_method.read_text(encoding="utf-8-sig")
        if not re.search(r"(?m)^##\s+定稿验证命令（文件化项目必须执行）\s*$", finalize_text):
            errors.append("Finalize method is missing its mandatory project-validation command section.")
        for phase in ("output", "handoff"):
            if f"--stage Finalize --phase {phase}" not in finalize_text:
                errors.append(f"Finalize method is missing the Finalize/{phase} project-validation command.")

    p7_template = skill_root / "templates" / "剧本验收报告.md"
    if p7_template.is_file():
        p7_template_text = p7_template.read_text(encoding="utf-8-sig")
        for required_field in (
            "稿件产物 ID", "稿件版本", "验收范围",
            "委托/交付要求版本及状态", "P0-SPEC 版本及状态",
            "P4 总纲版本及批准状态", "对应 P5 单元大纲版本及批准状态", "实际读取覆盖", "总体结论",
            "唯一被验收版本", "依据文件及条款/节点", "实际差异与正文证据", "严重度",
        ):
            if required_field not in p7_template_text:
                errors.append(f"P7 report template is missing acceptance evidence field: {required_field}.")

    finalize_template = skill_root / "templates" / "定稿检查单.md"
    if finalize_template.is_file():
        finalize_template_text = finalize_template.read_text(encoding="utf-8-sig")
        for required_field in (
            "目标稿件产物 ID", "目标稿件版本", "定稿范围",
            "对应 P7-REVIEW ID", "P7 验收结论", "作者明确批准记录",
        ):
            if required_field not in finalize_template_text:
                errors.append(f"Finalize checklist template is missing P7/author approval field: {required_field}.")

    project_validator = skill_root / "scripts" / "validate_project.py"
    if project_validator.is_file():
        project_validator_text = project_validator.read_text(encoding="utf-8-sig")
        for required_rule in (
            "def check_finalize_gate(",
            "def check_finalize_checklist(",
            'document_field(review_text, "总体结论") == "通过"',
            "唯一被验收版本",
            "对应 P5 单元大纲版本及批准状态",
            "FINALIZE-TARGET 必须与唯一一个 P6-SCRIPT",
            '"P7": ("P0-SPEC", "P4-OUTLINE", "P5-UNIT-*")',
            "作者明确批准记录必须明确指向目标稿件 ID、版本和范围",
        ):
            if required_rule not in project_validator_text:
                errors.append(f"Project-time validator is missing the P7-to-Finalize gate: {required_rule}.")
    else:
        errors.append("Missing project-time validator: scripts/validate_project.py")

    directory_map = skill_root / "references" / "产物目录结构.md"
    directory_text = ""
    if directory_map.is_file():
        directory_text = directory_map.read_text(encoding="utf-8-sig")
        for stage in range(8):
            if not re.search(rf"(?m)^\|\s*P{stage}\s*\|", directory_text):
                errors.append(f"Artifact path map is missing P{stage}.")
        for stage_dir in EXPECTED_STAGE_DIRS:
            if stage_dir not in directory_text:
                errors.append(f"Default artifact tree is missing {stage_dir}")
        if not re.search(r"(?m)^\|\s*Finalize\s*\|", directory_text):
            errors.append("Artifact path map is missing Finalize.")
        artifact_rows = [
            line
            for line in directory_text.splitlines()
            if re.match(r"^\|\s*(?:P[0-7]|Finalize)\s*\|", line)
        ]
        for row in artifact_rows:
            if len(row.strip("|").split("|")) != 4:
                errors.append(f"Artifact map row must have four columns: {row[:60]}")
        if len(artifact_rows) != 9:
            errors.append("Artifact map must contain P0-P7 and one Finalize row.")
        for artifact_id in (
            "PROJECT-INDEX",
            "CHAT-REQUEST",
            "P0-SPEC",
            "P0-SOURCES",
            "P1-ANALYSIS",
            "P2-DECISIONS",
            "P3-STORY",
            "P4-OUTLINE",
            "P4-CHAR-{CHAR_ID}",
            "WORLD-KB-INDEX",
            "PEOPLE-REL-INDEX",
            "P5-UNIT-{UNIT_ID}",
            "P5-SCENES-{UNIT_ID}",
            "P5-NARRATIVE-LEDGER",
            "P6-SCRIPT-WHOLE",
            "P6-SCRIPT-{UNIT_ID}",
            "P7-REVIEW-{SCOPE}-{VERSION}",
            "FINALIZE-TARGET",
            "FINAL-CHECK",
        ):
            if artifact_id not in directory_text:
                errors.append(f"Canonical artifact ID map is missing {artifact_id}.")

    index_template = skill_root / "templates" / "项目索引.md"
    if not index_template.is_file():
        errors.append("Missing template: templates/项目索引.md")
    else:
        index_text = index_template.read_text(encoding="utf-8-sig")
        for required_field in (
            "当前阶段（P0–P7）",
            "本轮目标产物 ID",
            "下一步",
            "原作/故事总体边界与完成状态",
            "当前可用素材范围 / 本项目改编覆盖范围",
            "作品/系列收束目标",
            "用户期望单元数及性质（硬性要求/目标/参考/未指定）",
            "P5 拆分统计（覆盖范围、实际单元数、单集/单元时长估算、总时长）",
            "P5 规格对照与作者决定（无冲突写“无”；有冲突记录差异与作者选择）",
            "实际读取范围",
            "长篇续写位置",
            "最后完成的集/单元/场",
            "尚未兑现的承诺",
        ):
            if required_field not in index_text:
                errors.append(f"Project-index template is missing: {required_field}")
        if "00-项目索引.json" not in index_text or "唯一机器产物注册表" not in index_text:
            errors.append("Project-index template must route machine artifacts to the authoritative JSON registry.")
        if any(line.startswith("| 产物 ID |") for line in index_text.splitlines()):
            errors.append("Project-index template must not maintain a second Markdown artifact registry.")
        read_log_header = next(
            (line for line in index_text.splitlines() if line.startswith("| 瞄点 |")),
            "",
        )
        if len(table_cells(read_log_header)) != 7:
            errors.append("Project-index read log must have seven columns.")

    registry_template = skill_root / "templates" / "项目产物注册表.json"
    if not registry_template.is_file():
        errors.append("Missing template: templates/项目产物注册表.json")
    else:
        try:
            import json
            registry_data = json.loads(registry_template.read_text(encoding="utf-8-sig"))
            if registry_data.get("schema_version") != "1.0" or not isinstance(registry_data.get("artifacts"), list):
                errors.append("Project artifact registry template must use schema_version 1.0 and an artifacts array.")
            required_registry_keys = set(project_contracts.REGISTRY_ARTIFACT_FIELDS)
            expected_root_keys = set(project_contracts.REGISTRY_REQUIRED_FIELDS)
            expected_axis_keys = set(project_contracts.REGISTRY_AXIS_FIELDS)
            if set(registry_data) != expected_root_keys:
                errors.append("Project registry template root fields differ from the Python project-validator contract.")
            if set(registry_data.get("axes", {})) != expected_axis_keys:
                errors.append("Project registry template L-axis fields differ from the Python project-validator contract.")
            for position, artifact in enumerate(registry_data.get("artifacts", [])):
                if not isinstance(artifact, dict) or not required_registry_keys.issubset(artifact):
                    errors.append(f"Project registry template record {position} is missing required typed fields.")
            schema_path = skill_root / "schemas" / "project-artifact-registry.schema.json"
            if schema_path.is_file():
                schema = json.loads(schema_path.read_text(encoding="utf-8-sig"))
                if set(schema.get("required", ())) != expected_root_keys:
                    errors.append("Project registry JSON Schema root fields differ from the Python project-validator contract.")
                if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
                    errors.append("Project registry JSON Schema root must be a closed object, matching the Python validator.")
                axis_schema = schema.get("properties", {}).get("axes", {})
                if set(axis_schema.get("required", ())) != expected_axis_keys:
                    errors.append("Project registry JSON Schema L-axis fields differ from the Python project-validator contract.")
                axis_properties = axis_schema.get("properties", {})
                for axis in expected_axis_keys:
                    if axis_properties.get(axis, {}).get("type") != "string":
                        errors.append(f"Project registry JSON Schema axis must be a string: {axis}.")
                artifact_schema = schema.get("$defs", {}).get("artifact", {})
                if set(artifact_schema.get("required", ())) != required_registry_keys:
                    errors.append("Project registry JSON Schema artifact fields differ from the Python project-validator contract.")
                artifact_properties = artifact_schema.get("properties", {})
                for field in ("artifact_id", "title", "stage", "path", "scope", "anchors", "version", "status"):
                    if artifact_properties.get(field, {}).get("type") != "string":
                        errors.append(f"Project registry JSON Schema field must be a string: {field}.")
                if set(artifact_properties.get("stage", {}).get("enum", ())) != set(project_contracts.STAGES):
                    errors.append("Project registry JSON Schema stage enum differs from the Python validator.")
                if set(artifact_properties.get("status", {}).get("enum", ())) != project_contracts.REGISTRY_STATUSES:
                    errors.append("Project registry JSON Schema status enum differs from the Python validator.")
                upstream_schema = artifact_properties.get("upstream", {})
                if upstream_schema.get("type") != "array" or upstream_schema.get("items", {}).get("type") != "string":
                    errors.append("Project registry JSON Schema upstream must be a string array.")
        except (OSError, ValueError, AttributeError) as exc:
            errors.append(f"Project artifact registry template is invalid JSON: {exc}")
    for schema_name in ("project-artifact-registry.schema.json", "stage-records.schema.json", "source-copy-index.schema.json"):
        schema_path = skill_root / "schemas" / schema_name
        if not schema_path.is_file():
            errors.append(f"Missing schema: schemas/{schema_name}")
            continue
        try:
            import json
            schema_data = json.loads(schema_path.read_text(encoding="utf-8-sig"))
            if schema_data.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
                errors.append(f"Schema must declare JSON Schema 2020-12: schemas/{schema_name}")
            if schema_name == "source-copy-index.schema.json":
                required = {"schema_version", "source_id", "source_path", "source_version", "source_range", "anchor", "segments"}
                if set(schema_data.get("required", ())) != required:
                    errors.append("Source-copy index schema fields differ from the project-validator contract.")
                if schema_data.get("additionalProperties") is not False:
                    errors.append("Source-copy index schema must reject unknown root fields.")
            if schema_name == "stage-records.schema.json":
                definitions = schema_data.get("$defs", {})
                for artifact_id, (definition_name, record_type, fields) in project_contracts.STRUCTURED_RECORD_CONTRACTS.items():
                    definition = definitions.get(definition_name, {})
                    properties = definition.get("properties", {})
                    expected_fields = {"schema_version", "record_type", *fields}
                    if set(definition.get("required", ())) != expected_fields:
                        errors.append(f"Stage JSON Schema fields differ from Python contract for {artifact_id}.")
                    if definition.get("additionalProperties") is not False:
                        errors.append(f"Stage JSON Schema must reject unknown fields for {artifact_id}.")
                    if properties.get("record_type", {}).get("const") != record_type or properties.get("schema_version", {}).get("const") != "1.0":
                        errors.append(f"Stage JSON Schema type/version differs from Python contract for {artifact_id}.")
                    for enum_field, allowed in project_contracts.STRUCTURED_ENUMS.items():
                        if enum_field in properties and set(properties[enum_field].get("enum", ())) != allowed:
                            errors.append(f"Stage JSON Schema enum differs from Python contract: {artifact_id}.{enum_field}.")
                    for array_field in project_contracts.STRUCTURED_ARRAY_FIELDS:
                        if array_field in properties and (properties[array_field].get("type") != "array" or properties[array_field].get("items", {}).get("type") != "string"):
                            errors.append(f"Stage JSON Schema array type differs from Python contract: {artifact_id}.{array_field}.")
                    for string_field in project_contracts.STRUCTURED_STRING_FIELDS[record_type]:
                        if string_field in properties and properties[string_field].get("type") != "string" and "enum" not in properties[string_field]:
                            errors.append(f"Stage JSON Schema string type differs from Python contract: {artifact_id}.{string_field}.")
                    id_field, id_pattern = project_contracts.STRUCTURED_ID_FIELDS[record_type]
                    if properties.get(id_field, {}).get("pattern") != "^" + id_pattern + "$":
                        errors.append(f"Stage JSON Schema ID pattern differs from Python contract: {artifact_id}.{id_field}.")
                    if record_type == "UNIT":
                        for number_field in ("duration_seconds", "body_characters"):
                            if set(properties.get(number_field, {}).get("type", ())) != {"integer", "null"}:
                                errors.append(f"Stage JSON Schema nullable integer differs from Python contract: {artifact_id}.{number_field}.")
        except (OSError, ValueError, AttributeError) as exc:
            errors.append(f"Invalid schema JSON schemas/{schema_name}: {exc}")

    source_template = skill_root / "templates" / "素材来源清单.md"
    if not source_template.is_file():
        errors.append("Missing template: templates/素材来源清单.md")
    else:
        source_text = source_template.read_text(encoding="utf-8-sig")
        for required_field in ("来源 ID", "权威路径/链接", "锚点", "已读范围", "未读范围"):
            if required_field not in source_text:
                errors.append(f"Source-register template is missing: {required_field}")
        source_header = next(
            (line for line in source_text.splitlines() if line.startswith("| 来源 ID |")),
            "",
        )
        if len(table_cells(source_header)) != 10:
            errors.append("Source-register table must have ten locator columns.")

    concept_template = skill_root / "templates" / "创作构想草案.md"
    if not concept_template.is_file():
        errors.append("Missing template: templates/创作构想草案.md")
    else:
        concept_text = concept_template.read_text(encoding="utf-8-sig")
        for required_heading in ("当前创作意图", "讨论形成的方向", "开放问题与下一步"):
            if f"## {required_heading}" not in concept_text:
                errors.append(f"Concept-draft template is missing section: {required_heading}")

    input_reference = skill_root / "references" / "输入定位与读取.md"
    if input_reference.is_file():
        input_text = input_reference.read_text(encoding="utf-8-sig")
        for required_section in ("四段定位", "每次文件化任务的解析顺序", "找不到或无法确认输入", "长任务读取记录"):
            if f"## {required_section}" not in input_text:
                errors.append(f"Input-location guide is missing section: {required_section}")

    p6_file = skill_root / "references" / "P6-剧本创作.md"
    if p6_file.is_file():
        p6_text = p6_file.read_text(encoding="utf-8-sig")
        controller_task_ids = (
            "P6-L-WRITE", "P6-L-DIAGNOSE", "P6-L-REVISE", "P6-L-POLISH",
            "P6-L-CONTINUITY", "P6-L-REVIEW", "P6-L-RECHECK", "P6-L-DELIVERY",
        )
        controller_start = skill_text.find("## P6 阶段入口")
        compact_controller = controller_start >= 0
        if controller_start < 0:
            # Transitional compatibility: before D09-01 merges, the current
            # controller still uses the former detailed P6 section heading.
            controller_start = skill_text.find("## P6 任务入口与纵向创作闭环")
        controller_end_candidates = [
            position for position in (
                skill_text.find("\n## P7/Finalize", controller_start),
                skill_text.find("\n### P7/Finalize 必读路由", controller_start),
                skill_text.find("\n## 纵向阶段 × 横向产物总控", controller_start),
            )
            if position > controller_start
        ] if controller_start >= 0 else []
        controller_end = min(controller_end_candidates) if controller_end_candidates else -1
        controller_text = skill_text[controller_start:controller_end] if controller_start >= 0 and controller_end > controller_start else ""
        if compact_controller:
            stage_page_target = "references/P6-剧本创作.md"
            controller_links = {
                match.group("target").split("#", 1)[0].split("?", 1)[0]
                for match in MARKDOWN_LINK.finditer(controller_text)
            }
            if stage_page_target not in controller_links:
                errors.append("SKILL.md must link the authoritative P6 stage page.")
        for task_id in controller_task_ids:
            if controller_text.count(f"`{task_id}`") != 1:
                errors.append(f"SKILL.md must index stable P6 task entry exactly once: {task_id}.")
        for marker in (
            "P6-M1", "P6-M2", "P6-M3", "P6-M4", "P6-M5", "P6-M6", "P6-M7",
            "P6-V-MACHINE", "P6-V-READ", "P6-V-HARD", "P6-V-METRIC",
            "P6-V-DIALOGUE", "P6-V-PROP",
        ):
            if marker not in p6_text:
                errors.append(f"P6 method is missing its stable method/check marker: {marker}.")
        # P6-M1 professional resource: verify actual linked file, unique heading locations
        # and the mandatory-reading route, not aesthetic quality of its text.
        scene_resource = skill_root / "references" / "scene-dramaturgy.md"
        scene_markers = tuple(f"P6-M1-L{number:02d}" for number in range(1, 6))
        if not re.search(r"必须完整阅读\[场景戏剧化与逐场创作\]\(scene-dramaturgy\.md\)", p6_text):
            errors.append("P6 must obligatorily route scene writing to the complete P6-M1 resource.")
        if not re.search(r"必须完整阅读\[场景戏剧化与逐场创作\]\(scene-dramaturgy\.md\)", p6_text):
            errors.append("P6 stage page must obligatorily link the complete P6-M1 resource.")
        if scene_resource.is_file():
            scene_text = scene_resource.read_text(encoding="utf-8-sig")
            found = re.findall(r"(?m)^## (P6-M1-L[0-9]+)｜", scene_text)
            if tuple(found) != scene_markers:
                errors.append("P6-M1 resource must have exactly five unique stable method headings in order.")
            for marker in scene_markers:
                if marker not in p6_text:
                    errors.append(f"P6-M1 route is missing method marker: {marker}.")
        if "P6-M1-L01" not in p6_text or "P6-M1-L05" not in p6_text:
            errors.append("P6 stage page must identify the P6-M1 method range.")
        # P6-M2 is a common professional-method module, not a medium/episode
        # branch. Require its full linked resource and unique scoped L headings.
        character_resource = skill_root / "references" / "character-conflict.md"
        character_markers = tuple(
            marker for group, count in ((1, 6), (2, 4), (3, 4))
            for marker in (f"P6-M2-L{group:02d}",) + tuple(
                f"P6-M2-L{group:02d}-L{number:02d}" for number in range(1, count + 1)
            )
        )
        if not re.search(r"必须完整阅读\[人物、关系与戏剧冲突\]\(character-conflict\.md\)", p6_text):
            errors.append("P6 must obligatorily route character/conflict tasks to the complete P6-M2 resource.")
        if not re.search(r"必须完整阅读\[人物、关系与戏剧冲突\]\(character-conflict\.md\)", p6_text):
            errors.append("P6 stage page must obligatorily link the complete P6-M2 resource.")
        if character_resource.is_file():
            character_text = character_resource.read_text(encoding="utf-8-sig")
            found = re.findall(r"(?m)^#{2,3} (P6-M2-L[0-9]+(?:-L[0-9]+)?)｜", character_text)
            if tuple(found) != character_markers:
                errors.append("P6-M2 resource must have exactly three groups and fourteen unique scoped method headings in order.")
            if len(re.findall(r"(?m)^## P6-M2-L[0-9]+｜", character_text)) != 3 or len(re.findall(r"(?m)^### P6-M2-L[0-9]+-L[0-9]+｜", character_text)) != 14:
                errors.append("P6-M2 group/method heading levels must match their scoped IDs.")
            for marker in character_markers:
                if f"`{marker}` |" not in p6_text:
                    errors.append(f"P6-M2 route is missing method marker: {marker}.")
        if "P6-M2-L01" not in p6_text or "P6-M2-L03" not in p6_text:
            errors.append("P6 stage page must identify the P6-M2 method range.")
        if scene_resource.is_file() and not re.search(r"必须完整阅读\[人物、关系与戏剧冲突\]\(character-conflict\.md\)", scene_text):
            errors.append("P6-M1 must obligatorily call the complete P6-M2 resource for character/conflict collaboration.")
        if re.findall(r"(?m)^### `P6-M2`｜([^\n]+)$", p6_text) != ["人物、关系与戏剧冲突"]:
            errors.append("P6-M2 must have one common character/conflict heading, not a medium/episode branch.")
        # P6-M3: four scoped groups, thirteen individual methods, and actual
        # mandatory routes from the stage, controller and both peer resources.
        narrative_resource = skill_root / "references" / "narrative-emotion.md"
        narrative_markers = tuple(
            marker for group, count in ((1, 3), (2, 5), (3, 3), (4, 2))
            for marker in (f"P6-M3-L{group:02d}",) + tuple(
                f"P6-M3-L{group:02d}-L{number:02d}" for number in range(1, count + 1)
            )
        )
        if not re.search(r"必须完整阅读\[叙事、信息与情感\]\(narrative-emotion\.md\)", p6_text):
            errors.append("P6 must obligatorily route narrative/emotion tasks to the complete P6-M3 resource.")
        if not re.search(r"必须完整阅读\[叙事、信息与情感\]\(narrative-emotion\.md\)", p6_text):
            errors.append("P6 stage page must obligatorily link the complete P6-M3 resource.")
        if narrative_resource.is_file():
            narrative_text = narrative_resource.read_text(encoding="utf-8-sig")
            found = re.findall(r"(?m)^#{2,3} (P6-M3-L[0-9]+(?:-L[0-9]+)?)｜", narrative_text)
            if tuple(found) != narrative_markers:
                errors.append("P6-M3 resource must have exactly four groups and thirteen unique scoped method headings in order.")
            if len(re.findall(r"(?m)^## P6-M3-L[0-9]+｜", narrative_text)) != 4 or len(re.findall(r"(?m)^### P6-M3-L[0-9]+-L[0-9]+｜", narrative_text)) != 13:
                errors.append("P6-M3 group/method heading levels must match their scoped IDs.")
            for marker in narrative_markers:
                if f"`{marker}` |" not in p6_text:
                    errors.append(f"P6-M3 route is missing method marker: {marker}.")
        if "P6-M3-L01" not in p6_text or "P6-M3-L04" not in p6_text:
            errors.append("P6 stage page must identify the P6-M3 method range.")
        for peer_name, peer_resource in (("P6-M1", scene_resource), ("P6-M2", character_resource)):
            if peer_resource.is_file() and not re.search(r"必须完整阅读\[叙事、信息与情感\]\(narrative-emotion\.md\)", peer_resource.read_text(encoding="utf-8-sig")):
                errors.append(f"{peer_name} must obligatorily call the complete P6-M3 resource for narrative/emotion collaboration.")
        if re.findall(r"(?m)^### `P6-M3`｜([^\n]+)$", p6_text) != ["叙事、信息与情感"]:
            errors.append("P6-M3 must have one common narrative/emotion heading, not a medium/episode branch.")
        # P6-M4: seven groups and eleven scoped submethods; the complete
        # professional resource carries the original action/continuity constraints.
        action_resource = skill_root / "references" / "action-performance.md"
        action_markers = tuple(
            marker for group, count in ((1, 0), (2, 0), (3, 2), (4, 3), (5, 2), (6, 2), (7, 2))
            for marker in (f"P6-M4-L{group:02d}",) + tuple(
                f"P6-M4-L{group:02d}-L{number:02d}" for number in range(1, count + 1)
            )
        )
        if not re.search(r"必须完整阅读\[戏剧行动与可表演场面\]\(action-performance\.md\)", p6_text):
            errors.append("P6 must obligatorily route action/performance tasks to the complete P6-M4 resource.")
        if not re.search(r"必须完整阅读\[戏剧行动与可表演场面\]\(action-performance\.md\)", p6_text):
            errors.append("P6 stage page must obligatorily link the complete P6-M4 resource.")
        if action_resource.is_file():
            action_text = action_resource.read_text(encoding="utf-8-sig")
            found = re.findall(r"(?m)^#{2,3} (P6-M4-L[0-9]+(?:-L[0-9]+)?)｜", action_text)
            if tuple(found) != action_markers:
                errors.append("P6-M4 resource must have exactly seven groups and eleven unique scoped method headings in order.")
            if len(re.findall(r"(?m)^## P6-M4-L[0-9]+｜", action_text)) != 7 or len(re.findall(r"(?m)^### P6-M4-L[0-9]+-L[0-9]+｜", action_text)) != 11:
                errors.append("P6-M4 group/method heading levels must match their scoped IDs.")
            for marker in action_markers:
                if f"`{marker}` |" not in p6_text:
                    errors.append(f"P6-M4 route is missing method marker: {marker}.")
        if "P6-M4-L01" not in p6_text or "P6-M4-L07" not in p6_text:
            errors.append("P6 stage page must identify the complete P6-M4 method range.")
        for peer_name, peer_resource in (("P6-M1", scene_resource), ("P6-M2", character_resource), ("P6-M3", narrative_resource)):
            if peer_resource.is_file() and not re.search(r"必须完整阅读\[戏剧行动与可表演场面\]\(action-performance\.md\)", peer_resource.read_text(encoding="utf-8-sig")):
                errors.append(f"{peer_name} must obligatorily call the P6-M4 resource for action/performance collaboration.")
        if action_resource.is_file():
            for rule in (
                "关键道具的初始位置、持有人、交接/使用过程及最终状态应可追溯",
                "只在影响行动理解时交代人物起始位置、相互距离、朝向、移动方向/路径和必要障碍",
                "只展开承担因果、人物、冲突、信息/情绪理解或连续性功能的动作",
                "关键情节信息应有观众可见/可听的依据",
                "无功能过场可简写，不添加装饰动作或逐帧拆动作",
                "不机械写齐每一环",
            ):
                if rule not in action_text:
                    errors.append(f"P6-M4 resource must preserve the migrated substantive constraint: {rule}.")
            if any(transition in text for text in (p6_text, skill_text, action_text) for transition in ("尚未迁移", "现行未迁移", "待迁移的环境声音", "现行配套约束")):
                errors.append("P6-M4 must not retain the superseded partial-migration instructions.")
        # P6-M5: six complete dialogue-writing groups and mandatory routes.
        dialogue_resource = skill_root / "references" / "dialogue-writing.md"
        dialogue_markers = tuple(f"P6-M5-L{number:02d}" for number in range(1, 7))
        if not re.search(r"必须完整阅读 \[对白与人物语言创作\]\(dialogue-writing\.md\)", p6_text):
            errors.append("P6 must obligatorily route dialogue and character-voice tasks to the complete P6-M5 resource.")
        if not re.search(r"必须完整阅读 \[对白与人物语言创作\]\(dialogue-writing\.md\)", p6_text):
            errors.append("P6 stage page must obligatorily link the complete P6-M5 resource.")
        if dialogue_resource.is_file():
            dialogue_text = dialogue_resource.read_text(encoding="utf-8-sig")
            found = re.findall(r"(?m)^## (P6-M5-L[0-9]+)｜", dialogue_text)
            if tuple(found) != dialogue_markers:
                errors.append("P6-M5 resource must have exactly six unique stable method headings in order.")
            for marker in dialogue_markers:
                if marker not in p6_text:
                    errors.append(f"P6-M5 route is missing method marker: {marker}.")
            for required in (
                "遮去姓名后", "不能/不愿直说的具体原因", "对手的真实回应",
                "有功能的直白台词", "称呼随身份、关系、场合和情绪变化",
                "只诊断时给出文本证据", "原著台词",
                "观众此刻必须知道的内容", "人物已知内容",
                "不以“说明越少越好”作为质量标准",
                "遮名测试", "直白复述测试", "删除测试",
                "模拟朗读", "实际朗读/排演计时", "真实计时",
                "整场回读", "前后回归", "实际正文收益",
                "P7 独立审稿和 Finalize 定稿职责保持不变",
            ):
                if required not in dialogue_text:
                    errors.append(f"P6-M5 resource is missing substantive dialogue method: {required}.")
            for peer_name, peer_resource in (("P6-M1", scene_resource), ("P6-M2", character_resource), ("P6-M3", narrative_resource), ("P6-M4", action_resource)):
                if peer_resource.is_file() and "[对白与人物语言创作](dialogue-writing.md)" not in peer_resource.read_text(encoding="utf-8-sig"):
                    errors.append(f"{peer_name} must obligatorily link the complete P6-M5 dialogue-writing resource for collaboration.")
        if not re.search(r"(?m)^### `P6-M5`｜对白与人物语言创作$", p6_text):
            errors.append("P6-M5 must have one stable common dialogue-method heading.")
        if "P6-M5-L01" not in p6_text or "P6-M5-L06" not in p6_text:
            errors.append("P6 stage page must identify the complete P6-M5 method range.")
        for route_term in ("说明性台词转化", "台词压缩与朗读检验", "角色声纹与整场精修回归"):
            if route_term not in p6_text:
                errors.append(f"P6 stage page must expose the P6-M5 routing capability: {route_term}.")

        # P6-M6/M7: preserve six stable anchors while enforcing the narrowed
        # post-draft measurement, evidence-sync and targeted-regression contracts.
        p6_time_markers = ("P6-M6-L01", "P6-M6-L02", "P6-M6-L03")
        p6_continuity_markers = ("P6-M7-L01", "P6-M7-L02", "P6-M7-L03")
        for marker in p6_time_markers + p6_continuity_markers:
            if marker not in p6_text:
                errors.append(f"P6 method anchor is missing: {marker}.")
            # M6/M7 method anchors are owned by the P6 stage page, not the controller.
        for heading in (
            "### `P6-M6-L01`｜正文体量与交付规格核对",
            "### `P6-M6-L02`｜正文表演时长估算",
            "### `P6-M6-L03`｜既有行动并行关系的计时与实测校准",
            "### `P6-M7-L01`｜本次正文依据与局部连续性核对",
            "### `P6-M7-L02`｜既有 P5 叙事信息台账的实际状态同步",
            "### `P6-M7-L03`｜修订影响范围定向回归",
        ):
            if p6_text.count(heading) != 1:
                errors.append(f"P6 stage page must define exactly one stable method heading: {heading}.")
        for required_rule in (
            "M6 只核对已经写出的正文，不设计戏剧",
            "硬性边界、目标值和参考值",
            "没有这些依据时，报告可核验的正文/对白字符数",
            "真实共享时段只计一次",
            "只有实际执行且有计时记录才标记为实测",
            "不要求对未涉及的事实类型逐项填表",
            "区分正文执行错误、上游依据缺项/冲突和资料未知",
            "项目已经建立 `P5-NARRATIVE-LEDGER`",
            "不创建、不补造、不强行执行",
            "只按台账既有字段、状态规则和权限更新实际正文位置/当前状态",
            "纯格式修改或不影响上述事项的语言调整，不自动升级为全量连续性审查",
            "未受影响正文保持不变",
            "P5 负责规划、稳定 ID、计划位置和兑现条件",
            "P7 独立核验计划与正文是否一致",
        ):
            if required_rule not in p6_text:
                errors.append(f"P6-M6/M7 is missing required narrowed responsibility: {required_rule}.")
        for forbidden in (
            "### `P6-M6-L01`｜叙事时间调度",
            "### `P6-M6-L02`｜叙事密度、晚进与早出",
            "### `P6-M7-L01`｜九类连续性状态核验",
            "必须执行 `P6-M6-L01`",
            "必须执行 `P6-M6-L02`",
            "九类连续性状态核验",
            "不要求对未涉及事实类型逐项填表",  # required above; this string is the explicit negative guardrail
        ):
            if forbidden in p6_text and forbidden != "不要求对未涉及事实类型逐项填表":
                errors.append(f"P6 retains a superseded M6/M7 scope: {forbidden}.")
        # M6/M7 triggers are validated through the task-entry table and the
        # applicable method sections below, not duplicated controller prose.
        task_entry_start = p6_text.find("## P6 任务入口与纵向创作闭环")
        task_entry_end = p6_text.find("\n## P6-M｜写作方法", task_entry_start)
        task_entry_text = p6_text[task_entry_start:task_entry_end] if task_entry_start >= 0 and task_entry_end > task_entry_start else ""
        task_routes = {
            "P6-L-WRITE": ("scene-dramaturgy.md", "character-conflict.md", "narrative-emotion.md", "action-performance.md"),
            "P6-L-DIAGNOSE": ("默认只读", "定位证据", "修复方向"),
            "P6-L-REVISE": ("授权", "回归"),
            "P6-L-POLISH": ("精修", "M5"),
            "P6-L-CONTINUITY": ("P6-M7-L01", "P6-M7-L02", "P6-M6-L01—L03"),
            "P6-L-REVIEW": ("P6-V-READ", "正文证据"),
            "P6-L-RECHECK": ("P6-V-READ", "P6-M7-L03"),
            "P6-L-DELIVERY": ("P6-V-READ", "P6-V-MACHINE"),
        }
        for task_id, required_terms in task_routes.items():
            task_row = next((line for line in task_entry_text.splitlines() if f"`{task_id}`" in line), "")
            if not task_row:
                errors.append(f"P6 stage page is missing task entry: {task_id}.")
                continue
            for required_term in required_terms:
                if required_term not in task_row:
                    errors.append(f"P6 stage task route {task_id} is missing: {required_term}.")
        for required_rule in (
            "局部请求直接进入目标任务",
            "不自动重跑整条工作链",
            "只读诊断/审查不改正文",
            "意见接受不等于修改授权",
            "受影响的完整专业方法",
            "返回最早负责阶段",
        ):
            if required_rule not in task_entry_text:
                errors.append(f"P6 stage page is missing its local-task routing rule: {required_rule}.")
        for legacy_anchor in (
            "P5-UNIT-{UNIT_ID}", "P0-SPEC", "P6-V-MACHINE", "P6-V-METRIC",
            "P5-NARRATIVE-LEDGER", "N", "H", "FB", "P", "O",
        ):
            if legacy_anchor not in p6_text:
                errors.append(f"P6 must preserve existing authoritative state/measurement contract: {legacy_anchor}.")
        for forbidden in ("新增连续性台账", "新增项目级状态字段", "默认对白语速"):
            if forbidden in p6_text or forbidden in skill_text:
                errors.append(f"P6 must not introduce a duplicate state system or invented timing default: {forbidden}.")

        # I09 integration contract: all five complete P6 professional resources
        # must remain reachable from the authoritative P6 stage method.
        professional_resources = (
            ("P6-M1", "scene-dramaturgy.md", "场景戏剧化与逐场创作"),
            ("P6-M2", "character-conflict.md", "人物、关系与戏剧冲突"),
            ("P6-M3", "narrative-emotion.md", "叙事、信息与情感"),
            ("P6-M4", "action-performance.md", "戏剧行动与可表演场面"),
            ("P6-M5", "dialogue-writing.md", "对白与人物语言创作"),
        )
        for module, filename, title in professional_resources:
            resource_path = skill_root / "references" / filename
            if not resource_path.is_file():
                errors.append(f"Missing complete P6 professional resource for {module}: references/{filename}.")
                continue
            resource_text = resource_path.read_text(encoding="utf-8-sig")
            if not re.search(rf"(?m)^# {re.escape(module)}｜{re.escape(title)}$", resource_text):
                errors.append(f"{filename} must identify its single authoritative {module} resource heading.")
            if p6_text.count(f"]({filename})") == 0:
                errors.append(f"P6 stage method must link the complete {module} resource: {filename}.")
            if module not in p6_text:
                errors.append(f"P6 stage page is missing the {module} method route.")
        for marker in ("P6-M6-L01", "P6-M6-L02", "P6-M6-L03", "P6-M7-L01", "P6-M7-L02", "P6-M7-L03"):
            if len(re.findall(rf"(?<![A-Z0-9-]){re.escape(marker)}(?![A-Z0-9-])", p6_text)) < 2:
                errors.append(f"P6 stage method must define and route {marker}.")
            # Detailed M6/M7 anchors are owned by the P6 stage page.
        self_check_heading = "### `P6-V-READ`｜作者通读、自检与交稿符合性"
        if p6_text.count(self_check_heading) != 1:
            errors.append("P6 must define exactly one P6-V-READ author self-check section.")
        for self_check_rule in (
            "真实通读整场/全文", "回看适用方法", "关键正文证据",
            "文本估算", "真实演员朗读/排演", "P7 独立审查",
            "Finalize 定稿", "已知高影响问题尚未处理",
            "创作质量审查、意见处置与复核/回归",
            "综合创作质量评价",
            "冻结被审查稿件的唯一版本",
            "多专业视角是同一审查主体",
            "接受：", "部分接受：", "不采纳：", "待作者决定：",
            "原问题是否由新正文证据实际关闭",
            "未受影响正文是否保持不变",
            "未完整读取不得宣称全稿审查或综合评价",
            "成立/基本成立但有局部问题/存在实质问题/未评价",
            "P6-V-READ 的任何作者自检、创作质量审查或综合评价均不构成 P7 独立定稿验收",
        ):
            if self_check_rule not in p6_text:
                errors.append(f"P6-V-READ is missing its creative-quality review/evaluation contract: {self_check_rule}.")
        for review_route in (
            "用户要求专业审查、质量诊断或综合评价时",
            "多专业视角是同一审查主体",
            "未完整读取不得宣称全稿审查或综合评价",
            "意见处置不是改稿授权",
            "涉及委托、已批准总纲/单元大纲符合性、全稿交付完整性或独立可行性定稿验收时，转 P7",
        ):
            if review_route not in p6_text:
                errors.append(f"P6 stage page is missing the P6-V-READ review contract: {review_route}.")
        acceptance_heading = "### P7/Finalize 必读路由"
        acceptance_start = skill_text.find(acceptance_heading)
        acceptance_end = skill_text.find("\n## 纵向阶段 × 横向产物总控", acceptance_start)
        acceptance_text = (
            skill_text[acceptance_start:acceptance_end]
            if 0 <= acceptance_start < acceptance_end else ""
        )
        for intent, target in (
            ("定稿验收", "references/P7-剧本验收.md"),
            ("锁定归档", "references/Finalize-定稿归档.md"),
        ):
            routes = [
                line for line in acceptance_text.splitlines()
                if line.startswith(f"- **{intent}**")
                and any(
                    match.group("target") == target
                    for match in MARKDOWN_LINK.finditer(line)
                )
            ]
            if len(routes) != 1:
                errors.append(f"SKILL.md is missing or duplicates the P7/Finalize acceptance route: {intent} → {target}.")
        for controller_route in (
            "只读诊断/审查不改正文",
            "受影响的完整专业方法",
            "返回最早负责阶段",
        ):
            if controller_route not in p6_text:
                errors.append(f"P6 stage page is missing its task-routing rule: {controller_route}.")
        for required_route in (
            "必须完整阅读[场景戏剧化与逐场创作](scene-dramaturgy.md)",
            "必须完整阅读[人物、关系与戏剧冲突](character-conflict.md)",
            "必须完整阅读[叙事、信息与情感](narrative-emotion.md)",
            "必须完整阅读[戏剧行动与可表演场面](action-performance.md)",
            "必须完整阅读 [对白与人物语言创作](dialogue-writing.md)",
        ):
            if required_route not in p6_text:
                errors.append(f"P6 stage method is missing mandatory complete-resource route: {required_route}.")

        if "templates/剧本正文.md" not in p6_text:
            errors.append("P6产物契约 must identify the screenplay-body template.")
        if "[剧本格式规范](剧本格式规范.md)" not in p6_text:
            errors.append("P6 method must link to references/剧本格式规范.md.")
        if "[剧本正文骨架](../templates/剧本正文.md)" not in p6_text:
            errors.append("P6 method must link separately to templates/剧本正文.md.")
        for required_rule in ("P0-SPEC", "P5-UNIT-{UNIT_ID}", "P5 交代故事边界、关键事件及其因果，不规定戏必须怎样演", "人物当下的处境、所求和关系", "没有提供的具体事实保持未知", "P6-V-READ` 作者自检和朗读/排演复核已完成", "不代表情节符合细纲"):
            if required_rule not in p6_text:
                errors.append(f"P6 method is missing the creative-first drafting contract: {required_rule}.")
        for required_rule in ("动作行写“接过”但本句未定位来源", "不机械写齐每一环", "项目未提供实测/作者指定的对白语速", "只报告正文与对白字符数"):
            if required_rule not in p6_text:
                errors.append(f"P6 method is missing the timing/form/continuity rule: {required_rule}.")
        for required_rule in ("行动链与人物反应", "情绪与可执行表演", "空间与道具连续", "节奏、视听依据与取舍"):
            if required_rule not in p6_text:
                errors.append(f"P6 method is missing the consolidated performability rule: {required_rule}.")
        if re.search(r"(?m)^#{2,3} P6-[FR]｜", p6_text):
            errors.append("P6 must not branch writing methods by medium form or episode relation.")
        if re.search(r"(?m)^## 路由轴$|^### P6-L[1-5]｜", p6_text):
            errors.append("P6 must consume the project routes already resolved by P0/P5.")

    p7_file = skill_root / "references" / "P7-剧本验收.md"
    if p7_file.is_file():
        p7_text = p7_file.read_text(encoding="utf-8-sig")
        if not p7_text.startswith("# P7｜剧本验收"):
            errors.append("P7 stage page must use the official title: P7｜剧本验收.")
        if "templates/审查报告.md" in p7_text:
            errors.append("P7 stage page must reference templates/剧本验收报告.md, not the superseded review template.")
        if "templates/剧本验收报告.md" not in p7_text:
            errors.append("P7 stage page is missing the official acceptance report template reference.")
        for required_rule in (
            "委托",
            "已批准故事总纲",
            "对应单元大纲",
            "事实与连续性一致性",
            "可行性",
            "完整交付",
            "通过、附条件通过/待补证、不通过",
            "唯一被验收版本",
            "P7 只报告问题及验收结论，不直接改写剧本",
        ):
            if required_rule not in p7_text:
                errors.append(f"P7 final-acceptance contract is missing: {required_rule}.")
        for required_rule in (
            "P7 是**独立定稿验收主体**",
            "P7 默认只读",
            "不负责创作、重构、润色、修订正文",
            "验收前，明确记录",
            "全稿验收：",
            "不得以抽样、摘要或局部样本推断全稿通过",
            "每项正式不符合项至少具备",
            "通过、附条件通过/待补证、不通过",
            "只有“通过”结论可以交接至 Finalize",
            "均须先关闭阻断项",
            "纯审美偏好",
            "修订后必须以新版本重新验收",
            "不得新建第二份问题台账或重复状态源",
        ):
            if required_rule not in p7_text:
                errors.append(f"P7 independent-acceptance contract is missing: {required_rule}.")
        if "P6-V-READ 是作者交稿前自检，不能替代 P7 独立验收" not in p7_text:
            errors.append("P7 must preserve the independent-review boundary from P6-V-READ.")
        if "不负责评价剧本艺术表达优劣" not in p7_text:
            errors.append("P7 must not duplicate P6 creative-quality review.")
        if "P5-UNIT-*" not in project_contracts.APPROVED_INPUTS.get("P7", ()):
            errors.append("Project-time P7 validation must require an approved P5 unit outline.")

    finalize_method = skill_root / "references" / "Finalize-定稿归档.md"
    if finalize_method.is_file():
        finalize_text = finalize_method.read_text(encoding="utf-8-sig")
        for required_rule in (
            "P7 已通过",
            "P7-REVIEW-{SCOPE}-{VERSION}",
            "验收结论为“通过”",
            "稿件产物 ID、版本和范围必须与",
            "作者明确批准",
            "P7 的“通过”不是作者批准",
            "不得进入 FINAL 定稿归档",
            "不重新执行 P7",
            "不重做 P6 创作质量审查",
            "FINAL-CHECK",
            "未实际运行或未通过 handoff",
        ):
            if required_rule not in finalize_text:
                errors.append(f"Finalize handoff contract is missing: {required_rule}.")

    screenplay_template = skill_root / "templates" / "剧本正文.md"
    if not screenplay_template.is_file():
        errors.append("Missing template: templates/剧本正文.md")
    else:
        template_text = screenplay_template.read_text(encoding="utf-8-sig")
        for required_content in ("## EP01", "EP01-SC001", "人物：", "△", "人物名", "对白"):
            if required_content not in template_text:
                errors.append(
                    f"Screenplay-body template is missing required structure: {required_content}"
                )
        if "## 格式规范" in template_text or "## 本技能主要作品形态" in template_text or "## 剧本正文" in template_text:
            errors.append("Screenplay-body template must contain only the delivery skeleton, not a duplicate format specification.")

    format_reference = skill_root / "references" / "剧本格式规范.md"
    if format_reference.is_file():
        format_text = format_reference.read_text(encoding="utf-8-sig")
        for required_rule in ("不加入镜号、景别、机位、焦段", "不替导演决定取景和镜头组织"):
            if required_rule not in format_text:
                errors.append(f"Screenplay format reference is missing the drama/camera boundary: {required_rule}.")
        for required_heading in ("## 正文层级", "## 人物表", "## 动作、环境与对白排版", "## 特殊声音与文字", "## 瞄点标记与场景引用", "## 统一格式示例", "## 格式校验"):
            if required_heading not in format_text:
                errors.append(f"Screenplay-format reference is missing: {required_heading}")

    character_template = skill_root / "templates" / "人物档案.md"
    if character_template.is_file() and "人物档案 ID（P4-CHAR-{CHAR_ID}" not in character_template.read_text(encoding="utf-8-sig"):
        errors.append("Character-profile template must require a stable P4-CHAR artifact ID.")

    project_spec_template = skill_root / "templates" / "项目规格卡.md"
    if project_spec_template.is_file():
        spec_text = project_spec_template.read_text(encoding="utf-8-sig")
        for required_field in (
            "媒介与制作规格", "分集叙事关系", "写作工作单元",
            "故事/原作总体边界与完成状态", "当前实际可用输入范围",
            "本项目创作/改编覆盖范围", "作品与系列收束目标",
            "当前剧本交付范围", "用户期望集数/单元数及性质",
            "P5 内容拆分后统计的实际集数/单元数、单集时长与总时长",
            "短剧单集正文上限", "短剧单集目标时长/允许区间",
        ):
            if required_field not in spec_text:
                errors.append(f"Project-spec template is missing the production-shape field: {required_field}.")

    unit_template = skill_root / "templates" / "单元大纲.md"
    if unit_template.is_file():
        unit_text = unit_template.read_text(encoding="utf-8-sig")
        for required_field in ("媒介/制作规格", "分集叙事关系", "本单元目标时长/篇幅", "时长估算", "主事件 ID", "对应 ARC-ID", "单元在最终作品中的功能", "事件处理", "一句话复述", "人物作出什么选择并造成什么结果"):
            if required_field not in unit_text:
                errors.append(f"Unit-outline template is missing the unit-role field: {required_field}.")

    character_template = skill_root / "templates" / "人物档案.md"
    if character_template.is_file():
        character_text = character_template.read_text(encoding="utf-8-sig")
        for required_field in ("稳定价值", "开局策略", "代价及缺点造成的后果", "称呼随关系变化"):
            if required_field not in character_text:
                errors.append(f"Character-profile template is missing the character-arc/voice field: {required_field}.")

    story_template = skill_root / "templates" / "故事方案.md"
    if story_template.is_file():
        story_text = story_template.read_text(encoding="utf-8-sig")
        for required_section in ("核心因果链", "人物行动与弧光", "方向约束与待确认项"):
            if required_section not in story_text:
                errors.append(f"Story-plan template is missing its scope section: {required_section}.")

    outline_template = skill_root / "templates" / "故事总纲.md"
    if outline_template.is_file():
        outline_text = outline_template.read_text(encoding="utf-8-sig")
        for required_section in ("宏观阶段与事件状态账", "人物、关系与知识引用", "关键揭示及其事件位置"):
            if required_section not in outline_text:
                errors.append(f"Story-outline template is missing its P4 baseline section: {required_section}.")

    for stage in range(8):
        if not re.search(rf"(?m)^\|\s*P{stage}\s*\|", skill_text):
            errors.append(f"SKILL.md stage control table is missing P{stage}.")
    if "交接/完成条件" not in skill_text or "默认产物路径" not in skill_text:
        errors.append("SKILL.md control table must include handoff criteria and output paths.")
    for marker in (marker for values in INTERNAL_MARKERS.values() for marker in values):
        if marker not in skill_text:
            errors.append(f"SKILL.md internal marker index is missing {marker}.")
    control_heading = "## 纵向阶段 × 横向产物总控"
    control_start = skill_text.find(control_heading)
    control_end = skill_text.find("\n## P/L 瞄点：阶段与作品轴", control_start)
    if control_start < 0 or control_end < 0:
        errors.append("SKILL.md is missing the longitudinal stage control table.")
        control_table_text = ""
    else:
        control_table_text = skill_text[control_start:control_end]
    control_rows = [
        line
        for line in control_table_text.splitlines()
        if re.match(r"^\|\s*(?:P[0-7]|Finalize)\s*\|", line)
    ]
    for row in control_rows:
        columns = table_cells(row)
        if len(columns) != 8:
            errors.append(f"SKILL.md control row must have eight columns: {row[:60]}")
        elif not columns[5] or not columns[6] or not columns[7]:
            errors.append(f"SKILL.md control row is missing its output path or template route: {row[:60]}")
        elif columns[0] in CONTROL_INPUTS:
            for input_id in CONTROL_INPUTS[columns[0]]:
                if input_id not in columns[2]:
                    errors.append(
                        f"SKILL.md {columns[0]} input route is missing {input_id}."
                    )
        if len(columns) == 8 and columns[0] in PHASE_TEMPLATES:
            phase_file = "Finalize-定稿归档.md" if columns[0] == "Finalize" else next(
                (name for name in EXPECTED_STAGES if name.startswith(columns[0] + "-")), ""
            )
            phase_path = skill_root / "references" / phase_file
            phase_text = phase_path.read_text(encoding="utf-8-sig") if phase_path.is_file() else ""
            for template_name in PHASE_TEMPLATES[columns[0]]:
                if template_name not in columns[7]:
                    errors.append(f"SKILL.md {columns[0]} template route is missing {template_name}.")
                if template_name not in phase_text:
                    errors.append(f"{phase_file} must reference its {template_name} template.")
    if len(control_rows) != 9:
        errors.append("SKILL.md control table must contain P0-P7 and one Finalize row.")

    gate_heading = "## 项目创作时的阶段闸门与用户确认"
    gate_start = skill_text.find(gate_heading)
    gate_end = skill_text.find("\n## 阶段瞄点", gate_start)
    if gate_start < 0 or gate_end < 0:
        errors.append("SKILL.md is missing the project-production stage-gate section.")
        gate_text = ""
    else:
        gate_text = skill_text[gate_start:gate_end]
    for checkpoint in ("开始前", "进入正文前", "创作中", "剧本验收与定稿"):
        if checkpoint not in gate_text:
            errors.append(f"Project-production confirmation points are missing {checkpoint}.")
    if "不另设闸门状态枚举" not in gate_text:
        errors.append("Project-production guidance must avoid a separate gate-state taxonomy.")
    developer_readme = skill_root / "README.md"
    if not developer_readme.is_file():
        errors.append("Missing developer documentation: README.md")
    else:
        readme_text = developer_readme.read_text(encoding="utf-8-sig")
        if "python scripts/validate_skill.py" not in readme_text:
            errors.append("README.md must document the skill-package validation command.")
        if "它不检查用户项目" not in readme_text:
            errors.append("README.md must distinguish package validation from project content review.")
    if not (skill_root / "scripts" / "validate_project.py").is_file():
        errors.append("Missing project-time stage validator: scripts/validate_project.py")
    if "scripts/validate_project.py" not in skill_text:
        errors.append("SKILL.md must route file-based stage gates through the project validator.")

    if directory_text:
        mapped_paths: dict[str, str] = {}
        for row in directory_text.splitlines():
            match = re.match(r"^\|\s*(P[0-7]|Finalize)\s*\|(.*)$", row)
            if not match:
                continue
            columns = [column.strip() for column in match.group(2).rstrip("|").split("|")]
            if len(columns) == 3:
                mapped_paths[match.group(1)] = columns[1]

        for row in control_rows:
            columns = table_cells(row)
            if len(columns) != 8:
                continue
            label = columns[0]
            path_cell = columns[6].replace(chr(96), "")
            expected_paths = re.findall(r"(?:P[0-7]|Finalize)-[^\s；;|]+", path_cell)
            for expected_path in expected_paths:
                if not output_path_is_mapped(label, expected_path, mapped_paths.get(label, "")):
                    errors.append(
                        f"SKILL.md output path for {label} is not listed in the artifact map: "
                        f"{expected_path}"
                    )

    for markdown_file in skill_root.rglob("*.md"):
        text = markdown_file.read_text(encoding="utf-8-sig")
        relative_file = markdown_file.relative_to(skill_root).as_posix()

        for match in MARKDOWN_LINK.finditer(text):
            target = match.group("target")
            if target.startswith(("https://", "http://", "mailto:", "#")):
                continue
            local_target = target.split("#", 1)[0]
            if not local_target:
                continue
            if not (markdown_file.parent / local_target).resolve().exists():
                errors.append(f"Broken Markdown link in {relative_file}: {target}")

        for match in TEMPLATE_REFERENCE.finditer(text):
            target = match.group("target")
            if not (skill_root / target).is_file():
                errors.append(f"Missing template reference in {relative_file}: {target}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "skill_root",
        nargs="?",
        type=Path,
        default=SKILL_ROOT,
        help="Skill directory (defaults to skills/script-writing in the repository).",
    )
    args = parser.parse_args()
    skill_root = args.skill_root.resolve()
    errors = validate(skill_root)

    if errors:
        print("Skill validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Skill-package validation passed: {skill_root}")
    print(
        "Checked skill-definition frontmatter, stage/input contracts, project confirmation points, "
        "index/source locator schemas, artifact directories and path rows, "
        "P6 method sections, local references, and templates. This does not validate project screenplay content."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
