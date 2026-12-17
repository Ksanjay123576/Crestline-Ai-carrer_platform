from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import build_dashboard


class DashboardView(APIView):
    """GET /api/dashboard/ - a summary built from the user's own data."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(build_dashboard(request.user))
