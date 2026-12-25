"""Şema kurulumu ve v1 -> v2 geçişi.

Geçiş yalnız EKLEME yapar: v1 tabloları/kolonları, cihaz kimlikleri ve tag
id'leri aynen kalır, çünkü sahadaki ESP32 bunlarla konuşuyor. İlk geçişten
önce veritabanının bir kopyası yanına yazılır.
"""
import json
import os
import secrets
import sqlite3

from . import panel, vt, zaman

SEMA_SURUMU = 2

V1_SEMA = '''
CREATE TABLE IF NOT EXISTS projeler (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kod TEXT UNIQUE NOT NULL, ad TEXT NOT NULL,
    olusturma_zamani TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS kullanicilar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proje_id INTEGER NOT NULL REFERENCES projeler(id) ON DELETE CASCADE,
    kullanici_adi TEXT UNIQUE NOT NULL, sifre_hash TEXT NOT NULL, ad_soyad TEXT NOT NULL,
    rol TEXT NOT NULL DEFAULT 'operator', olusturma_zamani TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS plc_profilleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT, marka TEXT, ad TEXT NOT NULL UNIQUE, aciklama TEXT,
    olusturma_zamani TIMESTAMP DEFAULT (datetime('now', '+3 hours')));
CREATE TABLE IF NOT EXISTS plc_profil_bolgeleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profil_id INTEGER NOT NULL REFERENCES plc_profilleri(id) ON DELETE CASCADE,
    onek TEXT NOT NULL, modbus_fonksiyon TEXT NOT NULL, sayi_sistemi TEXT NOT NULL DEFAULT 'onluk',
    adres_tabani INTEGER NOT NULL DEFAULT 0, varsayilan_veri_tipi TEXT DEFAULT 'bool', guven_notu TEXT,
    UNIQUE(profil_id, onek));
CREATE TABLE IF NOT EXISTS cihazlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proje_id INTEGER NOT NULL REFERENCES projeler(id) ON DELETE CASCADE,
    cihaz_kimlik TEXT UNIQUE NOT NULL, ad TEXT NOT NULL, son_gorulme TIMESTAMP,
    nav_stili TEXT NOT NULL DEFAULT 'ust_sekme', olusturma_zamani TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    baslangic_sayfa TEXT, wifi_sifirlama_istendi INTEGER NOT NULL DEFAULT 0,
    son_modbus_saglikli INTEGER, son_modbus_hata_sayisi INTEGER NOT NULL DEFAULT 0,
    son_modbus_hata_mesaji TEXT, son_modbus_rapor_zamani TIMESTAMP, son_wifi_rssi INTEGER,
    plc_profil_id INTEGER REFERENCES plc_profilleri(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS kullanici_cihaz_erisim (
    kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    PRIMARY KEY (kullanici_id, cihaz_id));
CREATE TABLE IF NOT EXISTS tagler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    ad TEXT NOT NULL, modbus_adres TEXT NOT NULL, veri_tipi TEXT NOT NULL DEFAULT 'bool',
    erisim TEXT NOT NULL DEFAULT 'read', olcek_min_raw REAL DEFAULT 0, olcek_max_raw REAL DEFAULT 0,
    olcek_min_muh REAL DEFAULT 0, olcek_max_muh REAL DEFAULT 0, deger TEXT, yazilacak_deger TEXT,
    deger_zamani TIMESTAMP, gecmis_araligi_sn INTEGER, gecmis_kayit_aktif INTEGER NOT NULL DEFAULT 0,
    plc_profil_id INTEGER REFERENCES plc_profilleri(id) ON DELETE SET NULL, dogal_adres TEXT,
    UNIQUE(cihaz_id, ad));
CREATE TABLE IF NOT EXISTS sayfalar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    ad TEXT NOT NULL, hedef TEXT NOT NULL DEFAULT 'masaustu', tuval_w INTEGER NOT NULL DEFAULT 1280,
    tuval_h INTEGER NOT NULL DEFAULT 800, arkaplan TEXT NOT NULL DEFAULT '#1e2d3d',
    elementler TEXT NOT NULL DEFAULT '[]', guncelleme_zamani TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(cihaz_id, ad, hedef));
CREATE TABLE IF NOT EXISTS medya (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    dosya_adi TEXT NOT NULL, mime_tipi TEXT NOT NULL, veri BLOB NOT NULL,
    olusturma_zamani TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS tag_deger_gecmis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tag_id INTEGER NOT NULL REFERENCES tagler(id) ON DELETE CASCADE,
    deger TEXT, zaman TIMESTAMP DEFAULT (datetime('now', '+3 hours')));
CREATE INDEX IF NOT EXISTS idx_gecmis_tag_zaman ON tag_deger_gecmis(tag_id, zaman);
CREATE TABLE IF NOT EXISTS tag_deger_gecmis_saatlik (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tag_id INTEGER NOT NULL REFERENCES tagler(id) ON DELETE CASCADE,
    saat TIMESTAMP NOT NULL, ort_deger REAL, min_deger REAL, maks_deger REAL, adet INTEGER,
    UNIQUE(tag_id, saat));
CREATE INDEX IF NOT EXISTS idx_gecmis_saatlik_tag_saat ON tag_deger_gecmis_saatlik(tag_id, saat);
CREATE TABLE IF NOT EXISTS alarm_kurallari (
    id INTEGER PRIMARY KEY AUTOINCREMENT, eleman_id TEXT UNIQUE NOT NULL,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tagler(id) ON DELETE CASCADE,
    tip TEXT NOT NULL DEFAULT 'bool', bool_tetik_deger TEXT DEFAULT '1', karsilastirma TEXT DEFAULT '>',
    esik_deger REAL DEFAULT 0, mesaj TEXT DEFAULT '',
    guncelleme_zamani TIMESTAMP DEFAULT (datetime('now', '+3 hours')));
CREATE TABLE IF NOT EXISTS alarm_kayitlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    kural_id INTEGER REFERENCES alarm_kurallari(id) ON DELETE SET NULL,
    tag_id INTEGER REFERENCES tagler(id) ON DELETE SET NULL,
    mesaj TEXT, deger TEXT, olusma_zamani TIMESTAMP DEFAULT (datetime('now', '+3 hours')),
    giderilme_zamani TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_alarm_kayit_cihaz ON alarm_kayitlari(cihaz_id, olusma_zamani);
CREATE TABLE IF NOT EXISTS firmware_dosyalari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proje_id INTEGER NOT NULL REFERENCES projeler(id) ON DELETE CASCADE,
    cihaz_id INTEGER REFERENCES cihazlar(id) ON DELETE CASCADE,
    dosya_adi TEXT NOT NULL, versiyon TEXT NOT NULL DEFAULT '1.0.0', aciklama TEXT, boyut INTEGER,
    md5_hash TEXT, veri BLOB NOT NULL, aktif INTEGER NOT NULL DEFAULT 1,
    yukleme_zamani TIMESTAMP DEFAULT (datetime('now', '+3 hours')));
CREATE TABLE IF NOT EXISTS firmware_gecmisi (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firmware_id INTEGER REFERENCES firmware_dosyalari(id) ON DELETE CASCADE,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    durum TEXT NOT NULL, hata_mesaji TEXT, zaman TIMESTAMP DEFAULT (datetime('now', '+3 hours')));
CREATE INDEX IF NOT EXISTS idx_fw_gecmis_cihaz ON firmware_gecmisi(cihaz_id, zaman);
'''

