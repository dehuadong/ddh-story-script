# 剧本创作提示词与技能方法逐阶段分析

> 源仓库：`E:/novelist/inkos`；复核日期：2026-12-02。范围仅限通用剧本和竖屏短剧创作，不含分镜、互动影游。

## 1. 两条写作入口

| 入口 | 输入 | 写作 Agent | 后续处理 |
|---|---|---|---|
| 通用剧本：`script_create` → `runScriptCreation` | 标题、作者请求、格式、源素材、集数/时长、任务要求 | `ScriptCreationAgent` | 仅发生 output-limit 续写时调用 Markdown 恢复 |
| CLI 短剧：`drama-write` | Brief、素材分析、全剧方案、本批细纲；可选机制笔记与参考 | `ShortDramaFirstEpisodesWriterAgent` | 可选独立审稿，不自动按审稿意见重写 |

下面的阶段是提示词内容的分析划分，不是一个统一的运行时六阶段工作流。

## 2. 通用剧本提示词逐阶段

### 2.1 规格构造（代码渲染，不调用模型）

`runScriptCreation` 将动作参数构成 `ScriptCreationInput`。作者请求来自当前执行证据；指令和补充要求会合并；源素材路径会先解析为文本。`renderScriptSpec` 把字段渲染成规格 Markdown，包含目标格式、集数/时长、原素材类型、作者原始请求（有值时）、创作任务与方案、源素材摘要。摘要记录是否提供全文及字符数，不会替代后续 prompt 中的全文素材。

内置格式字符串为 `vertical_short_drama`、`screenplay`、`audio_drama`、`interactive_script`、`general_script`；也接受自定义字符串并原样显示。此处不是格式白名单校验。

### 2.2 正文生成 System prompt

中文 system 内容有三层：按已激活的剧本技能执行；输出准确的 `## 人物`、`## 剧本正文` 标题且必须是完整可排演稿；只输出 Markdown，不写流程说明、模型自述或“以下是”。英文版本对应 `## Characters`、`## Script`。

### 2.3 正文生成 User prompt

按顺序拼接：

1. `## 创作规格`：完整规格 Markdown。
2. `## 完整源素材`：完整 sourceText；未提供时明确要求根据规格和用户要求写可扩展稿。
3. `## 输出格式`：标题、人物、剧本正文骨架，并要求遵循技能和目标格式。

注意：技能全文不在这个 builder 中逐字复制。通用 `script` Profile 将 `inkos-script-writing` 声明为必需技能，由 Agent 的技能上下文提供。

### 2.4 技能方法（`inkos-script-writing/SKILL.md`）

- 遵守用户选择的格式和改编边界，不擅自把忠实改编改成商业重写。
- 将内心活动转为行为、对白、走位、道具、证据、声音或可见后果；动作行只写可表演或可感知信息。
- 场景围绕目标、阻力、转折和后果；对白应改变冲突、关系、信息或情绪，而非解释前提。
- 未获授权时保留人物关系、因果脊柱、关键事件、视角限制与禁忌。
- 修订对白时核对说话者已知信息、承认内容、诉求和选择；限定在授权编辑范围，保留未授权动作和走位。
- 分集剧要有完整的单集戏剧运动和继续观看的理由，不用摘要取代场景。
- 明确制作约束，但避免预算要求损害人物逻辑。
- 数字/记录反转要分别写清错误值与核实值，核对全文时间线，并表现核实过程。
- 按要求交付干净 Markdown。

`references/episode-scene-craft.md` 和 `references/hongguo-episode-prompts.md` 是补充资料；通用 prompt builder 没有把两份参考全文硬拼进 user prompt。

### 2.5 输出上限续写提示

`completeLongForm` 只处理传输层确认的 `output-limit`，默认最多续写 3 次。它把已生成文本作为 assistant 消息，再附加续写 user 指令：从中断处继续同一 Markdown，不重写开头、不概括、不重复已完成小节、不解释，只输出后续并完成文档。片段合并使用最多 4096 字符的精确重叠匹配，不做语义去重。

### 2.6 通用剧本恢复提示

通用 Agent 在续写后调用 `recoverProductionMarkdown`：

- System：恢复为唯一完整 Markdown；片段可能含草稿、重复后缀或整篇重启；保留用户需求和可用内容，移除过程说明、包装和重复文档/小节；要求不要概括或缩短正文。
- User：列出必需标题并附合并后的全部片段。
- `maxTokens` 为 32,000；代码没有显式指定 temperature，因此不能称作“代码锁定 0.1 低温”。

恢复后的标题没有程序断言；runner 对最终工件只检查非空。

## 3. CLI 短剧提示词逐阶段

### 3.1 输入资料

必需文件：Brief JSON、素材分析、全剧方案、本批分集细纲。可选机制笔记和额外参考。`--episodes` 缺省 10，范围 1–30；Brief 的 `targetEpisodes` 是全剧集数限制，本次 episodes 是本批交付数。

