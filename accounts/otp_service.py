
import re
import secrets

from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import (
    make_password,
    check_password,
)
from django.db import transaction
from django.utils import timezone

from .models import OTPVerification, User


# ==========================================
# OTP CONFIGURATION
# ==========================================

OTP_EXPIRY_MINUTES = 5
OTP_RESEND_SECONDS = 60
OTP_MAX_ATTEMPTS = 5


# ==========================================
# VALIDATE PHONE NUMBER
# ==========================================

def validate_phone(phone):

    return bool(
        re.fullmatch(r"\+91[6-9]\d{9}", phone)
    )


# ==========================================
# GENERATE SECURE OTP
# ==========================================

def generate_otp():

    return f"{secrets.randbelow(1000000):06d}"


# ==========================================
# SEND OTP - DEVELOPMENT MODE
# ==========================================

def deliver_otp(phone, otp):

    if not settings.DEBUG or not getattr(
        settings, "OTP_CONSOLE_DELIVERY", False
    ):
        raise RuntimeError(
            "SMS delivery service is not configured."
        )

    print("\n" + "=" * 45)
    print("CURASYNC - DEVELOPMENT OTP")
    print(f"Mobile Number : {phone}")
    print(f"OTP           : {otp}")
    print("Valid for     : 5 minutes")
    print("=" * 45 + "\n")


# ==========================================
# CREATE AND SEND OTP
# ==========================================

@transaction.atomic
def send_otp(phone):

    if not validate_phone(phone):

        return {
            "success": False,
            "message": "Invalid mobile number."
        }

    if not settings.DEBUG or not getattr(
        settings, "OTP_CONSOLE_DELIVERY", False
    ):
        return {
            "success": False,
            "message": "OTP delivery is unavailable."
        }

    # Prevent staff accounts from using patient OTP login

    if User.objects.filter(phone=phone).exclude(
        role="patient"
    ).exists():

        return {
            "success": False,
            "message": "Unable to send OTP."
        }

    now = timezone.now()

    otp = generate_otp()

    otp_record, created = (
        OTPVerification.objects.select_for_update()
        .get_or_create(
            phone=phone,
            defaults={
                "otp_hash": make_password(otp),
                "last_sent_at": now,
                "expires_at": now + timedelta(
                    minutes=OTP_EXPIRY_MINUTES
                ),
            }
        )
    )

    if not created:

        elapsed_seconds = (
            now - otp_record.last_sent_at
        ).total_seconds()

        if elapsed_seconds < OTP_RESEND_SECONDS:

            remaining = max(
                1,
                OTP_RESEND_SECONDS - int(elapsed_seconds)
            )

            return {
                "success": False,
                "message": (
                    f"Please wait {remaining} seconds "
                    "before requesting another OTP."
                )
            }

        otp_record.otp_hash = make_password(otp)

        otp_record.last_sent_at = now

        otp_record.expires_at = now + timedelta(
            minutes=OTP_EXPIRY_MINUTES
        )

        otp_record.attempts = 0

        otp_record.is_used = False

        otp_record.verified_at = None

        otp_record.save()

    # Deliver OTP only after the database transaction succeeds

    transaction.on_commit(
        lambda: deliver_otp(phone, otp)
    )

    return {
        "success": True,
        "message": "OTP generated successfully."
    }


# ==========================================
# VERIFY OTP
# ==========================================

@transaction.atomic
def verify_otp(phone, otp):

    if not validate_phone(phone):

        return {
            "success": False,
            "message": "Invalid mobile number."
        }

    if not re.fullmatch(r"\d{6}", str(otp)):

        return {
            "success": False,
            "message": "Enter a valid six-digit OTP."
        }

    try:

        otp_record = (
            OTPVerification.objects.select_for_update()
            .get(phone=phone)
        )

    except OTPVerification.DoesNotExist:

        return {
            "success": False,
            "message": "Please request an OTP first."
        }

    # Check whether OTP was already used

    if otp_record.is_used:

        return {
            "success": False,
            "message": "OTP has already been used."
        }

    # Check expiry

    if otp_record.is_expired:

        return {
            "success": False,
            "message": "OTP has expired. Request a new OTP."
        }

    # Check maximum attempts

    if otp_record.attempts >= OTP_MAX_ATTEMPTS:

        return {
            "success": False,
            "message": (
                "Maximum verification attempts reached. "
                "Request a new OTP."
            )
        }

    # Compare entered OTP with stored hash

    if not check_password(
        str(otp),
        otp_record.otp_hash
    ):

        otp_record.attempts += 1

        otp_record.save(
            update_fields=["attempts"]
        )

        remaining = (
            OTP_MAX_ATTEMPTS - otp_record.attempts
        )

        return {
            "success": False,
            "message": (
                f"Incorrect OTP. "
                f"{remaining} attempts remaining."
            )
        }

    # Mark OTP as successfully verified

    otp_record.is_used = True

    otp_record.verified_at = timezone.now()

    otp_record.save(
        update_fields=[
            "is_used",
            "verified_at",
        ]
    )

    return {
        "success": True,
        "message": "OTP verified successfully."
    }
