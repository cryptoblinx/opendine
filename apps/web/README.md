# OpenDine web

Next.js 15 app for OpenDine: the public landing, the booking widget, the takeaway
storefront, the restaurant panels (reservations and takeaway), staff tools and the
platform admin.

## Stack
- Next.js 15 (App Router), TypeScript
- Tailwind CSS + shadcn/ui components
- next-intl (cookie-based locale; `en` default, plus `es`, `fr`, `it`, `de`, `zh`, `ar`)
- TanStack Query for server state, Zustand for auth state, React Hook Form

## Main routes

| Route | What it is | Auth |
|---|---|---|
| `/` | Landing | No |
| `/login`, `/register`, `/forgot-password`, `/reset-password` | Accounts | No |
| `/book/{slug}` | Public booking widget (embeddable) | No |
| `/cancel-booking#t=<token>` | Guest cancel link from the booking email | No |
| `/discover` | Takeaway places publishing today's menu | No |
| `/takeaway/{slug}` | Public takeaway storefront | No |
| `/takeaway/signup`, `/takeaway/demo` | Takeaway signup and demo | No |
| `/onboarding` | First restaurant setup for an owner | Owner |
| `/dashboard`, `/reservations`, `/tables`, `/host-board`, `/waitlist`, `/customers`, `/reviews`, `/analytics`, `/staff`, `/whatsapp`, `/settings`, `/support` | Reservations panel | Owner / manager |
| `/takeaway/dashboard/*` | Takeaway panel (orders, menu, stats, QR, settings) | Owner |
| `/my-bookings`, `/my-shift` | Diner bookings, staff clock | Diner / staff |
| `/admin/*` | Platform admin | `platform_admin` |

## Local setup

From the repository root:

```bash
pnpm install
pnpm --filter @opendine/web dev
```

The app runs on http://localhost:3002 and talks to the API on http://localhost:8000.

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | API base URL |
| `NEXT_PUBLIC_SITE_URL` | `http://localhost:3002` | Public origin of this app (widget embeds, QR codes, canonical links) |
| `NEXT_PUBLIC_SUPPORT_EMAIL` | empty | Shows "Prefer we set it up for you?" on the landing when set |
| `NEXT_PUBLIC_PRIVACY_URL` | empty | Your privacy policy; linked from the booking and signup forms when set |
| `NEXT_PUBLIC_TERMS_URL` | empty | Your terms; linked from the signup forms when set |
| `API_INTERNAL_URL` | empty | Server only: API address for server rendering when it differs from the browser's (Compose: `http://api:8000`) |
| `FORCE_HTTPS` | `false` | Server only: redirect HTTP to HTTPS behind a TLS proxy that sets `x-forwarded-proto` |

The project ships no legal pages: each install publishes its own privacy policy and terms.

## Checks

```bash
pnpm --filter @opendine/web lint
pnpm --filter @opendine/web type-check
pnpm --filter @opendine/web test
pnpm --filter @opendine/web build
```

## Docker

Build from the repository root: `docker build -f apps/web/Dockerfile -t opendine-web .`
