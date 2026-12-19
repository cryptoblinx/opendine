"""Turn a concierge reply into something a voice can say.

The concierge writes for WhatsApp: bold with asterisks, bulleted lists, emoji.
Read aloud by Twilio that becomes "asterisk asterisk Demo Bistro asterisk
asterisk, dash, smiling face" — which is what the first real caller heard.

The voice prompt also asks the model to speak in sentences, and most of the
time it will. This is the half that does not depend on it behaving: a prompt is
guidance, and one stray asterisk is one asterisk spoken out loud.
"""

from __future__ import annotations

import re
import unicodedata

# Emoji and pictographs, by Unicode category rather than by code-point ranges:
# "So" is Symbol, other. Keeping to categories is what lets accents, CJK and
# every other script the concierge must answer in pass through untouched.
_PICTOGRAPH_CATEGORIES = {"So", "Cf"}

_VENDOR_CREDIT = re.compile(r"^.*Powered by Claude AI.*$", re.MULTILINE)
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*", re.MULTILINE)
_BULLET = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+", re.MULTILINE)
_BOLD_ITALIC = re.compile(r"(\*{1,3}|_{1,3}|~~|`)")
_SPACE_RUN = re.compile(r"[ \t]{2,}")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:!?])")
_REPEATED_STOP = re.compile(r"\.\s*\.(\s*\.)*")


def _drop_pictographs(text: str) -> str:
    """Remove emoji and invisible formatting, keep every writing system."""
    return "".join(
        ch
        for ch in text
        if unicodedata.category(ch) not in _PICTOGRAPH_CATEGORIES
        and ch not in "·"  # the middle dot the chat uses as a separator
    )


def for_speech(text: str) -> str:
    """Render a written reply as one speakable paragraph."""
    if not text:
        return ""

    text = _VENDOR_CREDIT.sub("", text)
    text = _HEADING.sub("", text)

    lines = [
        stripped
        for raw in text.splitlines()
        if (stripped := _BULLET.sub("", raw).strip())
    ]

    # A list item is a sentence when spoken, so each gains a full stop before
    # the lines are joined — otherwise they run together into one breathless
    # phrase. A reply that is already a single line is left exactly as it is:
    # the stop is there to separate items, not to punctuate for the author.
    if len(lines) > 1:
        lines = [
            line if line.endswith((".", "!", "?", ":", ";", "…")) else line + "."
            for line in lines
        ]

    text = " ".join(lines)
    text = _BOLD_ITALIC.sub("", text)
    text = _drop_pictographs(text)

    text = _SPACE_RUN.sub(" ", text)
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    # A line that already ended in ":" then gained one is read as a stumble.
    text = text.replace(":.", ":").replace("!.", "!").replace("?.", "?")
    text = _REPEATED_STOP.sub(".", text)

    return text.strip()
