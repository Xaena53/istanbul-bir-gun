"""İstanbul yol ağını OpenStreetMap'ten (Overpass API) dört parça halinde indirir: veri/ham/osm/yol_*.json
Otobüs ve minibüsün kullanabileceği yollar (servis yolu, patika ve otopark hariç)."""
import os, subprocess, sys, time
sys.stdout.reconfigure(encoding="utf-8")
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YOL = "motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link|busway|road"
G, K, B, D = 40.78, 41.42, 27.95, 29.95   # güney, kuzey, batı, doğu
ORTA_LAT, ORTA_LON = (G + K) / 2, (B + D) / 2
def bol(g, b, k, d):  # bir dörtgeni 2x2'ye böl
    ml, mo = (g + k) / 2, (b + d) / 2
    return [(g, b, ml, mo), (g, mo, ml, d), (ml, b, k, mo), (ml, mo, k, d)]
PARCA = {"0": (G, B, ORTA_LAT, ORTA_LON), "1": (G, ORTA_LON, ORTA_LAT, D), "2": (ORTA_LAT, B, K, ORTA_LON), "3": (ORTA_LAT, ORTA_LON, K, D)}
# büyük parça alınamadıysa dört küçük parçaya bölünür
for ad in ["0", "2"]:
    if not os.path.exists(os.path.join(KOK, "veri", "ham", "osm", f"yol_{ad}.json")):
        g, b, k, d = PARCA.pop(ad)
        for j, p in enumerate(bol(g, b, k, d)): PARCA[f"{ad}{j}"] = p
SUNUCU = ["https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://overpass-api.de/api/interpreter"]
for i, (g, b, k, d) in PARCA.items():
    hedef = os.path.join(KOK, "veri", "ham", "osm", f"yol_{i}.json")
    if os.path.exists(hedef) and os.path.getsize(hedef) > 1000: print("var:", hedef); continue
    sorgu = f'[out:json][timeout:900][maxsize:1073741824];way["highway"~"^({YOL})$"]({g},{b},{k},{d});out body geom qt;'
    for deneme in range(6):
        r = subprocess.run(["curl", "-sS", "--fail", "-m", "1200", "-A", "IstanbulBirGun/1.0 (acik veri gorsellestirme)",
                            "--data-urlencode", f"data={sorgu}", "-o", hedef, SUNUCU[deneme % len(SUNUCU)]])
        if r.returncode == 0 and os.path.getsize(hedef) > 1000: print(f"parça {i}: {os.path.getsize(hedef)/1e6:.1f} MB", flush=True); break
        print(f"parça {i} deneme {deneme+1} olmadı ({SUNUCU[deneme % len(SUNUCU)]}), bekleniyor", flush=True)
        if os.path.exists(hedef) and os.path.getsize(hedef) <= 1000: os.remove(hedef)
        time.sleep(30)
    time.sleep(20)
print("bitti")
