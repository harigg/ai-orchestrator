"""Base agent class — LiteLLM + Gemini via GOOGLE_API_KEY."""
import asyncio
import json
import logging
from abc import ABC, abstractmethod
from typing import Any

import litellm

logger = logging.getLogger(__name__)

MODEL_FAST = "gemini/gemini-2.0-flash"
MODEL_BALANCED = "gemini/gemini-1.5-pro"
MODEL_DEFAULT = MODEL_FAST

# Tool definition every implementation agent uses to emit files
WRITE_FILE_TOOL = {
    "type": "function",
    "function": {
        "name": "write_file",
        "description": "Emit a file that should be created in the repository.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path from repo root, e.g. src/auth/login.py",
                },
                "content": {
                    "type": "string",
                    "description": "Full file content. Never include secrets or hardcoded credentials.",
                },
            },
            "required": ["path", "content"],
        },
    },
}


class BaseAgent(ABC):

    def __init__(self, name: str, model: str = MODEL_DEFAULT):
        self.name = name
        self.model = model

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        pass

    def _base_messages(self, user_message: str) -> list[dict]:
        return [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_message},
        ]

    async def think(self, user_message: str, max_tokens: int = 4096) -> str:
        """Simple single-turn call — returns text response."""
        logger.info(f"[{self.name}] thinking...")
        response = await asyncio.to_thread(
            litellm.completion,
            model=self.model,
            max_tokens=max_tokens,
            messages=self._base_messages(user_message),
        )
        result = response.choices[0].message.content or ""
        logger.info(f"[{self.name}] done ({response.usage.completion_tokens} tokens)")
        return result

    async def think_with_tools(
        self,
        user_message: str,
        tools: list[dict],
        tool_handler: Any,
        max_tokens: int = 4096,
        max_rounds: int = 10,
    ) -> str:
        """Agentic tool-use loop until finish_reason=stop."""
        messages = self._base_messages(user_message)
        for round_num in range(max_rounds):
            response = await asyncio.to_thread(
                litellm.completion,
                model=self.model,
                max_tokens=max_tokens,
                messages=messages,
                tools=tools,
                tool_choice="auto",
            )
            choice = response.choices[0]
            finish = choice.finish_reason

            if finish == "stop":
                return choice.message.content or ""

            if finish == "tool_calls":
                messages.append(choice.message.model_dump(exclude_none=True))
                tool_calls = choice.message.tool_calls or []
                results = await asyncio.gather(
                    *[tool_handler(tc.function.name, json.loads(tc.function.arguments or "{}"))
                      for tc in tool_calls],
                    return_exceptions=True,
                )
                for tc, result in zip(tool_calls, results):
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": str(result) if not isinstance(result, Exception)
                                   else f"Tool error: {result}",
                    })
            else:
                return choice.message.content or ""

        logger.warning(f"[{self.name}] hit max_rounds={max_rounds}")
        return ""

    async def collect_file_writes(
        self, user_message: str, max_tokens: int = 8192, max_rounds: int = 20
    ) -> list[dict[str, str]]:
        """
        Run the agent with the write_file tool. Collects all write_file calls
        and returns [{path, content}, ...]. Used by coder, tester, docs agents.
        """
        collected: list[dict[str, str]] = []

        async def handle_write_file(name: str, args: dict) -> str:
            if name == "write_file":
                path = args.get("path", "").strip()
                content = args.get("content", "")
                if path:
                    collected.append({"path": path, "content": content})
                    return f"File queued: {path}"
            return "Unknown tool"

        await self.think_with_tools(
            user_message=user_message,
            tools=[WRITE_FILE_TOOL],
            tool_handler=handle_write_file,
            max_tokens=max_tokens,
            max_rounds=max_rounds,
        )
        logger.info(f"[{self.name}] collected {len(collected)} file(s)")
        return collected
