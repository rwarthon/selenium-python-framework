"""Test suite for Restful-Booker API operations."""

import json
from typing import Any

import pytest

from data.booking_data import BookingData
from services.booking_service import BookingService


@pytest.mark.api
class TestPing:
    """Test suite for the /ping health check endpoint."""

    @pytest.mark.smoke
    def test_health_check(self, booking_service: BookingService) -> None:
        """Verify that the Booking API server is up and responding to ping."""
        # Arrange: Handled implicitly via the booking_service fixture
        # Act: Send health check request
        response = booking_service.ping()
        # Assert: Audit note - Restful-Booker returns 201 instead of 200
        # (RFC 9110 standard compliance is audited in test_health_check_returns_200_ok)
        assert response.status_code == 201, (
            f"Expected 201, but got {response.status_code}"
        )
        assert response.text == "Created", (
            f"Expected 'Created' response body, but got {response.text}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 201 Created instead of "
            "200 OK on an idempotent GET health check per RFC 9110"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_health_check_returns_200_ok(self, booking_service: BookingService) -> None:
        """Audit that GET /ping should return HTTP 200 OK per REST standards."""
        # Arrange: Handled implicitly via the booking_service fixture
        # Act: Send health check request
        response = booking_service.ping()
        # Assert: Expect standard 200 OK status code for a read-only GET request
        if response.status_code not in {200, 201}:
            pytest.fail(
                "Expected documented defect (201) or 200 OK, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 200, (
            f"Expected 200 OK, but got {response.status_code}"
        )


@pytest.mark.api
class TestAuth:
    """Test suite for the /auth authentication endpoint."""

    @pytest.mark.smoke
    def test_auth_valid_credentials(self, booking_service: BookingService) -> None:
        """Verify that valid credentials return a 200 status and a non-empty token."""
        # Arrange: Valid credentials built inline at call time to avoid secrets in locals
        # Act: Request authentication token
        response = booking_service.authenticate(BookingData.valid_auth_payload())
        # Assert: Verify HTTP 200 and non-empty string token in response JSON
        assert response.status_code == 200, (
            f"Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert "token" in body, "Expected 'token' key in authentication response"
        assert isinstance(body["token"], str), (
            f"Expected token to be str, but got {type(body['token'])}"
        )
        assert len(body["token"]) > 0, "Expected non-empty authentication token"

    @pytest.mark.parametrize(
        "case_id",
        BookingData.invalid_auth_credentials().keys(),
    )
    def test_auth_invalid_credentials(
        self,
        booking_service: BookingService,
        case_id: str,
    ) -> None:
        """Verify that invalid string credentials never return a token."""
        # Arrange: Case ID via parametrize; payload built inline to avoid secrets in locals
        # Act: Attempt authentication with invalid string credentials
        response = booking_service.authenticate(
            BookingData.invalid_auth_credentials()[case_id]()
        )
        # Assert: Audit note - Restful-Booker returns 200 OK instead of 401
        # (HTTP 401 standard compliance is audited in test_auth_invalid_credentials_returns_401)
        assert response.status_code == 200, (
            f"[{case_id}] Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert "token" not in body, (
            f"[{case_id}] Security breach: 'token' returned for invalid credentials"
        )
        assert body.get("reason") == "Bad credentials", (
            f"[{case_id}] Expected 'Bad credentials', but got '{body.get('reason')}'"
        )

    @pytest.mark.parametrize(
        "case_id",
        BookingData.malformed_auth_payloads().keys(),
    )
    def test_auth_empty_or_malformed_payloads(
        self,
        booking_service: BookingService,
        case_id: str,
    ) -> None:
        """Verify that empty or malformed payloads are rejected without leaking a token."""
        # Arrange: Case ID via parametrize; payload built inline to avoid secrets in locals
        # Act: Send authentication request with malformed or incomplete data
        response = booking_service.authenticate(
            BookingData.malformed_auth_payloads()[case_id]()
        )
        # Assert: Audit note - Restful-Booker returns 200 OK instead of 400
        # (HTTP 400 standard compliance is audited in test_auth_malformed_payload_returns_400)
        assert response.status_code == 200, (
            f"[{case_id}] Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert "token" not in body, (
            f"[{case_id}] Security breach: 'token' returned for malformed payload"
        )

    @pytest.mark.xfail(
        reason="Audit defect: Restful-Booker returns 200 OK instead of 401 Unauthorized",
        raises=AssertionError,
        strict=True,
    )
    def test_auth_invalid_credentials_returns_401(
        self, booking_service: BookingService
    ) -> None:
        """Audit that invalid credentials should return HTTP 401 per REST standards."""
        # Arrange: Request a representative invalid credential payload from data layer
        payload = BookingData.invalid_auth_payload()
        # Act: Attempt authentication with invalid credentials
        response = booking_service.authenticate(payload)
        # Assert: Expect standard 401 Unauthorized status code
        if response.status_code not in {200, 401}:
            pytest.fail(
                "Expected documented defect (200) or 401 Unauthorized, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 401, (
            f"Expected 401 Unauthorized, but got {response.status_code}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 200 OK with 'Bad credentials' "
            "instead of 400 Bad Request on empty JSON schema"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_auth_malformed_payload_returns_400(
        self, booking_service: BookingService
    ) -> None:
        """Audit that an empty payload should return HTTP 400 Bad Request."""
        # Arrange: Request an empty JSON payload from data layer
        payload = BookingData.empty_payload()
        # Act: Send empty payload to authentication endpoint
        response = booking_service.authenticate(payload)
        # Assert: Expect standard 400 Bad Request status code
        if response.status_code not in {200, 400}:
            pytest.fail(
                "Expected documented defect (200) or 400 Bad Request, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 400, (
            f"Expected 400 Bad Request, but got {response.status_code}"
        )


@pytest.mark.api
class TestCreateBooking:
    """Test suite for the /booking creation endpoint."""

    @pytest.mark.smoke
    def test_create_and_verify_booking(self, booking_service: BookingService) -> None:
        """Verify booking creation via POST and data persistence via GET."""
        # Arrange: Generate dynamic booking payload
        payload = BookingData.valid_booking_payload()
        # Act: Create the booking via POST /booking
        create_response = booking_service.create_booking(payload)
        # Assert: Audit note - Restful-Booker returns 200 OK instead of 201 Created
        # (RFC 9110 standard compliance is audited in test_create_booking_returns_201_created)
        assert create_response.status_code == 200, (
            f"Expected 200, but got {create_response.status_code}"
        )
        create_body = create_response.json()
        assert "bookingid" in create_body, "Expected 'bookingid' key in create response"
        booking_id = create_body["bookingid"]
        assert type(booking_id) is int, (
            f"Expected 'bookingid' to be int, but got {type(booking_id)}"
        )
        assert json.dumps(create_body.get("booking"), sort_keys=True) == json.dumps(
            payload, sort_keys=True
        ), f"Expected booking {payload}, but got {create_body.get('booking')}"
        # Act: Retrieve the created booking via GET /booking/{id} to confirm backend persistence
        get_response = booking_service.get_booking(booking_id)
        # Assert: Verify persisted record matches the original payload exactly
        assert get_response.status_code == 200, (
            f"Expected 200 on GET, but got {get_response.status_code}"
        )
        get_body = get_response.json()
        assert json.dumps(get_body, sort_keys=True) == json.dumps(
            payload, sort_keys=True
        ), f"Expected persisted booking {payload}, but got {get_body}"

    @pytest.mark.parametrize(
        ("case_id", "payload"),
        BookingData.valid_booking_variations(),
    )
    def test_create_booking_valid_variations(
        self,
        booking_service: BookingService,
        case_id: str,
        payload: dict[str, Any],
    ) -> None:
        """Verify that valid schema variations and boundary values succeed."""
        # Arrange: Provided via parametrize (case_id and payload)
        # Act: Create the booking via POST /booking
        response = booking_service.create_booking(payload)
        # Assert: Audit note - 'additionalneeds' is undocumented as optional in API spec,
        # and endpoint returns 200 OK instead of 201 Created
        assert response.status_code == 200, (
            f"[{case_id}] Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert "bookingid" in body, (
            f"[{case_id}] Expected 'bookingid' key in create response"
        )
        booking_id = body["bookingid"]
        assert type(booking_id) is int, (
            f"[{case_id}] Expected 'bookingid' to be int, but got {type(booking_id)}"
        )
        assert json.dumps(body.get("booking"), sort_keys=True) == json.dumps(
            payload, sort_keys=True
        ), f"[{case_id}] Expected booking {payload}, but got {body.get('booking')}"

    @pytest.mark.parametrize(
        ("case_id", "payload"),
        BookingData.missing_required_booking_fields(),
    )
    def test_create_booking_missing_required_fields(
        self,
        booking_service: BookingService,
        case_id: str,
        payload: dict[str, Any],
    ) -> None:
        """Verify that omitting any required schema field rejects booking creation."""
        # Arrange: Provided via parametrize (case_id and payload)
        # Act: Create the booking via POST /booking
        response = booking_service.create_booking(payload)
        # Assert: Audit note - Restful-Booker returns 500 Internal Server Error instead of 400
        # (HTTP 400 standard compliance is audited in test_create_booking_invalid_schema_returns_400)
        assert response.status_code == 500, (
            f"[{case_id}] Expected 500, but got {response.status_code}"
        )
        assert response.text == "Internal Server Error", (
            f"[{case_id}] Expected 'Internal Server Error' response body, but got {response.text}"
        )

    @pytest.mark.parametrize(
        ("case_id", "payload"),
        BookingData.unhandled_booking_field_types(),
    )
    def test_create_booking_unhandled_field_type_exceptions(
        self,
        booking_service: BookingService,
        case_id: str,
        payload: dict[str, Any],
    ) -> None:
        """Verify that incompatible field types breaking the backend parser reject creation."""
        # Arrange: Provided via parametrize (case_id and payload)
        # Act: Create the booking via POST /booking
        response = booking_service.create_booking(payload)
        # Assert: Audit note - Restful-Booker returns 500 Internal Server Error instead of 400
        # (HTTP 400 standard compliance is audited in test_create_booking_invalid_schema_returns_400)
        assert response.status_code == 500, (
            f"[{case_id}] Expected 500, but got {response.status_code}"
        )
        assert response.text == "Internal Server Error", (
            f"[{case_id}] Expected 'Internal Server Error' response body, but got {response.text}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker silently coerces incompatible field types "
            "and returns 200 OK instead of 400 Bad Request"
        ),
        raises=AssertionError,
        strict=True,
    )
    @pytest.mark.parametrize(
        ("case_id", "payload"),
        BookingData.coerced_booking_field_types(),
    )
    def test_create_booking_coerced_field_types(
        self,
        booking_service: BookingService,
        case_id: str,
        payload: dict[str, Any],
    ) -> None:
        """Audit that incompatible field types should return HTTP 400 instead of coercing."""
        # Arrange: Provided via parametrize (case_id and payload)
        # Act: Create the booking via POST /booking
        response = booking_service.create_booking(payload)
        # Assert: Expect standard 400 Bad Request when field types violate schema contract
        if response.status_code not in {200, 400}:
            pytest.fail(
                f"[{case_id}] Expected documented defect (200) or 400 Bad Request, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 400, (
            f"[{case_id}] Expected 400 Bad Request, but got {response.status_code}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker accepts domain-invalid business values "
            "and returns 200 OK instead of 400 Bad Request"
        ),
        raises=AssertionError,
        strict=True,
    )
    @pytest.mark.parametrize(
        ("case_id", "payload"),
        BookingData.invalid_booking_business_rules(),
    )
    def test_create_booking_invalid_business_rules(
        self,
        booking_service: BookingService,
        case_id: str,
        payload: dict[str, Any],
    ) -> None:
        """Audit that domain-invalid booking values should return HTTP 400 Bad Request."""
        # Arrange: Provided via parametrize (case_id and payload)
        # Act: Create the booking via POST /booking
        response = booking_service.create_booking(payload)
        # Assert: Expect standard 400 Bad Request when business domain rules are violated
        if response.status_code not in {200, 400}:
            pytest.fail(
                f"[{case_id}] Expected documented defect (200) or 400 Bad Request, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 400, (
            f"[{case_id}] Expected 400 Bad Request, but got {response.status_code}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker silently truncates decimal totalprice "
            "values to integers, losing fractional cents"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_create_booking_preserves_decimal_price(
        self, booking_service: BookingService
    ) -> None:
        """Audit that a valid decimal totalprice is preserved without truncation."""
        # Arrange: Request a decimal-price booking payload and build defect oracle
        payload = BookingData.decimal_price_booking_payload()
        defective_booking = payload | {"totalprice": int(payload["totalprice"])}
        # Act: Create the booking via POST /booking
        response = booking_service.create_booking(payload)
        # Assert: Fail hard on unexpected HTTP status or payload; audit decimal price
        if response.status_code != 200:
            pytest.fail(f"Expected 200, but got {response.status_code}")
        body = response.json()
        actual_json = json.dumps(body.get("booking"), sort_keys=True)
        expected_json = json.dumps(payload, sort_keys=True)
        defective_json = json.dumps(defective_booking, sort_keys=True)
        if actual_json not in {expected_json, defective_json}:
            pytest.fail(
                f"Expected documented defect ({defective_booking}) or {payload}, "
                f"but got {body.get('booking')}"
            )
        assert body["booking"]["totalprice"] == payload["totalprice"], (
            f"Expected decimal totalprice {payload['totalprice']}, "
            f"but got {body['booking']['totalprice']}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 500 Internal Server Error "
            "instead of 400 Bad Request on invalid or incomplete booking schema"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_create_booking_invalid_schema_returns_400(
        self, booking_service: BookingService
    ) -> None:
        """Audit that an incomplete booking schema should return HTTP 400 Bad Request."""
        # Arrange: Request an empty JSON payload from data layer
        payload = BookingData.empty_payload()
        # Act: Create the booking via POST /booking
        response = booking_service.create_booking(payload)
        # Assert: Expect standard 400 Bad Request status code
        if response.status_code not in {400, 500}:
            pytest.fail(
                "Expected documented defect (500) or 400 Bad Request, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 400, (
            f"Expected 400 Bad Request, but got {response.status_code}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 200 OK instead of "
            "201 Created when creating a new booking resource per RFC 9110"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_create_booking_returns_201_created(
        self, booking_service: BookingService
    ) -> None:
        """Audit that POST /booking should return HTTP 201 Created per REST standards."""
        # Arrange: Generate dynamic booking payload
        payload = BookingData.valid_booking_payload()
        # Act: Create the booking via POST /booking
        response = booking_service.create_booking(payload)
        # Assert: Expect standard 201 Created status code
        if response.status_code not in {200, 201}:
            pytest.fail(
                "Expected documented defect (200) or 201 Created, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 201, (
            f"Expected 201 Created, but got {response.status_code}"
        )


@pytest.mark.api
class TestGetBooking:
    """Test suite for the /booking/{id} retrieval endpoint."""

    @pytest.mark.smoke
    def test_get_existing_booking(
        self, booking_service: BookingService, created_booking: dict[str, Any]
    ) -> None:
        """Verify that an existing booking can be retrieved by its ID."""
        # Arrange: Extract booking ID and expected payload from precondition fixture
        booking_id = created_booking["bookingid"]
        expected_booking = created_booking["booking"]
        # Act: Retrieve the booking via GET /booking/{id}
        response = booking_service.get_booking(booking_id)
        # Assert: Verify HTTP 200 OK and exact match with persisted booking data
        assert response.status_code == 200, (
            f"Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert json.dumps(body, sort_keys=True) == json.dumps(
            expected_booking, sort_keys=True
        ), f"Expected booking {expected_booking}, but got {body}"

    @pytest.mark.parametrize(
        ("case_id", "booking_id"),
        BookingData.invalid_booking_ids(),
    )
    def test_get_booking_not_found(
        self,
        booking_service: BookingService,
        case_id: str,
        booking_id: Any,
    ) -> None:
        """Verify that non-existent or invalid booking IDs return HTTP 404 Not Found."""
        # Arrange: Provided via parametrize (case_id and booking_id)
        # Act: Retrieve the booking via GET /booking/{id}
        response = booking_service.get_booking(booking_id)
        # Assert: Verify HTTP 404 Not Found status and plain text error per RFC 9110
        assert response.status_code == 404, (
            f"[{case_id}] Expected 404, but got {response.status_code}"
        )
        assert response.text == "Not Found", (
            f"[{case_id}] Expected 'Not Found' response body, but got {response.text}"
        )

    def test_get_deleted_booking_not_found(
        self, booking_service: BookingService, deleted_booking_id: int
    ) -> None:
        """Verify that retrieving a deleted booking ID returns HTTP 404 Not Found."""
        # Arrange: Handled via the module-scoped deleted_booking_id fixture
        # Act: Retrieve the deleted booking via GET /booking/{id}
        response = booking_service.get_booking(deleted_booking_id)
        # Assert: Verify HTTP 404 Not Found status and plain text error per RFC 9110
        assert response.status_code == 404, (
            f"Expected 404, but got {response.status_code}"
        )
        assert response.text == "Not Found", (
            f"Expected 'Not Found' response body, but got {response.text}"
        )


@pytest.mark.api
class TestGetBookingIds:
    """Test suite for the /booking search and collection endpoint."""

    @pytest.mark.smoke
    def test_get_booking_ids_unfiltered(
        self, booking_service: BookingService, created_booking: dict[str, Any]
    ) -> None:
        """Verify that an unfiltered search returns a list containing the created booking ID."""
        # Arrange: Build the expected booking ID entry from the precondition fixture
        booking_id = created_booking["bookingid"]
        expected_item = {"bookingid": booking_id}
        # Act: Retrieve the full collection of booking IDs without query filters
        response = booking_service.get_booking_ids()
        # Assert: Verify HTTP 200 OK, list structure, and presence of the created booking ID
        assert response.status_code == 200, (
            f"Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert isinstance(body, list), f"Expected list response, but got {type(body)}"
        assert expected_item in body, f"Expected {expected_item} in booking ID list"

    @pytest.mark.parametrize(
        ("case_id", "field"),
        BookingData.valid_name_filter_keys(),
    )
    def test_get_booking_ids_by_valid_name(
        self,
        booking_service: BookingService,
        created_booking: dict[str, Any],
        case_id: str,
        field: str,
    ) -> None:
        """Verify that filtering by a valid guest name returns the created booking ID."""
        # Arrange: Extract single-field filter and expected ID from precondition fixture
        params = {field: created_booking["booking"][field]}
        booking_id = created_booking["bookingid"]
        expected_item = {"bookingid": booking_id}
        # Act: Search booking IDs using the single name query parameter
        response = booking_service.get_booking_ids(params=params)
        # Assert: Verify HTTP 200 OK and presence of the created booking ID in results
        assert response.status_code == 200, (
            f"[{case_id}] Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert expected_item in body, (
            f"[{case_id}] Expected {expected_item} in filtered results for {params}"
        )

    @pytest.mark.parametrize(
        ("case_id", "params"),
        BookingData.non_existent_name_filters(),
    )
    def test_get_booking_ids_non_matching_name(
        self,
        booking_service: BookingService,
        case_id: str,
        params: dict[str, str],
    ) -> None:
        """Verify that filtering by a non-existent name returns an empty list."""
        # Arrange: Provided via parametrize (case_id and params)
        # Act: Search booking IDs using the non-existent name filter
        response = booking_service.get_booking_ids(params=params)
        # Assert: Verify HTTP 200 OK and empty list body per RFC 9110
        assert response.status_code == 200, (
            f"[{case_id}] Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert body == [], (
            f"[{case_id}] Expected empty list [], but got {body} for {params}"
        )

    @pytest.mark.parametrize(
        ("case_id", "field", "day_offset"),
        BookingData.valid_date_inclusion_filters(),
    )
    def test_get_booking_ids_valid_date_inclusion(
        self,
        booking_service: BookingService,
        created_booking: dict[str, Any],
        case_id: str,
        field: str,
        day_offset: int,
    ) -> None:
        """Verify that valid checkin and checkout BVA filters include the booking ID."""
        # Arrange: Build shifted date filter and expected ID from fixture
        params = BookingData.shifted_date_field(
            created_booking["booking"], field, day_offset
        )
        booking_id = created_booking["bookingid"]
        expected_item = {"bookingid": booking_id}
        # Act: Search booking IDs using the shifted date query parameter
        response = booking_service.get_booking_ids(params=params)
        # Assert: Verify HTTP 200 OK and presence of the created booking ID in results
        assert response.status_code == 200, (
            f"[{case_id}] Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert expected_item in body, (
            f"[{case_id}] Expected {expected_item} in filtered results for {params}"
        )

    def test_get_booking_ids_checkin_less_than_filter(
        self, booking_service: BookingService, created_booking: dict[str, Any]
    ) -> None:
        """Verify that a checkin filter later than the booking excludes its ID."""
        # Arrange: Build checkin filter (+1 day) and expected ID from fixture
        params = BookingData.shifted_date_field(
            created_booking["booking"], "checkin", 1
        )
        booking_id = created_booking["bookingid"]
        expected_item = {"bookingid": booking_id}
        # Act: Search booking IDs using the shifted checkin query parameter
        response = booking_service.get_booking_ids(params=params)
        # Assert: Verify HTTP 200 OK, list structure, and exclusion of the created booking ID
        assert response.status_code == 200, (
            f"Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert isinstance(body, list), f"Expected list response, but got {type(body)}"
        assert expected_item not in body, (
            f"Expected {expected_item} to be excluded from results for {params}"
        )

    @pytest.mark.parametrize(
        ("case_id", "params"),
        BookingData.malformed_date_filters(),
    )
    def test_get_booking_ids_malformed_date_filters(
        self,
        booking_service: BookingService,
        case_id: str,
        params: dict[str, str],
    ) -> None:
        """Verify that malformed date query filters reject the search request."""
        # Arrange: Provided via parametrize (case_id and params)
        # Act: Search booking IDs using the malformed date query parameter
        response = booking_service.get_booking_ids(params=params)
        # Assert: Audit note - Restful-Booker returns 500 Internal Server Error instead of 400
        # (HTTP 400 standard compliance is audited in test_get_booking_ids_malformed_date_returns_400)
        assert response.status_code == 500, (
            f"[{case_id}] Expected 500, but got {response.status_code}"
        )
        assert response.text == "Internal Server Error", (
            f"[{case_id}] Expected 'Internal Server Error' response body, but got {response.text}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker uses strict '>' on checkin and "
            "inverted '<=' on checkout instead of '>=' per API contract"
        ),
        raises=AssertionError,
        strict=True,
    )
    @pytest.mark.parametrize(
        ("case_id", "field", "day_offset"),
        BookingData.defective_date_inclusion_filters(),
    )
    def test_get_booking_ids_date_inclusion_defects(
        self,
        booking_service: BookingService,
        created_booking: dict[str, Any],
        case_id: str,
        field: str,
        day_offset: int,
    ) -> None:
        """Audit that valid checkin and checkout BVA filters include the booking ID."""
        # Arrange: Build shifted date filter and expected ID from fixture
        params = BookingData.shifted_date_field(
            created_booking["booking"], field, day_offset
        )
        booking_id = created_booking["bookingid"]
        expected_item = {"bookingid": booking_id}
        # Act: Search booking IDs using the shifted date query parameter
        response = booking_service.get_booking_ids(params=params)
        # Assert: Fail hard on unexpected HTTP status; audit booking ID inclusion
        if response.status_code != 200:
            pytest.fail(f"[{case_id}] Expected 200, but got {response.status_code}")
        body = response.json()
        assert expected_item in body, (
            f"[{case_id}] Expected {expected_item} in filtered results for {params}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker uses inverted '<=' on checkout "
            "instead of '>=' per API contract, erroneously including earlier bookings"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_get_booking_ids_checkout_exclusion_defect(
        self, booking_service: BookingService, created_booking: dict[str, Any]
    ) -> None:
        """Audit that a checkout filter later than the booking excludes its ID."""
        # Arrange: Build checkout filter (+1 day) and expected ID from fixture
        params = BookingData.shifted_date_field(
            created_booking["booking"], "checkout", 1
        )
        booking_id = created_booking["bookingid"]
        expected_item = {"bookingid": booking_id}
        # Act: Search booking IDs using the shifted checkout query parameter
        response = booking_service.get_booking_ids(params=params)
        # Assert: Fail hard on unexpected status/type; audit booking ID exclusion
        if response.status_code != 200:
            pytest.fail(f"Expected 200, but got {response.status_code}")
        body = response.json()
        if not isinstance(body, list):
            pytest.fail(f"Expected list response, but got {type(body)}")
        assert expected_item not in body, (
            f"Expected {expected_item} to be excluded from results for {params}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 500 Internal Server Error "
            "instead of 400 Bad Request on malformed date query parameters"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_get_booking_ids_malformed_date_returns_400(
        self, booking_service: BookingService
    ) -> None:
        """Audit that a malformed date filter should return HTTP 400 Bad Request."""
        # Arrange: Request a representative malformed date filter from data layer
        params = BookingData.malformed_date_filter()
        # Act: Search booking IDs using the malformed date query parameter
        response = booking_service.get_booking_ids(params=params)
        # Assert: Expect standard 400 Bad Request status code
        if response.status_code not in {400, 500}:
            pytest.fail(
                "Expected documented defect (500) or 400 Bad Request, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 400, (
            f"Expected 400 Bad Request, but got {response.status_code}"
        )


@pytest.mark.api
class TestUpdateBooking:
    """Test suite for the /booking/{id} full update endpoint."""

    @pytest.mark.smoke
    def test_update_and_verify_booking(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
    ) -> None:
        """Verify full booking update via PUT and data persistence via GET."""
        # Arrange: Extract booking ID and generate a new full booking payload
        booking_id = created_booking["bookingid"]
        payload = BookingData.valid_booking_payload()
        # Act: Replace the existing booking via PUT /booking/{id}
        update_response = booking_service.update_booking(
            booking_id, payload, auth_token
        )
        # Assert: Verify HTTP 200 OK and updated booking data in response
        assert update_response.status_code == 200, (
            f"Expected 200, but got {update_response.status_code}"
        )
        update_body = update_response.json()
        assert json.dumps(update_body, sort_keys=True) == json.dumps(
            payload, sort_keys=True
        ), f"Expected updated booking {payload}, but got {update_body}"
        # Act: Retrieve the updated booking via GET /booking/{id} to confirm persistence
        get_response = booking_service.get_booking(booking_id)
        # Assert: Verify persisted record matches the new payload exactly
        assert get_response.status_code == 200, (
            f"Expected 200 on GET, but got {get_response.status_code}"
        )
        get_body = get_response.json()
        assert json.dumps(get_body, sort_keys=True) == json.dumps(
            payload, sort_keys=True
        ), f"Expected persisted booking {payload}, but got {get_body}"

    def test_update_booking_idempotency(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
    ) -> None:
        """Verify that consecutive identical PUT requests leave the same state."""
        # Arrange: Extract booking ID and generate a single full booking payload
        booking_id = created_booking["bookingid"]
        payload = BookingData.valid_booking_payload()
        # Act: Send the first PUT request to replace the booking
        first_response = booking_service.update_booking(booking_id, payload, auth_token)
        # Assert: Verify HTTP 200 OK and updated booking data on first PUT
        assert first_response.status_code == 200, (
            f"Expected 200 on first PUT, but got {first_response.status_code}"
        )
        first_body = first_response.json()
        assert json.dumps(first_body, sort_keys=True) == json.dumps(
            payload, sort_keys=True
        ), f"Expected first PUT body {payload}, but got {first_body}"
        # Act: Send a second identical PUT request to verify idempotency
        second_response = booking_service.update_booking(
            booking_id, payload, auth_token
        )
        # Assert: Verify HTTP 200 OK and identical booking data on second PUT
        assert second_response.status_code == 200, (
            f"Expected 200 on second PUT, but got {second_response.status_code}"
        )
        second_body = second_response.json()
        assert json.dumps(second_body, sort_keys=True) == json.dumps(
            payload, sort_keys=True
        ), f"Expected second PUT body {payload}, but got {second_body}"
        # Act: Retrieve the booking via GET /booking/{id} to confirm final state
        get_response = booking_service.get_booking(booking_id)
        # Assert: Verify persisted record remains identical to the payload
        assert get_response.status_code == 200, (
            f"Expected 200 on GET, but got {get_response.status_code}"
        )
        get_body = get_response.json()
        assert json.dumps(get_body, sort_keys=True) == json.dumps(
            payload, sort_keys=True
        ), f"Expected persisted booking {payload}, but got {get_body}"

    @pytest.mark.parametrize(
        ("case_id", "token"),
        BookingData.invalid_auth_tokens(),
    )
    def test_update_booking_unauthorized(
        self,
        booking_service: BookingService,
        created_booking: dict[str, Any],
        case_id: str,
        token: str | None,
    ) -> None:
        """Verify that unauthorized PUT requests are rejected without mutating data."""
        # Arrange: Extract original booking state and generate a new payload
        booking_id = created_booking["bookingid"]
        original_booking = created_booking["booking"]
        payload = BookingData.valid_booking_payload()
        # Act: Attempt to update the booking with an invalid or missing token
        update_response = booking_service.update_booking(booking_id, payload, token)
        # Assert: Audit note - Restful-Booker returns 403 Forbidden instead of 401
        # (HTTP 401 standard compliance is audited in test_update_booking_unauthorized_returns_401)
        assert update_response.status_code == 403, (
            f"[{case_id}] Expected 403, but got {update_response.status_code}"
        )
        assert update_response.text == "Forbidden", (
            f"[{case_id}] Expected 'Forbidden' response body, but got {update_response.text}"
        )
        # Act: Retrieve the booking via GET /booking/{id} to confirm zero side effects
        get_response = booking_service.get_booking(booking_id)
        # Assert: Verify persisted record was not modified by the rejected PUT
        assert get_response.status_code == 200, (
            f"[{case_id}] Expected 200 on GET, but got {get_response.status_code}"
        )
        get_body = get_response.json()
        assert json.dumps(get_body, sort_keys=True) == json.dumps(
            original_booking, sort_keys=True
        ), (
            f"[{case_id}] Security breach: booking mutated after 403. "
            f"Expected {original_booking}, but got {get_body}"
        )

    @pytest.mark.parametrize(
        ("case_id", "payload"),
        BookingData.missing_required_booking_fields(),
    )
    def test_update_booking_missing_required_fields(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
        case_id: str,
        payload: dict[str, Any],
    ) -> None:
        """Verify that omitting any required schema field rejects PUT updates."""
        # Arrange: Extract booking ID from fixture; payload provided via parametrize
        booking_id = created_booking["bookingid"]
        # Act: Attempt to replace the booking with an incomplete payload
        response = booking_service.update_booking(booking_id, payload, auth_token)
        # Assert: Verify HTTP 400 Bad Request per full-resource PUT contract
        assert response.status_code == 400, (
            f"[{case_id}] Expected 400, but got {response.status_code}"
        )
        assert response.text == "Bad Request", (
            f"[{case_id}] Expected 'Bad Request' response body, but got {response.text}"
        )

    @pytest.mark.parametrize(
        ("case_id", "booking_id"),
        BookingData.invalid_booking_ids(),
    )
    def test_update_booking_not_found(
        self,
        booking_service: BookingService,
        auth_token: str,
        case_id: str,
        booking_id: Any,
    ) -> None:
        """Verify that updating non-existent or invalid booking IDs is rejected."""
        # Arrange: Generate a valid full booking payload; booking_id via parametrize
        payload = BookingData.valid_booking_payload()
        # Act: Attempt to update a non-existent or invalid booking ID via PUT
        response = booking_service.update_booking(booking_id, payload, auth_token)
        # Assert: Audit note - Restful-Booker returns 405 Method Not Allowed instead of 404
        # (HTTP 404 standard compliance is audited in test_update_booking_not_found_returns_404)
        assert response.status_code == 405, (
            f"[{case_id}] Expected 405, but got {response.status_code}"
        )
        assert response.text == "Method Not Allowed", (
            f"[{case_id}] Expected 'Method Not Allowed' response body, but got {response.text}"
        )

    def test_update_deleted_booking_not_found(
        self,
        booking_service: BookingService,
        auth_token: str,
        deleted_booking_id: int,
    ) -> None:
        """Verify that updating a deleted booking ID is rejected."""
        # Arrange: Use module-scoped deleted booking ID and a valid full payload
        payload = BookingData.valid_booking_payload()
        # Act: Attempt to update the deleted booking ID via PUT
        response = booking_service.update_booking(
            deleted_booking_id, payload, auth_token
        )
        # Assert: Audit note - Restful-Booker returns 405 Method Not Allowed instead of 404
        # (HTTP 404 standard compliance is audited in test_update_booking_not_found_returns_404)
        assert response.status_code == 405, (
            f"Expected 405, but got {response.status_code}"
        )
        assert response.text == "Method Not Allowed", (
            f"Expected 'Method Not Allowed' response body, but got {response.text}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker retains previous optional "
            "additionalneeds on PUT instead of full resource replacement per RFC 9110"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_update_booking_without_additionalneeds(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
    ) -> None:
        """Audit that PUT removes optional additionalneeds when omitted."""
        # Arrange: Extract booking, build payload without additionalneeds, and oracle
        booking_id = created_booking["bookingid"]
        original_booking = created_booking["booking"]
        payload = BookingData.valid_booking_without_additionalneeds()
        defective_booking = payload | {
            "additionalneeds": original_booking["additionalneeds"]
        }
        expected_json = json.dumps(payload, sort_keys=True)
        defective_json = json.dumps(defective_booking, sort_keys=True)
        # Act: Replace the existing booking via PUT /booking/{id}
        update_response = booking_service.update_booking(
            booking_id, payload, auth_token
        )
        # Assert: Fail hard on unexpected HTTP status or payload; audit key removal
        if update_response.status_code != 200:
            pytest.fail(f"Expected 200, but got {update_response.status_code}")
        update_body = update_response.json()
        update_json = json.dumps(update_body, sort_keys=True)
        if update_json not in {expected_json, defective_json}:
            pytest.fail(
                f"Expected documented defect ({defective_booking}) or {payload}, "
                f"but got {update_body}"
            )
        assert "additionalneeds" not in update_body, (
            f"Expected 'additionalneeds' to be removed on PUT, but got {update_body}"
        )
        # Act: Retrieve the updated booking via GET /booking/{id} to confirm removal
        get_response = booking_service.get_booking(booking_id)
        # Assert: Fail hard on unexpected GET status or payload; audit persisted removal
        if get_response.status_code != 200:
            pytest.fail(f"Expected 200 on GET, but got {get_response.status_code}")
        get_body = get_response.json()
        get_json = json.dumps(get_body, sort_keys=True)
        if get_json not in {expected_json, defective_json}:
            pytest.fail(
                f"Expected documented defect ({defective_booking}) or {payload}, "
                f"but got {get_body}"
            )
        assert "additionalneeds" not in get_body, (
            "Expected persisted 'additionalneeds' to be removed after PUT, "
            f"but got {get_body}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 403 Forbidden instead of "
            "401 Unauthorized when credentials are missing on PUT per RFC 9110"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_update_booking_unauthorized_returns_401(
        self,
        booking_service: BookingService,
        created_booking: dict[str, Any],
    ) -> None:
        """Audit that an unauthenticated PUT request should return HTTP 401."""
        # Arrange: Extract booking ID and generate a valid full booking payload
        booking_id = created_booking["bookingid"]
        payload = BookingData.valid_booking_payload()
        # Act: Attempt to update the booking without an authentication token
        response = booking_service.update_booking(booking_id, payload, token=None)
        # Assert: Expect standard 401 Unauthorized status code
        if response.status_code not in {401, 403}:
            pytest.fail(
                "Expected documented defect (403) or 401 Unauthorized, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 401, (
            f"Expected 401 Unauthorized, but got {response.status_code}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 405 Method Not Allowed instead of "
            "404 Not Found when updating a non-existent booking ID per RFC 9110"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_update_booking_not_found_returns_404(
        self,
        booking_service: BookingService,
        auth_token: str,
        deleted_booking_id: int,
    ) -> None:
        """Audit that updating a non-existent booking ID should return HTTP 404."""
        # Arrange: Use module-scoped deleted booking ID and a valid full payload
        payload = BookingData.valid_booking_payload()
        # Act: Attempt to update the non-existent booking via PUT /booking/{id}
        response = booking_service.update_booking(
            deleted_booking_id, payload, auth_token
        )
        # Assert: Expect standard 404 Not Found status code
        if response.status_code not in {404, 405}:
            pytest.fail(
                "Expected documented defect (405) or 404 Not Found, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 404, (
            f"Expected 404 Not Found, but got {response.status_code}"
        )


@pytest.mark.api
class TestPartialUpdateBooking:
    """Test suite for the /booking/{id} partial update endpoint."""

    @pytest.mark.smoke
    def test_partial_update_and_verify_booking(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
    ) -> None:
        """Verify partial booking update via PATCH and data persistence via GET."""
        # Arrange: Extract booking ID, partial payload, and expected merged state
        booking_id = created_booking["bookingid"]
        original_booking = created_booking["booking"]
        payload = BookingData.mutated_booking_fields(
            original_booking, "firstname", "lastname"
        )
        expected_booking = original_booking | payload
        # Act: Partially update the existing booking via PATCH /booking/{id}
        patch_response = booking_service.partial_update_booking(
            booking_id, payload, auth_token
        )
        # Assert: Verify HTTP 200 OK and merged booking data in response
        assert patch_response.status_code == 200, (
            f"Expected 200, but got {patch_response.status_code}"
        )
        patch_body = patch_response.json()
        assert json.dumps(patch_body, sort_keys=True) == json.dumps(
            expected_booking, sort_keys=True
        ), f"Expected updated booking {expected_booking}, but got {patch_body}"
        # Act: Retrieve the updated booking via GET /booking/{id} to confirm persistence
        get_response = booking_service.get_booking(booking_id)
        # Assert: Verify persisted record matches the expected merged state
        assert get_response.status_code == 200, (
            f"Expected 200 on GET, but got {get_response.status_code}"
        )
        get_body = get_response.json()
        assert json.dumps(get_body, sort_keys=True) == json.dumps(
            expected_booking, sort_keys=True
        ), f"Expected persisted booking {expected_booking}, but got {get_body}"

    @pytest.mark.parametrize(
        ("case_id", "field"),
        BookingData.single_field_patch_keys(),
    )
    def test_partial_update_booking_single_fields(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
        case_id: str,
        field: str,
    ) -> None:
        """Verify single-field PATCH updates modify only the target field."""
        # Arrange: Extract booking, build mutated single-field payload, and expected state
        booking_id = created_booking["bookingid"]
        original_booking = created_booking["booking"]
        payload = BookingData.mutated_booking_fields(original_booking, field)
        expected_booking = original_booking | payload
        # Act: Partially update a single root field via PATCH /booking/{id}
        response = booking_service.partial_update_booking(
            booking_id, payload, auth_token
        )
        # Assert: Verify HTTP 200 OK and exact match with expected merged state
        assert response.status_code == 200, (
            f"[{case_id}] Expected 200, but got {response.status_code}"
        )
        body = response.json()
        assert json.dumps(body, sort_keys=True) == json.dumps(
            expected_booking, sort_keys=True
        ), f"[{case_id}] Expected booking {expected_booking}, but got {body}"

    def test_partial_update_booking_empty_payload(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
    ) -> None:
        """Verify that PATCH with an empty JSON object is a no-op returning 200."""
        # Arrange: Extract original booking state and build empty JSON payload
        booking_id = created_booking["bookingid"]
        original_booking = created_booking["booking"]
        payload = BookingData.empty_payload()
        # Act: Send empty JSON object via PATCH /booking/{id}
        patch_response = booking_service.partial_update_booking(
            booking_id, payload, auth_token
        )
        # Assert: Verify HTTP 200 OK and unaltered booking data in response
        assert patch_response.status_code == 200, (
            f"Expected 200, but got {patch_response.status_code}"
        )
        patch_body = patch_response.json()
        assert json.dumps(patch_body, sort_keys=True) == json.dumps(
            original_booking, sort_keys=True
        ), f"Expected unaltered booking {original_booking}, but got {patch_body}"
        # Act: Retrieve the booking via GET /booking/{id} to confirm zero mutations
        get_response = booking_service.get_booking(booking_id)
        # Assert: Verify persisted record matches the original booking exactly
        assert get_response.status_code == 200, (
            f"Expected 200 on GET, but got {get_response.status_code}"
        )
        get_body = get_response.json()
        assert json.dumps(get_body, sort_keys=True) == json.dumps(
            original_booking, sort_keys=True
        ), f"Expected persisted booking {original_booking}, but got {get_body}"

    @pytest.mark.parametrize(
        ("case_id", "token"),
        BookingData.invalid_auth_tokens(),
    )
    def test_partial_update_booking_unauthorized(
        self,
        booking_service: BookingService,
        created_booking: dict[str, Any],
        case_id: str,
        token: str | None,
    ) -> None:
        """Verify that unauthorized PATCH requests are rejected without mutating data."""
        # Arrange: Extract original booking state and generate a mutated partial payload
        booking_id = created_booking["bookingid"]
        original_booking = created_booking["booking"]
        payload = BookingData.mutated_booking_fields(
            original_booking, "firstname", "lastname"
        )
        # Act: Attempt to partially update the booking with an invalid or missing token
        patch_response = booking_service.partial_update_booking(
            booking_id, payload, token
        )
        # Assert: Audit note - Restful-Booker returns 403 Forbidden instead of 401
        # (HTTP 401 standard compliance is audited in test_partial_update_booking_unauthorized_returns_401)
        assert patch_response.status_code == 403, (
            f"[{case_id}] Expected 403, but got {patch_response.status_code}"
        )
        assert patch_response.text == "Forbidden", (
            f"[{case_id}] Expected 'Forbidden' response body, but got {patch_response.text}"
        )
        # Act: Retrieve the booking via GET /booking/{id} to confirm zero side effects
        get_response = booking_service.get_booking(booking_id)
        # Assert: Verify persisted record was not modified by the rejected PATCH
        assert get_response.status_code == 200, (
            f"[{case_id}] Expected 200 on GET, but got {get_response.status_code}"
        )
        get_body = get_response.json()
        assert json.dumps(get_body, sort_keys=True) == json.dumps(
            original_booking, sort_keys=True
        ), (
            f"[{case_id}] Security breach: booking mutated after 403. "
            f"Expected {original_booking}, but got {get_body}"
        )

    @pytest.mark.parametrize(
        ("case_id", "booking_id"),
        BookingData.invalid_booking_ids(),
    )
    def test_partial_update_booking_not_found(
        self,
        booking_service: BookingService,
        auth_token: str,
        case_id: str,
        booking_id: Any,
    ) -> None:
        """Verify that partially updating invalid booking IDs is rejected."""
        # Arrange: Generate a valid booking payload; booking_id via parametrize
        payload = BookingData.valid_booking_payload()
        # Act: Attempt to partially update a non-existent or invalid booking ID via PATCH
        response = booking_service.partial_update_booking(
            booking_id, payload, auth_token
        )
        # Assert: Audit note - Restful-Booker returns 405 Method Not Allowed instead of 404
        # (HTTP 404 standard compliance is audited in test_partial_update_booking_not_found_returns_404)
        assert response.status_code == 405, (
            f"[{case_id}] Expected 405, but got {response.status_code}"
        )
        assert response.text == "Method Not Allowed", (
            f"[{case_id}] Expected 'Method Not Allowed' response body, but got {response.text}"
        )

    def test_partial_update_deleted_booking_not_found(
        self,
        booking_service: BookingService,
        auth_token: str,
        deleted_booking_id: int,
    ) -> None:
        """Verify that partially updating a deleted booking ID is rejected."""
        # Arrange: Use module-scoped deleted booking ID and a valid booking payload
        payload = BookingData.valid_booking_payload()
        # Act: Attempt to partially update the deleted booking ID via PATCH
        response = booking_service.partial_update_booking(
            deleted_booking_id, payload, auth_token
        )
        # Assert: Audit note - Restful-Booker returns 405 Method Not Allowed instead of 404
        # (HTTP 404 standard compliance is audited in test_partial_update_booking_not_found_returns_404)
        assert response.status_code == 405, (
            f"Expected 405, but got {response.status_code}"
        )
        assert response.text == "Method Not Allowed", (
            f"Expected 'Method Not Allowed' response body, but got {response.text}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker overwrites omitted checkout with "
            "'0NaN-aN-aN' on partial nested bookingdates PATCH instead of "
            "deep merging per RFC 7396"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_partial_update_booking_nested_dates(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
    ) -> None:
        """Audit that patching only checkin preserves existing checkout."""
        # Arrange: Extract booking, build nested checkin patch, and oracles
        booking_id = created_booking["bookingid"]
        original_booking = created_booking["booking"]
        payload = {
            "bookingdates": BookingData.shifted_date_field(
                original_booking, "checkin", -1
            )
        }
        expected_booking = original_booking | {
            "bookingdates": original_booking["bookingdates"] | payload["bookingdates"]
        }
        defective_booking = expected_booking | {
            "bookingdates": payload["bookingdates"] | {"checkout": "0NaN-aN-aN"}
        }
        expected_json = json.dumps(expected_booking, sort_keys=True)
        defective_json = json.dumps(defective_booking, sort_keys=True)
        expected_checkout = original_booking["bookingdates"]["checkout"]
        # Act: Partially update only checkin inside bookingdates via PATCH
        patch_response = booking_service.partial_update_booking(
            booking_id, payload, auth_token
        )
        # Assert: Fail hard on unexpected HTTP status or payload; audit checkout
        if patch_response.status_code != 200:
            pytest.fail(f"Expected 200, but got {patch_response.status_code}")
        patch_body = patch_response.json()
        patch_json = json.dumps(patch_body, sort_keys=True)
        if patch_json not in {expected_json, defective_json}:
            pytest.fail(
                f"Expected documented defect ({defective_booking}) or "
                f"{expected_booking}, but got {patch_body}"
            )
        assert patch_body["bookingdates"]["checkout"] == expected_checkout, (
            f"Expected checkout {expected_checkout}, "
            f"but got {patch_body['bookingdates']['checkout']}"
        )
        # Act: Retrieve the updated booking via GET /booking/{id} to confirm persistence
        get_response = booking_service.get_booking(booking_id)
        # Assert: Fail hard on unexpected GET status or payload; audit persisted checkout
        if get_response.status_code != 200:
            pytest.fail(f"Expected 200 on GET, but got {get_response.status_code}")
        get_body = get_response.json()
        get_json = json.dumps(get_body, sort_keys=True)
        if get_json not in {expected_json, defective_json}:
            pytest.fail(
                f"Expected documented defect ({defective_booking}) or "
                f"{expected_booking}, but got {get_body}"
            )
        assert get_body["bookingdates"]["checkout"] == expected_checkout, (
            f"Expected persisted checkout {expected_checkout}, "
            f"but got {get_body['bookingdates']['checkout']}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 403 Forbidden instead of "
            "401 Unauthorized when credentials are missing on PATCH per RFC 9110"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_partial_update_booking_unauthorized_returns_401(
        self,
        booking_service: BookingService,
        created_booking: dict[str, Any],
    ) -> None:
        """Audit that an unauthenticated PATCH request should return HTTP 401."""
        # Arrange: Extract booking ID and generate a valid booking payload
        booking_id = created_booking["bookingid"]
        payload = BookingData.valid_booking_payload()
        # Act: Attempt to partially update the booking without an authentication token
        response = booking_service.partial_update_booking(
            booking_id, payload, token=None
        )
        # Assert: Expect standard 401 Unauthorized status code
        if response.status_code not in {401, 403}:
            pytest.fail(
                "Expected documented defect (403) or 401 Unauthorized, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 401, (
            f"Expected 401 Unauthorized, but got {response.status_code}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 405 Method Not Allowed instead of "
            "404 Not Found when patching a non-existent booking ID per RFC 9110"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_partial_update_booking_not_found_returns_404(
        self,
        booking_service: BookingService,
        auth_token: str,
        deleted_booking_id: int,
    ) -> None:
        """Audit that patching a non-existent booking ID should return HTTP 404."""
        # Arrange: Use module-scoped deleted booking ID and a valid booking payload
        payload = BookingData.valid_booking_payload()
        # Act: Attempt to partially update the non-existent booking via PATCH
        response = booking_service.partial_update_booking(
            deleted_booking_id, payload, auth_token
        )
        # Assert: Expect standard 404 Not Found status code
        if response.status_code not in {404, 405}:
            pytest.fail(
                "Expected documented defect (405) or 404 Not Found, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 404, (
            f"Expected 404 Not Found, but got {response.status_code}"
        )


@pytest.mark.api
class TestDeleteBooking:
    """Test suite for the /booking/{id} deletion endpoint."""

    @pytest.mark.smoke
    def test_delete_and_verify_booking(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
    ) -> None:
        """Verify booking deletion via DELETE and removal persistence via GET."""
        # Arrange: Extract booking ID from precondition fixture
        booking_id = created_booking["bookingid"]
        # Act: Delete the existing booking via DELETE /booking/{id}
        delete_response = booking_service.delete_booking(booking_id, auth_token)
        # Assert: Audit note - Restful-Booker returns 201 Created instead of 200/202/204
        # (RFC 9110 compliance is audited in test_delete_booking_returns_valid_rfc_status)
        assert delete_response.status_code == 201, (
            f"Expected 201, but got {delete_response.status_code}"
        )
        assert delete_response.text == "Created", (
            f"Expected 'Created' response body, but got {delete_response.text}"
        )
        # Act: Attempt to retrieve the deleted booking via GET /booking/{id}
        get_response = booking_service.get_booking(booking_id)
        # Assert: Verify persisted record no longer exists in the database
        assert get_response.status_code == 404, (
            f"Expected 404 on GET after DELETE, but got {get_response.status_code}"
        )
        assert get_response.text == "Not Found", (
            f"Expected 'Not Found' response body, but got {get_response.text}"
        )

    def test_delete_booking_already_deleted(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
    ) -> None:
        """Verify that deleting an already deleted booking is rejected."""
        # Arrange: Extract booking ID from precondition fixture
        booking_id = created_booking["bookingid"]
        # Act: Delete the booking for the first time
        first_response = booking_service.delete_booking(booking_id, auth_token)
        # Assert: Verify initial deletion succeeded before testing repeat DELETE
        assert first_response.status_code == 201, (
            f"Expected 201 on first DELETE, but got {first_response.status_code}"
        )
        # Act: Attempt to delete the exact same booking ID a second time
        second_response = booking_service.delete_booking(booking_id, auth_token)
        # Assert: Audit note - Restful-Booker returns 405 Method Not Allowed instead of 404
        # (HTTP 404 standard compliance is audited in test_delete_booking_not_found_returns_404)
        assert second_response.status_code == 405, (
            f"Expected 405 on second DELETE, but got {second_response.status_code}"
        )
        assert second_response.text == "Method Not Allowed", (
            f"Expected 'Method Not Allowed' response body, but got {second_response.text}"
        )

    @pytest.mark.parametrize(
        ("case_id", "token"),
        BookingData.invalid_auth_tokens(),
    )
    def test_delete_booking_unauthorized(
        self,
        booking_service: BookingService,
        created_booking: dict[str, Any],
        case_id: str,
        token: str | None,
    ) -> None:
        """Verify unauthorized DELETE requests are rejected without data loss."""
        # Arrange: Extract original booking state from precondition fixture
        booking_id = created_booking["bookingid"]
        original_booking = created_booking["booking"]
        # Act: Attempt to delete the booking with an invalid or missing token
        delete_response = booking_service.delete_booking(booking_id, token)
        # Assert: Audit note - Restful-Booker returns 403 Forbidden instead of 401
        # (HTTP 401 standard compliance is audited in test_delete_booking_unauthorized_returns_401)
        assert delete_response.status_code == 403, (
            f"[{case_id}] Expected 403, but got {delete_response.status_code}"
        )
        assert delete_response.text == "Forbidden", (
            f"[{case_id}] Expected 'Forbidden' response body, but got {delete_response.text}"
        )
        # Act: Retrieve the booking via GET /booking/{id} to confirm zero side effects
        get_response = booking_service.get_booking(booking_id)
        # Assert: Verify persisted record still exists and was not modified
        assert get_response.status_code == 200, (
            f"[{case_id}] Expected 200 on GET, but got {get_response.status_code}"
        )
        get_body = get_response.json()
        assert json.dumps(get_body, sort_keys=True) == json.dumps(
            original_booking, sort_keys=True
        ), (
            f"[{case_id}] Security breach: booking mutated after 403. "
            f"Expected {original_booking}, but got {get_body}"
        )

    @pytest.mark.parametrize(
        ("case_id", "booking_id"),
        BookingData.invalid_booking_ids(),
    )
    def test_delete_booking_not_found(
        self,
        booking_service: BookingService,
        auth_token: str,
        case_id: str,
        booking_id: Any,
    ) -> None:
        """Verify that deleting non-existent or invalid booking IDs is rejected."""
        # Arrange: Provided via parametrize (case_id and booking_id)
        # Act: Attempt to delete a non-existent or invalid booking ID via DELETE
        response = booking_service.delete_booking(booking_id, auth_token)
        # Assert: Audit note - Restful-Booker returns 405 Method Not Allowed instead of 404
        # (HTTP 404 standard compliance is audited in test_delete_booking_not_found_returns_404)
        assert response.status_code == 405, (
            f"[{case_id}] Expected 405, but got {response.status_code}"
        )
        assert response.text == "Method Not Allowed", (
            f"[{case_id}] Expected 'Method Not Allowed' response body, but got {response.text}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 201 Created instead of "
            "200, 202, or 204 when deleting a booking resource per RFC 9110 §9.3.5"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_delete_booking_returns_valid_rfc_status(
        self,
        booking_service: BookingService,
        auth_token: str,
        created_booking: dict[str, Any],
    ) -> None:
        """Audit that DELETE /booking/{id} returns 200, 202, or 204 per RFC 9110."""
        # Arrange: Extract booking ID from precondition fixture
        booking_id = created_booking["bookingid"]
        # Act: Delete the existing booking via DELETE /booking/{id}
        response = booking_service.delete_booking(booking_id, auth_token)
        # Assert: Expect a standard RFC 9110 §9.3.5 DELETE status (200, 202, or 204)
        if response.status_code not in {200, 201, 202, 204}:
            pytest.fail(
                "Expected documented defect (201) or RFC 9110 DELETE status "
                f"(200, 202, 204), but got {response.status_code}"
            )
        assert response.status_code in {200, 202, 204}, (
            "Expected RFC 9110 DELETE status (200, 202, or 204), "
            f"but got {response.status_code}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 403 Forbidden instead of "
            "401 Unauthorized when credentials are missing on DELETE per RFC 9110"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_delete_booking_unauthorized_returns_401(
        self,
        booking_service: BookingService,
        created_booking: dict[str, Any],
    ) -> None:
        """Audit that an unauthenticated DELETE request should return HTTP 401."""
        # Arrange: Extract booking ID from precondition fixture
        booking_id = created_booking["bookingid"]
        # Act: Attempt to delete the booking without an authentication token
        response = booking_service.delete_booking(booking_id, token=None)
        # Assert: Expect standard 401 Unauthorized status code
        if response.status_code not in {401, 403}:
            pytest.fail(
                "Expected documented defect (403) or 401 Unauthorized, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 401, (
            f"Expected 401 Unauthorized, but got {response.status_code}"
        )

    @pytest.mark.xfail(
        reason=(
            "Audit defect: Restful-Booker returns 405 Method Not Allowed instead of "
            "404 Not Found when deleting a non-existent booking ID per RFC 9110"
        ),
        raises=AssertionError,
        strict=True,
    )
    def test_delete_booking_not_found_returns_404(
        self,
        booking_service: BookingService,
        auth_token: str,
        deleted_booking_id: int,
    ) -> None:
        """Audit that deleting a non-existent booking ID should return HTTP 404."""
        # Arrange: Handled via the module-scoped deleted_booking_id fixture
        # Act: Attempt to delete the non-existent booking via DELETE /booking/{id}
        response = booking_service.delete_booking(deleted_booking_id, auth_token)
        # Assert: Expect standard 404 Not Found status code
        if response.status_code not in {404, 405}:
            pytest.fail(
                "Expected documented defect (405) or 404 Not Found, "
                f"but got {response.status_code}"
            )
        assert response.status_code == 404, (
            f"Expected 404 Not Found, but got {response.status_code}"
        )
