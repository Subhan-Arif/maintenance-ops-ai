import uuid
from enum import Enum

from sqlalchemy import ForeignKey, Text, Enum as SQLAlchemyEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class MessageSender(str, Enum):
    TENANT = "tenant"
    AGENT = "agent"
    SYSTEM = "system"
    MANAGER = "manager"
    TECHNICIAN = "technician"


class Message(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    sender_type: Mapped[MessageSender] = mapped_column(
        SQLAlchemyEnum(
            MessageSender,
            name="message_sender",
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    conversation: Mapped["Conversation"] = relationship(
        back_populates="messages",
    )