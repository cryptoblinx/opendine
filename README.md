<p align="center"><img src="docs/assets/banner.png" alt="OpenDine: bookings, waitlist and takeaway for restaurants. Self-hosted, open source." width="100%"></p>

# OpenDine

OpenDine is a self-hosted system for running a restaurant's bookings and takeaway orders. It has three parts: an API (FastAPI + PostgreSQL), a web app for staff and guests (Next.js), and a mobile app for diners (Expo). It started life as a production app and was cleaned up to be published as a starting point you can run, change and build on.

[Español más abajo](#español)

> Prefer we set it up for you? Write to [info@auramediaconsulting.es](mailto:info@auramediaconsulting.es).

## Features

- **Reservations**: online booking, availability by party size and opening hours, confirmation and cancellation links.
- **Availability engine**: turn length by party size, table combinations, zones (indoor, terrace, bar...).
- **Tables and sessions**: floor plan, seat walk-ins, open and close table sessions.
- **Waitlist**: guests join when a slot is full and get notified when a table opens.
- **Groups**: larger bookings with their own flow.
- **Takeaway**: menu, online orders, a QR code for the counter, pay on pickup, order board for the kitchen.
- **Dashboard and stats**: covers, no-shows, busiest hours, takeaway revenue.
- **Guest profiles**: visit history, notes and preferences.
- **Host board**: live service view; splits tables among the waiters on shift (by rule, or with AI if you add a key).
- **Reviews** after a visit.
- **Daily menu** published from the dashboard.
- **Staff clock-in** with corrections and a read-only access link for labour inspections.
- **Multi-location admin**: a platform admin approves restaurants, manages users and sees metrics.
- **Public directory** of restaurants, and **guest booking without an account**.
- **Agent API + MCP server** so AI assistants can check availability and book (see `packages/opendine-mcp`).
- **Mobile app** for diners (iOS/Android via Expo).
- **7 languages** in the web app: English, Spanish, French, German, Italian, Chinese and Arabic.

## Quick start with Docker

You need Docker with Compose.

```bash
git clone https://github.com/cryptoblinx/opendine.git
cd opendine
cp .env.example .env
docker compose up --build
```

Then open:

- Web: http://localhost:3000
- API: http://localhost:8000 (health check at `/health`; interactive docs at `/docs` when `DEBUG=true`)

The first start creates the database schema and loads fictional demo data: one admin (`admin@example.com`), one owner (`owner@example.com`) with a sit-down restaurant and a takeaway, and three diners (`diner1@example.com` to `diner3@example.com`). Their passwords are generated at random and printed once in the API log:

```bash
docker compose logs api | grep SEED_
```

To choose them yourself, set `SEED_ADMIN_PASSWORD`, `SEED_OWNER_PASSWORD` and `SEED_DINER_PASSWORD` in `.env` before the first start. Set `SEED_DEMO_DATA=false` to start empty.

If a port is taken, change `WEB_PORT`, `API_PORT` or `POSTGRES_PORT` in `.env`. To stop and delete everything, including the database: `docker compose down -v`.

Before putting it on the internet, at least: set a random `SECRET_KEY`, set `ENVIRONMENT=production`, change `POSTGRES_PASSWORD`, set `PUBLIC_URL`, `API_URL` and the `NEXT_PUBLIC_*` values to your real addresses, and put it behind HTTPS.

## Local development

Requirements: Python 3.12, Node.js 20, pnpm 9, and Docker (only for PostgreSQL).

```bash
# 1. Database
cp .env.example .env
docker compose up -d postgres

# 2. API (http://localhost:8000)
cd apps/api
cp .env.example .env          # check DATABASE_URL matches POSTGRES_PASSWORD
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed        # optional demo data
uvicorn app.main:app --reload --port 8000

# 3. Web (http://localhost:3002), from the repository root in another terminal
pnpm install
cp apps/web/.env.example apps/web/.env.local
pnpm dev:web

# 4. Mobile (optional)
cp apps/mobile/.env.example apps/mobile/.env
pnpm dev:mobile
```

Checks:

```bash
cd apps/api && ruff check . && pytest tests/ -q     # needs the database running
pnpm --filter @opendine/web lint
pnpm --filter @opendine/web type-check
pnpm --filter @opendine/web test
pnpm --filter @opendine/mobile type-check
```

## Project layout

```
apps/api       FastAPI backend, Alembic migrations, seed scripts
apps/web       Next.js app: dashboard, takeaway, booking pages, admin
apps/mobile    Expo app for diners
packages/types Shared TypeScript types
packages/opendine-mcp  MCP server for AI assistants
```

## Optional integrations

All of these are off until you add their keys to `.env`. Without them the app works; the related feature simply stays hidden or answers "not configured".

| Integration | What it adds | Settings |
|---|---|---|
| Anthropic | WhatsApp/voice concierge, AI table split on the host board | `ANTHROPIC_API_KEY`, `CONCIERGE_ENABLED` |
| WhatsApp (via Twilio) | Guests book and manage bookings by WhatsApp chat | `WHATSAPP_ENABLED`, `TWILIO_WHATSAPP_FROM` |
| Twilio | SMS, phone calls, phone-number verification | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `TWILIO_VERIFY_SERVICE_SID` |
| Email (Resend or SendGrid) | Confirmations, reminders, password reset | `EMAIL_ENABLED`, `RESEND_API_KEY` or `SENDGRID_API_KEY`, `EMAIL_FROM` |
| Expo push | Push notifications in the mobile app | `EXPO_PUBLIC_EAS_PROJECT_ID` (mobile) |

The full list of settings, with comments, is in `.env.example` and `apps/api/app/core/config.py`.

## License

OpenDine is released under the [Functional Source License 1.1, Apache 2.0 future license](LICENSE) (FSL-1.1-ALv2). In short: you can use, change and self-host it for any purpose except offering it to others as a competing commercial product or service. Each release becomes Apache 2.0 two years after it is published. Read the [LICENSE](LICENSE) file for the exact terms.

Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see [SECURITY.md](SECURITY.md).

---

## Español

OpenDine es un sistema autoalojado para gestionar las reservas y los pedidos para llevar de un restaurante. Tiene tres partes: una API (FastAPI + PostgreSQL), una aplicación web para el personal y los clientes (Next.js) y una app móvil para comensales (Expo). Nació como una aplicación en producción y se ha limpiado para publicarla como punto de partida que puedes ejecutar, modificar y ampliar.

> ¿Prefieres que te lo montemos? Escríbenos a [info@auramediaconsulting.es](mailto:info@auramediaconsulting.es).

### Funciones

- **Reservas**: reserva online, disponibilidad según comensales y horario, enlaces de confirmación y cancelación.
- **Motor de disponibilidad**: duración del turno según el grupo, combinación de mesas, zonas (interior, terraza, barra...).
- **Mesas y sesiones**: plano de sala, clientes sin reserva, abrir y cerrar mesas.
- **Lista de espera**: el cliente se apunta cuando no hay hueco y recibe aviso cuando se libera una mesa.
- **Grupos**: reservas grandes con su propio flujo.
- **Para llevar**: carta, pedidos online, código QR para el mostrador, pago al recoger y panel de pedidos para cocina.
- **Panel y estadísticas**: cubiertos, no presentados, horas punta, ingresos de para llevar.
- **Fichas de cliente**: historial de visitas, notas y preferencias.
- **Tablero de sala**: vista del servicio en directo; reparte las mesas entre los camareros del turno (por regla o con IA si añades una clave).
- **Reseñas** después de la visita.
- **Menú del día** publicado desde el panel.
- **Fichaje del personal** con correcciones y un enlace de solo lectura para la inspección de trabajo.
- **Administración multi-local**: un administrador aprueba restaurantes, gestiona usuarios y ve métricas.
- **Directorio público** de restaurantes y **reserva sin cuenta**.
- **API para agentes + servidor MCP** para que asistentes de IA consulten disponibilidad y reserven (ver `packages/opendine-mcp`).
- **App móvil** para comensales (iOS/Android con Expo).
- **7 idiomas** en la web: inglés, español, francés, alemán, italiano, chino y árabe.

### Arranque rápido con Docker

Necesitas Docker con Compose.

```bash
git clone https://github.com/cryptoblinx/opendine.git
cd opendine
cp .env.example .env
docker compose up --build
```

Después abre:

- Web: http://localhost:3000
- API: http://localhost:8000 (comprobación en `/health`; documentación interactiva en `/docs` con `DEBUG=true`)

El primer arranque crea el esquema de la base de datos y carga datos de prueba ficticios: un administrador (`admin@example.com`), un propietario (`owner@example.com`) con un restaurante de sala y uno para llevar, y tres comensales (`diner1@example.com` a `diner3@example.com`). Las contraseñas se generan al azar y se muestran una sola vez en el registro de la API:

```bash
docker compose logs api | grep SEED_
```

Para elegirlas tú, define `SEED_ADMIN_PASSWORD`, `SEED_OWNER_PASSWORD` y `SEED_DINER_PASSWORD` en `.env` antes del primer arranque. Con `SEED_DEMO_DATA=false` empieza vacío.

Si un puerto está ocupado, cambia `WEB_PORT`, `API_PORT` o `POSTGRES_PORT` en `.env`. Para pararlo y borrarlo todo, base de datos incluida: `docker compose down -v`.

Antes de publicarlo en internet, como mínimo: pon un `SECRET_KEY` aleatorio, `ENVIRONMENT=production`, cambia `POSTGRES_PASSWORD`, ajusta `PUBLIC_URL`, `API_URL` y los valores `NEXT_PUBLIC_*` a tus direcciones reales, y sírvelo con HTTPS.

### Desarrollo local

Requisitos: Python 3.12, Node.js 20, pnpm 9 y Docker (solo para PostgreSQL). Los pasos son los de la sección [Local development](#local-development): base de datos con `docker compose up -d postgres`, API con `pip install -r requirements.txt`, `alembic upgrade head` y `uvicorn`, y web con `pnpm install` y `pnpm dev:web` (http://localhost:3002).

### Integraciones opcionales

Todas están apagadas hasta que añades sus claves en `.env`. Sin ellas la aplicación funciona; la función correspondiente queda oculta o responde "no configurado".

| Integración | Qué añade | Variables |
|---|---|---|
| Anthropic | Conserje por WhatsApp/voz, reparto de mesas con IA en el tablero | `ANTHROPIC_API_KEY`, `CONCIERGE_ENABLED` |
| WhatsApp (con Twilio) | Los clientes reservan y gestionan su reserva por WhatsApp | `WHATSAPP_ENABLED`, `TWILIO_WHATSAPP_FROM` |
| Twilio | SMS, llamadas, verificación de teléfono | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `TWILIO_VERIFY_SERVICE_SID` |
| Email (Resend o SendGrid) | Confirmaciones, recordatorios, cambio de contraseña | `EMAIL_ENABLED`, `RESEND_API_KEY` o `SENDGRID_API_KEY`, `EMAIL_FROM` |
| Push de Expo | Notificaciones en la app móvil | `EXPO_PUBLIC_EAS_PROJECT_ID` (móvil) |

### Licencia

OpenDine se publica con la [Functional Source License 1.1 con licencia futura Apache 2.0](LICENSE) (FSL-1.1-ALv2). En resumen: puedes usarlo, modificarlo y alojarlo tú mismo para cualquier fin salvo ofrecerlo a terceros como producto o servicio comercial que compita con él. Cada versión pasa a Apache 2.0 dos años después de publicarse. El texto que vale es el del archivo [LICENSE](LICENSE).

Las contribuciones son bienvenidas: mira [CONTRIBUTING.md](CONTRIBUTING.md). Para avisar de un problema de seguridad, mira [SECURITY.md](SECURITY.md).
