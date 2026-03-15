"""
Plane webhook handler.

Triggers the ImplementationOrchestrator when an issue is assigned to the
orchestrator user (configured via PLANE_ORCHESTRATOR_MEMBER_ID env var).

To configure in Plane:
  Workspace Settings -> Webhooks -> Add Webhook
  URL: http://<your-host>:30500/webhook/plane
  Events: Issue (created, updated)
  Token: set PLANE_WEBHOOK_TOKEN to the same value
"""
import logging
import os

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook/plane")

PLANE_WEBHOOK_TOKEN = os.getenv("PLANE_WEBHOOK_TOKEN", "")
ORCHESTRATOR_MEMBER_ID = os.getenv("PLANE_ORCHESTRATOR_MEMBER_ID", "")


def _is_orchestrator_assigned(assignees: list) -> bool:
    """Check if the orchestrator member is in the assignees list."""
    if not ORCHESTRATOR_MEMBER_ID:
        return False
    for a in assignees:
        member_id = a if isinstance(a, str) else a.get("id", "")
        if member_id == ORCHESTRATOR_MEMBER_ID:
            return True
    return False


async def _handle_issue_event(action: str, data: dict, project_id: str) -> None:
    issue_id = data.get("id", "")
    title = data.get("name", "")
    assignees = data.get("assignees", [])
    sequence_id = data.get("sequence_id", "?")

    logger.info(f"Plane issue event: action={action} [{sequence_id}] {title!r}")

    if action not in ("created", "updated"):
        return

    if not _is_orchestrator_assigned(assignees):
        logger.info(f"Ticket [{sequence_id}] not assigned to orchestrator — skipping")
        return

    if not issue_id or not project_id:
        logger.warning("Missing issue_id or project_id in Plane webhook payload")
        return

    logger.info(f"Triggering implementation for ticket [{sequence_id}] {title!r}")
    from agents.orchestrator.main import ImplementationOrchestrator
    orchestrator = ImplementationOrchestrator()
    await orchestrator.handle_ticket(project_id=project_id, issue_id=issue_id)


@router.post("")
async def plane_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_plane_webhook_token: str = Header(default="", alias="X-Plane-Webhook-Token"),
):
    # Verify token if configured
    if PLANE_WEBHOOK_TOKEN and x_plane_webhook_token != PLANE_WEBHOOK_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid webhook token")

    payload = await request.json()
    event = payload.get("event", "")
    action = payload.get("action", "")
    data = payload.get("webhook_data", {})
    project_id = payload.get("project_id", "")

    logger.info(f"Plane webhook received: event={event} action={action}")

    if event == "issue":
        background_tasks.add_task(_handle_issue_event, action, data, project_id)

    return {"status": "received", "event": event, "action": action}
