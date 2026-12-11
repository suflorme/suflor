#!/usr/bin/env python3
# Toplantılar sayfası (plan Aşama 3, 11 Aralık; pano/js/10-toplantilar.js + pano/toplantilar.css + aktarici/toplantilar.py ekleri):
#   1) Kaynak: kenar çubuğunda "Toplantılar" (Geçmiş yok), #tps bölümü ve stil yer tutucusu, eski arşiv penceresi (#ard, arsivAc, arDokumAc) kalktı,
#      eski çağrı yerleri git('toplantilar', …) kullanıyor, sayfa tek ad (TOP) açıyor, stil dosyasında sabit renk ve tanımsız belirteç yok,
#      bu aşamada çalışmayan düğme yok (gönderim / "Rapor → proje" uçlarına istek atılmıyor), İngilizce metinler dil.js'te.
#   2) Uçlar (yalıtılmış aktarıcı, boş port, uydurma toplantı: döküm + sentetik ses + üretilmiş PNG): sunulan sayfada stil gömülü; döküm satırında sn ve sure_sn;
#      GET /toplantilar/zarf (hazırlanıyor → kanal başına yarım saniyelik düzey; ses olan yerde dolu, sessiz yerde 0: düzey uydurulmaz), kaynaksız toplantıda yok;
#      karışım (toplanti.m4a) üretilince zarf.json yanında; GET /kanit/…png?kucuk=1 küçük JPEG (önbellekli), parametresiz asıl PNG; listede is_sayisi.
#   Görsel deneme verisi: python3 -B test/toplantilar-sayfa.py --kur <canli klasörü> [--ben "Ad Soyad"] → uydurma tam raporlu toplantıyı o klasöre kurar,
#   rapor taslağını <canli>/ornek-taslak.json'a yazar (POST /toplanti-rapor ile gönderilir). Adlar ve içerik uydurmadır.
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/toplantilar-sayfa.py      (kaldı → çıkış 1; ~10 sn, afconvert ve sips gerekir: macOS)
import array, datetime, json, math, os, random, re, shutil, struct, subprocess, sys, tempfile, time, urllib.error, urllib.request, wave, zlib
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---- uydurma toplantı (test ve görsel deneme aynı kurucuyu kullanır) -----------------------------------------------------------------------------------
ORNEK_ID = "2026-12-08-1000-Depo-ve-sevkiyat-haftalik"
KISILER = ["Can Örnek", "Deniz Yalın", "Ece Kıyı", "Bora Tez"]
KONU = [("Geçen haftanın sayımı", ["Geçen haftaki sayımda üç rafta fark çıktı, ikisini aynı gün kapattık.", "Kalan fark iade kutularından geliyor, etiketleri yeniden basıyoruz.",
                                   "Sayım tutanağını ortak klasöre koydum, bakabilirsiniz.", "Farkın tutarı küçük ama her hafta aynı rafta çıkıyor.", "O rafın yerleşimini değiştirelim, toplama yolu çok dolaşıyor.",
                                   "Tamam, yerleşimi çizip yarın paylaşırım."]),
        ("Sevkiyat gecikmeleri", ["Salı günkü sevkiyat dört saat gecikti, araç rampaya geç yanaştı.", "Taşıyıcıyla konuştum, randevu saatini yarım saat öne alıyoruz.",
                                  "Gecikme oranı bu hafta yüzde altı, hedefimiz yüzde üçtü.", "Tabloda görüyorsunuz, gecikmelerin yarısı tek hatta toplanmış.", "O hattın çıkış saatini değiştirmeyi deneyelim.",
                                  "Müşteriye bilgi mesajını kim gönderiyor?", "Ben gönderiyorum, şablonu bugün güncellerim.", "Rampa planını da ekrana alıyorum, bir bakalım."]),
        ("Yeni raf düzeni", ["Yeni raf düzeninde hızlı dönen ürünler kapıya yakın olacak.", "Çizimde A koridoru ikiye bölünüyor, forklift dönüşü için yer kalıyor mu?",
                             "Kalıyor, ölçüyü iki kez aldım, üç metre yirmi.", "Taşıma bir hafta sonu sürer, cumartesi başlarsak pazartesiye hazır olur.", "Etiketler gelmeden başlamayalım.",
                             "Etiket siparişi çarşamba elimizde.", "O zaman taşıma tarihini cumartesi olarak yazıyorum."]),
        ("Bütçe ve kapanış", ["Bütçe tablosunda paketleme malzemesi kalemi aştı.", "Koli fiyatı değişti, yeni teklif istedim.", "İki teklif daha alalım, sonra karar verelim.",
                              "Gelecek hafta aynı saatte toplanıyoruz.", "Notları bugün gönderirim.", "Teşekkürler, iyi çalışmalar."])]
