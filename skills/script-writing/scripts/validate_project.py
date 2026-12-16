#!/usr/bin/env python3
"""Validate screenplay-project artifacts and stage gates from the project index."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


STAGES = ("P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "Finalize")
REGISTRY_SCHEMA_VERSION = "1.0"
REGISTRY_REQUIRED_FIELDS = ("schema_version", "project_id", "axes", "artifacts")
REGISTRY_AXIS_FIELDS = ("L1_source_type", "L2_story_boundary", "L3_medium_spec", "L4_episode_relation", "L5_delivery_scope")
REGISTRY_ARTIFACT_FIELDS = ("artifact_id", "title", "stage", "path", "scope", "anchors", "version", "status", "upstream")
REGISTRY_STATUSES = {"ACTIVE", "DRAFT", "REVIEW", "APPROVED", "FINAL", "SUPERSEDED", "PENDING"}
INPUTS = {
    "P0": (),
    "P1": ("P0-SPEC",),
    "P2": ("P0-SPEC", "P1-ANALYSIS"),
    "P3": ("P0-SPEC", "P2-DECISIONS"),
    "P4": ("P0-SPEC", "P3-STORY"),
    "P5": ("P0-SPEC", "P4-OUTLINE"),
    "P6": ("P0-SPEC", "P5-UNIT-*"),
    "P7": ("P0-SPEC", "P4-OUTLINE", "P6-SCRIPT-*", "P5-UNIT-*"),
    "Finalize": ("FINALIZE-TARGET",),
}
APPROVED_INPUTS = {
    "P1": ("P0-SPEC",),
    "P2": ("P1-ANALYSIS",),
    "P3": ("P2-DECISIONS",),
    "P4": ("P3-STORY",),
    "P5": ("P4-OUTLINE",),
    "P6": ("P5-UNIT-*",),
    "P7": ("P0-SPEC", "P4-OUTLINE", "P5-UNIT-*"),
}
OUTPUTS = {
    "P0": ("P0-SPEC",),
    "P1": ("P1-ANALYSIS",),
    "P2": ("P2-DECISIONS",),
    "P3": ("P3-STORY",),
    "P4": ("P4-OUTLINE",),
    "P5": ("P5-UNIT-*",),
    "P6": ("P6-SCRIPT-*",),
    "P7": ("P7-REVIEW-*",),
    "Finalize": ("FINAL-CHECK",),
}
OPTIONAL_OUTPUTS = {
    "P0": ("P0-CONCEPT", "P0-SOURCE-COPY-*"),
    "P4": ("WORLD-KB-INDEX", "PEOPLE-REL-INDEX"),
    "P5": ("P5-NARRATIVE-LEDGER",),
}
OPTIONAL_INPUTS = {
    "P6": ("P5-NARRATIVE-LEDGER",),
    "P7": ("P5-NARRATIVE-LEDGER",),
    "Finalize": ("P5-NARRATIVE-LEDGER",),
}
HEADINGS = {
    "P1": ("核心故事/创作种子", "人物与关系", "事件与因果", "信息分层"),
    "P2": ("必须保留", "允许调整", "禁止改变", "待作者确认"),
    "P3": ("核心因果链", "人物行动与弧光", "关系变化", "信息揭示顺序", "方向约束与待确认项"),
    "P4": ("本次覆盖范围故事梗概（从范围开端到对应结局/阶段落点）", "宏观阶段与事件状态账", "人物、关系与知识引用", "关键揭示及其事件位置", "高潮与结局兑现"),
    "P5": ("剧情推进", "人物变化与连续性", "暂定假设/待确认"),
    "P6": (),
    "P7": ("总体判断", "应保留的有效内容", "尚未核实/未解决事项"),
    "Finalize": ("检查",),
}
APPROVAL_REQUIRED = {"P0", "P1", "P2", "P3", "P4", "P5"}
FINAL_REQUIRED = {"Finalize"}


@dataclass(frozen=True)
class Artifact:
    artifact_id: str
    path_text: str
    status_text: str
    version: str = ""
    scope: str = ""
    upstream: tuple[str, ...] = ()


STRUCTURED_RECORD_CONTRACTS = {
    "P1-SOURCE-LEDGER": ("sourceRange", "SOURCE_RANGE", ("record_id", "source_id", "source_version", "range", "anchor", "read_status", "fact_status", "entity_ids")),
    "P2-ADAPT-LEDGER": ("adaptation", "ADAPT_DECISION", ("record_id", "source_refs", "action", "dramatic_function", "affected_entity_ids", "affected_events", "risks", "author_status")),
    "P4-STATE-LEDGER": ("storyState", "STORY_STATE", ("record_id", "entity_type", "scope", "entry_state", "exit_state", "related_ids", "source_anchors", "version")),
    "P5-UNIT-LEDGER": ("unit", "UNIT", ("record_id", "outline_artifact", "event_ids", "entry_state", "exit_state", "local_result", "narrative_item_ids", "duration_seconds", "body_characters", "author_status")),
    "P7-FINDINGS": ("finding", "REVIEW_FINDING", ("issue_id", "severity", "category", "script_artifact_id", "version", "location", "evidence", "related_entity_ids", "recommendation", "author_decision", "repair_status")),
}
STRUCTURED_ENUMS = {
    "read_status": {"UNREAD", "PARTIAL", "READ", "BLOCKED"},
    "fact_status": {"FACT", "INFERENCE", "ASSUMPTION", "USER_OVERRIDE", "OPEN_ITEM"},
    "action": {"MUST_KEEP", "COMPRESS", "MERGE", "VISUALIZE", "REORDER_CANDIDATE", "DEFER", "FORBIDDEN_CHANGE", "ADD"},
    "author_status": {"PENDING", "APPROVED", "REJECTED", "ASSUMED"},
    "entity_type": {"RULE", "EVT", "ARC", "INFO", "CHAR"},
    "severity": {"BLOCKER", "MAJOR", "MINOR", "NOTE"},
    "author_decision": {"PENDING", "ACCEPTED", "DECLINED", "DEFERRED"},
    "repair_status": {"OPEN", "IN_PROGRESS", "FIXED", "WONT_FIX", "RECHECKED"},
}
STRUCTURED_STRING_FIELDS = {
    "SOURCE_RANGE": ("record_id", "source_id", "source_version", "range", "anchor"),
    "ADAPT_DECISION": ("record_id", "dramatic_function"),
    "STORY_STATE": ("record_id", "entity_type", "scope", "entry_state", "exit_state", "version"),
    "UNIT": ("record_id", "outline_artifact", "entry_state", "exit_state", "local_result", "author_status"),
    "REVIEW_FINDING": ("issue_id", "severity", "category", "script_artifact_id", "version", "location", "evidence", "recommendation", "author_decision", "repair_status"),
}
STRUCTURED_ARRAY_FIELDS = (
    "entity_ids", "source_refs", "affected_entity_ids", "affected_events", "risks",
    "related_ids", "source_anchors", "event_ids", "narrative_item_ids", "related_entity_ids",
)
STRUCTURED_ID_FIELDS = {
    "SOURCE_RANGE": ("source_id", r"SRC-.+"),
    "ADAPT_DECISION": ("record_id", r"ADP-\d{4}"),
    "STORY_STATE": ("record_id", r"(?:(?:RULE|EVT|ARC|INFO)-\d{4}|CHAR-.+)"),
    "UNIT": ("record_id", r"(?:E|U)\d{3,}"),
    "REVIEW_FINDING": ("issue_id", r"P7-F\d{3,}"),
}


def cells(line: str) -> list[str]:
    return [part.strip() for part in line.strip().strip("|").split("|")]


def read_registry(index_path: Path, registry_path: Path | None = None) -> tuple[dict[str, Artifact], list[str]]:
    errors: list[str] = []
    if not index_path.is_file():
        return {}, [f"找不到项目索引：{index_path}"]
    json_path = registry_path or index_path.with_suffix(".json")
    if json_path.is_file():
        index_lines = index_path.read_text(encoding="utf-8-sig").splitlines()
        if any(line.startswith("| 产物 ID |") for line in index_lines):
            errors.append("项目索引同时含 Markdown 产物表和 JSON 注册表；删除 Markdown 副本，只保留 JSON 权威字段。")
        try:
            data = json.loads(json_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            return {}, [f"项目产物注册表 JSON 无法读取：{json_path}（{exc}）"]
        if not isinstance(data, dict):
            return {}, ["项目产物注册表根节点必须是 JSON 对象。"]
        unknown_root = set(data) - set(REGISTRY_REQUIRED_FIELDS)
        if unknown_root:
            errors.append(f"项目产物注册表含 schema 未定义字段：{', '.join(sorted(unknown_root))}")
        if data.get("schema_version") != REGISTRY_SCHEMA_VERSION:
            errors.append(f"项目产物注册表 schema_version 必须为 {REGISTRY_SCHEMA_VERSION}：{data.get('schema_version')!r}")
        if not isinstance(data.get("project_id"), str) or not data["project_id"].strip():
            errors.append("项目产物注册表缺少非空 project_id。")
        axes = data.get("axes")
        if not isinstance(axes, dict):
            errors.append("项目产物注册表 axes 必须为对象。")
        else:
            unknown_axes = set(axes) - set(REGISTRY_AXIS_FIELDS)
            if unknown_axes:
                errors.append(f"axes 含未定义字段：{', '.join(sorted(unknown_axes))}")
            for axis in REGISTRY_AXIS_FIELDS:
                if not isinstance(axes.get(axis), str) or not axes[axis].strip():
                    errors.append(f"项目产物注册表缺少 {axis} 字符串值。")
        records = data.get("artifacts")
        if not isinstance(records, list):
            return {}, errors + ["项目产物注册表 artifacts 必须为数组。"]
        registry: dict[str, Artifact] = {}
        required = REGISTRY_ARTIFACT_FIELDS
        valid_stages = set(STAGES)
        valid_statuses = REGISTRY_STATUSES
        for index, row in enumerate(records):
            context = f"artifacts[{index}]"
            if not isinstance(row, dict):
                errors.append(f"{context} 必须为对象。")
                continue
            missing = [key for key in required if key not in row]
            if missing:
                errors.append(f"{context} 缺少字段：{', '.join(missing)}")
                continue
            unknown_fields = set(row) - set(required) - {"replaces"}
            if unknown_fields:
                errors.append(f"{context} 含 schema 未定义字段：{', '.join(sorted(unknown_fields))}")
            for key in ("artifact_id", "title", "stage", "path", "scope", "anchors", "version", "status"):
                if not isinstance(row[key], str) or not row[key].strip():
                    errors.append(f"{context}.{key} 必须是非空字符串。")
            if not isinstance(row["stage"], str) or row["stage"] not in valid_stages:
                errors.append(f"{context}.stage 无效：{row['stage']!r}")
            if not isinstance(row["status"], str) or row["status"] not in valid_statuses:
                errors.append(f"{context}.status 无效：{row['status']!r}")
            if not isinstance(row["upstream"], list) or any(not isinstance(value, str) for value in row["upstream"]):
                errors.append(f"{context}.upstream 必须是字符串数组。")
                continue
            if "replaces" in row and (not isinstance(row["replaces"], list) or any(not isinstance(value, str) for value in row["replaces"])):
                errors.append(f"{context}.replaces 必须是字符串数组。")
            artifact_id = row["artifact_id"]
            if not isinstance(artifact_id, str) or not artifact_id.strip():
                continue
            if artifact_id in registry:
                errors.append(f"产物 ID 重复登记：{artifact_id}")
                continue
            registry[artifact_id] = Artifact(artifact_id, str(row["path"]), str(row["status"]), str(row["version"]), str(row["scope"]), tuple(row["upstream"]))
        return registry, errors
    if registry_path is not None:
        return {}, [f"找不到指定的项目产物注册表：{json_path}"]

    # Compatibility path for existing projects created before schema 1.0.
    lines = index_path.read_text(encoding="utf-8-sig").splitlines()
    header_index = next((i for i, line in enumerate(lines) if line.startswith("| 产物 ID |")), -1)
    if header_index < 0:
        return {}, ["项目索引缺少‘权威输入/产物注册表’表头。"]
    header = cells(lines[header_index])
    try:
        id_col = header.index("产物 ID")
        path_col = header.index("权威路径/链接")
        status_col = header.index("状态")
    except ValueError:
        return {}, ["产物注册表必须包含产物 ID、权威路径/链接和状态列。"]

    registry: dict[str, Artifact] = {}
    for line in lines[header_index + 1 :]:
        if not line.startswith("|"):
            break
        row = cells(line)
        if len(row) <= max(id_col, path_col, status_col) or row[id_col] in {"---", "产物 ID"}:
            continue
        artifact_id = row[id_col].strip("` ")
        if not artifact_id:
            continue
        if artifact_id in registry:
            errors.append(f"产物 ID 重复登记：{artifact_id}")
            continue
        registry[artifact_id] = Artifact(artifact_id, row[path_col].strip("` "), row[status_col])
    return registry, errors


def check_structured_jsonl(artifact: Artifact, path: Path, errors: list[str]) -> None:
    """Validate registered optional stage ledgers without treating them as prose."""
    contract = STRUCTURED_RECORD_CONTRACTS.get(artifact.artifact_id)
    if contract is None:
        errors.append(f"不支持的 JSONL 结构化产物 ID：{artifact.artifact_id}；请先登记其 schema 契约。")
        return
    expected_type, required_fields = contract
    seen: set[str] = set()
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError as exc:
        errors.append(f"无法读取结构化记录 {path}：{exc}")
        return
    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        context = f"{artifact.artifact_id} 第 {line_number} 行"
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{context} 不是有效 JSON：{exc}")
            continue
        if not isinstance(record, dict):
            errors.append(f"{context} 必须是 JSON 对象。")
            continue
        if record.get("record_type") != expected_type:
            errors.append(f"{context} record_type 应为 {expected_type}。")
        missing = [field for field in ("schema_version", "record_type", *required_fields) if field not in record]
        if missing:
            errors.append(f"{context} 缺少字段：{', '.join(missing)}")
            continue
        allowed_fields = {"schema_version", "record_type", *required_fields}
        if expected_type == "UNIT":
            allowed_fields.add("duration_seconds")
        unknown = set(record) - allowed_fields
        if unknown:
            errors.append(f"{context} 含 schema 未定义字段：{', '.join(sorted(unknown))}")
        if record.get("schema_version") != "1.0":
            errors.append(f"{context}.schema_version 必须为 1.0。")
        for field in STRUCTURED_STRING_FIELDS[expected_type]:
            if not isinstance(record[field], str) or (field not in {"entry_state", "exit_state"} and not record[field].strip()):
                errors.append(f"{context}.{field} 必须是非空字符串。")
        for field, allowed in STRUCTURED_ENUMS.items():
            if field in record and (not isinstance(record[field], str) or record[field] not in allowed):
                errors.append(f"{context}.{field} 无效：{record[field]!r}")
        for field in STRUCTURED_ARRAY_FIELDS:
            if field in record and (not isinstance(record[field], list) or any(not isinstance(value, str) for value in record[field])):
                errors.append(f"{context}.{field} 必须为字符串数组。")
        record_id = record.get("record_id", record.get("issue_id"))
        if isinstance(record_id, str):
            if record_id in seen:
                errors.append(f"{context} 编号重复：{record_id}")
            seen.add(record_id)
        if expected_type == "UNIT":
            for field in ("duration_seconds", "body_characters"):
                value = record.get(field)
                if value is not None and type(value) is not int:
                    errors.append(f"{context}.{field} 必须为非负整数或 null。")
                elif type(value) is int and value < 0:
                    errors.append(f"{context}.{field} 不得为负数。")
        id_field, id_pattern = STRUCTURED_ID_FIELDS[expected_type]
        if isinstance(record.get(id_field), str) and not re.fullmatch(id_pattern, record[id_field]):
            errors.append(f"{context}.{id_field} 不符合稳定 ID 格式：{record[id_field]}")


def row_matches(registry: dict[str, Artifact], pattern: str, unit: str | None = None) -> list[Artifact]:
    if pattern.endswith("*"):
        prefix = pattern[:-1]
        matches = [artifact for key, artifact in registry.items()
                   if key.startswith(prefix) and "{" not in key and "}" not in key]
        if unit and prefix in {"P5-UNIT-", "P6-SCRIPT-"}:
            target = unit if unit.startswith(prefix) else prefix + unit
            matches = [artifact for artifact in matches if artifact.artifact_id == target]
        return matches
    artifact = registry.get(pattern)
    return [artifact] if artifact else []


def resolve_artifact(root: Path, artifact: Artifact) -> Path | None:
    raw = artifact.path_text.strip()
    if not raw or "{" in raw or "}" in raw or raw.startswith(("会话输入", "指向已登记")):
        return None
    path = Path(raw)
    return path if path.is_absolute() else root / path


def status(artifact: Artifact) -> str:
    match = re.search(r"\b(DRAFT|REVIEW|APPROVED|FINAL|SUPERSEDED)\b", artifact.status_text.upper())
    return match.group(1) if match else ""


def required_artifacts(registry: dict[str, Artifact], patterns: tuple[str, ...], context: str) -> list[Artifact]:
    found: list[Artifact] = []
    for pattern in patterns:
        matches = row_matches(registry, pattern)
        if not matches:
            raise ValueError(f"{context} 缺少登记产物：{pattern}")
        found.extend(matches)
    return found


def check_files(root: Path, artifacts: list[Artifact], context: str, errors: list[str]) -> dict[str, tuple[Artifact, Path]]:
    resolved: dict[str, tuple[Artifact, Path]] = {}
    for artifact in artifacts:
        if artifact.artifact_id == "FINALIZE-TARGET":
            continue
        path = resolve_artifact(root, artifact)
        if path is None:
            errors.append(f"{context} 的 {artifact.artifact_id} 没有可解析的权威文件路径。")
        elif not path.is_file():
            errors.append(f"{context} 的 {artifact.artifact_id} 文件不存在：{path}")
        else:
            resolved[artifact.artifact_id] = (artifact, path)
    return resolved


def require_approved(artifacts: list[Artifact], context: str, errors: list[str]) -> None:
    for artifact in artifacts:
        if status(artifact) != "APPROVED":
            errors.append(f"{context} 需要作者确认：{artifact.artifact_id} 当前状态为 {status(artifact) or '未登记'}。")


def required_fields(text: str, labels: tuple[str, ...], context: str, errors: list[str]) -> None:
    for label in labels:
        match = re.search(rf"(?m)^\s*-\s*{re.escape(label)}(?:（[^）]*）)?\s*[：:]\s*(.*?)\s*$", text)
        if not match or not match.group(1).strip() or match.group(1).strip() in {"填写", "待填写", "..."}:
            errors.append(f"{context} 缺少已填写字段：{label}")


def document_field(text: str, label: str) -> str:
    match = re.search(rf"(?m)^\s*-\s*{re.escape(label)}(?:（[^）]*）)?\s*[：:]\s*(.*?)\s*$", text)
    return match.group(1).strip() if match else ""


def check_finalize_gate(root: Path, registry: dict[str, Artifact], errors: list[str]) -> tuple[Artifact | None, Artifact | None, Artifact | None]:
    """Require one exact P6 target and one matching P7 pass report before Finalize."""
    target = registry.get("FINALIZE-TARGET")
    if target is None:
        errors.append("Finalize 缺少 FINALIZE-TARGET。")
        return None, None, None
    if not target.version or not target.scope or not resolve_artifact(root, target):
        errors.append("FINALIZE-TARGET 必须登记可定位路径、明确版本和明确范围。")
        return target, None, None
    if status(target) != "APPROVED":
        errors.append("FINALIZE-TARGET 只有在作者明确批准该目标版本后才能标记 APPROVED 并进入 Finalize。")
        return target, None, None

    scripts = [
        item for item in row_matches(registry, "P6-SCRIPT-*")
        if item.path_text == target.path_text
        and item.version == target.version
        and item.scope == target.scope
    ]
    if len(scripts) != 1:
        errors.append(
            "FINALIZE-TARGET 必须与唯一一个 P6-SCRIPT 产物的路径、版本和范围完全匹配；"
            f"当前匹配数：{len(scripts)}。"
        )
        return target, None, None
    script = scripts[0]
    script_path = resolve_artifact(root, script)
    if script_path is None or not script_path.is_file():
        errors.append(f"Finalize 目标稿件不可读取：{script.artifact_id}")
        return target, script, None

    matching_reviews: list[Artifact] = []
    for review in row_matches(registry, "P7-REVIEW-*"):
        review_path = resolve_artifact(root, review)
        if review_path is None or not review_path.is_file():
            continue
        review_text = review_path.read_text(encoding="utf-8-sig")
        if (
            document_field(review_text, "报告 ID") == review.artifact_id
            and document_field(review_text, "稿件产物 ID") == script.artifact_id
            and document_field(review_text, "稿件版本") == script.version
            and document_field(review_text, "验收范围") == script.scope
            and document_field(review_text, "总体结论") == "通过"
            and document_field(review_text, "唯一被验收版本") == script.version
        ):
            matching_reviews.append(review)
    if len(matching_reviews) != 1:
        errors.append(
            "Finalize 必须有且仅有一份 P7-REVIEW 报告，对同一 P6-SCRIPT 产物 ID/版本/范围"
            "明确给出“通过”并记录唯一被验收版本；"
            f"当前匹配数：{len(matching_reviews)}。"
        )
        return target, script, None
    return target, script, matching_reviews[0]


def check_finalize_checklist(root: Path, registry: dict[str, Artifact], target: Artifact | None,
                             script: Artifact | None, review: Artifact | None, errors: list[str]) -> None:
    checklist = registry.get("FINAL-CHECK")
    if checklist is None:
        errors.append("Finalize 缺少 FINAL-CHECK。")
        return
    path = resolve_artifact(root, checklist)
    if path is None or not path.is_file():
        errors.append("Finalize 的 FINAL-CHECK 不可读取。")
        return
    text = path.read_text(encoding="utf-8-sig")
    context = f"FINAL-CHECK ({path})"
    labels = (
        "目标稿件产物 ID", "目标稿件版本", "定稿范围",
        "对应 P7-REVIEW ID", "P7 验收结论", "作者明确批准记录",
    )
    required_fields(text, labels, context, errors)
    if not (target and script and review):
        return
    expected = {
        "目标稿件产物 ID": script.artifact_id,
        "目标稿件版本": script.version,
        "定稿范围": script.scope,
        "对应 P7-REVIEW ID": review.artifact_id,
        "P7 验收结论": "通过",
    }
    for label, value in expected.items():
        actual = document_field(text, label)
        if actual != value:
            errors.append(f"{context} 的 {label} 必须与 P7 通过报告及 FINALIZE-TARGET 一致：应为 {value!r}，实际为 {actual!r}。")
    approval = document_field(text, "作者明确批准记录")
    scope_markers = (
        f"范围 {script.scope}",
        f"范围：{script.scope}",
        f"范围:{script.scope}",
        f"scope {script.scope}",
        f"scope:{script.scope}",
    )
    scope_approved = any(marker.lower() in approval.lower() for marker in scope_markers)
    if approval and (
        script.artifact_id not in approval
        or script.version not in approval
        or not scope_approved
    ):
        errors.append(f"{context} 的作者明确批准记录必须明确指向目标稿件 ID、版本和范围：{script.artifact_id} / {script.version} / {script.scope}。")


def check_source_copy_index(root: Path, artifact: Artifact, path: Path,
                            registry: dict[str, Artifact], errors: list[str]) -> None:
    """Validate a non-authoritative source-copy manifest and every indexed segment."""
    context = f"{artifact.artifact_id} ({path})"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{context} 无法读取有效 JSON：{exc}")
        return
    match = re.fullmatch(r"P0-SOURCE-COPY-(SRC-.+)", artifact.artifact_id)
    expected_source_id = match.group(1) if match else ""
    required = ("schema_version", "source_id", "source_path", "source_version", "source_range", "anchor", "segments")
    unknown = set(data) - set(required) if isinstance(data, dict) else set()
    if not isinstance(data, dict):
        errors.append(f"{context} 顶层必须是 JSON 对象。")
        return
    if unknown:
        errors.append(f"{context} 含 schema 未定义字段：{', '.join(sorted(unknown))}")
    missing = [field for field in required if field not in data]
    if missing:
        errors.append(f"{context} 缺少字段：{', '.join(missing)}")
        return
    if data["schema_version"] != "1.0":
        errors.append(f"{context}.schema_version 必须为 1.0。")
    if data["source_id"] != expected_source_id:
        errors.append(f"{context}.source_id 必须与产物 ID 对应：{expected_source_id}。")
    for field in ("source_id", "source_path", "source_version", "source_range", "anchor"):
        if not isinstance(data[field], str) or not data[field].strip():
            errors.append(f"{context}.{field} 必须为非空字符串。")
    sources_artifact = registry.get("P0-SOURCES")
    sources_path = resolve_artifact(root, sources_artifact) if sources_artifact else None
    source_rows = []
    if sources_path and sources_path.is_file():
        for line in sources_path.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("|"):
                row = cells(line)
                if len(row) >= 6 and row[0].strip("` ") == expected_source_id:
                    source_rows.append(row)
    if not source_rows:
        errors.append(f"{context} 的来源 ID 未在 P0-SOURCES 中登记：{expected_source_id}。")
    else:
        indexed_path = str(data.get("source_path", "")).strip().strip("` ").replace("\\", "/").casefold()
        registered_path = source_rows[0][5].strip("` ").replace("\\", "/").casefold()
        if indexed_path != registered_path:
            errors.append(f"{context}.source_path 与 P0-SOURCES 的权威路径不一致：{expected_source_id}。")
    segments = data["segments"]
    if not isinstance(segments, list) or not segments:
        errors.append(f"{context}.segments 必须是至少含一项的数组。")
        return
    seen: set[str] = set()
    for number, segment in enumerate(segments, 1):
        segment_context = f"{context}.segments[{number}]"
        if not isinstance(segment, dict):
            errors.append(f"{segment_context} 必须是对象。")
            continue
        fields = ("segment_id", "path", "source_range", "anchor", "read_status")
        unknown_segment_fields = set(segment) - set(fields)
        if unknown_segment_fields:
            errors.append(f"{segment_context} 含 schema 未定义字段：{', '.join(sorted(unknown_segment_fields))}")
        absent = [field for field in fields if field not in segment]
        if absent:
            errors.append(f"{segment_context} 缺少字段：{', '.join(absent)}")
            continue
        segment_id = segment["segment_id"]
        if not isinstance(segment_id, str) or not segment_id.strip() or segment_id in seen:
            errors.append(f"{segment_context}.segment_id 必须非空且唯一。")
        elif isinstance(segment_id, str):
            seen.add(segment_id)
        if not isinstance(segment["read_status"], str) or segment["read_status"] not in {"UNREAD", "PARTIAL", "READ", "BLOCKED"}:
            errors.append(f"{segment_context}.read_status 无效。")
        for field in ("path", "source_range", "anchor"):
            if not isinstance(segment[field], str) or not segment[field].strip():
                errors.append(f"{segment_context}.{field} 必须为非空字符串。")
        if isinstance(segment.get("path"), str) and segment["path"].strip():
            target = (path.parent / segment["path"]).resolve()
            try:
                target.relative_to(root.resolve())
            except ValueError:
                errors.append(f"{segment_context}.path 必须位于项目目录内：{segment['path']}")
            else:
                if not target.is_file():
                    errors.append(f"{segment_context} 指向的整理副本不存在：{target}")


def check_knowledge_index(root: Path, artifact: Artifact, path: Path, errors: list[str]) -> None:
    context = f"{artifact.artifact_id} ({path})"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{context} 无法读取有效 JSON：{exc}")
        return
    world = artifact.artifact_id == "WORLD-KB-INDEX"
    list_key = "entries" if world else "relationships"
    id_key = "id"
    allowed_categories = {"世界规则", "地理与地点", "组织与制度", "技术与能力", "术语与其他"}
    if not isinstance(data, dict) or set(data) != {"schema_version", list_key}:
        errors.append(f"{context} 顶层字段必须为 schema_version 与 {list_key}。")
        return
    rows = data[list_key]
    if data["schema_version"] != "1.0" or not isinstance(rows, list):
        errors.append(f"{context} 的 schema_version 或 {list_key} 类型无效。")
        return
    seen: set[str] = set()
    for number, row in enumerate(rows, 1):
        label = f"{context}.{list_key}[{number}]"
        fields = ({"id", "category", "title", "path", "scope", "status", "version", "source_anchors", "related_ids"}
                  if world else {"id", "characters", "title", "path", "scope", "status", "version"})
        if not isinstance(row, dict) or set(row) != fields:
            errors.append(f"{label} 字段结构无效。")
            continue
        item_id = row["id"]
        if not isinstance(item_id, str) or not item_id.strip() or item_id in seen:
            errors.append(f"{label}.id 必须非空且唯一。")
        elif isinstance(item_id, str):
            seen.add(item_id)
        if world and (not isinstance(row["category"], str) or row["category"] not in allowed_categories):
            errors.append(f"{label}.category 不属于已定义分类。")
        if not world and (not isinstance(row["characters"], list) or len(row["characters"]) < 2):
            errors.append(f"{label}.characters 必须列出至少两名人物 ID。")
        for field in ("title", "path", "scope", "version"):
            if not isinstance(row[field], str) or not row[field].strip():
                errors.append(f"{label}.{field} 必须为非空字符串。")
        if not isinstance(row["status"], str) or row["status"] not in {"DRAFT", "REVIEW", "APPROVED", "SUPERSEDED"}:
            errors.append(f"{label}.status 无效。")
        target = (path.parent / str(row.get("path", ""))).resolve()
        try:
            target.relative_to(root.resolve())
        except ValueError:
            errors.append(f"{label}.path 必须位于项目目录内。")
        else:
            if not target.is_file():
                errors.append(f"{label} 条目文件不存在：{target}")


def check_document(root: Path, stage: str, artifact: Artifact, path: Path,
                   registry: dict[str, Artifact], errors: list[str],
                   uses_json_registry: bool = False) -> None:
    if artifact.artifact_id.startswith("P0-SOURCE-COPY-"):
        check_source_copy_index(root, artifact, path, registry, errors)
        return
    if artifact.artifact_id in {"WORLD-KB-INDEX", "PEOPLE-REL-INDEX"}:
        check_knowledge_index(root, artifact, path, errors)
        return
    text = path.read_text(encoding="utf-8-sig")
    context = f"{artifact.artifact_id} ({path})"
    if not text.strip():
        errors.append(f"{context} 是空文件。")
    if artifact.artifact_id == "P0-CONCEPT":
        for heading in ("当前创作意图", "讨论形成的方向", "开放问题与下一步"):
            if not re.search(rf"(?m)^##\s+{re.escape(heading)}\s*$", text):
                errors.append(f"{context} 缺少必需章节：## {heading}")
        if not re.search(r"(?m)^-\s*状态（DRAFT/待作者确认/已转入正式立项）：\s*\S+", text):
            errors.append(f"{context} 须标明草案状态，且不得把未确认方向伪装成批准规格。")
        return
    is_narrative_ledger = artifact.artifact_id == "P5-NARRATIVE-LEDGER"
    for heading in (() if is_narrative_ledger else HEADINGS.get(stage, ())):
        if not re.search(rf"(?m)^##\s+{re.escape(heading)}\s*$", text):
            errors.append(f"{context} 缺少必需章节：## {heading}")
    if stage in {"P4", "P5"}:
        doc_state = re.search(r"(?m)^\s*-\s*(?:总纲状态|状态)\s*[：:]\s*(DRAFT|REVIEW|APPROVED|FINAL|SUPERSEDED)\b", text, re.I)
        index_state = status(artifact)
        if doc_state and index_state and doc_state.group(1).upper() != index_state:
            errors.append(f"{context} 文档状态 {doc_state.group(1).upper()} 与索引状态 {index_state} 不一致。")

    if stage == "P0":
        required_fields(text, (
            "项目名/暂定名", "媒介与制作规格", "分集叙事关系", "写作工作单元", "原创/改编/续写/修订",
            "故事/原作总体边界与完成状态", "当前实际可用输入范围",
            "本项目创作/改编覆盖范围", "作品与系列收束目标",
            "当前剧本交付范围", "用户期望集数/单元数及性质",
            "P5 内容拆分后统计的实际集数/单元数、单集时长与总时长",
            "短剧单集目标时长/允许区间", "语言与格式",
        ), context, errors)
        if uses_json_registry:
            axis_pointers = {
                "故事/原作总体边界与完成状态": "00-项目索引.json#/axes/L2_story_boundary",
                "本项目创作/改编覆盖范围": "00-项目索引.json#/axes/L2_story_boundary",
                "媒介与制作规格": "00-项目索引.json#/axes/L3_medium_spec",
                "分集叙事关系": "00-项目索引.json#/axes/L4_episode_relation",
                "写作工作单元": "00-项目索引.json#/axes/L5_delivery_scope",
                "当前剧本交付范围": "00-项目索引.json#/axes/L5_delivery_scope",
            }
            for field, pointer in axis_pointers.items():
                match = re.search(rf"(?m)^\s*-\s*{re.escape(field)}(?:（[^）]*）)?\s*[：:]\s*(.*?)\s*$", text)
                if not match or pointer not in match.group(1):
                    errors.append(f"{context} 的 {field} 须引用唯一权威路由字段 {pointer}；详细解释留在本规格卡。")
    elif stage == "P1":
        required_fields(text, (
            "分析范围与依据", "原作/故事总体边界与完成状态",
            "已覆盖材料", "未覆盖部分", "本项目拟覆盖范围",
        ), context, errors)
    elif stage == "P2":
        required_fields(text, (
            "本项目覆盖范围与收束位置（全篇/指定卷章/阶段故事；与原作全貌的关系）",
            "用户期望单元数及性质（硬性要求/目标/参考/未指定；待 P5 按内容拆分后统计实际数）",
        ), context, errors)
    elif stage == "P3":
        required_fields(text, (
            "本方案覆盖范围（独立全篇/指定卷章或素材片段/系列阶段/待确认）",
            "结尾性质（独立完结/本卷或本季阶段结局/全系列终局/开放延续/待确认）",
        ), context, errors)
    elif stage == "P4":
        required_fields(text, (
            "本纲覆盖范围（全篇/指定卷章/季或系列阶段）",
            "收束位置及其与全系列终局的关系",
        ), context, errors)
    elif stage == "P6":
        check_screenplay_format(text, context, errors)
        spec = registry.get("P0-SPEC")
        spec_path = resolve_artifact(root, spec) if spec else None
        spec_text = spec_path.read_text(encoding="utf-8-sig") if spec_path and spec_path.is_file() else ""
        target_seconds = None
        unit_match = re.fullmatch(r"P6-SCRIPT-(.+)", artifact.artifact_id)
        if unit_match:
            p5 = registry.get(f"P5-UNIT-{unit_match.group(1)}")
            p5_path = resolve_artifact(root, p5) if p5 else None
            if p5_path and p5_path.is_file():
                duration_match = re.search(
                    r"(?m)^\s*-\s*本单元目标时长/篇幅\s*[：:]\s*([^\n]+)",
                    p5_path.read_text(encoding="utf-8-sig"),
                )
                if duration_match:
                    duration_value = duration_match.group(1)
                    duration_numbers = (
                        [int(value) for value in re.findall(r"\d+", duration_value)]
                        if "秒" in duration_value else []
                    )
                    if duration_numbers:
                        target_seconds = sum(duration_numbers[:2]) // min(len(duration_numbers), 2)
        report_p6_metrics(text, spec_text, context, target_seconds, errors)
        medium_match = re.search(
            r"(?m)^\s*-\s*媒介与制作规格(?:（[^）]*）)?\s*[：:]\s*(.*?)\s*$",
            spec_text,
        )
        if medium_match and re.search(r"短剧|红果", medium_match.group(1)):
            check_short_drama_script(text, spec_text, context, errors)
    elif is_narrative_ledger:
        check_narrative_ledger(text, context, errors)
    elif stage == "P5":
        required_fields(text, (
            "媒介/制作规格",
            "分集叙事关系",
            "稳定单元 ID",
            "本单元计划场数（平台短剧每集 2–4 场；这里只记场数，不要求逐场拆写）",
            "本单元目标时长/篇幅",
            "时长估算（对白朗读 / 动作反应 / 空间信息 / 情绪停顿与转场；估算依据）",
            "主事件 ID（PRIMARY_EVENT；其他引用标 CALLBACK）",
            "对应 ARC-ID / INFO-ID / RULE-ID / ADP-ID / N-H-FB-O ID",
            "对应总纲位置/锚点（P4-OUTLINE）",
            "一句话复述（谁要做什么，遇到什么，于是如何改变做法，结果怎样）",
            "本单元人物档案 ID（列出本单元会出场且已建档的角色；无则写“无”）",
        ), context, errors)
        medium_field = re.search(r"(?m)^\s*-\s*媒介/制作规格(?:（[^）]*）)?\s*[：:：]\s*(.*?)\s*$", text)
        scene_count_field = re.search(
            r"(?m)^\s*-\s*本单元计划场数（平台短剧每集 2–4 场；这里只记场数，不要求逐场拆写）\s*[：:：]\s*(.*?)\s*$",
            text,
        )
        if medium_field and re.search(r"短剧|红果", medium_field.group(1)) and scene_count_field:
            numbers = re.findall(r"\d+", scene_count_field.group(1))
            if not numbers or not 2 <= int(numbers[0]) <= 4:
                errors.append(f"{context} 平台短剧的 P5 计划场数须为 2–4 场；这里只校验场数，不要求拆写场面。")
        unit_field = re.search(r"(?m)^\s*-\s*稳定单元 ID\s*[：:]\s*(\S.*?)\s*$", text)
        if unit_field and unit_field.group(1).strip() != artifact.artifact_id:
            errors.append(f"{context} 文档中的单元 ID 与索引不一致：{unit_field.group(1).strip()}")
        anchor_field = re.search(r"(?m)^\s*-\s*对应总纲位置/锚点（P4-OUTLINE）\s*[：:]\s*(.*?)\s*$", text)
        outline = registry.get("P4-OUTLINE")
        outline_path = resolve_artifact(root, outline) if outline else None
        if anchor_field and outline_path and outline_path.is_file():
            anchor = anchor_field.group(1).strip().strip("`# ")
            outline_text = outline_path.read_text(encoding="utf-8-sig")
            if not anchor or anchor not in outline_text:
                errors.append(f"{context} 的总纲锚点无法在 P4-OUTLINE 中定位：{anchor or '空值'}")
        char_field = re.search(r"(?m)^\s*-\s*本单元人物档案 ID（列出本单元会出场且已建档的角色；无则写“无”）\s*[：:]\s*(.*?)\s*$", text)
        if char_field:
            for char_id in re.findall(r"P4-CHAR-[A-Za-z0-9_-]+", char_field.group(1)):
                check_character_document(root, registry.get(char_id), char_id, context, errors)
    elif stage == "P7":
        table_headers = ("正文位置", "依据文件及条款/节点", "实际差异与正文证据", "影响", "严重度")
        for header in table_headers:
            if header not in text:
                errors.append(f"{context} 缺少独立验收报告列：{header}")
        required_fields(
            text,
            ("稿件产物 ID", "稿件版本", "验收范围", "委托/交付要求版本及状态",
             "P0-SPEC 版本及状态", "P4 总纲版本及批准状态",
             "对应 P5 单元大纲版本及批准状态", "实际读取覆盖", "总体结论"),
            context,
            errors,
        )
        conclusion = document_field(text, "总体结论")
        if conclusion not in {"通过", "附条件通过/待补证", "不通过"}:
            errors.append(f"{context} 总体结论必须明确为通过、附条件通过/待补证或不通过。")
        accepted_version = document_field(text, "唯一被验收版本")
        if conclusion == "通过" and not accepted_version:
            errors.append(f"{context} 通过时必须填写唯一被验收版本。")
        if conclusion != "通过" and accepted_version:
            errors.append(f"{context} 只有验收通过时才能填写唯一被验收版本。")
    elif stage == "Finalize":
        required_fields(
            text,
            ("目标稿件产物 ID", "目标稿件版本", "定稿范围",
             "对应 P7-REVIEW ID", "P7 验收结论", "作者明确批准记录"),
            context,
            errors,
        )


def check_character_document(root: Path, artifact: Artifact | None, artifact_id: str,
                             context: str, errors: list[str]) -> None:
    if artifact is None:
        errors.append(f"{context} 引用了未在项目索引登记的人物产物：{artifact_id}")
        return
    path = resolve_artifact(root, artifact)
    if path is None or not path.is_file():
        errors.append(f"{context} 引用的人物档案不可定位：{artifact_id}")
        return
    text = path.read_text(encoding="utf-8-sig")
    match = re.search(r"(?m)^\s*-\s*人物档案 ID（P4-CHAR-\{CHAR_ID\}，如 P4-CHAR-C001）\s*[：:]\s*(.*?)\s*$", text)
    if not match or match.group(1).strip() != artifact_id:
        errors.append(f"{artifact_id} 人物档案编号缺失或与索引 ID 不一致：{path}")


def check_narrative_ledger(text: str, context: str, errors: list[str]) -> None:
    required_headers = (
        "编号", "类型", "事项/等待问题", "计划埋点/首次出现", "实际首次文本位置",
        "当前进展/知情边界", "计划兑现位置/条件", "实际推进/回收文本位置及范围", "关联项", "状态",
    )
    header_line = next((line for line in text.splitlines() if line.startswith("| 编号 |")), "")
    header = cells(header_line) if header_line else []
    for field in required_headers:
        if field not in header:
            errors.append(f"{context} 台账表缺少列：{field}")
    if not header:
        return

    type_prefix = {"N": "N", "H": "H", "FB": "FB", "P": "P", "O": "O"}
    valid_statuses = {"PLANNED", "SEEDED", "ACTIVE", "PARTIAL", "PAID_OFF", "DEFERRED", "OPEN", "DROPPED"}
    id_column, type_column, item_column, status_column = 0, 1, 2, 9
    known_ids: set[str] = set()
    rows: list[list[str]] = []
    in_table = False
    for line in text.splitlines():
        if line == header_line:
            in_table = True
            continue
        if in_table and not line.startswith("|"):
            break
        if in_table:
            row = cells(line)
            if row and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in row):
                continue
            if len(row) != len(header):
                errors.append(f"{context} 台账表列数不匹配：{line}")
                continue
            if row[id_column] in {"", "N001"} and row[item_column] == "":
                continue
            rows.append(row)
            item_id = row[id_column].strip("` ")
            item_type = row[type_column].strip().upper()
            if item_type not in type_prefix:
                errors.append(f"{context} 台账事项类型无效：{item_id} / {item_type}")
            elif not re.fullmatch(rf"{type_prefix[item_type]}\d+", item_id):
                errors.append(f"{context} 台账编号与类型不匹配：{item_id} / {item_type}")
            elif item_id in known_ids:
                errors.append(f"{context} 台账编号重复：{item_id}")
            else:
                known_ids.add(item_id)
            if not row[item_column].strip():
                errors.append(f"{context} 台账事项缺少内容：{item_id or '无编号'}")
            if row[status_column].strip().upper() not in valid_statuses:
                errors.append(f"{context} 台账状态无效：{item_id} / {row[status_column]}")

    for row in rows:
        for linked_id in re.findall(r"\b(?:N|H|FB|P|O)\d+\b", row[8]):
            if linked_id not in known_ids:
                errors.append(f"{context} {row[0]} 引用了不存在的叙事事项 ID：{linked_id}")


def report_p6_metrics(text: str, spec_text: str, context: str,
                      target_seconds: int | None, errors: list[str]) -> None:
    """Report text facts and optional project-calibrated speech timing; never infer full runtime."""
    body_match = re.search(r"(?m)^##\s*剧本正文\s*$", text)
    body = text[body_match.end():] if body_match else text
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    visible = re.sub(r"(?m)^#{1,6}\s*", "", body)
    char_count = len(re.sub(r"\s+", "", visible))
    dialogue_pattern = re.compile(
        r"^\s*(?:\[(?:VO|OS)\]\s*)?([^△\s#：:][^：:\n]{0,24})[：:]\s*(.+?)\s*$"
    )
    dialogue_chars = 0
    for line in body.splitlines():
        match = dialogue_pattern.match(line)
        if not match or match.group(1).strip() in {"人物", "字幕", "屏幕文字", "信上写着"}:
            continue
        dialogue_chars += len(re.sub(r"\s+", "", match.group(2)))

    rate_field = re.search(
        r"(?m)^\s*-\s*对白估时参考语速（[^）]*）\s*[：:]\s*([^\n]*)",
        spec_text,
    )
    rate_text = rate_field.group(1).strip() if rate_field else ""
    rates: list[float] = []
    if rate_text and rate_text not in {"未设置", "不估", "无"}:
        rates = [float(value) for value in re.findall(r"\d+(?:\.\d+)?", rate_text)]
        if not rates or any(value <= 0 for value in rates) or len(rates) > 2:
            errors.append(
                f"P6-V-METRIC {context} 项目语速字段无法解析：{rate_text!r}；留空或填正数/正数范围。"
            )
            rates = []

    if rates:
        slow_rate, fast_rate = min(rates), max(rates)
        speech_min = dialogue_chars / fast_rate
        speech_max = dialogue_chars / slow_rate
        estimate = f"对白纯朗读约 {speech_min:.0f}–{speech_max:.0f} 秒（项目语速 {slow_rate:g}–{fast_rate:g} 字/秒）"
        if target_seconds and speech_min > target_seconds:
            print(
                f"[WARN] P6-V-METRIC {context} 对白纯朗读下限约 {speech_min:.0f} 秒，已超过 P5 目标 {target_seconds} 秒；"
                "这是复核提示，不判定成片时长。"
            )
    else:
        estimate = "项目未登记语速，不换算对白秒数"

    target_note = f"；P5目标 {target_seconds} 秒" if target_seconds else "；未登记本单元目标时长"
    print(
        f"P6-V-METRIC {context}：正文 {char_count} 字、对白 {dialogue_chars} 字；{estimate}{target_note}。"
        "不含/不推算动作、反应、空间、停顿、理解与转场时间。"
    )

    max_run = 0
    run = 0
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("<!--"):
            continue
        if dialogue_pattern.match(line):
            run += 1
            max_run = max(max_run, run)
        elif stripped.startswith("△"):
            run = 0
        elif re.match(r"^(?:EP\d{2}|U\d{3})-SC\d{3}\b", stripped):
            run = 0
        elif stripped.startswith("人物：") or stripped.startswith("##"):
            run = 0
        else:
            run = 0
    if max_run > 6:
        print(
            f"[WARN] P6-V-DIALOGUE {context} 检出连续 {max_run} 行对白且无动作行；"
            "请复核是否有意保持静态交锋、对白策略变化或表演节拍，不要求机械插动作。"
        )

    for line in body.splitlines():
        stripped = line.strip()
        if not stripped.startswith("△") or "接过" not in stripped:
            continue
        has_source = bool(re.search(r"从[^，。；]{1,24}(?:手里|手中|桌上|地上|柜台上)", stripped))
        has_giver = bool(re.search(r"[^，。；]{1,16}(?:递给|交给|递过来)", stripped))
        if not (has_source or has_giver):
            print(
                f"[WARN] P6-V-PROP {context} 道具动作未在本句定位交接来源：{stripped[:60]}；"
                "请复核上下文，若前文已交代则无需改写。"
            )


def check_short_drama_script(text: str, spec_text: str, context: str, errors: list[str]) -> None:
    min_scenes, max_scenes = 2, 4
    length_field = re.search(r"(?m)^\s*-\s*短剧单集正文上限（仅用户/平台/项目明确要求时填写，未指定则留空）\s*[：:]\s*(.*?)\s*$", spec_text)
    char_limit = None
    if length_field and length_field.group(1).strip():
        number = re.search(r"\d+", length_field.group(1))
        if number:
            char_limit = int(number.group(0))

    body_match = re.search(r"(?m)^##\s*剧本正文\s*$", text)
    body = text[body_match.end():] if body_match else text
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    # Episode/unit headings follow the screenplay format reference: ## EP01 <title>.
    episode_pattern = re.compile(
        r"(?im)^\s*##\s*(?:EP\d{2}|U\d{3})\s+.+$"
    )
    episode_headers = list(episode_pattern.finditer(body))
    if episode_headers:
        episodes = []
        for index, match in enumerate(episode_headers):
            end = episode_headers[index + 1].start() if index + 1 < len(episode_headers) else len(body)
            episodes.append((match.group(0), body[match.end():end]))
    else:
        episodes = [(context, body)]

    for title, episode_body in episodes:
        # Standard scene headers are plain lines, not Markdown headings:
        # EP01-SC001 <location> <time> <INT/EXT> / U001-SC001 ...
        scene_pattern = re.compile(
            r"(?im)^\s*(?P<id>(?:EP\d{2}|U\d{3})-SC\d{3})"
            r"\s+(?P<location>.+?)\s+(?P<time>\S+)\s+(?P<extent>内|外)\s*$"
        )
        scene_headers = list(scene_pattern.finditer(episode_body))
        scene_count = len(scene_headers)
        episode_name = title.strip() or context
        if not min_scenes <= scene_count <= max_scenes:
            errors.append(f"P6-V-HARD {context} {episode_name} 场次数为 {scene_count}，规格要求每集 {min_scenes}–{max_scenes} 场。")
        for scene in scene_headers:
            after_header = episode_body[scene.end():].lstrip("\r\n")
            next_line = after_header.splitlines()[0].strip() if after_header.splitlines() else ""
            if not next_line.startswith("人物："):
                errors.append(f"P6-V-HARD {context} 场景 {scene.group('id')} 场景头后必须紧接人物表：人物：…")
            if not scene.group("location").strip() or not scene.group("time").strip():
                errors.append(f"P6-V-HARD {context} 场景 {scene.group('id')} 地点或时间字段为空。")
        visible = re.sub(r"(?m)^#{1,6}\s*", "", episode_body)
        char_count = len(re.sub(r"\s+", "", visible))
        if char_limit is not None and char_count > char_limit:
            errors.append(f"P6-V-HARD {context} {episode_name} 正文计 {char_count} 字，超过规格上限 {char_limit} 字。")


def check_screenplay_format(text: str, context: str, errors: list[str]) -> None:
    """Validate the shared screenplay layout for every P6 format branch."""
    body_match = re.search(r"(?m)^##\s*剧本正文\s*$", text)
    body = text[body_match.end():] if body_match else text
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    scene_pattern = re.compile(
        r"(?m)^(?P<id>(?:EP\d{2}|U\d{3})-SC\d{3})"
        r"\s+(?P<location>.+?)\s+(?P<time>\S+)\s+(?P<extent>内|外)\s*$"
    )
    scene_headers = list(scene_pattern.finditer(body))
    if not scene_headers:
        errors.append(f"P6-V-HARD {context} 缺少符合规范的场景头：EP01-SC001 <地点> <时间> <内/外>。")
    seen_ids: set[str] = set()
    for scene in scene_headers:
        scene_id = scene.group("id")
        if scene_id in seen_ids:
            errors.append(f"P6-V-HARD {context} 场景编号重复：{scene_id}")
        seen_ids.add(scene_id)
        heading = re.search(r"(?m)^##\s*((?:EP\d{2})|(?:U\d{3}))\s+.+$", body[:scene.start()])
        if heading and not scene_id.startswith(heading.group(1) + "-"):
            errors.append(f"P6-V-HARD {context} 场景编号 {scene_id} 与所属单元 {heading.group(1)} 不一致。")
        after_header = body[scene.end():].lstrip("\r\n")
        next_line = after_header.splitlines()[0].strip() if after_header.splitlines() else ""
        if not next_line.startswith("人物："):
            errors.append(f"P6-V-HARD {context} 场景 {scene_id} 场景头后必须紧接人物表：人物：…")
    check_scene_layout(body, scene_pattern, context, errors)


def check_scene_layout(body: str, scene_pattern: re.Pattern[str], context: str,
                       errors: list[str]) -> None:
    """Check the canonical plain-text scene, cast, action and dialogue layout."""
    dialogue_pattern = re.compile(r"^[^：:\r\n]{1,40}[：:](?:（[^）]*）)?\s*\S.*$", re.S)
    special_pattern = re.compile(r"^(?:字幕|屏幕文字|信上写着|画外音|音效|音乐)：\s*\S.*$", re.S)
    content_body = scene_pattern.sub("", body)
    content_body = re.sub(r"(?m)^人物：.*$", "", content_body)
    for paragraph in re.split(r"\n\s*\n", content_body):
        content = paragraph.strip()
        if not content:
            continue
        if re.match(r"^#{1,6}\s+", content) or scene_pattern.fullmatch(content):
            continue
        if content.startswith("人物："):
            continue
        if content.startswith("△"):
            continue
        if dialogue_pattern.fullmatch(content) or special_pattern.fullmatch(content):
            continue
        errors.append(f"P6-V-HARD {context} 有不符合格式的段落（动作须以 △ 起行；对白须写为‘人物名：对白’）：{content[:40]}")


@dataclass
class ProjectReadiness:
    state: str
    registry: dict[str, Artifact]
    uses_json: bool
    errors: list[str]


def inspect_project(root: Path, index_name: str, registry_name: str | None) -> ProjectReadiness:
    """Read initialization state without applying a business stage or writing files."""
    index_path = root / index_name
    registry_path = root / registry_name if registry_name is not None else index_path.with_suffix(".json")
    try:
        if not root.is_dir():
            return ProjectReadiness("INVALID_ROOT", {}, False, [f"项目根目录不可用：{root}。请指定工作项目根。"])
        has_index = index_path.exists() or index_path.is_symlink()
        has_registry = registry_path.exists() or registry_path.is_symlink()
        if not has_index and not has_registry:
            return ProjectReadiness("UNINITIALIZED", {}, False, [
                f"项目尚未初始化：{root}。先执行 P0，建立索引和 P0-SPEC，再恢复原任务。",
            ])
        if has_registry and not registry_path.is_file():
            errors = [f"项目产物注册表不是可读文件：{registry_path}"]
            return ProjectReadiness("INDEX_UNAVAILABLE", {}, False, errors)
        registry, errors = read_registry(index_path, registry_path if registry_name is not None else None)
    except (OSError, UnicodeError) as exc:
        return ProjectReadiness("INDEX_UNAVAILABLE", {}, False, [f"无法读取项目索引或注册表：{exc}"])
    if errors:
        return ProjectReadiness("INDEX_UNAVAILABLE", {}, False, errors)
    return ProjectReadiness("INITIALIZED", registry, has_registry, [])


def validate(root: Path, stage: str, phase: str, index_name: str, registry_name: str | None,
             unit: str | None) -> list[str]:
    project = inspect_project(root, index_name, registry_name)
    if project.errors:
        return project.errors
    registry = project.registry
    uses_json_registry = project.uses_json
    errors: list[str] = []
    for artifact in registry.values():
        if Path(artifact.path_text).suffix.lower() != ".jsonl":
            continue
        record_path = resolve_artifact(root, artifact)
        if record_path is None or not record_path.is_file():
            errors.append(f"结构化记录文件不可定位：{artifact.artifact_id} ({artifact.path_text})")
        else:
            check_structured_jsonl(artifact, record_path, errors)
    if errors:
        return errors

    finalize_target = finalize_script = finalize_review = None
    if stage == "Finalize":
        finalize_target, finalize_script, finalize_review = check_finalize_gate(root, registry, errors)
        if phase in {"output", "handoff"}:
            check_finalize_checklist(
                root, registry, finalize_target, finalize_script, finalize_review, errors
            )
    if errors:
        return errors

    if phase in {"entry", "handoff"}:
        for pattern in INPUTS[stage]:
            matches = row_matches(registry, pattern, unit)
            if not matches:
                errors.append(f"进入 {stage} 缺少必需输入登记：{pattern}")
                continue
            check_files(root, matches, f"进入 {stage}", errors)
        for pattern in OPTIONAL_INPUTS.get(stage, ()):
            if pattern in registry:
                check_files(root, [registry[pattern]], f"进入 {stage}", errors)
        for pattern in APPROVED_INPUTS.get(stage, ()):
            matches = row_matches(registry, pattern, unit)
            if not matches:
                errors.append(f"进入 {stage} 缺少需作者确认的上游产物：{pattern}")
            else:
                require_approved(matches, f"进入 {stage}", errors)
        if stage == "P1" and "P0-SOURCES" in registry:
            source_artifact = registry["P0-SOURCES"]
            source_path = resolve_artifact(root, source_artifact)
            contains_source_rows = bool(source_path and source_path.is_file() and re.search(
                r"(?m)^\|\s*SRC-[^|]+\|", source_path.read_text(encoding="utf-8-sig")
            ))
            if status(source_artifact) or contains_source_rows:
                check_files(root, [registry["P0-SOURCES"]], "进入 P1", errors)

    if phase in {"output", "handoff"}:
        outputs: list[Artifact] = []
        for pattern in OUTPUTS[stage]:
            outputs.extend(row_matches(registry, pattern, unit))
        for artifact_pattern in OPTIONAL_OUTPUTS.get(stage, ()):
            outputs.extend(row_matches(registry, artifact_pattern, unit))
        if stage == "P0" and "P0-SOURCES" in registry:
            source_artifact = registry["P0-SOURCES"]
            source_path = resolve_artifact(root, source_artifact)
            if status(source_artifact) or (source_path and source_path.is_file() and re.search(
                r"(?m)^\|\s*SRC-[^|]+\|", source_path.read_text(encoding="utf-8-sig")
            )):
                outputs.append(source_artifact)
        if not outputs:
            errors.append(f"检查 {stage} 产物缺少登记输出：{', '.join(OUTPUTS[stage])}")
        resolved = check_files(root, outputs, f"检查 {stage} 产物", errors)
        for artifact in outputs:
            item = resolved.get(artifact.artifact_id)
            if item:
                check_document(root, stage, artifact, item[1], registry, errors, uses_json_registry)
        if stage == "P4":
            for artifact in row_matches(registry, "P4-CHAR-*"):
                check_character_document(root, artifact, artifact.artifact_id, "检查 P4 人物档案", errors)
        if phase == "handoff" and stage in APPROVAL_REQUIRED:
            require_approved(outputs, f"交接 {stage}", errors)
        if phase == "handoff" and stage == "P5":
            index_text = (root / index_name).read_text(encoding="utf-8-sig")
            stats_match = re.search(
                r"(?m)^\s*-\s*P5 拆分统计（覆盖范围、实际单元数、单集/单元时长估算、总时长）\s*[：:]\s*(.*?)\s*$",
                index_text,
            )
            if not stats_match or not stats_match.group(1).strip() or stats_match.group(1).strip() in {"待 P5 拆分后统计", "待统计", "待填写"}:
                errors.append("交接 P5 前须在项目索引填写本次覆盖范围的实际单元数与时长统计；材料不完整时可填暂估并注明依据和不确定范围。")
            decision_match = re.search(
                r"(?m)^\s*-\s*P5 规格对照与作者决定（无冲突写“无”；有冲突记录差异与作者选择）\s*[：:]\s*(.*?)\s*$",
                index_text,
            )
            if not decision_match or not decision_match.group(1).strip() or decision_match.group(1).strip() in {"待 P5 拆分后确认", "待确认", "待填写"}:
                errors.append("交接 P5 前须记录制作规格与故事拆分的对照结果；如有硬性冲突，先登记作者决定。")
        if phase == "handoff" and stage == "P4":
            require_approved(row_matches(registry, "P4-CHAR-*"), "交接 P4 人物档案", errors)
        if phase == "handoff" and stage in FINAL_REQUIRED:
            for artifact in outputs:
                if status(artifact) != "FINAL":
                    errors.append(f"定稿产物尚未标记 FINAL：{artifact.artifact_id}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path, help="文件化剧本项目根目录")
    parser.add_argument("--project-status", action="store_true", help="仅读取项目初始化状态，不执行阶段校验")
    parser.add_argument("--stage", choices=STAGES, help="当前阶段瞄点")
    parser.add_argument("--phase", choices=("entry", "output", "handoff"),
                        help="entry=开工前检查输入；output=产物完成后检查结构；handoff=检查输入、产物和作者确认")
    parser.add_argument("--index", default="00-项目索引.md", help="项目索引相对项目根目录的路径")
    parser.add_argument("--registry", help="项目产物注册 JSON 相对项目根目录的路径；默认自动读取与索引同名的 .json")
    parser.add_argument("--unit", help="分集/单元阶段限定的 UNIT_ID，例如 E001")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.project_status:
        if args.stage or args.phase or args.unit:
            parser.error("--project-status 不能与 --stage、--phase 或 --unit 同用")
        project = inspect_project(root, args.index, args.registry)
        print(f"PROJECT_STATE={project.state}")
        for error in project.errors:
            print(f"- {error}")
        return 1 if project.errors else 0
    if not args.stage or not args.phase:
        parser.error("阶段校验需要同时指定 --stage 和 --phase，单独检查初始化状态用 --project-status")
    errors = validate(root, args.stage, args.phase, args.index, args.registry, args.unit)
    if errors:
        print(f"项目阶段校验失败：{args.stage}/{args.phase}")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"项目阶段校验通过：{args.stage}/{args.phase}")
    print("此校验只核对文件、字段、ID、锚点和作者确认状态；不判定故事质量。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
