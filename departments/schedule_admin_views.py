from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.views.decorators.cache import never_cache
from django.utils import timezone

from accounts.models import DoctorProfile
from appointments.models import Appointment

from .models import DoctorSchedule, DoctorSlot
from .schedule_forms import DoctorScheduleForm
from .admin_views import admin_required, admin_context


# ==========================================
# COMMON SCHEDULE VALIDATION
# ==========================================

def validate_schedule(schedule, doctor):

    if (
        not doctor.is_available
        or not doctor.user.is_active
        or doctor.user.role != "doctor"
        or not doctor.department
        or not doctor.department.is_active
    ):
        raise ValidationError(
            "The selected doctor is not enabled."
        )

    start = schedule.start_time
    end = schedule.end_time

    start_seconds = (
        start.hour * 3600
        + start.minute * 60
        + start.second
    )

    end_seconds = (
        end.hour * 3600
        + end.minute * 60
        + end.second
    )

    duration = doctor.consultation_duration_minutes

    if duration <= 0:

        raise ValidationError(
            "Invalid consultation duration."
        )

    capacity = (
        (end_seconds - start_seconds)
        // (duration * 60)
    )

    if capacity < 1 or schedule.max_tokens > capacity:

        raise ValidationError(
            f"Maximum allowed tokens: {max(0, capacity)}."
        )

    if schedule.is_active:

        overlapping = DoctorSchedule.objects.filter(
            doctor=doctor,
            weekday=schedule.weekday,
            is_active=True,
            start_time__lt=schedule.end_time,
            end_time__gt=schedule.start_time,
        ).exclude(pk=schedule.pk).exists()

        if overlapping:

            raise ValidationError(
                "This doctor already has an "
                "overlapping schedule on this day."
            )

    schedule.full_clean()


# ==========================================
# DOCTOR SCHEDULE LIST
# ==========================================

@never_cache
@admin_required
def schedule_list(request):

    schedules = DoctorSchedule.objects.select_related(
        "doctor__user",
        "doctor__department"
    ).order_by(
        "weekday",
        "start_time",
        "doctor__user__first_name"
    )

    search = request.GET.get("q", "").strip()
    selected_day = request.GET.get("day", "")

    if search:

        schedules = schedules.filter(
            Q(doctor__user__first_name__icontains=search)
            | Q(doctor__user__last_name__icontains=search)
            | Q(doctor__department__name__icontains=search)
        )

    if selected_day in ["0", "1", "2", "3", "4", "5", "6"]:

        schedules = schedules.filter(
            weekday=int(selected_day)
        )

    context = admin_context(request)

    context.update({

        "active_page": "schedules",

        "schedules": schedules,

        "search": search,

        "selected_day": selected_day,

        "weekdays": [
            (0, "Monday"),
            (1, "Tuesday"),
            (2, "Wednesday"),
            (3, "Thursday"),
            (4, "Friday"),
            (5, "Saturday"),
            (6, "Sunday"),
        ],

        "total_schedules":
            DoctorSchedule.objects.count(),

        "active_schedules":
            DoctorSchedule.objects.filter(
                is_active=True
            ).count(),

        "scheduled_doctors":
            DoctorSchedule.objects.filter(
                is_active=True
            ).values("doctor_id").distinct().count(),

    })

    return render(
        request,
        "admin_portal/schedules.html",
        context
    )


# ==========================================
# CREATE DOCTOR SCHEDULE
# ==========================================

@never_cache
@admin_required
def schedule_create(request):

    form = DoctorScheduleForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        try:

            with transaction.atomic():

                doctor = DoctorProfile.objects.select_for_update().get(
                    pk=form.cleaned_data["doctor"].pk
                )

                schedule = form.save(commit=False)

                schedule.doctor = doctor

                validate_schedule(schedule, doctor)

                schedule.save()

            messages.success(
                request,
                "Doctor schedule created successfully."
            )

            return redirect("admin_schedule_list")

        except DoctorProfile.DoesNotExist:

            form.add_error(
                "doctor",
                "The selected doctor no longer exists."
            )

        except ValidationError as error:

            for message in error.messages:

                form.add_error(None, message)

        except IntegrityError:

            form.add_error(
                None,
                "Unable to save schedule. "
                "A conflicting schedule may already exist."
            )

    context = admin_context(request)

    context.update({

        "active_page": "schedules",

        "form": form,

        "is_edit": False,

    })

    return render(
        request,
        "admin_portal/schedule_form.html",
        context
    )


# ==========================================
# EDIT DOCTOR SCHEDULE
# ==========================================

