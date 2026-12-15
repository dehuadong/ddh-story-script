# Finalize 测试验证记录（TEST-ONLY / SIMULATED）

## 正向路径

使用 Finalize-模拟批准记录.md 中的测试数据：

- FINALIZE-TARGET：TEST-P6-SCRIPT-E001，版本 v2，范围 E001，状态 APPROVED（仅测试）。
- 对应 P7 报告：TEST-P7-REVIEW-E001-v2，结论“通过”（仅测试）。
- 作者批准：TEST-ONLY 模拟记录明确指向同一稿件 ID、版本和范围。

预期：Finalize 门槛接受同一 ID/版本/范围的目标稿件、P7 通过报告和模拟作者批准记录。不得将结果写成真实定稿。

## 负向路径

分别移除或错配以下字段，验证拒绝 FINAL：
1. 缺少 FINALIZE-TARGET；
2. 目标稿件版本与 P6-SCRIPT 不一致；
3. P7 报告不是“通过”；
4. P7 报告指向不同稿件 ID、版本或范围；
5. 缺少作者明确批准记录；
6. 作者记录没有指明准确稿件 ID、版本和范围。

## 已有自动化覆盖

根目录 scripts/test_validate_skill.py 的项目 Finalize gate 回归测试覆盖：
- 目标稿件与 P7 报告的对应关系；
- 作者批准记录；
- 作者记录缺少精确 ID/版本/范围时拒绝；
- P7 必须为批准输入。

该自动化测试是代码级门槛验证；本记录的模拟数据用于说明测试语义。真实作者批准、真实作品归档不在 D06 技能开发测试范围。
