"""Agent 编排 — 三种模式。

- react_prompt: Prompt 驱动的 ReAct（模仿 OpenClaw 的 Execution Bias）
- react_loop:   硬编码循环的 ReAct（模仿 Claude Code 的 while loop）
- plan_execute:  Plan + Execute 两阶段编排
"""

from .react_prompt import build_prompt_driven_agent, run_prompt_agent
from .react_loop import run_hardcoded_loop_agent
from .plan_execute import run_plan_execute_agent

__all__ = [
    "build_prompt_driven_agent",
    "run_prompt_agent",
    "run_hardcoded_loop_agent",
    "run_plan_execute_agent",
]
