import os
import sqlite3
from contextlib import contextmanager

VERI_KLASORU = os.environ.get('VERI_KLASORU') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
yol = os.path.join(VERI_KLASORU, 'oventechiot.db')


def ac(dosya=None):
    c = sqlite3.connect(dosya or yol, timeout=15, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys = ON')
    c.execute('PRAGMA busy_timeout = 15000')
    c.execute('PRAGMA synchronous = NORMAL')
    return c


@contextmanager
def oku():
    c = ac()
    try:
        yield c
    finally:
        c.close()


@contextmanager
def yaz():
    c = ac()
    try:
        c.execute('BEGIN IMMEDIATE')
        yield c
        c.execute('COMMIT')
    except BaseException:
        if c.in_transaction:
            c.execute('ROLLBACK')
        raise
    finally:
        c.close()


def tek(c, sql, *p):
    r = c.execute(sql, p).fetchone()
    return dict(r) if r else None


def hepsi(c, sql, *p):
    return [dict(r) for r in c.execute(sql, p).fetchall()]


def deger(c, sql, *p):
    r = c.execute(sql, p).fetchone()
    return r[0] if r else None
