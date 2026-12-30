from datetime import datetime, timezone
from datetime import timedelta

from maintenanceops.models.maintenance_history import MaintenanceHistory
from maintenanceops.tools.maintenance import get_maintenance_history

import uuid

import pytest

from maintenanceops.models.property import Property
from maintenanceops.models.unit import Unit
from maintenanceops.models.user import User, UserRole
from maintenanceops.models.maintenance_request import (
    MaintenanceRequest,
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
