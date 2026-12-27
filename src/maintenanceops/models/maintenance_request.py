import uuid
from enum import Enum

from sqlalchemy import String, Text, ForeignKey, Enum as SQLAlchemyEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class RequestUrgency(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    EMERGENCY = "emergency"


class RequestStatus(str, Enum):
    SUBMITTED = "submitted"
    INVESTIGATING = "investigating"
    AWAITING_INFORMATION = "awaiting_information"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class MaintenanceRequest(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "maintenance_requests"

    submitted_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    category: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    urgency: Mapped[RequestUrgency] = mapped_column(
        SQLAlchemyEnum(
            RequestUrgency,
            name="request_urgency",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        default=RequestUrgency.NORMAL,
        nullable=False,
    )

    status: Mapped[RequestStatus] = mapped_column(
        SQLAlchemyEnum(
            RequestStatus,
            name="request_status",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        default=RequestStatus.SUBMITTED,
        nullable=False,
    )

    # ORM relationships

    submitter: Mapped["User"] = relationship(
        back_populates="submitted_requests",
    )

    unit: Mapped["Unit"] = relationship(
        back_populates="maintenance_requests",
    )

    conversation: Mapped["Conversation | None"] = relationship(
        back_populates="request",
        uselist=False,
        cascade="all, delete-orphan",
    )

    work_orders: Mapped[list["WorkOrder"]] = relationship(
        back_populates="request",
    )