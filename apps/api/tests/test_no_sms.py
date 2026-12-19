"""The platform talks to diners on WhatsApp. It does not send SMS.

The notification service tried SMS first and WhatsApp second — a leftover from
before WhatsApp existed, never discussed and never wanted. It had been failing
on every single booking since TWILIO_FROM_NUMBER was left unset, silently,
because the call site swallows the exception.

Not free, either: Twilio charges a failed-message-processing-fee per attempt,
so the account was paying for messages nobody received and nobody asked for.

Removed rather than fixed. Setting the missing variable would have started
delivering SMS that were never wanted in the first place.
"""

from pathlib import Path

NOTIFICATIONS = (
    Path(__file__).resolve().parents[1] / "app" / "services" / "notification_service.py"
)


class TestNothingSendsAnSms:
    def test_the_notification_service_does_not_reach_for_sms(self):
        source = NOTIFICATIONS.read_text(encoding="utf-8")

        assert "sms_service" not in source
        assert "sms_reservation" not in source

    def test_no_module_calls_the_sms_helpers(self):
        app = Path(__file__).resolve().parents[1] / "app"
        offenders = [
            str(p.relative_to(app))
            for p in app.rglob("*.py")
            if "__pycache__" not in str(p)
            and p.name != "sms_service.py"
            and "sms_reservation" in p.read_text(encoding="utf-8")
        ]

        assert offenders == [], f"SMS still sent from: {offenders}"

    def test_whatsapp_is_still_how_a_diner_is_told(self):
        # The positive control: removing SMS must not have removed the channel
        # that actually works.
        source = NOTIFICATIONS.read_text(encoding="utf-8")

        assert "whatsapp_reservation_confirmed" in source
        assert "whatsapp_reservation_cancelled" in source
