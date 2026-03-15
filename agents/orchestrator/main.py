"""
Orchestrator agent — coordinates the full ticket implementation pipeline.

Flow:
  1. Fetch full ticket from Plane API
  2. Extract repo URL from ticket description
  3. Notify: "Starting implementation"
  4. Parallel analysis: Requirements + Architect + Security
  5. Clone repo, create feature branch
  6. Sequential implementation: Coder -> Tester -> Docs
  7. Commit all files, push branch
  8. Open GitHub PR
  9. Update Plane ticket: state=In Review, comment with PR link
  10. Notify: PR created with link
"""
import asyncio
import logging
import re
import sys

sys.path.insert(0, "/app/shared")

from lib.base_agent import BaseAgent, MODEL_BALANCED
from lib.github_client import GitHubClient
from lib.git_client import GitClient
from lib.notifier import notify_all
from lib.plane_client import PlaneClient, extract_repo_url, extract_description_text

logger = logging.getLogger(__name__)


def _branch_name(ticket_id: str, title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower())[:40].strip("-")
    return f"feature/{ticket_id}-{slug}"


def _parse_owner_repo(repo_url: str) -> tuple[str, str]:
    match = re.search(r"github\.com/([^/]+)/([^/]+?)(?:\.git)?$", repo_url)
    if not match:
        raise ValueError(f"Cannot parse owner/repo from: {repo_url}")
    return match.group(1), match.group(2)


