from maintenanceops.models.approval import Approval, ApprovalStatus
from maintenanceops.models.work_order import WorkOrder, WorkOrderStatus
from maintenanceops.tools.maintenance import create_work_order

from maintenanceops.tools.maintenance import check_maintenance_policy

from maintenanceops.tools.maintenance import get_team_details

from datetime import datetime, timezone
from datetime import timedelta

from maintenanceops.tools.maintenance import get_available_teams

from maintenanceops.models.maintenance_history import MaintenanceHistory
from maintenanceops.tools.maintenance import get_maintenance_history

import uuid

import pytest

from maintenanceops.models.property import Property
from maintenanceops.models.unit import Unit
from maintenanceops.models.user import User, UserRole
from maintenanceops.models.maintenance_request import (
    MaintenanceRequest,
    RequestStatus,
    RequestUrgency,
)
from maintenanceops.models.maintenance_team import MaintenanceTeam
from maintenanceops.models.work_order import (
    WorkOrder,
    WorkOrderStatus,
)
from maintenanceops.schemas.maintenance_tools import UnitDetails
from maintenanceops.tools.maintenance import (
    get_unit_details,
    MaintenanceRequestNotAccessibleError,
)
from maintenanceops.models.notification import (
    Notification,
    NotificationStatus,
)

from maintenanceops.tools.maintenance import notify_stakeholders

@pytest.fixture
def maintenance_data(db_session):
    # Create two properties.
    property_one = Property(
        name="Sunrise Apartments",
        address="Block A, Main Road",
        city="Karachi",
        country="Pakistan",
    )

    property_two = Property(
        name="Green Residency",
        address="Block B, Main Road",
        city="Karachi",
        country="Pakistan",
    )

    db_session.add_all([property_one, property_two])
    db_session.flush()

    # Create units.
    unit_one = Unit(
        property_id=property_one.id,
        unit_number="A-101",
        floor=1,
        bedrooms=2,
    )

    unit_two = Unit(
        property_id=property_two.id,
        unit_number="B-201",
        floor=2,
        bedrooms=3,
    )

    db_session.add_all([unit_one, unit_two])
    db_session.flush()

    # Create actors.
    tenant_one = User(
        name="Tenant One",
        email="tenant1@example.com",
        role=UserRole.TENANT,
        unit_id=unit_one.id,
    )

    tenant_two = User(
        name="Tenant Two",
        email="tenant2@example.com",
        role=UserRole.TENANT,
        unit_id=unit_two.id,
    )

    manager = User(
        name="Property Manager",
        email="manager@example.com",
        role=UserRole.MANAGER,
    )
    
    manager_two = User(
        name="Property Manager Two",
        email="manager2@example.com",
        role=UserRole.MANAGER,
    )

    technician = User(
        name="Technician One",
        email="technician@example.com",
        role=UserRole.TECHNICIAN,
    )

    db_session.add_all([
        tenant_one,
        tenant_two,
        manager,
        manager_two,
        technician,
    ])
    db_session.flush()

    # Assign manager to property one.
    property_one.managers.append(manager)
    property_two.managers.append(manager_two)

    # Create maintenance requests.
    request_one = MaintenanceRequest(
        submitted_by=tenant_one.id,
        unit_id=unit_one.id,
        category="plumbing",
        description="Water leaking under the kitchen sink.",
        urgency=RequestUrgency.NORMAL,
    )

    request_two = MaintenanceRequest(
        submitted_by=tenant_two.id,
        unit_id=unit_two.id,
        category="electrical",
        description="Power socket is not working.",
        urgency=RequestUrgency.HIGH,
    )

    db_session.add_all([request_one, request_two])
    db_session.flush()

    # Create a maintenance team and assign technician.
    team = MaintenanceTeam(
        property_id=property_one.id,
        name="Plumbing Team",
        specialty="plumbing",
    )

    db_session.add(team)
    db_session.flush()

    technician.team_id = team.id

    # Assign technician to request one.
    work_order = WorkOrder(
        request_id=request_one.id,
        team_id=team.id,
        technician_id=technician.id,
        status=WorkOrderStatus.ASSIGNED,
        idempotency_key=f"test-{uuid.uuid4()}",
    )

    db_session.add(work_order)
    db_session.commit()

    return {
        "property_one": property_one,
        "property_two": property_two,
        "unit_one": unit_one,
        "unit_two": unit_two,
        "tenant_one": tenant_one,
        "tenant_two": tenant_two,
        "manager": manager,
        "manager_two": manager_two,
        "technician": technician,
        "request_one": request_one,
        "request_two": request_two,
    }


