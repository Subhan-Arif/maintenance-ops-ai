from maintenanceops.schemas.maintenance_tools import MaintenancePolicyResult

from maintenanceops.schemas.maintenance_tools import (
    TeamDetails,
    TeamTechnicianItem,
)
from maintenanceops.models.maintenance_team import MaintenanceTeam

from maintenanceops.schemas.maintenance_tools import (
    AvailableTeamItem,
    AvailableTeamsResult,
)

from maintenanceops.models.maintenance_history import MaintenanceHistory
from maintenanceops.schemas.maintenance_tools import (
    UnitDetails,
    MaintenanceHistoryItem,
    MaintenanceHistoryResult,
)

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from maintenanceops.models.associations import manager_property_assignments

from maintenanceops.models.maintenance_request import (
    MaintenanceRequest,
    RequestStatus,
    RequestUrgency,
)
from maintenanceops.models.unit import Unit
from maintenanceops.models.user import User, UserRole
from maintenanceops.models.work_order import WorkOrder
from maintenanceops.schemas.maintenance_tools import UnitDetails


class MaintenanceRequestNotAccessibleError(Exception):
    """Raised when a request does not exist or the actor cannot access it."""


def get_accessible_maintenance_request(
    db: Session,
    request_id: UUID,
    actor_id: UUID,
) -> MaintenanceRequest:
    """
    Retrieve a maintenance request after verifying actor authorization.

    actor_id must come from trusted backend authentication context.
    It must never be selected or supplied by the LLM.
    """

    actor = db.scalar(
        select(User).where(User.id == actor_id)
    )

    if actor is None:
        raise MaintenanceRequestNotAccessibleError(
            "Maintenance request not found or access denied."
        )

    maintenance_request = db.scalar(
        select(MaintenanceRequest)
        .options(
            joinedload(MaintenanceRequest.unit)
            .joinedload(Unit.property)
        )
        .where(MaintenanceRequest.id == request_id)
    )

    if maintenance_request is None:
        raise MaintenanceRequestNotAccessibleError(
            "Maintenance request not found or access denied."
        )

    has_access = False

    if actor.role == UserRole.TENANT:
        has_access = maintenance_request.submitted_by == actor.id

    elif actor.role == UserRole.MANAGER:
        assignment = db.scalar(
            select(manager_property_assignments.c.manager_id)
            .join(
                Unit,
                manager_property_assignments.c.property_id
                == Unit.property_id,
            )
            .where(
                manager_property_assignments.c.manager_id == actor.id,
                Unit.id == maintenance_request.unit_id,
            )
            .limit(1)
        )

        has_access = assignment is not None

    elif actor.role == UserRole.TECHNICIAN:
        assigned_work_order = db.scalar(
            select(WorkOrder.id)
            .where(
                WorkOrder.request_id == maintenance_request.id,
                WorkOrder.technician_id == actor.id,
            )
            .limit(1)
        )

        has_access = assigned_work_order is not None

    if not has_access:
        raise MaintenanceRequestNotAccessibleError(
            "Maintenance request not found or access denied."
        )

    return maintenance_request


def get_unit_details(
    db: Session,
    request_id: UUID,
    actor_id: UUID,
) -> UnitDetails:
    """Retrieve unit and property details for an accessible request."""

    maintenance_request = get_accessible_maintenance_request(
        db=db,
        request_id=request_id,
        actor_id=actor_id,
    )

    unit = maintenance_request.unit
    property_details = unit.property

    return UnitDetails(
        request_id=maintenance_request.id,
        unit_id=unit.id,
        unit_number=unit.unit_number,
        floor=unit.floor,
        bedrooms=unit.bedrooms,
        property_name=property_details.name,
        property_address=property_details.address,
        property_city=property_details.city,
        property_country=property_details.country,
    )

def get_maintenance_history(
    db: Session,
    request_id: UUID,
    actor_id: UUID,
    limit: int = 20,
) -> MaintenanceHistoryResult:
    """
    Retrieve recent maintenance history for an accessible request's unit.
    """

    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")

    maintenance_request = get_accessible_maintenance_request(
        db=db,
        request_id=request_id,
        actor_id=actor_id,
    )

    history_records = db.scalars(
        select(MaintenanceHistory)
        .where(
            MaintenanceHistory.unit_id == maintenance_request.unit_id
        )
        .order_by(
            MaintenanceHistory.performed_at.desc(),
            MaintenanceHistory.id.desc(),
        )
        .limit(limit)
    ).all()

    records = [
        MaintenanceHistoryItem(
            history_id=record.id,
            description=record.description,
            performed_at=record.performed_at,
            work_order_id=record.work_order_id,
        )
        for record in history_records
    ]

    return MaintenanceHistoryResult(
        request_id=maintenance_request.id,
        unit_id=maintenance_request.unit_id,
        records=records,
        total_records=len(records),
    )

