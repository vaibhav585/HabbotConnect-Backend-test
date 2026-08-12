from __future__ import annotations

from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from bookings.models import BookingRequest, LSAProfile, Parent, Payment, Skill


class ParentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Parent
        fields = [
            "id",
            "first_name",
            "last_name",
            "email",
            "phone_number",
            "child_support_notes",
        ]


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ["id", "name", "slug"]


class LSAProfileSerializer(serializers.ModelSerializer):
    skills = SkillSerializer(many=True, read_only=True)

    class Meta:
        model = LSAProfile
        fields = [
            "id",
            "first_name",
            "last_name",
            "email",
            "biography",
            "hourly_rate",
            "is_active",
            "skills",
        ]


class BookingRequestSerializer(serializers.ModelSerializer):
    parent_id = serializers.PrimaryKeyRelatedField(
        source="parent",
        queryset=Parent.objects.all(),
        write_only=True,
    )
    lsa_profile_id = serializers.PrimaryKeyRelatedField(
        source="lsa_profile",
        queryset=LSAProfile.objects.all(),
        write_only=True,
    )

    class Meta:
        model = BookingRequest
        fields = [
            "id",
            "parent_id",
            "lsa_profile_id",
            "start_time",
            "end_time",
            "notes",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "status", "created_at"]

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError(
                {"end_time": "end_time must be after start_time."}
            )
        return attrs


class LSASearchQuerySerializer(serializers.Serializer):
    skills = serializers.CharField(required=False, allow_blank=True)
    available_from = serializers.CharField(required=False, allow_blank=False)
    available_to = serializers.CharField(required=False, allow_blank=False)

    def validate(self, attrs):
        available_from = attrs.get("available_from")
        available_to = attrs.get("available_to")
        if bool(available_from) ^ bool(available_to):
            raise serializers.ValidationError(
                {
                    "availability": "available_from and available_to must be provided together."
                }
            )

        if available_from and available_to:
            parsed_start = parse_datetime(available_from)
            parsed_end = parse_datetime(available_to)
            if parsed_start is None or parsed_end is None:
                message = (
                    "available_from and available_to must be valid ISO-8601 datetimes."
                )
                raise serializers.ValidationError({"availability": message})
            if parsed_end <= parsed_start:
                raise serializers.ValidationError(
                    {"availability": "available_to must be later than available_from."}
                )
            attrs["available_from"] = parsed_start
            attrs["available_to"] = parsed_end
        if attrs.get("skills"):
            attrs["skills"] = [
                skill.strip() for skill in attrs["skills"].split(",") if skill.strip()
            ]
        else:
            attrs["skills"] = []
        return attrs


class PaymentWebhookSerializer(serializers.Serializer):
    event_id = serializers.CharField(max_length=128)
    transaction_id = serializers.CharField(max_length=128)
    booking_id = serializers.IntegerField()
    provider = serializers.CharField(max_length=64)
    status = serializers.ChoiceField(
        choices=[Payment.Status.SUCCEEDED, Payment.Status.FAILED]
    )
    payload_signature = serializers.CharField(max_length=255)