def _png(yol, en, boy, n):  # sade bir "ekran": koyu başlık, açık zemin, n'ye göre değişen sütunlar (sıkıştırılmış PNG, kitaplıksız)
    r = random.Random(n); zemin = bytes((246, 246, 244)); bas = bytes((38, 40, 46)); renk = [bytes(c) for c in ((63, 108, 176), (48, 140, 110), (176, 86, 96), (120, 96, 170))]
    sut = [(60 + i * (en - 120) // 12, 30 + r.randrange(boy // 2), renk[(i + n) % 4]) for i in range(12)]; satirlar = []
    for y in range(boy):
        if y < boy // 12: satirlar.append(b"\x00" + bas * en); continue
        row = bytearray(zemin * en)
        for x0, h, c in sut:
            if y > boy - 40 - h and y < boy - 40: row[x0 * 3:(x0 + (en - 120) // 16) * 3] = c * ((en - 120) // 16)
        satirlar.append(b"\x00" + bytes(row))
    ham = zlib.compress(b"".join(satirlar), 6)
    def parca(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(yol, "wb").write(b"\x89PNG\r\n\x1a\n" + parca(b"IHDR", struct.pack(">IIBBBBB", en, boy, 8, 2, 0, 0, 0)) + parca(b"IDAT", ham) + parca(b"IEND", b""))
def ornek_kur(canli, ben="Ayşe Deneme", dakika=42, png=(1470, 702), ses=True):
    # → (id, taslak, satırlar[(sn, kim, metin, süre)]) — döküm .md, kanıt PNG + .jsonl, ses arşivi (tam-ben/karsi.wav: konuşulan yerde ton, susulan yerde sessizlik)
    r = random.Random(7); t0 = datetime.datetime(2026, 12, 8, 10, 0, 0); sat = []; sn = 6.0; bolum_bas = []; top = dakika * 60
    for bi, (_, cumle) in enumerate(KONU):
        bolum_bas.append(sn); bit = top * (bi + 1) / len(KONU) - 20; i = 0
        while sn < bit:
            kim = ben if r.random() < .3 else r.choice(KISILER[:3] if bi < 3 else KISILER); m = cumle[i % len(cumle)]; i += 1
            sure = max(2.0, len(m.split()) * .42); sat.append((sn, kim, m, sure)); sn += sure + r.choice([.4, .8, 1.5, 3, 7, 14])
    saat = lambda s, f="%H:%M:%S": (t0 + datetime.timedelta(seconds=s)).strftime(f)
    os.makedirs(canli, exist_ok=True)
    open(os.path.join(canli, ORNEK_ID + ".md"), "w", encoding="utf-8").write("# Canlı transkript — Depo ve sevkiyat haftalık\n\n**Başlangıç: 2026-12-08 10:00 · Kaynak: Google Meet canlı altyazı · Aktarıcı: Suflor.me**\n\n"
        "| Saat | Konuşmacı | Metin | İşaret |\n|---|---|---|---|\n" + "".join(f"| {saat(s)} | {k} | {m} | |\n" for s, k, m, _ in sat))
    ek = [(bolum_bas[1] + 40, "Sevkiyat gecikme tablosu: hat bazında gecikme oranı"), (bolum_bas[1] + 150, "Rampa planı, salı günü"), (bolum_bas[2] + 30, "Yeni raf düzeni çizimi, A koridoru"),
          (bolum_bas[2] + 120, "Taşıma takvimi"), (bolum_bas[3] + 25, "Bütçe tablosu, paketleme kalemi")]
    kd = os.path.join(canli, "kanit", ORNEK_ID); os.makedirs(kd, exist_ok=True); jl = []
    for n, (s, _) in enumerate(ek, 1):
        ad = f"{saat(s, '%H%M%S')}-{n}.png"; _png(os.path.join(kd, ad), png[0], png[1], n)
        jl.append(json.dumps({"at": (t0 + datetime.timedelta(seconds=s)).isoformat(timespec="seconds"), "kanit": f"kanit/{ORNEK_ID}/{ad}", "n": n}))
    open(os.path.join(canli, ORNEK_ID + ".jsonl"), "w", encoding="utf-8").write("\n".join(jl) + "\n")
    if ses:  # 16 kHz tek kanal: kullanıcı ben kanalında 220 Hz, ötekiler karşı kanalda kişiye göre başka ton ve yükseklik; aralar sessiz
        sk = os.path.join(canli, "ses-arsivi", ORNEK_ID); os.makedirs(sk, exist_ok=True); hz = 16000; tam = int(sat[-1][0] + sat[-1][3] + 3)
        ton = lambda f, g: array.array("h", [int(g * math.sin(2 * math.pi * f * i / hz) * (.55 + .45 * math.sin(2 * math.pi * 3 * i / hz))) for i in range(hz)]).tobytes()
        tonlar = {ben: ton(220, 9000), **{k: ton(300 + 70 * i, 5000 + 2500 * i) for i, k in enumerate(KISILER)}}
        for kanal in ("ben", "karsi"):
            buf = bytearray(tam * hz * 2)
            for s, kim, _, sure in sat:
                if (kim == ben) != (kanal == "ben"): continue
                a = int(s * hz) * 2; n = int(sure * hz) * 2; b = (tonlar[kim] * (int(sure) + 2))[:n]; buf[a:a + n] = b[:len(buf) - a]
            with wave.open(os.path.join(sk, f"tam-{kanal}.wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(hz); w.writeframes(bytes(buf))
        json.dump({"t0": t0.timestamp(), "ornek_hizi": hz, "kanallar": ["ben", "karsi"], "bitis": t0.timestamp() + tam, "sn": float(tam)}, open(os.path.join(sk, "tam.json"), "w"))
    hm = lambda s: saat(s, "%H:%M")
    taslak = {"baslik": "Depo ve sevkiyat haftalık",
              "ozet": {"cumle": "Sayım farkının kaynağı iade kutuları çıktı; sevkiyat gecikmesi tek hatta toplandığı için o hattın çıkış saati değişiyor, yeni raf düzenine cumartesi geçiliyor.",
                       "maddeler": ["Gecikme oranı yüzde altı, hedef yüzde üç.", "Raf taşıması etiketler geldikten sonra, cumartesi.", "Paketleme malzemesi için iki teklif daha alınacak."]},
              "bolumler": [{"bas": hm(bolum_bas[i]), "baslik": KONU[i][0], "metin": m} for i, m in enumerate([
                  "Üç rafta çıkan farkın ikisi aynı gün kapatıldı. Kalan fark iade kutularının etiketinden kaynaklanıyor; etiketler yeniden basılacak ve o rafın yerleşimi değişecek.",
                  "Salı günkü sevkiyat dört saat gecikti. Gecikmelerin yarısı tek hatta toplanıyor; taşıyıcıyla randevu yarım saat öne alındı ve hattın çıkış saati değiştirilecek.\n\nMüşteriye giden bilgi mesajının şablonu güncellenecek.",
                  "Hızlı dönen ürünler kapıya yaklaşıyor, A koridoru ikiye bölünüyor. Forklift dönüşü için üç metre yirmi santim kalıyor. Taşıma, etiketler geldikten sonra cumartesi başlayacak.",
                  "Paketleme malzemesi kalemi bütçeyi aştı; koli için yeni teklifler bekleniyor. Gelecek hafta aynı saatte toplanılacak."])],
              "isler": [{"kim": "Can Örnek", "metin": "İade kutularının etiketlerini yeniden bas", "tarih": "2026-12-09", "saat": hm(bolum_bas[0] + 60)},
                        {"kim": ben, "metin": "Raf yerleşimi çizimini paylaş", "tarih": "2026-12-11", "saat": hm(bolum_bas[0] + 200), "ben": True},
                        {"kim": "Deniz Yalın", "metin": "Geciken hattın çıkış saatini taşıyıcıyla yeniden belirle", "saat": hm(bolum_bas[1] + 180)},
                        {"kim": "Ece Kıyı", "metin": "Müşteri bilgi mesajı şablonunu güncelle", "tarih": "2026-12-08", "saat": hm(bolum_bas[1] + 300)},
                        {"kim": ben, "metin": "Taşıma tarihini ekibe duyur: cumartesi", "tarih": "2026-12-12", "saat": hm(bolum_bas[2] + 260), "ben": True},
                        {"kim": "Bora Tez", "metin": "Koli için iki teklif daha al", "tarih": "2026-12-15", "saat": hm(bolum_bas[3] + 60)}],
              "sorular": [{"saat": hm(bolum_bas[1] + 240), "kim": "Ece Kıyı", "metin": "Müşteriye bilgi mesajını kim gönderiyor?", "not": "Ece üstlendi."},
                          {"saat": hm(bolum_bas[2] + 60), "kim": "Deniz Yalın", "metin": "A koridorunda forklift dönüşü için yer kalıyor mu?"},
                          {"kim": "Bora Tez", "metin": "Yeni koli fiyatı bütçeye ne zaman yansıyacak?", "not": "Teklifler gelince netleşecek."}],
              "ekranlar": [{"n": n, "aciklama": a} for n, (_, a) in enumerate(ek, 1)], "proje": {"ad": "Depo", "klasor": "/tmp/depo", "guven": 0.8}}
    return ORNEK_ID, taslak, sat
if "--kur" in sys.argv:
    hedef = sys.argv[sys.argv.index("--kur") + 1]; ben = sys.argv[sys.argv.index("--ben") + 1] if "--ben" in sys.argv else "Ayşe Deneme"
    i, taslak, sat = ornek_kur(hedef, ben, png=(2940, 1404)); json.dump({"id": i, "taslak": taslak}, open(os.path.join(hedef, "ornek-taslak.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"kuruldu: {i} · {len(sat)} satır · taslak {os.path.join(hedef, 'ornek-taslak.json')}"); sys.exit(0)

from bosport import bos_port
from pano_kaynak import pano_kaynak, pano_js
PORT = bos_port(8804); hata = []
def bak(ad, k, ek=None):
    print(("✓ " if k else "✗ ") + ad + ("" if k or ek is None else f" → {ek}"))
    if not k: hata.append(ad)
oku = lambda *p: open(os.path.join(KOD, *p), encoding="utf-8").read()

# --- 1) Kaynak ------------------------------------------------------------------------------------------------------------------------------------------
html, pj, tj, css, dil = oku("pano", "pano.html"), pano_js(), oku("pano", "js", "10-toplantilar.js"), oku("pano", "toplantilar.css"), oku("pano", "dil.js")
bak("kenar çubuğu: Toplantılar var, Geçmiş yok", "o('toplantilar',ic('dalga'),L('Toplantılar'))" in pj and "o('gecmis'" not in pj and "ICO.dalga=" in tj)
bak("pano.html: #tps bölümü ve stil yer tutucusu var; eski arşiv penceresi yok", '<section id=tps hidden aria-label="Toplantılar"></section>' in html and "/*__TOPLANTILAR__*/" in html
    and "id=ard" not in html and "#ard" not in html and "#arv" not in html)
bak("eski arşiv işlevleri kalktı; çağrı yerleri yeni sayfaya gidiyor", not re.search(r"\b(arsivAc|arDokumAc|arCiz|arGeri)\b", pj) and "gcAra" not in pj
    and pj.count("git('toplantilar',{id:") >= 3 and "git('toplantilar',{q:" in pj and "getElementById('snt').addEventListener('click',()=>git('toplantilar'))" in pj)
bak("gezinti: git() sayfayı açar/kapatır, toplantı başlayınca kapanır, seçili yer doğru", "if(g!=='toplantilar')TOP.sayfa(false)" in pj and "TOP.sayfa(true,ek)" in pj
    and "if(stAcik)stAc(false);TOP.sayfa(false)}kcTopOnce=top" in pj and "TOP.acik?'toplantilar'" in pj)
bak("sayfa tek ad açıyor (TOP) ve bnCiz ile çizilmiyor", tj.count("\nconst TOP=(()=>{") == 1 and not re.search(r"^(let|var|function|const) (?!TOP\b)", tj, re.M) and "TOP." not in oku("pano", "js", "09-bugun.js"))
bak("uçlar: liste, rapor, döküm, zarf, ses bileti; küçük görüntü", all(x in tj for x in ("'/toplantilar'", "/toplantilar/rapor?id=", "/toplantilar/dokum?id=", "/toplantilar/zarf?id=", "/toplantilar/ses-bilet", "&kucuk=1")))
bak("bu aşamada gönderim / proje düğmesi yok (Aşama 4)", not re.search(r"/toplanti(lar)?[-/](gonder|is-gonder|proje)|/animsatici|data-tp=(gonder|proje)", tj))
bak("ses: 202'de bekler, oynatma reddedilirse konumu korur, bilet bayatlarsa yeniler", "y.status!==202" in tj and "d.bekleyen=t" in tj and "ses.addEventListener('error',sesHata)" in tj and "s+D.ofset" in tj)
bak("çubuk düzeyi zarftan; zarf yoksa sabit boy (düzey uydurulmaz)", "dz===null?Math.min(enb,5)" in tj and "z.ben:z.karsi" in tj and "Math.random" not in tj)
renksiz = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
bak("toplantilar.css: sabit renk yok", not re.search(r"#[0-9a-fA-F]{3,8}\b(?![\w-])|\brgba?\(|\bhsla?\(", re.sub(r"#[a-zA-Z][\w-]*", "", renksiz)), re.findall(r"rgba?\([^)]*\)", renksiz)[:3])
tanimli = set(re.findall(r"(--[\w-]+)\s*:", oku("pano", "renk.css") + oku("pano", "yazi.css") + html + css)) | {"--k"}
bak("toplantilar.css: bütün belirteçler tanımlı", not (set(re.findall(r"var\((--[\w-]+)", css)) - tanimli), sorted(set(re.findall(r"var\((--[\w-]+)", css)) - tanimli))
bak("toplantilar.css: kurallar #tps altında ya da tp-ac ile sınırlı", all(re.match(r"\s*(#tps|html\.tp-ac|@|\d+%|from|to|\}|$)", s) for s in re.sub(r"\{[^{}]*\}", "{}", renksiz).replace("}", "}\n").replace("{", "\n").split("\n") if s.strip() and s.strip() != "}"),
    [s for s in re.sub(r"\{[^{}]*\}", "{}", renksiz).replace("}", "}\n").replace("{", "\n").split("\n") if s.strip() and not re.match(r"\s*(#tps|html\.tp-ac|@|\d+%|from|to|\}|$)", s)][:4])
anahtarlar = set(re.findall(r"""L\('((?:[^'\\]|\\.)*)'""", tj)); eksik = [a for a in anahtarlar if re.search(r"[çğıöşüÇĞİÖŞÜ]|[a-z]{3}", a) and a != "tr-TR" and ('"' + a.replace("\\'", "'") + '"') not in dil and ("'" + a + "'") not in dil]
bak("İngilizce metinler dil.js'te", not eksik, eksik[:6])

# --- 2) Uçlar -------------------------------------------------------------------------------------------------------------------------------------------
if not shutil.which("afconvert") or not os.path.exists("/usr/bin/sips"): print("afconvert/sips yok (macOS gerekir)"); sys.exit(1)
T = tempfile.mkdtemp(prefix="suflor-toplantilar-sayfa-"); canli = os.path.join(T, "canli"); os.makedirs(os.path.join(canli, "ozetler"))
for f in ("relay.py", "manifest.json"): shutil.copy(os.path.join(KOD, f), T)
shutil.copytree(os.path.join(KOD, "aktarici"), os.path.join(T, "aktarici")); shutil.copytree(os.path.join(KOD, "pano"), os.path.join(T, "pano"))
A_ID, TASLAK, SAT = ornek_kur(canli, dakika=6, png=(1200, 572)); B_ID = "2026-12-07-1400-Kisa-gorusme"
open(os.path.join(canli, B_ID + ".md"), "w", encoding="utf-8").write("# Canlı transkript — Kısa görüşme\n\n**Başlangıç: 2026-12-07 14:00 · Kaynak: Zoom · Aktarıcı: Suflor.me**\n\n| Saat | Konuşmacı | Metin | İşaret |\n|---|---|---|---|\n"
    "| 14:00:05 | Can Örnek | Kısa bir görüşme. | |\n| 14:03:00 | Ayşe Deneme | Tamam. | |\n")
ay = os.path.join(T, "ayar.json"); json.dump({"alan": "Deneme", "ad": "Ayşe Deneme", "port": PORT, "uygulama": T, "proje": T, "ortak": T}, open(ay, "w"))
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_AYAR=ay, SUFLOR_TEST_BASLAT="1")
rp = subprocess.Popen([sys.executable, "-B", "relay.py", "--dir", canli, "--port", str(PORT)], cwd=T, stdout=open(os.path.join(T, "relay.log"), "w"), stderr=subprocess.STDOUT, env=env)
PANO = f"http://127.0.0.1:{PORT}"
def anahtar(): return open(os.path.join(canli, "kart-anahtari.txt")).read().strip()
def istek(yol, govde=None, baslik=None):  # → (kod, başlıklar, gövde bayt)
    hd = dict(baslik or {}, **{"X-Suflor-Anahtar": anahtar()})
    if govde is not None: hd["Content-Type"] = "application/json"; hd["Origin"] = PANO
    q = urllib.request.Request(PANO + yol, data=json.dumps(govde).encode() if govde is not None else None, method="POST" if govde is not None else "GET", headers=hd)
    try:
        with urllib.request.urlopen(q, timeout=30) as y: return y.status, dict(y.headers), y.read()
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), e.read()
def js(x):
    try: return json.loads(x[2])
    except ValueError: return {}
try:
    for _ in range(80):
        if "çalışıyor" in open(os.path.join(T, "relay.log"), encoding="utf-8").read(): break
        time.sleep(.25)
    sayfa = istek("/")[2].decode("utf-8", "replace")
    bak("sunulan sayfa: stil gömülü, yer tutucu kalmadı, betik ve bölüm yerinde", "#tps .tpBant{" in sayfa and "/*__TOPLANTILAR__*/" not in sayfa and "const TOP=(()=>{" in sayfa and "<section id=tps hidden" in sayfa)
    d = js(istek("/toplantilar/dokum?id=" + A_ID)); s0 = (d.get("satirlar") or [{}])
    bak("döküm: satırda sn (ilk satırdan saniye; rapor.json ile aynı çizgi), yanıtta sure_sn", d.get("ok") and len(s0) == len(SAT) and all(isinstance(x.get("sn"), (int, float)) for x in s0)
        and s0[0]["sn"] == 0 and abs(s0[-1]["sn"] - (SAT[-1][0] - SAT[0][0])) <= 1 and isinstance(d.get("sure_sn"), (int, float)) and d["sure_sn"] >= s0[-1]["sn"], (s0[0], d.get("sure_sn")))
    z = js(istek("/toplantilar/zarf?id=" + A_ID)); ilk = dict(z)
    for _ in range(40):
        if z.get("ok") or not z.get("hazirlaniyor"): break
        time.sleep(.5); z = js(istek("/toplantilar/zarf?id=" + A_ID))
    bak("zarf: ilk istek hazırlanıyor, sonra kanal başına düzey (0–99, yarım saniyelik)", ilk.get("hazirlaniyor") is True and z.get("ok") and z.get("adim_sn") == 0.5
        and all(isinstance(z.get(k), list) and z[k] and all(isinstance(v, int) and 0 <= v <= 99 for v in z[k]) for k in ("ben", "karsi")), {k: (v if not isinstance(v, list) else len(v)) for k, v in z.items()})
    def duzey(kanal, sn): return (z.get(kanal) or [0] * 9999)[int((sn + 1) / .5)] if z.get("ok") else -1
    ben_s = [x for x in SAT if x[1] == "Ayşe Deneme" and x[3] >= 2.5]; kar_s = [x for x in SAT if x[1] != "Ayşe Deneme" and x[3] >= 2.5]
    bak("zarf gerçek sesi izliyor: konuşanın kanalı dolu, öteki kanal o anda 0", ben_s and kar_s and all(duzey("ben", x[0]) > 20 for x in ben_s) and all(duzey("karsi", x[0]) > 20 for x in kar_s)
        and all(duzey("karsi", x[0]) == 0 for x in ben_s[:5]) and all(duzey("ben", x[0]) == 0 for x in kar_s[:5]), [(duzey("ben", x[0]), duzey("karsi", x[0])) for x in (ben_s + kar_s)[:6]])
    bak("zarf: ses kaynağı olmayan toplantıda yok; geçersiz id reddedilir", js(istek("/toplantilar/zarf?id=" + B_ID)) == {"ok": False} and js(istek("/toplantilar/zarf?id=../x")).get("ok") is False)
    os.remove(os.path.join(canli, "toplantilar", A_ID, "zarf.json"))
    bl = js(istek("/toplantilar/ses-bilet", {"id": A_ID})); kod = 0
    for _ in range(60):
        kod = istek(bl.get("url") or "/yok", baslik={"Range": "bytes=0-1"})[0]
        if kod != 202: break
        time.sleep(.5)
    bak("karışım üretilince zarf.json da yanında (aynı ses, ikinci okuma yok)", kod == 206 and os.path.isfile(os.path.join(canli, "toplantilar", A_ID, "toplanti.m4a")) and js(istek("/toplantilar/zarf?id=" + A_ID)).get("ok") is True, kod)
    png = sorted(os.listdir(os.path.join(canli, "kanit", A_ID)))[0]; yol = f"/kanit/{A_ID}/{png}"
    en = lambda f: int((subprocess.run(["/usr/bin/sips", "-g", "pixelWidth", f], capture_output=True, text=True).stdout.split("pixelWidth:") + ["0"])[1].split()[0])
    a = istek(yol); k1 = istek(yol + "?kucuk=1"); kf = os.path.join(canli, "toplantilar", A_ID, "kucuk", png[:-4] + ".jpg"); m1 = os.path.isfile(kf) and os.path.getmtime(kf); k2 = istek(yol + "?kucuk=1")
    bak("küçük görüntü: ?kucuk=1 JPEG, en çok 960 piksel, önbellekten aynı dosya; parametresiz asıl PNG", a[0] == 200 and a[1].get("Content-Type") == "image/png" and a[2][:4] == b"\x89PNG"
        and k1[0] == 200 and k1[1].get("Content-Type") == "image/jpeg" and k1[2][:2] == b"\xff\xd8" and m1 and en(kf) == 960 and k2[2] == k1[2] and os.path.getmtime(kf) == m1, (a[0], k1[0], k1[1].get("Content-Type"), m1 and en(kf)))
    bak("küçük görüntü: kanıt klasörü dışı ve olmayan dosya 404", istek(f"/kanit/{A_ID}/../../ayar.png?kucuk=1")[0] == 404 and istek(f"/kanit/{A_ID}/yok.png?kucuk=1")[0] == 404)
    l0 = {x["id"]: x for x in js(istek("/toplantilar")).get("toplantilar") or []}
    y = js(istek("/toplanti-rapor", {"id": A_ID, "taslak": TASLAK})); l1 = {x["id"]: x for x in js(istek("/toplantilar")).get("toplantilar") or []}
    bak("liste: raporsuz toplantıda is_sayisi yok, rapor yazılınca iş sayısı", l0.get(A_ID, {}).get("is_sayisi", 0) is None and y.get("ok") and l1.get(A_ID, {}).get("is_sayisi") == len(TASLAK["isler"])
        and l1.get(A_ID, {}).get("rapor") is True and l1.get(B_ID, {}).get("is_sayisi", 0) is None, (l0.get(A_ID), y))
    r = js(istek("/toplantilar/rapor?id=" + A_ID))
    bak("rapor görünümü sayfanın kullandığı alanları taşıyor", r.get("tur") == "rapor" and len(r.get("bolumler") or []) == 4 and all(isinstance(b.get("sn"), (int, float)) for b in r["bolumler"])
        and len(r.get("ekranlar") or []) == 5 and all(isinstance(e.get("sn"), (int, float)) and e.get("aciklama") for e in r["ekranlar"]) and r.get("ses_durum") == "hazir"
        and isinstance((r.get("ses") or {}).get("ofset_sn"), (int, float)) and (r.get("konusma_payi") or [{}])[0].get("oran"), {k: r.get(k) for k in ("tur", "ses_durum", "ses")})
    log = open(os.path.join(T, "relay.log"), encoding="utf-8").read()
    bak("günlükte hata yok", "Traceback" not in log, [l for l in log.splitlines() if "Traceback" in l or "Error" in l][:5])
finally:
    rp.terminate(); rp.wait(5); shutil.rmtree(T, ignore_errors=True)
print("toplantılar sayfası: ✓ hepsi geçti" if not hata else f"toplantılar sayfası: ✗ {len(hata)} kaldı")
sys.exit(1 if hata else 0)
