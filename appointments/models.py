import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator


# ==========================================
# 1. VISIT MODEL
# ==========================================

class Visit(models.Model):

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    patient = models.ForeignKey(
        "accounts.PatientProfile",
        on_delete=models.CASCADE,
        related_name="visits"
    )

    visit_date = models.DateField()

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default="scheduled"
    )

    recommended_arrival_at = models.DateTimeField(
        null=True,
        blank=True
    )

    estimated_completion_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        ordering = ["-visit_date", "-id"]

    def __str__(self):

        return f"Visit #{self.pk} - {self.patient}"


# ==========================================
# 2. APPOINTMENT MODEL
# ==========================================

class Appointment(models.Model):

    STATUS_CHOICES = [
        ("booked", "Booked"),
        ("checked_in", "Checked In"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("no_show", "No Show"),
    ]

    CONSULT_TYPE = [
        ("in_person", "In Person"),
        ("video", "Virtual Consultation"),
    ]

    visit = models.ForeignKey(
        Visit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="appointments"
    )

    patient = models.ForeignKey(
        "accounts.PatientProfile",
        on_delete=models.CASCADE,
        related_name="appointments"
    )

    doctor = models.ForeignKey(
        "accounts.DoctorProfile",
        on_delete=models.CASCADE,
        related_name="appointments"
    )

    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        related_name="appointments"
    )

    slot = models.ForeignKey(
        "departments.DoctorSlot",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="appointments"
    )

    scheduled_date = models.DateField()

    scheduled_time = models.TimeField(
        null=True,
        blank=True
    )

    consult_type = models.CharField(
        max_length=10,
        choices=CONSULT_TYPE,
        default="in_person"
    )

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default="booked"
    )

    reason = models.TextField(
        blank=True
    )

    recommended_order = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    estimated_start_at = models.DateTimeField(
        null=True,
        blank=True
    )

    estimated_end_at = models.DateTimeField(
        null=True,
        blank=True
    )

    checked_in_at = models.DateTimeField(
        null=True,
        blank=True
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:

        ordering = [
            "scheduled_date",
            "scheduled_time",
            "id"
        ]

        constraints = [

            # Prevent duplicate active appointments

            models.UniqueConstraint(
                fields=[
                    "patient",
                    "doctor",
                    "scheduled_date"
                ],
                condition=Q(
                    status__in=[
                        "booked",
                        "checked_in",
                        "in_progress"
                    ]
                ),
                name="unique_active_daily_appointment"
            ),

            # Prevent multiple reservations of a slot

            models.UniqueConstraint(
                fields=["slot"],
                condition=Q(
                    slot__isnull=False
                ) & ~Q(
                    status__in=[
                        "cancelled",
                        "no_show"
                    ]
                ),
                name="unique_reserved_doctor_slot"
            ),

            # Doctor can attend only one patient

            models.UniqueConstraint(
                fields=["doctor"],
                condition=Q(status="in_progress"),
                name="unique_doctor_consultation"
            ),

            # Patient can attend only one consultation

            models.UniqueConstraint(
                fields=["patient"],
                condition=Q(status="in_progress"),
                name="unique_patient_consultation"
            )
        ]

        indexes = [

            models.Index(
                fields=[
                    "doctor",
                    "scheduled_date",
                    "status"
                ],
                name="appointment_queue_idx"
            )
        ]

    def clean(self):

        super().clean()

        # Prevent new appointments in the past

        if (
            self._state.adding
            and self.scheduled_date
            and self.scheduled_date < timezone.localdate()
        ):

            raise ValidationError({
                "scheduled_date":
                    "Cannot book an appointment in the past."
            })

        # Validate doctor's department

        if self.doctor_id and self.department_id:

            if self.doctor.department_id != self.department_id:

                raise ValidationError({
                    "department":
                        "Doctor does not belong to this department."
                })

        # Validate linked visit

        if self.visit_id:

            if self.visit.patient_id != self.patient_id:

                raise ValidationError({
                    "visit":
                        "Visit belongs to another patient."
                })

            if self.visit.visit_date != self.scheduled_date:

                raise ValidationError({
                    "visit":
                        "Visit date does not match."
                })

        # Validate reserved slot

        if self.slot_id:

            if self.slot.schedule.doctor_id != self.doctor_id:

                raise ValidationError({
                    "slot":
                        "Slot belongs to another doctor."
                })

            if self.slot.slot_date != self.scheduled_date:

                raise ValidationError({
                    "slot":
                        "Slot date does not match."
                })

            if self.slot.start_time != self.scheduled_time:

                raise ValidationError({
                    "scheduled_time":
                        "Appointment time must match the reserved slot."
                })

            if self._state.adding:

                if self.slot.is_blocked:

                    raise ValidationError({
                        "slot":
                            "This slot is blocked."
                    })

                if not self.slot.schedule.is_active:

                    raise ValidationError({
                        "slot":
                            "Doctor schedule is inactive."
                    })

                mode = self.slot.schedule.consultation_mode

                if mode not in [
                    self.consult_type,
                    "hybrid"
                ]:

                    raise ValidationError({
                        "consult_type":
                            "Consultation type is not available "
                            "in this shift."
                    })

        # Virtual consultation requires a time

        if (
            self.consult_type == "video"
            and not self.scheduled_time
        ):

            raise ValidationError({
                "scheduled_time":
                    "Virtual consultation requires a time."
            })

    def __str__(self):

        return (
            f"Appointment #{self.pk} - "
            f"{self.patient} with {self.doctor}"
        )


# ==========================================
# 3. TOKEN MODEL
# ==========================================

class Token(models.Model):

    CONSULT_TYPE_CHOICES = [
        ("in_person", "Physical"),
        ("video", "Virtual"),
    ]

    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.CASCADE,
        related_name="token"
    )

    doctor = models.ForeignKey(
        "accounts.DoctorProfile",
        on_delete=models.CASCADE,
        related_name="tokens"
    )

    token_date = models.DateField(
        default=timezone.localdate
    )

    # Separate physical and virtual tokens

    consult_type = models.CharField(
        max_length=10,
        choices=CONSULT_TYPE_CHOICES
    )

    token_number = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    display_code = models.CharField(
        max_length=20
    )

    estimated_wait_minutes = models.PositiveIntegerField(
        default=0
    )

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        ordering = [
            "token_date",
            "consult_type",
            "token_number"
        ]

        constraints = [

            # Independent token numbering for each
            # doctor, date and consultation type

            models.UniqueConstraint(
                fields=[
                    "doctor",
                    "token_date",
                    "consult_type",
                    "token_number"
                ],
                name="unique_token_per_doctor_date_mode"
            ),

            models.CheckConstraint(
                condition=Q(token_number__gte=1),
                name="valid_token_number"
            )
        ]

    def clean(self):

        super().clean()

        if self.appointment_id:

            # Validate doctor

            if self.appointment.doctor_id != self.doctor_id:

                raise ValidationError({
                    "doctor":
                        "Token doctor must match appointment doctor."
                })

            # Validate appointment date

            if self.appointment.scheduled_date != self.token_date:

                raise ValidationError({
                    "token_date":
                        "Token date must match appointment date."
                })

            # Validate consultation type

            if self.appointment.consult_type != self.consult_type:

                raise ValidationError({
                    "consult_type":
                        "Token mode must match appointment mode."
                })

    def __str__(self):

        return self.display_code


# ==========================================
# 4. VIRTUAL CONSULTATION MODEL
# ==========================================

class VirtualConsultation(models.Model):

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("waiting", "Waiting"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.CASCADE,
        related_name="virtual_consultation"
    )

    room_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default="scheduled"
    )

    patient_joined_at = models.DateTimeField(
        null=True,
        blank=True
    )

    doctor_joined_at = models.DateTimeField(
        null=True,
        blank=True
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True
    )

    ended_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def clean(self):

        super().clean()

        if self.appointment_id:

            if self.appointment.consult_type != "video":

                raise ValidationError({
                    "appointment":
                        "Only virtual appointments can have a video room."
                })

    def __str__(self):

        return f"Virtual Consultation - {self.room_id}"