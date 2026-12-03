"""Durak çiftleri arasında gerçek yol üzerinden en kısa güzergâh (yalnız CPU).
Girdi: veri/ham/osm/yol_*.json (OpenStreetMap, Overpass 'out body geom'), durak çiftleri listesi.
Çıktı: her çift için (lon, lat) çizgisi; yol bulunamazsa ya da yol çok dolanıyorsa düz çizgi."""
import glob, json, math, os, sys, time
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAT0 = 41.0
KX, KY = 111320 * math.cos(math.radians(LAT0)), 110540   # derece -> metre (İstanbul için yeterli)

def ag_kur():
    """OSM yollarından yönlü çizge: düğüm koordinatları (lon, lat) ve kenar uzunlukları (m)"""
    no, kx, ky, a, b, w = {}, [], [], [], [], []
    def dugum(nid, lon, lat):
        i = no.get(nid)
        if i is None: i = no[nid] = len(kx); kx.append(lon); ky.append(lat)
        return i
    for yol in sorted(glob.glob(os.path.join(KOK, "veri", "ham", "osm", "yol_*.json"))):
        for e in json.load(open(yol, encoding="utf-8"))["elements"]:
            if e.get("type") != "way" or "geometry" not in e: continue
            t = e.get("tags", {})
            ow = t.get("oneway", ""); tek = ow in ("yes", "1", "true") or t.get("junction") in ("roundabout", "circular") or t.get("highway") in ("motorway",)
            ters = ow == "-1"
            if ow == "no": tek = False
            ids = [dugum(n, g["lon"], g["lat"]) for n, g in zip(e["nodes"], e["geometry"]) if g]
            for u, v in zip(ids[:-1], ids[1:]):
                if ters: u, v = v, u
                a.append(u); b.append(v)
                if not tek and not ters: a.append(v); b.append(u)
    kx, ky = np.array(kx), np.array(ky)
    a, b = np.array(a), np.array(b)
    w = np.hypot((kx[a] - kx[b]) * KX, (ky[a] - ky[b]) * KY) + 0.01
    n = len(kx)
    G = csr_matrix((w, (a, b)), shape=(n, n))
    return G, kx, ky

def guzergahlar(ciftler, G, kx, ky, kenar_m=150):
    """ciftler: [(lon1, lat1, lon2, lat2)] -> her biri için (lon dizisi, lat dizisi) ya da None (düz çizgi)"""
    agac = cKDTree(np.c_[kx * KX, ky * KY])
    c = np.asarray(ciftler, float)
    d1, i1 = agac.query(np.c_[c[:, 0] * KX, c[:, 1] * KY]); d2, i2 = agac.query(np.c_[c[:, 2] * KX, c[:, 3] * KY])
    duz = np.hypot((c[:, 2] - c[:, 0]) * KX, (c[:, 3] - c[:, 1]) * KY)
    sonuc = [None] * len(c)
    gecerli = (d1 < kenar_m) & (d2 < kenar_m)
    kaynaklar = {}
    for k in np.where(gecerli)[0]: kaynaklar.setdefault(i1[k], []).append(k)
    t0 = time.time(); dolambac = 0
    for s, (kaynak, liste) in enumerate(kaynaklar.items()):
        sinir = float(max(duz[liste].max() * 3 + 1500, 3000))
        uz, onc = dijkstra(G, indices=kaynak, limit=sinir, return_predecessors=True)
        for k in liste:
            hedef = i2[k]
            if not np.isfinite(uz[hedef]) or uz[hedef] > 2.5 * duz[k] + 1200: dolambac += 1; continue
            yol = [hedef]
            while yol[-1] != kaynak: yol.append(onc[yol[-1]])
            yol = yol[::-1]
            sonuc[k] = (np.r_[c[k, 0], kx[yol], c[k, 2]], np.r_[c[k, 1], ky[yol], c[k, 3]])
        if s % 2000 == 0: print(f"  {s}/{len(kaynaklar)} kaynak durak, {time.time()-t0:.0f} sn", flush=True)
    print(f"yol bulundu: {sum(r is not None for r in sonuc)}/{len(c)} çift; düz çizgi: yola uzak {int((~gecerli).sum())}, dolambaçlı/yok {dolambac}")
    return sonuc

if __name__ == "__main__":
    t0 = time.time(); G, kx, ky = ag_kur()
    print(f"çizge: {G.shape[0]} düğüm, {G.nnz} kenar, {time.time()-t0:.0f} sn")
    # deneme: Kadıköy iskele -> Söğütlüçeşme, Üsküdar -> Altunizade
    print(guzergahlar([(29.0236, 40.9925, 29.0377, 40.9918), (29.0153, 41.0256, 29.0441, 41.0216)], G, kx, ky))
