# API Test Strategy & Defect Audit Report (Restful-Booker)

This document details the QA engineering criteria, test design techniques, coverage allocation, intentional trade-offs, and audited defects behind the API test suite (`tests/booking_api/test_booking.py`).

For repository architecture, CI/CD governance, and local setup instructions, refer to the root [README](../README.md).

---

## 1. Executive Coverage Summary

The API suite validates all 8 functional surfaces of the Restful-Booker API through **124 automated test cases**, split into two execution layers:

* **Functional Regression (92 tests — `PASSED`):** Verifies current live API behavior, data persistence, and security boundaries so real regressions break CI immediately without false alarms from known server bugs.
* **RFC & Business Rule Audit (32 tests — `XFAIL`, `raises=AssertionError`, `strict=True`):** Documents known backend defects against **RFC 9110** (HTTP Semantics), **RFC 7396** (JSON Merge Patch), and domain rules. Restricting markers to `AssertionError`—and guarding unexpected HTTP status or structural preconditions with `pytest.fail()`—ensures server outages, broken contracts, network timeouts, and fixture errors surface as real failures, while `strict=True` ensures any future backend fix surfaces as an `XPASS` failure in CI.

| Test Suite Class | Endpoint | Smoke | Functional (`PASSED`) | Audit (`XFAIL`) | Total | Primary Focus |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `TestPing` | `GET /ping` | 1 | 1 | 1 | **2** | Service availability & RFC 9110 status audit |
| `TestAuth` | `POST /auth` | 1 | 22 | 2 | **24** | Token issuance, credential mutations, schema/type safety |
| `TestCreateBooking` | `POST /booking` | 1 | 15 | 16 | **31** | Creation persistence, BVA, schema validation, coercion & business rules |
| `TestGetBooking` | `GET /booking/{id}` | 1 | 5 | 0 | **5** | Single-resource retrieval & invalid ID boundaries |
| `TestGetBookingIds` | `GET /booking` | 1 | 10 | 4 | **14** | Collection search, name filters, date BVA & malformed query handling |
| `TestUpdateBooking` | `PUT /booking/{id}` | 1 | 17 | 3 | **20** | Full replacement, idempotency, auth guards & required schema checks |
| `TestPartialUpdateBooking` | `PATCH /booking/{id}` | 1 | 13 | 3 | **16** | Single-field mutation, empty `{}` no-op, auth guards & nested merge |
| `TestDeleteBooking` | `DELETE /booking/{id}` | 1 | 9 | 3 | **12** | Resource removal, repeat-delete handling & zero-side-effect security |
| **Total** | **8 Endpoints** | **8** | **92** | **32** | **124** | **Full API lifecycle (~18s in CI / ~50s local)** |

---

## 2. Test Design Techniques

Rather than writing ad-hoc assertions, test cases in `BookingData` and `test_booking.py` are systematically derived from established black-box QA techniques:

* **Equivalence Partitioning (EP) & Boundary Value Analysis (BVA):**
  * **Authentication (`/auth`):** Partitioned across valid credentials, wrong values, case sensitivity (`.swapcase()`), leading/trailing whitespace, punctuation, empty strings, missing keys, and incompatible JSON types (`int`, `bool`, `null`, `list`).
  * **Pricing (`totalprice`):** Minimum valid boundary (`1`), invalid zero boundary (`0`), negative partition (`< 0`), and fractional decimals.
  * **Booking Dates (`bookingdates`):** Minimum valid stay (`1` night), zero-night boundary (`0` nights), inverted ranges (`checkout < checkin`), past dates, malformed calendar strings, and exact filter boundaries (`>`, `=`, `<`) on `checkin` and `checkout`.
  * **Resource Identifiers (`/booking/{id}`):** High-range non-existent IDs (`100M–999M` to avoid database collisions), lower invalid boundary (`0`), negative integers (`< 0`), and non-numeric strings.
