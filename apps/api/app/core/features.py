"""Optional features: on when their provider is configured, off otherwise."""

from app.core.config import settings


def ai_configured() -> bool:
    """May the AI (WhatsApp assistant, voice calls, AI table split) run?

    Only when an Anthropic API key is set. Without one, WhatsApp answers with a
    pointer to the booking page and voice calls are not answered by the AI.
    """
    return bool(settings.ANTHROPIC_API_KEY)
