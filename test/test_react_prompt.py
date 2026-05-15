#!/usr/bin/env python3
"""测试 react-prompt 模式（Prompt驱动，模仿 OpenClaw）"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from dotenv import load_dotenv; load_dotenv()

from agent import build_prompt_driven_agent, run_prompt_agent

ws = os.path.abspath(os.path.join(os.path.dirname(__file__), "workspace"))

agent, memory = build_prompt_driven_agent(
    workspace=ws,
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL"),
    model_name=os.getenv("MODEL_NAME"),
)

run_prompt_agent(
    agent, memory,
    "用HTML实现一个待办事件页面，包含：添加新任务、标记完成、删除任务、显示任务数量。"
    "要求界面美观，可以直接在浏览器打开。把代码写到 prompt/todo.html",
)
