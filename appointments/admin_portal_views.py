from datetime import date

from django.shortcuts import render
from django.db.models import Q
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.cache import never_cache

from departments.admin_views import (
    admin_required,
    admin_context,
)

from .models import Appointment


# ==========================================
# ADMIN APPOINTMENT MANAGEMENT
# ==========================================

@never_cache
@admin_required
def appointment_list(request):

    today = timezone.localdate()

    all_appointments = Appointment.objects.all()

    appointments = all_appointments.select_related(

        "patient",
        "doctor__user",
        "department",
        "token",

    ).order_by(

        "-scheduled_date",
        "scheduled_time",
        "pk"

    )

    search = request.GET.get("q", "").strip()

    selected_date = request.GET.get("date", "").strip()

    selected_status = request.GET.get("status", "all")

    selected_mode = request.GET.get("mode", "all")

    filter_error = ""

    status_choices = list(
        Appointment._meta.get_field("status").flatchoices
    )

    mode_choices = list(
        Appointment._meta.get_field("consult_type").flatchoices
    )


    # ======================================
    # SEARCH
    # ======================================

    if search:

        appointments = appointments.filter(

            Q(patient__full_name__icontains=search)

            | Q(patient__patient_id__icontains=search)

            | Q(doctor__user__first_name__icontains=search)

            | Q(doctor__user__last_name__icontains=search)

            | Q(department__name__icontains=search)

            | Q(token__display_code__icontains=search)

        )


    # ======================================
    # FILTER BY DATE
    # ======================================

    if selected_date:

        try:

            appointment_date = date.fromisoformat(
                selected_date
            )

            appointments = appointments.filter(
                scheduled_date=appointment_date
            )

            selected_date = appointment_date.isoformat()

        except ValueError:

            filter_error = "Please select a valid date."

            appointments = appointments.none()


    # ======================================
    # FILTER BY APPOINTMENT STATUS
    # ======================================

    if selected_status in dict(status_choices):

        appointments = appointments.filter(
            status=selected_status
        )

    else:

        selected_status = "all"


    # ======================================
    # FILTER BY CONSULTATION MODE
    # ======================================

    if selected_mode in dict(mode_choices):

        appointments = appointments.filter(
            consult_type=selected_mode
        )

    else:

        selected_mode = "all"


    # ======================================
    # PAGINATION
    # ======================================

    paginator = Paginator(appointments, 20)

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    filter_params = request.GET.copy()

    filter_params.pop("page", None)


    # ======================================
    # ADMIN CONTEXT
    # ======================================

    context = admin_context(request)

    context.update({

        "active_page": "appointments",

        "appointments": page_obj,

        "page_obj": page_obj,

        "search": search,

        "selected_date": selected_date,

        "selected_status": selected_status,

        "selected_mode": selected_mode,

        "status_choices": status_choices,

        "mode_choices": mode_choices,

        "filter_error": filter_error,

        "filter_query": filter_params.urlencode(),

        "filtered_count": paginator.count,

        "total_appointments":
            all_appointments.count(),

        "today_appointments":
            all_appointments.filter(
                scheduled_date=today
            ).count(),

        "completed_appointments":
            all_appointments.filter(
                status="completed"
            ).count(),

    })

    return render(

        request,

        "admin_portal/appointments.html",

        context

    )