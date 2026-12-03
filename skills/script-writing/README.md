# 剧本创作技能包维护说明

本文件面向技能包开发与维护，不属于剧本项目创作流程。项目创作时使用 `scripts/validate_project.py` 执行阶段文档闸门，具体命令写在 `SKILL.md`。

修改 `SKILL.md`、阶段方法、模板或技能包结构后，在本目录运行：

```powershell
python scripts/validate_skill.py
```

`validate_skill.py` 检查技能包定义、阶段输入契约、项目索引与目录模板、本地引用和模板结构。它不检查用户项目。`validate_project.py` 面向文件化剧本项目，检查输入路径、阶段产物结构、编号/引用和作者确认状态；短剧 P6 还按 P0-SPEC 核对每集场数与正文上限。它不判断故事质量，内容审读仍由 P7 负责。
