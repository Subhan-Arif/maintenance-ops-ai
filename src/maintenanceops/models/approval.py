import uuid
from enum import Enum

from sqlalchemy import (
    Text,
    ForeignKey,
    Enum as SQLAlchemyEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Approval(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "approvals"

    work_order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("work_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    status: Mapped[ApprovalStatus] = mapped_column(
        SQLAlchemyEnum(
            ApprovalStatus,
            name="approval_status",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        default=ApprovalStatus.PENDING,
        nullable=False,
    )

    decision_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    work_order: Mapped["WorkOrder"] = relationship(
        back_populates="approvals",
    )

    reviewer: Mapped["User"] = relationship(
        back_populates="reviewed_approvals",
        foreign_keys=[reviewer_id],
    )