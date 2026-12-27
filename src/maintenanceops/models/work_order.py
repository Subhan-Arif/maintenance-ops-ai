import uuid
from enum import Enum

from sqlalchemy import (
    String,
    ForeignKey,
    Enum as SQLAlchemyEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class WorkOrderStatus(str, Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class WorkOrder(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "work_orders"

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("maintenance_requests.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    team_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("maintenance_teams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    technician_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[WorkOrderStatus] = mapped_column(
        SQLAlchemyEnum(
            WorkOrderStatus,
            name="work_order_status",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        default=WorkOrderStatus.DRAFT,
        nullable=False,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

    request: Mapped["MaintenanceRequest"] = relationship(
        back_populates="work_orders",
    )

    team: Mapped["MaintenanceTeam | None"] = relationship(
        back_populates="work_orders",
    )

    technician: Mapped["User | None"] = relationship(
        back_populates="assigned_work_orders",
        foreign_keys=[technician_id],
    )

    approvals: Mapped[list["Approval"]] = relationship(
        back_populates="work_order",
        cascade="all, delete-orphan",
    )

    maintenance_history: Mapped["MaintenanceHistory | None"] = relationship(
        back_populates="work_order",
        
    )