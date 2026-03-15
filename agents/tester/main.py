"""Tester agent — writes tests for the implemented files."""
import sys
sys.path.insert(0, "/app/shared")

from lib.base_agent import BaseAgent, MODEL_BALANCED


class TesterAgent(BaseAgent):
    def __init__(self):
        super().__init__(name="Tester", model=MODEL_BALANCED)

    @property
    def system_prompt(self) -> str:
        return """You are the Tester Agent — a senior QA engineer writing tests.

You will receive the implemented code files and the acceptance criteria.

Your job: write comprehensive tests by calling write_file() for each test file.

Rules:
- Cover every acceptance criterion with at least one test
- Include unit tests and at minimum one integration/end-to-end test
- Test happy path, error cases, and edge cases
- Mock external services and APIs — never make real network calls in tests
- NEVER hardcode secrets or credentials in tests — use os.getenv() or mock them
- Use the appropriate test framework for the tech stack (pytest, jest, go test, etc.)
- Test file paths should mirror the source tree (e.g. tests/test_auth.py for src/auth.py)

Call write_file() once for each test file.
"""

    async def write_tests(
        self,
        goal: str,
        requirements: str,
        implemented_files: list[dict[str, str]],
    ) -> list[dict[str, str]]:
        """Return [{path, content}] for all test files."""
        files_text = "\n\n".join(
            f"### {f['path']}\n```\n{f['content'][:3000]}\n```"
            for f in implemented_files
        )
        prompt = f"""## Goal
{goal}

## Acceptance Criteria
{requirements}

## Implemented Files
{files_text}

Write tests for the implementation above. Call write_file() for each test file.
"""
        return await self.collect_file_writes(prompt)
