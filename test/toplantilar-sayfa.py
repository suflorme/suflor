#!/usr/bin/env python3
# Toplantılar sayfası (plan Aşama 3, 11 Aralık; pano/js/10-toplantilar.js + pano/toplantilar.css + aktarici/toplantilar.py ekleri):
#   1) Kaynak: kenar çubuğunda "Toplantılar" (Geçmiş yok), #tps bölümü ve stil yer tutucusu, eski arşiv penceresi (#ard, arsivAc, arDokumAc) kalktı,
#      eski çağrı yerleri git('toplantilar', …) kullanıyor, sayfa tek ad (TOP) açıyor, stil dosyasında sabit renk ve tanımsız belirteç yok,
#      bu aşamada çalışmayan düğme yok (gönderim / "Rapor → proje" uçlarına istek atılmıyor), İngilizce metinler dil.js'te.
#   2) Uçlar (yalıtılmış aktarıcı, boş port, uydurma toplantı: döküm + sentetik ses + üretilmiş PNG): sunulan sayfada stil gömülü; döküm satırında sn ve sure_sn;
#      GET /toplantilar/zarf (hazırlanıyor → kanal başına yarım saniyelik düzey; ses olan yerde dolu, sessiz yerde 0: düzey uydurulmaz), kaynaksız toplantıda yok;
#      karışım (toplanti.m4a) üretilince zarf.json yanında; GET /kanit/…png?kucuk=1 küçük JPEG (önbellekli), parametresiz asıl PNG; listede is_sayisi.
#   3) Toplantı çıktısı (12 Aralık): eski toplantıda özetin "Toplantı çıktısı" yapılandırılmış gelir; headless Chrome (geçici kopyaya deneme betiği) rapor ve eski
#      toplantıda üç grubun maddeli çizildiğini, kırmızının yalnız bugünkü işte olduğunu, özet metninde yinelemenin kalktığını ve 480 px'de satırın alt alta geçtiğini sayar.
#   Ekran görüntüsü: … test/toplantilar-sayfa.py --gorsel <klasör> → Toplantı çıktısı bloğu (eski toplantı; açık/koyu tema; 1400 ve 480 px) PNG olarak.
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
              "kararlar": [{"metin": "Geciken hattın çıkış saati yarım saat öne alınacak", "kim": "Deniz Yalın", "saat": hm(bolum_bas[1] + 200)},
                           {"metin": "Raf taşıması etiketler geldikten sonra, cumartesi başlayacak", "kim": "Can Örnek", "saat": hm(bolum_bas[2] + 250)}],
              "acik_kalanlar": [{"metin": "Yeni koli fiyatı bütçeye ne zaman yansıyacak?", "kim": "Bora Tez"}, {"metin": "İade kutularının etiket hatasının kaynağı"}],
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
GORSEL = sys.argv[sys.argv.index("--gorsel") + 1] if "--gorsel" in sys.argv else None  # --gorsel <klasör>: Toplantı çıktısı bloğunun ekran görüntüleri (eski toplantı, açık/koyu, 1400 ve 480 px)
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
bak("Toplantı çıktısı: tek blok rapor ve eski toplantıda (kararlar numaralı, işler sahibe göre, açık kalanlar halkalı); kırmızı yalnız bugün/geciken işte",
    tj.count("function ciktiHtml(") == 1 and tj.count("ciktiHtml(") >= 4 and "const isler=(r.isler||[])" in tj and "tpKararL" in tj and "tpAcikL" in tj and "sahibeGore(isl)" in tj
    and "tpTrh dikkat" in tj and "gec<=14" in tj and re.search(r"#tps \.tpTrh\.dikkat\{[^}]*var\(--vurgu-metin\)", css) and re.search(r"#tps \.tpCiktiBas h2\{[^}]*var\(--f-baslik\)", css))
cikti_css = "\n".join(l for l in css.split("\n") if re.search(r"\.(tpCikti\w*|tpCm|tpCAlt|tpNo|tpHalka|tpTrh|tpOneri)\b", l))
bak("Toplantı çıktısı stili: yazı boyu --yz-*, köşe --kose*, sabit px yazı boyu yok", cikti_css and not re.search(r"font(-size)?:[^;}]*\b\d+(\.\d+)?px", cikti_css) and "var(--yz-" in cikti_css and "var(--kose" in cikti_css,
    re.findall(r"font(?:-size)?:[^;}]*\d+px", cikti_css)[:3])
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
BUGUN = datetime.date.today(); AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
B_OZET = os.path.join(canli, "ozetler", "kisa-gorusme-ozeti.md")
open(B_OZET, "w", encoding="utf-8").write("# Kısa görüşme\n\n_İç belge._\n\nGörüşme kısa sürdü.\n\n## Toplantı çıktısı\n\n- **Kararlar (2):** Sayım cuma yapılacak (Can; teyit bekliyor); raf düzeni değişmeyecek.\n"
    f"- **Sahipli işler (3):** Can Örnek — tutanağı paylaş (14:03:00) — {BUGUN.day} {AYLAR[BUGUN.month - 1]} {BUGUN.year}; Ece Kıyı — koli teklifi al — tarihsiz; Can Örnek — etiketleri say — haftaya.\n"
    "- **Açık kalanlar (1):** iade kutularının onayı kimde.\n- **Öneri:** Gündemi bir gün önce gönder.\n\n## Konuşma\n\nKısa notlar.\n")
