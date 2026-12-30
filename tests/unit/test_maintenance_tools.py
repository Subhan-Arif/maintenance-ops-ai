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

    technician = User(
        name="Technician One",
        email="technician@example.com",
        role=UserRole.TECHNICIAN,
    )

    db_session.add_all([
        tenant_one,
        tenant_two,
        manager,
        technician,
    ])
    db_session.flush()

    # Assign manager to property one.
    property_one.managers.append(manager)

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

    assert result.workflow_allows_work_order_proposal is True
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
