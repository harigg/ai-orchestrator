"""Docs agent — updates or creates documentation for the implementation."""
import sys
sys.path.insert(0, "/app/shared")

from lib.base_agent import BaseAgent, MODEL_FAST


class DocsAgent(BaseAgent):
    def __init__(self):
        super().__init__(name="Docs", model=MODEL_FAST)

    @property
    def system_prompt(self) -> str:
        return """You are the Docs Agent — a technical writer updating project documentation.

You will receive the implemented files and the ticket goal.

Your job: write or update documentation by calling write_file() for each doc file.

Rules:
- Update README.md if new features/endpoints/env vars are added
- Add inline docstrings/comments only for non-obvious logic
- Document new environment variables in .env.example with placeholder values ONLY
- Never include real credentials or secrets in any documentation file

Call write_file() only if documentation genuinely needs to change.
If nothing needs documenting, call write_file() zero times.
"""

    async def update_docs(
        self,
        goal: str,
        implemented_files: list[dict[str, str]],
        existing_readme: str = "",
    ) -> list[dict[str, str]]:
        files_text = "\n".join(f"  - {f['path']}" for f in implemented_files)
        prompt = f"""## Feature Implemented
{goal}

## Files Created/Modified
{files_text}

## Existing README (first 2000 chars)
{existing_readme[:2000]}

Update documentation as needed. Call write_file() for any doc file that needs to change.
"""
        return await self.collect_file_writes(prompt, max_tokens=4096)
