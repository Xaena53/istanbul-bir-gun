"""Kareleri çizer ve videoyu üretir (yalnız CPU).
  python araclar/ciz.py                 # cikti/istanbul-bir-gun.mp4 (1920x1080, 60 sn)
  python araclar/ciz.py --kare 300 1200 # yalnız bu karelerin PNG'si (deneme)
Görünüm: gece uzun pozlama. Araçlar iz bırakan ışık noktaları; altta saat, yoldaki araç sayıları, günün eğrisi.
"""
import argparse, json, os, subprocess, sys, time
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(); ap.add_argument("--kare", type=int, nargs="*"); a = ap.parse_args()
W, H = 1920, 1080
oz = json.load(open(os.path.join(KOK, "veri", "ozet.json"), encoding="utf-8"))
d = np.load(os.path.join(KOK, "veri", "kareler.npz")); K, X, Y, T = d["k"], d["x"], d["y"], d["tur"]
ag = np.load(os.path.join(KOK, "veri", "ag.npz"))
KARE = oz["kare"]; sinir = np.searchsorted(K, np.arange(KARE + 1))
SAYI = np.array(oz["sayi"])

# renkler (doğrusal ışık, 0-1): otobüs sodyum lambası, minibüs soluk sarı, raylı soğuk beyaz, vapur deniz yeşili
RENK = np.array([[1.00, 0.55, 0.16], [0.85, 0.70, 0.30], [0.62, 0.80, 1.00], [0.20, 0.95, 0.80]], np.float32)
GUC = np.array([0.55, 0.30, 1.6, 2.2], np.float32)     # nokta parlaklığı (az sayıdaki raylı ve vapur öne çıksın)
ZEMIN = np.array([5, 7, 11], np.float32) / 255
IZ = 0.80                                               # iz sönümü (kare başı)

# ---------- taban: hat ağı ----------
taban = np.zeros((H, W, 3), np.float32)
ag_renk = np.array([[0.06, 0.045, 0.03], [0.035, 0.03, 0.02], [0.10, 0.13, 0.17], [0.03, 0.12, 0.11]], np.float32)
for tur in [1, 0, 3, 2]:
    katman = np.zeros((H * 4, W * 4), np.uint8)
    for x1, y1, x2, y2 in ag["seg"][ag["tur"] == tur]:
        cv2.line(katman, (int(x1 * 4), int(y1 * 4)), (int(x2 * 4), int(y2 * 4)), 255, 4 if tur >= 2 else 3, cv2.LINE_AA)
    m = cv2.resize(katman, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    taban += m[..., None] * ag_renk[tur]
taban = cv2.GaussianBlur(taban, (0, 0), 0.6)

# ---------- yazı ----------
YAZI = "C:/Windows/Fonts/bahnschrift.ttf"
def font(boy, agirlik=400, gen=100):
    f = ImageFont.truetype(YAZI, boy)
    try: f.set_variation_by_axes([agirlik, gen])
    except Exception: pass
    return f
F_SAAT, F_ETIKET, F_SAYI, F_KUCUK, F_BASLIK = font(132, 300), font(21, 400), font(40, 600), font(17, 350), font(30, 600)
ADLAR = ["otobüs", "minibüs ve dolmuş", "raylı sistem", "vapur"]
RGB8 = (np.clip(RENK, 0, 1) * 255).astype(int)
def bicim(n): return f"{n:,}".replace(",", ".")

# günün eğrisi (toplam yoldaki araç)
toplam = SAYI.sum(1); EG_X, EG_Y, EG_W, EG_H = 760, 932, 1100, 92
def egri_ciz(dr, k):
    tepe = toplam.max()
    pts = [(EG_X + i / (KARE - 1) * EG_W, EG_Y + EG_H - toplam[i] / tepe * EG_H) for i in range(0, KARE, 4)]
    dr.line(pts, fill=(70, 74, 84), width=2)
    gec = [p for p in pts if p[0] <= EG_X + k / (KARE - 1) * EG_W]
    if len(gec) > 1: dr.line(gec, fill=(236, 238, 242), width=3)
    cx = EG_X + k / (KARE - 1) * EG_W; cy = EG_Y + EG_H - toplam[k] / tepe * EG_H
    dr.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(255, 170, 60))
    for s in range(4, 29, 4):  # saat çentikleri
        x = EG_X + (s - 4) / 24 * EG_W
        dr.line([(x, EG_Y + EG_H + 8), (x, EG_Y + EG_H + 14)], fill=(90, 94, 104), width=1)
        dr.text((x, EG_Y + EG_H + 18), f"{s % 24:02d}", font=F_KUCUK, fill=(110, 114, 124), anchor="mt")

