
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class UnitDetails(BaseModel):
    request_id: UUID
    unit_id: UUID

    unit_number: str
    floor: int | None
    bedrooms: int | None

    property_name: str
    property_address: str
    property_city: str
    property_country: str


class MaintenanceHistoryItem(BaseModel):
    history_id: UUID
    description: str
    performed_at: datetime
    work_order_id: UUID | None


class MaintenanceHistoryResult(BaseModel):
    request_id: UUID
    unit_id: UUID
    records: list[MaintenanceHistoryItem]
    total_records: int
    
class AvailableTeamItem(BaseModel):
    team_id: UUID
    team_name: str
    specialty: str


class AvailableTeamsResult(BaseModel):
    request_id: UUID
    property_id: UUID
    teams: list[AvailableTeamItem]
    total_teams: int
    

class TeamTechnicianItem(BaseModel):
    technician_id: UUID
    technician_name: str


class TeamDetails(BaseModel):
    request_id: UUID
    team_id: UUID
    team_name: str
    specialty: str
    is_active: bool
    technicians: list[TeamTechnicianItem]
    total_technicians: int


class MaintenancePolicyResult(BaseModel):
    request_id: UUID
    request_status: str
    urgency: str

    workflow_allows_work_order_proposal: bool
    manager_approval_required: bool
    emergency_handling_required: bool
    requires_policy_review: bool

    policy_notes: list[str]
