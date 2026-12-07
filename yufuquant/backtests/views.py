from django.utils.decorators import method_decorator
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, viewsets
from rest_framework.pagination import LimitOffsetPagination

from .models import Backtest
from .serializers import BacktestSerializer


class BacktestPagination(LimitOffsetPagination):
    default_limit = 50


@method_decorator(
    name="list",
    decorator=extend_schema(summary="Return backtests", request=BacktestSerializer),
)
@method_decorator(
    name="retrieve",
    decorator=extend_schema(summary="Backtest detail", request=BacktestSerializer),
)
@method_decorator(
    name="create",
    decorator=extend_schema(
        summary="Run a strategy backtest", request=BacktestSerializer
    ),
)
class BacktestViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = BacktestSerializer
    permission_classes = [permissions.IsAdminUser]
    pagination_class = BacktestPagination

    def get_queryset(self):
        return Backtest.objects.select_related("strategy").order_by("-created_at")
