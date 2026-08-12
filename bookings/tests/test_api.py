from datetime import timedelta

import pytest
import requests
from django.utils import timezone

from bookings.exceptions import ThirdPartyServiceError
from bookings.models import BookingRequest, Payment
from bookings.services import MockPaymentGatewayClient


@pytest.mark.django_db
def test_successful_booking_creation(api_client, parent, lsa_profile):
    start = timezone.now() + timedelta(days=2)
    end = start + timedelta(hours=1)

    response = api_client.post(
        "/api/v1/bookings/",
        {
            "parent_id": parent.id,
            "lsa_profile_id": lsa_profile.id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "notes": "Weekly reading support.",
        },
        format="json",
    )

    assert response.status_code == 201
    assert BookingRequest.objects.count() == 1
    booking = BookingRequest.objects.get()
    assert booking.status == BookingRequest.Status.PENDING
    assert response.data["status"] == BookingRequest.Status.PENDING


@pytest.mark.django_db
def test_overlapping_booking_rejected(
    api_client, existing_booking, parent, lsa_profile, booking_window
):
    start, end = booking_window
    response = api_client.post(
        "/api/v1/bookings/",
        {
            "parent_id": parent.id,
            "lsa_profile_id": lsa_profile.id,
            "start_time": (
                start + timedelta(minutes=15)
            ).isoformat(),
            "end_time": (end + timedelta(minutes=15)).isoformat(),
            "notes": "Overlapping request.",
        },
        format="json",
    )

    assert response.status_code == 409
    assert BookingRequest.objects.count() == 1


@pytest.mark.django_db
def test_optimized_lsa_search_query_validation(
    api_client,
    available_lsa_profile,
    existing_booking,
    booking_window,
):
    start, end = booking_window

    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    with CaptureQueriesContext(connection) as context:
        response = api_client.get(
            "/api/v1/lsas/search/",
            {
                "skills": "math,reading",
                "available_from": start.isoformat(),
                "available_to": end.isoformat(),
            },
        )

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert len(context) <= 3
    returned = response.data["results"][0]
    assert returned["email"] == available_lsa_profile.email
    assert {skill["slug"] for skill in returned["skills"]} == {"math", "reading"}


@pytest.mark.django_db
def test_webhook_idempotency_and_state_transition(api_client, parent, lsa_profile):
    start = timezone.now() + timedelta(days=3)
    end = start + timedelta(hours=1)
    booking = BookingRequest.objects.create(
        parent=parent,
        lsa_profile=lsa_profile,
        start_time=start,
        end_time=end,
        status=BookingRequest.Status.PENDING,
    )

    payload = {
        "event_id": "evt_123",
        "transaction_id": "txn_123",
        "booking_id": booking.id,
        "provider": "mockpay",
        "status": Payment.Status.SUCCEEDED,
        "payload_signature": "sig_abc",
    }

    first = api_client.post("/api/v1/payments/webhook/", payload, format="json")
    second = api_client.post("/api/v1/payments/webhook/", payload, format="json")

    booking.refresh_from_db()
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.data["booking_status"] == BookingRequest.Status.CONFIRMED
    assert second.data["idempotent"] is True
    assert booking.status == BookingRequest.Status.CONFIRMED
    assert Payment.objects.count() == 1


@pytest.mark.django_db
def test_third_party_api_failure_and_exception_handling(monkeypatch):
    client = MockPaymentGatewayClient(
        base_url="https://payment.example.test",
        retries=2,
        timeout=0.1,
    )

    def raise_timeout(*args, **kwargs):
        raise requests.Timeout("gateway timeout")

    monkeypatch.setattr(client.session, "post", raise_timeout)

    with pytest.raises(ThirdPartyServiceError) as exc_info:
        client.verify_payment(transaction_id="txn_001", signature="sig_001")

    assert exc_info.value.status_code == 502
