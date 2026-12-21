from django.shortcuts import render
from django.db.models import Q
from django.core.paginator import Paginator
from django.views.decorators.cache import never_cache

from accounts.models import PatientProfile

from departments.admin_views import (
    admin_required,
    admin_context,
)


# ==========================================
# ADMIN PATIENT MANAGEMENT
# ==========================================

@never_cache
@admin_required
def patient_list(request):

    all_patients = PatientProfile.objects.filter(
        user__role="patient"
    )

    patients = all_patients.select_related(
        "user"
    ).order_by(
        "full_name",
        "pk"
    )

    search = request.GET.get("q", "").strip()

    if search:

        patients = patients.filter(

            Q(full_name__icontains=search)

            | Q(patient_id__icontains=search)
            | Q(user__phone__icontains=search)

        )

    paginator = Paginator(patients, 20)

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    context = admin_context(request)

    context.update({

        "active_page": "patients",

        "patients": page_obj,

        "page_obj": page_obj,

        "search": search,

        "total_patients":
            all_patients.count(),

        "active_patients":
            all_patients.filter(
                user__is_active=True
            ).count(),

        "filtered_count":
            paginator.count,

    })

    return render(
        request,
        "admin_portal/patients.html",
        context
    )