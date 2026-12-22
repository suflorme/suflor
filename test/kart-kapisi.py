#!/usr/bin/env python3
# Kart kapısı (v0.272.0, aktarici/eylem.py kart_kapisi / sus_kontrol; 4–18 Aralık kart kalite ölçümü): yalıtılmış aktarıcı, uydurma adlar.
#  A) yineleme: son 10 dk'daki kartla kök örtüşmesi ≥ %60 → atlanır, tür fark etmez (NOT → NOT, SÖYLE → CEVAP); farklı kart açılır
#  B) soruya cevap (reply_to) hiç atlanmaz (aynı soru iki kez → iki cevap); açık duran yinelemesi kapanır (ozetlendi)
#  C) az önce söylendi: kullanıcı 15 sn içinde saati söylediyse "saat seçilecek" kartı, söylediğini ona söyleten SÖYLE atlanır; kendi sözünü kayda geçiren NOT kalır;
#     kart açıldıktan sonra kullanıcı saati söylerse kart bayatlar ve kapanır
#  D) SÜRE/Kapat: biri konuşurken (son satır < 3 sn) gelen kart sessizlik bekler; susunca görünür; konuşma sürerse en geç süre (testte 6 sn) dolunca görünür;
#     sessizken gelen Kapat kartı hemen görünür
#  E) onay sonucu kartı ("Hatırlatma … eklendi", tc kart --sonuc kN) ayrı kart açmaz; sonuç onay kartının yanında (kapalı kartlar listesi)
#  F) Roxie/Tazı "bulunamadı" kartı açılmaz, bulgulu Roxie kartı açılır
#  G) tc kart "kart atlandı" der; tc tazi konuşmacı etiketini firma saymaz; atlananlar canli/kart-kapisi.jsonl'de
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/kart-kapisi.py      (kaldı → çıkış 1)
import json, os, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bosport import bos_port

KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="suflor-kapi-"); PORT = bos_port(8794); URL = f"http://127.0.0.1:{PORT}"; SUS = 6
for f in ("relay.py", "manifest.json", "toplanti-claude.py", "baglayici.py", "baglam.py", "yapi.py"): shutil.copy(os.path.join(KOD, f), T)
shutil.copytree(os.path.join(KOD, "aktarici"), os.path.join(T, "aktarici"))
shutil.copytree(os.path.join(KOD, "pano"), os.path.join(T, "pano"))
canli = os.path.join(T, "canli"); os.makedirs(canli); os.makedirs(os.path.join(T, "proje"))
ay = os.path.join(T, "ayar.json")
json.dump({"alan": "Deneme", "ad": "Deniz T", "port": PORT, "uygulama": T, "proje": os.path.join(T, "proje"), "ortak": os.path.join(T, "yok"),
           "kart_tavan_sn": 0, "tazi": False}, open(ay, "w"))
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_AYAR=ay, SUFLOR_TEST_HIZLI="1", SUFLOR_TEST_SUS_SN=str(SUS))
r = subprocess.Popen([sys.executable, "relay.py", "--dir", canli, "--port", str(PORT)], cwd=T, stdout=open(os.path.join(T, "relay.log"), "w"),
                     stderr=subprocess.STDOUT, env=ENV)
def anahtar():
    try: return open(os.path.join(canli, "kart-anahtari.txt"), encoding="utf-8").read().strip()
    except OSError: return ""
def istek(yol, govde=None):
    q = urllib.request.Request(URL + yol, data=json.dumps(govde).encode() if govde is not None else None, method="POST" if govde is not None else "GET",
                               headers={"X-Suflor-Anahtar": anahtar()})
    try: return json.loads(urllib.request.urlopen(q, timeout=5).read())
    except urllib.error.HTTPError as e: return {"kod": e.code}
kart = lambda tur, metin, **k: istek("/card", dict({"kind": tur, "text": metin}, **k)).get("card") or {}
gorunen = lambda: [c["id"] for c in istek("/cards").get("cards", [])]
N = [0]
def satir(metin, kim="Deniz T"):  # kim "Deniz T" = kullanıcının kendi satırı
    N[0] += 1; istek("/ingest", {"meeting": {"title": "Kapı deneme"}, "source": "transcript", "entries": [{"id": f"t/{N[0]}", "speaker": kim, "time": "10:00", "text": metin}]})
def tc(*a): return subprocess.run([sys.executable, "toplanti-claude.py", "--dir", canli, "--relay", URL, *a], cwd=T, capture_output=True, text=True, env=ENV).stdout
hatalar = []
def kontrol(ad, kosul, ek=""):
    print(("✓ " if kosul else "✗ ") + ad + (f" — {ek}" if ek and not kosul else ""))
    if not kosul: hatalar.append(ad)
