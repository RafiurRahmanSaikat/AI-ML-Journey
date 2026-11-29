# RRS School Frontend

Modern Next.js frontend for the Django school management backend. This project intentionally uses JavaScript and JSX only.

## Setup

```bash
corepack enable
pnpm install
cp .env.example .env.local
pnpm dev
```

Run Django separately:

```bash
cd ../rrs_school_v2
.venv/bin/python manage.py runserver 0.0.0.0:8000
```

Open `http://localhost:3000`. Next.js proxies `/backend/*` to Django, so browser cookies and CSRF requests stay on the frontend origin. The default backend target is `http://0.0.0.0:8000`; override it with `DJANGO_BACKEND_URL`.

Use the seeded account `admin` / `password123` when the database has been seeded. The dashboard, Students, and Exams pages now load live data from Django.

## Structure

- `app/` - App Router pages and layouts
- `components/` - reusable layout and UI components
- `lib/` - API client and navigation configuration
- `docs/API.md` - frontend/backend API contract

The initial shell is intentionally backend-compatible without duplicating Django business logic. Migrate each page to JSON endpoints as those endpoints are added.
