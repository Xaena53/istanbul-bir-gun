"""İBB GTFS tarifelerinden hafta içi bir günün bütün seferlerini çıkarır ve her karede araçların yerini hesaplar.
  python araclar/hazirla.py
Girdi: veri/ham/iett (İETT otobüs, Mart 2026), veri/ham/rayli (metro, tramvay, Marmaray, vapur, minibüs; 2023-2024)
Gerekir: veri/harita.json (harita.py), veri/ham/osm/yol_*.json (yol_indir.py, osm_oku.py)
Çıktı: veri/kareler.npz (kare, x, y, tür, sefer), veri/ag.npz (güzergâh çizgileri), veri/ozet.json (yoldaki araç sayıları)
"""
import json, os, sys, time
import numpy as np, pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAM = os.path.join(KOK, "veri", "ham")
GUN_BAS = 4 * 3600            # gün 04:00'te başlar, ertesi 04:00'te biter
KARE = 1800                   # 60 sn x 30 kare
ADIM = 24 * 3600 / KARE       # bir karede geçen gerçek süre: 48 sn
GENIS, YUKSEK = 1920, 1080
TURLER = ["otobus", "minibus", "rayli", "deniz"]
t0 = time.time()

def saniye(s):
    s = s.astype(str).str.strip()
    p = s.str.split(":", expand=True).astype(float)
    return p[0] * 3600 + p[1] * 60 + p[2]

def duzelt(s):  # İETT dosyalarındaki çift kodlanmış UTF-8 (Ã–) -> Ö
    try: return s.encode("cp1252").decode("utf-8")
    except Exception: return s

# ---------- İETT otobüs (hafta içi: service_id 0) ----------
it_trips = pd.read_csv(f"{HAM}/iett/trips.txt", sep=";", encoding="utf-8-sig", dtype=str)
takvim = pd.read_csv(f"{HAM}/iett/calendar.txt", sep=";", dtype=str)
hafta_ici = set(takvim[(takvim.wednesday == "1")].service_id)
it_trips = it_trips[it_trips.service_id.isin(hafta_ici)]
it_stops = pd.read_csv(f"{HAM}/iett/stops.txt", sep=";", encoding="utf-8-sig", dtype=str, usecols=["stop_id", "stop_lat", "stop_lon"])
it_st = pd.read_csv(f"{HAM}/iett/stop_times.txt", dtype=str, usecols=["trip_id", "stop_id", "stop_sequence", "arrival_time"])
it_st = it_st[it_st.trip_id.isin(set(it_trips.trip_id))]
it_st = it_st.merge(it_stops, on="stop_id")
it_st["t"] = saniye(it_st.arrival_time)
it_st["seq"] = it_st.stop_sequence.astype(int)
it_st["tur"] = "otobus"
print(f"İETT: {it_trips.trip_id.nunique()} hafta içi sefer, {len(it_st)} durak geçişi ({time.time()-t0:.0f} sn)", flush=True)

# ---------- raylı + deniz + minibüs (2024-03-13 Çarşamba geçerli servisler) ----------
r_tak = pd.read_csv(f"{HAM}/rayli/calendar.txt", dtype=str, encoding="cp1254")
GUN = "20240313"
r_gecerli = set(r_tak[(r_tak.wednesday == "1") & (r_tak.start_date <= GUN) & (r_tak.end_date >= GUN)].service_id)
r_routes = pd.read_csv(f"{HAM}/rayli/routes.txt", dtype=str, encoding="cp1254")
r_trips = pd.read_csv(f"{HAM}/rayli/trips.txt", dtype=str, encoding="cp1254")
r_trips = r_trips[r_trips.service_id.isin(r_gecerli)].merge(r_routes[["route_id", "route_type", "agency_id", "route_short_name"]], on="route_id")
def r_tur(rt):  # GTFS türleri: 0 tramvay, 1 metro, 2 tren, 6 teleferik, 7 füniküler, 4 vapur, 3/9/10 minibüs ve dolmuş
    rt = int(rt)
    return "deniz" if rt == 4 else "minibus" if rt in (3, 9, 10) else "rayli"
