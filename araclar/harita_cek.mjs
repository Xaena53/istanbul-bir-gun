// Harita zeminini 4x4 parça (her biri 1920x1080) çekip 7680x4320 tek görüntü yapar: veri/zemin.png, veri/zemin_kucuk.png
//   node araclar/harita_cek.mjs
// Playwright gerekir (npm i). Yerel bir Chromium için CHROMIUM_YOLU, başka bir Playwright kurulumu için PLAYWRIGHT_YOLU verilebilir.
// Karolar OpenFreeMap'ten (tiles.openfreemap.org) çekilir; internet gerekir.
import { createRequire } from "node:module"; import http from "node:http"; import fs from "node:fs"; import path from "node:path";
import { execFileSync } from "node:child_process"; import { fileURLToPath } from "node:url";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_YOLU || "playwright");
const KOK = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..").split(path.sep).join("/"), H = JSON.parse(fs.readFileSync(KOK + "/veri/harita.json"));
const sunucu = http.createServer((q, r) => { const p = path.join(KOK, "site_harita", q.url.split("?")[0] === "/" ? "index.html" : q.url.split("?")[0]);
  fs.readFile(p, (e, d) => { if (e) { r.writeHead(404); r.end(); } else { r.writeHead(200, { "content-type": p.endsWith(".js") ? "text/javascript" : p.endsWith(".css") ? "text/css" : "text/html" }); r.end(d); } }); }).listen(0);
await new Promise((t) => sunucu.on("listening", t));
const b = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_YOLU || undefined, args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
p.on("pageerror", (e) => console.log("HATA", e.message));
await p.goto(`http://127.0.0.1:${sunucu.address().port}/`);
const Z = H.z + Math.log2(H.olcek), n = 512 * 2 ** Z;
const merc = (lon, lat) => [(lon + 180) / 360 * n, (0.5 - Math.log((1 + Math.sin(lat * Math.PI / 180)) / (1 - Math.sin(lat * Math.PI / 180))) / (4 * Math.PI)) * n];
const geri = (x, y) => [x / n * 360 - 180, Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI];
const [cx, cy] = merc(H.lon, H.lat), GW = H.W * H.olcek, GH = H.H * H.olcek;
fs.mkdirSync(KOK + "/veri/zemin_parca", { recursive: true });
await p.evaluate(([m, z]) => kur(m, z), [geri(cx, cy), Z]);
for (let j = 0; j < H.olcek; j++) for (let i = 0; i < H.olcek; i++) {
  const mx = cx - GW / 2 + H.W * (i + 0.5), my = cy - GH / 2 + H.H * (j + 0.5);
  await p.evaluate(([m, z]) => git(m, z), [geri(mx, my), Z]);
  await p.waitForTimeout(300);
  await p.screenshot({ path: `${KOK}/veri/zemin_parca/${j}_${i}.png` });
  console.log("parça", j, i);
}
await b.close(); sunucu.close();
execFileSync("python", ["-c", `
from PIL import Image
K=${H.olcek}; o=Image.new('RGB',(${GW},${GH}))
for j in range(K):
  for i in range(K): o.paste(Image.open(f'${KOK}/veri/zemin_parca/{j}_{i}.png').convert('RGB'),(i*${H.W},j*${H.H}))
o.save('${KOK}/veri/zemin.png'); o.resize((${H.W},${H.H}),Image.LANCZOS).save('${KOK}/veri/zemin_kucuk.png')`]);
console.log("zemin hazır");
