# OpenDine mobile (diner app)

Expo React Native app for diners:

- sign up, sign in, sign out (session kept in SecureStore)
- browse restaurants, filter by city, search by name
- restaurant page with hours, photos, reviews and live availability
- book a table, see and cancel your bookings, edit notes
- join a waitlist and cancel the request
- rate a past visit
- English and Spanish UI (follows the device language)

## Stack

Expo SDK 52 with Expo Router, React Native 0.76, TypeScript, React Query, Zustand, Expo SecureStore.
Shared types come from `@opendine/types` (`packages/types`).

## Routes

| Route | Purpose |
|---|---|
| `/(auth)/welcome` | Welcome screen |
| `/(auth)/login` | Sign in |
| `/(auth)/register` | Sign up |
| `/(tabs)/discover` | Restaurant list |
| `/(tabs)/reservations` | Bookings and waitlist |
| `/(tabs)/profile` | Profile and sign out |
| `/restaurant/[id]` | Restaurant page, availability, waitlist |
| `/booking/[restaurantId]` | Booking confirmation |
| `/reservation/[id]` | Booking detail, notes, cancel |

## Configuration

Copy `.env.example` to `.env`:

```bash
EXPO_PUBLIC_API_URL=http://localhost:8000
EXPO_PUBLIC_EAS_PROJECT_ID=
```

On a physical device, `EXPO_PUBLIC_API_URL` must be an address the phone can reach (your computer's LAN IP, not `localhost`).

Push notifications are optional. They stay off until you set `EXPO_PUBLIC_EAS_PROJECT_ID` (create a project with `eas init`). Before building for the stores, change `ios.bundleIdentifier` and `android.package` in `app.json` from `com.example.opendine` to your own ids.

## Run

From the repository root:

```bash
pnpm install
pnpm --filter @opendine/mobile start
```

## Checks

```bash
pnpm --filter @opendine/mobile type-check
pnpm --filter @opendine/mobile lint
```
