# İstanbul'un bir günü

Hafta içi bir günde İstanbul'daki bütün otobüs, minibüs, dolmuş, metro, tramvay, Marmaray ve vapur seferleri, gerçek bir gece haritası üzerinde 60 saniyede. Video 04:00'te başlıyor, ertesi gün 04:00'te bitiyor; her kare 48 saniyeye karşılık geliyor.

![Sabah 08:24, Boğaz girişi](docs/onizleme.gif)

**Video (1920×1080, 60 sn):** [Releases sayfasından indirin](../../releases/latest)

![Sabah 08:24'te Boğaz girişi](docs/kapak.jpg)

## Ne gösteriyor

Bir günde 155.178 sefer: 51.929 otobüs, yaklaşık 94.631 minibüs ve dolmuş, 7.122 raylı sistem ve 1.496 vapur seferi. Her araç tarifedeki saatine göre yürür; otobüsler gerçek sokakları, metro ve vapurlar kendi hat çizgilerini izler. Kamera sabah zirvesinde Boğaz girişine ve Kadıköy'e yaklaşır, öğleden sonra iki yakayı birlikte gösterir, gece yeniden bütün şehre açılır.

| Saat | Yoldaki araç | Otobüs | Minibüs ve dolmuş | Raylı | Vapur |
|---|---|---|---|---|---|
| 05:00 | 163 | 57 | 105 | 0 | 1 |
| 06:00 | 2.735 | 1.068 | 1.632 | 32 | 3 |
| 07:00 | 7.065 | 3.269 | 3.630 | 133 | 33 |
| 08:00 | 8.190 | 3.969 | 3.960 | 184 | 77 |
| 12:00 | 6.676 | 2.868 | 3.581 | 161 | 66 |
| 18:00 | 7.104 | 3.223 | 3.618 | 185 | 78 |
| 21:00 | 5.627 | 2.456 | 2.983 | 156 | 32 |
| 00:00 | 1.443 | 738 | 603 | 95 | 7 |
| 02:00 | 133 | 131 | 2 | 0 | 0 |

- Sabah 05:00'te yolda 163 araç var; 08:00'de 8.190 ile zirve.
- Öğlen yoldaki otobüs sayısı sabah zirvesine göre %28 az, akşam 18:00'de yeniden kabarıyor.
- Vapurlar sabah 08:00'de ve akşam 18:00–19:00'da aynı anda 80'e yakın.
- Gece 02:00'de şehrin bütün toplu taşıması 133 araç, neredeyse hepsi gece otobüsü.

![Günün akışı: 05:30, 08:00, 08:24, 10:48, 19:12, 00:00](docs/gunun-akisi.jpg)

## Nasıl yapıldı

```mermaid
flowchart LR
  A[İBB GTFS<br>İETT + raylı/deniz] --> B[hazirla.py<br>hafta içi seferler,<br>ara durak saatleri]
  C[OpenStreetMap<br>yol ağı] --> D[yollar.py<br>durak çiftleri arası<br>en kısa yol]
  D --> B
  E[GTFS shapes<br>raylı ve vapur hatları] --> B
  B --> F[kareler.npz<br>8,1 milyon konum]
  G[OpenFreeMap karoları] --> H[harita_cek.mjs<br>7680×4320 gece zemini]
  F --> I[ciz.py<br>kamera, ışık izi, bilgi şeridi]
  H --> I
  I --> J[60 sn MP4]
```

1. **Seferler** (`hazirla.py`). İETT tarifesinden hafta içi seferler, raylı/deniz/minibüs tarifesinden bir Çarşamba gününe geçerli seferler alınır. Sıklık tablosuyla tanımlanan seferler (çoğu minibüs ve dolmuş) her başlangıç saati için çoğaltılır.
2. **Ara durak saatleri.** İETT tarifesinde yalnız ilk ve son durağın saati var. Aradaki duraklara saat, güzergâh boyunca katedilen mesafeyle orantılı dağıtılır.
3. **Güzergâhlar** (`yollar.py`). Otobüs ve minibüs, iki durak arasında OpenStreetMap yol ağındaki en kısa yolu izler; tek yönlü yollar hesaba katılır (scipy Dijkstra). Yol bulunamayan ya da düz mesafenin 2,5 katından uzun dolanan çiftler düz çizgide kalır. Raylı sistem ve vapur, GTFS'teki hat çizgisinin iki durak arasındaki parçasından gider.
4. **Harita** (`harita.py`, `harita_cek.mjs`). OpenFreeMap vektör karoları MapLibre ile yazısız bir gece stilinde, 4×4 parça halinde 7680×4320 çekilir. Araç konumları aynı Web Mercator çerçevesine çevrilir.
5. **Çizim** (`ciz.py`). Her karede kamera haritadan kesit alır; araçlar bir önceki karedeki yerlerinden bugünkü yerlerine uzanan ışık izleriyle çizilir, sonra ffmpeg ile H.264'e yazılır.

| Ölçüm | Değer |
|---|---|
| Yol üzerinden giden otobüs ve minibüs durak çifti | 37.695 / 39.810 (%94,7) |
| Hat çizgisinden giden raylı ve vapur durak çifti | 807 / 860 (%93,8) |
| Durak sırası bozuk olduğu için çıkarılan sefer (iki durak arası 12 km'den uzun) | 4.379 (otobüslerin %2,5'i) |
| Karelerdeki araç konumu | 8.164.915 |

## Veri ve lisanslar

| Veri | Kaynak | Lisans |
|---|---|---|
| Otobüs tarifesi | İBB Açık Veri Portalı, [İETT GTFS](https://data.ibb.gov.tr/dataset/iett-gtfs-verisi) (Mart 2026) | İBB Açık Veri Lisansı |
| Metro, tramvay, Marmaray, vapur, minibüs, dolmuş | İBB Açık Veri Portalı, [Toplu Taşıma GTFS](https://data.ibb.gov.tr/dataset/public-transport-gtfs-data) (2023–24) | İBB Açık Veri Lisansı |
| Yol ağı | © OpenStreetMap katkıcıları; Overpass API ve [BBBike İstanbul kesiti](https://download.bbbike.org/osm/bbbike/Istanbul/) | ODbL |
| Harita zemini | [OpenFreeMap](https://openfreemap.org), © OpenStreetMap katkıcıları | ODbL |
| Harita çizimi | [MapLibre GL JS](https://maplibre.org) (`site_harita/`) | BSD-3 |

Ham veri depoda yok; aşağıdaki adımlarla indirilir.

## Sınırlar

- Konumlar tarifeden hesaplanır; gerçek zamanlı araç takibine dayanmaz.
- Ara durak saatleri tahmindir: trafik, ışık ve yolcu inişi hesaba katılmaz.
- Raylı sistem, vapur, minibüs ve dolmuş tarifesinin yayımlanmış en güncel hali 2023–24 tarihli; sonradan açılan hatlar yok. Otobüs tarifesi Mart 2026.
- Minibüs ve dolmuş seferleri sıklık tablosundan türetildiği için sayıları yaklaşıktır.
- Metrobüs, İETT tarifesinin içinde otobüs olarak yer alır.
- Karadeniz kıyısındaki seyrek bir kuzey şeridinin yol verisi alınamadı; oradaki az sayıda hat düz çizgiyle gider.

## Çalıştırma

Gerekenler: Python 3.10+, Node 18+, ffmpeg. İşlemci yeterli, ekran kartı gerekmez.

```sh
pip install -r requirements.txt
npm install && npx playwright install chromium

# 1. tarifeler: İBB Açık Veri Portalı'ndan iki GTFS paketi
#    veri/ham/iett/  (agency, calendar, routes, stops, trips, stop_times)
#    veri/ham/rayli/ (agency, calendar, frequencies, routes, shapes, stops, stop_times, trips)
# 2. yol ağı (OpenStreetMap)
python araclar/yol_indir.py          # Overpass, dört parça
python araclar/osm_oku.py            # BBBike İstanbul kesiti varsa (veri/ham/osm/Istanbul.osm.gz)
# 3. harita çerçevesi ve zemin
python araclar/harita.py
node araclar/harita_cek.mjs          # ~3 dk
# 4. seferler, güzergâhlar, konumlar (~10 dk)
python araclar/hazirla.py
# 5. video (~50 dk)
python araclar/ciz.py                # cikti/istanbul-bir-gun.mp4
python araclar/ciz.py --kare 330     # tek kare denemesi
```

Yazı tipi olarak Windows'taki Bahnschrift kullanılır; başka sistemde `YAZI_TIPI=/yol/yazi.ttf` verin. Yerel bir Chromium için `CHROMIUM_YOLU` ortam değişkeni kullanılabilir.

## Klasörler

```
araclar/
  harita.py          ortak Web Mercator çerçevesi
  harita_cek.mjs     gece harita zemini (MapLibre + OpenFreeMap)
  yol_indir.py       Overpass'ten yol ağı
  osm_oku.py         BBBike OSM kesitinden yol ağı
  yollar.py          yol çizgesi ve durak çifti güzergâhları
  hazirla.py         seferler, ara durak saatleri, karelerde konumlar
  ciz.py             kamera, ışık izi, bilgi şeridi, video
site_harita/         zemin çekimi için MapLibre sayfası
docs/                README görselleri
veri/                harita.json, ozet.json (ham veri ve ara dosyalar git'e girmez)
```

## Lisans

Kod MIT lisanslıdır. Veri ve harita, yukarıdaki tablodaki kaynakların lisanslarını taşır; videoyu paylaşırken İBB Açık Veri Portalı ve OpenStreetMap katkıcılarını kaynak gösterin.