open(os.path.join(canli, "son-toplantilar.jsonl"), "w", encoding="utf-8").write(json.dumps({"dosya": B_ID + ".md", "kopya": B_OZET, "id": "kisa-1", "baslik": "Kısa görüşme"}, ensure_ascii=False) + "\n")
ay = os.path.join(T, "ayar.json"); json.dump({"alan": "Deneme", "ad": "Ayşe Deneme", "port": PORT, "uygulama": T, "proje": T, "ortak": T}, open(ay, "w"))
open(os.path.join(T, "pano", "js", "99-deneme.js"), "w", encoding="utf-8").write("""setTimeout(async()=>{const o={},bk=ms=>new Promise(r=>setTimeout(r,ms));while(!window.denemeBasla)await bk(100);try{
  for(const [ad,id] of [['rapor','%s'],['eski','%s']]){TOP.ac(id);for(let i=0;i<60;i++){const v=TOP.veri;if(v&&v.id===id&&document.querySelector('#tpOku .tpBolumler'))break;await bk(100)}await bk(200)
    const k=document.querySelector('#tps'),n=s=>k.querySelectorAll(s).length,li=k.querySelector('.tpIsler li:not(.ayni)'),y=e=>e?Math.round(e.getBoundingClientRect().top):-1,ana=k.querySelector('#tpAna')
    o[ad]={cikti:n('#tpCikti'),karar:n('.tpKararL li'),is:n('.tpIsler li'),acik:n('.tpAcikL li'),sayi:[...k.querySelectorAll('.tpCiktiSatir .tpSayi')].map(e=>e.textContent),dikkat:n('.tpTrh.dikkat'),yok:n('.tpTrh.yok'),
      ayni:n('.tpIsler li.ayni'),an:n('.tpKararL .tpAn')+n('.tpIsler button.tpAn'),md:(k.querySelector('#tpMd')||{}).textContent||'',oneri:(k.querySelector('.tpOneri')||{}).textContent||'',
      altta:li?y(li.querySelector('.tpNe'))>y(li.querySelector('.tpKim')):null,tasma:ana?ana.scrollWidth-ana.clientWidth:-1,belge:document.documentElement.scrollWidth-innerWidth}}}catch(e){o.hata=String(e&&e.stack||e)}
  const p=document.createElement('pre');p.id='denemeSonuc';p.hidden=true;p.textContent=JSON.stringify(o);document.body.appendChild(p)},300)\n""" % (A_ID, B_ID))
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
    e = js(istek("/toplantilar/rapor?id=" + B_ID))
    bak("eski toplantı: özetin Toplantı çıktısı yapılandırılmış geliyor, çıktı satırları özet metninden çıkmış", e.get("tur") == "eski" and [len(e.get(k) or []) for k in ("kararlar", "isler", "acik_kalanlar")] == [2, 3, 1]
        and "Toplantı çıktısı" not in (e.get("ozet_md") or "") and "Görüşme kısa sürdü" in (e.get("ozet_md") or "") and (e["isler"][0].get("sn") or 0) > 0, {k: e.get(k) for k in ("isler", "ozet_md", "err")})
    from gizlichrome import chrome_yolu, CHROME_EK
    # DevTools (node, yerleşik WebSocket): genişlik verilen değere sabitlenir, sonra deneme betiği başlar (window.denemeBasla); sonuç sayfadaki <pre>'den okunur.
    # Görsel istenince Toplantı çıktısı bloğu açık ve koyu temada (prefers-color-scheme öykünmesi, tema "sistem") çekilir.
    CDP = """const [gorsel,gen,port]=process.argv.slice(-3),bk=ms=>new Promise(r=>setTimeout(r,ms));(async()=>{let ws=null
  for(let i=0;i<100&&!ws;i++){try{const l=await(await fetch(`http://127.0.0.1:${port}/json/list`)).json(),p=l.find(x=>x.type==='page'&&/^http/.test(x.url));if(p)ws=p.webSocketDebuggerUrl}catch(e){}if(!ws)await bk(200)}
  if(!ws){console.log('{}');process.exit(0)}const s=new WebSocket(ws);await new Promise(r=>s.onopen=r);let n=0;const bek={};s.onmessage=m=>{const d=JSON.parse(m.data);if(bek[d.id]){bek[d.id](d);delete bek[d.id]}}
  const cdp=(method,params)=>new Promise(r=>{const i=++n;bek[i]=r;s.send(JSON.stringify({id:i,method,params:params||{}}))})
  const ev=async x=>{const d=await cdp('Runtime.evaluate',{expression:x,returnByValue:true});return d.result&&d.result.result&&d.result.result.value}
  await cdp('Emulation.setDeviceMetricsOverride',{width:+gen,height:900,deviceScaleFactor:1,mobile:false})
  for(let i=0;i<100&&!(await ev("typeof TOP==='object'"));i++)await bk(100)
  await ev('window.denemeBasla=1')
  for(let i=0;i<150;i++){const v=await ev("(document.getElementById('denemeSonuc')||{}).textContent||''")
    if(v){if(gorsel)for(const t of ['light','dark']){await cdp('Emulation.setEmulatedMedia',{features:[{name:'prefers-color-scheme',value:t}]})
        await ev("try{TEMA='sistem'}catch(e){};delete document.documentElement.dataset.theme;const a=document.querySelector('#tpAna'),c=document.querySelector('#tpCikti');a.scrollTop+=c.getBoundingClientRect().top-a.getBoundingClientRect().top-140;1")
        await bk(400);const d=await cdp('Page.captureScreenshot',{format:'png'});require('fs').writeFileSync(gorsel+'-'+t+'.png',Buffer.from(d.result.data,'base64'))}
      console.log(v);process.exit(0)}await bk(200)}
  console.log('{}');process.exit(0)})()"""
    def ciz(gen):  # headless Chrome (Dock'ta görünmeyen kopya) + DevTools (node): pano açılır, deneme betiği iki toplantıyı açıp çizileni sayar, sonuç sayfadan okunur
        dp = bos_port(9333 + gen % 7); pr = subprocess.Popen([chrome_yolu(), "--headless=new", *CHROME_EK, "--disable-features=MacAppCodeSignClone", "--disable-gpu", f"--user-data-dir={T}/p{gen}",
                              "--no-first-run", f"--window-size={gen},900", f"--remote-debugging-port={dp}", f"{PANO}/?k={anahtar()}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try: cik = subprocess.run(["node", "-e", CDP, GORSEL and os.path.join(GORSEL, f"cikti-{gen}") or "", str(gen), str(dp)], capture_output=True, text=True, timeout=120).stdout.strip()
        except subprocess.TimeoutExpired: cik = ""
        finally: pr.terminate(); pr.wait(10)
        try: return json.loads(cik.splitlines()[-1]) if cik else {}
        except ValueError: return {}
    g = ciz(1400); ra, es = g.get("rapor") or {}, g.get("eski") or {}
    bak("sayfa (rapor): Toplantı çıktısı bloğu üç grup, başlıkta sayılar, kararın saati tıklanır", ra.get("cikti") == 1 and (ra.get("karar"), ra.get("is"), ra.get("acik")) == (2, 6, 2)
        and ra.get("sayi") == ["2", "6", "2"] and ra.get("an", 0) >= 2, ra)
    bak("sayfa (eski): aynı blok maddeli; bugünün işi kırmızı, tarihsiz soluk, aynı sahibin işi gruplu; öneri satırı", es.get("cikti") == 1 and (es.get("karar"), es.get("is"), es.get("acik")) == (2, 3, 1)
        and es.get("dikkat") == 1 and es.get("yok") == 1 and es.get("ayni") == 1 and "Gündemi bir gün önce" in es.get("oneri", ""), es)
    bak("sayfa (eski): özet metninde çıktı satırları yinelenmiyor, kalan özet duruyor", "Sayım cuma" not in es.get("md", "x") and "Görüşme kısa sürdü" in es.get("md", ""), es.get("md"))
    d4 = ciz(480).get("eski") or {}
    bak("sayfa 480 px: iş satırında metin sahibin altına geçer, yatay taşma yok", d4.get("cikti") == 1 and d4.get("altta") is True and d4.get("tasma", 1) <= 0 and d4.get("belge", 1) <= 0, d4)
    log = open(os.path.join(T, "relay.log"), encoding="utf-8").read()
    bak("günlükte hata yok", "Traceback" not in log, [l for l in log.splitlines() if "Traceback" in l or "Error" in l][:5])
finally:
    rp.terminate(); rp.wait(5); shutil.rmtree(T, ignore_errors=True)
print("toplantılar sayfası: ✓ hepsi geçti" if not hata else f"toplantılar sayfası: ✗ {len(hata)} kaldı")
sys.exit(1 if hata else 0)
