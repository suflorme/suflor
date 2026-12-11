#!/usr/bin/env python3
# Toplantılar (plan Aşama 2, 11 Aralık; aktarici/rapor.py + aktarici/toplantilar.py):
#   1) Birim (rapor.py saf işlevler): taslak_dogrula, rapor_kur (bölüm bitişi/dakikası/ekranları, iş → bölüm, saat doğrulama, konuşma payı, ses alanı,
#      gece yarısı geçişi), eski_gorunum, rapor_md.
#   2) Uçlar (yalıtılmış aktarıcı, boş port, yapay döküm + sentetik wav; gerçek canli klasörüne dokunmaz): GET /toplantilar yeni alanları, /toplantilar/rapor
#      eski görünüm ve rapor, POST /toplanti-rapor (anahtarsız 401, yeni → yeni:false, elle proje korunur), POST /toplantilar/ses-bilet (anahtar + pano kökeni),
#      GET /toplantilar/ses (ilk istek 202 → tam_karistir ile stereo m4a; Range 206 + Content-Range, sondan aralık, 416, tamamı 200; yanlış/başka toplantının/
#      bayat bileti 403, biletsiz 401, yol kaçışı reddedilir; bilet günlüğe yazılmaz).
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/toplantilar.py      (kaldı → çıkış 1; ~10 sn, afconvert gerekir: macOS)
import array, datetime, json, math, os, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, wave
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bosport import bos_port
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = bos_port(8772)
hata = []
def bak(ad, k, ek=None):
    print(("✓ " if k else "✗ ") + ad + ("" if k or ek is None else f" → {ek}"))
    if not k: hata.append(ad)

# --- 1) Birim: rapor.py ----------------------------------------------------------------------------------------------------------------------------------
R = {}; yol = os.path.join(KOD, "aktarici", "rapor.py"); exec(compile(open(yol, encoding="utf-8").read(), yol, "exec"), R)
t, h = R["taslak_dogrula"]("x")
bak("taslak_dogrula: sözlük değilse boş + hata", t == {} and h)
t, h = R["taslak_dogrula"]({"ozet": {"cumle": "Kısa özet.", "maddeler": ["a", "", 3]}, "fazla": 1, "bolumler": [{"bas": "10:00", "baslik": "Giriş"}, {"bas": "25:99", "baslik": "Bozuk"}, {"bas": "10:15"}],
                             "isler": [{"metin": ""}, {"metin": "Rapor yaz", "tarih": "yarın", "saat": "10:02"}], "ekranlar": [{"n": 0}, {"n": 2, "aciklama": "Tablo"}]})
bak("taslak_dogrula: bilinmeyen alan, bozuk saat, başlıksız bölüm, metinsiz iş, geçersiz tarih ve ekran atılır/düzelir",
    "fazla" not in t and [b["bas"] for b in t["bolumler"]] == ["10:00"] and len(t["isler"]) == 1 and t["isler"][0]["tarih"] is None
    and t["ozet"]["maddeler"] == ["a"] and [e["n"] for e in t["ekranlar"]] == [2] and len(h) >= 5, h)

DOKUM = [("10:00:05", "Ayşe Deneme", "Hoş geldiniz, başlayalım.", "", False), ("10:02:00", "Can Örnek", "Stok sayımını cuma günü bitireceğim, raporu da paylaşırım.", "", False),
         ("10:03:00", "CLAUDE · NOT", "Karar: sayım cuma.", "", True), ("10:15:30", "Ayşe Deneme", "Bütçe tablosuna geçelim.", "", False),
         ("10:20:00", "Can Örnek", "Tablo hazır.", "", False), ("10:31:00", "Ayşe Deneme", "Tamam, teşekkürler.", "", False)]