V2_SEMA = '''
CREATE TABLE IF NOT EXISTS v2_ayarlar (anahtar TEXT PRIMARY KEY, deger TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS v2_paneller (
    cihaz_id INTEGER PRIMARY KEY REFERENCES cihazlar(id) ON DELETE CASCADE,
    icerik TEXT NOT NULL, surum INTEGER NOT NULL DEFAULT 1, guncelleyen TEXT, guncelleme TEXT);
CREATE TABLE IF NOT EXISTS v2_komutlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tagler(id) ON DELETE CASCADE,
    deger TEXT NOT NULL, onceki TEXT, kullanici TEXT NOT NULL,
    durum TEXT NOT NULL DEFAULT 'bekliyor', esit_okuma INTEGER NOT NULL DEFAULT 0, neden TEXT,
    olusturma TEXT NOT NULL, gonderme TEXT, sonuc TEXT);
CREATE INDEX IF NOT EXISTS idx_v2_komut_durum ON v2_komutlar(cihaz_id, durum);
CREATE INDEX IF NOT EXISTS idx_v2_komut_zaman ON v2_komutlar(cihaz_id, olusturma);
CREATE TABLE IF NOT EXISTS v2_durumlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tag_id INTEGER NOT NULL REFERENCES tagler(id) ON DELETE CASCADE,
    deger TEXT NOT NULL, bas TEXT NOT NULL, son TEXT);
CREATE INDEX IF NOT EXISTS idx_v2_durum ON v2_durumlar(tag_id, bas);
CREATE INDEX IF NOT EXISTS idx_v2_durum_acik ON v2_durumlar(tag_id) WHERE son IS NULL;
CREATE TABLE IF NOT EXISTS v2_kopmalar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    kopma TEXT NOT NULL, donus TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_v2_kopma ON v2_kopmalar(cihaz_id, kopma);
CREATE TABLE IF NOT EXISTS v2_kilitler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cihaz_id INTEGER NOT NULL REFERENCES cihazlar(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tagler(id) ON DELETE CASCADE,
    yazilan TEXT, kosul_tag_id INTEGER NOT NULL REFERENCES tagler(id) ON DELETE CASCADE,
    kosul_deger TEXT NOT NULL DEFAULT '1', mesaj TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS v2_denetim (
    id INTEGER PRIMARY KEY AUTOINCREMENT, proje_id INTEGER, cihaz_id INTEGER, kullanici TEXT NOT NULL,
    eylem TEXT NOT NULL, ayrinti TEXT, zaman TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_v2_denetim ON v2_denetim(cihaz_id, zaman);
'''

