# D05｜P7 独立定稿验收与 Finalize 接口实施报告

## 任务与基线

- 父工单：Issue #1
- 本批工单：Issue #30
- 实施分支：`implementation/d05-p7-finalize-contract`
- 目标集成分支：`implementation/p6-writing-methods`
- 实施基线：D04 合并提交 `6293d2f0e59d6a62db2d9c150ba4c9db454a64a9`
- 最终验收以 PR 最新 HEAD 的 CI 为准。

## 实施摘要

### P7 独立只读定稿验收

- 明确 P7 是独立定稿验收主体，独立的是验收职责/基准/判断过程，不虚构多个真实审稿人或外部验证。
- 冻结稿件产物 ID、版本、验收范围、委托/规格、已批准 P4 总纲、适用 P5 单元大纲及其版本/批准状态。
- 全稿、单元/连续单元和局部验收分别限定覆盖范围；不以抽样、摘要或局部阅读推断全稿通过。
- 核验委托/交付规格、总纲一致性、单元大纲一致性、事实与跨单元连续性、制作可行性、完整交付。
- 每项不符合项必须定位正文证据及批准依据条款/节点，说明差异、影响、严重度和责任回退方向。
- 区分正文不一致、批准依据冲突/缺项、制作可行性风险、尚无法验证和纯审美建议；审美偏好不得伪装成验收不符合项。
- 结论明确为通过、附条件通过/待补证、不通过；只有通过可交 Finalize，其他结论不得进入 FINAL。
- 正文修订退回 P6；批准依据冲突退回上游；修订后以新版本复验；沿用既有 P7-FINDINGS，不新增问题台账。

### Finalize 接口与权限门槛

- Finalize 只承接同一稿件产物 ID、版本、范围的 P7-REVIEW“通过”报告。
- `FINALIZE-TARGET` 的路径/版本/范围必须与唯一 P6-SCRIPT 产物一致；其状态必须在作者明确批准该版本后设为 `APPROVED`。
- `FINAL-CHECK` 必须记录对应 P7-REVIEW、P7 通过结论、目标稿件 ID/版本/范围及可追溯的作者明确批准记录。
- P7 通过不等于作者批准；缺少 P7 通过、版本不匹配或作者批准时不得标记 FINAL。
- Finalize 只核对交接条件、文件/版本关系、作者批准和归档；不重做 P7 验收或 P6 创作质量审查。
- 后续版本变更使旧版本的 P7 验收结论不再适用于新版本。

## 项目级机械校验

本批发现仅修改根目录技能包校验器不足以执行 P7→Finalize 实际项目门槛，因此按 Issue #30 的“必要接口补充”说明，有限修改既有项目校验器和模板，不新增 Schema 或状态系统。

- P7 入口要求 P0-SPEC、P4-OUTLINE、P6-SCRIPT 和 P5-UNIT；P0-SPEC、P4-OUTLINE、P5-UNIT 必须为作者批准状态。
- P7 报告结构校验要求稿件 ID/版本/范围、委托/规格/总纲/单元大纲版本、实际读取覆盖和明确结论；通过时必须填写唯一被验收版本，非通过结论不得填写。
- Finalize 入口验证 FINALIZE-TARGET 与唯一 P6-SCRIPT 的路径/版本/范围匹配、目标状态为 APPROVED，并要求唯一匹配的 P7-REVIEW 对同一稿件 ID/版本/范围明确通过。
- Finalize 输出/交接验证 FINAL-CHECK 的目标 ID/版本/范围、P7-REVIEW ID、P7 结论和作者批准记录；作者批准记录必须指向同一目标 ID/版本。
- 根目录技能包校验器同步检查 P7/Finalize 方法、总控路由、现有模板字段和项目级校验规则。

## 修改文件

1. `skills/script-writing/references/P7-审稿修订.md`
2. `skills/script-writing/references/Finalize-定稿归档.md`
3. `skills/script-writing/SKILL.md`
4. `skills/script-writing/templates/审查报告.md`（既有模板深化）
5. `skills/script-writing/templates/定稿检查单.md`（既有模板深化）
6. `skills/script-writing/scripts/validate_project.py`（必要的项目级交接校验）
7. `scripts/validate_skill.py`
8. `scripts/test_validate_skill.py`

未修改 P6-V-READ、P6-M1—M7、P5 叙事信息台账/Schema、main；未执行 D06。

## 回归测试设计

- P7 版本/范围/批准基准与覆盖边界。
- P7 不符合项证据和分类。
- 附条件通过/不通过不得进入 Finalize。
- Finalize 必须匹配同一稿件 ID/版本/范围的 P7 通过报告。
- Finalize 必须有作者批准，且目标注册状态为 APPROVED。
- 负向覆盖：P7 非通过、目标版本不匹配、目标未批准、P7 必需批准基准缺失、Finalize 清单字段不匹配。
- 正向覆盖：同一目标稿件的 P7 通过报告与作者批准记录满足接口契约。

最终回归测试：41/41 通过。

## 最终验收状态

最终 PR HEAD：`bc6c227de94fbceadfc16a3ff5f0f7920825a7b6`。

GitHub Actions Run [#49510260936](https://github.com/dehuadong/ddh-story-script/actions/runs/49510260936)：SUCCESS；根目录完整技能包校验通过，41/41 回归测试通过。

独立 PR：[ #30 D05｜P7 独立定稿验收与 Finalize 接口](https://github.com/dehuadong/ddh-story-script/pull/30)。等待用户第二次确认合并；未合并 main。
