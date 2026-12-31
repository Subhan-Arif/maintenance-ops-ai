import uuid

from maintenanceops.models.property import Property
from maintenanceops.models.unit import Unit
from maintenanceops.models.user import User, UserRole
from maintenanceops.models.maintenance_request import (
    MaintenanceRequest,
    RequestUrgency,
)
from maintenanceops.models.maintenance_team import MaintenanceTeam
from maintenanceops.models.work_order import WorkOrder, WorkOrderStatus
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import maintenanceops.models

from maintenanceops.models.base import Base


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    required_tables = [
        Base.metadata.tables["properties"],
        Base.metadata.tables["units"],
        Base.metadata.tables["maintenance_teams"],
        Base.metadata.tables["users"],
        Base.metadata.tables["manager_property_assignments"],
        Base.metadata.tables["maintenance_requests"],
        Base.metadata.tables["work_orders"],
        Base.metadata.tables["maintenance_history"],
        Base.metadata.tables["approvals"],
        Base.metadata.tables["notifications"],
    ]

    Base.metadata.create_all(
        bind=engine,
        tables=required_tables,
    )

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    session = TestingSessionLocal()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(
            bind=engine,
            tables=required_tables,
        )
        engine.dispose()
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
