"""GitHub webhook handler — PR review (kept alongside Plane implementation flow)."""
import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook/github")


async def _handle_pull_request(payload: dict[str, Any]) -> None:
    action = payload.get("action")
    pr_number = payload.get("number")
    repo_full = payload.get("repository", {}).get("full_name", "")
    owner, repo = repo_full.split("/", 1) if "/" in repo_full else ("", repo_full)

    if action in ("opened", "synchronize", "reopened"):
        logger.info(f"PR review triggered: {repo_full}#{pr_number}")
        # PR review flow kept for reference — extend as needed
        logger.info("GitHub PR review not yet wired in this repo")


@router.post("")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_github_event: str = Header(default=""),
    x_hub_signature_256: str = Header(default=""),
):
    body = await request.body()

    from lib.github_client import verify_webhook_signature
    if not verify_webhook_signature(body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    import json
    payload = json.loads(body) if body else {}
    event = x_github_event.lower()

    if event == "pull_request":
        background_tasks.add_task(_handle_pull_request, payload)
    elif event == "ping":
        return {"status": "pong"}

    return {"status": "received", "event": event}
