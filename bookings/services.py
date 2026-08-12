from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Iterable

import requests
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Prefetch, Q

from bookings.exceptions import (
    BookingConflict,
    ThirdPartyServiceError,
    UnprocessableWebhookPayload,
)
from bookings.models import BookingRequest, LSAProfile, Payment, Skill

logger = logging.getLogger(__name__)


def _overlapping_booking_queryset(lsa_profile_id: int, start_time, end_time):
    return BookingRequest.objects.filter(
        lsa_profile_id=lsa_profile_id,
        status__in=[BookingRequest.Status.PENDING, BookingRequest.Status.CONFIRMED],
        start_time__lt=end_time,
        end_time__gt=start_time,
    )


@dataclass(frozen=True)
class BookingCreationResult:
    booking: BookingRequest
    created: bool


def create_booking(
    *, parent, lsa_profile, start_time, end_time, notes: str = ""
) -> BookingCreationResult:
    with transaction.atomic():
        LSAProfile.objects.select_for_update().filter(pk=lsa_profile.pk).get()
        if _overlapping_booking_queryset(lsa_profile.pk, start_time, end_time).exists():
            raise BookingConflict()
        booking = BookingRequest.objects.create(
            parent=parent,
            lsa_profile=lsa_profile,
            start_time=start_time,
            end_time=end_time,
            notes=notes,
            status=BookingRequest.Status.PENDING,
        )
        logger.info(
            "booking_created",
            extra={
                "booking_id": booking.pk,
                "lsa_profile_id": lsa_profile.pk,
                "parent_id": parent.pk,
            },
        )
        return BookingCreationResult(booking=booking, created=True)


def search_available_lsas(
    *, skill_slugs: Iterable[str], available_from=None, available_to=None
):
    skill_slugs = list(skill_slugs)
    queryset = LSAProfile.objects.filter(is_active=True)

    if skill_slugs:
        queryset = queryset.filter(skills__slug__in=skill_slugs).annotate(
            matching_skills=Count(
                "skills",
                filter=Q(skills__slug__in=skill_slugs),
                distinct=True,
            )
        )
        queryset = queryset.filter(matching_skills=len(skill_slugs))

    if available_from and available_to:
        conflict_subquery = _overlapping_booking_queryset(
            OuterRef("pk"), available_from, available_to
        )
        queryset = queryset.annotate(has_conflict=Exists(conflict_subquery)).filter(
            has_conflict=False
        )

    queryset = queryset.prefetch_related(
        Prefetch("skills", queryset=Skill.objects.only("name", "slug").order_by("name"))
    )
    return queryset.distinct().order_by("hourly_rate", "id")


def process_payment_webhook(*, payload: dict) -> tuple[Payment, BookingRequest, bool]:
    with transaction.atomic():
        booking = BookingRequest.objects.select_for_update().get(
            pk=payload["booking_id"]
        )

        payment, created = Payment.objects.get_or_create(
            event_id=payload["event_id"],
            defaults={
                "booking": booking,
                "provider": payload["provider"],
                "transaction_id": payload["transaction_id"],
                "payload_signature": payload["payload_signature"],
                "status": Payment.Status.PENDING,
            },
        )

        if not created:
            if payment.booking_id != booking.pk:
                raise UnprocessableWebhookPayload(
                    detail="event_id already linked to another booking."
                )
            logger.info(
                "duplicate_payment_webhook_ignored",
                extra={"event_id": payment.event_id},
            )
            return payment, booking, False

        payment.status = payload["status"]
        payment.processed_at = None
        payment.save(update_fields=["status", "processed_at", "updated_at"])

        if payload["status"] == Payment.Status.SUCCEEDED:
            booking.transition_to(BookingRequest.Status.CONFIRMED)
        elif payload["status"] == Payment.Status.FAILED:
            booking.transition_to(BookingRequest.Status.FAILED)
        else:
            raise UnprocessableWebhookPayload(detail="Unsupported payment status.")

        payment.mark_processed(payload["status"])
        logger.info(
            "payment_webhook_processed",
            extra={
                "payment_id": payment.pk,
                "booking_id": booking.pk,
                "status": payment.status,
            },
        )
        return payment, booking, True


class MockPaymentGatewayClient:
    def __init__(self, base_url: str, timeout: float = 3.0, retries: int = 3):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.session = requests.Session()

    def verify_payment(self, *, transaction_id: str, signature: str) -> dict:
        last_error: Exception | None = None
        for attempt in range(1, self.retries + 1):
            try:
                response = self.session.post(
                    f"{self.base_url}/verify",
                    json={"transaction_id": transaction_id, "signature": signature},
                    timeout=self.timeout,
                )
                response.raise_for_status()
                payload = response.json()
                logger.info(
                    "third_party_verification_succeeded",
                    extra={"transaction_id": transaction_id},
                )
                return payload
            except (
                requests.Timeout,
                requests.ConnectionError,
                requests.HTTPError,
                ValueError,
            ) as exc:
                last_error = exc
                logger.warning(
                    "third_party_verification_retry",
                    extra={
                        "transaction_id": transaction_id,
                        "attempt": attempt,
                    },
                )
                if attempt < self.retries:
                    time.sleep(0.25 * (2 ** (attempt - 1)))
        raise ThirdPartyServiceError(detail=str(last_error) if last_error else None)
