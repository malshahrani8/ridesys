import os
from datetime import datetime
from math import radians, sin, cos, asin, sqrt

try:
    from zoneinfo import ZoneInfo
except ImportError:
    from backports.zoneinfo import ZoneInfo


def app_now():
    tz = ZoneInfo(os.environ.get('APP_TZ', 'Asia/Riyadh'))
    return datetime.now(tz).replace(tzinfo=None, microsecond=0)


def parse_dt(s):
    s = (s or '').strip()
    for f in ('%Y-%m-%dT%H:%M', '%Y-%m-%dT%H:%M:%S'):
        try:
            return datetime.strptime(s, f)
        except ValueError:
            pass
    return None


def fmt_dt(dt):
    # تنسيق شائع في السوق السعودي: يوم/شهر/سنة
    return dt.strftime('%d/%m/%Y %H:%M') if dt else None


def parse_coord(v, lo, hi):
    try:
        f = float(v)
        return f if lo <= f <= hi else None
    except (TypeError, ValueError):
        return None


def haversine(lat1, lng1, lat2, lng2):
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 6371.0 * 2 * asin(sqrt(a))


def road_distance(lat1, lng1, lat2, lng2):
    """تقدير طريق ≈ خط مستقيم × معامل تعرج."""
    return round(haversine(lat1, lng1, lat2, lng2) * 1.35, 1)