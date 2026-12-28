import ipaddress
import logging
import re
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.db.models import Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import VisitDaily

logger = logging.getLogger(__name__)

BOT_PATTERN = re.compile(
    r'bot|crawler|spider|slurp|headless|python-requests|curl|wget|httpclient',
    re.IGNORECASE,
)
CACHE_TTL = 300
VISIT_RATE_LIMIT = 120  # per IP per minute; nginx limit_req is the primary guard
ALLOWED_DAYS = {0, 7, 30, 365}

_geoip_reader = None
_geoip_checked = False


def _get_geoip_reader():
    global _geoip_reader, _geoip_checked
    if _geoip_checked:
        return _geoip_reader
    _geoip_checked = True
    path = settings.TIPS_GEOIP_DB
    try:
        import geoip2.database

        _geoip_reader = geoip2.database.Reader(path)
        logger.info('Loaded GeoIP database from %s', path)
    except Exception:
        logger.warning(
            'GeoIP database unavailable at %s; visits will be recorded as XX',
            path,
        )
        _geoip_reader = None
    return _geoip_reader


def _client_ip(request):
    if getattr(settings, 'TIPS_TRUST_PROXY', False):
        raw = request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR', '')
    else:
        raw = request.META.get('REMOTE_ADDR', '')
    return raw.split(',')[0].strip()


def _is_public_ip(ip):
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return not (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or address.is_multicast
        or address.is_unspecified
    )


def _geo(ip):
    """Resolve an IP to country, most-specific subdivision, and approximate coords."""
    empty = {
        'country_code': 'XX',
        'region_name': '',
        'latitude': 0.0,
        'longitude': 0.0,
    }
    reader = _get_geoip_reader()
    if reader is None:
        return empty

    try:
        response = reader.city(ip)
    except Exception:
        # Country-only databases (e.g. DBIP-Country-Lite) do not support city().
        try:
            country = reader.country(ip)
        except Exception:
            return empty
        return {
            'country_code': (country.country.iso_code or 'XX').upper(),
            'region_name': (country.country.name or '')[:100],
            'latitude': 0.0,
            'longitude': 0.0,
        }

    country_code = (response.country.iso_code or 'XX').upper()
    region_name = ''
    subdivisions = response.subdivisions
    if subdivisions:
        try:
            subdivision = subdivisions.most_specific
        except Exception:
            subdivision = subdivisions[0]
        region_name = subdivision.name or ''

    if not region_name:
        region_name = response.country.name or ''

    latitude = response.location.latitude
    longitude = response.location.longitude
    return {
        'country_code': country_code,
        'region_name': region_name[:100],
        'latitude': float(latitude) if latitude is not None else 0.0,
        'longitude': float(longitude) if longitude is not None else 0.0,
    }


@api_view(['POST'])
def record_visit(request):
    if not getattr(settings, 'TIPS_STATS_ENABLED', True):
        return Response(status=status.HTTP_204_NO_CONTENT)

    user_agent = request.META.get('HTTP_USER_AGENT', '')
    if user_agent and BOT_PATTERN.search(user_agent):
        return Response(status=status.HTTP_204_NO_CONTENT)

    ip = _client_ip(request)
    allow_local = getattr(settings, 'TIPS_STATS_ALLOW_LOCAL', False)
    if not ip or (not allow_local and not _is_public_ip(ip)):
        return Response(status=status.HTTP_204_NO_CONTENT)

    # Lightweight fallback; production nginx should also use limit_req.
    rate_key = f'tips:visit_rate:{ip}'
    try:
        recent = cache.get(rate_key, 0)
        if recent >= VISIT_RATE_LIMIT:
            return Response(status=status.HTTP_204_NO_CONTENT)
        cache.set(rate_key, recent + 1, 60)
    except Exception:
        pass

    geo = _geo(ip)
    visit_date = timezone.localdate()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                'INSERT INTO visit_daily '
                '(visit_date, country_code, region_name, page_views, lat_sum, lon_sum) '
                'VALUES (%s, %s, %s, 1, %s, %s) '
                'ON CONFLICT(visit_date, country_code, region_name) DO UPDATE SET '
                'page_views = page_views + 1, '
                'lat_sum = lat_sum + excluded.lat_sum, lon_sum = lon_sum + excluded.lon_sum',
                [
                    visit_date, geo['country_code'], geo['region_name'],
                    geo['latitude'], geo['longitude'],
                ],
            )
    except Exception:
        logger.exception('Failed to record visit')

    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
def visit_stats(request):
    raw_days = request.query_params.get('days', '30')
    try:
        days = int(raw_days)
    except (TypeError, ValueError):
        days = 30
    if days not in ALLOWED_DAYS:
        days = 30

    cache_key = f'tips:visit_stats:{days}'
    cached = cache.get(cache_key)
    if cached is not None:
        return Response(cached)

    queryset = VisitDaily.objects.all()
    if days:
        start = timezone.localdate() - timedelta(days=days - 1)
        queryset = queryset.filter(visit_date__gte=start)

    rows = list(
        queryset.values('country_code', 'region_name')
        .annotate(
            views=Sum('page_views'),
            lat_sum=Sum('lat_sum'),
            lon_sum=Sum('lon_sum'),
        )
        .order_by('-views')
    )

    total_views = int(sum(row['views'] for row in rows))
    unknown_views = int(sum(row['views'] for row in rows if row['country_code'] == 'XX'))
    items = []
    for row in rows:
        if row['country_code'] == 'XX':
            continue
        views = int(row['views'])
        if views <= 0:
            continue
        latitude = float(row['lat_sum'] or 0) / views
        longitude = float(row['lon_sum'] or 0) / views
        items.append({
            'country_code': row['country_code'],
            'region_name': row['region_name'] or '',
            'views': views,
            'latitude': latitude,
            'longitude': longitude,
        })

    payload = {
        'days': days,
        'total_views': total_views,
        'country_count': len({item['country_code'] for item in items}),
        'region_count': len(items),
        'unknown_views': unknown_views,
        'items': items,
        'updated_at': timezone.now().isoformat(),
    }
    # 空结果不缓存：新站点第一条访问后，地图能立刻显示出来。
    if total_views:
        cache.set(cache_key, payload, CACHE_TTL)
    return Response(payload)
