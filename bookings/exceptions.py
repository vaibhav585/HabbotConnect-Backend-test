from rest_framework.exceptions import APIException


class BookingConflict(APIException):
    status_code = 409
    default_code = "booking_conflict"
    default_detail = "The requested session overlaps with an existing booking."


class UnprocessableWebhookPayload(APIException):
    status_code = 422
    default_code = "unprocessable_webhook_payload"
    default_detail = "The webhook payload is semantically invalid."


class ThirdPartyServiceError(APIException):
    status_code = 502
    default_code = "third_party_service_error"
    default_detail = (
        "The external service is unavailable or returned an invalid response."
    )
