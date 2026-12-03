#!/usr/bin/env python3
"""Validate screenplay-project artifacts and stage gates from the project index."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


STAGES = ("P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "Finalize")
INPUTS = {
    "P0": (),
    "P1": ("P0-SPEC",),
    "P2": ("P0-SPEC", "P1-ANALYSIS"),
    "P3": ("P0-SPEC", "P2-DECISIONS"),
    "P4": ("P0-SPEC", "P3-STORY"),
    "P5": ("P0-SPEC", "P4-OUTLINE"),
    "P6": ("P0-SPEC", "P5-UNIT-*"),
    "P7": ("P0-SPEC", "P6-SCRIPT-*", "P5-UNIT-*"),
    "Finalize": ("FINALIZE-TARGET",),
}
APPROVED_INPUTS = {
    "P1": ("P0-SPEC",),
    "P2": ("P1-ANALYSIS",),
    "P3": ("P2-DECISIONS",),
    "P4": ("P3-STORY",),
    "P5": ("P4-OUTLINE",),
    "P6": ("P5-UNIT-*",),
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
    "P3": ("核心因果链", "人物行动与弧光", "关系变化", "信息揭示顺序"),
    "P4": ("故事全文梗概（从开端写到结局）", "宏观阶段与关键转折", "人物命运与关系弧", "高潮与结局兑现"),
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


def cells(line: str) -> list[str]:
    return [part.strip() for part in line.strip().strip("|").split("|")]


def read_registry(index_path: Path) -> tuple[dict[str, Artifact], list[str]]:
    errors: list[str] = []
    if not index_path.is_file():
        return {}, [f"找不到项目索引：{index_path}"]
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
        match = re.search(rf"(?m)^\s*-\s*{re.escape(label)}\s*[：:]\s*(.*?)\s*$", text)
        if not match or not match.group(1).strip() or match.group(1).strip() in {"填写", "待填写", "..."}:
            errors.append(f"{context} 缺少已填写字段：{label}")


def check_document(root: Path, stage: str, artifact: Artifact, path: Path,
                   registry: dict[str, Artifact], errors: list[str]) -> None:
    text = path.read_text(encoding="utf-8-sig")
    context = f"{artifact.artifact_id} ({path})"
    if not text.strip():
        errors.append(f"{context} 是空文件。")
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
        required_fields(text, ("项目名/暂定名", "稿型", "原创/改编/续写/修订", "语言与格式", "交付范围"), context, errors)
    elif stage == "P6":
        check_screenplay_format(text, context, errors)
        spec = registry.get("P0-SPEC")
        spec_path = resolve_artifact(root, spec) if spec else None
        spec_text = spec_path.read_text(encoding="utf-8-sig") if spec_path and spec_path.is_file() else ""
        if re.search(r"(?m)^\s*-\s*稿型\s*[：:].*(?:短剧|红果)", spec_text):
            check_short_drama_script(text, spec_text, context, errors)
    elif is_narrative_ledger:
        check_narrative_ledger(text, context, errors)
    elif stage == "P5":
        required_fields(text, (
            "稳定单元 ID",
            "对应总纲位置/锚点（P4-OUTLINE）",
            "一句话复述（谁要做什么，遇到什么，于是如何改变做法，结果怎样）",
            "本单元人物档案 ID（列出本单元会出场且已建档的角色；无则写“无”）",
        ), context, errors)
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
        table_headers = ("正文位置", "文本证据", "问题与影响", "建议处理")
        for header in table_headers:
            if header not in text:
                errors.append(f"{context} 缺少审查报告列：{header}")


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


def check_short_drama_script(text: str, spec_text: str, context: str, errors: list[str]) -> None:
    scene_range = re.search(r"(?m)^\s*-\s*短剧单集场数（默认 2–4；覆盖时填写范围，如 3–5）\s*[：:]\s*(.*?)\s*$", spec_text)
    min_scenes, max_scenes = 2, 4
    if scene_range and scene_range.group(1).strip():
        numbers = re.findall(r"\d+", scene_range.group(1))
        if len(numbers) >= 2:
            min_scenes, max_scenes = int(numbers[0]), int(numbers[1])

    length_field = re.search(r"(?m)^\s*-\s*短剧单集正文上限（默认 1200 字；覆盖时填写数字）\s*[：:]\s*(.*?)\s*$", spec_text)
    char_limit = 1200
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
            errors.append(f"{context} {episode_name} 场次数为 {scene_count}，规格要求每集 {min_scenes}–{max_scenes} 场。")
        for scene in scene_headers:
            after_header = episode_body[scene.end():].lstrip("\r\n")
            next_line = after_header.splitlines()[0].strip() if after_header.splitlines() else ""
            if not next_line.startswith("人物："):
                errors.append(f"{context} 场景 {scene.group('id')} 场景头后必须紧接人物表：人物：…")
            if not scene.group("location").strip() or not scene.group("time").strip():
                errors.append(f"{context} 场景 {scene.group('id')} 地点或时间字段为空。")
        visible = re.sub(r"(?m)^#{1,6}\s*", "", episode_body)
        char_count = len(re.sub(r"\s+", "", visible))
        if char_count > char_limit:
            errors.append(f"{context} {episode_name} 正文计 {char_count} 字，超过规格上限 {char_limit} 字。")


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
        errors.append(f"{context} 缺少符合规范的场景头：EP01-SC001 <地点> <时间> <内/外>。")
    seen_ids: set[str] = set()
    for scene in scene_headers:
        scene_id = scene.group("id")
        if scene_id in seen_ids:
            errors.append(f"{context} 场景编号重复：{scene_id}")
        seen_ids.add(scene_id)
        heading = re.search(r"(?m)^##\s*((?:EP\d{2})|(?:U\d{3}))\s+.+$", body[:scene.start()])
        if heading and not scene_id.startswith(heading.group(1) + "-"):
            errors.append(f"{context} 场景编号 {scene_id} 与所属单元 {heading.group(1)} 不一致。")
        after_header = body[scene.end():].lstrip("\r\n")
        next_line = after_header.splitlines()[0].strip() if after_header.splitlines() else ""
        if not next_line.startswith("人物："):
            errors.append(f"{context} 场景 {scene_id} 场景头后必须紧接人物表：人物：…")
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
        errors.append(f"{context} 有不符合格式的段落（动作须以 △ 起行；对白须写为‘人物名：对白’）：{content[:40]}")


def validate(root: Path, stage: str, phase: str, index_name: str, unit: str | None) -> list[str]:
    errors: list[str] = []
    index_path = root / index_name
    registry, registry_errors = read_registry(index_path)
    errors.extend(registry_errors)
    if errors:
        return errors

    if phase in {"entry", "handoff"}:
        if stage == "P0" and not index_path.is_file():
            errors.append("P0 开工前依据 CHAT-REQUEST；先建立项目索引并登记 P0-SPEC，再运行 P0/output 校验。")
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
        for artifact_id in OPTIONAL_OUTPUTS.get(stage, ()):
            if artifact_id in registry:
                outputs.append(registry[artifact_id])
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
                check_document(root, stage, artifact, item[1], registry, errors)
        if stage == "P4":
            for artifact in row_matches(registry, "P4-CHAR-*"):
                check_character_document(root, artifact, artifact.artifact_id, "检查 P4 人物档案", errors)
        if phase == "handoff" and stage in APPROVAL_REQUIRED:
            require_approved(outputs, f"交接 {stage}", errors)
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
    parser.add_argument("--stage", required=True, choices=STAGES, help="当前阶段瞄点")
    parser.add_argument("--phase", required=True, choices=("entry", "output", "handoff"),
                        help="entry=开工前检查输入；output=产物完成后检查结构；handoff=检查输入、产物和作者确认")
    parser.add_argument("--index", default="00-项目索引.md", help="项目索引相对项目根目录的路径")
    parser.add_argument("--unit", help="分集/单元阶段限定的 UNIT_ID，例如 E001")
    args = parser.parse_args()
    errors = validate(args.root.resolve(), args.stage, args.phase, args.index, args.unit)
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
