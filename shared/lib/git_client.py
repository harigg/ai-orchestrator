"""Git operations for implementation: clone -> branch -> write -> commit -> push.

Uses asyncio.create_subprocess_exec (list args, no shell=True) — safe from injection.
All git commands take a list of strings, never a concatenated shell string.
"""
import asyncio
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GIT_AUTHOR_NAME = os.getenv("GIT_AUTHOR_NAME", "AI Orchestrator")
GIT_AUTHOR_EMAIL = os.getenv("GIT_AUTHOR_EMAIL", "ai-orchestrator@noreply.github.com")


def _inject_token(repo_url: str, token: str) -> str:
    """Embed token into HTTPS remote URL. Used only in subprocess args, never logged."""
    return re.sub(r"https://", f"https://{token}@", repo_url)


async def _git(args: list[str], cwd: str) -> str:
    """Run a git subcommand. Uses create_subprocess_exec (no shell expansion)."""
    proc = await asyncio.create_subprocess_exec(
        "git", *args,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {stderr.decode().strip()}")
    return stdout.decode().strip()


class GitClient:
    """Manages a temporary clone of a repo for one implementation task.

    Usage:
        async with GitClient(repo_url, "feature/ticket-123-slug") as git:
            git.write_file("src/foo.py", "...")
            await git.commit_and_push("feat: implement foo")
    """

    def __init__(self, repo_url: str, branch_name: str):
        self.repo_url = repo_url
        self.branch_name = branch_name
        self.work_dir: str | None = None

    async def __aenter__(self):
        self.work_dir = tempfile.mkdtemp(prefix="ai-impl-")
        logger.info(f"Cloning {self.repo_url}")
        auth_url = _inject_token(self.repo_url, GITHUB_TOKEN)

        await _git(["clone", "--depth=1", auth_url, "."], cwd=self.work_dir)
        await _git(["config", "user.name", GIT_AUTHOR_NAME], cwd=self.work_dir)
        await _git(["config", "user.email", GIT_AUTHOR_EMAIL], cwd=self.work_dir)
        await _git(["checkout", "-b", self.branch_name], cwd=self.work_dir)
        logger.info(f"Branch ready: {self.branch_name}")
        return self

    async def __aexit__(self, *_):
        if self.work_dir and os.path.exists(self.work_dir):
            shutil.rmtree(self.work_dir, ignore_errors=True)

    def write_file(self, relative_path: str, content: str) -> None:
        """Write a file into the working tree (creates parent dirs as needed)."""
        full_path = Path(self.work_dir) / relative_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")
        logger.info(f"Written: {relative_path}")

    async def commit_and_push(self, commit_message: str) -> str:
        """Stage all changes, commit, push branch. Returns branch name."""
        await _git(["add", "-A"], cwd=self.work_dir)
        status = await _git(["status", "--porcelain"], cwd=self.work_dir)
        if not status:
            logger.warning("Nothing to commit — agents produced no files")
            return self.branch_name
        await _git(["commit", "-m", commit_message], cwd=self.work_dir)
        auth_url = _inject_token(self.repo_url, GITHUB_TOKEN)
        await _git(["push", auth_url, f"HEAD:{self.branch_name}"], cwd=self.work_dir)
        logger.info(f"Pushed: {self.branch_name}")
        return self.branch_name

    def read_tree(self) -> dict[str, str]:
        """Return all text files in working tree as {relative_path: content}."""
        files = {}
        root = Path(self.work_dir)
        for p in root.rglob("*"):
            if p.is_file() and ".git" not in p.parts:
                try:
                    files[str(p.relative_to(root))] = p.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    pass
        return files
