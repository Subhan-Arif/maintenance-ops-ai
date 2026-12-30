
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from maintenanceops.models.approval import Approval, ApprovalStatus
from maintenanceops.models.associations import manager_property_assignments
from maintenanceops.models.maintenance_history import MaintenanceHistory
from maintenanceops.models.maintenance_request import (
    MaintenanceRequest,
    RequestStatus,
    RequestUrgency,
)
from maintenanceops.models.maintenance_team import MaintenanceTeam
from maintenanceops.models.notification import (
    Notification,
    NotificationChannel,
    NotificationStatus,
)
from maintenanceops.models.unit import Unit
from maintenanceops.models.user import User, UserRole
from maintenanceops.models.work_order import WorkOrder, WorkOrderStatus

from maintenanceops.schemas.maintenance_tools import (
    AvailableTeamItem,
    AvailableTeamsResult,
    MaintenanceHistoryItem,
    MaintenanceHistoryResult,
    MaintenancePolicyResult,
    NotificationCreationResult,
    NotificationChannel as NotificationChannelSchema,
    NotificationStatus as NotificationStatusSchema,
    StakeholderNotificationResult,
    TeamDetails,
    TeamTechnicianItem,
    UnitDetails,
    WorkOrderCreationResult,
)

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
        RequestStatus.COMPLETED,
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
            "This request is rejected or cancelled or completed "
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


def create_work_order(
    db: Session,
    request_id: UUID,
    team_id: UUID,
    reviewer_id: UUID,
    actor_id: UUID,
    idempotency_key: str,
    technician_id: UUID | None = None,
) -> WorkOrderCreationResult:
    """
    Create a work order proposal and a pending manager approval record.

    This function does not approve or start the work order.

    actor_id and reviewer_id must come from trusted backend context,
    never directly from LLM-generated arguments.
    """

    # 1. Validate the idempotency key.
    idempotency_key = idempotency_key.strip()

    if not idempotency_key or len(idempotency_key) > 100:
        raise ValueError(
            "Idempotency key must contain between 1 and 100 characters."
        )

    # 2. Verify that the actor can access the request.
    maintenance_request = get_accessible_maintenance_request(
        db=db,
        request_id=request_id,
        actor_id=actor_id,
    )

    # 3. Evaluate the baseline policy.
    policy = check_maintenance_policy(
        db=db,
        request_id=request_id,
        actor_id=actor_id,
    )

    if not policy.workflow_allows_work_order_proposal:
        raise ValueError(
            "Maintenance policy does not allow a work order proposal."
        )

    # 4. Check whether this idempotency key was already used.
    existing_work_order = db.scalar(
        select(WorkOrder).where(
            WorkOrder.idempotency_key == idempotency_key
        )
    )

    if existing_work_order is not None:
        if existing_work_order.request_id != request_id:
            raise ValueError(
                "This idempotency key has already been used "
                "for another maintenance request."
            )

        existing_approval = db.scalar(
            select(Approval).where(
                Approval.work_order_id == existing_work_order.id
            )
        )

        if existing_approval is None:
            raise RuntimeError(
                "Existing work order has no approval record."
            )

        return WorkOrderCreationResult(
            request_id=existing_work_order.request_id,
            work_order_id=existing_work_order.id,
            approval_id=existing_approval.id,
            team_id=existing_work_order.team_id,
            technician_id=existing_work_order.technician_id,
            work_order_status=existing_work_order.status.value,
            approval_status=existing_approval.status.value,
            created=False,
        )

    property_id = maintenance_request.unit.property_id

    # 5. Verify that the team belongs to this property and is active.
    team = db.scalar(
        select(MaintenanceTeam).where(
            MaintenanceTeam.id == team_id,
            MaintenanceTeam.property_id == property_id,
            MaintenanceTeam.is_active.is_(True),
        )
    )

    if team is None:
        raise ValueError(
            "Selected team is inactive or does not belong "
            "to the request's property."
        )

    # 6. Validate the optional technician.
    if technician_id is not None:
        technician = db.scalar(
            select(User).where(
                User.id == technician_id,
                User.role == UserRole.TECHNICIAN,
                User.team_id == team.id,
            )
        )

        if technician is None:
            raise ValueError(
                "Selected technician is not assigned "
                "to the selected team."
            )

    # 7. Verify that the reviewer is a manager assigned to the property.
    reviewer = db.scalar(
        select(User)
        .join(
            manager_property_assignments,
            manager_property_assignments.c.manager_id == User.id,
        )
        .where(
            User.id == reviewer_id,
            User.role == UserRole.MANAGER,
            manager_property_assignments.c.property_id == property_id,
        )
    )

    if reviewer is None:
        raise ValueError(
            "Approval reviewer must be a manager assigned "
            "to the request's property."
        )

    # 8. Create the work order proposal.
    work_order = WorkOrder(
        request_id=maintenance_request.id,
        team_id=team.id,
        technician_id=technician_id,
        status=WorkOrderStatus.PENDING_APPROVAL,
        idempotency_key=idempotency_key,
    )

    db.add(work_order)
    db.flush()

    # 9. Create the pending approval record.
    approval = Approval(
        work_order_id=work_order.id,
        reviewer_id=reviewer.id,
        status=ApprovalStatus.PENDING,
    )

    db.add(approval)
    db.flush()

    return WorkOrderCreationResult(
        request_id=maintenance_request.id,
        work_order_id=work_order.id,
        approval_id=approval.id,
        team_id=team.id,
        technician_id=technician_id,
        work_order_status=work_order.status.value,
        approval_status=approval.status.value,
        created=True,
    )


