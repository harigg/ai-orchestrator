"""Plane project management API client."""
import logging
import os
import re

import httpx

logger = logging.getLogger(__name__)

PLANE_BASE_URL = os.getenv("PLANE_BASE_URL", "http://192.168.49.2:30300")
PLANE_API_KEY = os.getenv("PLANE_API_KEY", "")
PLANE_WORKSPACE_SLUG = os.getenv("PLANE_WORKSPACE_SLUG", "")


class PlaneClient:
    def __init__(self):
        self.base = f"{PLANE_BASE_URL}/api/v1"
        self.headers = {
            "X-API-Key": PLANE_API_KEY,
            "Content-Type": "application/json",
        }

    async def get_issue(self, project_id: str, issue_id: str) -> dict:
        url = f"{self.base}/workspaces/{PLANE_WORKSPACE_SLUG}/projects/{project_id}/issues/{issue_id}/"
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=self.headers, timeout=15)
            r.raise_for_status()
            return r.json()

    async def get_states(self, project_id: str) -> list[dict]:
        url = f"{self.base}/workspaces/{PLANE_WORKSPACE_SLUG}/projects/{project_id}/states/"
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=self.headers, timeout=15)
            r.raise_for_status()
            return r.json().get("results", [])

    async def update_issue_state(self, project_id: str, issue_id: str, state_id: str) -> dict:
        url = f"{self.base}/workspaces/{PLANE_WORKSPACE_SLUG}/projects/{project_id}/issues/{issue_id}/"
        async with httpx.AsyncClient() as client:
            r = await client.patch(url, headers=self.headers, json={"state": state_id}, timeout=15)
            r.raise_for_status()
            return r.json()

    async def add_comment(self, project_id: str, issue_id: str, comment: str) -> dict:
        url = f"{self.base}/workspaces/{PLANE_WORKSPACE_SLUG}/projects/{project_id}/issues/{issue_id}/comments/"
        async with httpx.AsyncClient() as client:
            r = await client.post(url, headers=self.headers, json={"comment_html": f"<p>{comment}</p>"}, timeout=15)
            r.raise_for_status()
            return r.json()

    async def find_state_id(self, project_id: str, state_name: str) -> str | None:
        """Find a state ID by name (case-insensitive partial match)."""
        states = await self.get_states(project_id)
        name_lower = state_name.lower()
        for state in states:
            if name_lower in state.get("name", "").lower():
                return state["id"]
        return None

    async def get_member(self, member_id: str) -> dict:
        url = f"{self.base}/workspaces/{PLANE_WORKSPACE_SLUG}/members/{member_id}/"
        async with httpx.AsyncClient() as client:
            r = await client.get(url, headers=self.headers, timeout=15)
            r.raise_for_status()
            return r.json()


def extract_repo_url(text: str) -> str | None:
    """
    Parse a GitHub repo URL from ticket description.
    Looks for patterns like:
      repo: https://github.com/owner/repo
      repository: owner/repo
      https://github.com/owner/repo
    """
    # Explicit key: value
    match = re.search(r"(?:repo(?:sitory)?\s*[:=]\s*)(https://github\.com/[\w.-]+/[\w.-]+)", text, re.IGNORECASE)
    if match:
        return match.group(1).rstrip("/")

    # owner/repo shorthand after keyword
    match = re.search(r"(?:repo(?:sitory)?\s*[:=]\s*)([\w.-]+/[\w.-]+)", text, re.IGNORECASE)
    if match:
        return f"https://github.com/{match.group(1).rstrip('/')}"

    # Bare GitHub URL anywhere in text
    match = re.search(r"https://github\.com/[\w.-]+/[\w.-]+", text)
    if match:
        return match.group(0).rstrip("/")

    return None


def extract_description_text(html: str) -> str:
    """Strip HTML tags from Plane's description_html field."""
    text = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", text).strip()
