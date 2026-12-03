"""İstanbul'un bir günü: kareleri çizer, ffmpeg ile videoya yazar (yalnız CPU, ~50 dk).
  python araclar/ciz.py                  # cikti/istanbul-bir-gun.mp4 (1920x1080, 30 kare/sn, 60 sn)
  python araclar/ciz.py --kare 330 1130  # yalnız bu karelerin PNG'si (deneme)
Girdi: veri/kareler.npz, veri/ozet.json (hazirla.py), veri/zemin.png (harita_cek.mjs), veri/harita.json.
Yazı tipi: YAZI_TIPI ortam değişkeni; verilmezse Windows'taki Bahnschrift, yoksa DejaVu Sans.
"""
import argparse, json, math, os, subprocess, sys, time
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.stdout.reconfigure(encoding="utf-8")
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, "araclar")); import harita
ap = argparse.ArgumentParser(); ap.add_argument("--kare", type=int, nargs="*"); a = ap.parse_args()
W, H = 1920, 1080
HR = harita.oku(); OL = HR["olcek"]
oz = json.load(open(os.path.join(KOK, "veri", "ozet.json"), encoding="utf-8"))
d = np.load(os.path.join(KOK, "veri", "kareler.npz")); K, X, Y, T, S = d["k"], d["x"], d["y"], d["tur"], d["sefer"]
KARE = oz["kare"]; sinir = np.searchsorted(K, np.arange(KARE + 1)); SAYI = np.array(oz["sayi"])
Image.MAX_IMAGE_PIXELS = None
ZEMIN = cv2.cvtColor(cv2.imread(os.path.join(KOK, "veri", "zemin.png")), cv2.COLOR_BGR2RGB)
ZEMIN = np.clip(ZEMIN.astype(np.float32) * 1.0 / 255, 0, 1)               # zemin araç ışıklarıyla yarışmasın
ZEMIN_K = cv2.resize(ZEMIN, (W, H), interpolation=cv2.INTER_AREA)

# ---------- kamera: (kare, merkez boylam, enlem, yakınlık) ----------
def nokta(lon, lat): x, y = harita.piksel(np.array([lon]), np.array([lat]), HR); return float(x[0]), float(y[0])
GENIS = (960.0, 540.0, 1.0)
DURAK = [  # kare 0 = 04:00, kare başına 48 sn
    (0, *GENIS), (160, *GENIS),                                    # 04:00–06:08 şehir uyanıyor
    (330, *nokta(29.005, 41.028), 3.6),                            # 08:24 Boğaz girişi: Eminönü, Karaköy, Üsküdar
    (520, *nokta(29.012, 41.008), 3.6),                            # 10:56 Kadıköy–Haydarpaşa vapurları
    (700, *nokta(28.975, 41.040), 1.9),                            # 13:20 orta mesafe: iki yaka
    (1000, *nokta(28.990, 41.050), 1.9),                           # 17:20
    (1130, *nokta(29.020, 41.000), 2.6),                           # 19:04 akşam: Kadıköy, Üsküdar, köprüler
    (1330, *GENIS), (1800, *GENIS)]                                # 21:44 sonrası şehir söner
def kamera(k):
    for (k1, x1, y1, s1), (k2, x2, y2, s2) in zip(DURAK[:-1], DURAK[1:]):
        if k1 <= k <= k2:
            u = (k - k1) / max(k2 - k1, 1); u = 0.5 - 0.5 * math.cos(math.pi * u)   # yumuşak geçiş
            ls = math.log(s1) + (math.log(s2) - math.log(s1)) * u                 # yakınlık logaritmik değişir
            return x1 + (x2 - x1) * u, y1 + (y2 - y1) * u, math.exp(ls)
    return DURAK[-1][1:]

def zemin(cx, cy, s):
    if abs(s - 1) < 1e-3 and abs(cx - 960) < 1e-3 and abs(cy - 540) < 1e-3: return ZEMIN_K
    gw, gh = W / s * OL, H / s * OL
    x0, y0 = (cx - W / 2 / s) * OL, (cy - H / 2 / s) * OL
    M = np.array([[W / gw, 0, -x0 * W / gw], [0, H / gh, -y0 * H / gh]], np.float32)
    kaynak = ZEMIN if s > 1.6 else ZEMIN_K
    if kaynak is ZEMIN_K: M = np.array([[s, 0, -(cx - W / 2 / s) * s], [0, s, -(cy - H / 2 / s) * s]], np.float32)
    return cv2.warpAffine(kaynak, M, (W, H), flags=cv2.INTER_AREA if s > 1.6 else cv2.INTER_LINEAR, borderValue=(0.01, 0.015, 0.03))

