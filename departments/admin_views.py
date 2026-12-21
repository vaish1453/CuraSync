from functools import wraps

from django.shortcuts import (
    render,
    redirect,
    get_object_or_404,
)

from django.http import HttpResponseForbidden
from django.contrib import messages
from django.db.models import Count, Q
from django.db import transaction, IntegrityError
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import Department
from .forms import DepartmentForm
from appointments.models import Appointment


# ==========================================
# ADMIN AUTHORIZATION
# ==========================================

def admin_required(view_func):

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        if not request.user.is_authenticated:

            return redirect("admin_login")

        if (
            request.user.role != "admin"
            or not request.user.is_active
        ):

            return HttpResponseForbidden(
                "Access denied. Administrator account required."
            )

        return view_func(request, *args, **kwargs)

    return wrapper


# ==========================================
# COMMON ADMIN CONTEXT
# ==========================================

def admin_context(request):

    name = (
        request.user.get_full_name()
        or request.user.username
    )

    initials = "".join(
        word[0].upper()
        for word in name.split()[:2]
    )

    if len(initials) == 1:

        initials = name[:2].upper()

    return {

        "admin_name": name,
        "initials": initials,
        "active_page": "departments",

    }


# ==========================================
# LIST DEPARTMENTS
# ==========================================

@never_cache
@admin_required
def department_list(request):

    search = request.GET.get("q", "").strip()

    status = request.GET.get("status", "all")

    departments = Department.objects.annotate(
        doctor_count=Count("doctors")
    ).order_by("name")

    if search:

        departments = departments.filter(

            Q(name__icontains=search)
            | Q(description__icontains=search)
            | Q(floor_location__icontains=search)
            | Q(room_number__icontains=search)

        )

    if status == "active":

        departments = departments.filter(
            is_active=True
        )

    elif status == "inactive":

        departments = departments.filter(
            is_active=False
        )

    context = admin_context(request)

    context.update({

        "departments": departments,

        "search": search,

        "selected_status": status,

        "total_departments":
            Department.objects.count(),

        "active_departments":
            Department.objects.filter(
                is_active=True
            ).count(),

        "inactive_departments":
            Department.objects.filter(
                is_active=False
            ).count(),

        "filtered_count":
            departments.count(),

    })

    return render(
        request,
        "admin_portal/departments.html",
        context
    )


# ==========================================
# ADD DEPARTMENT
# ==========================================

@never_cache
@admin_required
def department_add(request):

    if request.method == "POST":

        form = DepartmentForm(request.POST)

        if form.is_valid():

            try:

                with transaction.atomic():

                    department = form.save(commit=False)

                    department.is_active = True

                    department.save()

            except IntegrityError:

                form.add_error(
                    "name",
                    "Department name already exists."
                )

            else:

                messages.success(
                    request,
                    f"{department.name} created successfully."
                )

                return redirect("admin_department_list")

    else:

        form = DepartmentForm()

    context = admin_context(request)

    context.update({

        "form": form,

        "form_title": "Add Department",

        "is_edit": False,

    })

    return render(
        request,
        "admin_portal/department_form.html",
        context
    )


# ==========================================
# EDIT DEPARTMENT
# ==========================================

@never_cache
@admin_required
def department_edit(request, department_id):

    department = get_object_or_404(

        Department,

        pk=department_id

    )

    if request.method == "POST":

        form = DepartmentForm(
            request.POST,
            instance=department
        )

        if form.is_valid():

            try:

                with transaction.atomic():

                    # Update editable fields.
                    # Preserve current active status.

                    Department.objects.filter(

                        pk=department_id

                    ).update(

                        name=form.cleaned_data["name"],

                        description=form.cleaned_data["description"],

                        floor_location=form.cleaned_data["floor_location"],

                        room_number=form.cleaned_data["room_number"],

                    )

            except IntegrityError:

                form.add_error(
                    "name",
                    "Department name already exists."
                )

            else:

                messages.success(
                    request,
                    "Department updated successfully."
                )

                return redirect("admin_department_list")

    else:

        form = DepartmentForm(
            instance=department
        )

    context = admin_context(request)

    context.update({

        "form": form,

        "department": department,

        "form_title": "Edit Department",

        "is_edit": True,

    })

    return render(
        request,
        "admin_portal/department_form.html",
        context
    )


# ==========================================
# ACTIVATE / DEACTIVATE DEPARTMENT
# ==========================================

@never_cache
@admin_required
@require_POST
def department_toggle(request, department_id):

    with transaction.atomic():

        department = get_object_or_404(

            Department.objects.select_for_update(),

            pk=department_id

        )

        action = request.POST.get("action")

        if action not in ["activate", "deactivate"]:

            messages.error(
                request,
                "Invalid department action."
            )

            return redirect("admin_department_list")

        if action == "deactivate":

            outstanding_appointments = (

                Appointment.objects.filter(

                    department=department,

                    status__in=[
                        "booked",
                        "checked_in",
                        "in_progress",
                    ]

                ).exists()

            )

            if outstanding_appointments:

                messages.error(
                    request,
                    "Cannot deactivate this department because "
                    "it has outstanding appointments."
                )

                return redirect("admin_department_list")

            department.is_active = False

        else:

            department.is_active = True

        department.save(
            update_fields=["is_active"]
        )

        status = (
            "activated"
            if department.is_active
            else "deactivated"
        )

        messages.success(
            request,
            f"{department.name} {status} successfully."
        )

    return redirect("admin_department_list")