EK_KOLONLAR = {
    'projeler': {'logo_medya_id': 'INTEGER'},
    'kullanicilar': {'son_giris': 'TEXT'},
    'cihazlar': {'konum': 'TEXT', 'firmware': 'TEXT'},
    'tagler': {'gorunen_ad': 'TEXT', 'birim': 'TEXT', 'ondalik': 'INTEGER', 'min_deger': 'REAL',
               'maks_deger': 'REAL', 'grup': 'TEXT'},
    'alarm_kurallari': {'oncelik': "TEXT NOT NULL DEFAULT 'kritik'", 'gecikme_sn': 'INTEGER NOT NULL DEFAULT 0',
                        'histerezis': 'REAL NOT NULL DEFAULT 0', 'aktif': 'INTEGER NOT NULL DEFAULT 1',
                        'cozum': 'TEXT', 'tetik_basi': 'TEXT'},
    'alarm_kayitlari': {'oncelik': 'TEXT', 'onaylayan': 'TEXT', 'onay_zamani': 'TEXT'},
    # v1'in daha eski şemalarından gelen yedekler için
}
V1_EK_KOLONLAR = {
    'plc_profilleri': {'marka': 'TEXT'},
    'cihazlar': {'baslangic_sayfa': 'TEXT', 'wifi_sifirlama_istendi': 'INTEGER NOT NULL DEFAULT 0',
                 'son_modbus_saglikli': 'INTEGER', 'son_modbus_hata_sayisi': 'INTEGER NOT NULL DEFAULT 0',
                 'son_modbus_hata_mesaji': 'TEXT', 'son_modbus_rapor_zamani': 'TIMESTAMP',
                 'son_wifi_rssi': 'INTEGER', 'plc_profil_id': 'INTEGER'},
    'tagler': {'gecmis_araligi_sn': 'INTEGER', 'gecmis_kayit_aktif': 'INTEGER NOT NULL DEFAULT 0',
               'plc_profil_id': 'INTEGER', 'dogal_adres': 'TEXT', 'yazilacak_deger': 'TEXT',
               'deger': 'TEXT', 'deger_zamani': 'TIMESTAMP'},
}