def test_tenant_can_access_own_request(db_session, maintenance_data):
    result = get_unit_details(
        db_session,
        maintenance_data["request_one"].id,
        maintenance_data["tenant_one"].id,
    )

    assert isinstance(result, UnitDetails)
    assert result.unit_number == "A-101"
    assert result.property_name == "Sunrise Apartments"


def test_tenant_cannot_access_another_tenants_request(
    db_session,
    maintenance_data,
):
    with pytest.raises(MaintenanceRequestNotAccessibleError):
        get_unit_details(
            db_session,
            maintenance_data["request_two"].id,
            maintenance_data["tenant_one"].id,
        )


def test_manager_can_access_assigned_property(
    db_session,
    maintenance_data,
):
    result = get_unit_details(
        db_session,
        maintenance_data["request_one"].id,
        maintenance_data["manager"].id,
    )

    assert result.unit_number == "A-101"


def test_manager_cannot_access_unassigned_property(
    db_session,
    maintenance_data,
):
    with pytest.raises(MaintenanceRequestNotAccessibleError):
        get_unit_details(
            db_session,
            maintenance_data["request_two"].id,
            maintenance_data["manager"].id,
        )


def test_technician_can_access_assigned_request(
    db_session,
    maintenance_data,
):
    result = get_unit_details(
        db_session,
        maintenance_data["request_one"].id,
        maintenance_data["technician"].id,
    )

    assert result.unit_number == "A-101"


def test_technician_cannot_access_unassigned_request(
    db_session,
    maintenance_data,
):
    with pytest.raises(MaintenanceRequestNotAccessibleError):
        get_unit_details(
            db_session,
            maintenance_data["request_two"].id,
            maintenance_data["technician"].id,
        )


def test_unknown_actor_is_denied(db_session, maintenance_data):
    with pytest.raises(MaintenanceRequestNotAccessibleError):
        get_unit_details(
            db_session,
            maintenance_data["request_one"].id,
            uuid.uuid4(),
        )


def test_nonexistent_request_is_denied(db_session, maintenance_data):
    with pytest.raises(MaintenanceRequestNotAccessibleError):
        get_unit_details(
            db_session,
            uuid.uuid4(),
            maintenance_data["tenant_one"].id,
        )


def test_result_does_not_expose_personal_contact_details(
    db_session,
    maintenance_data,
):
    result = get_unit_details(
        db_session,
        maintenance_data["request_one"].id,
        maintenance_data["tenant_one"].id,
    )

    assert not hasattr(result, "email")
    assert not hasattr(result, "phone")


def test_maintenance_history_returns_records_in_newest_first_order(
    db_session,
    maintenance_data,
):
    unit_id = maintenance_data["unit_one"].id

    older_record = MaintenanceHistory(
        unit_id=unit_id,
        description="Kitchen sink pipe repaired.",
        performed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )

    newer_record = MaintenanceHistory(
        unit_id=unit_id,
        description="Kitchen tap replaced.",
        performed_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
    )

    db_session.add_all([older_record, newer_record])
    db_session.commit()

    result = get_maintenance_history(
        db_session,
        maintenance_data["request_one"].id,
        maintenance_data["tenant_one"].id,
    )

    assert result.total_records == 2
    assert len(result.records) == 2
    assert result.records[0].description == "Kitchen tap replaced."
    assert result.records[1].description == "Kitchen sink pipe repaired."


def test_maintenance_history_returns_empty_list_when_no_history_exists(
    db_session,
    maintenance_data,
):
    result = get_maintenance_history(
        db_session,
        maintenance_data["request_one"].id,
        maintenance_data["tenant_one"].id,
    )

    assert result.records == []
    assert result.total_records == 0


def test_maintenance_history_respects_limit(
    db_session,
    maintenance_data,
):
    unit_id = maintenance_data["unit_one"].id

    records = [
        MaintenanceHistory(
            unit_id=unit_id,
            description=f"Maintenance event {i}",
            performed_at=datetime(2026, 1, 1, tzinfo=timezone.utc)
            + timedelta(days=i),
        )
        for i in range(5)
    ]

    db_session.add_all(records)
    db_session.commit()

    result = get_maintenance_history(
        db_session,
        maintenance_data["request_one"].id,
        maintenance_data["tenant_one"].id,
        limit=2,
    )

    assert result.total_records == 2
    assert len(result.records) == 2
    assert result.records[0].description == "Maintenance event 4"
    assert result.records[1].description == "Maintenance event 3"


