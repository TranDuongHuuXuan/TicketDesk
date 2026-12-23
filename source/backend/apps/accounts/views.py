from django.conf import settings
from django.contrib.auth import get_user_model
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import login_limit
from .permissions import IsUserDirectoryAdmin
from .serializers import (
    AuthenticationErrorSerializer,
    LogoutErrorSerializer,
    LogoutSerializer,
    MessageSerializer,
    TokenPairSerializer,
    TokenRefreshRequestSerializer,
    TokenRefreshResponseSerializer,
    UserSerializer,
)

User = get_user_model()


class UserProfileView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["Authentication"],
        summary="Get the current user",
        description="Return the profile belonging to the valid JWT access token.",
        responses={
            200: UserSerializer,
            401: OpenApiResponse(
                AuthenticationErrorSerializer,
                description="Access token is missing, invalid, or expired.",
            ),
        },
        examples=[
            OpenApiExample(
                "Current user response",
                value={
                    "id": 1,
                    "username": "customer01",
                    "email": "customer@example.com",
                    "role": "REQUESTER",
                },
                response_only=True,
                status_codes=["200"],
            ),
        ],
        # drf-spectacular nhận cả dict (security requirement); stub chỉ khai báo list[str].
        auth=[{"jwtAuth": []}],  # type: ignore[list-item]
    )
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(
        tags=["Authentication"],
        summary="Turn email notifications on or off",
        description="Only `email_notifications` can be changed; other fields are read-only.",
        request=UserSerializer,
        responses={200: UserSerializer, 400: OpenApiResponse(description="Invalid value.")},
        auth=[{"jwtAuth": []}],  # type: ignore[list-item]
    )
    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class UserListView(generics.ListAPIView):
    serializer_class = UserSerializer
    permission_classes = (IsUserDirectoryAdmin,)
    queryset = User.objects.all().order_by("id")

    @extend_schema(
        tags=["Users"],
        summary="List users",
        description=(
            "Return the public user fields for all accounts. Requires a valid JWT and "
            "either Django superuser access or the TicketDesk ADMIN role."
        ),
        responses={
            200: UserSerializer(many=True),
            401: OpenApiResponse(
                AuthenticationErrorSerializer,
                description="Access token is missing, invalid, or expired.",
            ),
            403: OpenApiResponse(description="The authenticated user is not an administrator."),
        },
        examples=[
            OpenApiExample(
                "User list response",
                value=[
                    {
                        "id": 1,
                        "username": "customer01",
                        "email": "customer@example.com",
                        "role": "REQUESTER",
                    },
                    {
                        "id": 2,
                        "username": "agent01",
                        "email": "agent@example.com",
                        "role": "SUPPORT_AGENT",
                    },
                ],
                response_only=True,
                status_codes=["200"],
            ),
        ],
        # drf-spectacular nhận cả dict (security requirement); stub chỉ khai báo list[str].
        auth=[{"jwtAuth": []}],  # type: ignore[list-item]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class LoginView(TokenObtainPairView):
    permission_classes = (AllowAny,)  # type: ignore[assignment]  # stub simplejwt khai báo tuple[()]
    authentication_classes = ()

    @extend_schema(
        tags=["Authentication"],
        summary="Log in and obtain JWT tokens",
        description=(
            "Authenticate with username and password. "
            "Inactive or invalid accounts receive the same 401 response."
        ),
        request=TokenObtainPairSerializer,
        responses={
            200: TokenPairSerializer,
            401: OpenApiResponse(
                AuthenticationErrorSerializer,
                description="Credentials are invalid or the account is inactive.",
            ),
            429: OpenApiResponse(
                description=(
                    "Too many failed logins from this IP for this username "
                    "(default 5 in 15 minutes). Retry after the `Retry-After` seconds."
                ),
            ),
        },
        examples=[
            OpenApiExample(
                "Login request",
                value={"username": "customer01", "password": "StrongPassword123!"},
                request_only=True,
            ),
            OpenApiExample(
                "Login response",
                value={"access": "ACCESS_TOKEN", "refresh": "REFRESH_TOKEN"},
                response_only=True,
                status_codes=["200"],
            ),
            OpenApiExample(
                "Invalid credentials",
                value={
                    "detail": "No active account found with the given credentials",
                    "code": "no_active_account",
                },
                response_only=True,
                status_codes=["401"],
            ),
        ],
        auth=[],
    )
    def post(self, request, *args, **kwargs):
        # Tuần 11: sai quá nhiều lần → 429, không kiểm tra mật khẩu nữa (xem login_limit.py).
        username = str(request.data.get("username", ""))
        if login_limit.is_blocked(request, username):
            return Response(
                {"detail": login_limit.blocked_message(), "code": "too_many_login_attempts"},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(settings.LOGIN_FAILURE_WINDOW)},
            )
        try:
            response = super().post(request, *args, **kwargs)
        except AuthenticationFailed:
            # simplejwt báo sai mật khẩu bằng exception (DRF đổi thành 401), không trả response.
            login_limit.register_failure(request, username)
            raise
        if response.status_code == status.HTTP_200_OK:
            login_limit.reset(request, username)
        return response


class RefreshTokenView(TokenRefreshView):
    permission_classes = (AllowAny,)  # type: ignore[assignment]  # stub simplejwt khai báo tuple[()]
    authentication_classes = ()

    @extend_schema(
        tags=["Authentication"],
        summary="Refresh an access token",
        description="Exchange a valid refresh token for a new access token.",
        request=TokenRefreshRequestSerializer,
        responses={
            200: TokenRefreshResponseSerializer,
            401: OpenApiResponse(
                AuthenticationErrorSerializer,
                description="Refresh token is invalid, expired, or revoked.",
            ),
        },
        examples=[
            OpenApiExample(
                "Refresh request", value={"refresh": "REFRESH_TOKEN"}, request_only=True
            ),
            OpenApiExample(
                "Refresh response",
                value={"access": "NEW_ACCESS_TOKEN"},
                response_only=True,
                status_codes=["200"],
            ),
        ],
        auth=[],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LegacyRefreshTokenView(RefreshTokenView):
    @extend_schema(exclude=True)
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LogoutView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()

    @extend_schema(
        tags=["Authentication"],
        summary="Log out and revoke a refresh token",
        description=(
            "Blacklist the submitted refresh token. This endpoint uses the refresh-token "
            "credential in the request body and does not require an access token."
        ),
        request=LogoutSerializer,
        responses={
            200: MessageSerializer,
            400: OpenApiResponse(
                LogoutErrorSerializer,
                description="Refresh token is invalid, expired, or already revoked.",
            ),
        },
        examples=[
            OpenApiExample("Logout request", value={"refresh": "REFRESH_TOKEN"}, request_only=True),
            OpenApiExample(
                "Logout response",
                value={"detail": "Refresh token revoked."},
                response_only=True,
                status_codes=["200"],
            ),
        ],
        auth=[],
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            serializer.refresh_token.blacklist()
        except TokenError as exc:
            return Response({"refresh": [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Refresh token revoked."}, status=status.HTTP_200_OK)
