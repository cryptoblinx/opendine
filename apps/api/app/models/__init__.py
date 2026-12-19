from app.models.user import User
from app.models.restaurant import (
    Restaurant,
    RestaurantHours,
    RestaurantImage,
    RestaurantStaff,
)
from app.models.table import Table
from app.models.reservation import Reservation
from app.models.waitlist import WaitlistEntry
from app.models.review import Review
from app.models.notification import Notification
from app.models.audit_log import AuditLog
from app.models.staff_ops import (
    StaffShift,
    StaffClockEvent,
    StaffShiftCorrection,
    LaborInspectionToken,
)
from app.models.table_session import TableSession
from app.models.table_server_assignment import TableServerAssignment
from app.models.guest_profile import GuestProfile
from app.models.support_ticket import SupportTicket, TicketMessage
from app.models.group import RestaurantGroup  # noqa: F401
from app.models.daily_menu import DailyMenu, DailyMenuItem
from app.models.takeaway_order import TakeawayOrder, TakeawayOrderItem

# Every model must be imported here: both `alembic/env.py` (autogenerate) and
# the test schema read this package, so a model missing here is invisible to
# each of them.
from app.models.agent_api_key import AgentApiKey  # noqa: F401
from app.models.whatsapp import (  # noqa: F401
    WhatsAppConversation,
    WhatsAppMessage,
    WhatsAppNumber,
)
from app.models.voice_call import VoiceCall  # noqa: F401

__all__ = [
    "User",
    "Restaurant",
    "RestaurantHours",
    "RestaurantImage",
    "RestaurantStaff",
    "Table",
    "Reservation",
    "WaitlistEntry",
    "Review",
    "Notification",
    "AuditLog",
    "StaffShift",
    "StaffClockEvent",
    "StaffShiftCorrection",
    "LaborInspectionToken",
    "TableSession",
    "TableServerAssignment",
    "GuestProfile",
    "SupportTicket",
    "TicketMessage",
    "RestaurantGroup",
    "DailyMenu",
    "DailyMenuItem",
    "TakeawayOrder",
    "TakeawayOrderItem",
]
