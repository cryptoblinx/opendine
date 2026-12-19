from unittest.mock import MagicMock, patch
from app.services.notification_service import _send_expo_push


def test_send_expo_push_posts_to_expo():
    token = "ExponentPushToken[abc123]"
    with patch("httpx.post") as mock_post:
        mock_post.return_value = MagicMock(status_code=200)
        _send_expo_push(
            token,
            "Reserva confirmada",
            "Table for 2 on 28/05",
            {"reservation_id": "r1"},
        )
        mock_post.assert_called_once()
        call_kwargs = mock_post.call_args
        payload = call_kwargs.kwargs.get("json") or call_kwargs.args[1]
        assert payload["to"] == token
        assert payload["title"] == "Reserva confirmada"
        assert payload["sound"] == "default"


def test_send_expo_push_swallows_exceptions():
    """Push failures must never raise — they are best-effort."""
    with patch("httpx.post", side_effect=Exception("network error")):
        # Should not raise
        _send_expo_push("ExponentPushToken[x]", "title", "body", {})
