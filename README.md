# CogSmith

两种 ReAct，One Codebase。Prompt 驱动 vs 硬编码循环 — 基于 LangGraph 探究 LLM 编排的两种范式。

## 项目结构

```text
CogSmith/
├── main.py                  # CLI 入口（交互式 REPL）
├── .env                     # API 配置
├── test/
│   ├── test_react_loop.py   # 测试：硬编码循环 ReAct → 生成待办事项 HTML
│   └── test_react_prompt.py # 测试：Prompt 驱动 ReAct → 生成待办事项 HTML
├── workspace/               # Agent 工作目录（文件操作范围）
├── agent/
│   ├── prompts.py           # System Prompt 模板（受 OpenClaw 启发）
│   ├── react_prompt.py      # Prompt 驱动的 ReAct（模仿 OpenClaw）
│   ├── react_loop.py        # 硬编码循环的 ReAct（模仿 Claude Code）
│   └── plan_execute.py      # Plan + Execute 两阶段编排
└── tools/
    ├── file_tools.py        # read_file / write_file / edit_file / list_files
    ├── search_tools.py      # grep_search / find_files
    └── exec_tools.py        # exec_shell
```

## 环境配置

1. 复制 `.env.example` 为 `.env`（已配置则跳过）

2. 在 `.env` 中填写：

```ini
OPENAI_API_KEY=sk-你的密钥
OPENAI_BASE_URL=https://api.deepseek.com    # DeepSeek；用 OpenAI 则删掉这行
MODEL_NAME=deepseek-chat                    # 或 gpt-4o / deepseek-v4-flash
WORKSPACE_DIR=./workspace
```

3. 确保使用已有虚拟环境：

```bash
python --version
```

## 三种模式

| 模式 | 特点 | 灵感来源 |
|------|------|----------|
| **react-loop** | 代码写死 while 循环，显式检查停止条件，max_iterations 硬上限 | Claude Code |
| **react-prompt** | System Prompt 中的 Execution Bias 引导 LLM 自己判断何时继续 | OpenClaw |
| **plan-execute** | Planner 制定计划 → Executor 逐步执行 → 合成报告 | OpenClaw sub-agent |

### 两种 ReAct 的核心区别

```
react-prompt（Prompt 驱动）            react-loop（硬编码循环）
─────────────────────────────       ──────────────────────────
LLM 自己是编排引擎                    代码是编排引擎
Prompt 说 "继续直到完成"               while iteration < 15:
LLM 自己判断停止时机                     if not tool_calls: break
灵活但不可预测                         可控但不够灵活
依赖模型指令遵循能力                    依赖代码逻辑正确性
```

## 运行测试

### 测试 1：硬编码循环 ReAct（react-loop）

用 HTML 实现待办事项页面：

```bash
cd CogSmith
python test/test_react_loop.py
```

观察要点：
- 每轮打印 `🔄 Round N` + 调用的工具
- Agent 自己思考 → 调工具 → 观察结果 → 再思考 → ... → 完成
- 最多 10 轮，达到上限强制退出

### 测试 2：Prompt 驱动 ReAct（react-prompt）

同样任务，不同编排方式：

```bash
cd CogSmith
python test/test_react_prompt.py
```

观察要点：
- LangGraph 内部管理循环，外部看不到显式的 round 计数
- 停止条件完全由 prompt 引导，代码不做干预

### 测试 3：Plan + Execute

```bash
cd CogSmith
python main.py --mode plan-execute -m "用HTML实现一个待办事件页面，写到 workspace/todo2.html"
```

观察要点：
- 阶段 1：Planner 输出 JSON 计划
- 阶段 2：Executor 逐步执行

### 交互式 REPL

```bash
cd CogSmith
python main.py --mode react-loop
```

输入 `/quit` 退出，输入任务消息发给 Agent。

## 工具清单

| 工具 | 功能 |
|------|------|
| `read_file` | 读取文件（支持 offset/limit） |
| `write_file` | 创建或覆写文件 |
| `edit_file` | 精确替换文本（old_string 须唯一） |
| `list_files` | 列出目录内容 |
| `grep_search` | 正则搜索文件内容 |
| `find_files` | glob 模式查找文件 |
| `exec_shell` | 运行 shell 命令 |

## 验证结果

```bash
# 在浏览器中打开生成的待办事项页面
start workspace/todo.html          # Windows
open workspace/todo.html           # macOS
xdg-open workspace/todo.html       # Linux
```