r_trips["tur"] = r_trips.route_type.map(r_tur)
r_stops = pd.read_csv(f"{HAM}/rayli/stops.txt", dtype=str, encoding="cp1254", usecols=["stop_id", "stop_lat", "stop_lon"])
r_st = pd.read_csv(f"{HAM}/rayli/stop_times.txt", dtype=str, encoding="cp1254", usecols=["trip_id", "stop_id", "stop_sequence", "arrival_time"])
r_st = r_st[r_st.trip_id.isin(set(r_trips.trip_id))].merge(r_stops, on="stop_id").merge(r_trips[["trip_id", "tur", "shape_id"]], on="trip_id")
r_st["t"] = saniye(r_st.arrival_time)
r_st["seq"] = r_st.stop_sequence.astype(int)
# sıklık tabanlı seferler: her pencerede headway aralıkla çoğalt
frek = pd.read_csv(f"{HAM}/rayli/frequencies.txt", dtype=str, encoding="cp1254")
frek = frek[frek.trip_id.isin(set(r_st.trip_id))]
ek = []
if len(frek):
    sablon = {k: g.sort_values("seq") for k, g in r_st[r_st.trip_id.isin(set(frek.trip_id))].groupby("trip_id")}
    for _, f in frek.iterrows():
        g = sablon.get(f.trip_id)
        if g is None: continue
        bas, son, ara = saniye(pd.Series([f.start_time]))[0], saniye(pd.Series([f.end_time]))[0], int(f.headway_secs)
        goreli = g.t.values - g.t.values[0]
        for k, s in enumerate(np.arange(bas, son, ara)):
            e = g.copy(); e["t"] = s + goreli; e["trip_id"] = f"{f.trip_id}#{int(s)}"; ek.append(e)
    r_st = pd.concat([r_st[~r_st.trip_id.isin(set(frek.trip_id))]] + ek, ignore_index=True)
print(f"raylı/deniz/minibüs: {r_st.trip_id.nunique()} sefer (sıklıktan {len(ek)} çoğaltma) ({time.time()-t0:.0f} sn)", flush=True)
for t, n in r_st.groupby("tur").trip_id.nunique().items(): print(f"  {t}: {n} sefer")

# ---------- birleştir, izdüşüm ----------
it_st["shape_id"] = ""
st = pd.concat([it_st[["trip_id", "seq", "t", "stop_lat", "stop_lon", "tur", "shape_id"]], r_st[["trip_id", "seq", "t", "stop_lat", "stop_lon", "tur", "shape_id"]]], ignore_index=True)
st["shape_id"] = st.shape_id.fillna("").astype(str)
def koord(s):  # bazı duraklarda ondalık ayracı binlik gibi yazılmış: "409.940.749.875.411" -> 40.9940749875411
    s = s.astype(str).str.strip().str.replace(",", ".")
    bozuk = s.str.count(r"\.") > 1
    rakam = s[bozuk].str.replace(".", "", regex=False)
    s[bozuk] = rakam.str[:2] + "." + rakam.str[2:]
    return pd.to_numeric(s, errors="coerce")
st["lat"] = koord(st.stop_lat); st["lon"] = koord(st.stop_lon)
st = st.dropna(subset=["lat", "lon"]).sort_values(["trip_id", "seq"]).reset_index(drop=True)

# ---------- ara durak saatleri ----------
# İETT tarifesinde yalnız ilk durağın saati var (timepoint=1), ara duraklar boş. Ara saatler güzergâh boyunca
# mesafeyle doldurulur: iki saatli durak arasında mesafeye oranla; yalnız ilk saat biliniyorsa ortalama hızla.
HIZ = {"otobus": 18, "minibus": 20, "rayli": 35, "deniz": 25}   # km/sa (yalnız saati olmayan duraklarda kullanılır)
la, lo = np.radians(st.lat.values), np.radians(st.lon.values)
ayni = np.r_[False, st.trip_id.values[1:] == st.trip_id.values[:-1]]
adim_km = np.r_[0, 6371 * np.sqrt(((lo[1:] - lo[:-1]) * np.cos((la[1:] + la[:-1]) / 2)) ** 2 + (la[1:] - la[:-1]) ** 2)]
adim_km[~ayni] = 0
st["km"] = adim_km
st["d"] = st.groupby("trip_id").km.cumsum()
bilinen = st.t.notna()
saatli = st[bilinen].groupby("trip_id").size()
tek = set(saatli[saatli == 1].index)               # yalnız bir saatli durak: hızla doldur
m = st.trip_id.isin(tek)
ilk_t = st[m & bilinen].set_index("trip_id")[["t", "d"]]
ref = st.loc[m, "trip_id"].map(ilk_t.t), st.loc[m, "trip_id"].map(ilk_t.d)
st.loc[m, "t"] = ref[0] + (st.loc[m, "d"] - ref[1]) / st.loc[m, "tur"].map(HIZ) * 3600
# iki saatli durak arasında: önceki ve sonraki saatli durağın (t, d) değerleriyle doğrusal (döngüsüz)
on = st[["t", "d"]].where(st.t.notna()).groupby(st.trip_id).ffill()
arka = st[["t", "d"]].where(st.t.notna()).groupby(st.trip_id).bfill()
bos = st.t.isna() & on.t.notna() & arka.t.notna()
oran = ((st.d - on.d) / (arka.d - on.d).where(arka.d > on.d)).fillna(0)
st.loc[bos, "t"] = (on.t + oran * (arka.t - on.t))[bos]
print(f"ara durak saati dolduruldu: {int((~bilinen).sum())} durak ({len(tek)} seferde yalnız ilk saat vardı, ortalama hızla)")
st = st.dropna(subset=["t"])

