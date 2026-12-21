from rest_framework import serializers
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import PatientProfile

User = get_user_model()


# 1. Mobile Number Serializer
class PhoneSerializer(serializers.Serializer):

    phone = serializers.RegexField(
        regex=r"^\+91[6-9]\d{9}$",
        error_messages={
            "invalid": "Enter a valid Indian mobile number with +91."
        }
    )


# 2. OTP Verification Serializer
class OTPVerifySerializer(PhoneSerializer):

    otp = serializers.RegexField(
        regex=r"^\d{6}$",
        error_messages={
            "invalid": "Enter a valid 6-digit OTP."
        }
    )


# 3. Patient Profile Registration
class RegisterSerializer(serializers.ModelSerializer):

    full_name = serializers.CharField(
        max_length=100
    )

    age = serializers.IntegerField(
        min_value=0,
        max_value=120
    )

    gender = serializers.ChoiceField(
        choices=PatientProfile.GENDER_CHOICES
    )

    class Meta:
        model = PatientProfile

        fields = [
            "patient_id",
            "full_name",
            "age",
            "gender"
        ]

        read_only_fields = ["patient_id"]

    def validate(self, attrs):

        user = self.context["request"].user

        if user.role != "patient":
            raise serializers.ValidationError(
                "Only patients can register a patient profile."
            )

        if PatientProfile.objects.filter(user=user).exists():
            raise serializers.ValidationError(
                "Patient profile already exists."
            )

        return attrs

    def create(self, validated_data):

        return PatientProfile.objects.create(
            user=self.context["request"].user,
            **validated_data
        )


# 4. User Information Serializer
class UserSerializer(serializers.ModelSerializer):

    patient_profile = RegisterSerializer(
        read_only=True
    )

    class Meta:
        model = User

        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "phone",
            "patient_profile"
        ]

        read_only_fields = fields


# 5. Doctor and Admin JWT Login
class CustomTokenObtainPairSerializer(
    TokenObtainPairSerializer
):

    def validate(self, attrs):

        data = super().validate(attrs)

        if self.user.role not in ["doctor", "admin"]:
            raise serializers.ValidationError(
                "Patients must log in using mobile OTP."
            )

        data["user"] = {
            "id": self.user.id,
            "username": self.user.username,
            "role": self.user.role,
            "first_name": self.user.first_name,
            "last_name": self.user.last_name
        }

        return data