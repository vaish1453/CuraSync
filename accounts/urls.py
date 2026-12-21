
from django.urls import path

from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    RegisterView,
    MeView,
    CustomTokenObtainPairView,
)

from .patient_views import (
    send_patient_otp,
    verify_patient_otp,
)


urlpatterns = [

    # Patient OTP authentication

    path(
        "send-otp/",
        send_patient_otp,
        name="send_otp"
    ),

    path(
        "verify-otp/",
        verify_patient_otp,
        name="verify_otp"
    ),

    # Patient profile registration

    path(
        "register/",
        RegisterView.as_view(),
        name="register"
    ),

    # Doctor and admin authentication

    path(
        "login/",
        CustomTokenObtainPairView.as_view(),
        name="login"
    ),

    # Refresh JWT token

    path(
        "token/refresh/",
        TokenRefreshView.as_view(),
        name="token_refresh"
    ),

    # Current authenticated user

    path(
        "me/",
        MeView.as_view(),
        name="me"
    ),

]