try:
    for _ in range(80):
        try: istek("/status"); break
        except Exception: time.sleep(0.1)
    istek("/ping", {"meeting": {"title": "Kapı deneme"}, "call": True, "panel": True, "rows": 1})
    satir("merhaba, başlayalım", "Ayşe Örnek")
    # A) yineleme
    a1 = kart("not", "Kayıtta destek@ ortak hesap sayılıyor, sahibi yazılı değil; kullanıcısı sorusu açık takipte")
    a2 = kart("not", "destek@ kayıtta ortak hesap sayılıyor; sahibi yazılı değil, kullanıcısı belirsiz")
    kontrol("A: aynı bilgi ikinci kez (NOT) atlanır", a1.get("id") and not a1.get("atlandi") and a2.get("atlandi") == "yineleme", str(a2))
    s1 = kart("soyle", "Ayrı mağaza mantıklı; ödeme, belge ve site adı aynı firmada olmalı. Kapanışta sahip ve tarih iste.")
    s2 = kart("cevap", "Yorum: ayrı mağaza mantıklı; ödeme, belge, site adı aynı firmada olmalı. Kapanışta sahip + tarih iste.")
    kontrol("A: aynı yorum SÖYLE sonra CEVAP (soruya bağlı değil) → CEVAP atlanır", s1.get("id") and s2.get("atlandi") == "yineleme", str(s2))
    a3 = kart("not", "Bütçe kalemi üçüncü çeyreğe kaydı; onay perşembe toplantısında")
    kontrol("A: farklı kart açılır", a3.get("id") and not a3.get("atlandi") and a3["id"] in gorunen())
    # B) gerçek cevap atlanmaz
    o1 = kart("soyle", "Lisans sayısı on iki; yenileme mart sonunda")
    q1 = istek("/ask", {"text": "lisans kaç tane?"}).get("question", {}).get("id")
    b1 = kart("cevap", "Lisans sayısı on iki; yenileme mart sonunda", reply_to=q1)
    q2 = istek("/ask", {"text": "lisans kaç tane?"}).get("question", {}).get("id")
    b2 = kart("cevap", "Lisans sayısı on iki; yenileme mart sonunda", reply_to=q2)
    g = gorunen()
    kontrol("B: soruya cevap yineleme olsa da açılır (iki kez sorulan soru → iki cevap)", b1.get("id") in g and b2.get("id") in g and not b1.get("atlandi") and not b2.get("atlandi"))
    kontrol("B: cevabın yinelediği açık SÖYLE kapandı", o1.get("id") not in g)
    # C) az önce söylendi
    satir("tamam, perşembe 14.30 yaparız eğitimi")
    T_SAAT = time.time()
    c1 = kart("not", "Ayşe perşembe 13.00–16.00 arası uygun dedi; eğitim için saat seçilecek.")
    kontrol("C: kullanıcı az önce saati söyledi → 'saat seçilecek' kartı atlanır", c1.get("atlandi", "").startswith("az önce söylendi"), str(c1))
    satir("depo sayımını cuma günü bitirelim")
    c2 = kart("soyle", "Depo sayımını cuma günü bitirelim de")
    c3 = kart("not", "Söz: depo sayımı cuma günü bitecek; sahibi sensin")
    kontrol("C: kullanıcının az önce dediğini ona söyleten SÖYLE atlanır", c2.get("atlandi") == "az önce söylendi", str(c2))
    kontrol("C: kullanıcının kendi sözünü kayda geçiren NOT kalır", c3.get("id") and not c3.get("atlandi"), str(c3))
    satir("teklif konusunu açalım", "Ayşe Örnek")
    c4 = kart("soyle", "Teklif konusunda indirim oranını sor")
    kontrol("C: karşı tarafın sözü 'az önce söylendi' sayılmaz", c4.get("id") and not c4.get("atlandi"), str(c4))
    # D) SÜRE/Kapat zamanlaması
    satir("şimdi raporun ikinci bölümüne geçiyorum", "Ayşe Örnek")
    d1 = kart("soyle", "Kapat: rapor sahibi, tarih ve sonraki adım")
    kontrol("D: konuşma sürerken gelen Kapat kartı beklemede (sus_t)", d1.get("sus_t") and d1["id"] not in gorunen(), str(d1))
    time.sleep(3.6)
    kontrol("D: konuşma susunca (≥ 3 sn) Kapat kartı görünür", d1["id"] in gorunen())
    satir("bir şey daha ekleyeyim", "Ayşe Örnek")
    out = tc("kart", "soyle", "Kalan 5 dk: bütçe kalemine geç", "--sure")
    kontrol("D: tc kart --sure 'SESSİZLİK BEKLİYOR' der", "SESSİZLİK BEKLİYOR" in out, out)
    d2 = next((json.loads(l) for l in reversed(open(os.path.join(canli, "kartlar.jsonl"), encoding="utf-8").read().splitlines()) if "Kalan 5 dk" in l and '"text"' in l), {})
    bas = time.time(); acildi = None
    while time.time() - bas < SUS + 4:
        satir(f"anlatmaya devam ediyorum {N[0]}", "Ayşe Örnek")
        if d2.get("id") in gorunen(): acildi = time.time() - bas; break
        time.sleep(1)
    kontrol(f"D: konuşma hiç susmazsa en geç süre ({SUS} sn) dolunca görünür ({acildi and round(acildi, 1)} sn)", acildi is not None and SUS - 1.5 <= acildi <= SUS + 2)
    time.sleep(3.5)
    d3 = kart("soyle", "Kapat: üç cümle özet, kimden ne, hangi tarih", sure=True)
    kontrol("D: sessizken gelen Kapat kartı hemen görünür", not d3.get("sus_t") and d3.get("id") in gorunen())
    # E) onay sonucu
    e1 = kart("soyle", "Öneri: hatırlatma — «tedarikçi listesini güncelle»", onay=True)
    istek("/card-ack", {"id": e1["id"], "status": "onaylandi"})
    e2 = kart("not", "Hatırlatma toplantı sonu kuyruğuna eklendi: tedarikçi listesini güncelle")
    kapali = istek("/cards").get("closed", [])
    kontrol("E: 'Hatırlatma … eklendi' sonuç kartı açılmaz", e2.get("atlandi") == "sonuç onay kartına yazıldı" and e2.get("sonuc_kart") == e1["id"], str(e2))
    kontrol("E: sonuç onay kartının yanında görünür (kapalı kartlar)", any(c["id"] == e1["id"] and "→ Hatırlatma toplantı sonu" in c["text"] for c in kapali), str(kapali))
    e3 = kart("soyle", "Kayda yazayım mı: sözleşme taslağı (sahip sen)", onay=True)
    istek("/card-ack", {"id": e3["id"], "status": "onaylandi"})
    out = tc("kart", "not", "Sözleşme taslağı işi açıldı (iş 12)", "--sonuc", e3["id"])
    kontrol("E: tc kart --sonuc kN: kart açılmaz, 'kart atlandı' der", "kart atlandı (sonuç onay kartına yazıldı" in out, out)
    kontrol("E: --sonuc metni o onay kartında", any(c["id"] == e3["id"] and "iş 12" in c["text"] for c in istek("/cards").get("closed", [])))
    # F) Roxie
    f1 = kart("not", "Roxie · web: Örnekhat Lojistik için açık kaynakta net firma kaydı bulunamadı (benzer adlar var). Doğrulanmadı.")
    f2 = kart("not", "Roxie · Tazı dosyası: Örnekköprü Yazılım için dosya yok; tarama başlatıldı")
    f3 = kart("not", "Roxie · web — Örnekdoğu Ajans: e-posta pazarlama ajansı, 2019 kuruluşlu; tek kaynak, doğrulanmadı")
    kontrol("F: Roxie 'bulunamadı' ve 'dosya yok' kartları açılmaz", f1.get("atlandi") == "dış kaynakta bulunamadı" and f2.get("atlandi") == "dış kaynakta bulunamadı", f"{f1} {f2}")
    kontrol("F: bulgulu Roxie kartı açılır", f3.get("id") and not f3.get("atlandi"))
    f4 = kart("not", "Roxie · Tazı: Örnekyol Danışmanlık aday kayıtta; 'kırmızı bulunmadı' denemez, tarama eksik")  # 22 Aralık: tırnak içi alıntı
    kontrol("F: tırnak içindeki 'bulunmadı' kartı elemez", f4.get("id") and not f4.get("atlandi"), f"{f4}")
    # C (sürer): kullanıcının saati söylediği satır 15 sn'den eski; kart açılır, sonra kullanıcı saati söyleyince bayatlar
    time.sleep(max(0, T_SAAT + 16 - time.time()))
    c5 = kart("not", "Ayşe salı sabah uygun dedi; görüşme için saat seçilecek.")
    g5 = c5.get("id") in gorunen()
    satir("salı 10.15 olsun o zaman")
    time.sleep(0.3)
    kontrol("C: kart açıldıktan sonra kullanıcı saati söyleyince kart bayatlar, kapanır", g5 and not c5.get("atlandi") and c5["id"] not in gorunen(), str(c5))
    # G) günlük, tc tazi konuşmacı etiketi
    kk = [json.loads(l) for l in open(os.path.join(canli, "kart-kapisi.jsonl"), encoding="utf-8")]
    kontrol(f"G: atlanan kartlar kart-kapisi.jsonl'de ({len(kk)})", len(kk) >= 8 and {"yineleme", "az önce söylendi", "dış kaynakta bulunamadı", "sonuç onay kartına yazıldı"} <= {x["neden"] for x in kk})
    kontrol("G: atlanan kart kartlar.jsonl'e kart olarak girmez", not any('"text"' in l and "destek@ kayıtta ortak hesap" in l for l in open(os.path.join(canli, "kartlar.jsonl"), encoding="utf-8")))
    kontrol("G: günlükte KART KAPISI satırı", "KART KAPISI: atlandı (yineleme)" in open(os.path.join(T, "relay.log"), encoding="utf-8").read())
    satir("merhaba herkese", "Örnekses Hat")
    out = tc("tazi", "örnekses hat")
    kontrol("G: tc tazi konuşmacı etiketini firma saymaz", "konuşmacı etiketi" in out, out)
finally:
    r.terminate()
    try: r.wait(5)
    except subprocess.TimeoutExpired: r.kill()
    shutil.rmtree(T, ignore_errors=True)
print("GEÇTİ" if not hatalar else f"KALDI: {len(hatalar)} — " + "; ".join(hatalar))
sys.exit(1 if hatalar else 0)
