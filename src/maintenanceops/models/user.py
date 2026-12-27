from maintenanceops.models.associations import manager_property_assignments
import uuid
from enum import Enum

from sqlalchemy import String, ForeignKey, Enum as SQLAlchemyEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class UserRole(str, Enum):
    TENANT = "tenant"
    MANAGER = "manager"
    TECHNICIAN = "technician"


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )

    phone: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    role: Mapped[UserRole] = mapped_column(
        SQLAlchemyEnum(UserRole, name="user_role",values_callable=lambda enum_cls: [item.value for item in enum_cls],),
        nullable=False,
    )

    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    team_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("maintenance_teams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    
    unit: Mapped["Unit | None"] = relationship(
        back_populates="users",
    )

    team: Mapped["MaintenanceTeam | None"] = relationship(
        back_populates="users",
    )
    submitted_requests: Mapped[list["MaintenanceRequest"]] = relationship(
        back_populates="submitter",
    )
    assigned_work_orders: Mapped[list["WorkOrder"]] = relationship(
        back_populates="technician",
        foreign_keys="WorkOrder.technician_id",
    )

    reviewed_approvals: Mapped[list["Approval"]] = relationship(
        back_populates="reviewer",
        foreign_keys="Approval.reviewer_id",
    )
    managed_properties: Mapped[list["Property"]] = relationship(
        secondary=manager_property_assignments,
        back_populates="managers",
    )
