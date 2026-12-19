import re
from datetime import datetime
from typing import Annotated, Any, Optional, Literal
from pydantic import (
    AfterValidator,
    BaseModel,
    EmailStr,
    Field,
    model_validator,
)
from pydantic_core import PydanticCustomError

TAX_ID_ERROR = (
    "The tax id is not valid. Use 2 to 20 letters and digits; "
    "spaces, dots and dashes are removed."
)
_TAX_ID_SEPARATORS = re.compile(r"[\s.\-/]")
_TAX_ID_SHAPE = re.compile(r"[A-Z0-9]{2,20}")


def normalize_tax_id(value: str) -> str:
    """Uppercase, without spaces, dots, dashes or slashes.

    Raises ValueError when what is left is not 2 to 20 letters and digits.
    Country-specific checksums are not validated here.
    """
    if len(value) > 64:
        raise ValueError("Too long to be a tax id")
    normalised = _TAX_ID_SEPARATORS.sub("", value).upper()
    if not _TAX_ID_SHAPE.fullmatch(normalised):
        raise ValueError("Not a tax id")
    return normalised


def _valid_tax_id(value: str) -> str:
    try:
        return normalize_tax_id(value)
    except ValueError:
        raise PydanticCustomError("tax_id", TAX_ID_ERROR) from None


# The business's tax id, stored normalised. For a sole trader it can be a
# personal id number, so only RestaurantPrivateRead returns it — never a
# schema that a public endpoint serves.
TaxId = Annotated[str, AfterValidator(_valid_tax_id)]


CuisineType = Literal[
    "spanish",
    "mediterranean",
    "seafood",
    "meat",
    "tapas",
    "modern",
    "japanese",
    "italian",
    "mexican",
    "indian",
    "french",
    "vegetarian",
    "fusion",
    "other",
]
TableZone = Literal["indoor", "outdoor", "terrace", "bar", "private", "other"]


class RestaurantHoursCreate(BaseModel):
    day_of_week: int  # 0=Monday
    opens_at: Optional[str] = None
    closes_at: Optional[str] = None
    is_closed: bool = False


class RestaurantHoursRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    day_of_week: int
    opens_at: Optional[str] = None
    closes_at: Optional[str] = None
    is_closed: bool


class RestaurantImageRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    url: str
    alt_text: Optional[str] = None
    is_cover: bool
    display_order: int


class RestaurantCreate(BaseModel):
    name: str
    description: Optional[str] = None
    cuisine_type: CuisineType = "other"
    price_range: int = 2  # 1–4
    address: str
    city: str
    postal_code: str
    # Optional. Asked for here rather than at account registration, because
    # diners register through that same endpoint.
    tax_id: Optional[TaxId] = None
    neighborhood: Optional[str] = None
    country: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    website: Optional[str] = None
    reservation_policy: Optional[str] = None
    cancellation_policy: Optional[str] = None
    duration_1_2: int = 90
    duration_3_4: int = 120
    duration_5_plus: int = 150
    slot_interval_minutes: int = Field(default=15, ge=5, le=60)
    # The product this restaurant uses, chosen at signup. Each product has its
    # own panel, and routing and the panel guards all branch on this
    # value, so anything but the two real products is refused with a 422.
    restaurant_type: Literal["reservations", "takeaway"] = "reservations"


class RestaurantUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    cuisine_type: Optional[CuisineType] = None
    price_range: Optional[int] = None
    address: Optional[str] = None
    city: Optional[str] = None
    postal_code: Optional[str] = None
    neighborhood: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    website: Optional[str] = None
    cover_image_url: Optional[str] = None
    reservation_policy: Optional[str] = None
    cancellation_policy: Optional[str] = None
    duration_1_2: Optional[int] = None
    duration_3_4: Optional[int] = None
    duration_5_plus: Optional[int] = None
    slot_interval_minutes: Optional[int] = Field(default=None, ge=5, le=60)
    is_active: Optional[bool] = None
    whatsapp_enabled: Optional[bool] = None
    agent_bookings_enabled: Optional[bool] = None
    diner_zone_choice: Optional[bool] = None
    tax_id: Optional[TaxId] = None

    @model_validator(mode="before")
    @classmethod
    def _tax_id_is_never_removed(cls, data: Any) -> Any:
        """A tax id can be replaced but never removed, so null leaves it as is.

        Null is dropped rather than refused because the owner's settings form
        sends the whole restaurant back, and a restaurant created before the
        field existed sends `tax_id: null`. Dropping it here also covers the
        admin update, which writes every field it is sent, nulls included.
        """
        if isinstance(data, dict) and "tax_id" in data and data["tax_id"] is None:
            return {key: value for key, value in data.items() if key != "tax_id"}
        return data


class RestaurantSettingsRead(BaseModel):
    """Operational settings shown in the owner dashboard."""

    whatsapp_enabled: bool = False
    whatsapp_number: Optional[str] = None


class RestaurantSettingsUpdate(BaseModel):
    """Partial settings update — omitted fields are left untouched."""

    whatsapp_enabled: Optional[bool] = None


class RestaurantPublicRead(BaseModel):
    """The restaurant as diners see it — what anyone may read, logged in or not.

    GET /restaurants/{id} and /restaurants/slug/{slug} need no login. The
    platform's own business with the restaurant — who owns it, whether it is
    approved or switched off, which features it has on — is left to
    RestaurantRead.
    """

    model_config = {"from_attributes": True}

    id: str
    slug: str
    name: str
    description: Optional[str] = None
    cuisine_type: str
    price_range: int
    address: str
    city: str
    postal_code: str
    neighborhood: Optional[str] = None
    country: str
    # The widget needs the zone to know what "today" is, and the language to
    # open in.
    timezone: str
    currency: str
    default_locale: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    cover_image_url: Optional[str] = None
    reservation_policy: Optional[str] = None
    cancellation_policy: Optional[str] = None
    duration_1_2: int
    duration_3_4: int
    duration_5_plus: int
    slot_interval_minutes: int
    restaurant_type: str
    hours: list[RestaurantHoursRead] = []
    images: list[RestaurantImageRead] = []
    # Public: the booking page asks "terrace or inside?" only when these are set.
    diner_zone_choice: bool = False
    diner_zones: list[TableZone] = []
    created_at: datetime
    updated_at: datetime


class RestaurantRead(RestaurantPublicRead):
    """The restaurant as the people who run it see it: its owner and managers.

    Returned by the update endpoint, and by /restaurants/me for restaurants
    the caller manages. The tax id is the owner's alone, in
    RestaurantPrivateRead.
    """

    approval_status: str
    is_active: bool
    whatsapp_enabled: bool = False
    agent_bookings_enabled: bool = True
    owner_id: str


class RestaurantPrivateRead(RestaurantRead):
    """What only the owner and platform admins see: the tax id.

    Managers run the panel but never see the tax id, which for a sole trader
    can be a personal id number.
    """

    tax_id: Optional[str] = None


class RestaurantListRead(BaseModel):
    """Lighter schema for list views."""

    model_config = {"from_attributes": True}

    id: str
    slug: str
    name: str
    cuisine_type: str
    price_range: int
    city: str
    neighborhood: Optional[str] = None
    cover_image_url: Optional[str] = None
    approval_status: str
    is_active: bool
