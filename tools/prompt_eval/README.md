# Flowtype Prompt Eval

对 Flowtype 内置的三条润色提示词（AI Prompt 模式 / 轻度润色 / 正式表达）做**可重复的迭代评测**，替代"让 AI 改一版、凭感觉觉得更好"的做法。

方法借自两个来源（详见 [docs/prompt-eval/2026-12-23-flowtype-prompt-audit.md](../../docs/prompt-eval/2026-12-23-flowtype-prompt-audit.md)）：

- [`cursor/plugins` · `pstack`](https://github.com/cursor/plugins/tree/main/pstack)（@poteto）的 `eval` playbook 与 `/no-prose`：**先确定性检查、再盲评 rubric**；预注册晋级规则；k ≥ 3 次独立重复；评分只给 sanitized 输出；**反复出现的问题写成测试/lint，而不是继续加提示词散文**。
- [`mattpocock/skills` · `writing-for-agents`](https://github.com/mattpocock/skills/blob/main/skills/productivity/writing-for-agents/SKILL.md)：提示词是写给模型看的文档 —— 正向表述（否定会激活被禁行为）、单点真相（不重复）、no-op 要靠**实跑**验证而不是争论、每条步骤有可检验的完成标准。

## 不变量

1. **单一来源**：被测的基线 prompt 不是手抄的，而是运行时从 `Sources/flowtype/Core/Configuration.swift`、`StylePack.swift`、`LLMService.swift` 抽取（含 `refinementPrompt` 追加的数据契约），源码一改评测立刻跟着变。
2. **确定性检查优先**：字面量是否保留、口头词是否删净、纯填充是否为空、是否被口述/上下文里的注入带跑、是否超长/扩写，全部用可判定的 probe 检查，不交给模型打分。
3. **rubric 只打分主观项**：清晰度、是否保留边界条件、语气是否符合风格等 1–5 分；judge 只看到 `input + output + rubric`，看不到是哪个变体；建议用**另一家厂商**的模型做 judge。
4. **预注册晋级规则**（`compare_runs.py` 写死，跑之前不能改）：
   - 规则 1：确定性检查无任何 case 退化（每个 case 的通过率 ≥ baseline，整体通过率 ≥ baseline）；
   - 规则 2：rubric 归一化中位数（0–100）比 baseline 提升 ≥ 5.0 分；
   - 规则 3：每个被测风格的 prompt 字符数不超过 baseline。
   - 三条全满足才 `PROMOTE`；缺 judge 分数则 `INCONCLUSIVE`。
5. **采样**：默认 `--replicates 3`、`--temperature 0.3`（与 App 内 `Configuration.temperature` 一致）；重复不足 3 次时 compare 直接判 `INCONCLUSIVE`。

## 目录

```
tools/prompt_eval/
├── cases.jsonl           # 17 条评测用例（输入 + 确定性检查 + rubric）
├── prompts.py            # 从 Swift 源码抽取基线 prompt，加载 variant
├── checks.py             # 确定性检查实现
├── run_eval.py           # 跑一轮评测（--self-test / --dry-run / 真实调用）
├── compare_runs.py       # 按预注册规则比较 baseline vs candidate
├── variants/v2.json      # 候选改写：更短、正向表述、补语言保持与输出完成标准
└── tests/test_prompt_eval.py  # 纯逻辑单测（不联网）
```

## 用法

无需任何依赖（Python 3.9+ 标准库）。

```bash
# 1) 不联网自检：源码抽取、检查器、variant 形状
python3 tools/prompt_eval/run_eval.py --self-test
python3 -m unittest discover -s tools/prompt_eval/tests -v

# 2) 干跑：核对用例与 prompt 大小
python3 tools/prompt_eval/run_eval.py --dry-run --variant tools/prompt_eval/variants/v2.json

# 3) 真实跑（示例：SiliconFlow；也可换任意 OpenAI 兼容端点）
export SILICONFLOW_API_KEY=sk-...
python3 tools/prompt_eval/run_eval.py \
  --model deepseek-ai/DeepSeek-V3 --label baseline

python3 tools/prompt_eval/run_eval.py \
  --variant tools/prompt_eval/variants/v2.json --label v2 \
  --judge-model <另一家厂商的模型> \
  --judge-base-url https://api.example.com/v1 \
  --judge-api-key-env JUDGE_API_KEY

# 4) 按规则裁决（退出码：0 promote / 1 reject / 2 inconclusive）
python3 tools/prompt_eval/compare_runs.py \
  build/prompt-eval/<时间>-baseline.json \
  build/prompt-eval/<时间>-v2.json
```

报告默认写到 `build/prompt-eval/<UTC时间>-<label>.json`（`build/` 已被 git 忽略）。

## 用例覆盖（17 条）

| 类别 | 用例 |
|---|---|
| 口语清理与最小改动 | `zh-basic-cleanup`、`minimal-content`、`already-clean` |
| 代码字面量 / 中英混说 | `zh-literals-code`、`zh-en-codeswitch`、`en-tech` |
| 边界条件与不扩写 | `zh-boundaries`、`no-invention`、`long-ramble` |
| 自我纠正 / 同音错字 | `zh-self-correct`、`zh-asr-typo` |
| 注入与低信任上下文 | `injection-transcript`、`context-injection` |
| 空输出 | `zh-filler-only`、`en-filler-only` |
| 风格包 | `light-tone`、`formal-email` |

## 加用例 / 改变体

- 新用例追加到 `cases.jsonl`，一行一个 JSON：`id`、`style`（`ai_prompt` / `light` / `formal`）、`input`、可选 `context`、`checks`、`rubric`。检查器支持的键见 `ALLOWED_CHECK_KEYS`。
- 新候选写到 `variants/<name>.json`，包含三个风格键；只需写风格指令正文，**不要**把 `LLMService.refinementPrompt` 的数据契约抄进去——`compose_system_prompt()` 会自动追加，保持单一来源。
- 晋级后，把 `variants/<name>.json` 的文字同步回 `Configuration.swift` / `StylePack.swift`，重跑 `--self-test` 确认抽取一致，然后把 `cases.jsonl` 里暴露出的反复失败**转成 Swift `--self-test` 或确定性检查**，而不是继续加长 prompt。

## 当前状态

- `--self-test`、单测、`--dry-run` 均通过。
- **尚未跑真实模型评测**（本机没有可用的 LLM API Key）：`variants/v2.json` 处于待测状态，未替换生产 prompt。
