# Oventech v2

Sahadaki ESP32 (firmware 2.1.0) ve HMI değişmeden çalışan yeni sunucu ve arayüz.

## Denemek
`python v2/araclar/deneme.py` komutu, en yeni yedeğin kopyasını ve sahte bir ESP32'yi http://localhost:5080 adresinde açar. Hesaplar dosyanın başında. Canlı sisteme dokunmaz.

## Testler
`cd v2 && python -m unittest`. Gerçek yedekle geçişi de denemek için `OVENTECH_YEDEK=<yedek.db>` verin.

## Yayına almadan önce
1. Render'da kalıcı disk bağlayın ve `VERI_KLASORU` değişkenini o klasöre ayarlayın. Disk yoksa her yeniden başlatmada veri silinir.
2. Canlıdan taze yedek alın. Geçiş ilk açılışta kendiliğinden yapılır, eski dosyanın kopyası aynı klasörde kalır.
3. Servisin kök klasörünü `v2`, başlatma komutunu `gunicorn --workers 1 --threads 8 app:app` yapın.
4. `PLATFORM_ADMIN_USER`, `PLATFORM_ADMIN_PASSWORD`, `PLATFORM_ADMIN_KEY` aynı kalır.

Geri dönüş: şifreler ilk girişte güçlü biçime çevrilir, eski sürüm bunları tanımaz. v1'e dönerken geçiş öncesi kopyayı kullanın.
