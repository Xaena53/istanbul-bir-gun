"""BBBike İstanbul OSM kesitinden (Istanbul.osm.gz) otobüs yollarını çıkarır: veri/ham/osm/yol_bbbike.json
(Overpass 'out body geom' biçiminde, yollar.py aynı kodla okur). İki geçiş: önce yollar, sonra yalnız gerekli düğümler."""
import gzip, json, os, sys, time
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GZ = os.path.join(KOK, "veri", "ham", "osm", "Istanbul.osm.gz")
YOLLAR = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "motorway_link",
          "trunk_link", "primary_link", "secondary_link", "tertiary_link", "busway", "road"}
t0 = time.time(); yollar = []
for olay, e in ET.iterparse(gzip.open(GZ), events=("end",)):
    if e.tag == "way":
        t = {k.get("k"): k.get("v") for k in e.iter("tag")}
        if t.get("highway") in YOLLAR:
            yollar.append({"type": "way", "id": int(e.get("id")), "nodes": [int(n.get("ref")) for n in e.iter("nd")],
                           "tags": {k: t[k] for k in ("highway", "oneway", "junction") if k in t}})
        e.clear()
    elif e.tag in ("node", "relation"): e.clear()
gerekli = {n for y in yollar for n in y["nodes"]}
print(f"1. geçiş: {len(yollar)} yol, {len(gerekli)} düğüm, {time.time()-t0:.0f} sn", flush=True)
konum = {}
for olay, e in ET.iterparse(gzip.open(GZ), events=("end",)):
    if e.tag == "node":
        i = int(e.get("id"))
        if i in gerekli: konum[i] = (float(e.get("lon")), float(e.get("lat")))
        e.clear()
    elif e.tag == "way": break
for y in yollar: y["geometry"] = [{"lon": konum[n][0], "lat": konum[n][1]} if n in konum else None for n in y["nodes"]]
json.dump({"elements": yollar}, open(os.path.join(KOK, "veri", "ham", "osm", "yol_bbbike.json"), "w"))
print(f"2. geçiş: {len(konum)} düğüm konumu, {time.time()-t0:.0f} sn")