def test_maintenance_history_denies_unauthorized_actor(
    db_session,
    maintenance_data,
):
    with pytest.raises(MaintenanceRequestNotAccessibleError):
        get_maintenance_history(
            db_session,
            maintenance_data["request_one"].id,
            maintenance_data["tenant_two"].id,
        )


def test_maintenance_history_rejects_invalid_limit(
    db_session,
    maintenance_data,
):
    with pytest.raises(ValueError):
        get_maintenance_history(
            db_session,
            maintenance_data["request_one"].id,
            maintenance_data["tenant_one"].id,
            limit=101,
        )


def test_get_available_teams_returns_matching_specialty(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    result = get_available_teams(
        db=db_session,
        request_id=data["request_one"].id,
        actor_id=data["tenant_one"].id,
    )

    assert result.total_teams == 1
    assert result.teams[0].team_name == "Plumbing Team"
    assert result.teams[0].specialty == "plumbing"


def test_get_available_teams_includes_general_fallback(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    general_team = MaintenanceTeam(
        property_id=data["property_one"].id,
        name="General Maintenance Team",
        specialty="general",
        is_active=True,
    )

    db_session.add(general_team)
    db_session.commit()

    result = get_available_teams(
        db=db_session,
        request_id=data["request_one"].id,
        actor_id=data["tenant_one"].id,
    )

    team_names = [team.team_name for team in result.teams]

    assert "Plumbing Team" in team_names
    assert "General Maintenance Team" in team_names
    assert result.total_teams == 2


def test_get_available_teams_excludes_inactive_teams(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    inactive_team = MaintenanceTeam(
        property_id=data["property_one"].id,
        name="Inactive Plumbing Team",
        specialty="plumbing",
        is_active=False,
    )

    db_session.add(inactive_team)
    db_session.commit()

    result = get_available_teams(
        db=db_session,
        request_id=data["request_one"].id,
        actor_id=data["tenant_one"].id,
    )

    team_names = [team.team_name for team in result.teams]

    assert "Plumbing Team" in team_names
    assert "Inactive Plumbing Team" not in team_names
    assert result.total_teams == 1


def test_get_available_teams_excludes_other_properties(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    other_property_team = MaintenanceTeam(
        property_id=data["property_two"].id,
        name="Other Property Plumbing Team",
        specialty="plumbing",
        is_active=True,
    )

    db_session.add(other_property_team)
    db_session.commit()

    result = get_available_teams(
        db=db_session,
        request_id=data["request_one"].id,
        actor_id=data["tenant_one"].id,
    )

    team_names = [team.team_name for team in result.teams]

    assert "Plumbing Team" in team_names
    assert "Other Property Plumbing Team" not in team_names
    assert result.total_teams == 1


def test_get_available_teams_denies_unauthorized_actor(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    with pytest.raises(MaintenanceRequestNotAccessibleError):
        get_available_teams(
            db=db_session,
            request_id=data["request_one"].id,
            actor_id=data["tenant_two"].id,
        )


def test_get_team_details_returns_team_information(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    result = get_team_details(
        db=db_session,
        request_id=data["request_one"].id,
        team_id=data["technician"].team_id,
        actor_id=data["tenant_one"].id,
    )

    assert result.team_name == "Plumbing Team"
    assert result.specialty == "plumbing"
    assert result.is_active is True
    assert result.total_technicians == 1
    assert result.technicians[0].technician_name == "Technician One"


def test_get_team_details_excludes_non_technician_users(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    # Add a manager to the same team.
    manager = data["manager"]
    manager.team_id = data["technician"].team_id
    db_session.commit()

    result = get_team_details(
        db=db_session,
        request_id=data["request_one"].id,
        team_id=data["technician"].team_id,
        actor_id=data["tenant_one"].id,
    )

    assert result.total_technicians == 1
    assert all(
        technician.technician_name != manager.name
        for technician in result.technicians
    )


def test_get_team_details_rejects_team_from_another_property(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    other_team = MaintenanceTeam(
        property_id=data["property_two"].id,
        name="Electrical Team",
        specialty="electrical",
        is_active=True,
    )

    db_session.add(other_team)
    db_session.commit()

    with pytest.raises(ValueError, match="Team not found"):
        get_team_details(
            db=db_session,
            request_id=data["request_one"].id,
            team_id=other_team.id,
            actor_id=data["tenant_one"].id,
        )


def test_get_team_details_rejects_nonexistent_team(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    with pytest.raises(ValueError, match="Team not found"):
        get_team_details(
            db=db_session,
            request_id=data["request_one"].id,
            team_id=uuid.uuid4(),
            actor_id=data["tenant_one"].id,
        )


def test_get_team_details_denies_unauthorized_actor(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    with pytest.raises(MaintenanceRequestNotAccessibleError):
        get_team_details(
            db=db_session,
            request_id=data["request_one"].id,
            team_id=data["technician"].team_id,
            actor_id=data["tenant_two"].id,
        )


def test_policy_allows_normal_request_but_requires_approval(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    result = check_maintenance_policy(
        db=db_session,
        request_id=data["request_one"].id,
        actor_id=data["tenant_one"].id,
    )

    assert result.workflow_allows_work_order_proposal is True
    assert result.manager_approval_required is True
    assert result.emergency_handling_required is False
    assert result.requires_policy_review is True


def test_policy_flags_emergency_request(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    request = data["request_one"]
    request.urgency = RequestUrgency.EMERGENCY
    db_session.commit()

    result = check_maintenance_policy(
        db=db_session,
        request_id=request.id,
        actor_id=data["tenant_one"].id,
    )

    assert result.emergency_handling_required is True
    assert result.manager_approval_required is True
    assert result.workflow_allows_work_order_proposal is True


def test_policy_blocks_cancelled_request(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    request = data["request_one"]
    request.status = RequestStatus.CANCELLED
    db_session.commit()

    result = check_maintenance_policy(
        db=db_session,
        request_id=request.id,
        actor_id=data["tenant_one"].id,
    )

    assert result.workflow_allows_work_order_proposal is False
    assert result.manager_approval_required is True


def test_policy_blocks_rejected_request(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    request = data["request_one"]
    request.status = RequestStatus.REJECTED
    db_session.commit()

    result = check_maintenance_policy(
        db=db_session,
        request_id=request.id,
        actor_id=data["tenant_one"].id,
    )

    assert result.workflow_allows_work_order_proposal is False


def test_policy_reports_completed_request(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    request = data["request_one"]
    request.status = RequestStatus.COMPLETED
    db_session.commit()

    result = check_maintenance_policy(
        db=db_session,
        request_id=request.id,
        actor_id=data["tenant_one"].id,
    )

    assert result.workflow_allows_work_order_proposal is False
    assert any(
        "already completed" in note
        for note in result.policy_notes
    )


def test_policy_denies_unauthorized_actor(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    with pytest.raises(MaintenanceRequestNotAccessibleError):
        check_maintenance_policy(
            db=db_session,
            request_id=data["request_one"].id,
            actor_id=data["tenant_two"].id,
        )


def test_create_work_order_success(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    result = create_work_order(
        db=db_session,
        request_id=data["request_one"].id,
        team_id=data["technician"].team_id,
        reviewer_id=data["manager"].id,
        actor_id=data["tenant_one"].id,
        idempotency_key="create-test-001",
        technician_id=data["technician"].id,
    )

    db_session.commit()

    work_order = db_session.get(WorkOrder, result.work_order_id)
    approval = db_session.get(Approval, result.approval_id)

    assert result.created is True
    assert work_order.status == WorkOrderStatus.PENDING_APPROVAL
    assert approval.status == ApprovalStatus.PENDING
    assert approval.reviewer_id == data["manager"].id


def test_create_work_order_without_technician(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    result = create_work_order(
        db=db_session,
        request_id=data["request_one"].id,
        team_id=data["technician"].team_id,
        reviewer_id=data["manager"].id,
        actor_id=data["tenant_one"].id,
        idempotency_key="create-test-002",
    )

    db_session.commit()

    assert result.created is True
    assert result.technician_id is None
    assert result.work_order_status == "pending_approval"


def test_create_work_order_idempotency(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    arguments = {
        "db": db_session,
        "request_id": data["request_one"].id,
        "team_id": data["technician"].team_id,
        "reviewer_id": data["manager"].id,
        "actor_id": data["tenant_one"].id,
        "idempotency_key": "create-test-003",
    }

    first_result = create_work_order(**arguments)
    db_session.commit()

    second_result = create_work_order(**arguments)

    assert first_result.created is True
    assert second_result.created is False
    assert first_result.work_order_id == second_result.work_order_id
    assert first_result.approval_id == second_result.approval_id

    total = db_session.query(WorkOrder).filter_by(
        idempotency_key="create-test-003"
    ).count()

    assert total == 1


def test_create_work_order_rejects_invalid_reviewer(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    with pytest.raises(ValueError, match="Approval reviewer"):
        create_work_order(
            db=db_session,
            request_id=data["request_one"].id,
            team_id=data["technician"].team_id,
            reviewer_id=data["tenant_one"].id,
            actor_id=data["tenant_one"].id,
            idempotency_key="create-test-004",
        )


def test_create_work_order_rejects_invalid_technician(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    with pytest.raises(ValueError, match="Selected technician"):
        create_work_order(
            db=db_session,
            request_id=data["request_one"].id,
            team_id=data["technician"].team_id,
            reviewer_id=data["manager"].id,
            actor_id=data["tenant_one"].id,
            idempotency_key="create-test-005",
            technician_id=data["tenant_one"].id,
        )


def test_create_work_order_blocks_cancelled_request(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    data["request_one"].status = RequestStatus.CANCELLED
    db_session.commit()

    with pytest.raises(ValueError, match="does not allow"):
        create_work_order(
            db=db_session,
            request_id=data["request_one"].id,
            team_id=data["technician"].team_id,
            reviewer_id=data["manager"].id,
            actor_id=data["tenant_one"].id,
            idempotency_key="create-test-006",
        )

def test_create_work_order_blocks_completed_request(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    data["request_one"].status = RequestStatus.COMPLETED
    db_session.commit()

    with pytest.raises(ValueError, match="does not allow"):
        create_work_order(
            db=db_session,
            request_id=data["request_one"].id,
            team_id=data["technician"].team_id,
            reviewer_id=data["manager"].id,
            actor_id=data["tenant_one"].id,
            idempotency_key="create-test-006",
        )

def test_notify_tenant_about_own_request(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    result = notify_stakeholders(
        db=db_session,
        request_id=data["request_one"].id,
        recipient_ids=[data["tenant_one"].id],
        subject="Maintenance request received",
        content="Your maintenance request has been received.",
        actor_id=data["tenant_one"].id,
    )

    db_session.commit()

    notification = db_session.get(
        Notification,
        result.notifications[0].notification_id,
    )

    assert result.total_notifications == 1
    assert notification.recipient_id == data["tenant_one"].id
    assert notification.request_id == data["request_one"].id
    assert notification.status == NotificationStatus.PENDING
    assert notification.channel.value == "email"
    assert notification.sent_at is None


def test_notify_assigned_manager(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    result = notify_stakeholders(
        db=db_session,
        request_id=data["request_one"].id,
        recipient_ids=[data["manager"].id],
        subject="Work order approval required",
        content="A new work order requires your approval.",
        actor_id=data["tenant_one"].id,
    )

    db_session.commit()

    notification = db_session.get(
        Notification,
        result.notifications[0].notification_id,
    )

    assert result.total_notifications == 1
    assert notification.recipient_id == data["manager"].id
    assert notification.status == NotificationStatus.PENDING


def test_notify_assigned_technician(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    work_order_result = create_work_order(
        db=db_session,
        request_id=data["request_one"].id,
        team_id=data["technician"].team_id,
        reviewer_id=data["manager"].id,
        actor_id=data["tenant_one"].id,
        idempotency_key="notification-technician-001",
        technician_id=data["technician"].id,
    )

    result = notify_stakeholders(
        db=db_session,
        request_id=data["request_one"].id,
        recipient_ids=[data["technician"].id],
        subject="New maintenance assignment",
        content="You have been assigned a maintenance work order.",
        actor_id=data["tenant_one"].id,
        work_order_id=work_order_result.work_order_id,
    )

    db_session.commit()

    notification = db_session.get(
        Notification,
        result.notifications[0].notification_id,
    )

    assert result.total_notifications == 1
    assert notification.recipient_id == data["technician"].id
    assert notification.work_order_id == work_order_result.work_order_id
    assert notification.status == NotificationStatus.PENDING


def test_notify_rejects_another_tenant(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    with pytest.raises(
        ValueError,
        match="not authorized stakeholders",
    ):
        notify_stakeholders(
            db=db_session,
            request_id=data["request_one"].id,
            recipient_ids=[data["tenant_two"].id],
            subject="Maintenance update",
            content="Your maintenance request has been updated.",
            actor_id=data["tenant_one"].id,
        )

    assert db_session.query(Notification).count() == 0


def test_notify_rejects_manager_from_another_property(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    with pytest.raises(
        ValueError,
        match="not authorized stakeholders",
    ):
        notify_stakeholders(
            db=db_session,
            request_id=data["request_one"].id,
            recipient_ids=[data["manager_two"].id],
            subject="Maintenance update",
            content="A maintenance update is available.",
            actor_id=data["tenant_one"].id,
        )

    assert db_session.query(Notification).count() == 0

