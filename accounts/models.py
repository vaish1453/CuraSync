
import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)
from django.utils import timezone


# ==========================================
# USER MODEL
# ==========================================

class User(AbstractUser):

    ROLE_CHOICES = (
        ("patient", "Patient"),
        ("doctor", "Doctor"),
        ("admin", "Hospital Administrator"),
    )

    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default="patient",
    )

    phone = models.CharField(
        max_length=15,
        unique=True,
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.username} ({self.role})"


# ==========================================
# PATIENT PROFILE
# ==========================================

class PatientProfile(models.Model):

    GENDER_CHOICES = (
        ("M", "Male"),
        ("F", "Female"),
        ("O", "Other"),
    )

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="patient_profile",
    )

    patient_id = models.CharField(
        max_length=20,
        unique=True,
        blank=True,
        null=True,
        editable=False,
    )

    full_name = models.CharField(
        max_length=100
    )

    age = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(0),
            MaxValueValidator(120),
        ]
    )

    gender = models.CharField(
        max_length=1,
        choices=GENDER_CHOICES,
    )

    def save(self, *args, **kwargs):

        if not self.patient_id:
            self.patient_id = (
                f"PAT-{uuid.uuid4().hex[:12].upper()}"
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.patient_id} - {self.full_name}"


# ==========================================
# DOCTOR PROFILE
# ==========================================

class DoctorProfile(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="doctor_profile",
    )

    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="doctors",
    )

    specialization = models.CharField(
        max_length=100,
        blank=True,
    )

    qualification = models.CharField(
        max_length=200,
        blank=True,
    )

    experience_years = models.PositiveIntegerField(
        default=0
    )

    consultation_fee = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0,
    )

    consultation_duration_minutes = (
        models.PositiveIntegerField(
            default=15,
            validators=[MinValueValidator(1)],
        )
    )

    is_available = models.BooleanField(
        default=True
    )

    def __str__(self):
        name = (
            self.user.get_full_name()
            or self.user.username
        )

        return f"Dr. {name}"


# ==========================================
# MEDICAL RECORDS
# ==========================================

class MedicalRecord(models.Model):

    patient = models.ForeignKey(
        PatientProfile,
        on_delete=models.CASCADE,
        related_name="records",
    )

    title = models.CharField(
        max_length=200
    )

    description = models.TextField(
        blank=True
    )

    file = models.FileField(
        upload_to="medical_records/%Y/%m/",
        null=True,
        blank=True,
    )

    uploaded_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.title} - {self.patient}"


# ==========================================
# OTP VERIFICATION
# ==========================================

class OTPVerification(models.Model):

    phone = models.CharField(
        max_length=15,
        unique=True,
    )

    otp_hash = models.CharField(
        max_length=255
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    last_sent_at = models.DateTimeField(
        default=timezone.now
    )

    expires_at = models.DateTimeField()

    attempts = models.PositiveSmallIntegerField(
        default=0
    )

    is_used = models.BooleanField(
        default=False
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"OTP verification #{self.pk}"
