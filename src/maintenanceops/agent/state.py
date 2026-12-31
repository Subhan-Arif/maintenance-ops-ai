from sqlalchemy.orm import Session

from typing import Any, NotRequired, TypedDict
from uuid import UUID

from maintenanceops.schemas.maintenance_request import (
    MaintenanceRequestUnderstanding,
)
from maintenanceops.schemas.maintenance_tools import (
    AvailableTeamsResult,
    MaintenanceHistoryResult,
    MaintenancePolicyResult,
    StakeholderNotificationResult,
    TeamDetails,
    UnitDetails,
    WorkOrderCreationResult,
)


class AgentFunctionCall(TypedDict):
    id: str
    name: str
    arguments: dict[str, Any]

class MaintenanceAgentContext(TypedDict):
    db: Session


class MaintenanceAgentState(TypedDict):
    # Required input
    request_id: UUID
    actor_id: UUID
    complaint: str

    # Complaint understanding
    understanding: NotRequired[MaintenanceRequestUnderstanding]

    # Investigation results
    unit_details: NotRequired[UnitDetails]
    maintenance_history: NotRequired[MaintenanceHistoryResult]
    available_teams: NotRequired[AvailableTeamsResult]
    team_details: NotRequired[TeamDetails]
    policy_result: NotRequired[MaintenancePolicyResult]

    # Proposed actions
    selected_team_id: NotRequired[UUID]
    selected_technician_id: NotRequired[UUID]

    # Backend-resolved manager identity.
    # This must never be selected by the LLM.
    reviewer_id: NotRequired[UUID]

    # Execution results
    work_order_result: NotRequired[WorkOrderCreationResult]
    notification_result: NotRequired[StakeholderNotificationResult]

    # Gemini interaction and tool execution
    interaction_id: NotRequired[str]
    function_calls: NotRequired[list[AgentFunctionCall]]
    function_results: NotRequired[list[dict[str, Any]]]
    decision_status: NotRequired[str]

    # Workflow tracking
    tool_call_count: int
    tool_round: int
    workflow_status: str
    final_response: NotRequired[str]
    error: NotRequired[str]
