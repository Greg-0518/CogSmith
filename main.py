#!/usr/bin/env python3
"""
code-agent — AI 代码助手 Demo
==============================

三种 Agent 编排模式：

  react-prompt   Prompt 驱动的 ReAct（模仿 OpenClaw）
                 LLM 自己判断何时继续/停止，不做硬编码循环

  react-loop     硬编码循环 ReAct（模仿 Claude Code）
                 while True 循环 + 显式 stop_reason 检查 + max_iterations

  plan-execute   Plan + Execute 两阶段
                 Planner 制定计划 → Executor 逐步执行 → 合成报告

用法:
  python main.py --mode react-prompt          # 交互式 REPL
  python main.py --mode react-prompt -m "你的任务"   # 单次执行
"""

import argparse
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv(Path(__file__).parent / ".env")
load_dotenv()  # also try cwd


def get_config():
    """从环境变量读取配置。"""
    return {
        "api_key": os.getenv("OPENAI_API_KEY"),
        "base_url": os.getenv("OPENAI_BASE_URL"),
        "model": os.getenv("MODEL_NAME", "gpt-4o"),
        "workspace": os.path.abspath(os.getenv("WORKSPACE_DIR", str(Path(__file__).parent / "workspace"))),
    }


def main():
    parser = argparse.ArgumentParser(
        description="code-agent — AI 代码助手 Demo (ReAct / Plan+Execute)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py --mode react-prompt
  python main.py --mode react-loop -m "在 workspace 里写一个 hello.py"
  python main.py --mode plan-execute -m "分析项目结构并创建一个 README"

环境变量 (可选 .env 文件):
  OPENAI_API_KEY     API 密钥
  OPENAI_BASE_URL    API 地址（支持 deepseek / qwen 等兼容接口）
  MODEL_NAME         模型名（默认 gpt-4o）
  WORKSPACE_DIR      Agent 工作目录（默认 ./workspace）
""",
    )
    parser.add_argument(
        "--mode", "-M",
        choices=["react-prompt", "react-loop", "plan-execute"],
        default="react-loop",
        help="Agent 编排模式 (default: react-loop)",
    )
    parser.add_argument(
        "--message", "-m",
        type=str,
        help="单次任务消息（不指定则进入交互式 REPL）",
    )
    parser.add_argument(
        "--max-iterations", "-n",
        type=int,
        default=15,
        help="react-loop 最大工具调用轮数 (default: 15)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        default=True,
        help="打印详细执行过程 (default: True)",
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="安静模式",
    )

    args = parser.parse_args()
    if args.quiet:
        args.verbose = False

    config = get_config()
    if not config["api_key"]:
        print("❌ 未设置 OPENAI_API_KEY。请在 .env 文件或环境变量中配置。")
        sys.exit(1)

    # 确保 workspace 存在
    os.makedirs(config["workspace"], exist_ok=True)

    print(f"🤖 code-agent | mode={args.mode} | model={config['model']}")
    print(f"📂 workspace: {config['workspace']}")
    print()

    # ── react-prompt 模式：构建一次 agent，复用 checkpointer ──
    if args.mode == "react-prompt":
        from agent import build_prompt_driven_agent, run_prompt_agent

        agent, memory = build_prompt_driven_agent(
            workspace=config["workspace"],
            model_name=config["model"],
            api_key=config["api_key"],
            base_url=config["base_url"],
        )

        if args.message:
            print(f"📝 任务: {args.message}\n")
            run_prompt_agent(agent, memory, args.message)
        else:
            _repl_prompt(agent, memory)

    # ── react-loop 模式 ──
    elif args.mode == "react-loop":
        from agent import run_hardcoded_loop_agent

        if args.message:
            print(f"📝 任务: {args.message}\n")
            result = run_hardcoded_loop_agent(
                user_message=args.message,
                workspace=config["workspace"],
                max_iterations=args.max_iterations,
                model_name=config["model"],
                api_key=config["api_key"],
                base_url=config["base_url"],
                verbose=args.verbose,
            )
            if not args.verbose:
                print(f"\n{'='*40}\n📝 最终回复:\n{result}")
        else:
            _repl_loop(config, args)

    # ── plan-execute 模式 ──
    elif args.mode == "plan-execute":
        from agent import run_plan_execute_agent

        if args.message:
            print(f"📝 任务: {args.message}\n")
            run_plan_execute_agent(
                user_message=args.message,
                workspace=config["workspace"],
                model_name=config["model"],
                api_key=config["api_key"],
                base_url=config["base_url"],
                verbose=args.verbose,
            )
        else:
            _repl_plan(config, args)


def _repl_prompt(agent, memory):
    """react-prompt 交互式 REPL。"""
    thread_id = "repl-session"
    print("💬 交互模式 (输入 /quit 退出, /reset 重置对话)\n")
    while True:
        try:
            msg = input("👤 You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            break

        if not msg:
            continue
        if msg == "/quit":
            print("👋 Goodbye!")
            break
        if msg == "/reset":
            thread_id = f"repl-session-{os.urandom(3).hex()}"
            print("🔄 对话已重置\n")
            continue

        print("🤖 Agent: ", end="", flush=True)
        from agent import run_prompt_agent as rpa
        rpa(agent, memory, msg, thread_id=thread_id)
        print()


def _repl_loop(config, args):
    """react-loop 交互式 REPL。"""
    from agent import run_hardcoded_loop_agent
    print("💬 交互模式 (输入 /quit 退出)\n")
    while True:
        try:
            msg = input("👤 You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            break
        if not msg:
            continue
        if msg == "/quit":
            print("👋 Goodbye!")
            break

        print(f"\n{'='*40}")
        result = run_hardcoded_loop_agent(
            user_message=msg,
            workspace=config["workspace"],
            max_iterations=args.max_iterations,
            model_name=config["model"],
            api_key=config["api_key"],
            base_url=config["base_url"],
            verbose=args.verbose,
        )
        if not args.verbose:
            print(f"\n🤖 Agent:\n{result}")
        print()


def _repl_plan(config, args):
    """plan-execute 交互式 REPL。"""
    from agent import run_plan_execute_agent
    print("💬 交互模式 (输入 /quit 退出)\n")
    while True:
        try:
            msg = input("👤 You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            break
        if not msg:
            continue
        if msg == "/quit":
            print("👋 Goodbye!")
            break

        run_plan_execute_agent(
            user_message=msg,
            workspace=config["workspace"],
            model_name=config["model"],
            api_key=config["api_key"],
            base_url=config["base_url"],
            verbose=args.verbose,
        )
        print()


if __name__ == "__main__":
    main()
