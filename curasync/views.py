
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache

from accounts.models import PatientProfile


# ==========================================
# HOMEPAGE
# ==========================================

def home(request):

    return render(request, "index.html")


# ==========================================
# PATIENT LOGIN
# ==========================================

@never_cache
def patient_login(request):

    if (
        request.user.is_authenticated
        and request.user.role == "patient"
    ):

        if PatientProfile.objects.filter(
            user=request.user
        ).exists():

            return redirect("patient_dashboard")

        return redirect("patient_register")

    return render(
        request,
        "auth/patient_login.html"
    )


# ==========================================
# DOCTOR LOGIN
# ==========================================

def doctor_login(request):

    return render(
        request,
        "auth/doctor_login.html"
    )


# ==========================================
# ADMIN LOGIN
# ==========================================

def admin_login(request):

    return render(
        request,
        "auth/admin_login.html"
    )
