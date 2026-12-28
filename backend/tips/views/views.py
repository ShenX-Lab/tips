import logging
import time

import psutil
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView

from tips.models import DataInfo, FileInfo

logger = logging.getLogger(__name__)


@api_view(['POST'])
def get_orders(request):
    try:
        # 查询所有 orders 并去重
        orders_list = list(DataInfo.objects.values_list('orders', flat=True).distinct())

        # 总条目数
        count_all = DataInfo.objects.count()

        # 不同物种数
        count_species = DataInfo.objects.values('species').distinct().count()

        return Response({
            'status': 'success',
            'orders': orders_list,
            'picture_url': '/media/',
            'count_all': count_all,
            'count_species': count_species,
            'data_size': 3172
        }, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({'status': 'error', 'message': str(e)},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class GetServerLoadAPIView(APIView):
    def get(self, request, *args, **kwargs):
        serverload = self.get_load()
        return Response({'serverload': serverload})

    @staticmethod
    def get_load():
        # 初次采样
        io_counters_start = psutil.disk_io_counters()
        start_time = time.time()
        cpu_load = psutil.cpu_percent(0.5)
        # 第二次采样
        io_counters_end = psutil.disk_io_counters()
        end_time = time.time()
        # 计算时间差
        time_diff = end_time - start_time
        # 计算读取占用率（以 MB/s 为单位）
        read_bytes = io_counters_end.read_bytes - io_counters_start.read_bytes
        read_speed_mb_s = read_bytes / time_diff / (1024 * 1024)
        logger.debug(f'cpu:{cpu_load};io:{read_speed_mb_s}')
        if cpu_load >= 80 or read_speed_mb_s >= 800:
            return "high"
        elif 20 < cpu_load < 80 or 100 < read_speed_mb_s < 800:
            return "medium"
        else:
            return "low"


@api_view(['GET'])
def get_file_info(request):
    return Response(list(FileInfo.objects.values()))
