"""Контрольный REST API эндпоинт для проверки формата JSON и авторизации."""

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from booking.models import Reservation


class MyReservationsAPI(APIView):
    """Возвращает бронирования только текущего авторизованного пользователя."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = (
            Reservation.objects.filter(user=request.user)
            .order_by("pk")
            .values("id", "purpose", "confirmed")
        )
        return Response(list(rows))
