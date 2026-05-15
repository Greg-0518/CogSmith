"""
ReAct 模式二：硬编码循环（模仿 Claude Code）
=============================================

核心思路：代码写死 while 循环，显式检查 stop_reason，限制最大轮数。
LLM 只是推理+工具选择引擎，流程由代码控制。

对比：Claude Code 的 agent loop 中，
while True:
    response = llm.invoke(messages)
    if response.stop_reason == "end_turn": break
    execute_tools(response.tool_calls)
    messages.append(tool_results)
"""

import json
import os
from typing import Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage, SystemMessage

from .prompts import HARDCODED_REACT_SYSTEM
from tools.file_tools import read_file, write_file, edit_file, list_files
from tools.search_tools import grep_search, find_files
from tools.exec_tools import exec_shell


# ── 工具执行器（不依赖 langchain tool 装饰器） ──
TOOL_MAP = {
    "read_file": read_file,
    "write_file": write_file,
    "edit_file": edit_file,
    "list_files": list_files,
    "grep_search": grep_search,
    "find_files": find_files,
    "exec_shell": exec_shell,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读取文件内容",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "文件路径（相对于workspace或绝对在workspace内）"},
                    "offset": {"type": "integer", "description": "起始行号（可选，1-indexed）"},
                    "limit": {"type": "integer", "description": "最大行数（可选）"},
                },
                "required": ["filepath"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "创建或覆写文件",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "文件路径"},
                    "content": {"type": "string", "description": "文件内容"},
                },
                "required": ["filepath", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "精确替换文件中的文本。old_string必须在文件中唯一出现一次",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {"type": "string", "description": "文件路径"},
                    "old_string": {"type": "string", "description": "要替换的原文本（必须唯一匹配）"},
                    "new_string": {"type": "string", "description": "替换后的新文本"},
                },
                "required": ["filepath", "old_string", "new_string"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "列出目录内容",
            "parameters": {
                "type": "object",
                "properties": {
                    "directory": {"type": "string", "description": "目录路径（默认'.'）"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "grep_search",
            "description": "在文件中搜索正则表达式",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "正则表达式"},
                    "path": {"type": "string", "description": "搜索目录（默认'.'）"},
                    "glob": {"type": "string", "description": "文件名过滤（如 *.py）"},
                    "ignore_case": {"type": "boolean", "description": "忽略大小写"},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_files",
            "description": "按glob模式查找文件",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "glob模式（如 *.py）"},
                    "path": {"type": "string", "description": "搜索目录（默认'.'）"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "exec_shell",
            "description": "运行shell命令",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "要执行的命令"},
                    "cwd": {"type": "string", "description": "工作目录（可选，默认workspace）"},
                    "timeout_sec": {"type": "integer", "description": "超时秒数（默认60）"},
                },
                "required": ["command"],
            },
        },
    },
]


def execute_tool_call(tool_name: str, tool_args: dict, workspace: str) -> str:
    """执行单个工具调用。"""
    func = TOOL_MAP.get(tool_name)
    if func is None:
        return f"Error: unknown tool '{tool_name}'"

    # 注入 workspace
    tool_args = dict(tool_args)
    tool_args["workspace"] = workspace
    # 移除 None 值的可选参数
    tool_args = {k: v for k, v in tool_args.items() if v is not None}

    try:
        return func(**tool_args)
    except Exception as e:
        return f"Error executing {tool_name}: {e}"


def run_hardcoded_loop_agent(
    user_message: str,
    workspace: str,
    max_iterations: int = 15,
    model_name: str = "gpt-4o",
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    verbose: bool = True,
) -> str:
    """
    硬编码 ReAct 循环 — 模仿 Claude Code 的 agent loop。

    关键区别：
    - 代码显式控制 while 循环
    - 检查 stop_reason 决定是否退出
    - max_iterations 硬上限防止无限循环
    - LLM 不负责编排，只负责推理+选择工具
    """

    llm_kwargs: dict = {"model": model_name, "temperature": 0}
    if api_key:
        llm_kwargs["api_key"] = api_key
    if base_url:
        llm_kwargs["base_url"] = base_url
    # DeepSeek V4 等模型默认开启 thinking，需传回 reasoning_content
    # 简单方案：禁用 thinking 避免多轮对话的 reasoning 传递问题
    if "deepseek" in model_name.lower():
        llm_kwargs["extra_body"] = {"thinking": {"type": "disabled"}}
    llm = ChatOpenAI(**llm_kwargs)

    # ── 构建消息列表 ──
    messages = [
        SystemMessage(content=HARDCODED_REACT_SYSTEM),
        HumanMessage(content=user_message),
    ]

    iteration = 0
    final_answer = ""

    while iteration < max_iterations:
        iteration += 1
        if verbose:
            print(f"\n{'='*40}\n🔄 Round {iteration}/{max_iterations}\n{'='*40}")

        # ── 调用 LLM ──
        response = llm.invoke(messages, tools=TOOL_SCHEMAS)
        messages.append(response)

        # ── 检查是否有 tool_calls ──
        tool_calls = getattr(response, "tool_calls", None) or []

        if not tool_calls:
            # 没有工具调用 → LLM 认为任务完成
            final_answer = str(response.content) if response.content else ""
            if verbose:
                print(f"\n✅ Agent 完成（无工具调用）")
                print(f"📝 最终回复: {final_answer[:500]}")
            break

        # ── 处理 DONE 标记（兼容旧格式） ──
        content = str(response.content) if response.content else ""
        if "[DONE:" in content:
            final_answer = content.split("[DONE:")[-1].rstrip("]").strip()
            if verbose:
                print(f"\n✅ Agent 完成（DONE 标记）")
                print(f"📝 最终回复: {final_answer[:500]}")
            break

        # ── 执行所有工具调用 ──
        for tc in tool_calls:
            tool_name = tc.get("name", "")
            raw_args = tc.get("args", {})
            tool_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)

            if verbose:
                print(f"\n🔧 调用工具: {tool_name}({json.dumps(tool_args, ensure_ascii=False)[:200]})")

            result = execute_tool_call(tool_name, tool_args, workspace)

            if verbose:
                print(f"📋 结果:\n{result[:500]}")

            messages.append(ToolMessage(
                content=result,
                tool_call_id=tc.get("id", f"call_{iteration}"),
            ))

    else:
        # while-else: 达到 max_iterations
        if verbose:
            print(f"\n⚠️ 达到最大迭代次数 ({max_iterations})，强制退出")

    if not final_answer:
        # 强制要求 LLM 总结
        messages.append(HumanMessage(
            content="已达到最大工具调用轮数。请基于已完成的工作给出最终回复。"
        ))
        final_resp = llm.invoke(messages)
        final_answer = str(final_resp.content) if final_resp.content else "（Agent 未产生最终回复）"

    return final_answer