# ---------- araçlar ----------
RENK = np.array([[1.00, 0.56, 0.18], [0.95, 0.78, 0.36], [0.70, 0.86, 1.00], [0.30, 1.00, 0.85]], np.float32)
GUC = np.array([0.55, 0.35, 1.5, 2.0], np.float32)
IZ = 0.62
onceki = None
def isle(iz, k, cam):
    global onceki
    s_, e_ = sinir[k], sinir[k + 1]
    x, y, t, sf = X[s_:e_], Y[s_:e_], T[s_:e_], S[s_:e_]
    cx, cy, s = cam
    sx, sy = (x - cx) * s + W / 2, (y - cy) * s + H / 2
    # önceki karedeki yeri (aynı sefer) -> ışık izi
    px, py = sx.copy(), sy.copy()
    if onceki is not None:
        ps, ox, oy = onceki
        j = np.searchsorted(ps, sf); j = np.clip(j, 0, len(ps) - 1); var = ps[j] == sf
        px[var] = (ox[j[var]] - cx) * s + W / 2; py[var] = (oy[j[var]] - cy) * s + H / 2
    onceki = (sf, x, y)
    iz *= IZ
    n = int(np.clip(4 * s, 3, 16))
    for q in range(n):
        u = q / (n - 1)
        qx, qy = px + (sx - px) * u, py + (sy - py) * u
        m = (qx >= 0) & (qx < W - 1) & (qy >= 0) & (qy < H - 1)
        agirlik = (0.35 + 0.65 * u) / n * 2.2
        for tr in range(4):
            mm = m & (t == tr)
            if mm.any(): np.add.at(iz, (qy[mm].astype(np.int32), qx[mm].astype(np.int32)), RENK[tr] * GUC[tr] * agirlik * min(s, 2.5) ** 0.5)
    return iz

def birlestir(iz, zm, s):
    hale = cv2.GaussianBlur(iz, (0, 0), 1.2 + 0.6 * s); genis = cv2.GaussianBlur(iz, (0, 0), 6 + 3 * s)
    isik = iz * 1.0 + hale * 1.5 + genis * 1.2
    out = zm + (1 - zm) * (1 - np.exp(-isik * 1.5))
    return Image.fromarray((np.clip(out, 0, 1) ** (1 / 1.1) * 255).astype(np.uint8))

# ---------- bilgi şeridi ----------
def yazi_tipi():
    for y in [os.environ.get("YAZI_TIPI"), "C:/Windows/Fonts/bahnschrift.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"]:
        if y and (os.path.exists(y) or not os.path.isabs(y)):
            try: ImageFont.truetype(y, 10); return y
            except OSError: continue
    raise SystemExit("Yazı tipi bulunamadı: YAZI_TIPI ortam değişkeniyle bir .ttf yolu verin")
YAZI = yazi_tipi()
def font(boy, agirlik=400):
    f = ImageFont.truetype(YAZI, boy)
    try: f.set_variation_by_axes([agirlik, 100])
    except Exception: pass
    return f
F_SAAT, F_ETIKET, F_SAYI, F_KUCUK, F_BASLIK = font(128, 300), font(21, 400), font(38, 600), font(16, 350), font(30, 600)
ADLAR = ["otobüs", "minibüs ve dolmuş", "raylı sistem", "vapur"]
RGB8 = (np.clip(RENK, 0, 1) * 255).astype(int)
bicim = lambda n: f"{n:,}".replace(",", ".")
toplam = SAYI.sum(1)
YER = {330: "Boğaz girişi · Eminönü, Karaköy, Üsküdar", 520: "Kadıköy ve Haydarpaşa", 700: "İki yaka", 1130: "Akşam · Kadıköy, Üsküdar, köprüler"}
def yer_adi(k):
    ad = ""
    for kk, v in sorted(YER.items()):
        if k >= kk - 20: ad = v
    return ad if kamera(k)[2] > 1.5 else ""