def get_available_teams(
    db: Session,
    request_id: UUID,
    actor_id: UUID,
) -> AvailableTeamsResult:
    """
    Find active maintenance teams suitable for an accessible request.
    """

    maintenance_request = get_accessible_maintenance_request(
        db=db,
        request_id=request_id,
        actor_id=actor_id,
    )

    property_id = maintenance_request.unit.property_id

    requested_specialty = maintenance_request.category.strip().lower()

    teams = db.scalars(
        select(MaintenanceTeam)
        .where(
            MaintenanceTeam.property_id == property_id,
            MaintenanceTeam.is_active.is_(True),
            MaintenanceTeam.specialty.in_(
                [requested_specialty, "general"]
            ),
        )
        .order_by(MaintenanceTeam.name.asc())
    ).all()

    team_items = [
        AvailableTeamItem(
            team_id=team.id,
            team_name=team.name,
            specialty=team.specialty,
        )
        for team in teams
    ]

    return AvailableTeamsResult(
        request_id=maintenance_request.id,
        property_id=property_id,
        teams=team_items,
        total_teams=len(team_items),
    )


def get_team_details(
    db: Session,
    request_id: UUID,
    team_id: UUID,
    actor_id: UUID,
) -> TeamDetails:
    """
    Retrieve details and assigned technicians for a team
    belonging to the accessible maintenance request's property.
    """
    maintenance_request = get_accessible_maintenance_request(
        db=db,
        request_id=request_id,
        actor_id=actor_id,
    )

    team = db.scalar(
        select(MaintenanceTeam)
        .where(
            MaintenanceTeam.id == team_id,
            MaintenanceTeam.property_id
            == maintenance_request.unit.property_id,
        )
    )

    if team is None:
        raise ValueError(
            "Team not found for this maintenance request."
        )

    technicians = db.scalars(
        select(User)
        .where(
            User.team_id == team.id,
            User.role == UserRole.TECHNICIAN,
        )
        .order_by(User.name.asc())
    ).all()

    technician_items = [
        TeamTechnicianItem(
            technician_id=technician.id,
            technician_name=technician.name,
        )
        for technician in technicians
    ]

    return TeamDetails(
        request_id=maintenance_request.id,
        team_id=team.id,
        team_name=team.name,
        specialty=team.specialty,
        is_active=team.is_active,
        technicians=technician_items,
        total_technicians=len(technician_items),
    )


def check_maintenance_policy(
    db: Session,
    request_id: UUID,
    actor_id: UUID,
) -> MaintenancePolicyResult:
    """
    Evaluate baseline workflow safeguards for a maintenance request.

    This function does not approve or create work orders.
    """
    maintenance_request = get_accessible_maintenance_request(
        db=db,
        request_id=request_id,
        actor_id=actor_id,
    )

    workflow_allowed = maintenance_request.status not in {
        RequestStatus.REJECTED,
        RequestStatus.CANCELLED,
    }

    emergency_required = (
        maintenance_request.urgency == RequestUrgency.EMERGENCY
    )

    policy_notes = [
        "Manager approval is required for every proposed work order.",
        "Property-specific maintenance policies have not been configured.",
        "Budget limits and financial authorization have not been evaluated.",
    ]

    if not workflow_allowed:
        policy_notes.append(
            "This request is rejected or cancelled. "
            "A new work order must not be proposed."
        )

    if emergency_required:
        policy_notes.append(
            "Emergency handling is required. "
            "This classification does not bypass manager approval."
        )

    if maintenance_request.status == RequestStatus.COMPLETED:
        policy_notes.append(
            "This request is already completed."
        )

    return MaintenancePolicyResult(
        request_id=maintenance_request.id,
        request_status=maintenance_request.status.value,
        urgency=maintenance_request.urgency.value,
        workflow_allows_work_order_proposal=workflow_allowed,
        manager_approval_required=True,
        emergency_handling_required=emergency_required,
        requires_policy_review=True,
        policy_notes=policy_notes,
    )
