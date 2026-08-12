# HabotConnect Python Backend Assessment

## Overview

This repository contains a production-oriented Django + Django REST Framework backend for the HabotConnect LSA booking workflow. It covers normalized data modeling, overlap-safe booking creation, skill-based LSA search, idempotent payment webhooks, resilient third-party integration, automated tests, and CI.

## Why Django + DRF

Django is the better fit for this scope than Flask because it gives the project a mature ORM, first-class migration support, built-in transaction management, and a well-supported serialization layer through DRF. That combination reduces schema drift risk and speeds up delivery for relational workflows like bookings and payments.

Flask is lighter, but for a backend assessment that needs booking integrity, webhook idempotency, and query optimization, Django's batteries-included stack is the safer production choice.

## Project Structure

- `habotconnect/` project settings and root URL routing.
- `bookings/` domain app with models, serializers, services, views, and logging helpers.
- `bookings/tests/` pytest coverage for API and service behavior.
- `bookings/migrations/` generated schema migration.
- `.github/workflows/ci.yml` continuous integration pipeline.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py runserver
```

Run the tests and lint checks with:

```bash
pytest -q
black --check .
flake8 .
```

## API Specification

### `POST /api/v1/bookings/`

Creates a booking request in `PENDING` status after validating the payload and checking for overlapping sessions inside an atomic transaction.

Request example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/bookings/ \
  -H "Content-Type: application/json" \
  -d '{
    "parent_id": 1,
    "lsa_profile_id": 2,
    "start_time": "2026-08-11T09:00:00Z",
    "end_time": "2026-08-11T10:00:00Z",
    "notes": "Weekly reading session"
  }'
```

Expected responses:

- `201 Created` on success.
- `409 Conflict` when the LSA already has an overlapping `PENDING` or `CONFIRMED` booking.
- `400 Bad Request` for malformed or incomplete payloads.

### `GET /api/v1/lsas/search/`

Searches available LSAs by skills and optional availability window without N+1 query expansion.

Example:

```bash
curl "http://127.0.0.1:8000/api/v1/lsas/search/?skills=math,reading&available_from=2026-08-11T09:00:00Z&available_to=2026-08-11T10:00:00Z"
```

Expected responses:

- `200 OK` with `results` and `count`.
- `400 Bad Request` when the query parameters are semantically invalid.

### `POST /api/v1/payments/webhook/`

Processes payment success/failure callbacks, applies idempotency via `event_id`, and transitions the linked booking to `CONFIRMED` or `FAILED`.

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/payments/webhook/ \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "evt_123",
    "transaction_id": "txn_123",
    "booking_id": 1,
    "provider": "mockpay",
    "status": "SUCCEEDED",
    "payload_signature": "sig_abc"
  }'
```

Expected responses:

- `200 OK` on success or duplicate event replay.
- `422 Unprocessable Entity` for semantically invalid webhook payloads.

## Entity Relationship Model

- `Parent` owns booking requests.
- `LSAProfile` represents the support assistant and has many skills.
- `Skill` is normalized so skill search stays index-friendly.
- `BookingRequest` links a `Parent` and an `LSAProfile` with start/end timestamps and a state machine.
- `Payment` links back to `BookingRequest` and stores gateway event and transaction identifiers for idempotency.

Recommended production database: PostgreSQL.

Key constraints and indexes:

- Unique emails for parents and LSAs.
- Unique `Skill.slug` and `Skill.name`.
- Unique LSA-skill pairs via `LSASkill`.
- Booking time-window check constraint enforcing `start_time < end_time`.
- Composite booking index on `lsa_profile`, `start_time`, and `end_time`.
- Unique webhook `event_id` and `transaction_id` on `Payment`.

## Query Optimization Breakdown

### Non-optimized pattern

```sql
SELECT * FROM bookings_lsaprofile WHERE is_active = 1;
-- then one query per profile to fetch skills
SELECT * FROM bookings_skill WHERE profile_id = ?;
```

This becomes N+1 as the number of LSAs grows.

### Optimized pattern

```sql
SELECT DISTINCT lsa.*
FROM bookings_lsaprofile lsa
JOIN bookings_lsaskill link ON link.lsa_profile_id = lsa.id
JOIN bookings_skill skill ON skill.id = link.skill_id
WHERE lsa.is_active = 1
  AND skill.slug IN ('math', 'reading')
  AND NOT EXISTS (
      SELECT 1
      FROM bookings_bookingrequest b
      WHERE b.lsa_profile_id = lsa.id
        AND b.status IN ('PENDING', 'CONFIRMED')
        AND b.start_time < '2026-08-11T10:00:00Z'
        AND b.end_time > '2026-08-11T09:00:00Z'
  );
```

The Django implementation uses `prefetch_related`, `Exists`, and filtered `Count` annotations to keep query count low and enforce availability in SQL instead of Python loops.

## Testing

The pytest suite covers:

- successful booking creation,
- overlapping booking rejection,
- optimized search query execution,
- webhook idempotency and state transitions,
- third-party client timeout handling.

Run it with:

```bash
pytest -q
```

## CI/CD

The GitHub Actions pipeline runs on both `push` and `pull_request` events and executes:

- dependency installation,
- database migrations,
- `black --check`,
- `flake8`,
- `pytest`.

## Technical Notes

- Booking creation uses `transaction.atomic()` and `select_for_update()` to reduce race conditions.
- Webhook processing is idempotent through the gateway `event_id` and guarded by a payment uniqueness constraint.
- Logging is emitted as JSON with a request-scoped correlation ID.
- The third-party client uses bounded retries with exponential backoff and explicit timeout handling.
