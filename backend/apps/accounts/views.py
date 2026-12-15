from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from uuid import uuid4
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from PIL import Image, UnidentifiedImageError

from apps.core.services.export import build_user_export

from .models import MAX_AVATAR_BYTES, Profile
from .serializers import (
    ChangePasswordSerializer,
    MeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
)

User = get_user_model()


def revoke_user_refresh_tokens(user):
    """Blacklist every outstanding refresh token after a password change or reset."""
    with transaction.atomic():
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)


def validate_avatar_file(uploaded):
    """Reject unsafe uploads and return a safe extension for the stored file."""
    if uploaded.size > MAX_AVATAR_BYTES:
        raise ValueError("Avatar images must be 5 MB or smaller.")
    try:
        image = Image.open(uploaded)
        if image.width * image.height > 40_000_000:
            raise ValueError("Avatar images must be 40 megapixels or smaller.")
        image.verify()
        image_format = image.format
        if image_format not in {"JPEG", "PNG", "WEBP"}:
            raise ValueError("Use a JPEG, PNG, or WebP image.")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("Upload a valid image file.") from None
    finally:
        uploaded.seek(0)
    return {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}[image_format]


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"


class CodepulseTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        # Registration stores emails in lowercase, so login must compare the same way.
        email = attrs.get(self.username_field)
        if isinstance(email, str):
            attrs[self.username_field] = email.strip().lower()
        data = super().validate(attrs)
        Profile.objects.get_or_create(user=self.user, defaults={"display_name": self.user.username})
        data["user"] = MeSerializer(self.user, context=self.context).data
        return data


class CodepulseTokenObtainPairView(TokenObtainPairView):
    serializer_class = CodepulseTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class ProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        Profile.objects.get_or_create(user=request.user, defaults={"display_name": request.user.username})
        return Response(MeSerializer(request.user, context={"request": request}).data)

    def patch(self, request):
        profile, _ = Profile.objects.get_or_create(
            user=request.user, defaults={"display_name": request.user.username}
        )
        payload = request.data
        # Multipart avatar uploads arrive as flat fields, not a nested profile object.
        if hasattr(payload, "get") and getattr(payload, "dict", None) and not isinstance(payload.get("profile"), dict):
            data = {"profile": {}}
            for key in (
                "display_name", "bio", "country", "timezone", "preferred_language", "theme",
                "notify_reviews", "notify_goals", "notify_contests", "notify_email",
                "privacy_show_profile", "privacy_show_stats", "onboarding_completed",
            ):
                if key in payload:
                    value = payload.get(key)
                    if value in ("true", "false"):
                        value = value == "true"
                    elif key.startswith(("notify_", "privacy_", "onboarding_")):
                        value = value in (True, "True", "1", 1, "on")
                    data["profile"][key] = value
            if request.FILES.get("avatar"):
                avatar = request.FILES["avatar"]
                try:
                    extension = validate_avatar_file(avatar)
                except ValueError as exc:
                    return Response({"avatar": [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
                # Use the detected format, never the client-supplied extension.
                avatar.name = f"{request.user.pk}-{uuid4().hex[:12]}{extension}"
                profile.avatar = avatar
                profile.save(update_fields=["avatar"])
        else:
            data = payload
        serializer = MeSerializer(request.user, data=data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        request.user.refresh_from_db()
        return Response(MeSerializer(request.user, context={"request": request}).data)

    def delete(self, request):
        password = request.data.get("password")
        if not password or not request.user.check_password(password):
            return Response({"detail": "Enter your password to delete the account."}, status=status.HTTP_400_BAD_REQUEST)
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DeleteAvatarView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request):
        profile, _ = Profile.objects.get_or_create(
            user=request.user, defaults={"display_name": request.user.username}
        )
        if profile.avatar:
            profile.avatar.delete(save=False)
        profile.avatar = None
        profile.save(update_fields=["avatar"])
        return Response(MeSerializer(request.user, context={"request": request}).data)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        revoke_user_refresh_tokens(request.user)
        return Response({"detail": "Your password was changed."})


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        raw_refresh = request.data.get("refresh")
        if not isinstance(raw_refresh, str) or not raw_refresh:
            return Response({"detail": "A refresh token is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            refresh = RefreshToken(raw_refresh)
            if str(refresh.get("user_id")) != str(request.user.pk):
                return Response(
                    {"detail": "This refresh token does not belong to the authenticated user."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            refresh.blacklist()
        except TokenError:
            return Response({"detail": "Invalid or expired refresh token."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_205_RESET_CONTENT)


class PasswordResetRequestView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
            send_mail(
                "Reset your CODEPULSE password",
                f"Use this link to reset your password: {link}\nIf you did not request it, ignore this email.",
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True,
            )
        # Do not reveal whether an account exists.
        return Response({"detail": "If that email is registered, a reset link has been sent."})


class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = User.objects.get(pk=force_str(urlsafe_base64_decode(serializer.validated_data["uid"])))
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            return Response({"detail": "This reset link is not valid."}, status=status.HTTP_400_BAD_REQUEST)
        if not default_token_generator.check_token(user, serializer.validated_data["token"]):
            return Response({"detail": "This reset link is not valid or has expired."}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        revoke_user_refresh_tokens(user)
        return Response({"detail": "Your password was reset. You can sign in now."})


class DataExportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(build_user_export(request.user))


class PublicProfileView(APIView):
    """Read-only progress page that a user can share. Off by default."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public"

    def get(self, request, token):
        from apps.core.services.analytics import profile_solved_total, topic_stats, user_headline_stats

        profile = (
            Profile.objects.filter(public_token=token, is_public=True, user__is_active=True)
            .select_related("user")
            .first()
        )
        if not profile or not token:
            raise NotFound("This progress page is not available.")
        user = profile.user
        show_profile = profile.privacy_show_profile
        show_stats = profile.privacy_show_stats
        avatar_url = None
        if show_profile and profile.avatar:
            avatar_url = request.build_absolute_uri(profile.avatar.url)
        stats = None
        if show_stats:
            headline = user_headline_stats(user)
            stats = {
                "solved": headline["profile_solved"] if headline["profile_solved"] is not None else headline["solved"],
                "synced_solved": headline["solved"],
                "solved_this_week": headline["solved_this_week"],
                "streak": headline["streak"],
                "current_rating": headline["current_rating"],
                "rating_platform": headline["rating_platform"],
                "max_rating": headline["max_rating"],
                "profile_solved": profile_solved_total(user),
                "topics": [
                    {"topic": row["topic"], "rate": row["rate"], "total": row["total"]}
                    for row in topic_stats(user)[:5]
                ],
            }
        return Response({
            "display_name": (profile.display_name or user.username) if show_profile else "CODEPULSE user",
            "avatar_url": avatar_url,
            "bio": profile.bio if show_profile else "",
            "country": profile.country if show_profile else "",
            "joined": user.date_joined.date().isoformat() if show_profile else None,
            "stats": stats,
            "generated_at": timezone.now().isoformat(),
        })
