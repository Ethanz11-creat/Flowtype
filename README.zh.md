<div align="center">

<img src="docs/assets/logo.png" width="112" alt="Flowtype logo" />

# Flowtype

**语音 → AI 编程提示词**

[English](README.md) | **简体中文**

[![macOS](https://img.shields.io/badge/macOS-15%2B%20%C2%B7%20Apple%20Silicon-000000?logo=apple&logoColor=white)](#环境要求)
[![Swift](https://img.shields.io/badge/Swift-6.2-F05138?logo=swift&logoColor=white)](#环境要求)
[![ASR](https://img.shields.io/badge/ASR-Qwen3--ASR%20MLX%20%2F%20WhisperKit-6C5CE7)](#模型选型)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

</div>

![Flowtype 概览](docs/assets/overview.png)

Flowtype 是一款为 AI 编程工作流打造的 macOS 菜单栏语音输入应用：**双击 `Command` 开口说想法 → 本地 Qwen3-ASR 高精度转写 → 可选 LLM 一键润色为结构化提示词 → 直接注入当前光标**，发给 Codex、Claude Code、Cursor 等 AI 编程助手。

它要解决的是「从脑中的想法到 AI 可用的高质量提示词」这段链路：语音比打字快，但原始转写太口语化；Flowtype 先做好听写，再一键润色，让开发者不离开键盘、不打断心流。

- 🎙️ **本地识别** —— Qwen3-ASR（约 300MB，4-bit）通过 MLX 在 Apple Silicon 上运行，音频不落盘、识别不联网
- ⚡ **一键双模式** —— 录音中单击：输出原始转写；双击：输出 LLM 润色后的结构化提示词
- 🧩 **ASR 模型中心** —— 内置推荐模型、从 Hugging Face 下载、导入本地模型、连接本机服务或云端 ASR 服务，主选 / 备选随时切换
- 📊 **不止是输入法** —— 口述统计与成就、年度热力图、历史记录搜索 / 导出、个人词典与润色风格包

## 演示

![Flowtype 演示](docs/assets/demo.gif)

> 12.5 秒演示动画（由应用真实胶囊窗渲染与合成画面制作，非真实录屏）。

更多界面：[历史记录](docs/assets/history.png) · [词典](docs/assets/dictionary.png) · [风格包](docs/assets/style.png) · [设置](docs/assets/settings.png)

## 当前架构（`flowtype-local` 分支）

`flowtype-local` 是当前的默认分支与活跃开发线，采用 **Qwen3-ASR + 模块化 Pipeline** 架构；`main` 仅保留为 v1.1 旧架构（云端 ASR 并行路由）的历史参照。

- **语音识别引擎**：直接使用 [`speech-swift`](https://github.com/soniqo/speech-swift)（基于 MLX 的 Qwen3-ASR，约 300MB 4-bit 量化）与 WhisperKit（Core ML）—— 无需 Python 服务
- **流水线架构**：基于阶段的模块化流水线（录音 → ASR → 后处理 → 润色 → 注入），通过 `SessionContext` 传递状态
- **无 Python 依赖**：不需要 `uv`、不需要 Whisper Python 服务、不需要 `setup_whisper.sh`
- **需要 macOS 15+**（Swift 6.2）

> **GitHub 上缺少的文件**：`mlx.metallib`（119MB Metal 着色器库）超出 GitHub 文件大小限制。详见下方 [换电脑继续开发](#换电脑继续开发)。

## 为什么用 Flowtype

- **语音比打字快** —— 以自然语速描述想法
- **口语表达更流畅** —— 比打字更连贯、更有表现力
- **原始转写不够用** —— 语音识别结果对 AI 编程工具来说太口语化
- **Flowtype 弥合鸿沟** —— 一键将语音转化为结构化、面向编程的指令文本

## 核心交互

| 操作 | 结果 |
|------|------|
| 双击触发键（空闲时） | 开始录音（屏幕底部出现悬浮胶囊窗口） |
| 单击触发键（录音中） | 结束录音；「停止后自动整理」开启时输出 LLM 润色后的结构化提示词，关闭时输出原始转写 |
| 交互模式设为 Toggle | 单击触发键开始 / 停止录音 |

> 默认触发键为 `Command`。`tapToStart` 模式：双击开始、单击停止；`toggle` 模式：单击开始 / 停止。是否在停止后调用 LLM 润色由 **设置 → 文本润色模型 →「停止后自动整理」** 控制（默认开启）。

## 使用场景

- 一边 review 代码，一边口述功能想法
- 将粗略的实现思路转化为可直接使用的编程提示词
- 快速为 AI 编程工具起草 UI、工作流和产品需求
- 大声讨论架构决策，然后直接粘贴整理后的结果

## 工作流程

1. **录音** —— 双击 `Command` 开始语音捕获（底部出现悬浮胶囊窗口）
2. **实时预览** —— Apple 本地语音识别实时显示转写文字
3. **转写** —— 停止录音后，音频发送至本地 Qwen3-ASR 模型进行高质量识别；模型不可用时自动回退至 AppleSpeech
4. **精炼** —— LLM 清理填充词、修正识别错误、结构化提示词（仅双击结束时）
5. **注入** —— 结果直接输入到当前活动文本框

## 功能

- **语音 → 结构化提示词** —— 本地 Qwen3-ASR 转写 + 可选的一键 LLM 润色，直接注入到当前光标处
- **ASR 模型中心** —— 推荐模型一键获取、从 Hugging Face 选择变体 / 版本下载并校验、导入本地模型目录、连接本机服务（MLX Audio / WhisperKit / whisper.cpp）或云端 ASR 服务；支持主选 / 备选切换与「试识别并设为主选」
- **统计概览页** —— 口述字数 / 速度 / 总口述时间、节省时间、个性化进度环、成就（活跃天数、当前/最长连续、多邻国式里程碑）、GitHub 式年度活动热力图、24 小时分布图、趣味文案
- **历史记录** —— 每次口述都存入本地 SQLite 数据库（基于 GRDB）；可浏览、搜索、导出为 JSON/CSV
- **隐私优先** —— 音频永不落盘；`storeTranscriptText` 开关可只存元数据；「清空历史」抹掉正文但保留统计，「重置统计」清空一切
- **多个润色模型** —— OpenAI 兼容；可新增/编辑服务商并内置「测试连接」；密钥本地存储
- **词典 & 风格包** —— 个人词汇表（含自动检测纠正）与可切换的润色提示词模板

## 架构

```
Sources/flowtype/
├── App/
│   ├── FlowTypeApp.swift              # 入口，菜单栏应用
│   └── StatusBarController.swift      # 菜单栏图标与菜单
├── Core/
│   ├── Configuration.swift            # 配置模型
│   ├── ConfigurationStore.swift       # UserDefaults 持久化（带防抖）
│   ├── PipelineOrchestrator.swift     # SessionController + SessionState 状态机
│   ├── Pipeline/                      # 模块化流水线阶段架构
│   │   ├── SessionContext.swift       # 在各阶段间传递的不可变上下文
│   │   ├── PipelineStage.swift        # 阶段协议
│   │   ├── PipelineRegistry.swift     # 阶段注册
│   │   ├── Observers/                 # 实时状态观察
│   │   └── Stages/                    # 各流水线阶段
│   │       ├── RecordingStage.swift   # 音频采集
│   │       ├── ASRStage.swift         # Qwen3-ASR / AppleSpeech 识别
│   │       ├── PostProcessStage.swift # 填充词过滤、术语纠正
│   │       ├── PolishStage.swift      # LLM 润色
│   │       └── InjectionStage.swift   # 键盘文本注入
│   ├── Database/                      # 本地 SQLite (GRDB) 数据层
│   │   ├── AppDatabase.swift          # 连接 + 表结构迁移
│   │   ├── Records.swift              # SessionRecord / DailyLegacyRecord
│   │   ├── StatsRepository.swift      # DB → 每日聚合，喂给统计引擎
│   │   └── JSONMigration.swift        # 一次性 JSON → SQLite 迁移
│   ├── StatsEngine.swift              # 纯指标 / 连续打卡 / 热力图计算
│   ├── StatsConfig.swift              # 阈值、里程碑、换算常量
│   ├── DailyStats.swift               # SQLite 支撑的每日统计 store
│   ├── DictationHistory.swift         # SQLite 支撑的会话历史 store
│   ├── StylePack.swift                # 润色提示词模板包
│   └── Dictionary.swift               # 用户词汇表 & 自动检测纠正
├── Services/
│   ├── AudioRecorder.swift            # macOS 音频采集（16kHz 单声道 Float32）
│   ├── AudioDevice.swift              # 输入设备枚举与选择
│   ├── KeyboardInjector.swift         # 剪贴板粘贴 / CGEvent 逐字注入
│   ├── LLMService.swift               # OpenAI 兼容 SSE 流式客户端
│   ├── WindowManager.swift            # CGEventTap 热键设置
│   └── Speech/
│       ├── SpeechRouter.swift         # 提供商路由（QwenASR → AppleSpeech 兜底）
│       ├── SpeechProvider.swift       # 协议定义
│       ├── QwenASRProvider.swift      # 本地 Qwen3-ASR MLX 模型（约 300MB 4-bit）
│       ├── QwenModelState.swift       # 模型加载状态管理
│       ├── AppleSpeechProvider.swift  # Apple 本地语音识别（预览 + 兜底）
│       └── ASRPostProcessor.swift     # 填充词过滤、重复检测、术语纠正
├── Settings/
│   ├── SettingsView.swift             # SwiftUI 设置面板
│   ├── SettingsWindowController.swift # 设置窗口宿主
│   ├── MainWindowView.swift           # 设置标签页容器
│   ├── OverviewPage.swift             # 统计仪表盘（组合 Overview/*）
│   ├── Overview/                      # Hero、成就/里程碑、热力图、24h、趣味文案
│   ├── HistoryPage.swift              # 会话历史：搜索、导出、清空/重置
│   ├── VocabPage.swift                # 个人词典管理
│   └── StylePage.swift                # 润色风格包（提示词模板）
├── Features/
│   └── Onboarding/
│       └── OnboardingPipeline.swift   # 首次启动引导
├── UI/
│   ├── CapsuleView.swift              # 录音胶囊窗口
│   ├── FloatingPanel.swift            # 面板窗口宿主
│   ├── AudioVisualizer.swift          # 录音波形（镜像频谱）
│   └── Theme/                         # 品牌色、Theme tokens、GlassCard、StatValue
├── Utilities/
│   ├── AppLogger.swift                # 文件诊断日志
│   ├── AudioFormatConverter.swift     # PCM 格式转换
│   ├── KeychainHelper.swift           # 传统钥匙串助手（历史迁移用）
│   ├── PermissionHelper.swift         # 辅助功能权限检测与引导
│   ├── SoundFeedback.swift            # 录音事件音频反馈
│   └── UnsafeCell.swift               # 线程安全值包装器
└── Resources/
    ├── tech_terms.json                # 技术术语纠正表
    ├── filler_words.json              # 填充词词典
    ├── AppIcon.icns                   # 应用图标
    └── status_bar_icon*.png           # 状态栏图标
```

## 模型选型

Flowtype 通过 [`speech-swift`](https://github.com/soniqo/speech-swift) 包使用 [Qwen3-ASR](https://huggingface.co/aufklarer/Qwen3-ASR-0.6B-MLX-4bit) —— 一个针对 Apple Silicon MLX 优化的 Qwen3 语音识别模型。

### 为什么选 Qwen3-ASR

- **体积小巧** — 约 300MB 4-bit 量化模型，远轻于 Whisper Large v3（约 1.6GB）
- **快速加载** — 直接通过 MLX 在 Swift 中加载，无 Python 服务开销
- **原生 MLX** — 通过 Metal 在 Apple Silicon GPU/神经网络引擎上运行
- **识别质量** — 在中英文代码混排和技术词汇上表现优秀

### 为什么选 MLX

[MLX](https://github.com/ml-explore/mlx) 是 Apple 专为 Apple Silicon 打造的机器学习框架：

- **统一内存** — 模型权重直接存于系统内存，无显存拷贝开销
- **原生 Metal 后端** — 计算着色器直接在 GPU / 神经网络引擎上运行
- **低延迟** — 无需网络往返，转写完全在本地完成
- **隐私** — 音频数据永不离开设备

## 环境要求

- macOS 15+
- Swift 6.2+
- Apple Silicon（M1 或更新机型）—— 本地 MLX 推理所需
- [SiliconFlow API Key](https://cloud.siliconflow.cn/account/ak) —— 仅用于 LLM 文本润色（语音识别已完全本地运行）

## 下载预构建包（非公证预览版）

[![Release](https://img.shields.io/badge/release-v1.0.0--preview-orange)](https://github.com/Ethanz11-creat/Flowtype/releases/tag/v1.0.0-preview)

- **[FlowType-1.0.0.dmg](https://github.com/Ethanz11-creat/Flowtype/releases/download/v1.0.0-preview/FlowType-1.0.0.dmg)** —— Apple Silicon、macOS 15+；由 `flowtype-local`（commit `9be0f69`）构建，MIT。
- 这是 **ad-hoc 签名的非公证预览包**，不是正式发行版（没有 Developer ID 签名与 Apple 公证）。首次打开会被 Gatekeeper 拦截：
  ```bash
  xattr -dr com.apple.quarantine /Applications/FlowType.app
  ```
  也可以右键 → 打开 → 打开。
- 首次启动需授予麦克风、语音识别、辅助功能权限；本地 Qwen3-ASR 模型可在「设置 → 本地语音识别 / 模型中心」下载（约 300MB；`mlx.metallib` 已打包在 App 内）。

## 快速开始

### 1. 构建

```bash
swift build
```

### 2. 提供 `mlx.metallib`（Qwen3-ASR GPU 推理必需）

SPM 无法编译 Metal 着色器。`mlx.metallib` 文件必须从 Python `mlx` 安装目录复制到二进制文件旁边：

```bash
# 安装 Python mlx（如尚未安装）
pip install mlx

# 查找并复制 metallib
python3 -c "import mlx, pathlib; print(pathlib.Path(mlx.__file__).parent / 'lib' / 'mlx.metallib')"
# 然后将上面打印的路径复制到：
cp <上面打印的路径> .build/debug/
```

常见位置：
- `~/.cache/uv/archive-v0/*/mlx/lib/mlx.metallib`（使用 `uv` 时）
- `~/.cache/pip/*/mlx/lib/mlx.metallib`（使用 `pip` 时）

> ⚠️ **没有 `mlx.metallib`，Qwen3-ASR 将在运行时崩溃。** 该文件因体积（119MB > GitHub 100MB 限制）被故意排除在版本控制外。

### 3. 运行

```bash
swift run FlowType
```

或构建 `.app` 应用包（如能找到 `mlx.metallib` 会自动复制）：

```bash
./scripts/build-app.sh
open build/Flowtype.app
```

## 配置说明

所有设置通过 **设置界面** 管理（点击菜单栏图标 → 设置，或按 `Cmd + ,`）：

| 分类 | 设置项 |
|------|--------|
| **本地语音识别** | 模型中心（主选 / 备选、获取与导入模型、本机 / 云端 ASR 服务）、模型加载状态、语言选择（自动 / 中文 / English） |
| **文本润色模型** | 服务商、Base URL、API Key、模型 ID、测试连接 |
| **录音** | 最长时长、音频反馈、麦克风设备 |
| **隐私** | `storeTranscriptText` —— 保存转写正文，或仅保存元数据 |
| **触发键** | Fn / Control / Option / Command / F13 / F14 / F15 / Caps Lock / Right Command |
| **概览** | 使用统计、连续打卡与里程碑、热力图、24 小时分布 |
| **历史记录** | 会话历史，支持 JSON/CSV 导出；清空正文 / 重置统计 |
| **词典** | 个人词汇表 & 自动检测纠正 |
| **风格** | 润色提示词模板包 |

设置会自动保存到 `UserDefaults`。如果存在 `.env` 文件，首次启动时会**自动迁移一次**，此后以 GUI 设置为准。

### 数据存储与隐私

- **口述数据**存于本地 SQLite 数据库（`~/Library/Application Support/FlowType/flowtype.sqlite`，基于 [GRDB](https://github.com/groue/GRDB.swift)）。旧的 JSON 文件会一次性迁移，并保留为 `*.json.bak`。
- **音频永不落盘** —— 唯一的临时 `.wav`（AppleSpeech）在成功 / 失败 / 取消所有路径上都会删除。
- **API 密钥**本地存储在配置中（未签名应用无法使用 data-protection 钥匙串），因此能跨启动保留。
- **口述字数**按**原始识别**文本计算，而非润色后结果。润色失败时，原始文本会保留在历史里、绝不丢失。

### 语音识别回退行为

| 场景 | 行为 |
|------|------|
| Qwen3-ASR 模型已加载 | Qwen3-ASR 提供最终转写结果 |
| Qwen3-ASR 未加载 / 崩溃 | AppleSpeech 提供最终转写结果 |
| 实时预览 | AppleSpeech 在录音过程中流式输出 |

## 提示词评测

内置润色提示词的迭代评测在 [`tools/prompt_eval/`](tools/prompt_eval/README.md)：从 Swift 源码抽取真实 prompt，用固定用例 + 确定性检查 + 盲评 rubric，按预注册规则决定候选改写是否晋级。调研与审计记录见 [docs/prompt-eval/2026-12-23-flowtype-prompt-audit.md](docs/prompt-eval/2026-12-23-flowtype-prompt-audit.md)。

```bash
python3 tools/prompt_eval/run_eval.py --self-test
python3 -m unittest discover -s tools/prompt_eval/tests
```

## 换电脑继续开发

在新 Mac 上克隆本仓库后，以下内容**未包含在 Git 中**，需要手动准备：

1. **克隆并构建**
   ```bash
   git clone -b flowtype-local https://github.com/Ethanz11-creat/Flowtype.git
   cd Flowtype
   swift build
   ```

2. **安装 Python `mlx`** 以获取 `mlx.metallib`：
   ```bash
   pip install mlx
   ```

3. **复制 `mlx.metallib`** 到 debug 二进制文件旁边：
   ```bash
   python3 -c "import mlx, pathlib; print(pathlib.Path(mlx.__file__).parent / 'lib' / 'mlx.metallib')"
   cp <上面的路径> .build/debug/
   ```

4. **运行**
   ```bash
   swift run FlowType
   ```

`.gitignore` 已排除：`build/`、`FlowType.app/`、`FlowType` 二进制文件、`*.dmg`、以及 `.build/`（SPM 构建目录）。Git 中仅追踪源代码和资源文件。

## 许可证

MIT
