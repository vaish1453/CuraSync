import secrets
import uuid

from datetime import datetime

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction, IntegrityError
from django.views.decorators.cache import never_cache
from django.db.models import Q
from django.utils import timezone

from accounts.models import User, DoctorProfile

from departments.models import (
    Department,
    DoctorSchedule,
    DoctorSlot,
)

from appointments.models import Appointment

from departments.admin_views import (
    admin_required,
    admin_context,
)

from .doctor_forms import (
    DoctorRegistrationForm,
    DoctorEditForm,
)


# ==========================================
# GENERATE DOCTOR USERNAME
# ==========================================

def generate_doctor_username():

    while True:

        username = f"DR_{uuid.uuid4().hex[:8].upper()}"

        if not User.objects.filter(
            username=username
        ).exists():

            return username


# ==========================================
# DOCTOR LIST
# ==========================================

@never_cache
@admin_required
def doctor_list(request):

    doctors = DoctorProfile.objects.select_related(
        "user",
        "department"
    ).order_by("user__first_name")

    search = request.GET.get("q", "").strip()

    if search:

        doctors = doctors.filter(
            Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__username__icontains=search)
            | Q(department__name__icontains=search)
            | Q(specialization__icontains=search)
        )

    context = admin_context(request)

    context.update({

        "active_page": "doctors",
        "doctors": doctors,
        "search": search,

        "total_doctors":
            DoctorProfile.objects.count(),

        "available_doctors":
            DoctorProfile.objects.filter(
                is_available=True,
                user__is_active=True,
                department__is_active=True,
            ).count(),
    })

    return render(
        request,
        "admin_portal/doctors.html",
        context
    )


# ==========================================
# REGISTER DOCTOR
# ==========================================

@never_cache
@admin_required
def doctor_register(request):

    form = DoctorRegistrationForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        username = generate_doctor_username()
        password = secrets.token_urlsafe(16)

        try:

            with transaction.atomic():

                department = (
                    Department.objects
                    .select_for_update()
                    .filter(
                        pk=form.cleaned_data["department"].pk,
                        is_active=True,
                    )
                    .first()
                )

                if department is None:

                    form.add_error(
                        "department",
                        "This department is no longer active."
                    )

                else:

                    user = User.objects.create_user(
                        username=username,
                        password=password,
                        first_name=form.cleaned_data["first_name"],
                        last_name=form.cleaned_data["last_name"],
                        role="doctor",
                        is_active=True,
                        is_staff=False,
                        is_superuser=False,
                    )

                    doctor = form.save(commit=False)

                    doctor.user = user
                    doctor.department = department
                    doctor.is_available = True

                    doctor.save()

            if department is not None:

                context = admin_context(request)

                context.update({
                    "active_page": "doctors",
                    "doctor": doctor,
                    "username": username,
                    "password": password,
                })

                return render(
                    request,
                    "admin_portal/doctor_credentials.html",
                    context
                )

        except IntegrityError:

            form.add_error(
                None,
                "Unable to register doctor. Please try again."
            )

    context = admin_context(request)

    context.update({
        "active_page": "doctors",
        "form": form,
    })

    return render(
        request,
        "admin_portal/doctor_form.html",
        context
    )


# ==========================================
# EDIT DOCTOR
# ==========================================

@never_cache
@admin_required
def doctor_edit(request, doctor_id):

    if request.method == "POST":

        with transaction.atomic():

            # Prevent concurrent edits and booking conflicts
            doctor = get_object_or_404(
                DoctorProfile.objects.select_for_update(
                    of=("self",)
                ),
                pk=doctor_id,
                user__role="doctor"
            )

            # Preserve original values before form validation
            old_department_id = doctor.department_id

            old_duration = (
                doctor.consultation_duration_minutes
            )

            form = DoctorEditForm(
                request.POST,
                instance=doctor
            )

            if form.is_valid():

                today = timezone.localdate()

                new_department = form.cleaned_data["department"]

                new_duration = form.cleaned_data[
                    "consultation_duration_minutes"
                ]

                new_availability = form.cleaned_data[
                    "is_available"
                ]

                # Check active appointments
                has_active_appointments = (
                    Appointment.objects.filter(
                        doctor_id=doctor.pk
                    ).filter(
                        Q(
                            scheduled_date__gte=today,
                            status="booked"
                        )
                        | Q(
                            status__in=[
                                "checked_in",
                                "in_progress"
                            ]
                        )
                    ).exists()
                )

                # ------------------------------
                # Department validation
                # ------------------------------

                if new_department.pk != old_department_id:

                    department = (
                        Department.objects.select_for_update()
                        .filter(
                            pk=new_department.pk,
                            is_active=True
                        ).first()
                    )

                    if department is None:

                        form.add_error(
                            "department",
                            "The selected department is inactive."
                        )

                    elif has_active_appointments:

                        form.add_error(
                            "department",
                            "Cannot change department while "
                            "the doctor has active appointments."
                        )

                # ------------------------------
                # Duration validation
                # ------------------------------

                if new_duration != old_duration:

                    future_slots_exist = (
                        DoctorSlot.objects.filter(
                            schedule__doctor_id=doctor.pk,
                            slot_date__gte=today
                        ).exists()
                    )

                    if has_active_appointments or future_slots_exist:

                        form.add_error(
                            "consultation_duration_minutes",
                            "Cannot change consultation duration "
                            "while current or future slots "
                            "have already been generated."
                        )

                    else:

                        schedules = DoctorSchedule.objects.filter(
                            doctor_id=doctor.pk,
                            is_active=True
                        )

                        for schedule in schedules:

                            start = datetime.combine(
                                today,
                                schedule.start_time
                            )

                            end = datetime.combine(
                                today,
                                schedule.end_time
                            )

                            total_minutes = int(
                                (end - start).total_seconds() / 60
                            )

                            capacity = total_minutes // new_duration

                            if schedule.max_tokens > capacity:

                                form.add_error(
                                    "consultation_duration_minutes",
                                    "The new duration exceeds an "
                                    "existing schedule's capacity. "
                                    "Update the doctor schedule first."
                                )

                                break

                # ------------------------------
                # Availability validation
                # ------------------------------

                if (
                    not new_availability
                    and has_active_appointments
                ):

                    form.add_error(
                        "is_available",
                        "Cannot disable a doctor with "
                        "active appointments."
                    )

                # ------------------------------
                # Save updated details
                # ------------------------------

                if not form.errors:

                    try:

                        with transaction.atomic():

                            user = doctor.user

                            user.first_name = form.cleaned_data[
                                "first_name"
                            ]

                            user.last_name = form.cleaned_data[
                                "last_name"
                            ]

                            user.save(update_fields=[
                                "first_name",
                                "last_name"
                            ])

                            form.save()

                        messages.success(
                            request,
                            "Doctor details updated successfully."
                        )

                        return redirect("admin_doctor_list")

                    except IntegrityError:

                        form.add_error(
                            None,
                            "Unable to update doctor details."
                        )

    else:

        doctor = get_object_or_404(
            DoctorProfile,
            pk=doctor_id,
            user__role="doctor"
        )

        form = DoctorEditForm(instance=doctor)

    context = admin_context(request)

    context.update({

        "active_page": "doctors",
        "form": form,
        "doctor": doctor,

    })

    return render(
        request,
        "admin_portal/doctor_edit.html",
        context
    )