TASLAK = {"baslik": "Depo toplantısı", "ozet": {"cumle": "Sayım ve bütçe konuşuldu.", "maddeler": ["Sayım cuma"]},
          "bolumler": [{"bas": "10:15", "baslik": "Bütçe", "metin": "Tablo gözden geçirildi."}, {"bas": "10:00", "baslik": "Sayım", "metin": "Sayım planı."}],
          "isler": [{"kim": "Can Örnek", "metin": "Stok sayımını bitir", "tarih": "2026-12-12", "saat": "10:02", "ben": False},
                    {"kim": "Ayşe Deneme", "metin": "Bütçe tablosunu gözden geçir", "ben": True, "tarih": "2026-12-15"},
                    {"kim": "Ayşe Deneme", "metin": "Uçuş biletlerini ayarla", "saat": "10:50"}],
          "sorular": [{"saat": "10:20", "kim": "Ayşe Deneme", "metin": "Tablo hazır mı?"}], "ekranlar": [{"n": 1, "aciklama": "Bütçe tablosu"}, {"n": 9, "aciklama": "yok"}],
          "proje": {"ad": "Depo", "klasor": "/tmp/depo", "guven": 0.8}}
EK = [{"n": 1, "dosya": "kanit/x/101600-1.png", "saat": "10:16:00"}, {"n": 2, "dosya": "kanit/x/100100-2.png", "saat": "10:01:00"}]
TAM = {"t0": datetime.datetime(2026, 12, 10, 9, 59, 50).timestamp(), "sn": 1900.0}
r, h = R["rapor_kur"](TASLAK, DOKUM, EK, TAM, None, {"id": "2026-12-10-1000-Depo", "baslik": "Depo", "bas": "2026-12-10T10:00:00", "platform": "teams"}, datetime.datetime(2026, 12, 10, 11, 0))
b = r["bolumler"]
bak("rapor_kur: başlangıç/bitiş/süre ilk ve son satırdan", r["bas"] == "2026-12-10T10:00:05" and r["bit"] == "2026-12-10T10:31:00" and r["sure_sn"] == 1855, (r["bas"], r["bit"], r["sure_sn"]))
bak("rapor_kur: bölümler sıralı, bitiş bir sonrakinin başı, son bölüm toplantı bitişinde, dakika", [x["baslik"] for x in b] == ["Sayım", "Bütçe"] and b[0]["bit"] == "10:15:00"
    and b[1]["bit"] == "10:31:00" and b[0]["dk"] == 15 and b[1]["dk"] == 16, [(x["bas"], x["bit"], x["dk"]) for x in b])
bak("rapor_kur: ekranlar bölümlere (n=2 → Sayım, n=1 → Bütçe), açıklama birleşti, kayıtta olmayan ekran uyarı", b[0]["ekranlar"] == [2] and b[1]["ekranlar"] == [1]
    and next(e for e in r["ekranlar"] if e["n"] == 1)["aciklama"] == "Bütçe tablosu" and any("ekran 9" in x for x in h))
i0, i1, i2 = r["isler"]
bak("rapor_kur: saatli iş dökümde doğrulandı, bölümü Sayım", i0["saat_dogru"] is True and i0["bolum"] == 0 and i0["sn"] == 115)
bak("rapor_kur: saatsiz iş metinden bulundu (10:15:30, Bütçe)", i1["saat"] == "10:15:30" and i1["saat_dogru"] is True and i1["bolum"] == 1, i1)
bak("rapor_kur: dökümde karşılığı olmayan saat doğrulanmadı", i2["saat_dogru"] is False and i2["saat"] == "10:50")
bak("rapor_kur: kendiliğinden gönderim yok (kendi tarihli işinde de)", i1["gonderim"] == {"hedef": None, "durum": "yok", "id": None} and i0["gonderim"]["hedef"] is None)
kp = r["konusma_payi"]
bak("rapor_kur: konuşma payı satır sürelerinden, sistem satırı yok, toplam ~%100", [x["kim"] for x in kp] == ["Ayşe Deneme", "Can Örnek"] and abs(sum(x["oran"] for x in kp) - 100) < 0.5
    and sum(x["satir"] for x in kp) == 5, kp)
e2 = R["eski_gorunum"]({"id": "2026-12-10-1000-Depo", "baslik": "Depo", "bas": "2026-12-10T10:00:00", "platform": None}, DOKUM + [("10:31:00", "Can Örnek", "Görüşürüz.", "", False)], [], None, "", None)  # v0.257.1: aynı saniyede iki satır
bak("konuşma payı: aynı saniyeye düşen iki satır çökertmez", sum(x["satir"] for x in e2["konusma_payi"]) == 6, e2.get("konusma_payi"))
bak("rapor_kur: ses alanı (tam.json), ofset = toplantı başı − t0", r["ses"]["var"] is True and r["ses"]["sure_sn"] == 1900.0 and r["ses"]["ofset_sn"] == 15.0, r["ses"])
bak("rapor_kur: soru bölümü, katılımcılar dökümden, proje, kuruldu", r["sorular"][0]["bolum"] == 1 and [k["ad"] for k in r["katilimcilar"]] == ["Ayşe Deneme", "Can Örnek"]
    and r["proje"]["ad"] == "Depo" and r["kuruldu"] == "2026-12-10T11:00:00" and r["surum"] == 1 and r["tur"] == "rapor")