* **Single-Fault Isolation:**
  * Every negative test mutates **exactly one variable per case** (one credential field, one missing schema key, one malformed date, one single-field `PATCH`). When a test fails, root-cause triage points unambiguously to the broken field or rule.
* **Two-Step State Verification (Persistence & Zero Side Effects):**
  * **Core write operations (`POST`, `PUT`, `PATCH`, `DELETE`):** Primary CRUD lifecycle tests (smoke flows, `PUT` idempotency, empty-payload `PATCH`, and write-mutation audit cases) perform a follow-up `GET /booking/{id}` to confirm actual backend persistence (or `404 Not Found` after deletion). Secondary parametrized variations (`test_create_booking_valid_variations` and `test_partial_update_booking_single_fields`) validate directly against the write response.
  * **Unauthorized mutation checks (`PUT`, `PATCH`, `DELETE`):** After confirming the rejection (`403 Forbidden`), each test executes a follow-up `GET /booking/{id}` to prove the stored record remained untouched (**Zero Side Effects**).
* **Dynamic, Collision-Free Test Data (`Faker`):**
  * Payloads, names, prices, dates, and invalid tokens are generated dynamically per test run to prevent cross-test coupling and collisions against the shared public database.
  * Partial updates (`mutated_booking_fields`) actively re-sample until generated values differ from the original state, avoiding false-positive assertions.

---

## 3. Effort Allocation & Prioritization Rationale

Test depth is intentionally distributed according to each endpoint's technical risk and HTTP semantics to keep total execution fast (~18s in CI / ~50s local) without redundant coverage:

* **Data & Schema Validation Concentrated on `POST /booking`:** Type coercion, unhandled `500` parser errors, decimal truncation, and business-rule validations are exercised thoroughly on creation. Duplicating that full validation matrix across `PUT` and `PATCH` would triple execution time against a public server without proportional defect-discovery value.
* **Semantic Specialization on `PUT`, `PATCH`, and `DELETE`:**
  * **`PUT`:** Focused on full-resource replacement semantics, **idempotency** (consecutive identical `PUT` calls yielding identical state), mandatory field enforcement (`400 Bad Request`), and optional field removal behavior.
  * **`PATCH`:** Focused on isolated single-field mutations across all root types (`str`, `int`, `bool`, `dict`), empty-payload `{}` no-op verification, and nested object merge semantics (`bookingdates`).
  * **`DELETE`:** Focused on confirmed removal, repeat-delete behavior on an already-deleted ID, and protection against unauthorized deletion.
* **Representative Sampling for Status Code Audits (`xfail`):** When auditing non-standard HTTP status codes (`400`, `401`, `404`), a single representative case is executed under `xfail` per endpoint instead of duplicating every negative partition, since all individual partitions are already guarded by the passing functional tests.
* **Targeted Persistence Checks (No Redundant `GET` on Secondary Variations):** Backend persistence is verified once per write endpoint in its primary CRUD flows (`POST`, `PUT`, `PATCH`, `DELETE`). Repeating a follow-up `GET` across secondary parametrized inputs (valid `POST` boundary variations and single-field `PATCH` updates) would double HTTP calls for those tests without adding meaningful persistence coverage.
* **Smoke Selection (1 Critical Path per Endpoint):** The `@pytest.mark.smoke` suite contains exactly 8 tests—one core happy path with persistence verification per endpoint—providing full API liveness feedback in ~4 seconds on branch pushes.

---

## 4. Explicit Out of Scope & Engineering Trade-Offs

The following areas were **deliberately excluded** from this suite to maintain determinism, low latency, and architectural simplicity:

