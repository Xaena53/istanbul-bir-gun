# İstanbul'un bir günü

Hafta içi bir günde İstanbul'daki bütün otobüs, minibüs, dolmuş, raylı sistem ve vapur seferleri, tarifelerinden 60 saniyelik bir videoya (04:00'ten ertesi 04:00'e, kare başına 48 saniye).

- Otobüs ve minibüs, iki durak arasında OpenStreetMap yol ağındaki en kısa yolu izler (durak çiftlerinin %95'i; kalanı düz çizgi).
- Raylı sistem ve vapur, GTFS'teki gerçek hat çizgilerinden gider.
- Zemin: OpenFreeMap (OpenStreetMap) vektör karoları, MapLibre ile yazısız gece stilinde 7680×4320 çekilir; kamera bu görüntüden kesit alır.

## Veri ve sınırlar

| Veri | Kaynak | Not |
|---|---|---|
| Otobüs tarifesi | İBB Açık Veri Portalı, İETT GTFS (Mart 2026) | Yalnız ilk/son durak saatli; ara durak saatleri güzergâh boyunca mesafeye göre dolduruldu |
| Raylı, deniz, minibüs ve dolmuş | İBB Açık Veri Portalı, Toplu Taşıma GTFS (2023–24) | Yayımlanan en güncel sürüm; sonradan açılan hatlar yok. Minibüs ve dolmuş sıklık tablosundan çoğaltıldı |
| Yol ağı | OpenStreetMap (Overpass API ve BBBike İstanbul kesiti) | ODbL |
| Harita zemini | OpenFreeMap, OpenStreetMap katkıcıları | ODbL |

Durak sırası bozuk (ardışık iki durak arası 12 km'den uzun) seferler çıkarıldı: otobüslerin %2,5'i. Videodaki konumlar tarifeye göredir, araçların canlı konumu değildir.

## Çalıştırma

```sh
python araclar/harita.py          # çerçeve (Web Mercator)
node araclar/harita_cek.mjs       # zemin (veri/zemin.png)
python araclar/yol_indir.py; python araclar/osm_oku.py   # yol ağı
python araclar/hazirla.py         # seferler, güzergâhlar, karelerde konumlar (~8 dk)
python araclar/ciz2.py            # cikti/istanbul-bir-gun-v2.mp4
```
