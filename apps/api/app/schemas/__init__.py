from app.schemas.user import UserCreate, UserLogin, UserRead, UserUpdate, Token
from app.schemas.restaurant import (
    RestaurantCreate,
    RestaurantRead,
    RestaurantUpdate,
    RestaurantListRead,
    RestaurantHoursCreate,
    RestaurantHoursRead,
)
from app.schemas.table import TableCreate, TableRead, TableUpdate
from app.schemas.reservation import (
    ReservationCreate,
    ReservationRead,
    ReservationUpdate,
)
from app.schemas.waitlist import WaitlistCreate, WaitlistRead, WaitlistUpdate
from app.schemas.review import ReviewCreate, ReviewRead
from app.schemas.availability import (
    AvailabilityRequest,
    AvailabilityResponse,
    AvailabilitySlot,
)
from app.schemas.common import PaginatedResponse

__all__ = [
    "UserCreate",
    "UserLogin",
    "UserRead",
    "UserUpdate",
    "Token",
    "RestaurantCreate",
    "RestaurantRead",
    "RestaurantUpdate",
    "RestaurantListRead",
    "RestaurantHoursCreate",
    "RestaurantHoursRead",
    "TableCreate",
    "TableRead",
    "TableUpdate",
    "ReservationCreate",
    "ReservationRead",
    "ReservationUpdate",
    "WaitlistCreate",
    "WaitlistRead",
    "WaitlistUpdate",
    "ReviewCreate",
    "ReviewRead",
    "AvailabilityRequest",
    "AvailabilityResponse",
    "AvailabilitySlot",
    "PaginatedResponse",
]
