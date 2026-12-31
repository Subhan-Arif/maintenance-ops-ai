
from collections.abc import Callable
from typing import Any

from maintenanceops.tools.maintenance import (
    check_maintenance_policy,
    create_work_order,
    get_available_teams,
    get_maintenance_history,
    get_team_details,
    get_unit_details,
    notify_stakeholders,
)


AGENT_TOOL_REGISTRY: dict[str, Callable[..., Any]] = {
    "get_unit_details": get_unit_details,
    "get_maintenance_history": get_maintenance_history,
    "get_available_teams": get_available_teams,
    "get_team_details": get_team_details,
    "check_maintenance_policy": check_maintenance_policy,
    "create_work_order": create_work_order,
    "notify_stakeholders": notify_stakeholders,
}


def get_agent_tool(tool_name: str) -> Callable[..., Any]:
    """
    Retrieve an approved agent tool by name.

    Only tools explicitly registered in AGENT_TOOL_REGISTRY
    can be retrieved.
    """
    tool = AGENT_TOOL_REGISTRY.get(tool_name)

    if tool is None:
        raise ValueError(f"Unknown or unauthorized agent tool: {tool_name}")

    return tool
