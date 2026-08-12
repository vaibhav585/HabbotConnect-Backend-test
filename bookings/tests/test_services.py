from datetime import timedelta

import pytest
from django.utils import timezone

from bookings.models import BookingRequest, Payment
from bookings.services import process_payment_webhook


@pytest.mark.django_db
def test_process_payment_webhook_rejects_duplicate_transaction_id(parent, lsa_profile):
    start = timezone.now() + timedelta(days=4)
    end = start + timedelta(hours=1)
    booking = BookingRequest.objects.create(
        parent=parent,
        lsa_profile=lsa_profile,
        start_time=start,
        end_time=end,
    )

    payload = {
        "event_id": "evt_dup",
        "transaction_id": "txn_dup",
        "booking_id": booking.id,
        "provider": "mockpay",
        "status": Payment.Status.FAILED,
        "payload_signature": "sig_dup",
    }

    payment, updated_booking, created = process_payment_webhook(payload=payload)
    assert created is True
    assert payment.status == Payment.Status.FAILED
    assert updated_booking.status == BookingRequest.Status.FAILED
