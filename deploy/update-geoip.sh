#!/usr/bin/env sh
# Ixtiyoriy: server joylashuvi (davlat/shahar/tashkilot) uchun DB-IP "Lite" bazalarini yuklaydi (bepul, CC BY 4.0).
# Loyiha ildizidan ishga tushiring: sh deploy/update-geoip.sh   (oyiga bir marta yangilash yetarli)
# Eslatma: DB-IP litsenziyasi sayt(landing)da "IP Geolocation by DB-IP" (https://db-ip.com) havolasini talab qiladi.
set -eu
mkdir -p geoip
ym=$(date +%Y-%m)
for kind in city asn; do
  curl -fsSL "https://download.db-ip.com/free/dbip-${kind}-lite-${ym}.mmdb.gz" | gunzip > "geoip/dbip-${kind}-lite.mmdb.tmp"
  mv "geoip/dbip-${kind}-lite.mmdb.tmp" "geoip/dbip-${kind}-lite.mmdb"
done
echo "OK. So'ng: docker compose restart web"