GECE = [("23:50:00", "Ayşe Deneme", "Başlayalım.", "", False), ("23:58:00", "Can Örnek", "Gece yarısı yaklaşıyor.", "", False),
        ("00:06:00", "Can Örnek", "Sunucu taşımasını pazartesi yapalım.", "", False), ("00:20:00", "Ayşe Deneme", "Kapatalım.", "", False)]
g, _ = R["rapor_kur"]({"ozet": {"cumle": "x"}, "bolumler": [{"bas": "23:50", "baslik": "Açılış"}, {"bas": "00:00", "baslik": "Taşıma"}],
                       "isler": [{"metin": "Sunucu taşıması", "saat": "00:06"}], "ekranlar": []}, GECE, [{"n": 1, "dosya": "k.png", "saat": "00:10:00"}], None, None,
                      {"id": "2026-12-10-2350-Gece", "bas": "2026-12-10T23:50:00"})
bak("gece yarısı: bitiş ertesi gün, süre 30 dk", g["bas"] == "2026-12-10T23:50:00" and g["bit"] == "2026-12-11T00:20:00" and g["sure_sn"] == 1800, (g["bas"], g["bit"], g["sure_sn"]))
bak("gece yarısı: bölüm sırası/süresi, iş ve ekran ikinci bölümde", [x["sn"] for x in g["bolumler"]] == [0, 600] and g["bolumler"][0]["dk"] == 10 and g["bolumler"][1]["bit"] == "00:20:00"
    and g["isler"][0]["bolum"] == 1 and g["bolumler"][1]["ekranlar"] == [1], [(x["sn"], x["dk"], x["bit"]) for x in g["bolumler"]])
bak("gece yarısı: ses yoksa var false", g["ses"]["var"] is False)
e = R["eski_gorunum"]({"id": "2026-12-10-1000-Depo", "baslik": "Depo", "bas": "2026-12-10T10:00:00", "platform": "meet"}, DOKUM, EK, None, "# Özet\n- a\n", "s1")
bak("eski_gorunum: tur eski, süre, ekranlar, katılımcılar, eski özet metni", e["tur"] == "eski" and e["sure_sn"] == 1855 and len(e["ekranlar"]) == 2 and e["ozet_md"].startswith("# Özet")
    and e["ozet_id"] == "s1" and e["platform"] == "meet" and e["satir"] == 5)
md = R["rapor_md"](r)
bak("rapor_md: başlık, özet, işler (onay kutusu), bölüm saatleri, ekran bağlantısı, sorular", md.startswith("# Depo toplantısı") and "## Özet" in md and "- [ ] Can Örnek: Stok sayımını bitir — 2026-12-12" in md
    and "## 10:15–10:31 Bütçe" in md and "](ekranlar/101600-1.png)" in md and "## Sorular" in md, md[:400])

# --- 2) Uçlar ----------------------------------------------------------------------------------------------------------------------------------------
if not shutil.which("afconvert"): print("afconvert yok (macOS gerekir)"); sys.exit(1)
T = tempfile.mkdtemp(prefix="suflor-toplantilar-"); canli = os.path.join(T, "canli"); os.makedirs(os.path.join(canli, "ozetler"))
for f in ("relay.py", "manifest.json"): shutil.copy(os.path.join(KOD, f), T)
shutil.copytree(os.path.join(KOD, "aktarici"), os.path.join(T, "aktarici")); shutil.copytree(os.path.join(KOD, "pano"), os.path.join(T, "pano"))
BAS = "| Saat | Konuşmacı | Metin | İşaret |\n|---|---|---|---|\n"
def dokum(ad, baslik, kaynak, satirlar):
    open(os.path.join(canli, ad + ".md"), "w", encoding="utf-8").write(f"# Canlı transkript — {baslik}\n\n**Başlangıç: 2026-12-10 10:00 · Kaynak: {kaynak} · Aktarıcı: Suflor.me**\n\n" + BAS
        + "".join(f"| {s} | {'**' + k + '**' if si else k} | {m} | |\n" for s, k, m, _, si in satirlar))
