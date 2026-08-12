from __future__ import annotations

import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.exceptions import UnprocessableWebhookPayload
from bookings.models import BookingRequest
from bookings.serializers import (
    BookingRequestSerializer,
    LSASearchQuerySerializer,
    LSAProfileSerializer,
    PaymentWebhookSerializer,
)
from bookings.services import (
    create_booking,
    process_payment_webhook,
    search_available_lsas,
)

logger = logging.getLogger(__name__)


class BookingCreateAPIView(APIView):
    def post(self, request):
        serializer = BookingRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = create_booking(**serializer.validated_data).booking
        return Response(
            BookingRequestSerializer(booking).data, status=status.HTTP_201_CREATED
        )


class LSASearchAPIView(APIView):
    def get(self, request):
        serializer = LSASearchQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        queryset = search_available_lsas(
            skill_slugs=serializer.validated_data["skills"],
            available_from=serializer.validated_data.get("available_from"),
            available_to=serializer.validated_data.get("available_to"),
        )
        data = LSAProfileSerializer(queryset, many=True).data
        logger.info("lsa_search_completed", extra={"result_count": len(data)})
        return Response(
            {"results": data, "count": len(data)}, status=status.HTTP_200_OK
        )


class PaymentWebhookAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = PaymentWebhookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payment, booking, created = process_payment_webhook(
                payload=serializer.validated_data
            )
        except BookingRequest.DoesNotExist as exc:
            raise UnprocessableWebhookPayload(
                detail="booking_id does not exist."
            ) from exc

        return Response(
            {
                "payment_id": payment.pk,
                "booking_id": booking.pk,
                "payment_status": payment.status,
                "booking_status": booking.status,
                "idempotent": not created,
            },
            status=status.HTTP_200_OK,
        )
