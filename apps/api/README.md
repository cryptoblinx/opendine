# OpenDine API

FastAPI backend for OpenDine: reservations, tables, waitlist, takeaway orders,
guest profiles, host board, staff time records and an optional AI concierge.

## Stack

FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL, Pydantic v2, python-jose (JWT),
passlib/bcrypt.

## Layout

```
app/
  core/       settings, database, security, phone and time helpers
  models/     SQLAlchemy models
  schemas/    Pydantic request/response schemas
  routers/    API routes
  services/   business logic
alembic/      migrations (0001 is the baseline)
scripts/      seed data (python -m scripts.seed)
bin/          admin helpers (seed_admin.py, create_agent_key.py)
tests/        pytest suite (SQLite in memory, no services needed)
```

## Run locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg://opendine:opendine@localhost:5432/opendine
alembic upgrade head
python -m scripts.seed        # optional fake demo data
uvicorn app.main:app --reload --port 8000
```

With no other environment variables the API starts with every optional
integration off.

## Main settings

| Variable | Default | What it does |
|---|---|---|
| `DATABASE_URL` | local Postgres | Database connection |
| `SECRET_KEY` | dev placeholder | JWT signing key; required in production |
| `PUBLIC_URL` | `http://localhost:3002` | Web app URL used in every link the API sends |
| `API_URL` | `http://localhost:8000` | Public URL of this API (webhooks) |
| `SUPPORT_EMAIL` | `support@example.com` | Contact address shown to users |
| `APP_NAME` | `OpenDine` | Name used in titles and messages |
| `CORS_ORIGINS` | localhost | Extra allowed origins; `PUBLIC_URL` is always allowed |
| `DEFAULT_TIMEZONE`, `DEFAULT_CURRENCY`, `DEFAULT_LOCALE`, `DEFAULT_COUNTRY`, `DEFAULT_PHONE_PREFIX` | `Europe/Madrid`, `EUR`, `en`, `ES`, `+34` | Defaults for new restaurants |
| `TRUSTED_PROXY_CIDRS` | `127.0.0.1` | Proxies whose `X-Forwarded-For` is trusted |
| `PLACEHOLDER_EMAIL_DOMAIN` | `placeholder.example.com` | Domain of guest/WhatsApp placeholder accounts |
| `OWNER_SELF_SIGNUP_ENABLED` | `true` | Owners may sign up at `/auth/register` |
| `DEMO_ENABLED` | `false` | Enables `/api/v1/demo/*` |

Optional integrations, off until configured:

- Email: `EMAIL_ENABLED`, `RESEND_API_KEY`, `EMAIL_FROM`
- AI concierge (WhatsApp and voice) and AI table split: `ANTHROPIC_API_KEY`, `CONCIERGE_ENABLED`
- Twilio (WhatsApp, SMS, voice, phone verification): `TWILIO_*`, `WHATSAPP_ENABLED`
- Day-before reminders: `RESERVATION_REMINDERS_ENABLED`

Takeaway orders are paid in person on pickup; no payment processor is wired in.

## Tests

```bash
pytest
ruff check app tests scripts bin
```