A_ID, B_ID = "2026-12-10-1000-Depo-toplantisi", "2026-12-09-1400-Haftalik"
dokum(A_ID, "Depo toplantısı", "Teams transkript paneli (otomatik döküm)", DOKUM)
dokum(B_ID, "Haftalık", "Google Meet canlı altyazı", [("14:00:00", "Can Örnek", "Haftalık başlıyor.", "", False), ("14:20:00", "Ayşe Deneme", "Bitti.", "", False)])
os.makedirs(os.path.join(canli, "kanit", A_ID))
open(os.path.join(canli, "kanit", A_ID, "101600-1.png"), "wb").write(b"\x89PNG\r\n\x1a\n")
open(os.path.join(canli, A_ID + ".jsonl"), "w", encoding="utf-8").write(json.dumps({"at": "2026-12-10T10:16:00", "kanit": f"kanit/{A_ID}/101600-1.png", "n": 1}) + "\n"
    + json.dumps({"at": "2026-12-10T10:17:00", "kanit": f"kanit/{A_ID}/101700-2.png", "n": 2}) + "\n")  # 2'nin dosyası yok: girmez
SK = os.path.join(canli, "ses-arsivi", A_ID); os.makedirs(SK)
def wav(yol, sn, frek):
    a = array.array("h", [int(6000 * math.sin(2 * math.pi * frek * i / 16000)) for i in range(int(16000 * sn))])
    with wave.open(yol, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(a.tobytes())
wav(os.path.join(SK, "tam-ben.wav"), 3, 440); wav(os.path.join(SK, "tam-karsi.wav"), 2, 660)
json.dump({"t0": TAM["t0"], "ornek_hizi": 16000, "kanallar": ["ben", "karsi"]}, open(os.path.join(SK, "tam.json"), "w"))  # kayıt sürüyor: henüz ses yok
SURUYOR = os.path.join(SK, "tam.json")
ay = os.path.join(T, "ayar.json"); json.dump({"alan": "Deneme", "ad": "Ayşe Deneme", "port": PORT, "uygulama": T, "proje": T, "ortak": T}, open(ay, "w"))
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_AYAR=ay, SUFLOR_TEST_BASLAT="1", SUFLOR_TEST_BILET_SN="4")
rp = subprocess.Popen([sys.executable, "-B", "relay.py", "--dir", canli, "--port", str(PORT)], cwd=T, stdout=open(os.path.join(T, "relay.log"), "w"), stderr=subprocess.STDOUT, env=env)
def anahtar(): return open(os.path.join(canli, "kart-anahtari.txt")).read().strip()
PANO = f"http://127.0.0.1:{PORT}"
def istek(yol, govde=None, anahtarli=True, koken=None, baslik=None):  # → (kod, başlıklar, gövde bayt)
    hd = dict(baslik or {})
    if anahtarli: hd["X-Suflor-Anahtar"] = anahtar()
    if koken: hd["Origin"] = koken
    if govde is not None: hd["Content-Type"] = "application/json"
    q = urllib.request.Request(PANO + yol, data=json.dumps(govde).encode() if govde is not None else None, method="POST" if govde is not None else "GET", headers=hd)
    try:
        with urllib.request.urlopen(q, timeout=20) as y: return y.status, dict(y.headers), y.read()
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), e.read()
def js(x):
    try: return json.loads(x[2])
    except ValueError: return {}
