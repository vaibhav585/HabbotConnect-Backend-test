from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import BookingRequest, LSAProfile, Parent, Skill


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def parent(db):
    return Parent.objects.create(
        first_name="Ava",
        last_name="Patel",
        email="ava.parent@example.com",
        phone_number="+44123456789",
        child_support_notes="Prefers afternoon sessions.",
    )


@pytest.fixture
def math_skill(db):
    return Skill.objects.create(name="Mathematics", slug="math")


@pytest.fixture
def reading_skill(db):
    return Skill.objects.create(name="Reading", slug="reading")


@pytest.fixture
def lsa_profile(db, math_skill, reading_skill):
    profile = LSAProfile.objects.create(
        first_name="Noah",
        last_name="Lewis",
        email="noah.lsa@example.com",
        biography="Experienced in structured learning support.",
        hourly_rate="42.00",
    )
    profile.skills.add(math_skill, reading_skill)
    return profile


@pytest.fixture
def other_lsa_profile(db, math_skill):
    profile = LSAProfile.objects.create(
        first_name="Mia",
        last_name="Khan",
        email="mia.lsa@example.com",
        biography="Specializes in numeracy support.",
        hourly_rate="38.00",
    )
    profile.skills.add(math_skill)
    return profile


@pytest.fixture
def available_lsa_profile(db, math_skill, reading_skill):
    profile = LSAProfile.objects.create(
        first_name="Zara",
        last_name="Hughes",
        email="zara.lsa@example.com",
        biography="Available for structured reading and numeracy support.",
        hourly_rate="45.00",
    )
    profile.skills.add(math_skill, reading_skill)
    return profile


@pytest.fixture
def booking_window():
    start = timezone.now() + timedelta(days=1)
    end = start + timedelta(hours=1)
    return start, end


@pytest.fixture
def existing_booking(db, parent, lsa_profile, booking_window):
    start, end = booking_window
    return BookingRequest.objects.create(
        parent=parent,
        lsa_profile=lsa_profile,
        start_time=start,
        end_time=end,
        status=BookingRequest.Status.CONFIRMED,
        notes="Existing confirmed session.",
    )
