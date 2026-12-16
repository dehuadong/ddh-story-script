# 剧本创作技能包维护说明

本文件面向技能包开发与维护，不属于剧本项目创作流程。技能包结构、方法、模板和资源的开发校验脚本位于仓库根目录 `scripts/validate_skill.py`；项目创作时使用本技能包内 `scripts/validate_project.py` 执行阶段文档闸门，具体命令写在 `SKILL.md`。

修改 `SKILL.md`、阶段方法、模板或技能包结构后，在仓库根目录运行：

```powershell
python scripts/validate_skill.py
```

仓库根目录的 `scripts/validate_skill.py` 检查技能包定义、阶段输入契约、产物/目录模板、JSON Schema、本地引用和模板结构；也比对技能包的 JSONL 运行时字段/枚举/ID 规则与 schema，避免两者悄然分叉。它不检查用户项目。进入业务阶段前，可运行 `python skills/script-writing/scripts/validate_project.py --root "<PROJECT_ROOT>" --project-status` 读取初始化状态。输出 `PROJECT_STATE`；`INITIALIZED` 返回 0，其余状态返回 1 并说明原因。该命令不执行阶段校验，也不创建项目文件。

`validate_project.py` 面向文件化剧本项目，优先读取 `00-项目索引.json` 作为唯一机器产物注册表；没有该文件时兼容旧 Markdown 注册表。项目校验由 Python 内建契约执行，schema 文件供编辑器和其他工具使用；结构性修改须同时更新两处并通过 `validate_skill.py`。项目脚本检查输入路径、阶段产物结构、编号/引用和作者确认状态；P0 检查故事范围、材料覆盖、系列收束目标等规格字段，校验 `P0-CONCEPT` 草案结构，以及 `P0-SOURCE-COPY-{SOURCE_ID}` 索引的来源信息、范围和副本文件存在性；P1–P4 检查范围边界字段；P5 检查单元大纲关键字段、一句话复述及交接时的拆分统计，登记了叙事信息台账时检查其条目 ID/类型/状态；P6 检查统一场景头/人物表/动作/对白格式，短剧还按 P0-SPEC 核对每集场数与正文上限。注册的 `P1-SOURCE-LEDGER`、`P2-ADAPT-LEDGER`、`P4-STATE-LEDGER`、`P5-UNIT-LEDGER`、`P7-FINDINGS` JSONL 按 Python 内建规则检查。时长估算、因果完整、人物选择与情绪兑现由阶段方法和 P7 审读核对，不由机械脚本代判。