# hatalı durak sırası / koordinatı: ardışık iki durak arası 12 km'den uzunsa (köprü ve otoyol hatları kalsın) o sefer atılır (vapur hariç)
ardisik = st.trip_id.values[1:] == st.trip_id.values[:-1]
kotu = ardisik & (st.km.values[1:] > 12) & (st.tur.values[1:] != "deniz")
kotu_sefer = set(st.trip_id.values[1:][kotu])
print(f"hatalı sıçramalı sefer atıldı: {len(kotu_sefer)} ({', '.join(f'{t} {n}' for t, n in st[st.trip_id.isin(kotu_sefer)].groupby('tur').trip_id.nunique().items())})")
st = st[~st.trip_id.isin(kotu_sefer)]
# ---------- izdüşüm: Web Mercator, harita zemini ile aynı (araclar/harita.py) ----------
sys.path.insert(0, os.path.join(KOK, "araclar"))
import harita, yollar
H = harita.oku()
st = st.reset_index(drop=True)
st["x"], st["y"] = harita.piksel(st.lon.values, st.lat.values, H)

# ---------- durak çiftlerinin güzergâhı ----------
# otobüs ve minibüs: OSM yol ağında en kısa yol; raylı ve vapur: GTFS şekil çizgisinin iki durak arasındaki parçası
ilk_mi = np.r_[True, st.trip_id.values[1:] != st.trip_id.values[:-1]]
son_mi = np.r_[ilk_mi[1:], True]
yuv = lambda v: np.round(v, 5)
st["anahtar"] = (st.tur.astype(str) + "|" + st.shape_id + "|" + yuv(st.lon).astype(str) + "," + yuv(st.lat).astype(str))
sonraki = st.anahtar.shift(-1)
st["cift"] = np.where(son_mi, "", st.anahtar + ">" + sonraki.fillna(""))
ciftler = pd.Series(st.cift[st.cift != ""].unique())
cift_no = {c: i for i, c in enumerate(ciftler)}
st["cift_no"] = st.cift.map(cift_no).fillna(-1).astype(np.int64)
print(f"benzersiz durak çifti: {len(ciftler)}", flush=True)
def coz(c):
    a, b = c.split(">"); tur, sekil, ab = a.split("|"); bb = b.split("|")[2]
    (x1, y1), (x2, y2) = map(float, ab.split(",")), map(float, bb.split(","))
    return tur, sekil, x1, y1, x2, y2
CZ = [coz(c) for c in ciftler]
cizgi = [None] * len(CZ)
# yol ağı
yol_k = [i for i, c in enumerate(CZ) if c[0] in ("otobus", "minibus")]
G, nx_, ny_ = yollar.ag_kur()
print(f"yol çizgesi: {G.shape[0]} düğüm ({time.time()-t0:.0f} sn)", flush=True)
for i, r in zip(yol_k, yollar.guzergahlar([CZ[i][2:] for i in yol_k], G, nx_, ny_)): cizgi[i] = r
del G
# şekiller
sek = pd.read_csv(f"{HAM}/rayli/shapes.txt", dtype=str, encoding="cp1254")
sek["s"] = sek.shape_pt_sequence.astype(int); sek = sek.sort_values(["shape_id", "s"])
SEKIL = {k: (g.shape_pt_lon.astype(float).values, g.shape_pt_lat.astype(float).values) for k, g in sek.groupby("shape_id")}
sekil_bulundu = 0
for i, (tur, sekil, x1, y1, x2, y2) in enumerate(CZ):
    if tur in ("otobus", "minibus") or sekil not in SEKIL: continue
    lo, la = SEKIL[sekil]
    d1 = (lo - x1) ** 2 + (la - y1) ** 2; d2 = (lo - x2) ** 2 + (la - y2) ** 2
    j1, j2 = int(np.argmin(d1)), int(np.argmin(d2))
    if j2 > j1 and d1[j1] < 4e-6 and d2[j2] < 4e-6:   # ~200 m içinde
        cizgi[i] = (np.r_[x1, lo[j1:j2 + 1], x2], np.r_[y1, la[j1:j2 + 1], y2]); sekil_bulundu += 1