def notify_stakeholders(
    db: Session,
    request_id: UUID,
    recipient_ids: list[UUID],
    subject: str,
    content: str,
    actor_id: UUID,
    work_order_id: UUID | None = None,
) -> StakeholderNotificationResult:
    """
    Create pending notifications for authorized stakeholders.

    Notifications are recorded in the database but not delivered yet.

    actor_id must come from trusted backend authentication context,
    never directly from LLM-generated arguments.
    """

    maintenance_request = get_accessible_maintenance_request(
        db=db,
        request_id=request_id,
        actor_id=actor_id,
    )

    subject = subject.strip()
    content = content.strip()

    if not subject or len(subject) > 200:
        raise ValueError(
            "Notification subject must contain between 1 and 200 characters."
        )

    if not content or len(content) > 5000:
        raise ValueError(
            "Notification content must contain between 1 and 5000 characters."
        )

    if not recipient_ids:
        raise ValueError("At least one notification recipient is required.")

    if len(set(recipient_ids)) != len(recipient_ids):
        raise ValueError("Duplicate notification recipients are not allowed.")

    if work_order_id is not None:
        work_order = db.scalar(
            select(WorkOrder).where(
                WorkOrder.id == work_order_id,
                WorkOrder.request_id == maintenance_request.id,
            )
        )

        if work_order is None:
            raise ValueError(
                "Work order does not belong to this maintenance request."
            )
    else:
        work_order = None

    property_id = maintenance_request.unit.property_id

    validated_recipients = []

    for recipient_id in recipient_ids:
        recipient = db.scalar(
            select(User).where(User.id == recipient_id)
        )

        if recipient is None:
            raise ValueError("One or more notification recipients are invalid.")

        is_authorized = False

        if recipient.role == UserRole.TENANT:
            is_authorized = (
                recipient.id == maintenance_request.submitted_by
            )

        elif recipient.role == UserRole.MANAGER:
            assignment = db.scalar(
                select(manager_property_assignments.c.manager_id).where(
                    manager_property_assignments.c.manager_id == recipient.id,
                    manager_property_assignments.c.property_id == property_id,
                )
            )
            is_authorized = assignment is not None

        elif recipient.role == UserRole.TECHNICIAN:
            is_authorized = (
                work_order is not None
                and work_order.technician_id == recipient.id
            )

        if not is_authorized:
            raise ValueError(
                "One or more recipients are not authorized stakeholders "
                "for this maintenance request."
            )

        validated_recipients.append(recipient)


    notifications = []

    for recipient in validated_recipients:
        notification = Notification(
            request_id=maintenance_request.id,
            work_order_id=work_order_id,
            recipient_id=recipient.id,
            channel=NotificationChannel.EMAIL,
            subject=subject,
            content=content,
            status=NotificationStatus.PENDING,
        )

        db.add(notification)
        notifications.append(notification)



    db.flush()

    results = [
        NotificationCreationResult(
            notification_id=notification.id,
            request_id=notification.request_id,
            work_order_id=notification.work_order_id,
            recipient_id=notification.recipient_id,
            channel=NotificationChannelSchema(
                notification.channel.value
            ),
            status=NotificationStatusSchema(
                notification.status.value
            ),
            subject=notification.subject,
            created_at=notification.created_at,
        )
        for notification in notifications
    ]

    return StakeholderNotificationResult(
        request_id=maintenance_request.id,
        notifications=results,
        total_notifications=len(results),
    )