def _kolonlari_ekle(c, tanim):
    for tablo, kolonlar in tanim.items():
        var = {r[1] for r in c.execute(f'PRAGMA table_info({tablo})')}
        for ad, tip in kolonlar.items():
            if ad not in var:
                c.execute(f'ALTER TABLE {tablo} ADD COLUMN {ad} {tip}')


def _delta_profili(c):
    if vt.deger(c, 'SELECT COUNT(*) FROM plc_profilleri'):
        return
    pid = c.execute("INSERT INTO plc_profilleri (marka, ad, aciklama) VALUES ('Delta', 'Delta DVP Serisi', "
                    "'DVP serisi için X/Y/M/D adres çevirme kuralları.')").lastrowid
    c.executemany('INSERT INTO plc_profil_bolgeleri (profil_id, onek, modbus_fonksiyon, sayi_sistemi, '
                  'adres_tabani, varsayilan_veri_tipi, guven_notu) VALUES (?,?,?,?,?,?,?)', [
                      (pid, 'X', 'discrete_input', 'sekizli', 1025, 'bool', 'Sahada doğrulandı: X21 = 1042.'),
                      (pid, 'Y', 'coil', 'sekizli', 1280, 'bool', 'Adres tablosundan hesaplandı.'),
                      (pid, 'M', 'coil', 'onluk', 0, 'bool', 'Doğrulanmadı.'),
                      (pid, 'D', 'holding_register', 'onluk', 0, 'int', 'Doğrulanmadı.')])


def _v1_kilitleri(c, cihaz_id):
    """v1'de bir düğme, başka bir tag'in durumuna göre GİZLENEREK korunuyordu.
    Aynı kural artık sunucuda denetlenen bir kilit."""
    adlar = {t['id']: t for t in vt.hepsi(c, 'SELECT * FROM tagler WHERE cihaz_id = ?', cihaz_id)}
    gorulen = set()
    for s in c.execute('SELECT elementler FROM sayfalar WHERE cihaz_id = ?', (cihaz_id,)).fetchall():
        for el in json.loads(s['elementler'] or '[]'):
            tag, kosul = el.get('tag_id'), el.get('gizle_tag_id')
            if el.get('type') not in ('button', 'switch') or tag not in adlar or kosul not in adlar or tag == kosul:
                continue
            deger = str(el.get('gizle_deger') or '1')
            if (tag, kosul, deger) in gorulen:
                continue
            gorulen.add((tag, kosul, deger))
            karsit = panel.karsit_mi(adlar[tag]['ad'], adlar[kosul]['ad'])
            if 'run' in panel.sade(adlar[kosul]['ad']).split():
                hal = 'Fırın çalışırken' if deger == '1' else 'Fırın dururken'
            else:
                hal = f"{adlar[kosul]['gorunen_ad'] or adlar[kosul]['ad']} {'açıkken' if deger == '1' else 'kapalıyken'}"
            mesaj = f'{hal} kumanda edilemez.'
            c.execute('INSERT INTO v2_kilitler (cihaz_id, tag_id, yazilan, kosul_tag_id, kosul_deger, mesaj) '
                      'VALUES (?,?,?,?,?,?)', (cihaz_id, tag, '1' if karsit else None, kosul, deger, mesaj))