def bilgi(img, k):
    dr = ImageDraw.Draw(img)
    sn = oz["gun_bas"] + k * oz["adim_sn"]
    dr.text((64, 58), "İSTANBUL", font=F_BASLIK, fill=(236, 238, 242))
    dr.text((64, 96), "Toplu taşımanın bir günü · hafta içi tarife", font=F_ETIKET, fill=(140, 145, 156))
    dr.text((58, 1012), f"{int(sn // 3600) % 24:02d}:{int(sn % 3600 // 60):02d}", font=F_SAAT, fill=(236, 238, 242), anchor="ls")
    x = 400
    for i, ad in enumerate(ADLAR):
        y = 852 + i * 46
        dr.ellipse([x, y + 9, x + 12, y + 21], fill=tuple(RGB8[i]))
        dr.text((x + 24, y + 26), bicim(int(SAYI[k, i])), font=F_SAYI, fill=(236, 238, 242), anchor="ls")
        dr.text((x + 150, y + 24), ad, font=F_ETIKET, fill=(150, 155, 166), anchor="ls")
    dr.text((EG_X, EG_Y - 16), f"Yoldaki araç  ·  şu an {bicim(int(toplam[k]))}", font=F_ETIKET, fill=(150, 155, 166), anchor="ls")
    egri_ciz(dr, k)
    dr.text((W - 64, 58), "Veri: İBB Açık Veri Portalı", font=F_KUCUK, fill=(110, 114, 124), anchor="ra")
    dr.text((W - 64, 80), "İETT GTFS (Mart 2026) · raylı, deniz, minibüs GTFS (2023–24)", font=F_KUCUK, fill=(110, 114, 124), anchor="ra")

def isle(iz, k):
    s, e = sinir[k], sinir[k + 1]
    iz *= IZ
    xi = np.clip(X[s:e], 0, W - 1).astype(np.int32); yi = np.clip(Y[s:e], 0, H - 1).astype(np.int32); t = T[s:e]
    for tur in range(4):
        m = t == tur
        np.add.at(iz, (yi[m], xi[m]), RENK[tur] * GUC[tur])
    return iz

def kare_goruntusu(iz):
    hale = cv2.GaussianBlur(iz, (0, 0), 3.0)
    genis = cv2.GaussianBlur(iz, (0, 0), 14.0)
    isik = taban + iz * 0.9 + hale * 1.6 + genis * 1.4
    out = ZEMIN + 1 - np.exp(-isik * 1.4)               # yumuşak doyma (aşırı parlak yerler beyaza akar, patlamaz)
    return Image.fromarray((np.clip(out, 0, 1) ** (1 / 1.15) * 255).astype(np.uint8))

t0 = time.time()
iz = np.zeros((H, W, 3), np.float32)
if a.kare:
    hedef = sorted(a.kare); os.makedirs(os.path.join(KOK, "cikti"), exist_ok=True)
    for k in range(0, hedef[-1] + 1):
        iz = isle(iz, k)
        if k in hedef:
            img = kare_goruntusu(iz); bilgi(img, k); img.save(os.path.join(KOK, "cikti", f"kare_{k:04d}.png")); print("kare", k)
    sys.exit()
os.makedirs(os.path.join(KOK, "cikti"), exist_ok=True)
yol = os.path.join(KOK, "cikti", "istanbul-bir-gun.mp4")
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                       "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", yol], stdin=subprocess.PIPE)
for k in range(KARE):
    iz = isle(iz, k); img = kare_goruntusu(iz); bilgi(img, k)
    ff.stdin.write(img.tobytes())
    if k % 150 == 0: print(f"{k}/{KARE} {time.time()-t0:.0f} sn", flush=True)
ff.stdin.close(); ff.wait(); print("yazıldı:", yol, f"{os.path.getsize(yol)/1e6:.1f} MB, {time.time()-t0:.0f} sn")
