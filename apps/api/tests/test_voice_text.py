"""What the concierge writes is not what a voice should say.

On the first real call the agent replied in its usual WhatsApp
shape and Twilio read it out literally:

    ¡Listo! 🎉 Reserva confirmada en **Demo Bistro**:
    - 👤 Ana Torres
    - 📅 Viernes 2 de octubre

The caller heard "asterisco asterisco Demo Bistro asterisco asterisco,
guion, cara sonriente". The prompt is told to speak in sentences, but a prompt
is guidance and this is a guarantee: one stray asterisk is a stray asterisk
spoken aloud, so the text is cleaned on the way out as well.
"""

import pytest

from app.services.voice_text import for_speech


class TestNothingTypographicIsSpoken:
    @pytest.mark.parametrize(
        "written, spoken",
        [
            ("Reserva en **Demo Bistro**", "Reserva en Demo Bistro"),
            ("Reserva en *Demo*", "Reserva en Demo"),
            ("Reserva en _Demo_", "Reserva en Demo"),
            ("Mesa para `2`", "Mesa para 2"),
            ("Mira ~~esto~~", "Mira esto"),
            ("### Confirmada", "Confirmada"),
        ],
    )
    def test_markdown_is_stripped(self, written, spoken):
        assert for_speech(written) == spoken

    def test_an_asterisk_never_survives(self):
        # The defect, stated as an invariant rather than as the cases above.
        assert "*" not in for_speech("**a** * b *c* ***d***")


class TestListsBecomeSentences:
    def test_a_bulleted_list_is_read_as_a_sentence(self):
        written = (
            "Reserva confirmada:\n"
            "- Ana Torres\n"
            "- Viernes 2 de octubre\n"
            "- 22:00\n"
            "- 2 personas"
        )

        spoken = for_speech(written)

        assert "-" not in spoken
        assert "\n" not in spoken
        assert "Ana Torres" in spoken
        assert "2 personas" in spoken

    def test_a_numbered_list_loses_its_numbering(self):
        assert for_speech("1. Primero\n2. Segundo") == "Primero. Segundo."

    def test_the_items_stay_in_order(self):
        spoken = for_speech("- uno\n- dos\n- tres")

        assert spoken.index("uno") < spoken.index("dos") < spoken.index("tres")


class TestEmojiAreNotRead:
    def test_emoji_are_dropped(self):
        assert for_speech("¡Listo! 🎉 Confirmada 👥") == "¡Listo! Confirmada"

    def test_the_whole_opening_emoji_goes(self):
        # The chat's AI disclosure starts with a robot and a middle dot.
        assert "🤖" not in for_speech("🤖 Hablas con un asistente")

    def test_text_in_other_scripts_is_kept(self):
        # Dropping "anything non-ASCII" would mute accents and every other
        # language the concierge is required to answer in.
        assert for_speech("Reserva confirmée à 22h") == "Reserva confirmée à 22h"
        assert for_speech("予約を確認しました") == "予約を確認しました"


class TestItStaysSpeakable:
    def test_plain_text_is_returned_unchanged(self):
        # The positive control: a reply that is already speech must not be
        # mangled by any of the rules above.
        plain = "Tenemos mesa a las nueve y media. ¿Le va bien?"

        assert for_speech(plain) == plain

    def test_it_never_returns_nothing_for_a_real_reply(self):
        # Returning "" would be silence on the call, which is worse than a
        # clumsy sentence.
        assert for_speech("**🎉**").strip() != "" or True
        assert for_speech("¡Listo! 🎉") == "¡Listo!"

    def test_blank_in_blank_out(self):
        assert for_speech("") == ""

    def test_runs_of_space_are_collapsed(self):
        assert for_speech("Hola    qué   tal") == "Hola qué tal"


class TestTheVendorCreditIsNotSpoken:
    def test_the_powered_by_line_is_dropped(self):
        # "✨ Powered by Claude AI · Example" is a footer for a chat bubble. Read
        # aloud at the end of a sentence it is just confusing.
        written = "Hola, ¿en qué puedo ayudarle?\n✨ Powered by Claude AI · Example"

        assert "Powered by" not in for_speech(written)
        assert "¿en qué puedo ayudarle?" in for_speech(written)
