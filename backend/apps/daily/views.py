from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .engine import today_payload
from .models import DailyStage
from .serializers import DailyStageSerializer
from .services import complete_stage, set_feedback, skip_stage
from .verification import DailyVerificationError


class DailyView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        payload = today_payload(request.user)
        payload["stages"] = DailyStageSerializer(payload["stages"], many=True).data
        return Response(payload)


class DailyStageActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, action):
        if action == "complete":
            try:
                stage, created, points = complete_stage(request.user, pk)
            except DailyStage.DoesNotExist:
                return Response({"detail": "Stage not found."}, status=status.HTTP_404_NOT_FOUND)
            except (ValueError, DailyVerificationError) as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            return Response({
                "stage": DailyStageSerializer(stage).data,
                "already_completed": not created,
                "points_awarded": points,
            })

        if action == "skip":
            try:
                stage = skip_stage(request.user, pk, request.data.get("note") or "")
            except DailyStage.DoesNotExist:
                return Response({"detail": "Stage not found."}, status=status.HTTP_404_NOT_FOUND)
            except ValueError as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            return Response({"stage": DailyStageSerializer(stage).data})

        if action == "feedback":
            try:
                feedback = set_feedback(
                    request.user, pk, request.data.get("verdict"), request.data.get("note") or ""
                )
            except DailyStage.DoesNotExist:
                return Response({"detail": "Stage not found."}, status=status.HTTP_404_NOT_FOUND)
            except ValueError as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            return Response({
                "id": feedback.id,
                "verdict": feedback.verdict,
                "note": feedback.note,
            })

        return Response({"detail": "Unknown action."}, status=status.HTTP_400_BAD_REQUEST)
