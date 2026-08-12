from __future__ import annotations

from django.db import models
from django.db.models import Q
from django.utils import timezone


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Parent(TimeStampedModel):
    first_name = models.CharField(max_length=120)
    last_name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=32)
    child_support_notes = models.TextField(blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["email"]),
        ]

    def __str__(self) -> str:
        return f"{self.first_name} {self.last_name}"


class Skill(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=120, unique=True)

    class Meta:
        indexes = [models.Index(fields=["slug"])]

    def __str__(self) -> str:
        return self.name


class LSAProfile(TimeStampedModel):
    first_name = models.CharField(max_length=120)
    last_name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    biography = models.TextField(blank=True)
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2)
    is_active = models.BooleanField(default=True)
    skills = models.ManyToManyField(
        Skill, through="LSASkill", related_name="lsa_profiles"
    )

    class Meta:
        indexes = [
            models.Index(fields=["is_active"]),
            models.Index(fields=["hourly_rate"]),
        ]

    def __str__(self) -> str:
        return f"{self.first_name} {self.last_name}"


class LSASkill(TimeStampedModel):
    lsa_profile = models.ForeignKey(LSAProfile, on_delete=models.CASCADE)
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["lsa_profile", "skill"], name="uniq_lsa_skill"
            ),
        ]
        indexes = [
            models.Index(fields=["lsa_profile", "skill"]),
            models.Index(fields=["skill", "lsa_profile"]),
        ]


class BookingRequest(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    parent = models.ForeignKey(
        Parent, on_delete=models.CASCADE, related_name="bookings"
    )
    lsa_profile = models.ForeignKey(
        LSAProfile, on_delete=models.CASCADE, related_name="bookings"
    )
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    notes = models.TextField(blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["lsa_profile", "start_time", "end_time"]),
            models.Index(fields=["status", "start_time"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(start_time__lt=models.F("end_time")),
                name="booking_valid_time_window",
            ),
        ]

    def __str__(self) -> str:
        return f"Booking #{self.pk}"

    def transition_to(self, new_status: str) -> None:
        allowed_transitions = {
            self.Status.PENDING: {
                self.Status.CONFIRMED,
                self.Status.FAILED,
                self.Status.CANCELLED,
            },
            self.Status.CONFIRMED: {self.Status.CANCELLED},
            self.Status.FAILED: set(),
            self.Status.CANCELLED: set(),
        }
        if new_status not in allowed_transitions[self.status]:
            raise ValueError(
                f"Invalid booking transition: {self.status} -> {new_status}"
            )
        self.status = new_status
        self.save(update_fields=["status", "updated_at"])


class Payment(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"

    booking = models.ForeignKey(
        BookingRequest, on_delete=models.CASCADE, related_name="payments"
    )
    provider = models.CharField(max_length=64)
    event_id = models.CharField(max_length=128, unique=True)
    transaction_id = models.CharField(max_length=128, unique=True)
    payload_signature = models.CharField(max_length=255)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["booking", "status"]),
            models.Index(fields=["transaction_id"]),
        ]

    def mark_processed(self, status: str) -> None:
        self.status = status
        self.processed_at = timezone.now()
        self.save(update_fields=["status", "processed_at", "updated_at"])
