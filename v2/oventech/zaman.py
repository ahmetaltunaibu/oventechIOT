"""Tüm kayıtlar Türkiye saatiyle (UTC+3, yaz saati yok) metin olarak tutulur."""
from datetime import datetime, timedelta, timezone

BICIM = '%Y-%m-%d %H:%M:%S'
TR = timezone(timedelta(hours=3))


def simdi_dt():
    return datetime.now(TR).replace(tzinfo=None, microsecond=0)


def simdi():
    return simdi_dt().strftime(BICIM)


def coz(metin):
    if not metin:
        return None
    try:
        return datetime.strptime(str(metin)[:19], BICIM)
    except ValueError:
        return None


def yaz(dt):
    return dt.strftime(BICIM)


def once(saniye):
    return yaz(simdi_dt() - timedelta(seconds=saniye))


def gecen_sn(metin):
    dt = coz(metin)
    return None if dt is None else int((simdi_dt() - dt).total_seconds())


def epoch(metin):
    dt = coz(metin)
    return None if dt is None else int(dt.replace(tzinfo=TR).timestamp())
