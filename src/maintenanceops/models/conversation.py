import uuid
from enum import Enum

from sqlalchemy import ForeignKey, Enum as SQLAlchemyEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class ConversationStatus(str, Enum):
    ACTIVE = "active"
    CLOSED = "closed"


class Conversation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "conversations"

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("maintenance_requests.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    status: Mapped[ConversationStatus] = mapped_column(
        SQLAlchemyEnum(
            ConversationStatus,
            name="conversation_status",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        default=ConversationStatus.ACTIVE,
        nullable=False,
    )

    request: Mapped["MaintenanceRequest"] = relationship(
        back_populates="conversation",
    )

    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )