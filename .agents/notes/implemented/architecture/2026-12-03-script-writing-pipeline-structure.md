# Agent Note: 剧本创作技能全阶段分层与结构化数据

Status: implemented

## Problem

剧本创作技能的 P0–P7 工作流和 P0-SPEC 五条路由轴已经存在，但除 P6 外，各阶段内部方法仍以含义不清的 L0/L6 局部编号混排。模型难以稳定区分项目路由、阶段职责、实体索引和正文位置。项目产物注册表又依赖 Markdown 表格解析；长篇来源、改编决定、故事状态、批量单元和审稿问题缺少按需的结构化契约。

只增加文件会制造重复内容；只增强 Markdown 解析又无法稳定校验字段、状态和关系。需要用语义层级整理阶段责任，并仅把确实需要被机器查询或检查的数据结构化。

## Decision

采用“P0–P7 工作流 × L1–L5 项目路由轴 × 阶段内语义瞄点 × 数据表示”的四层约定。

- `P` 是纵向阶段；`L1–L5` 分别表示输入来源、故事边界、媒介/制作规格、分集关系、本轮交付范围；不同轴可组合。
- 阶段内使用语义稳定 ID：`P#-M-*` 共用方法、`P#-D-*` 决策/数据、`P#-F-*` 形态分支、`P#-C-*` 正文技法、`P#-V-*` 验证、`P#-G-*` 闸门。项目实体 ID、产物 ID 和正文锚点各自独立。
- Markdown 是创作解释和叙事正文的权威格式。`00-项目索引.json` 是新建文件化项目五条 L 轴及产物路径、状态、范围、锚点、上游关系的唯一机器注册表；`00-项目索引.md` 保留解释、阅读记录和项目续写摘要，并链接机器字段。
- 项目注册表 schema 位于 `skills/script-writing/schemas/project-artifact-registry.schema.json`。长篇/批量任务按需使用 `stage-records.schema.json` 定义的 JSONL 记录；未触发时不建空数据文件。记录的机器字段只有一个权威来源，叙事文档链接或展示生成视图。
- `validate_project.py` 优先验证 JSON 注册表和已登记 JSONL；没有 JSON 注册表时继续读取既有 Markdown 项目。发现 JSON 与 Markdown 双注册表时阻断，避免两个权威来源并存。P0 按需登记创作构想草案和素材整理副本索引；副本索引必须关联 P0-SOURCES 中同一来源及权威路径，并指向项目目录内实际存在的整理文件。

阶段内分组及机器数据入口如下：

| 阶段 | 语义瞄点 | 按需结构化数据 |
|---|---|---|
| P0 | `P0-D-PROFILE`、`P0-D-REGISTRY`、`P0-D-SOURCE`、`P0-G-READY` | JSON 注册表：L1–L5 与产物路由；按需 `P0-CONCEPT` 草案、`P0-SOURCE-COPY-{SOURCE_ID}` 索引 |
| P1 | `P1-M-ANALYSIS`、`P1-M-COVERAGE`、`P1-D-SOURCE`、`P1-D-SOURCE-LEDGER` | `P1-SOURCE-LEDGER`：来源切片、锚点、读取/事实状态 |
| P2 | `P2-M-DECISION`、`P2-D-ADAPT`、`P2-D-RECORD` | `P2-ADAPT-LEDGER`：ADP 决定、来源与影响 ID、作者状态 |
| P3 | `P3-M-STORY`、`P3-D-SCOPE` | 默认 Markdown；跨阶段核心事件沿用 EVT ID |
| P4 | `P4-M-OUTLINE`、`P4-D-BASELINE`、`P4-D-STATE` | `P4-STATE-LEDGER`：复杂项目的 RULE/EVT/ARC/INFO 状态 |
| P5 | `P5-M-SEGMENT`、`P5-D-UNIT-MAP`、`P5-D-UNIT-LEDGER` | `P5-UNIT-LEDGER`：批量单元状态与规格核对 |
| P6 | `P6-M-COM`、`P6-F-*`、`P6-C-*`、`P6-V-*` | Markdown 正文权威；当前没有第二份可编辑剧本或派生定位索引 |
| P7 | `P7-M-REVIEW`、`P7-V-REGRESSION`、`P7-D-FINDINGS` | `P7-FINDINGS`：批量问题位置、依据与修复状态 |

阶段说明和产物契约见 [总控](../../../../skills/script-writing/SKILL.md) 与各 `references/P0–P7` 方法页；产物注册表和记录 schema、素材整理索引 schema、项目校验入口分别见 [项目注册表 schema](../../../../skills/script-writing/schemas/project-artifact-registry.schema.json)、[阶段 JSONL schema](../../../../skills/script-writing/schemas/stage-records.schema.json)、[素材整理副本索引 schema](../../../../skills/script-writing/schemas/source-copy-index.schema.json) 和 [项目校验器](../../../../skills/script-writing/scripts/validate_project.py)。

## Alternatives considered

- **全 Markdown，继续解析表格**：迁移成本低、易读；但注册字段与状态容易漂移，长篇批次和跨阶段引用难以机械核验，因此只保留为既有项目兼容方式和轻量叙事记录。
- **所有产物全部 JSON 化**：字段一致、易校验；但故事推理和创作正文难读难写，也会强迫简单项目维护空结构，因此不采用。
- **语义分层并按机器用途混合格式**：阶段规则和产物权威仍可由人读，项目路由与批量状态可机械校验；需要维护 schema 与兼容校验逻辑，适合当前通用技能兼顾短任务和长篇项目的范围。

## Consequences

项目已有的阶段输入、制作方法和交接内容继续作为阶段规则；含义不清的局部 L0/L6 已按职责改为语义瞄点。P0 注册表、输入读取说明、模板和校验器现在采用 JSON 唯一机器权威；旧 Markdown 注册表保留读取兼容。各阶段 JSONL 契约仅在长篇或批量追踪触发时启用，避免轻量任务新增维护负担。

P0 对点子/提案沟通增加可选 `P0-CONCEPT`，只保存候选方向和开放问题，不替代批准后的 P0-SPEC。长篇合订本按需制作“素材整理副本”，按 `SRC-{SOURCE_ID}` 分目录并登记 `拆分索引.json`；索引关联素材清单中的权威路径，逐条标记副本覆盖范围和读取状态，原件保持不动。项目校验器核对来源登记、路径一致性和副本文件存在性。

收益是阶段路由、方法定位和机器字段有各自稳定入口；代价是新增 JSON Schema 和校验逻辑，模板/字段升级时需同步更新文档、schema、校验器。P6 长剧本派生定位索引没有实现，因为当前没有准确切片索引的实际消费方；出现批量定位需求后再单独定义生成、失效和重建契约。内容质量仍由 P7 与作者判断，结构校验 PASS 不代表故事质量 PASS。

验证已运行：

- `python skills/script-writing/scripts/validate_skill.py` 通过。
- 技能包校验比对 JSONL Python 运行规则与 JSON Schema 中的必需字段、枚举、数组/字符串类型和 ID pattern。
- Python AST 语法解析与三个 JSON 文件解析通过。
- 临时项目样例中，P0 JSON 五轴指针检查与 JSON 注册表通过；`P1-SOURCE-LEDGER` 检查通过；旧 Markdown 注册表兼容样例通过；临时目录已清除。
- `git diff --check` 通过。