try:
    for _ in range(80):
        if "çalışıyor" in open(os.path.join(T, "relay.log"), encoding="utf-8").read(): break
        time.sleep(0.2)
    a0 = next((x for x in js(istek("/toplantilar")).get("toplantilar") or [] if x["id"] == A_ID), {})
    bak("liste: kaydı süren (tam.json'da bitiş yok) toplantının sesi yok sayılır", a0.get("ses") is False, a0)
    json.dump({"t0": TAM["t0"], "ornek_hizi": 16000, "kanallar": ["ben", "karsi"], "sn": 3.0, "bitis": TAM["t0"] + 3}, open(SURUYOR, "w"))
    ls = js(istek("/toplantilar")).get("toplantilar") or []
    a = next((x for x in ls if x["id"] == A_ID), {}); bb = next((x for x in ls if x["id"] == B_ID), {})
    bak("liste: yeni alanlar (ad, bas, süre, platform, satır, ekran, rapor, ses, proje)", a.get("ad") == "Depo toplantısı" and a.get("bas") == "2026-12-10T10:00" and a.get("sure_sn") == 31 * 60
        and a.get("platform") == "teams" and a.get("satir") == 5 and a.get("ekran") == 1 and a.get("rapor") is False and a.get("ses") is True and a.get("proje") is None, a)
    bak("liste: sessiz, ekransız toplantı; Meet platformu; eski alanlar duruyor", bb.get("ses") is False and bb.get("ekran") == 0 and bb.get("platform") == "meet" and "sure_dk" in bb and "kisiler" in bb, bb)
    bak("anahtarsız /toplantilar/rapor 401", istek("/toplantilar/rapor?id=" + A_ID, anahtarli=False)[0] == 401)
    e = js(istek("/toplantilar/rapor?id=" + A_ID))
    bak("rapor ucu: rapor.json yoksa eski görünüm (ekran, ses kaynağı)", e.get("ok") and e.get("tur") == "eski" and [x["n"] for x in e.get("ekranlar") or []] == [1]
        and e.get("ses", {}).get("var") is True and e.get("ses_durum") == "kaynak", e)
    bak("rapor ucu: yol kaçışı reddedilir", js(istek("/toplantilar/rapor?id=" + urllib.parse.quote("../ayar"))).get("ok") is False
        and js(istek("/toplantilar/rapor?id=" + urllib.parse.quote("2026-12-10-1000-a/../../x"))).get("ok") is False)
    bak("döküm ucu aynı davranış", len(js(istek("/toplantilar/dokum?id=" + A_ID)).get("satirlar") or []) == 6)
    bak("anahtarsız /toplanti-rapor 401", istek("/toplanti-rapor", {"id": A_ID, "taslak": TASLAK}, anahtarli=False)[0] == 401)
    y1 = js(istek("/toplanti-rapor", {"id": A_ID, "taslak": TASLAK}))
    rj = os.path.join(canli, "toplantilar", A_ID, "rapor.json")
    bak("/toplanti-rapor: ilk gönderim yeni, rapor.json yazıldı, uyarı döndü", y1.get("ok") and y1.get("yeni") is True and os.path.isfile(rj) and any("ekran 9" in x for x in y1.get("uyarilar") or []), y1)
    k = json.load(open(rj, encoding="utf-8")); k["proje"] = {"ad": "Elle seçilen", "klasor": None, "neden": None, "guven": None, "elle": True}
    k["isler"][0]["gonderim"] = {"hedef": "animsatici", "durum": "gonderildi", "id": "x1"}; json.dump(k, open(rj, "w", encoding="utf-8"), ensure_ascii=False)
    y2 = js(istek("/toplanti-rapor", {"id": A_ID, "taslak": dict(TASLAK, baslik="Depo toplantısı (düzeltildi)")}))
    k2 = json.load(open(rj, encoding="utf-8"))
    bak("/toplanti-rapor: tekrar gönderim güncellenir, yeni:false; elle proje ve gönderilmiş iş korunur", y2.get("ok") and y2.get("yeni") is False and k2["baslik"] == "Depo toplantısı (düzeltildi)"
        and k2["proje"]["ad"] == "Elle seçilen" and k2["isler"][0]["gonderim"]["durum"] == "gonderildi" and k2.get("ilk_kuruldu"), y2)
    bak("/toplanti-rapor: geçersiz id ve taslaksız istek reddedilir", js(istek("/toplanti-rapor", {"id": "../x", "taslak": {}})).get("ok") is False
        and js(istek("/toplanti-rapor", {"id": A_ID})).get("ok") is False and js(istek("/toplanti-rapor", {"id": "2026-12-01-0900-Yok", "taslak": {}})).get("ok") is False)
    r2 = js(istek("/toplantilar/rapor?id=" + A_ID)); a2 = next((x for x in js(istek("/toplantilar")).get("toplantilar") or [] if x["id"] == A_ID), {})
    bak("rapor ucu ve liste rapor.json'u gösteriyor", r2.get("tur") == "rapor" and len(r2.get("bolumler") or []) == 2 and a2.get("rapor") is True and a2.get("proje") == "Elle seçilen"
        and a2.get("ad") == "Depo toplantısı (düzeltildi)" and a2.get("sure_sn") == 1855, a2)
    # ses bileti ve ses ucu
    bak("ses-bilet: anahtarsız 401", istek("/toplantilar/ses-bilet", {"id": A_ID}, anahtarli=False, koken=PANO)[0] == 401)
    bak("ses-bilet: pano kökeni olmadan 403", istek("/toplantilar/ses-bilet", {"id": A_ID})[0] == 403)
    bak("ses-bilet: sesi olmayan toplantıya bilet yok; yol kaçışı reddedilir", js(istek("/toplantilar/ses-bilet", {"id": B_ID}, koken=PANO)).get("ok") is False
        and js(istek("/toplantilar/ses-bilet", {"id": "../" + A_ID}, koken=PANO)).get("ok") is False)
    def bilet(i=A_ID): return js(istek("/toplantilar/ses-bilet", {"id": i}, koken=PANO))
    bl = bilet(); BT = bl.get("bilet") or ""
    bak("ses-bilet: bilet ve adres", bl.get("ok") and len(BT) >= 24 and bl.get("url") == f"/toplantilar/ses?id={urllib.parse.quote(A_ID)}&b={BT}", bl)
    sy = lambda b, i=A_ID, **kw: istek(f"/toplantilar/ses?id={urllib.parse.quote(i)}&b={b}", anahtarli=False, **kw)
    ilk = sy(BT)
    bak("ses: ilk istek 202 (arka planda hazırlanıyor)", ilk[0] == 202 and json.loads(ilk[2]).get("hazirlaniyor") is True, ilk[0])
    m4a = os.path.join(canli, "toplantilar", A_ID, "toplanti.m4a")
    for _ in range(100):
        if os.path.isfile(m4a): break
        time.sleep(0.2)
    time.sleep(0.3)
    bak("tam_karistir: toplanti.m4a üretildi, geçici dosya kalmadı", os.path.isfile(m4a) and os.path.getsize(m4a) > 0
        and sorted(os.listdir(os.path.dirname(m4a))) == ["rapor.json", "toplanti.m4a", "zarf.json"] and sorted(os.listdir(SK)) == ["tam-ben.wav", "tam-karsi.wav", "tam.json"], os.listdir(os.path.dirname(m4a)))
    bi = subprocess.run(["afinfo", m4a], capture_output=True, text=True).stdout
    bak("tam_karistir: stereo AAC, süre uzun kanal kadar (~3 sn)", "2 ch" in bi and "aac" in bi and any(abs(float(x.split()[-2]) - 3.0) < 0.2 for x in bi.splitlines() if "estimated duration" in x), bi[:300])
    VERI = open(m4a, "rb").read(); N = len(VERI); BT = bilet()["bilet"]
    c = sy(BT, baslik={"Range": "bytes=0-99"})
    bak("ses: Range 0-99 → 206, Content-Range, Accept-Ranges, audio/mp4, 100 bayt", c[0] == 206 and c[1].get("Content-Range") == f"bytes 0-99/{N}" and c[1].get("Accept-Ranges") == "bytes"
        and c[1].get("Content-Type") == "audio/mp4" and c[2] == VERI[:100], (c[0], c[1].get("Content-Range")))
    c = sy(BT, baslik={"Range": "bytes=-50"})
    bak("ses: sondan 50 bayt → 206", c[0] == 206 and c[2] == VERI[-50:] and c[1].get("Content-Range") == f"bytes {N - 50}-{N - 1}/{N}")
    c = sy(BT, baslik={"Range": f"bytes=100-{N + 500}"})
    bak("ses: taşan son uç dosya sonuna kırpılır", c[0] == 206 and c[2] == VERI[100:])
    c = sy(BT, baslik={"Range": f"bytes={N}-"})
    bak("ses: karşılanamayan aralık 416 + Content-Range */boy", c[0] == 416 and c[1].get("Content-Range") == f"bytes */{N}")
    c = sy(BT)
    bak("ses: aralıksız istek 200, dosyanın tamamı", c[0] == 200 and c[2] == VERI and c[1].get("Accept-Ranges") == "bytes")
    bak("ses: yanlış bilet 403", sy("x" * 32)[0] == 403)
    bak("ses: başka toplantının adı, aynı bilet 403", sy(BT, B_ID)[0] == 403)
    bak("ses: yol kaçışı, aynı bilet 403", sy(BT, "../" + A_ID)[0] == 403)
    bak("ses: biletsiz ve anahtarsız 401", istek("/toplantilar/ses?id=" + A_ID, anahtarli=False)[0] == 401)
    bak("ses: anahtarla (bilet yok) okunur; anahtarla yol kaçışı 400", istek("/toplantilar/ses?id=" + A_ID, baslik={"Range": "bytes=0-9"})[0] == 206
        and istek("/toplantilar/ses?id=" + urllib.parse.quote("../x"))[0] == 400)
    bak("ses: bilet başka uçta geçmez", istek(f"/toplantilar/rapor?id={A_ID}&b={BT}", anahtarli=False)[0] == 401)
    time.sleep(4.5)
    bak("ses: bayat bilet 403", sy(BT, baslik={"Range": "bytes=0-9"})[0] == 403)
    bak("rapor ucu: ses hazır", js(istek("/toplantilar/rapor?id=" + A_ID)).get("ses_durum") == "hazir")
    # kayıt sonrası m4a'ya çevrilmiş kanal (ses_arsivi_tam_m4a): tam_karistir önce wav'a açar — bölüm dosyası küçük ad alanında
    import re, secrets, threading
    NS = {"re": re, "os": os, "sys": sys, "json": json, "time": time, "datetime": datetime, "threading": threading, "secrets": secrets, "BASE": os.path.join(T, "ns"),
          "KANIT_DIR": os.path.join(T, "ns", "kanit"), "_t": lambda a, b: a, "gecici_ad": lambda fp: f"{fp}.{os.getpid()}.tmp", "__file__": os.path.join(T, "relay.py")}
    exec(compile(open(os.path.join(KOD, "aktarici", "toplantilar.py"), encoding="utf-8").read(), "toplantilar.py", "exec"), NS)
    K2 = os.path.join(T, "ns", "ses", "2026-12-08-0900-M4a"); os.makedirs(K2); wav(os.path.join(K2, "tam-karsi.wav"), 1, 300); wav(os.path.join(T, "b.wav"), 2, 500)
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "32000", os.path.join(T, "b.wav"), os.path.join(K2, "tam-ben.m4a")], check=True, capture_output=True)
    hd = NS["tam_karistir"](K2); bi = subprocess.run(["afinfo", hd or "/yok"], capture_output=True, text=True).stdout
    bak("tam_karistir: m4a kanal açılıp karıştırıldı, hedef toplantilar/<id>/toplanti.m4a, geçici dosya yok", hd == os.path.join(T, "ns", "toplantilar", "2026-12-08-0900-M4a", "toplanti.m4a")
        and "2 ch" in bi and sorted(os.listdir(os.path.dirname(hd))) == ["toplanti.m4a", "zarf.json"] and sorted(os.listdir(K2)) == ["tam-ben.m4a", "tam-karsi.wav"], bi[:200])
    bak("tam_karistir: kaynaksız klasör None", NS["tam_karistir"](os.path.join(T, "ns", "ses", "yok")) is None)
    log = open(os.path.join(T, "relay.log"), encoding="utf-8").read()
    bak("günlükte bilet yok, hata yok; rapor ve ses satırı var", BT not in log and "Traceback" not in log and "RAPOR: yazıldı" in log and "RAPOR: güncellendi" in log and "TOPLANTI SESİ: hazır" in log,
        [l for l in log.splitlines() if "Traceback" in l or "Error" in l][:5])
finally:
    rp.terminate(); rp.wait(5); shutil.rmtree(T, ignore_errors=True)
print("toplantılar: ✓ hepsi geçti" if not hata else f"toplantılar: ✗ {len(hata)} kaldı")
sys.exit(1 if hata else 0)