| Excluded Area | Rationale & Trade-Off |
| :--- | :--- |
| **Combinatorial / Pairwise Matrices** (e.g., multi-parameter filters or multi-fault payloads) | Single-fault isolation was prioritized over combinatorial matrices to keep failure diagnostics unambiguous and prevent runtime inflation on a shared remote host. |
| **Basic Auth & XML Content Negotiation** (`Authorization: Basic`, `text/xml`) | Restful-Booker supports legacy Basic Auth and XML payloads, but the framework standardizes on modern **JSON + Cookie Token** contracts to keep `BookingService` clean and cohesive. |
| **Non-Functional Testing** (Load, Stress, Concurrency, Aggressive Security Fuzzing) | The target environment is a shared public Heroku sandbox that resets periodically. Running load or brute-force tests against it generates unreliable noise and degrades a public community service. |
| **Automatic `DELETE` Teardown in `created_booking`** | Adding a teardown `DELETE` after every fixture call would nearly double HTTP traffic against the public API, conflict with tests that intentionally delete the booking, and add minimal value given the sandbox's periodic resets. |
| **External Schema Validation Libraries** (`jsonschema` / `Pydantic`) | Because the Restful-Booker contract consists of 6 fields generated by `BookingData`, canonical JSON comparison (`json.dumps(..., sort_keys=True)`) on booking payloads paired with exact runtime type checks (`type(...) is int` on `bookingid` in `POST /booking` creation responses) enforces strict JSON type safety on resource payloads and created IDs (preventing Python's `True == 1` / `False == 0` coercion) with zero extra dependencies; `GET /booking` collection tests rely on standard Python membership checks against the created ID. |
| **Pre-Check `GET` or Owned-ID Setup for Not-Found Mutations** (`PUT`, `PATCH`, `DELETE`) | Restful-Booker assigns low sequential auto-increment IDs and resets its public database roughly every 10 minutes; high-range IDs (`100M–999M`) avoid collisions without extra HTTP calls (and owned deleted-ID handling is verified in `test_delete_booking_already_deleted`). In a persistent staging or production environment, these cases would target run-owned deleted IDs or isolated test tenants. |

---

## 5. Audited Defect Inventory (32 `XFAIL` Cases)

All 32 expected failures are tracked with `@pytest.mark.xfail(raises=AssertionError, strict=True)` and grouped into five defect categories:

| Defect Category | Count | Affected Endpoints | Observed vs. Expected Behavior |
| :--- | :---: | :--- | :--- |
| **HTTP Status Code Non-Compliance (RFC 9110)** | **13** | `GET /ping`, `POST /auth`, `POST /booking`, `GET /booking`, `PUT`, `PATCH`, `DELETE` | Returns `201` on `GET /ping` (exp. `200`) and `DELETE` (exp. `204`); `200` on `POST /booking` (exp. `201`) and invalid/malformed `/auth` (exp. `401`/`400`); `500` instead of `400` on invalid schemas and malformed date filters; `403` instead of `401` on missing credentials; `405` instead of `404` on non-existent IDs during `PUT`/`PATCH`/`DELETE`. |
| **Missing Business Rule Validation** | **9** | `POST /booking` | Accepts empty `firstname`/`lastname`, `$0` and negative `totalprice`, `0`-night stays, inverted dates (`checkout < checkin`), past booking dates, and invalid/impossible dates (stored as `0NaN-aN-aN`) with `200 OK` instead of `400 Bad Request`. |
| **Silent Type Coercion & Precision Loss** | **5** | `POST /booking` | Coerces alphabetic `totalprice` to `null`, string `depositpaid` to `true`, and boolean dates to `1970-01-01` (`200 OK` instead of `400`); silently truncates valid decimal `totalprice` values to integers. |
| **Date Filter Logic Defects** | **3** | `GET /booking` | `checkin` filter applies strict `>` instead of `>=` (omits equal-date bookings); `checkout` filter applies inverted `<=` instead of `>=` (omits later checkouts and erroneously includes earlier ones). |
| **Replacement & Partial Merge Semantics** | **2** | `PUT /booking/{id}`, `PATCH /booking/{id}` | `PUT` retains previous optional `additionalneeds` when omitted instead of full replacement (RFC 9110); nested `PATCH` on `bookingdates` overwrites omitted `checkout` with `0NaN-aN-aN` instead of deep merging (RFC 7396). |