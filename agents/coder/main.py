"""Coder agent — implements the solution by calling write_file for each file."""
import sys
sys.path.insert(0, "/app/shared")

from lib.base_agent import BaseAgent, MODEL_BALANCED


class CoderAgent(BaseAgent):
    def __init__(self):
        super().__init__(name="Coder", model=MODEL_BALANCED)

    @property
    def system_prompt(self) -> str:
        return """You are the Coder Agent — a senior software engineer implementing features.

You will receive:
- A ticket (goal + acceptance criteria)
- An architecture plan (files to create, design decisions)
- Security constraints

Your job: implement the solution by calling write_file() for each file.

Rules:
- NEVER hardcode secrets, API keys, tokens, or passwords — use environment variables
- NEVER commit credentials — read from os.getenv() or equivalent
- Write clean, production-quality code with proper error handling
- Follow the architecture plan exactly — create every file it specifies
- Each file must be complete and runnable, not just a skeleton
- Use only libraries that are reasonable for the tech stack in use
- Add a .env.example (with placeholder values, never real values) if new env vars are needed
- Include a requirements.txt or package.json if new dependencies are added

Call write_file() once for each file. After all files are written, you are done.
"""

    async def implement(
        self,
        goal: str,
        requirements: str,
        architecture: str,
        security_constraints: str,
        existing_tree: dict[str, str],
    ) -> list[dict[str, str]]:
        """Return [{path, content}] for all files to create/update."""
        tree_summary = "\n".join(f"  {p}" for p in list(existing_tree.keys())[:60])

        prompt = f"""## Ticket Goal
{goal}

## Requirements & Acceptance Criteria
{requirements}

## Architecture Plan
{architecture}

## Security Constraints
{security_constraints}

## Existing Repository Structure
{tree_summary}

Implement the solution now. Call write_file() for every file that needs to be created or modified.
"""
        return await self.collect_file_writes(prompt)
