# RRS School Backend API Contract

The Next.js app uses the Django server as the source of truth for authentication, permissions, academic rules, grading, promotion, identifiers, and exports.

## Base URL and authentication

The browser-facing API base is `/backend`. Next.js rewrites this prefix to `DJANGO_BACKEND_URL` (default `http://0.0.0.0:8000`). Requests use Django session cookies. Login must establish the session before protected requests. Send the `csrftoken` cookie value as `X-CSRFToken` for every non-GET request and include credentials.

The frontend helper in `lib/api.js` centralizes this behavior:

```js
import { apiFetch } from "@/lib/api";
const data = await apiFetch("/api/students/?session=2026");
```

## Live JSON endpoints

These endpoints are implemented in `rrs_school_v2/school/api.py` and are consumed by the frontend:

| Endpoint | Method | Purpose |
|---|---:|---|
| `/backend/api/auth/csrf/` | GET | Establish a CSRF cookie |
| `/backend/api/auth/login/` | POST | Start a Django session with `{ "username", "password" }` |
| `/backend/api/auth/logout/` | POST | End the current session |
| `/backend/api/me/` | GET | Current user, school config, and sessions |
| `/backend/api/dashboard/` | GET | Live stats, class enrollment, and exam mark progress |
| `/backend/api/students/` | GET | Roll-sorted active enrollments; supports `q`, `school_class`, `section`, `group`, `page`, `page_size` |
| `/backend/api/exams/` | GET | Newest-first exams for the active session |

Protected endpoints return Django’s login redirect when no session exists. The frontend login page calls the CSRF endpoint first, then posts JSON credentials.

## Existing Django routes

The current backend routes are HTML form endpoints. They are useful for navigation and exports, but JSON endpoints should be added before each page is migrated:

| Area | Routes |
|---|---|
| Auth | `POST /login/`, `POST /logout/` |
| Dashboard | `GET /` |
| Students | `GET /students/`, `POST /students/add/`, `GET /students/<id>/`, `POST /students/<id>/edit/`, `POST /students/<id>/delete/` |
| Student import/export | `POST /students/import/`, `GET /students/export/`, `GET /import-template/student.csv` |
| Promotion | `POST /students/promote/` |
| Teachers | `GET /teachers/`, `POST /teachers/add/`, `POST /teachers/<id>/edit/`, `POST /teachers/<id>/delete/` |
| Exams | `GET /exams/`, `POST /exams/add/`, `POST /exams/<id>/edit/`, `POST /exams/<id>/publish/` |
| Marks | `GET /marks/`, `GET /marks/<exam_id>/`, `GET /marks/<exam_id>/data/`, `POST /marks/<exam_id>/save/` |
| Results | `GET /results/`, `GET /results/<exam_id>/`, `GET /results/<exam_id>/student/<student_id>/` |
| Result exports | `GET /results/<exam_id>/export/pdf/`, `GET /results/<exam_id>/export/xlsx/`, `GET /results/<exam_id>/export/csv/` |
| Documents | `GET /documents/`, `GET /documents/students.json`, `GET /documents/<kind>/` |
| Document exports | `GET /documents/<kind>/export/pdf/`, `GET /documents/<kind>/export/xlsx/`, `GET /documents/<kind>/export/csv/` |
| Configuration | `/setup/settings/`, `/setup/sessions/`, `/setup/classes/`, `/setup/subjects/`, `/setup/curriculum/`, `/setup/document-templates/` |

## Recommended JSON endpoints

Add these endpoints under `/api/` while preserving the existing server-rendered routes:

### `GET /api/me/`

Returns the current user, role, permissions, active session, and school configuration.

```json
{
  "user": { "id": 1, "username": "admin", "name": "Admin", "role": "manager" },
  "permissions": ["students:write", "marks:write"],
  "school": { "name": "RRS High School", "eiin": "123456", "logo": null },
  "active_session": { "id": 2, "name": "2026" }
}
```

### `GET /api/students/`

Query parameters: `session`, `class`, `section`, `group`, `search`, `page`, `page_size`.

```json
{ "count": 1248, "next": null, "previous": null, "results": [
  { "id": 1, "student_id": "RRS-0001", "roll": 1, "name": "Student Name", "class_name": "8", "section": "A", "group": "Science", "status": "active" }
] }
```

### `GET /api/exams/`

Returns newest exams first. Query by `session`, `class`, and `published`.

### `GET /api/marks/{exam_id}/grid/`

Returns the sheet schema and students sorted by numeric roll:

```json
{
  "exam": { "id": 4, "name": "Annual Examination", "session": "2026" },
  "filters": { "sections": ["A", "B"], "groups": ["Science", "Commerce"] },
  "columns": [{ "subject_id": 3, "subject": "Physics", "component": "CQ", "full_mark": 40 }],
  "students": [{ "enrollment_id": 8, "roll": 1, "student_id": "RRS-0001", "name": "Student Name", "marks": {} }]
}
```

### `POST /api/marks/{exam_id}/save/`

```json
{ "marks": [{ "enrollment_id": 8, "subject_id": 3, "component": "CQ", "value": 35, "absent": false }] }
```

Returns `{ "saved": 1, "errors": [] }`. Backend validation rejects values above the component full mark.

### `GET /api/results/{exam_id}/`

Supports `section`, `group`, `search`, `page`, and `page_size`. Returns component marks, subject totals, grades, GPA, merit, and result status.

### `GET /api/config/`

Returns school configuration, sessions, classes, sections, groups, subjects, grading scale, and document templates. The UI should use this response for cascading filters and should not duplicate academic rules.

## Export behavior

Exports are generated by Django and streamed as downloads. The frontend must use the returned URL directly rather than recreating PDF/XLSX/CSV logic in the browser. Use `exportUrl()` from `lib/api.js`.

## Error shape

JSON endpoints should return:

```json
{ "detail": "Human-readable error", "errors": { "field": ["Validation message"] } }
```

Use HTTP `401` for an unauthenticated request, `403` for insufficient permissions, `404` for missing records, and `422` for validation errors.