print(f"raylı/vapur şekilden: {sekil_bulundu}/{sum(c[0] in ('rayli', 'deniz') for c in CZ)} çift", flush=True)
# piksele çevir, birikimli uzunluk
CX, CY, CL, BAS = [], [], [], [0]
for i, (tur, sekil, x1, y1, x2, y2) in enumerate(CZ):
    lo, la = cizgi[i] if cizgi[i] is not None else (np.array([x1, x2]), np.array([y1, y2]))
    px, py = harita.piksel(lo, la, H)
    L = np.r_[0, np.cumsum(np.hypot(np.diff(px), np.diff(py)))]
    CX.append(px.astype(np.float32)); CY.append(py.astype(np.float32)); CL.append((L / max(L[-1], 1e-6)).astype(np.float32)); BAS.append(BAS[-1] + len(px))
CX, CY, CL, BAS = np.concatenate(CX), np.concatenate(CY), np.concatenate(CL), np.array(BAS)

# ---------- her karede araç konumu (güzergâh boyunca) ----------
kare_t = GUN_BAS + np.arange(KARE) * ADIM
tur_no = {t: i for i, t in enumerate(TURLER)}
K, CN, FR, TS, SN = [], [], [], [], []
for sn, (tid, g) in enumerate(st.groupby("trip_id", sort=False)):
    t = g.t.values
    if len(t) < 2 or t[-1] <= t[0]: continue
    i1, i2 = np.searchsorted(kare_t, t[0]), np.searchsorted(kare_t, t[-1], side="right")
    if i2 <= i1: continue
    tt = kare_t[i1:i2]
    j = np.clip(np.searchsorted(t, tt, side="right") - 1, 0, len(t) - 2)
    dt = t[j + 1] - t[j]
    f = np.where(dt > 0, (tt - t[j]) / np.where(dt > 0, dt, 1), 1.0)
    K.append(np.arange(i1, i2, dtype=np.int16)); CN.append(g.cift_no.values[j]); FR.append(np.clip(f, 0, 1).astype(np.float32))
    TS.append(np.full(i2 - i1, tur_no[g.tur.values[0]], np.int8)); SN.append(np.full(i2 - i1, sn, np.int32))
K, CN, FR, TS, SN = map(np.concatenate, (K, CN, FR, TS, SN))
XS = np.empty(len(K), np.float32); YS = np.empty(len(K), np.float32)
sira = np.argsort(CN, kind="stable"); sinir = np.searchsorted(CN[sira], np.arange(len(CZ) + 1))
for c in range(len(CZ)):
    idx = sira[sinir[c]:sinir[c + 1]]
    if not len(idx): continue
    a_, b_ = BAS[c], BAS[c + 1]
    XS[idx] = np.interp(FR[idx], CL[a_:b_], CX[a_:b_]); YS[idx] = np.interp(FR[idx], CL[a_:b_], CY[a_:b_])
s = np.argsort(K, kind="stable")
os.makedirs(os.path.join(KOK, "veri"), exist_ok=True)
np.savez_compressed(os.path.join(KOK, "veri", "kareler.npz"), k=K[s], x=XS[s], y=YS[s], tur=TS[s], sefer=SN[s])
sayi = np.zeros((KARE, len(TURLER)), np.int32); np.add.at(sayi, (K, TS), 1)
# hat ağı: güzergâh çizgileri (taban katmanı)
cift_tur = np.array([tur_no[c[0]] for c in CZ], np.int8)
np.savez_compressed(os.path.join(KOK, "veri", "ag.npz"), x=CX, y=CY, bas=BAS, tur=cift_tur)
ozet = {"turler": TURLER, "kare": KARE, "adim_sn": ADIM, "gun_bas": GUN_BAS, "sayi": sayi.tolist(),
        "sefer": {t: int(st[st.tur == t].trip_id.nunique()) for t in TURLER},
        "en_yogun": {t: {"arac": int(sayi[:, i].max()), "saat": time.strftime("%H:%M", time.gmtime(kare_t[sayi[:, i].argmax()] % 86400))} for i, t in enumerate(TURLER)}}
json.dump(ozet, open(os.path.join(KOK, "veri", "ozet.json"), "w", encoding="utf-8"), ensure_ascii=False)
print("sefer:", ozet["sefer"]); print("en yoğun an:", ozet["en_yogun"])
print(f"{len(K)} konum, {len(CZ)} güzergâh, {time.time()-t0:.0f} sn")
