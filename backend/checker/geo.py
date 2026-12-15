"""Server joylashuvi (davlat, shahar, tashkilot). Ixtiyoriy: .mmdb bazalar berilmasa geo=None qaytadi.

Qo'llab-quvvatlanadi: MaxMind GeoLite2 yoki DB-IP "lite" (bir xil .mmdb formati).
  GEOIP_CITY_DB — City (yoki Country) bazasi yo'li, GEOIP_ASN_DB — ASN bazasi yo'li (tashkilot nomi uchun).
"""
import logging
from functools import lru_cache

from django.conf import settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def _reader(path: str):
    if not path:
        return None
    try:
        import maxminddb

        return maxminddb.open_database(path)
    except Exception:
        logger.warning('GeoIP bazasini ochib bo\'lmadi: %s', path, exc_info=True)
        return None


def _name(node) -> str:
    names = (node or {}).get('names') or {}
    return names.get('en') or next(iter(names.values()), '')


def lookup(ip: str | None) -> dict | None:
    if not ip:
        return None
    result = {'cc': '', 'city': '', 'org': ''}
    try:
        city_db = _reader(settings.GEOIP_CITY_DB)
        if city_db is not None:
            record = city_db.get(ip) or {}
            result['cc'] = ((record.get('country') or {}).get('iso_code') or '').upper()
            result['city'] = _name(record.get('city'))
        asn_db = _reader(settings.GEOIP_ASN_DB)
        if asn_db is not None:
            result['org'] = (asn_db.get(ip) or {}).get('autonomous_system_organization') or ''
    except Exception:
        logger.warning('GeoIP qidiruvi xato berdi (%s)', ip, exc_info=True)
        return None
    return result if any(result.values()) else None
