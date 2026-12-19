from pathlib import Path
from urllib.parse import urlparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(API_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    APP_NAME: str = "OpenDine"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    SQL_ECHO: bool = False

    @field_validator(
        "DEBUG",
        "SQL_ECHO",
        "EMAIL_ENABLED",
        "WHATSAPP_ENABLED",
        "CONCIERGE_ENABLED",
        "DEMO_ENABLED",
        "RESERVATION_REMINDERS_ENABLED",
        "OWNER_SELF_SIGNUP_ENABLED",
        mode="before",
    )
    @classmethod
    def parse_boolish(cls, value: object) -> bool:
        """
        Accept common boolean-ish values so machine/global env vars do not
        break API startup (e.g. DEBUG=release from external tooling).
        """
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on", "debug", "dev", "development"}:
                return True
            if normalized in {
                "0",
                "false",
                "no",
                "off",
                "release",
                "prod",
                "production",
                "",
            }:
                return False
        raise ValueError("DEBUG must be a boolean-like value")

    # Database
    DATABASE_URL: str = "postgresql+psycopg://opendine:opendine@localhost:5432/opendine"

    # Auth
    SECRET_KEY: str = "change-me-in-production-use-at-least-32-chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if value == "change-me-in-production-use-at-least-32-chars":
            import os

            if os.environ.get("ENVIRONMENT", "development").lower() in (
                "production",
                "prod",
            ):
                raise ValueError(
                    "SECRET_KEY must be changed from the default in production. "
                    'Generate one with: python -c "import secrets; print(secrets.token_hex(32))"'
                )
        if len(value) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long")
        return value

    # Public URLs. PUBLIC_URL is where the web app lives: every link the API
    # writes into an email, a WhatsApp message or a redirect starts with it.
    # API_URL is where this API is reachable from outside (webhooks, the AI
    # plugin manifest).
    PUBLIC_URL: str = "http://localhost:3002"
    API_URL: str = "http://localhost:8000"

    # Contact address shown to users and used as the reply-to of escalations.
    SUPPORT_EMAIL: str = "support@example.com"

    # Placeholder accounts (WhatsApp/voice callers, web guests without an
    # account) get an address under this domain: `wa.<domain>` and
    # `guest.<domain>`. It must be a domain nobody receives mail for; the
    # default is under example.com, which is reserved for that. Changing it on
    # a live instance orphans the placeholders already stored.
    PLACEHOLDER_EMAIL_DOMAIN: str = "placeholder.example.com"

    # CORS: extra origins, comma separated. PUBLIC_URL's origin is always allowed.
    CORS_ORIGINS: str = "http://localhost:3002,http://localhost:8081"

    @property
    def public_origin(self) -> str:
        parsed = urlparse(self.PUBLIC_URL)
        return f"{parsed.scheme}://{parsed.netloc}" if parsed.netloc else ""

    @property
    def public_host(self) -> str:
        """The PUBLIC_URL host name, used to build placeholder addresses."""
        return urlparse(self.PUBLIC_URL).hostname or "localhost"

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        if self.public_origin and self.public_origin not in origins:
            origins.append(self.public_origin)
        return origins

    # Reverse proxies whose X-Forwarded-For is trusted (comma-separated IPs or
    # CIDRs). See the note in app/main.py before widening it.
    TRUSTED_PROXY_CIDRS: str = "127.0.0.1"

    @property
    def trusted_proxy_cidrs_list(self) -> list[str]:
        return [c.strip() for c in self.TRUSTED_PROXY_CIDRS.split(",") if c.strip()]

    # Storage
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_KEY: str = ""
    STORAGE_BUCKET: str = "restaurant-images"

    # Notifications. Every channel is off until its provider is configured.
    EMAIL_ENABLED: bool = False
    # The day-before booking reminder (email, app push, in-app notice). Off by
    # default: it messages real diners.
    RESERVATION_REMINDERS_ENABLED: bool = False
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = ""
    EMAIL_REPLY_TO: str = ""
    EXPO_PUSH_TOKEN: str = ""
    SENDGRID_API_KEY: str = ""

    @property
    def email_from(self) -> str:
        """EMAIL_FROM, or a no-reply address on PUBLIC_URL's host."""
        return self.EMAIL_FROM or f"{self.APP_NAME} <noreply@{self.public_host}>"

    # Twilio (optional): SMS, WhatsApp, voice calls and phone verification.
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""
    # Twilio Verify service for diner phone codes. Empty: the verify endpoints answer 503.
    TWILIO_VERIFY_SERVICE_SID: str = ""
    # Comma-separated E.164 prefixes Verify may text. Each code is a paid SMS and
    # signup is public, so codes go only to the countries you serve.
    PHONE_VERIFY_COUNTRY_PREFIXES: str = "+34"
    TWILIO_WHATSAPP_FROM: str = ""
    # ConversationRelay voice per call language, as "lang=voiceString" pairs separated
    # by commas, e.g. "es-ES=<voice-id>-v4,en-US=<voice-id>-v4".
    # The voice string is Twilio's: ElevenLabs voice id, "-v4" for the model, and an
    # optional "-stability_similarity". Empty means Twilio's default voice for each
    # language; a language with no pair keeps Twilio's default, so an English call
    # never speaks through a Spanish voice.
    VOICE_RELAY_VOICES: str = ""

    @property
    def relay_voices(self) -> dict[str, str]:
        """{language: voice string}. A malformed pair is dropped, never fatal: a typo in
        the environment must not take the phone down."""
        voices: dict[str, str] = {}
        for pair in self.VOICE_RELAY_VOICES.split(","):
            language, _, voice = pair.partition("=")
            if language.strip() and voice.strip():
                voices[language.strip()] = voice.strip()
        return voices

    WHATSAPP_ENABLED: bool = False

    # AI concierge (optional): WhatsApp and voice assistant. Off without a key.
    ANTHROPIC_API_KEY: str = ""
    CONCIERGE_MODEL: str = "claude-sonnet-5-5"
    # Splits a service's tables among the waiters on shift (host board).
    WAITER_ASSIGN_MODEL: str = "claude-haiku-5-5"
    CONCIERGE_MAX_TOKENS: int = 1024
    CONCIERGE_ENABLED: bool = False

    # Demo mode: the /api/v1/demo seed endpoint.
    DEMO_ENABLED: bool = False

    # Restaurant owners signing themselves up at /auth/register. On by default;
    # turn it off if owner accounts are created by a platform admin instead.
    # Diners always sign up; takeaway restaurants have their own signup.
    OWNER_SELF_SIGNUP_ENABLED: bool = True

    # Instance defaults for new restaurants and for dates with no restaurant.
    DEFAULT_TIMEZONE: str = "Europe/Madrid"
    DEFAULT_CURRENCY: str = "EUR"
    DEFAULT_LOCALE: str = "en"
    DEFAULT_COUNTRY: str = "ES"
    # Prefix added to phone numbers typed without one.
    DEFAULT_PHONE_PREFIX: str = "+34"

    # Agent booking: the platform user agent bookings are made under.
    AGENT_PLATFORM_USER_ID: str = "aaaaaaaa-0000-0000-0000-000000000000"


settings = Settings()
