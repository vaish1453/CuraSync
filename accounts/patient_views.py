
import json
import uuid

from django.contrib.auth import login
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.cache import never_cache

from .models import User, PatientProfile
from .otp_service import send_otp, verify_otp
from .serializers import PhoneSerializer, OTPVerifySerializer


# ==========================================
# READ JSON REQUEST
# ==========================================

def read_json(request):

    try:
        data = json.loads(request.body)

        if isinstance(data, dict):
            return data

        return None

    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


# ==========================================
# SEND OTP API
# ==========================================

@require_POST
@csrf_protect
@never_cache
def send_patient_otp(request):

    data = read_json(request)

    if data is None:

        return JsonResponse({
            "success": False,
            "message": "Invalid request data."
        }, status=400)

    serializer = PhoneSerializer(data=data)

    if not serializer.is_valid():

        return JsonResponse({
            "success": False,
            "message": "Enter a valid mobile number."
        }, status=400)

    phone = serializer.validated_data["phone"]

    result = send_otp(phone)

    return JsonResponse(
        result,
        status=200 if result["success"] else 400
    )


# ==========================================
# VERIFY OTP AND AUTHENTICATE PATIENT
# ==========================================

@require_POST
@csrf_protect
@never_cache
@transaction.atomic
def verify_patient_otp(request):

    data = read_json(request)

    if data is None:

        return JsonResponse({
            "success": False,
            "message": "Invalid request data."
        }, status=400)

    serializer = OTPVerifySerializer(data=data)

    if not serializer.is_valid():

        return JsonResponse({
            "success": False,
            "message": "Invalid mobile number or OTP."
        }, status=400)

    phone = serializer.validated_data["phone"]
    otp = serializer.validated_data["otp"]

    # Verify OTP

    result = verify_otp(phone, otp)

    if not result["success"]:

        return JsonResponse(
            result,
            status=400
        )

    # Retrieve or create patient account

    user, created = User.objects.get_or_create(

        phone=phone,

        defaults={
            "username": f"patient_{uuid.uuid4().hex}",
            "role": "patient",
            "is_active": True,
        }
    )

    # Restrict access to patient accounts

    if user.role != "patient" or not user.is_active:

        return JsonResponse({
            "success": False,
            "message": "Unable to access this account."
        }, status=403)

    # Patients do not use passwords

    if created:

        user.set_unusable_password()

        user.save(
            update_fields=["password"]
        )

    # Create Django authenticated session

    login(
        request,
        user,
        backend="django.contrib.auth.backends.ModelBackend"
    )

    # Check patient registration status

    profile_exists = PatientProfile.objects.filter(
        user=user
    ).exists()

    if profile_exists:

        redirect_url = "/patient/dashboard/"

    else:

        redirect_url = "/patient/register/"

    return JsonResponse({

        "success": True,

        "message": "OTP verified successfully.",

        "new_account": created,

        "profile_completed": profile_exists,

        "redirect_url": redirect_url

    })
