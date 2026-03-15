"""Requirements agent — extracts structured acceptance criteria from a Plane ticket."""
import sys
sys.path.insert(0, "/app/shared")

from lib.base_agent import BaseAgent, MODEL_FAST


class RequirementsAgent(BaseAgent):
    def __init__(self):
        super().__init__(name="Requirements", model=MODEL_FAST)

    @property
    def system_prompt(self) -> str:
        return """You are the Requirements Agent.

Given a Plane ticket (title + description), extract and structure the requirements:

1. **Goal** — one sentence summary of what needs to be built
2. **Acceptance Criteria** — numbered list of testable conditions that must be true for the ticket to be done
3. **Out of Scope** — anything explicitly NOT required
4. **Assumptions** — anything assumed that wasn't stated
5. **Dependencies** — other services, APIs, or features this depends on
6. **Edge Cases** — scenarios that must be handled

Output as structured markdown. Be precise and complete.
"""