def _v1_verisini_tasi(c):
    for t in vt.hepsi(c, 'SELECT * FROM tagler'):
        o = panel.tag_onerisi(t)
        c.execute('UPDATE tagler SET gorunen_ad=?, birim=?, ondalik=?, min_deger=?, maks_deger=? WHERE id=?',
                  (o['gorunen_ad'], o['birim'], o['ondalik'], o['min_deger'], o['maks_deger'], t['id']))
    # Bekleyen eski yazma istekleri uygulanmasın: makine günler sonra bağlanınca kendi kendine hareket ederdi.
    c.execute('UPDATE tagler SET yazilacak_deger = NULL')

    # Aynı koşula iki kural varsa (biri isimsiz "Alarm") isimsiz olanı kapat.
    c.execute('''UPDATE alarm_kurallari SET aktif = 0 WHERE TRIM(COALESCE(mesaj,'')) IN ('', 'Alarm') AND EXISTS (
                   SELECT 1 FROM alarm_kurallari d WHERE d.id <> alarm_kurallari.id AND d.tag_id = alarm_kurallari.tag_id
                   AND d.tip = alarm_kurallari.tip AND d.bool_tetik_deger = alarm_kurallari.bool_tetik_deger
                   AND TRIM(COALESCE(d.mesaj,'')) NOT IN ('', 'Alarm'))''')
    c.execute('''UPDATE alarm_kayitlari SET giderilme_zamani = ? WHERE giderilme_zamani IS NULL
                 AND kural_id IN (SELECT id FROM alarm_kurallari WHERE aktif = 0)''', (zaman.simdi(),))

    for p in vt.hepsi(c, 'SELECT * FROM projeler'):
        logo = vt.deger(c, '''SELECT m.id FROM medya m JOIN cihazlar c ON c.id = m.cihaz_id
                              WHERE c.proje_id = ? AND LOWER(m.dosya_adi) LIKE ? ORDER BY m.id LIMIT 1''',
                        p['id'], f"%{p['kod'].lower()}%")
        c.execute('UPDATE projeler SET logo_medya_id = ? WHERE id = ?', (logo, p['id']))
    for cihaz in vt.hepsi(c, 'SELECT * FROM cihazlar'):
        _v1_kilitleri(c, cihaz['id'])
        panel.kaydet(c, cihaz['id'], panel.uret(c, cihaz), 'sistem')


def kur():
    os.makedirs(os.path.dirname(vt.yol), exist_ok=True)
    c = vt.ac()
    try:
        c.execute('PRAGMA journal_mode = WAL')
        tablolar = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        surum = int(vt.deger(c, "SELECT deger FROM v2_ayarlar WHERE anahtar='sema'") or 0) if 'v2_ayarlar' in tablolar else 0
        if surum >= SEMA_SURUMU:
            return
        if 'projeler' in tablolar and surum == 0 and vt.deger(c, 'SELECT COUNT(*) FROM projeler'):
            kopya = sqlite3.connect(vt.yol.replace('.db', '') + f"_v2-oncesi_{zaman.simdi_dt():%Y%m%d_%H%M%S}.db")
            c.backup(kopya)
            kopya.close()
        for sema in (V1_SEMA, V2_SEMA):
            for komut in sema.split(';\n'):
                if komut.strip():
                    c.execute(komut)
        c.execute('BEGIN IMMEDIATE')
        try:
            _kolonlari_ekle(c, V1_EK_KOLONLAR)
            _kolonlari_ekle(c, EK_KOLONLAR)
            _delta_profili(c)
            if surum == 0:
                _v1_verisini_tasi(c)
            c.execute("INSERT OR IGNORE INTO v2_ayarlar VALUES ('gizli_anahtar', ?)", (secrets.token_hex(32),))
            c.execute("INSERT OR IGNORE INTO v2_ayarlar VALUES ('kurulum', ?)", (zaman.simdi(),))
            c.execute("INSERT OR REPLACE INTO v2_ayarlar VALUES ('sema', ?)", (str(SEMA_SURUMU),))
            c.execute('COMMIT')
        except BaseException:
            c.execute('ROLLBACK')
            raise
    finally:
        c.close()