class ImplementationOrchestrator(BaseAgent):
    def __init__(self):
        super().__init__(name="Orchestrator", model=MODEL_BALANCED)
        self.plane = PlaneClient()
        self.github = GitHubClient()

    @property
    def system_prompt(self) -> str:
        return "You are the AI Orchestrator coordinating a multi-agent implementation pipeline."

    async def handle_ticket(self, project_id: str, issue_id: str) -> None:
        logger.info(f"Handling ticket {project_id}/{issue_id}")

        # 1. Fetch ticket
        issue = await self.plane.get_issue(project_id, issue_id)
        title = issue.get("name", "Untitled")
        desc_html = issue.get("description_html", "") or ""
        description = extract_description_text(desc_html)
        sequence_id = issue.get("sequence_id", issue_id)

        logger.info(f"Ticket: [{sequence_id}] {title}")

        # 2. Extract repo URL
        repo_url = extract_repo_url(description)
        if not repo_url:
            msg = f"Ticket [{sequence_id}] has no repo URL in description. Add: `repo: https://github.com/owner/repo`"
            logger.error(msg)
            await self.plane.add_comment(project_id, issue_id, msg)
            return

        owner, repo = _parse_owner_repo(repo_url)
        branch = _branch_name(str(sequence_id), title)

        # 3. Notify start
        await notify_all(
            f":rocket: Starting implementation\n"
            f"*[{sequence_id}] {title}*\n"
            f"Repo: {owner}/{repo}"
        )

        # 4. Update ticket to In Progress
        in_progress_id = await self.plane.find_state_id(project_id, "in progress")
        if in_progress_id:
            await self.plane.update_issue_state(project_id, issue_id, in_progress_id)

        await self.plane.add_comment(
            project_id, issue_id,
            f"AI Orchestrator started. Analysing ticket and designing implementation..."
        )

        # 5. Parallel analysis
        from agents.requirements.main import RequirementsAgent
        from agents.architect.main import ArchitectAgent
        from agents.security.main import SecurityAgent

        ticket_context = f"Title: {title}\n\nDescription:\n{description}"

        logger.info("Running parallel analysis (requirements + architect + security)...")
        requirements_r, architecture_r, security_r = await asyncio.gather(
            RequirementsAgent().think(
                f"Extract structured requirements from this ticket:\n\n{ticket_context}"
            ),
            ArchitectAgent().think(
                f"Design the implementation plan for this ticket:\n\n{ticket_context}"
            ),
            SecurityAgent().think(
                f"Identify security constraints for implementing this ticket:\n\n{ticket_context}"
            ),
        )

        await self.plane.add_comment(
            project_id, issue_id,
            f"Analysis complete. Starting implementation on branch `{branch}`..."
        )

        # 6. Clone repo, implement
        from agents.coder.main import CoderAgent
        from agents.tester.main import TesterAgent
        from agents.docs.main import DocsAgent

        async with GitClient(repo_url, branch) as git:
            existing_tree = git.read_tree()
            existing_readme = existing_tree.get("README.md", "")

            # Coder writes implementation files
            logger.info("CoderAgent implementing...")
            implemented_files = await CoderAgent().implement(
                goal=f"[{sequence_id}] {title}",
                requirements=requirements_r,
                architecture=architecture_r,
                security_constraints=security_r,
                existing_tree=existing_tree,
            )
            for f in implemented_files:
                git.write_file(f["path"], f["content"])

            # Tester writes test files
            logger.info("TesterAgent writing tests...")
            test_files = await TesterAgent().write_tests(
                goal=f"[{sequence_id}] {title}",
                requirements=requirements_r,
                implemented_files=implemented_files,
            )
            for f in test_files:
                git.write_file(f["path"], f["content"])

            # Docs agent updates docs
            logger.info("DocsAgent updating docs...")
            doc_files = await DocsAgent().update_docs(
                goal=f"[{sequence_id}] {title}",
                implemented_files=implemented_files,
                existing_readme=existing_readme,
            )
            for f in doc_files:
                git.write_file(f["path"], f["content"])

            total_files = len(implemented_files) + len(test_files) + len(doc_files)
            logger.info(f"Total files written: {total_files}")

            # 7. Commit & push
            commit_msg = (
                f"feat: [{sequence_id}] {title}\n\n"
                f"Implemented by AI Orchestrator\n"
                f"Files: {total_files} ({len(implemented_files)} impl, "
                f"{len(test_files)} tests, {len(doc_files)} docs)"
            )
            await git.commit_and_push(commit_msg)

        # 8. Open PR
        default_branch = await self.github.get_default_branch(owner, repo)
        pr_body = self._build_pr_body(
            title, sequence_id, description,
            requirements_r, architecture_r,
            implemented_files, test_files,
        )
        pr = await self.github.create_pr(
            owner=owner,
            repo=repo,
            title=f"[{sequence_id}] {title}",
            body=pr_body,
            head=branch,
            base=default_branch,
        )
        pr_url = pr.get("html_url", "")
        pr_number = pr.get("number", "")
        logger.info(f"PR created: {pr_url}")

        # 9. Update Plane ticket
        in_review_id = await self.plane.find_state_id(project_id, "in review")
        if in_review_id:
            await self.plane.update_issue_state(project_id, issue_id, in_review_id)

        await self.plane.add_comment(
            project_id, issue_id,
            f"Implementation complete. PR #{pr_number} ready for review: {pr_url}"
        )

        # 10. Notify
        await notify_all(
            f":white_check_mark: Implementation complete\n"
            f"*[{sequence_id}] {title}*\n"
            f"PR #{pr_number}: {pr_url}\n"
            f"{total_files} files ({len(implemented_files)} impl, {len(test_files)} tests)"
        )

    def _build_pr_body(
        self,
        title: str,
        sequence_id,
        description: str,
        requirements: str,
        architecture: str,
        implemented_files: list,
        test_files: list,
    ) -> str:
        file_list = "\n".join(f"- `{f['path']}`" for f in implemented_files)
        test_list = "\n".join(f"- `{f['path']}`" for f in test_files)
        return f"""## [{sequence_id}] {title}

### Description
{description[:500]}

### Requirements
{requirements[:800]}

### Architecture
{architecture[:800]}

### Files Implemented
{file_list}

### Test Files
{test_list}

---
*Generated by AI Orchestrator — multi-agent implementation pipeline*
"""
