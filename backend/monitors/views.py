import logging
from datetime import timedelta

from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.viewsets import ModelViewSet

from .models import Monitor, PingLog
from .serializers import MonitorSerializer, PingLogSerializer
from .tasks import check_single_monitor

logger = logging.getLogger(__name__)


class LogPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 2000


# Monitorni qayta tekshirishga ta'sir qiladigan maydonlar: o'zgarsa, eski holat/xatolar hisoblagichi yaroqsiz.
CHECK_AFFECTING_FIELDS = ('url', 'method', 'headers', 'body', 'timeout')
OVERVIEW_LOGS = 24


class MonitorViewSet(ModelViewSet):
    serializer_class = MonitorSerializer
    throttle_classes = [UserRateThrottle]

    def get_queryset(self):
        return Monitor.objects.filter(owner=self.request.user).order_by('-created_at')  # type: ignore

    def perform_create(self, serializer):
        monitor = serializer.save(owner=self.request.user)
        self._enqueue_check(monitor.id)

    def perform_update(self, serializer):
        before = serializer.instance
        old = {name: getattr(before, name) for name in CHECK_AFFECTING_FIELDS}
        was_active = before.is_active
        monitor = serializer.save()

        request_changed = any(getattr(monitor, name) != old[name] for name in CHECK_AFFECTING_FIELDS)
        if request_changed:
            monitor.last_status = Monitor.MonitorStatus.PENDING
            monitor.consecutive_failures = 0
            monitor.save(update_fields=['last_status', 'consecutive_failures'])
        if monitor.is_active and (request_changed or not was_active):
            self._enqueue_check(monitor.id)

    @staticmethod
    def _enqueue_check(monitor_id: int) -> bool:
        try:
            check_single_monitor.delay(monitor_id)
            return True
        except Exception:
            logger.exception('Tekshiruvni navbatga qo\'yib bo\'lmadi (monitor=%s)', monitor_id)
            return False

    @action(detail=False, methods=['get'], url_path='overview')
    def overview(self, request):
        """Bosh sahifa uchun: barcha monitorlar + oxirgi loglar + 24 soatlik uptime (bitta so'rovda)."""
        monitors = list(self.get_queryset())
        since = timezone.now() - timedelta(hours=24)
        totals = {
            row['monitor_id']: row
            for row in PingLog.objects.filter(monitor__in=monitors, created_at__gte=since)
            .values('monitor_id')
            .annotate(total=Count('id'), ok=Count('id', filter=Q(status_code__lt=400)))
        }
        items = []
        for monitor in monitors:
            # Har monitor uchun alohida LIMIT so'rovi (indeks bo'yicha tez); monitorlar soni cheklangan (MAX_MONITORS_PER_USER).
            logs = PingLog.objects.filter(monitor=monitor)[:OVERVIEW_LOGS]
            row = totals.get(monitor.id)
            items.append({
                **self.get_serializer(monitor).data,
                'uptime_24h': round(row['ok'] * 100 / row['total'], 2) if row and row['total'] else None,
                'logs': PingLogSerializer(logs, many=True).data,
            })
        return Response(items)

    @action(detail=True, methods=['get'], url_path='logs')
    def logs(self, request, pk=None):
        monitor = self.get_object()
        queryset = PingLog.objects.filter(monitor=monitor)
        paginator = LogPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(PingLogSerializer(page, many=True).data)

    @action(detail=True, methods=['get'], url_path='stats')
    def stats(self, request, pk=None):
        monitor = self.get_object()
        now = timezone.now()
        result = {'monitor': monitor.id, 'last_status': monitor.last_status}
        for label, delta in (('24h', timedelta(hours=24)), ('7d', timedelta(days=7)), ('30d', timedelta(days=30))):
            agg = PingLog.objects.filter(monitor=monitor, created_at__gte=now - delta).aggregate(
                total=Count('id'),
                ok=Count('id', filter=Q(status_code__lt=400)),
                avg_ms=Avg('response_time_ms', filter=Q(status_code__lt=400)),
            )
            total = agg['total']
            result[label] = {
                'checks': total,
                'uptime_percent': round(agg['ok'] * 100 / total, 2) if total else None,
                'avg_response_ms': round(agg['avg_ms']) if agg['avg_ms'] is not None else None,
            }
        return Response(result)

    @action(detail=True, methods=['post'], url_path='check-now')
    def check_now(self, request, pk=None):
        monitor = self.get_object()
        if not self._enqueue_check(monitor.id):
            return Response({'detail': 'Navbat xizmati vaqtincha ishlamayapti.'}, status=503)
        return Response({'detail': 'Tekshiruv navbatga qo\'yildi.'}, status=202)
