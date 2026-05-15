#!/usr/bin/env python3
"""测试 react-loop 模式（硬编码循环，模仿 Claude Code）"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from dotenv import load_dotenv; load_dotenv()

from agent import run_hardcoded_loop_agent

ws = os.path.abspath(os.path.join(os.path.dirname(__file__), "workspace"))

result = run_hardcoded_loop_agent(
    "用HTML实现一个待办事件页面，包含：添加新任务、标记完成、删除任务、显示任务数量。"
    "要求界面美观，可以直接在浏览器打开。把代码写到 workspace/todo.html",
    workspace=ws,
    max_iterations=10,
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL"),
    model_name=os.getenv("MODEL_NAME"),
    verbose=True,
)

print(f"\n{'='*50}")
print(f"最终结果:\n{result}")
