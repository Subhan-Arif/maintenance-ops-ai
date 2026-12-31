from google.genai import interactions


maintenance_agent_tools = [
    interactions.Function(
        name="get_unit_details",
        description="Retrieve unit and property details for the current maintenance request.",
        parameters={
            "type": "object",
            "properties": {},
        },
    ),
    interactions.Function(
        name="get_maintenance_history",
        description="Retrieve previous maintenance records for the unit associated with the current request.",
        parameters={
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of history records, from 1 to 100.",
                }
            },
        },
    ),
    interactions.Function(
        name="get_available_teams",
        description="Find active maintenance teams matching the request category or general maintenance teams.",
        parameters={
            "type": "object",
            "properties": {},
        },
    ),
    interactions.Function(
        name="get_team_details",
        description="Retrieve details and technicians for a team belonging to the current request's property.",
        parameters={
            "type": "object",
            "properties": {
                "team_id": {
                    "type": "string",
                    "description": "UUID of the proposed maintenance team.",
                }
            },
            "required": ["team_id"],
        },
    ),
    interactions.Function(
        name="check_maintenance_policy",
        description="Check whether the maintenance request can proceed to work-order proposal and identify approval requirements.",
        parameters={
            "type": "object",
            "properties": {},
        },
    ),
    interactions.Function(
        name="create_work_order",
        description="Propose a work order. Backend supplies the manager reviewer and idempotency key. Manager approval remains required.",
        parameters={
            "type": "object",
            "properties": {
                "team_id": {"type": "string"},
                "technician_id": {
                    "type": ["string", "null"],
                    "description": "Optional technician UUID.",
                },
            },
            "required": ["team_id"],
        },
    ),
    interactions.Function(
        name="notify_stakeholders",
        description="Draft a notification. Backend determines authorized recipients. Notifications are stored as pending.",
        parameters={
            "type": "object",
            "properties": {
                "subject": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["subject", "content"],
        },
    ),
]