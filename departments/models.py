from django.db import models
from django.db.models import Q, F
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator


# ==========================================
# 1. DEPARTMENT MODEL
# ==========================================

class Department(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True
    )

    description = models.TextField(
        blank=True
    )

    floor_location = models.CharField(
        max_length=50,
        blank=True
    )

    room_number = models.CharField(
        max_length=20,
        blank=True,
        default=""
    )

    is_active = models.BooleanField(
        default=True
    )

    class Meta:

        ordering = ["name"]

    def __str__(self):

        return self.name


# ==========================================
# 2. DOCTOR SCHEDULE MODEL
# ==========================================

class DoctorSchedule(models.Model):

    WEEKDAY_CHOICES = [
        (0, "Monday"),
        (1, "Tuesday"),
        (2, "Wednesday"),
        (3, "Thursday"),
        (4, "Friday"),
        (5, "Saturday"),
        (6, "Sunday"),
    ]

    CONSULTATION_MODE_CHOICES = [
        ("in_person", "In Person"),
        ("video", "Virtual"),
        ("hybrid", "Hybrid"),
    ]

    doctor = models.ForeignKey(
        "accounts.DoctorProfile",
        on_delete=models.CASCADE,
        related_name="schedules"
    )

    weekday = models.PositiveSmallIntegerField(
        choices=WEEKDAY_CHOICES
    )

    start_time = models.TimeField()

    end_time = models.TimeField()

    max_tokens = models.PositiveIntegerField(
        default=20,
        validators=[MinValueValidator(1)]
    )

    consultation_mode = models.CharField(
        max_length=10,
        choices=CONSULTATION_MODE_CHOICES,
        default="hybrid"
    )

    is_active = models.BooleanField(
        default=True
    )

    class Meta:

        ordering = ["weekday", "start_time"]

        constraints = [

            models.UniqueConstraint(
                fields=["doctor", "weekday", "start_time"],
                name="unique_doctor_schedule"
            ),

            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="valid_schedule_time"
            ),

            models.CheckConstraint(
                condition=Q(max_tokens__gte=1),
                name="valid_max_tokens"
            ),

            models.CheckConstraint(
                condition=Q(
                    weekday__gte=0,
                    weekday__lte=6
                ),
                name="valid_schedule_weekday"
            ),

            models.CheckConstraint(
                condition=Q(
                    consultation_mode__in=[
                        "in_person",
                        "video",
                        "hybrid"
                    ]
                ),
                name="valid_consultation_mode"
            ),
        ]

    def clean(self):

        super().clean()

        if not self.start_time or not self.end_time:
            return

        if self.end_time <= self.start_time:

            raise ValidationError({
                "end_time":
                    "End time must be after start time."
            })

        if (
            self.doctor_id
            and self.weekday is not None
            and self.is_active
        ):

            overlapping = DoctorSchedule.objects.filter(
                doctor_id=self.doctor_id,
                weekday=self.weekday,
                is_active=True,
                start_time__lt=self.end_time,
                end_time__gt=self.start_time
            ).exclude(pk=self.pk)

            if overlapping.exists():

                raise ValidationError(
                    "This doctor already has an "
                    "overlapping schedule."
                )

    def __str__(self):

        return (
            f"{self.doctor} - "
            f"{self.get_weekday_display()} - "
            f"{self.start_time} to {self.end_time} - "
            f"{self.get_consultation_mode_display()}"
        )


# ==========================================
# 3. DOCTOR SLOT MODEL
# ==========================================

class DoctorSlot(models.Model):

    schedule = models.ForeignKey(
        DoctorSchedule,
        on_delete=models.PROTECT,
        related_name="slots"
    )

    slot_date = models.DateField()

    slot_number = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    start_time = models.TimeField()

    end_time = models.TimeField()

    is_blocked = models.BooleanField(
        default=False
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        ordering = ["slot_date", "start_time"]

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "schedule",
                    "slot_date",
                    "slot_number"
                ],
                name="unique_doctor_shift_slot"
            ),

            models.CheckConstraint(
                condition=Q(
                    end_time__gt=F("start_time")
                ),
                name="valid_doctor_slot_time"
            ),

            models.CheckConstraint(
                condition=Q(slot_number__gte=1),
                name="valid_doctor_slot_number"
            ),
        ]

        indexes = [

            models.Index(
                fields=[
                    "schedule",
                    "slot_date",
                    "is_blocked"
                ],
                name="doctor_slot_lookup_idx"
            )
        ]

    def clean(self):

        super().clean()

        # Validate slot timing

        if self.start_time and self.end_time:

            if self.end_time <= self.start_time:

                raise ValidationError({
                    "end_time":
                        "Slot end time must be after start time."
                })

        if not self.schedule_id or not self.slot_date:
            return

        # Validate doctor's working day

        if self.slot_date.weekday() != self.schedule.weekday:

            raise ValidationError({
                "slot_date":
                    "Slot date does not match the "
                    "doctor's working day."
            })

        # Validate maximum token capacity

        if (
            self.slot_number is not None
            and self.slot_number > self.schedule.max_tokens
        ):

            raise ValidationError({
                "slot_number":
                    "Slot exceeds the maximum shift capacity."
            })

        # Validate working hours

        if self.start_time and self.end_time:

            if (
                self.start_time < self.schedule.start_time
                or self.end_time > self.schedule.end_time
            ):

                raise ValidationError(
                    "Slot must be within the "
                    "doctor's working hours."
                )

            # Prevent overlapping consultation slots

            overlapping_slots = DoctorSlot.objects.filter(
                schedule__doctor_id=self.schedule.doctor_id,
                slot_date=self.slot_date,
                start_time__lt=self.end_time,
                end_time__gt=self.start_time
            ).exclude(pk=self.pk)

            if overlapping_slots.exists():

                raise ValidationError(
                    "This slot overlaps with another "
                    "consultation slot."
                )

    def __str__(self):

        return (
            f"{self.schedule.doctor} - "
            f"{self.slot_date} - "
            f"Slot {self.slot_number}"
        )