# Cerridwen staff console

React + Vite + MUI SPA for Cerridwen Spiritual Healing Academy operations.

## Setup

```bash
cp .env.example .env
npm install
npm run dev
```

Requires the API on `VITE_API_BASE_URL` (default `http://127.0.0.1:8000`) with:

- `AUTH_MODE=test`
- `ENVIRONMENT=local`

Use **First-time local bootstrap** on `/login` to create a staff user, then sign in with that email.

## Scripts

- `npm run dev` — Vite dev server (port 5173)
- `npm run build` — production build
- `npm test` — Vitest unit tests