### 3.2 Writer System prompt

短剧专用固定方法：

1. 写可拍、可演的正文，不写摘要或表格。
2. 优先场面、动作、对白、站位和事件后果，少用旁白/心理说明。
3. 每集 2–4 场，时长以 Brief 为准；2–3 分钟时通常 850–1200 中文字符，第 1 集要完整。
4. 每集围绕中心事件，并明确改变冲突、证据、关系、危机或情绪；开篇有迫使角色回应的事件，阶段末集承接后续。
5. Benchmark 借机制，不复制样例的人名、地点、道具、连续桥段或识别性表达。
6. 人物能力必须通过行动表现。
7. 大场面由 Brief/原素材决定，不默认加码；启用后应服务目标、代价、线索和新危机。
8. 长线短剧不能过早耗尽终局揭晓与回报。
9. 只输出剧本，不写说明、审稿意见、字数说明或模型自述。

### 3.3 Writer User prompt 拼接顺序

1. 任务：根据素材理解、机制、全剧方案和前 N 集细纲写正文，明确不是大纲。
2. 客户 Brief：项目名、素材类型、总集数、时长、必须保留、希望强化、禁忌、补充说明；空字段省略。
3. 原素材理解全文。
4. 可选 Benchmark 机制。
5. 全剧方案全文。
6. 前 N 集细纲全文。
7. 可选额外参考。
8. 写作要求：一次写完本批、服从 Brief、大场面规则、人物行动、短冲突对白、可拍动作、适用时长要求、阶段结点、只输出剧本。
9. 格式样例：项目标题；逐集标题；场次行；人物、`△`动作、角色台词、集尾钩子。

System prompt 写稳定通则，User prompt 提供项目事实和本次任务。部分规则有意重复强调。

### 3.4 短剧续写和程序解析

短剧 Agent 也使用 `completeLongForm`，temperature 0.55；最大 token 请求按 `min(client.maxTokens, max(16384, episodeCount * 2400))`。它没有配置 `recoverAfterContinuation`，所以不会执行通用剧本的恢复提示。

返回后 `parseShortDramaScriptDraft` 检查：存在剧名一级标题；分集标题数等于预期；集号从 1 连续递增；每集正文非空。它不验证剧本质量、忠实度、目标字数或钩子是否有效。

## 4. 可选短剧审稿提示

Reviewer System 要求按短剧主编/制片视角判断可拍性、追看理由和原素材主线，不做机械打分；大场面评价服从 Brief；检查长线信息是否过早消耗；意见必须点名集数、问题、影响、改写方向和应保留优点。

Reviewer User 按序放入审稿任务、Brief、素材分析、可选机制、全剧方案、格式化后的完整剧本，并要求给总判断、三个具体问题、影响、改写建议和保留项。审稿结果非空检查通过后可由 `--review-out` 保存；不会自动进入改写循环。

## 5. 哪些阶段有模型提示词

| 阶段 | 独立 LLM 调用 | 提示词/方法来源 |
|---|---|---|
| 通用立项与规格 | 否 | `renderScriptSpec` 代码模板 |
| 改编与视听转译 | 无独立 Agent | 已激活的剧本技能及用户输入 |
| 戏剧单元与篇幅预算 | 无独立 Agent | 技能、格式、集数/时长、素材 |
| 正文写作 | 是 | 通用或短剧的 System + User prompt |
| 输出上限续写 | 条件触发 | `completeLongForm` 固定续写指令 |
| 续写后恢复 | 通用剧本有；短剧无 | 通用恢复 System + User prompt |
| 短剧审稿 | 可选 | Reviewer System + User prompt |
| 持久化 | 否 | 代码检查非空并同步工件/修订 |

因此，“六阶段”是分析索引，不等于六次模型调用。程序门禁和提示词要求也应分开描述。

## 6. 源码索引

- 通用 prompt/spec/recovery：`E:/novelist/inkos/packages/core/src/agents/script-storyboard.ts`
- 通用入口：`E:/novelist/inkos/packages/core/src/pipeline/script-storyboard-runner.ts`
- Profile/技能声明：`E:/novelist/inkos/packages/core/src/harness/builtin-profiles.ts`
- 技能方法：`E:/novelist/inkos/packages/core/skills/inkos-script-writing/SKILL.md`
- 技能参考：`E:/novelist/inkos/packages/core/skills/inkos-script-writing/references/episode-scene-craft.md`、`hongguo-episode-prompts.md`
- 短剧 writer/reviewer/解析：`E:/novelist/inkos/packages/core/src/agents/short-drama.ts`
- 短剧 CLI：`E:/novelist/inkos/packages/cli/src/commands/short-drama.ts`
- 续写/精确重叠合并：`E:/novelist/inkos/packages/core/src/llm/long-form-completion.ts`