@never_cache
@admin_required
def schedule_edit(request, schedule_id):

    schedule = get_object_or_404(
        DoctorSchedule,
        pk=schedule_id
    )

    original_doctor_id = schedule.doctor_id

    form = DoctorScheduleForm(
        request.POST if request.method == "POST" else None,
        instance=schedule
    )

    # A schedule must remain associated
    # with its original doctor.

    form.fields["doctor"].disabled = True

    if request.method == "POST" and form.is_valid():

        try:

            with transaction.atomic():

                # Lock doctor before modifying schedules.

                doctor = DoctorProfile.objects.select_for_update().get(
                    pk=original_doctor_id
                )

                existing_schedule = (
                    DoctorSchedule.objects
                    .select_for_update()
                    .get(
                        pk=schedule_id,
                        doctor=doctor
                    )
                )

                updated_schedule = form.save(commit=False)

                updated_schedule.doctor = doctor

                today = timezone.localdate()

                # Identify structural schedule changes.

                structural_change = any([

                    existing_schedule.weekday
                    != updated_schedule.weekday,

                    existing_schedule.start_time
                    != updated_schedule.start_time,

                    existing_schedule.end_time
                    != updated_schedule.end_time,

                    existing_schedule.max_tokens
                    != updated_schedule.max_tokens,

                ])

                mode_changed = (
                    existing_schedule.consultation_mode
                    != updated_schedule.consultation_mode
                )

                deactivating = (
                    existing_schedule.is_active
                    and not updated_schedule.is_active
                )

                # Check appointments connected to this schedule.

                related_appointments = Appointment.objects.filter(
                    slot__schedule_id=schedule_id
                )

                active_appointments = related_appointments.filter(
                    scheduled_date__gte=today,
                    status__in=[
                        "booked",
                        "checked_in",
                        "in_progress"
                    ]
                )

                # Protect existing appointment timings.

                if structural_change and active_appointments.exists():

                    raise ValidationError(
                        "This schedule has active appointments. "
                        "Working day, timings and capacity "
                        "cannot be changed."
                    )

                # Protect historical schedule and slot records.

                if structural_change and related_appointments.exists():

                    raise ValidationError(
                        "This schedule contains appointment history. "
                        "Create a new schedule instead of "
                        "changing its working hours or capacity."
                    )

                # Prevent deactivation when patients
                # still have active appointments.

                if deactivating and active_appointments.exists():

                    raise ValidationError(
                        "This schedule cannot be deactivated "
                        "because patients have active appointments."
                    )

                # Protect consultation mode of existing bookings.

                if mode_changed:

                    new_mode = updated_schedule.consultation_mode

                    if new_mode != "hybrid":

                        incompatible_appointments = (
                            active_appointments
                            .exclude(consult_type=new_mode)
                            .exists()
                        )

                        if incompatible_appointments:

                            raise ValidationError(
                                "The new consultation mode "
                                "conflicts with existing appointments."
                            )

                # Validate capacity and overlapping schedules.

                validate_schedule(updated_schedule, doctor)

                # Remove obsolete, unbooked slots only when
                # the schedule structure changes.

                if structural_change:

                    historical_slots = DoctorSlot.objects.filter(
                        schedule_id=schedule_id,
                        slot_date__lt=today
                    )

                    if historical_slots.exists():

                        raise ValidationError(
                            "This schedule has historical slots. "
                            "Create a new schedule instead."
                        )

                    future_slots = DoctorSlot.objects.filter(
                        schedule_id=schedule_id,
                        slot_date__gte=today
                    )

                    if future_slots.filter(is_blocked=True).exists():

                        raise ValidationError(
                            "This schedule contains blocked slots. "
                            "Resolve them before changing the schedule."
                        )

                    future_slots.delete()

                updated_schedule.save()

            messages.success(
                request,
                "Doctor schedule updated successfully."
            )

            return redirect("admin_schedule_list")

        except (
            DoctorProfile.DoesNotExist,
            DoctorSchedule.DoesNotExist
        ):

            form.add_error(
                None,
                "The doctor or schedule no longer exists."
            )

        except ValidationError as error:

            for message in error.messages:

                form.add_error(None, message)

        except IntegrityError:

            form.add_error(
                None,
                "Unable to update schedule. "
                "Existing records or another schedule "
                "may conflict with this change."
            )

    context = admin_context(request)

    context.update({

        "active_page": "schedules",

        "form": form,

        "is_edit": True,

        "schedule": schedule,

    })

    return render(
        request,
        "admin_portal/schedule_form.html",
        context
    )