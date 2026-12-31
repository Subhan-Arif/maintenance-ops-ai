
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from maintenanceops.agent.tool_registry import get_agent_tool


def _parse_uuid(value: Any, field_name: str) -> UUID:
    """Validate and convert a value into a UUID."""
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError(
            f"Invalid UUID supplied for {field_name}."
        ) from exc


def execute_agent_tool(
    tool_name: str,
    arguments: dict[str, Any],
    *,
    db: Session,
    request_id: UUID,
    actor_id: UUID,
    reviewer_id: UUID | None = None,
    recipient_ids: list[UUID] | None = None,
    idempotency_key: str | None = None,
    work_order_id: UUID | None = None,
) -> Any:
    """
    Execute an approved agent tool using trusted backend context.

    request_id and actor_id must come from trusted backend context,
    never from Gemini-generated arguments.

    The caller owns the database transaction.
    """

    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object.")

    # Resolve only registered tools.
    tool = get_agent_tool(tool_name)

    # Define exactly which arguments Gemini may supply.
    allowed_arguments = {
        "get_unit_details": set(),
        "get_maintenance_history": {"limit"},
        "get_available_teams": set(),
        "get_team_details": {"team_id"},
        "check_maintenance_policy": set(),
        "create_work_order": {
            "team_id",
            "technician_id",
        },
        "notify_stakeholders": {
            "subject",
            "content",
        },
    }

    allowed = allowed_arguments[tool_name]

    unexpected = set(arguments) - allowed

    if unexpected:
        raise ValueError(
            f"Unexpected arguments for {tool_name}: "
            f"{sorted(unexpected)}"
        )

    # Read tools
    if tool_name == "get_unit_details":
        return tool(
            db=db,
            request_id=request_id,
            actor_id=actor_id,
        )

    if tool_name == "get_maintenance_history":
        limit = arguments.get("limit", 20)

        if isinstance(limit, bool) or not isinstance(limit, int):
            raise ValueError("History limit must be an integer.")

        return tool(
            db=db,
            request_id=request_id,
            actor_id=actor_id,
            limit=limit,
        )

    if tool_name == "get_available_teams":
        return tool(
            db=db,
            request_id=request_id,
            actor_id=actor_id,
        )

    if tool_name == "get_team_details":
        team_id = _parse_uuid(
            arguments.get("team_id"),
            "team_id",
        )

        return tool(
            db=db,
            request_id=request_id,
            team_id=team_id,
            actor_id=actor_id,
        )

    if tool_name == "check_maintenance_policy":
        return tool(
            db=db,
            request_id=request_id,
            actor_id=actor_id,
        )

    # Write tool: backend-controlled reviewer and idempotency key.
    if tool_name == "create_work_order":
        if reviewer_id is None:
            raise ValueError(
                "A backend-resolved manager reviewer is required."
            )

        if not idempotency_key:
            raise ValueError(
                "A backend-generated idempotency key is required."
            )

        team_id = _parse_uuid(
            arguments.get("team_id"),
            "team_id",
        )

        technician_value = arguments.get("technician_id")

        technician_id = (
            _parse_uuid(technician_value, "technician_id")
            if technician_value is not None
            else None
        )

        return tool(
            db=db,
            request_id=request_id,
            team_id=team_id,
            reviewer_id=reviewer_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            technician_id=technician_id,
        )

    # Notification tool: recipients are backend-controlled.
    if tool_name == "notify_stakeholders":
        if not recipient_ids:
            raise ValueError(
                "Backend-resolved notification recipients are required."
            )

        if not isinstance(arguments.get("subject"), str):
            raise ValueError("Notification subject must be text.")

        if not isinstance(arguments.get("content"), str):
            raise ValueError("Notification content must be text.")

        return tool(
            db=db,
            request_id=request_id,
            recipient_ids=recipient_ids,
            subject=arguments["subject"],
            content=arguments["content"],
            actor_id=actor_id,
            work_order_id=work_order_id,
        )

    raise ValueError(f"Unsupported agent tool: {tool_name}")
