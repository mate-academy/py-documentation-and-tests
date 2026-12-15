from django.urls import path
from user.views import CreateUserView,  ManageUserView
# CreateTokenView
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

app_name = "user"

urlpatterns = [
    path("register/", CreateUserView.as_view(), name="create"),
    path("login/", TokenObtainPairView.as_view(), name="login"),
    path("me/", ManageUserView.as_view(), name="manage"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
]
