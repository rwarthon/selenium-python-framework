"""Global Pytest fixtures for test orchestration and dependency injection."""

from collections.abc import Iterator
from typing import Any

import pytest

from data.booking_data import BookingData
from services.booking_service import BookingService


@pytest.fixture(scope="function")
def booking_service() -> Iterator[BookingService]:
    """Provide a clean BookingService instance for Restful-Booker per test function."""
    # Setup: Initialize client with Restful-Booker
    service = BookingService()
    # Deliver the service instance to the test
    yield service
    # Teardown: Close the underlying TCP session after the test finishes
    service.close()


@pytest.fixture(scope="session")
def auth_token() -> str:
    """Fetch and return a valid authentication token once per test session."""
    service = BookingService()
    # Ensure session is always closed even if the HTTP request raises an exception
    try:
        response = service.authenticate(BookingData.valid_auth_payload())
    finally:
        service.close()
    # Precondition check: Abort session setup if authentication fails
    if response.status_code == 200:
        body = response.json()
        if "token" in body:
            return body["token"]
    pytest.fail(
        f"Precondition failed: Could not obtain auth token. "
        f"Status: {response.status_code}, Response: {response.text}"
    )


@pytest.fixture(scope="function")
def created_booking(booking_service: BookingService) -> dict[str, Any]:
    """Create a fresh booking per test function and return its ID and payload."""
    payload = BookingData.valid_booking_payload()
    response = booking_service.create_booking(payload)
    # Precondition check: Abort test setup if booking creation fails
    if response.status_code == 200:
        body = response.json()
        if "bookingid" in body:
            return body
    pytest.fail(
        f"Precondition failed: Could not create booking. "
        f"Status: {response.status_code}, Response: {response.text}"
    )


@pytest.fixture(scope="module")
def deleted_booking_id(auth_token: str) -> int:
    """Create and delete a booking once per module and return its non-existent ID."""
    service = BookingService()
    try:
        create_response = service.create_booking(BookingData.valid_booking_payload())
        if create_response.status_code != 200:
            pytest.fail(
                "Precondition failed: Could not create booking. "
                f"Status: {create_response.status_code}, "
                f"Response: {create_response.text}"
            )
        create_body = create_response.json()
        if "bookingid" not in create_body:
            pytest.fail(
                "Precondition failed: Missing 'bookingid' in create response. "
                f"Response: {create_response.text}"
            )
        booking_id: int = create_body["bookingid"]
        delete_response = service.delete_booking(booking_id, auth_token)
    finally:
        service.close()
    if delete_response.status_code == 201:
        return booking_id
    pytest.fail(
        f"Precondition failed: Could not delete booking {booking_id}. "
        f"Status: {delete_response.status_code}, "
        f"Response: {delete_response.text}"
    )
