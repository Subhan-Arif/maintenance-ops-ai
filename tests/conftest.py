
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
