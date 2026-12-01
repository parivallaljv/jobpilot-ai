# Login / session

**Purpose:** protect the single-user app with one password.

## UI
- Password field + "Sign in". Inline error on wrong password. No registration, no "forgot password".
- Token stored client-side; sign-out clears it.

## API
- `POST /auth/login` `{ "password": string }` → `{ "access_token", "token_type": "bearer" }` (valid 7 days). `401` wrong password.
- `GET /auth/me` → `{ "id", "name" }` (use to check the session on load).

## Rules
- Any `401` anywhere redirects to login. After login go to the dashboard.
