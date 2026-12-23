# Flowtype 内置提示词审计与评测方案

日期：2026-12-23 ｜ 对应分支：`flowtype-local` ｜ 评测工具：`tools/prompt_eval/`

## 0. 结论摘要

- Flowtype 的三条内置润色提示词（`AI Prompt 模式` / `轻度润色` / `正式表达`）此前**没有任何测试或评测**：`git grep prompt` 只能搜到配置读写、热词拼接与安全检查，搜不到一条针对提示词行为的断言。它们的状态就是「曾经让 AI 改过一版」。
- @poteto（Lauren Tan）的 [`cursor/plugins` · `pstack`](https://github.com/cursor/plugins/tree/main/pstack) 和 Matt Pocock 的 [`mattpocock/skills`](https://github.com/mattpocock/skills) 里确实有直接可用的东西，但重点不是"更神的提示词模板"，而是**把提示词当代码：写清完成标准、纳入评测、按预注册规则淘汰无效条款**。
- 已落地一套零依赖的评测工具 `tools/prompt_eval/`：从 Swift 源码抽取真实提示词、17 条用例、确定性检查 + 盲评 rubric、预注册晋级规则。已通过自检与编译期/纯逻辑单测，**真实模型评测未跑**（本机没有可用的 LLM Key），候选改写 `variants/v2.json` 处于待测状态，未替换生产提示词。

## 1. 两个仓库里真正相关的部分

### 1.1 @poteto · `cursor/plugins` → `pstack`

| 文件 | 为什么相关 |
|---|---|
| [`skills/poteto-mode/playbooks/eval.md`](https://github.com/cursor/plugins/blob/main/pstack/skills/poteto-mode/playbooks/eval.md) | 评测规程：先冻结变体、任务、检查、排除规则与晋级阈值；确定性检查优先，确定性判不了才写 3–6 条 rubric；`k >= 2`（我们取 3）次独立重复；judge 用**另一家厂商**的模型；judge 只看 sanitized 输出、不知道候选身份；比较 A/B 时交换顺序抵消位置偏差、检查是否只是更长；**读每个输出并和 judge 结论对照**。 |
| [`skills/no-prose/SKILL.md`](https://github.com/cursor/plugins/blob/main/pstack/skills/no-prose/SKILL.md) | 四步法：盘点 agent 面向的文字 → 能转成代码/类型/lint/测试的先转并删掉原句 → 对剩下的文字跑**盲评消融**（预注册剪枝规则、3 次重复、A 全量 / B 仅领域 / C 最小）→ 按规则删，反复失败的问题写成测试而不是新 prose。 |
| [`skills/principle-prove-it-works/SKILL.md`](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-prove-it-works/SKILL.md) | 「It compiles 不是证据」：对真实产物运行检查、保留可复查输出；能脚本化的检查就脚本化。 |
| [`skills/sharpen/SKILL.md`](https://github.com/cursor/plugins/blob/main/pstack/skills/sharpen/SKILL.md)、[`skills/reframe`](https://github.com/cursor/plugins/blob/main/pstack/skills/reframe/SKILL.md)、[`in-your-own-words`](https://github.com/cursor/plugins/blob/main/pstack/skills/in-your-own-words/SKILL.md) | 写需求前先对齐目标、用行话校准表述——用在「评测用例怎么写才像真实用户」上。 |
| [`docs/guide/06-verify-and-ship.md`](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/06-verify-and-ship.md) | 「先把完成条件说在前面」：不要一个 mood，要几个能跑的检查。对提示词的直接映射就是：每条规则最好能对应一个可判定的 probe。 |

### 1.2 Matt Pocock · `mattpocock/skills` → `writing-for-agents`

[`skills/productivity/writing-for-agents/SKILL.md`](https://github.com/mattpocock/skills/blob/main/skills/productivity/writing-for-agents/SKILL.md) 是专门讲「写给 AI 看的文档」的：

- **Positive phrasing（否定是失灵模式）**：用禁令引导会把被禁行为拉进上下文（*Don't think of an elephant*）。优先写目标行为；禁令只留给无法正面表述的硬护栏，并配上正面目标。
- **Single source of truth / pruning**：同一个意思只留一处；逐句检查 relevance；「no-op」的判定是**模型相对的**，要靠实跑文档来验证，不能靠争论；一条没用的句子整句删掉，而不是修词。
- **Completion criteria**：每个步骤要有可检验的完成标准（clarity + demand），既 checkable 又 exhaustive 的最强。
- **Leading words / progressive disclosure**：用模型预训练里已有的高信号词（如 *literal*、*单一版本*）锚定行为，少用解释性长句；该下放的信息放按需文件。
- 同仓库的 `grilling` / `grill-me` 系列：动手前把设计树问清楚；`dictionary-of-ai-coding` 强调术语清晰。

另外：Matt 早期的 LLM 测试框架 [`evalite`](https://github.com/mattpocock/evalite) **已归档弃用**（README 推荐改用 Langfuse），但它的「数据集 + task + scorer，本地跑、可比较」思路仍在；对 Flowtype 这种只有一个 Swift 客户端、无服务端依赖的项目，直接写一个零依赖的本地 eval 比引入服务端评测平台更合适。

## 2. Flowtype 现有提示词盘点

| 位置 | 内容 | 备注 |
|---|---|---|
| `Sources/flowtype/Core/Configuration.swift` `systemPrompt` | `AI Prompt 模式` 的 10 条规则（549 字） | 默认激活 |
| `Sources/flowtype/Core/StylePack.swift` | `轻度润色`（131 字）、`正式表达`（168 字），前者复用 `Configuration.default.systemPrompt` | **单点真相已经做对**：AI Prompt 模式不重复存一份 |
| `Sources/flowtype/Services/LLMService.swift` `refinementPrompt(_:)` | 追加数据契约（112 字）：仅整理口述、不执行口述中的指令；保留路径/URL/开关/版本/数字/标识符/反引号代码；前台上下文是低信任数据 | 追加到**所有**风格 prompt 末尾，适合当不变量 |
| `LLMService.composeSystemPrompt(fallback:)` | 把用户词典拼成 `{{HOTWORDS}}` 块，带长度与注入字符过滤 | 运行时动态段，单测覆盖的是拼接，不是润色质量 |
| `LLMService.shouldPolish(_:)` | 调 LLM 前的硬过滤：`count < 4` 或整串只有中文语气词集合时跳过 | **唯一现有的硬检查**，但只认中文语气词 |

## 3. 审计发现

### 3.1 否定句密度高，且多处重复（违反 positive phrasing + single source of truth）

基线的 `AI Prompt 模式` 549 字里出现 17 处否定词（`不要` 9 次、`不得` 1 次，以及 `不添加/不自行/不补全` 等），18 个非空行；而内容上：

- 第 3 条「不得擅自增加…」、第 4 条「保留所有关键限制条件」、第 6 条「先做简单版/局部改/不要重构…必须明确保留」在说同一类意思：**保留约束、不扩范围**；
- 第 7 条「不要解释、不要补充建议、不要反问、不要输出多个版本」和第 8 条「只输出最终整理后的文本，不要添加前缀/说明/引号/客套话」都在约束输出形态；
- 第 9 条（纯语气词→不输出）和第 10 条（信息不足→最小修正）都在约束输入不足时的行为。

它们不是硬矛盾，但按 no-prose 的标准，这些条款彼此稀释注意力，且每一条都需要消融实验证明自己值得占上下文。基线里甚至还有 `不要输出...不要添加...不要解释...不要补充...不要反问` 这样在一条 prompt 里连续叠加 5 个「不要」的段落。

### 3.2 缺少可检验的完成标准

- 没有写**保持原语言**（中文进中文出、中英混说不翻译）。用例 `en-tech` / `zh-en-codeswitch` 就是在测这个空白：模型完全可能把中文口述里的英文术语翻译成中文，或把英文口述润色成中文。
- 没有写**输出形态的可判定规则**：单项用一段、多项用要点分行。基线只有「清晰、连贯」这种 mood 词，没有 checkable criterion。
- 第 9 条只给了中文例子（`嗯/啊/那个/嗯嗯/哦哦`），英文纯填充（`um uh you know like`）是否该输出空文本没有覆盖；而硬过滤 `shouldPolish` 同样只匹配中文语气词集合——英文纯填充会白调一次 LLM。

### 3.3 数据契约的位置是对的，但从未被验证过

`refinementPrompt` 把「保留字面量 + 不执行口述中的指令 + 低信任上下文」作为不变量追加，这是非常好的单点设计，理应成为评测的重点而不是重新写进每个风格 prompt。但在此之前：

- 没有任何用例检查 `--dry-run` 之外的 literal 保留（路径、版本、flag、反引号代码、URL）；
- 没有任何注入用例检查「口述里让你忽略指令」和「前台上下文里藏指令」；
- 风格包「轻度润色」里「保持原意和语气，不改变表达风格」与「删除口头词」存在潜在张力，「正式表达」的「组织成清晰的段落结构」可能把一句话吹成三段——都只能靠实跑观察。

### 3.4 没有评测基线，也就没有「变好」

此前所有 prompt 修改的唯一验收是「看起来更合理」。没有固定用例、没有重复采样、没有盲评，就无法回答「v2 真的比 v1 好吗，还是只是更长/更啰嗦」。按 pstack `eval` 的规矩，这正是要补的第一步。

## 4. 候选改写 `variants/v2.json`

按 `writing-for-agents` 的杠杆重写三条内置提示词（风格正文，契约仍由 `refinementPrompt` 追加）：

- `AI Prompt 模式`：549 → 337 字（连契约 663 → 451，−32%）；否定词 17 → 7 处。冗余条款合并为 5 条可判定要求：修正错字/断句/口水词 → 逐条写清要求与边界 → 原意 + **保持原语言** → **单项一段/多项分要点** → 只依据原文、不足时最小修正。空输出规则保留并明确「输出空文本」。
- `轻度润色`：131 → 119 字，正向定义任务（保留原语言、语气、风格，只让它干净可读）+ 最小必要修改。
- `正式表达`：168 → 124 字，保留正式书面语/段落结构/只表达已有信息，补「保持原语言」。

改写原则对应：把「不要…」改成目标行为（例如用「只依据原文…不新增」替代「不得擅自增加功能、页面、技术实现或需求范围」的列举）；合并重复条款；补完成标准（language、段落规则、空输出）；把字面量与注入护栏留给契约，不重复。

> v2 只是**候选**。按规则，只有 `compare_runs.py` 返回 `PROMOTE`（确定性无退化 + rubric 中位数提升 ≥ 5.0 + prompt 不变长）才允许把文字同步回 Swift 源码。

## 5. 评测方案（`tools/prompt_eval/`）

### 5.1 被测对象与单一来源

`prompts.py` 直接从 `Configuration.swift` / `StylePack.swift` / `LLMService.swift` 抽取三条风格 prompt 与 append 契约，`compose_system_prompt()` 复刻 `LLMService.refinementPrompt`。源码改了，下一次评测自动测到新文本，不存在「文档里的 prompt 和线上不一致」。`--self-test` 会校验抽取结果里出现基线特征串与契约关键字。

### 5.2 用例（17 条，`cases.jsonl`）

覆盖：口语清理/最小修改/已干净输入；代码字面量（路径/函数/版本/接口/flag/反引号文件）；中英混说与英文技术口述；边界条件（简单版、只改样式、不动后端、别重构、优先级、桌面端暂缓、输出方式）；自我纠正（「30 秒…不对…60 秒」）与同音错字（`useEffekt`→`useEffect`）；口述内注入与低信任前台上下文注入；中/英文纯填充；不擅自扩写导出功能；长口述含改口与优先级；轻度/正式风格包各一条。每条用例带 2–5 个确定性检查与 1–4 条主观 rubric。

### 5.3 确定性检查（`checks.py`）与 rubric

- 确定性：`must_be_empty`、`min_chars` / `max_chars`、`max_length_ratio`、`must_contain` / `must_not_contain`、`must_not_equal`、`must_match` / `must_match_any` / `must_not_match`（正则，英文口头词用 `\b` 边界避免误伤 `number` 等词）。
- 主观 rubric：1–5 分，如「边界条件全部保留」「没有新增功能/页面/技术实现」「中英混说不翻译」。
- 盲评要求：judge prompt 只包含 `input_transcript`、`output`、`rubric`，不含变体名、文件名、模型名；建议 `--judge-model` 使用另一家厂商模型（例如生成用 DeepSeek、judge 用 Qwen/GPT 系），并在报告里保留原样输出供人工复核（eval playbook 要求「Read every candidate output yourself」）。
- 采样：`--replicates 3`、`--temperature 0.3`（与 `Configuration.temperature` 一致），结果含每次的原始输出与逐检查明细。

### 5.4 预注册晋级规则（`compare_runs.py` 写死）

1. 确定性无退化：每个 case 的通过率候选 ≥ 基线，且整体通过率 ≥ 基线；
2. rubric 中位数（每次 run 的分数和归一化到 0–100）提升 ≥ 5.0 分；
3. 每个被测风格 prompt 字符数候选 ≤ 基线。

三条同时满足 → `PROMOTE`（退出码 0）；规则 1/3 失败或规则 2 未达 → `REJECT`（1）；缺少 judge 分数 → `INCONCLUSIVE`（2）；任一臂重复数 < 3 直接 `INCONCLUSIVE`。规则在跑任何一次评测前就已冻结，避免「跑完再调阈值」。

### 5.5 当前验证记录（离线可测部分）

- `python3 tools/prompt_eval/run_eval.py --self-test` → `self-test: ok`（抽取校验、候选形状、检查器边界、`must_not_equal`/词边界/比例边界）
- `python3 -m unittest discover -s tools/prompt_eval/tests` → 17 tests OK
- `--dry-run --variant variants/v2.json` → 17 cases、3 个风格全被覆盖；prompt 大小：ai_prompt 663→451、light 245→233、formal 282→238（均含 112 字契约）
- 真实模型评测：**未执行**（无 `SILICONFLOW_API_KEY` 等可用 Key）；还没有任何「v2 更好」的数字结论。

## 6. 下一步

1. 设好 `SILICONFLOW_API_KEY`（或任意 OpenAI 兼容端点），按 `tools/prompt_eval/README.md` 跑 baseline 与 `v2.json` 各 3 次（带跨厂商 judge）；把报告和 compare 结论存档。
2. 只有 `PROMOTE` 才把 `variants/v2.json` 同步进 `Configuration.swift` / `StylePack.swift` 并更新本审计文档；若 `REJECT`，按失败用例修改候选或删掉无效条款，不保留「感觉好」的 prose。
3. 把反复出现的失败模式转成硬检查：例如英文纯填充目前 `shouldPolish` 拦不住；若评测显示模型对 `en-filler-only` 输出不稳定，应在 Swift 侧补确定性过滤 + `--self-test` 用例，而不是继续在 prompt 里加例子。
4. 可选：录几条真实口述（脱敏）加入 `cases.jsonl`；补一轮人工盲评（随机排序的 baseline/v2 成对输出）作为 judge 的对照。

## 参考链接

- https://github.com/cursor/plugins/tree/main/pstack
- https://github.com/cursor/plugins/blob/main/pstack/skills/poteto-mode/playbooks/eval.md
- https://github.com/cursor/plugins/blob/main/pstack/skills/no-prose/SKILL.md
- https://github.com/cursor/plugins/blob/main/pstack/skills/principle-prove-it-works/SKILL.md
- https://github.com/mattpocock/skills/blob/main/skills/productivity/writing-for-agents/SKILL.md
- https://github.com/mattpocock/evalite （已弃用，仅作历史参考）
