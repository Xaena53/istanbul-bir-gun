"""Ortak harita çerçevesi: Web Mercator (MapLibre ile aynı, 512 px karo). Taban: 1920x1080 kare, yakınlık 1."""
import json, math, os
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YOL = os.path.join(KOK, "veri", "harita.json")
W, H = 1920, 1080
OLCEK = 4            # harita zemini 4 kat ayrıntılı çekilir (7680x4320): en yakın kamerada 1:1
def merc(lon, lat, z):
    import numpy as np
    n = 512 * 2 ** z
    x = (np.asarray(lon) + 180) / 360 * n
    s = np.sin(np.radians(np.asarray(lat)))
    y = (0.5 - np.log((1 + s) / (1 - s)) / (4 * np.pi)) * n
    return x, y
def kur(lon, lat):
    """durakların %1-%99 aralığını x 70..1850, y 150..830 kutusuna oturtan merkez ve yakınlık"""
    import numpy as np
    x0, y0 = merc(lon, lat, 0)
    x1, x2 = np.percentile(x0, [1, 99]); y1, y2 = np.percentile(y0, [1, 99])
    z = math.log2(min(1780 / (x2 - x1), 680 / (y2 - y1)))
    cx, cy = (x1 + x2) / 2 * 2 ** z, (y1 + y2) / 2 * 2 ** z
    # kare merkezi (960, 490) bu noktaya denk gelsin -> karenin geometrik merkezinin enlem/boylamı
    mx, my = cx + (W / 2 - 960), cy + (H / 2 - 490)
    n = 512 * 2 ** z
    lon_m = mx / n * 360 - 180
    lat_m = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * my / n))))
    h = {"z": z, "lon": lon_m, "lat": lat_m, "W": W, "H": H, "olcek": OLCEK}
    json.dump(h, open(YOL, "w")); return h
def oku(): return json.load(open(YOL))
def piksel(lon, lat, h=None):
    """taban kare pikseli (yakınlık 1)"""
    h = h or oku()
    x, y = merc(lon, lat, h["z"]); cx, cy = merc(h["lon"], h["lat"], h["z"])
    return x - cx + h["W"] / 2, y - cy + h["H"] / 2
if __name__ == "__main__":
    import pandas as pd
    a = pd.read_csv(os.path.join(KOK, "veri", "ham", "iett", "stops.txt"), sep=";", encoding="utf-8-sig", dtype=str)
    def koord(s):  # "409.940.749.875.411" -> 40.9940749875411 (hazirla.py ile aynı kural)
        s = s.astype(str).str.strip().str.replace(",", ".")
        bozuk = s.str.count(r"[.]") > 1
        r = s[bozuk].str.replace(".", "", regex=False); s[bozuk] = r.str[:2] + "." + r.str[2:]
        return pd.to_numeric(s, errors="coerce")
    lat = koord(a.stop_lat); lon = koord(a.stop_lon)
    m = lat.between(40.7, 41.7) & lon.between(27.9, 29.95)
    print(kur(lon[m].values, lat[m].values))