MINI = Image.fromarray((np.clip(ZEMIN_K * 1.6, 0, 1) * 255).astype(np.uint8)).resize((288, 162), Image.LANCZOS)
def bilgi(img, k, cam):
    # alt şerit için koyu perde
    perde = Image.new("L", (W, H), 0); dp = ImageDraw.Draw(perde)
    for i in range(260): dp.line([(0, H - i), (W, H - i)], fill=int(205 * (1 - i / 260) ** 1.6))
    for i in range(170): dp.line([(0, i), (W, i)], fill=int(150 * (1 - i / 170) ** 1.6))
    img.paste(Image.new("RGB", (W, H), (2, 4, 8)), (0, 0), perde)
    dr = ImageDraw.Draw(img)
    sn = oz["gun_bas"] + k * oz["adim_sn"]
    dr.text((64, 52), "İSTANBUL", font=F_BASLIK, fill=(236, 238, 242))
    dr.text((64, 90), "Toplu taşımanın bir günü · hafta içi tarife", font=F_ETIKET, fill=(150, 156, 168))
    ya = yer_adi(k)
    if ya: dr.text((64, 122), ya, font=F_ETIKET, fill=(255, 178, 80))
    dr.text((58, 1018), f"{int(sn // 3600) % 24:02d}:{int(sn % 3600 // 60):02d}", font=F_SAAT, fill=(236, 238, 242), anchor="ls")
    x = 400
    for i, ad in enumerate(ADLAR):
        y = 864 + i * 44
        dr.ellipse([x, y + 9, x + 12, y + 21], fill=tuple(RGB8[i]))
        dr.text((x + 24, y + 26), bicim(int(SAYI[k, i])), font=F_SAYI, fill=(236, 238, 242), anchor="ls")
        dr.text((x + 146, y + 24), ad, font=F_ETIKET, fill=(160, 165, 176), anchor="ls")
    EX, EY, EW, EH = 780, 942, 1076, 84
    tepe = toplam.max()
    pts = [(EX + i / (KARE - 1) * EW, EY + EH - toplam[i] / tepe * EH) for i in range(0, KARE, 4)]
    dr.line(pts, fill=(70, 74, 84), width=2)
    gec = [p for p in pts if p[0] <= EX + k / (KARE - 1) * EW]
    if len(gec) > 1: dr.line(gec, fill=(236, 238, 242), width=3)
    cx_, cy_ = EX + k / (KARE - 1) * EW, EY + EH - toplam[k] / tepe * EH
    dr.ellipse([cx_ - 6, cy_ - 6, cx_ + 6, cy_ + 6], fill=(255, 170, 60))
    for s_ in range(4, 29, 4):
        xx = EX + (s_ - 4) / 24 * EW
        dr.text((xx, EY + EH + 14), f"{s_ % 24:02d}", font=F_KUCUK, fill=(120, 124, 134), anchor="mt")
    dr.text((EX, EY - 16), f"Yoldaki araç  ·  şu an {bicim(int(toplam[k]))}", font=F_ETIKET, fill=(160, 165, 176), anchor="ls")
    # küçük harita: kameranın baktığı yer
    cx, cy, s = cam
    mx, my = W - 64 - 288, 52
    img.paste(MINI, (mx, my))
    dr.rectangle([mx, my, mx + 287, my + 161], outline=(60, 66, 78), width=1)
    if s > 1.05:
        r = 288 / W
        dr.rectangle([mx + (cx - W / 2 / s) * r, my + (cy - H / 2 / s) * r, mx + (cx + W / 2 / s) * r, my + (cy + H / 2 / s) * r], outline=(255, 178, 80), width=2)
    dr.text((W - 64, 230), "Veri: İBB Açık Veri Portalı (İETT GTFS Mart 2026; raylı, deniz, minibüs GTFS 2023–24)", font=F_KUCUK, fill=(120, 124, 134), anchor="ra")
    dr.text((W - 64, 252), "Harita ve yollar: © OpenStreetMap katkıcıları, OpenFreeMap", font=F_KUCUK, fill=(120, 124, 134), anchor="ra")

t0 = time.time()
iz = np.zeros((H, W, 3), np.float32)
os.makedirs(os.path.join(KOK, "cikti"), exist_ok=True)
if a.kare:
    hedef = sorted(a.kare)
    for k in range(0, hedef[-1] + 1):
        cam = kamera(k); iz = isle(iz, k, cam)
        if k in hedef:
            img = birlestir(iz, zemin(*cam), cam[2]); bilgi(img, k, cam); img.save(os.path.join(KOK, "cikti", f"kare_{k:04d}.png")); print("kare", k, f"{time.time()-t0:.0f} sn", flush=True)
    sys.exit()
yol = os.path.join(KOK, "cikti", "istanbul-bir-gun.mp4")
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                       "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", yol], stdin=subprocess.PIPE)
for k in range(KARE):
    cam = kamera(k); iz = isle(iz, k, cam)
    img = birlestir(iz, zemin(*cam), cam[2]); bilgi(img, k, cam); ff.stdin.write(img.tobytes())
    if k % 100 == 0: print(f"{k}/{KARE} {time.time()-t0:.0f} sn", flush=True)
ff.stdin.close(); ff.wait(); print("yazıldı:", yol, f"{os.path.getsize(yol)/1e6:.1f} MB, {time.time()-t0:.0f} sn")
