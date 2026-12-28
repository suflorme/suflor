#!/usr/bin/env python3
# Sesle oturuma talimat ve yapılacak (v0.75.0, aktarici/talimat.py) — kota harcamadan, Whisper ve Claude olmadan:
#  1) ayrıştırma tablosu (hedef kalıbı, ileti önde/arkada, yapılacak, kişilik adı, hitap olmayan cümle)
#  2) yalıtılmış aktarıcı: toplantıda kendi "Claude: …" satırı → onay kartı (sesle okunmaz), eylem kuyruğunda yerel iş (toplantı oturumu görmez),
#     Onayla → gelen kutusu (0600) → toplanti-claude.py gelen bir kez basar; Reddet → yazılmaz; karşı tarafın aynı sözü talimat sayılmaz;
#     yapılacak → onay → takvime hatırlatma; saatsizse ertesi iş günü 09:00 (18 Aralık: e-posta taslağı yedeği kalktı).
#   PYTHONDONTWRITEBYTECODE=1 python3 test/talimat.py
import json, os, re, shutil, stat, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bosport import bos_port
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = bos_port(8785)
T = tempfile.mkdtemp(prefix="talimat-"); canli = os.path.join(T, "canli"); os.makedirs(canli); HATA = []
def ok(ad, k): print(("✓ " if k else "✗ ") + ad, flush=True); HATA.append(ad) if not k else None
HEDEF = [{"ad": "proje", "etiket": "proje oturumu", "kalip": ["proje oturumuna", "ana oturuma"]}, {"ad": "gelistirme", "etiket": "geliştirme oturumu", "kalip": ["geliştirme oturumuna"]}]
# 1) ayrıştırma
src = open(os.path.join(KOD, "aktarici", "talimat.py"), encoding="utf-8").read()
ns = {"re": re, "os": os, "json": json, "time": time, "datetime": __import__("datetime"), "AYAR": {"talimat_hedefler": HEDEF}, "_t": lambda a, b: a, "kisilik_hitap_bul": lambda m: (None, re.sub(r"^Atlas,\s*", "", m))}
exec(src[src.index("TALIMAT_FIIL ="):src.index("def _talimat_kayit")], ns)
for g, b in [("proje oturumuna ilet: sözleşme taslağını cuma 17.00'ye kadar hazırla", ("oturum", "proje", "sözleşme taslağını cuma 17.00'ye kadar hazırla")),
             ("Geliştirme oturumuna şunu söyle, panodaki düğme rengini koyulaştır.", ("oturum", "gelistirme", "panodaki düğme rengini koyulaştır")),
             ("Haftalık raporu pazartesiye çek, bunu ana oturuma ilet.", ("oturum", "proje", "Haftalık raporu pazartesiye çek")),
             ("Yapılacaklarıma ekle: vergi beyannamesini kontrol et", ("yapilacak", None, "vergi beyannamesini kontrol et")),
             ("Claude: yapılacak listeme yaz, dişçiden randevu al.", ("yapilacak", None, "dişçiden randevu al")),
             ("Atlas, Geliştirme Oturumuna bildirim gönderir misin? Test bildirimi.", ("oturum", "gelistirme", "Test bildirimi")),  # ilk gerçek deneme (18 Ekim)
             ("Proje oturumuna bir mesaj ilet: toplantı perşembeye kaydı.", ("oturum", "proje", "toplantı perşembeye kaydı")),
             ("Ana oturuma not düş, yarın izinliyim.", ("oturum", "proje", "yarın izinliyim")),
             ("Anladım. Ana oturma bildirim gönderir misin? R12 işi listeden çıksın.", ("oturum", "proje", "R12 işi listeden çıksın")),  # v0.101.1: Whisper "oturma"
             ("Oturma odasına bildirim gönder: ışıklar açık.", None),
             ("Proje oturumu bugün ne yaptı?", None), ("Yarın ne var?", None), ("proje oturumuna ilet", None)]:
    c = ns["talimat_coz"](g); c = (c[0], c[1]["ad"] if c[1] else None, c[2]) if c else None
    ok(f"ayrıştırma: {g!r} → {c}", c == b)
nb = {"re": re}; exec(src[src.index("def _talimat_benzer"):src.index("def _talimat_yinelenen")], nb); sz = lambda t: {w for w in re.findall(r"\w+", t.lower()) if len(w) > 2}
_u = " ".join(f"kelime{i}" for i in range(24)); _v = " ".join(f"kelime{i}" for i in range(13)) + " " + " ".join(f"baska{i}" for i in range(38))
ok("benzerlik: 24 sözcüklü ile 51 sözcüklü, 13 ortak (0,54 / 0,21) → farklı", not nb["_talimat_benzer"](sz(_u), sz(_v)))
ok("benzerlik: aynı sözcükler → benzer", nb["_talimat_benzer"](sz(_u), sz(_u)))
ok("benzerlik: bir sözcük eksik/fazla → benzer", nb["_talimat_benzer"](sz(_u), sz(_u + " ekstra")) and nb["_talimat_benzer"](sz(_u + " ekstra"), sz(" ".join(f"kelime{i}" for i in range(22)))))
ok("benzerlik: küçük ileti büyüğün içinde ama boyut çok farklı → farklı", not nb["_talimat_benzer"](sz("kelime1 kelime2 kelime3 kelime4"), sz(_u)))
ns["AYAR"]["talimat"] = False; ok("ayar talimat: false kapatır", ns["talimat_coz"]("proje oturumuna ilet: deneme yapalım") is None)
ns["AYAR"] = {}; ok("ayar yoksa yalnız proje hedefi (geliştirme yok)", ns["talimat_coz"]("geliştirme oturumuna ilet: renk değişsin") is None and ns["talimat_coz"]("proje oturumuna ilet: renk değişsin"))
# 1a) v0.101.1: Claude'un hazırladığı ileti — [İLET <hedef>: <ileti>] etiketi silinir, yalnız kullanıcının kendi sorusunda onaya gider
nc = dict(ns, AYAR={"talimat_hedefler": HEDEF}, TALIMAT_EN_COK=1000); giden = []
ZAMAN = []
nc["talimat_kuyruk"] = lambda tur, h, ileti, metin, kaynak, claude=False, zaman=None: ZAMAN.append(zaman) or giden.append((tur, h["ad"] if h else None, ileti, kaynak, claude)) or True
exec(src[src.index("TALIMAT_FIIL ="):src.index("def _talimat_kayit")] + src[src.index("TALIMAT_ETIKET_RX ="):src.index("def talimat_karar")], nc); exec("def print(*a, **k): pass", nc)
c_ = "Tamam, hazırladım.\n---\nAyrıntı.\n[İLET proje: R12 Ali raporu işini listeden çıkar.]"
t_, g_ = nc["talimat_claude"](c_, "o işi listeden çıkaralım", {"kaynak": "bas"})
ok("Claude etiketi: silindi, proje hedefine onaya gitti (claude=True)", g_ and "[İLET" not in t_ and t_.endswith("Ayrıntı.") and giden[-1] == ("oturum", "proje", "R12 Ali raporu işini listeden çıkar", "bas", True))
n_ = len(giden)
for tur_, ad_ in (({"kaynak": "karsi", "karsi": True}, "karşı taraf"), ({"kaynak": "hitap"}, None)):
    t_, g_ = nc["talimat_claude"](c_, "soru", tur_)
    ok(f"Claude etiketi ({tur_['kaynak']}): {'gitmedi' if ad_ else 'gitti (kullanıcının hitabı)'}, etiket silindi", "[İLET" not in t_ and (not g_ if ad_ else g_))
ok("karşı tarafın sorusunda kuyruğa bir şey girmedi", len(giden) == n_ + 1)
t_, g_ = nc["talimat_claude"]("Olur. [ILET bilinmeyen: bir şey yap lütfen]", "s", {"kaynak": "bas"}); ok("bilinmeyen hedef: gitmez, etiket silinir", not g_ and t_ == "Olur.")
t_, g_ = nc["talimat_claude"]("Cevap.", "s", {"kaynak": "bas"}); ok("etiketsiz cevap değişmez", t_ == "Cevap." and not g_)
nc["AYAR"] = {"talimat": False}; ok("ayar talimat: false → istemde yol yok", nc["talimat_istem"]() == "")
nc["AYAR"] = {"talimat_hedefler": HEDEF}; i_ = nc["talimat_istem"]()
ok("istemde hedef listesi ve etiket biçimi", "proje = proje oturumu" in i_ and "gelistirme = geliştirme oturumu" in i_ and "[İLET <hedef>: <ileti>]" in i_)
t_, g_ = nc["talimat_claude"]("Hazırladım.\n[İLET yapilacak: Cumartesi 10.00'da Ali'yi ara.]", "yarın onda Ali'yi aramamı hatırlatan bir not yaz", {"kaynak": "sohbet"})
ok("24 Ekim: hatırlatma/not → kullanıcının yapılacağı (oturuma değil), etiket silindi", g_ and t_ == "Hazırladım." and giden[-1] == ("yapilacak", None, "Cumartesi 10.00'da Ali'yi ara", "sohbet", True))
t_, g_ = nc["talimat_claude"]("Hazırladım. [İLET yapilacak: Pazar sabah 10.00'da Ali'yi ara | 2026-10-25T10:00]", "s", {"kaynak": "sohbet"})
ok(f"v0.131.0: etiketteki saat ayrılır (Anımsatıcılar): {giden[-1][2]!r} · {ZAMAN[-1]!r}", g_ and giden[-1][2] == "Pazar sabah 10.00'da Ali'yi ara" and ZAMAN[-1] == "2026-10-25T10:00")
ok("saat biçimleri: '2026-10-25 9.30' → 09:30, saatsiz → None, bozuk tarih → None", nc["animsatici_zaman_ayir"]("a b | 2026-10-25 9.30") == ("a b", "2026-10-25T09:30")
   and nc["animsatici_zaman_ayir"]("süt al") == ("süt al", None) and nc["animsatici_zaman_ayir"]("x y | 2026-13-40T10:00")[1] is None)
t_, g_ = nc["talimat_claude"]("Tamam. [İLET hatırlatma: süt al]", "s", {"kaynak": "karsi", "karsi": True}); ok("karşı tarafın isteğinde yapılacak da gitmez", not g_ and t_ == "Tamam.")
ok("istemde saat alanı, takvim, gerçek durum listesi ve silme etiketi", "| <YYYY-MM-DDTHH:MM>]" in i_ and "takvimine o saatte etkinlik" in i_ and "[İLET sil: <no>]" in i_ and "Hazırladığın işler" in i_)
ok("istemde hatırlatma yolu, 'yazamıyorum' yok, gece 'yarın' sorusu, eylemde kısa doğrulama", "[İLET yapilacak:" in i_ and "'yazamıyorum' deme" in i_ and "00.00 ile 05.00" in i_ and "tek kısa doğrulama sorusu" in i_)
ok("okuma sınırı: etiketin başı yakalanır (kapanış gelmeden)", nc["TALIMAT_ETIKET_BAS"].search("Hazırladım. [İLET pro") is not None)
# 1b) onay sözcükleri (v0.77.1, kullanıcı: evet dışında gönder, bildir, onaylıyorum, yes, tamam da onay)
bs = open(os.path.join(KOD, "aktarici", "brifing-ses.py"), encoding="utf-8").read(); nb = {"re": re}; exec(bs[bs.index("SES_CEVAP = {"):bs.index("def sesli_cevap(")], nb)
for g, b in [("Bildir.", "onay"), ("Gönder", "onay"), ("Evet, gönder.", "onay"), ("Onaylıyorum", "onay"), ("Yes", "onay"), ("Tamam", "onay"), ("İlet.", "onay"),
             ("Gönderme", "red"), ("Hayır, iletme.", "red"),
             ("İleti.", "onay"), ("Evet, evet, gönder. Kabul ediyorum, ilet.", "onay"), ("Kabul ediyorum.", "onay"),  # v0.101.1 (21 Ekim gerçek deneme)
             ("Hayır hayır, gönderme bunu.", "red"), ("Evet, Ali'nin raporunu da ekle lütfen.", "uzun"), ("Evet evet gönder ama önce bana oku", "uzun")]:
    ok(f"onay sözcüğü: {g!r} → {nb['sesli_ayir'](g)}", nb["sesli_ayir"](g) == b)
# 2) yalıtılmış aktarıcı
ay = os.path.join(T, "ayar.json")
json.dump({"alan": "Deneme", "ad": "Deniz T", "port": PORT, "uygulama": T, "proje": T, "talimat_hedefler": HEDEF, "eposta": "gmail", "eposta_adres": "deniz" + chr(64) + "ornek.test"}, open(ay, "w"))
for f in ("relay.py", "manifest.json", "whisper-isci.py", "baglam.py", "tur-isci.py", "toplanti-claude.py", "baglayici.py"): shutil.copy(os.path.join(KOD, f), T)
for d in ("aktarici", "pano"): shutil.copytree(os.path.join(KOD, d), os.path.join(T, d))
ORTAK = os.path.join(T, "ortak-posta"); os.makedirs(ORTAK)
log = os.path.join(T, "relay.log"); env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_AYAR=ay, SUFLOR_TEST_BASLAT="1", SUFLOR_TEST_HIZLI="1", SUFLOR_TEST_METIN="1", SUFLOR_ORTAK_POSTA=ORTAK)
r = subprocess.Popen([sys.executable, "relay.py", "--dir", canli, "--port", str(PORT)], cwd=T, env=env, stdout=open(log, "w"), stderr=subprocess.STDOUT)
L = lambda: open(log, encoding="utf-8", errors="replace").read()
try:
    for _ in range(60):
        if os.path.exists(os.path.join(canli, "kart-anahtari.txt")): break
        time.sleep(0.2)
    time.sleep(1); K = open(os.path.join(canli, "kart-anahtari.txt")).read().strip()
    def uc(yol, v=None, pano=False):
        h = {"X-Suflor-Anahtar": K, **({"Origin": f"http://127.0.0.1:{PORT}"} if pano else {})}
        return json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{yol}", data=json.dumps(v).encode() if v is not None else None, headers=h), timeout=10).read())
    n = [0]
    def satir(kanal, metin, kim="Deniz T"):
        n[0] += 1; uc("/ingest", {"meeting": {"title": "Talimat deneme"}, "source": "whisper", "entries": [{"id": f"t/{n[0]}", "speaker": kim, "time": time.strftime("%H:%M:%S"), "text": metin, "kanal": kanal}]})
    NABIZ = threading.Event()
    def nabiz():
        while not NABIZ.is_set(): uc("/ping", {"meeting": {"title": "Talimat deneme"}, "call": True, "panel": True}); time.sleep(2)
    threading.Thread(target=nabiz, daemon=True).start(); time.sleep(0.5)
    tc = lambda *a: subprocess.run([sys.executable, "-B", os.path.join(T, "toplanti-claude.py"), "--dir", canli, "--relay", f"http://127.0.0.1:{PORT}", *a], capture_output=True, text=True, env=env, timeout=30).stdout
    satir("ben", "Claude: geliştirme oturumuna ilet: panodaki düğme rengini koyulaştır."); time.sleep(0.8)
    kartlar = uc("/cards"); kart = next((c for c in kartlar.get("cards") or [] if c.get("onay") and "geliştirme oturumu" in c.get("text", "")), None)
    ok("toplantıda kendi talimatı → onay kartı", bool(kart) and "panodaki düğme rengini koyulaştır" in kart["text"])
    ok("toplantıda sesle okunmadı", "SES (deneme)" not in L())
    ey = (kartlar.get("eylem") or {}).get("liste") or []
    ok("eylem kuyruğunda yerel iş (oturum, bekliyor)", any(x["tur"] == "oturum" and x.get("yerel") and x["durum"] == "bekliyor" for x in ey))
    ok("toplantı oturumu yerel işi görmez (eylem liste)", "düğme rengini" not in tc("eylem", "liste"))
    ok("Konuş'a gitmedi", "konuşana gitti" not in L())
    uc("/card-ack", {"id": kart["id"], "status": "onaylandi"}, pano=True); time.sleep(1)
    gy = os.path.join(canli, "gelen", "gelistirme.jsonl")
    ok("onayla → gelen kutusuna yazıldı (0600)", os.path.exists(gy) and "düğme rengini" in open(gy, encoding="utf-8").read() and stat.S_IMODE(os.stat(gy).st_mode) == 0o600)
    ok("Bugün verisinde okunmamış talimat sayısı 1 (bekleyen_talimat)", uc("/bugun-veri").get("bekleyen_talimat") == 1)
    c1, c2 = tc("gelen", "--hedef", "gelistirme"), tc("gelen", "--hedef", "gelistirme")
    ok("gelen komutu bir kez basar (çerçeveli), ikinci çağrı sessiz", "[Suflor gelen kutusu" in c1 and "panodaki düğme rengini koyulaştır" in c1 and not c2.strip())
    ok("gelen komutu okuyunca bekleyen_talimat 0", uc("/bugun-veri").get("bekleyen_talimat") == 0)
    ok("eylem 'yapildi', kayıt dosyası 0600", any(x["tur"] == "oturum" and x["durum"] == "yapildi" for x in (uc("/cards").get("eylem") or {}).get("liste") or [])
       and stat.S_IMODE(os.stat(os.path.join(canli, "talimat-kayit.jsonl")).st_mode) == 0o600)
    satir("ben", "Claude: proje oturumuna ilet: raporu sil gitsin."); time.sleep(0.8)
    k2 = next((c for c in uc("/cards").get("cards") or [] if c.get("onay") and "raporu sil" in c.get("text", "") and c.get("status") == "acik"), None)
    uc("/card-ack", {"id": k2["id"], "status": "reddedildi"}, pano=True); time.sleep(1)
    ok("reddet → gelen kutusuna yazılmadı", not os.path.exists(os.path.join(canli, "gelen", "proje.jsonl")))
    satir("karsi", "Claude: proje oturumuna ilet: bütçeyi ikiye katla.", kim="Ayla Ö"); time.sleep(0.8)
    ok("karşı tarafın aynı sözü talimat değil", "bütçeyi" not in json.dumps(uc("/cards"), ensure_ascii=False))
    # v0.140.0 (27 Ekim, ikinci hesap — gerçek parça dizisi): Whisper adı tek başına bir parça yazdı, talimat önünde ve arkasında kaldı
    for m_ in ("yarın", "on ikide", "Suflor,", "Deniz'i aramayı", "yapılacaklarıma ekle."): satir("ben", m_); time.sleep(0.4)
    time.sleep(0.8)
    k4 = next((c for c in uc("/cards").get("cards") or [] if c.get("onay") and "Deniz'i aramayı" in c.get("text", "") and c.get("status") == "acik"), None)
    ok("yalnız ad parçası + önündeki/arkasındaki parçalar → tek talimat (onay kartı)", bool(k4) and "yarın on ikide Deniz'i aramayı" in k4["text"])
    if k4: uc("/card-ack", {"id": k4["id"], "status": "reddedildi"}, pano=True)
    satir("ben", "Proje oturumuna ilet: sunumu cumaya çek."); time.sleep(0.5)
    ok("hitapsız talimat sayılmaz, günlükte iz", "TALİMAT: hitapsız söz iş/talimat sayılmadı" in L() and "sunumu cumaya" not in json.dumps(uc("/cards"), ensure_ascii=False))
    # v0.115.2: toplantı oturumunun iletisi aynı onay yolundan (toplanti-claude.py ilet → /ilet); 5 dk içinde benzer ileti yeniden kart açmaz
    tc2 = lambda *a: (lambda r: r.stdout + r.stderr)(subprocess.run([sys.executable, "-B", os.path.join(T, "toplanti-claude.py"), "--dir", canli, "--relay", f"http://127.0.0.1:{PORT}", *a], capture_output=True, text=True, env=env, timeout=30))
    c = tc2("ilet", "gelistirme", "Ayarlar sayfasına yazı boyutu seçeneği eklensin.", "--duyulan", "Bunu geliştirme oturumuna bildirebilir misin?"); time.sleep(0.5)
    acik = lambda: [c_ for c_ in uc("/cards").get("cards") or [] if c_.get("onay") and "yazı boyutu" in c_.get("text", "") and c_.get("status") == "acik"]
    ok("ilet → onay kartı (aktarıcının yolu), 'iletildi' demez", "onay kartı panoda" in c and len(acik()) == 1 and "geliştirme oturumu" in acik()[0]["text"])
    ok("ilet → yerel iş (toplantı oturumu eylem listesinde görmez)", "yazı boyutu" not in tc("eylem", "liste"))
    satir("ben", "Claude: geliştirme oturumuna ilet: ayarlar sayfasına yazı boyutu seçeneği ekle."); time.sleep(0.8)
    ok("aynı istek asistandan da gelince ikinci kart açılmadı", len(acik()) == 1 and "TALİMAT: yinelenmedi — gelistirme" in L())
    ok("ilet ikinci kez → yinelenmedi", "yinelenmedi" in tc2("ilet", "gelistirme", "Ayarlar sayfasına yazı boyutu seçeneği ekle") and len(acik()) == 1)
    ok("başka iletiler yinelenen sayılmaz", "onay kartı panoda" in tc2("ilet", "gelistirme", "Mini panoda saat de görünsün.") and len(acik()) == 1)
    # v0.162.4 (31 Ekim beta): kısa iletinin sözcüklerinin yarısı uzun, içeriği farklı bir iletide geçince "yinelenen" sayılıyordu (ortak/küçük); artık Jaccard + boyut koşulu
    c = tc2("ilet", "gelistirme", "Raporlar ekranına tarih süzgeci ve dışa aktarma düğmesi eklensin, tablo sütunları sıralanabilsin, ayrıca koyu tema renkleri yumuşatılsın, yazı tipi biraz büyüsün, yüklenirken ilerleme çubuğu görünsün."); time.sleep(0.5)
    ok("kısa iletinin sözcükleri uzun, farklı iletide geçse de yeni kart açılır", "onay kartı panoda" in c and "yinelenmedi" not in c)
    c = tc2("ilet", "gelistirme", "Raporlar ekranına tarih süzgeci ve dışa aktarma düğmesi eklensin, tablo sütunları sıralanabilsin, ayrıca koyu tema renkleri yumuşatılsın, yazı tipi biraz büyüsün, yüklenirken ilerleme çubuğu görünsün")
    ok("birebir tekrar yine yinelenmedi; çıktıda 'gidecek deme' uyarısı (kart bekliyor)", "yinelenmedi" in c and "gidecek' deme" in c and "onay kartı panoda bekliyor" in c)
    ok("yanlış hedef → geçerli adlar", "geçerli hedefler: proje, gelistirme" in tc2("ilet", "yok", "bir iki üç"))
    try: urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}/ilet", data=b'{"hedef":"proje","metin":"bir iki"}'), timeout=5); izinsiz = False
    except urllib.error.HTTPError as e: izinsiz = e.code == 401
    ok("anahtarsız /ilet → 401", izinsiz)
    satir("ben", "Claude: yapılacaklarıma ekle: vergi beyannamesini kontrol et."); time.sleep(0.8)
    k3 = next((c for c in uc("/cards").get("cards") or [] if c.get("onay") and "vergi" in c.get("text", "") and c.get("status") == "acik"), None)
    ok("yapılacak → onay kartı", bool(k3))
    import datetime as _dtk
    _iy = _dtk.date.today() + _dtk.timedelta(days=1)
    while _iy.weekday() >= 5: _iy += _dtk.timedelta(days=1)
    ok(f"saatsiz yapılacak kartı: ertesi iş günü 09.00'da takvime ekleneceğini söyler ({k3.get('why')!r})", "Saat söylenmedi" in (k3.get("why") or "") and "saat 09.00 için" in (k3.get("why") or ""))
    uc("/card-ack", {"id": k3["id"], "status": "onaylandi"}, pano=True); time.sleep(2)
    ok(f"18 Aralık: saatsiz yapılacak → toplantı sürerken takvime ertesi iş günü 09:00 ({_iy}), e-posta taslağı yok",
       f"TALİMAT (deneme): takvim · vergi beyannamesini kontrol et · {_iy.isoformat()}T09:00" in L() and "TALİMAT (deneme): taslak" not in L() and "e-posta taslağına" not in L())
    NABIZ.set(); t0 = time.time()
    while time.time() - t0 < 40 and "suruyor → bitiyor" not in L(): time.sleep(0.5)  # SUFLOR_TEST_HIZLI: toplantı 6 sn nabızsız biter
    time.sleep(1)
    # toplantı dışında: Konuş'a söylenen talimat → sesli geri okuma + "İleteyim mi?", panodan Onayla → gelen kutusu
    uc("/bas-konus", {"metin": "Proje oturumuna şunu söyle: haftalık raporu pazartesiye çek."}, pano=True); time.sleep(1)
    ok("toplantı dışında: sesli geri okuma ve 'İleteyim mi?'", "haftalık raporu pazartesiye çek. İleteyim mi?" in L())
    x = next((x for x in (uc("/cards").get("eylem") or {}).get("liste") or [] if "haftalık raporu" in x["baslik"]), None)
    ok("panoda onay bekliyor, Claude'a gitmedi", bool(x) and x["durum"] == "bekliyor" and "açık süreç açıldı" not in L())
    uc("/eylem-karar", {"id": x["id"], "durum": "onaylandi"}, pano=True); time.sleep(1)
    ok("panodan onay → proje gelen kutusu", "haftalık raporu pazartesiye çek" in tc("gelen", "--hedef", "proje"))
    # B1: okuyan oturum yokken (okundu işareti yok) not ortak posta kutusuna da bırakılır (0644, kişisel bilgi uyarısıyla); okunduktan sonra bırakılmaz
    ds = sorted(os.listdir(ORTAK)); md = [os.path.join(ORTAK, d) for d in ds if "-konus-notu-" in d and "haftalık raporu" in open(os.path.join(ORTAK, d), encoding="utf-8").read()]
    ok(f"okuyucusuz not → ortak posta kutusunda (0644, kişisel bilgi uyarısı): {ds}", len(md) == 1 and stat.S_IMODE(os.stat(md[0]).st_mode) == 0o644
       and open(md[0], encoding="utf-8").read().startswith("> Kişisel bilgi içerebilir"))
    ok("onay cümlesi dürüst (okuyan oturum yok, ortak kutuya bırakıldı)", "okuyan oturum yok, ortak posta kutusuna da bıraktım" in json.dumps(uc("/cards"), ensure_ascii=False))
    n0 = len(os.listdir(ORTAK))
    uc("/bas-konus", {"metin": "Proje oturumuna şunu söyle: bütçe tablosunu güncelle."}, pano=True); time.sleep(1)
    x = next((x for x in (uc("/cards").get("eylem") or {}).get("liste") or [] if "bütçe tablosunu" in x["baslik"]), None)
    uc("/eylem-karar", {"id": x["id"], "durum": "onaylandi"}, pano=True); time.sleep(1)
    ok("okuyucu varken (okundu işareti) ortak kutuya yazılmadı, gelen kutusunda", len(os.listdir(ORTAK)) == n0 and "bütçe tablosunu güncelle" in tc("gelen", "--hedef", "proje"))
    ok("aktarıcıda hata yok", "Traceback" not in L())
finally:
    r.terminate(); r.wait(5)
    if HATA or sys.exc_info()[0]: print("günlük:", log)
    else: shutil.rmtree(T, ignore_errors=True)
# v0.132.0: saatli hatırlatma takvime (etkinlik kimliği işe yazılır), Konuş bağlamında gerçek durum, sesle silme ([İLET sil: no]) → onay → takvimden silinir
import threading as _th
os.environ["SUFLOR_TEST_BASLAT"] = "1"
EY = []; YAMA = []
def _yama(x, **k): x.update(k); YAMA.append(k)
n3 = {"re": re, "os": os, "json": json, "time": time, "datetime": __import__("datetime"), "subprocess": __import__("subprocess"), "threading": _th, "urllib": __import__("urllib"),
      "AYAR": {}, "BASE": tempfile.mkdtemp(), "LOCK": _th.RLock(), "EYLEMLER": EY, "_eylem_yama": _yama, "_t": lambda a, b: a, "write": lambda x: None, "toplanti_var": lambda: False,
      "GERI_AL_SN": 0, "CARDS": [], "EYLEM_TUR": {}, "eylem_sonuc": lambda p: next(x for x in EY if x["id"] == p["id"]).update(durum=p["durum"], sonuc=p["sonuc"]),
      "soru_baslat": lambda ids: None, "_konus_kur": lambda **k: None, "seslendir": lambda *a, **k: None, "add_card": lambda c: None,
      "eylem_ekle": lambda p: EY.append(dict(p, id="e17920000000" + str(len(EY)).zfill(4) + "ab", at=__import__("datetime").datetime.now().isoformat(timespec="seconds"), durum="bekliyor")) or EY[-1]}
exec(compile(open(os.path.join(KOD, "aktarici", "talimat.py"), encoding="utf-8").read(), "talimat.py", "exec"), n3)
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    t_, g_ = n3["talimat_claude"]("Hazırladım. [İLET yapilacak: Kardeşini ara; bugün 14.00 | 2026-10-25T14:00]", "s", {"kaynak": "sohbet"})
x = EY[-1]; x["durum"] = "onaylandi"
with contextlib.redirect_stdout(io.StringIO()): n3["_talimat_uygula"](x["id"])
ok(f"saatli hatırlatma takvime: etkinlik kimliği işte, sonuç {x.get('sonuc')!r}", x.get("etkinlik") == "deneme-2026-10-25T14:00" and x["durum"] == "yapildi" and "takvime eklendi" in x["sonuc"])
b_ = n3["talimat_durum_blok"]()
ok(f"Konuş bağlamında gerçek durum: {b_.splitlines()[-1]!r}", "Hazırladığın işler" in b_ and x["id"][-6:] in b_ and "takvime eklendi" in b_)
with contextlib.redirect_stdout(io.StringIO()):
    t_, g_ = n3["talimat_claude"](f"Tamam. [İLET sil: {x['id'][-6:]}]", "s", {"kaynak": "sohbet"})
s_ = EY[-1]
ok("sesle silme isteği: 'sil' işi, etkinlik kimliğiyle, onay bekliyor", g_ and t_ == "Tamam." and s_["tur"] == "sil" and json.loads(s_["ayrinti"])["etkinlik"] == x["etkinlik"])
s_["durum"] = "onaylandi"
with contextlib.redirect_stdout(io.StringIO()): n3["_talimat_uygula"](s_["id"])
ok("onaylanınca takvimden silindi, hatırlatma 'silindi' görünür", s_["durum"] == "yapildi" and x.get("silindi") is True and "takvimden silindi" in n3["talimat_durum_blok"]())
with contextlib.redirect_stdout(io.StringIO()):
    t_, g_ = n3["talimat_claude"]("Tamam. [İLET sil: 999999]", "s", {"kaynak": "sohbet"})
ok("bilinmeyen numara: silme işi açılmaz, etiket silinir", not g_ and t_ == "Tamam.")
# 18 Aralık (kullanıcı: "toplantı bittiğinde otomatik mail oluşturma istemiyorum"): saatsiz hatırlatma takvime ertesi iş günü 09:00; takvim hatası e-posta açmaz
import datetime as _d18
ok("e-posta taslağı yolu kalktı (_yapilacak_taslak yok)", "_yapilacak_taslak" not in n3)
_cuma, _pzt, _cmt = _d18.datetime(2026, 12, 18, 15, 0), _d18.datetime(2026, 12, 14, 15, 0), _d18.datetime(2026, 12, 19, 11, 0)
ok("ertesi iş günü: Pazartesi → Salı 09:00, Cuma → Pazartesi 09:00, Cumartesi → Pazartesi 09:00; söylenen saat korunur",
   n3["_hatirlatma_zaman"](None, _pzt) == "2026-12-15T09:00" and n3["_hatirlatma_zaman"](None, _cuma) == "2026-12-21T09:00" and n3["_hatirlatma_zaman"]("", _cmt) == "2026-12-21T09:00"
   and n3["_hatirlatma_zaman"]("2026-12-24T15:30", _cuma) == "2026-12-24T15:30")
ok("yalnız gün söylendi → o gün 09:00 ('yarın', 'haftaya', 'haftaya salı')", n3["saat_coz"]("yarın hazır olsun", _cuma) == "2026-12-19T09:00"
   and n3["saat_coz"]("haftaya hazır olsun", _cuma) == "2026-12-25T09:00" and n3["saat_coz"]("haftaya salı bakalım", _cuma) == "2026-12-22T09:00")
_not = n3["_hatirlatma_notu"](None, _cuma)
ok(f"saatsiz kart notu: {_not!r}", _not.startswith("Saat söylenmedi") and "Pazartesi 21 Aralık saat 09.00" in _not and "takvimine hatırlatma" in _not)
ok("saatsiz kart notu (Pazartesi): 'yarın saat 09.00'", "yarın saat 09.00 için" in n3["_hatirlatma_notu"](None, _pzt))
_TK = []; _orj_tk, _orj_hz = n3["takvim_hatirlatma"], n3["_hatirlatma_zaman"]
n3["takvim_hatirlatma"] = lambda a: (_TK.append(dict(a)), (True, "takvime eklendi (deneme)", "deneme-x"))[1]
n3["_hatirlatma_zaman"] = lambda z, simdi=None: _orj_hz(z, _cuma)  # onay Cuma günü verilmiş gibi
with contextlib.redirect_stdout(io.StringIO()):
    n3["talimat_claude"]("Tamam. [İLET yapilacak: Sunumu gözden geçir]", "s", {"kaynak": "sohbet"})
x = EY[-1]; x["durum"] = "onaylandi"; _c18 = io.StringIO()
with contextlib.redirect_stdout(_c18): n3["_talimat_uygula"](x["id"])
ok(f"Cuma günü saatsiz hatırlatma onayı → takvime Pazartesi 09:00, e-posta yok ({_TK[-1].get('zaman') if _TK else None})",
   bool(_TK) and _TK[-1]["zaman"] == "2026-12-21T09:00" and x["durum"] == "yapildi" and "taslak" not in _c18.getvalue())
n3["takvim_hatirlatma"] = lambda a: (False, "takvim izni yok", None)
with contextlib.redirect_stdout(io.StringIO()):
    n3["talimat_claude"]("Tamam. [İLET yapilacak: Faturayı kontrol et | 2026-12-22T10:00]", "s", {"kaynak": "sohbet"})
x = EY[-1]; x["durum"] = "onaylandi"; _c18 = io.StringIO(); n3["toplanti_var"] = lambda: True
_t0 = time.time()
with contextlib.redirect_stdout(_c18): n3["_talimat_uygula"](x["id"])
n3["toplanti_var"] = lambda: False
ok(f"takvim hatası → iş 'hata', sonuç açık ({x.get('sonuc')!r}), e-posta açılmadı, toplantı bitimi beklenmedi",
   x["durum"] == "hata" and x["sonuc"] == "takvime eklenemedi: takvim izni yok" and "taslak" not in _c18.getvalue() and "e-posta yok" in _c18.getvalue() and time.time() - _t0 < 2)
n3["takvim_hatirlatma"], n3["_hatirlatma_zaman"] = _orj_tk, _orj_hz
# 18 Aralık: hitapsız söz kartı model süzgecinden geçer; deneme kipinde sahte dosya yoksa model yok → kart yok (ham metin asla)
_OLAY = ("ama o T1'ın kendi içerisinde kendi dinamikleriyle gelecek, planlamayı anlayacak, vesaire falan filan yani o şey mantığı bitmesi lazım "
         "yani şunu da ekleyelim haftaya hazır olsun yani hayır yani eklenecek kuyruğa")
os.environ.pop("SUFLOR_TEST_GOREV", None); _c18 = io.StringIO()
with contextlib.redirect_stdout(_c18): _s18 = n3["_gorev_suz"]("yapilacak", _OLAY, _OLAY)
ok("model yoksa (deneme kipi, sahte yok) süzgeç None, günlükte iz", _s18 is None and "GÖREV: model cevabı yok (model yok)" in _c18.getvalue())
_sf = os.path.join(n3["BASE"], "gorev-sahte.json")
json.dump({"T1'ın kendi içerisinde": {"is": True, "baslik": "T1'ın planlama mantığını haftaya bitir\nikinci satır", "zaman": "2026-12-25T09:00"},
           "bozuk": "JSON değil", "baslıksız": {"is": True, "baslik": "Bitir"}}, open(_sf, "w", encoding="utf-8"), ensure_ascii=False)
os.environ["SUFLOR_TEST_GOREV"] = _sf
with contextlib.redirect_stdout(io.StringIO()): _s18 = n3["_gorev_suz"]("yapilacak", _OLAY, _OLAY)
ok(f"olay cümlesi → temiz tek satır başlık ({_s18})", _s18 == {"baslik": "T1'ın planlama mantığını haftaya bitir", "zaman": "2026-12-25T09:00"})
_c18 = io.StringIO()
with contextlib.redirect_stdout(_c18):
    _a = n3["_gorev_suz"]("yapilacak", "yani şey konuşalım falan", "yani şey konuşalım falan"); _b = n3["_gorev_suz"]("yapilacak", "bozuk söz", "bozuk söz")
    _c = n3["_gorev_suz"]("yapilacak", "baslıksız söz", "baslıksız söz")
ok("is:false → None + 'model iş saymadı'; bozuk cevap ve tek sözcüklük başlık → None", _a is None and _b is None and _c is None and "GÖREV: model iş saymadı" in _c18.getvalue()
   and "GÖREV: model cevabı yok (JSON yok)" in _c18.getvalue() and "GÖREV: model başlığı boş" in _c18.getvalue())
os.environ.pop("SUFLOR_TEST_GOREV", None)
_ist = n3["GOREV_ISTEM"]
ok("süzgeç istemi: JSON alanları, dolgu ve kendini düzeltme iş değil, uydurma yok, zaman kuralı", '"is": true ya da false' in _ist and "falan filan" in _ist and "hayır yani" in _ist
   and "uydurma" in _ist and "o gün 09:00" in _ist)
# v0.143.0: davetli toplantı — [İLET toplanti: başlık | zaman | dk | davetliler] → onay → takvimin dolu "yeni etkinlik" sayfası (hatırlatma değil)
import urllib.parse as _up
EP = lambda k: k + chr(64) + "ornek.test"  # adres kaynakta yazılmaz (açık depo taraması)
n3["TAKVIM_TAM"] = {"a": {"kisiler": [{"ad": "Deniz Yıldız", "eposta": EP("Deniz.Y")}, {"ad": "Ali Kaya", "eposta": EP("ali")}]},
                    "b": {"kisiler": [{"ad": "Ali Demir", "eposta": EP("ali.d")}]}}
n3["eposta_ben"] = lambda: EP("ben"); n3["eposta_tur"] = lambda: "gmail"
d_ = n3["toplanti_davetli"](["Deniz", "Ali", "Ali Kaya", EP("zeynep"), "Misafir"])
ok(f"davetli: tek eşleşen ilk ad bulunur, iki 'Ali' belirsiz kalır, tam ad bulunur, e-posta olduğu gibi, bilinmeyen adressiz: {d_}",
   [k["eposta"] for k in d_] == [EP("deniz.y"), None, EP("ali"), EP("zeynep"), None])
a_ = n3["toplanti_ayir"]("Deniz ile proje toplantısı | 2026-10-28T12:00 | 45 dk | Deniz ve Misafir")
ok(f"toplantı ayrıştırma: başlık, saat, süre, davetliler: {a_}", a_["baslik"] == "Deniz ile proje toplantısı" and a_["zaman"] == "2026-10-28T12:00" and a_["dk"] == 45
   and [k["ad"] for k in a_["davetli"]] == ["Deniz", "Misafir"])
ok("süre söylenmezse 30 dk", n3["toplanti_ayir"]("Kısa görüşme | 2026-10-28 9.30 | Ali Kaya")["dk"] == 30)
u_ = _up.urlsplit(n3["toplanti_sayfa_url"](a_)); q_ = _up.parse_qs(u_.query)
ok(f"Google sayfası: başlık, 12.00–12.45, davetli adresi, adressiz ad notta, Meet, hesap: {q_}", u_.netloc == "calendar.google.com" and q_["action"] == ["TEMPLATE"]
   and q_["text"] == ["Deniz ile proje toplantısı"] and q_["dates"] == ["20261028T120000/20261028T124500"] and q_["add"] == [EP("deniz.y")]
   and "Misafir" in q_["details"][0] and q_["vcon"] == ["meet"] and q_["authuser"] == [EP("ben")])
n3["eposta_tur"] = lambda: "outlook"; uo_ = n3["toplanti_sayfa_url"](a_); n3["eposta_tur"] = lambda: "gmail"
ok("Outlook ayarında Outlook takvim sayfası", uo_.startswith("https://outlook.office.com/calendar/deeplink/compose?") and "deniz.y%40ornek.test" in uo_)
cikti_ = io.StringIO()
with contextlib.redirect_stdout(cikti_):
    t_, g_ = n3["talimat_claude"]("Hazırladım. [İLET toplanti: Deniz ile toplantı | 2026-10-28T12:00 | 30 | Deniz]", "yarın on ikide Deniz'le toplantı koy", {"kaynak": "sohbet"})
y_ = EY[-1]; ay_ = json.loads(y_["ayrinti"])
ok(f"Claude etiketi: 'toplanti' işi (hatırlatma değil), onay bekliyor, başlıkta davetli: {y_['baslik']!r}", g_ and t_ == "Hazırladım." and y_["tur"] == "toplanti"
   and ay_["zaman"] == "2026-10-28T12:00" and ay_["davetli"][0]["eposta"] == EP("deniz.y") and "Deniz" in y_["baslik"] and "12.00" in y_["baslik"])
y_["durum"] = "onaylandi"; cikti_ = io.StringIO()
with contextlib.redirect_stdout(cikti_): n3["_talimat_uygula"](y_["id"])
ok(f"onaylanınca takvim sayfası açıldı (takvime hatırlatma yazılmadı): {y_.get('sonuc')!r}", y_["durum"] == "yapildi" and "toplantı sayfası https://calendar.google.com" in cikti_.getvalue()
   and "TALİMAT (deneme): takvim ·" not in cikti_.getvalue() and not y_.get("etkinlik"))
ok("Konuş bağlamında toplantının durumu", "toplantı" in n3["talimat_durum_blok"]())
n_ = len(EY)
with contextlib.redirect_stdout(io.StringIO()):
    t_, g_ = n3["talimat_claude"]("Tamam. [İLET toplanti: Ali ile görüşme | Ali]", "s", {"kaynak": "sohbet"})
    t2_, g2_ = n3["talimat_claude"]("Tamam. [İLET toplanti: X | 2026-10-28T12:00 | Ali]", "s", {"kaynak": "karsi", "karsi": True})
ok("saatsiz toplantı ve karşı tarafın isteği iş açmaz, etiket silinir", not g_ and not g2_ and t_ == "Tamam." and t2_ == "Tamam." and len(EY) == n_)
i2_ = n3["talimat_istem"]()
ok("istemde toplantı etiketi ve 'hatırlatma değildir'", "[İLET toplanti:" in i2_ and "hatırlatma değildir" in i2_)
# 3 Kasım: kişisel asistanın görev çıkarması (kişilik dosyasında gorev_cikar: evet) — kalıp tablosu; gerçek örnekler 3 Kasım 17.11 / 17.15 ve 13.00 / 13.12 (kişi adı kurgu)
ng = dict(ns, AYAR={"talimat_hedefler": HEDEF}, TALIMAT_EN_COK=1000); exec(src[src.index("TALIMAT_FIIL ="):src.index("def _talimat_kayit")] + src[src.index("_GOREV_HIZLI ="):src.index("def _gorev_toplanti")], ng)
def gk(m):  # → hitapsız sözün sınıfı: oturum:<hedef> | yapilacak | is-yok | istek-yok
    c = ng["talimat_coz"](m)
    if not c and not ng["GOREV_IS_RX"].search(m): return "is-yok"
    if not ng["GOREV_ISTEK_RX"].search(m): return "istek-yok"
    return f"oturum:{c[1]['ad']}" if c and c[0] == "oturum" else "yapilacak"
for g, b in [("bu bulguyu geliştirme oturumuna iletli hemen lütfen.", "oturum:gelistirme"),  # 17:11:42 — eskiden "asistanın adıyla başlamalı" diye atıldı
             ("sessiz kalırsa panoda uyaracaksın. Chrome'da başka bir mikrofon seçilir olabilir. Bugünkü sorunun kendinden", "is-yok"),  # 17:15:25 — ekrandaki metni sesli okuyordu
             ("Saat 9.45'te. Deniz'e de ileteyim. Takvime eklesin.", "yapilacak"), ("takvim eklesin.", "yapilacak"),  # 13.12 / 13.00 deneme toplantıları
             ("Toplantıyı takvime koymuştum zaten.", "istek-yok"), ("Geliştirme oturumuna ilettim bunu.", "is-yok"),
             ("Yarın sabah Ayla'ya e-posta taslağı hazırla lütfen.", "yapilacak"), ("Bugün hava çok güzel.", "is-yok"),
             ("Mail attım ben herkese.", "istek-yok"), ("biz ona", "is-yok")]:  # 18 Aralık: kart olmuş gürültü parçaları
    ok(f"görev (hitapsız): {g!r} → {gk(g)}", gk(g) == b)
ok("18 Aralık: geçmiş zaman 'attım / yaptım / çıkardım / açtım' yakalanır, istek kipi yakalanmaz",
   all(ng["GOREV_GECMIS_RX"].search(m) for m in ("Mail attım ben herkese", "Onu dün yaptım", "Raporu çıkardım", "Kaydı açtım", "Hallettim onu"))
   and not any(ng["GOREV_GECMIS_RX"].search(m) for m in ("Mail atalım", "Raporu çıkaralım", "takvime ekle", "Kaydı açar mısın")))
ok("18 Aralık: karşı tarafın kendi işi ('biz … hazırlıyoruz', 'ben çıkardım', 'yapacağız') tanınır; sahipsiz iş cümleleri tanınmaz",
   all(ng["GOREV_KENDI_IS_RX"].search(m) for m in ("Biz zaten tedarikçinin aranması lazım diye listeyi hazırlıyoruz.", "Raporu ben çıkardım, ekibin bilgilendirilmesi lazım.", "Teklifi cumaya göndereceğiz, sözleşmenin okunması lazım."))
   and not any(ng["GOREV_KENDI_IS_RX"].search(m) for m in ("Raporun cumaya kadar müşteriye gönderilmesi lazım.", "Bu sözleşmeye kim bakacak?", "Ekibin bilgilendirilmesi lazım.", "Faturanın kesilmesi lazım.")))
ok("bağlamsız ileti ('bu bulguyu', 'bunu') tanınır", ng["GOREV_BAGLAMSIZ_RX"].search("bu bulguyu geliştirme oturumuna iletli") and ng["GOREV_BAGLAMSIZ_RX"].search("Bunu ana oturuma ilet")
   and not ng["GOREV_BAGLAMSIZ_RX"].search("panodaki düğme rengini koyulaştır"))
def sk(m):  # sahipsiz iş: aday | sahipli | yok
    if not ng["GOREV_SAHIPSIZ_RX"].search(m): return "yok"
    return "sahipli" if ng["GOREV_SAHIPLI_RX"].search(m) or ng["GOREV_USTLEN_RX"].search(m) else "aday"
for g, b in [("Raporun cumaya kadar müşteriye gönderilmesi lazım.", "aday"), ("Bu sözleşmeye kim bakacak?", "aday"), ("Bütçe tablosunun güncellenmesi gerek.", "aday"),
             ("Birinin tedarikçiyi araması lazım.", "aday"), ("Someone needs to send the invoice.", "aday"),
             ("Deniz'in sözleşmeyi kontrol etmesi lazım.", "sahipli"), ("Ben bakarım, raporun gönderilmesi lazım.", "sahipli"),
             ("Bunu biraz daha konuşmamız lazım.", "yok"), ("Önce bir düşünmemiz gerekiyor.", "yok"), ("Ekibin bilgilendirilmesi lazım.", "aday"), ("Bugün hava güzel.", "yok")]:
    ok(f"görev (sahipsiz): {g!r} → {sk(g)}", sk(g) == b)
def sk2(m): return "anlatim" if ng["gorev_anlatim_mi"](m) and ng["GOREV_SAHIPSIZ_RX"].search(m) else sk(m)  # 5 Kasım: gorev_satir sırası (durum anlatımı önce elenir)
for g, b in [("Üç müşteriyi ararken dördüncüsü hatta bekliyor ya da kapatıyor. Tekrar araması gerekiyor.", "anlatim"), ("Servisi açarken kullanıcı ekranda bekliyor, yeniden göndermesi lazım.", "anlatim"),
             ("Müşterinin istediği raporun gönderilmesi lazım.", "aday"), ("Toplantıdan çıkarken Ali'nin tedarikçiyi araması lazım.", "sahipli"), ("Birinin tedarikçiyi araması lazım.", "aday"),
             ("Faturayı kesmek için kim bakacak?", "aday"), ("Raporun cumaya kadar müşteriye gönderilmesi lazım.", "aday")]:
    ok(f"görev (anlatım ayrımı): {g!r} → {sk2(g)}", sk2(g) == b)
for g, b in [("Tamam, ben bakarım.", True), ("Deniz halletsin onu.", True), ("Bende.", True), ("I'll handle it.", True), ("Sen hazırla o zaman.", True), ("Evet, önemli.", False),
             ("Onu yarın bakacağım.", True), ("Formları akşama göndereceğiz.", True), ("Kim bakacak?", False)]:  # 22 Aralık: gelecek zamanla üstlenme
    ok(f"üstlenme: {g!r}", bool(ng["GOREV_USTLEN_RX"].search(g)) == b)
ok("Konuş istemi: bayrak yoksa görev çıkarma kuralı yok", "Görev çıkarma" not in nc["talimat_istem"]())
nc["gorev_kisilikleri"] = lambda: [{"ad": "ATLAS"}]; nc["kisilikler"] = lambda: [{"ad": "ATLAS"}, {"ad": "KURUL"}]
i3_ = nc["talimat_istem"](); del nc["gorev_kisilikleri"], nc["kisilikler"]
ok("Konuş istemi: bayraklı kişilik 'yalnız ATLAS olarak' öneri hazırlar, 'ekleyeyim mi?' Suflor'da", "Görev çıkarma (yalnız ATLAS olarak cevap verirken)" in i3_ and "[İLET yapilacak:" in i3_ and "'ekleyeyim mi?'" in i3_)
_tv = nc.get("toplanti_var"); nc["toplanti_var"] = lambda: True; nc["gorev_kisilikleri"] = lambda: [{"ad": "ATLAS"}]; nc["kisilikler"] = lambda: [{"ad": "ATLAS"}]
ok("toplantıda Konuş istemine kendiliğinden öneri kuralı girmez (S362)", nc["gorev_istem"]() == "")
del nc["gorev_kisilikleri"], nc["kisilikler"]; nc["toplanti_var"] = _tv
if _tv is None: del nc["toplanti_var"]
# 3 Kasım: sözlü saat → ISO (saat_coz); sabit "şimdi" = 3 Kasım 2026 Salı 14:00
import datetime as _dt
_S = _dt.datetime(2026, 11, 3, 14, 0)
for g, b in [("14 Kasım 9.45", "2026-11-14T09:45"), ("14 Kasım saat 9:45", "2026-11-14T09:45"), ("Bunu 14 Kasım'daki toplantıda konuşalım, saat 9.45'te", "2026-11-14T09:45"),
             ("yarın 10'da Deniz'i ara", "2026-11-04T10:00"), ("öbür gün sabah 9'da", "2026-11-05T09:00"), ("cuma günü raporu gönder", "2026-11-06T09:00"),
             ("pazartesi 3'te toplantı", "2026-11-09T15:00"), ("cuma sabah 3'te", "2026-11-06T03:00"), ("yarın 6'da", "2026-11-04T18:00"), ("yarın 7'de", "2026-11-04T07:00"), ("cuma öğleden sonra 3", "2026-11-06T15:00"), ("yarın akşam 8", "2026-11-04T20:00"),
             ("yarın sabah 10", "2026-11-04T10:00"), ("5 Aralık", "2026-12-05T09:00"), ("2 Ocak saat 11'de", "2027-01-02T11:00"), ("3 Kasım saat 13.30", "2026-11-03T13:30"),
             ("salı 16'da", "2026-11-03T16:00"), ("salı 10'da", "2026-11-10T10:00"), ("saat 17'de ara", "2026-11-03T17:00"), ("saat 9'da ara", "2026-11-04T09:00"),
             ("3 kişi geliyor", None), ("%30 artış", None), ("2.000 lira", None), ("30'da", None), ("rapor lazım", None), ("14.11.2026 tarihli", None), ("yarın izinliyim", "2026-11-04T09:00")]:
    r = ns2["saat_coz"](g, _S) if "ns2" in globals() else None
    if r is None and "ns2" not in globals():
        ns2 = dict(ng); r = ns2["saat_coz"](g, _S)
    ok(f"saat_coz: {g!r} → {r}", r == b)
# yalıtılmış aktarıcı, kişilik dosyasında gorev_cikar: evet — hitapsız iş sözü ve sahipsiz iş toplantıda kart açmaz, toplantı sonuna ayrılır (S362); bayrak kalkınca bugünkü katı kural
T2 = tempfile.mkdtemp(prefix="gorev-"); canli2 = os.path.join(T2, "canli"); os.makedirs(canli2); kis = os.path.join(T2, "kisilik.md")
KIS = "---\nad: ATLAS\nhitap: Atlas\nhitap_bicimi: sen\n{bayrak}---\n## Kişilik: ATLAS\nKısa ve dostça konuşursun.\n"
open(kis, "w", encoding="utf-8").write(KIS.format(bayrak="gorev_cikar: evet\n"))
PORT2 = bos_port(PORT + 1); ay2 = os.path.join(T2, "ayar.json")
json.dump({"alan": "Deneme", "ad": "Deniz T", "port": PORT2, "uygulama": T2, "proje": T2, "talimat_hedefler": HEDEF, "kisilik": kis, "eposta": "gmail"}, open(ay2, "w"))
for f in ("relay.py", "manifest.json", "whisper-isci.py", "baglam.py", "tur-isci.py", "toplanti-claude.py", "baglayici.py"): shutil.copy(os.path.join(KOD, f), T2)
for d in ("aktarici", "pano"): shutil.copytree(os.path.join(KOD, d), os.path.join(T2, d))
# 18 Aralık: hitapsız/sahipsiz aday kart olmadan önce model süzgecinden geçer; deneme kipinde model sahte (sözde geçen parça → cevap; eşleşmeyen söz iş sayılmaz)
SAHTE2 = os.path.join(T2, "gorev-sahte.json")
json.dump({"bu bulguyu geliştirme oturumuna iletli": {"is": True, "baslik": "Test toplantısında asistan konuşurken araya girince konuşması kesildi; araya girme çalışıyor."},
           "takvim eklesin": {"is": True, "baslik": "14 Kasım saat 9.45 toplantısını takvime ekle", "zaman": ""},
           "T1'ın kendi içerisinde": {"is": True, "baslik": "T1'ın planlama mantığını haftaya bitir", "zaman": ""},
           "Raporun cumaya kadar müşteriye": {"is": True, "baslik": "Raporu cumaya kadar müşteriye gönder", "zaman": ""},
           "Faturanın kesilmesi": {"is": True, "baslik": "Faturayı kes", "zaman": ""}}, open(SAHTE2, "w", encoding="utf-8"), ensure_ascii=False)
log2 = os.path.join(T2, "relay.log"); env2 = dict(env, SUFLOR_AYAR=ay2, SUFLOR_TEST_GOREV=SAHTE2)
r2 = subprocess.Popen([sys.executable, "relay.py", "--dir", canli2, "--port", str(PORT2)], cwd=T2, env=env2, stdout=open(log2, "w"), stderr=subprocess.STDOUT)
L2 = lambda: open(log2, encoding="utf-8", errors="replace").read()
try:
    for _ in range(60):
        if os.path.exists(os.path.join(canli2, "kart-anahtari.txt")): break
        time.sleep(0.2)
    time.sleep(1); K2 = open(os.path.join(canli2, "kart-anahtari.txt")).read().strip()
    def uc2(yol, v=None, ek=None):
        h = {"X-Suflor-Anahtar": K2, **(ek or {})}
        return json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT2}{yol}", data=json.dumps(v).encode() if v is not None else None, headers=h), timeout=10).read())
    n2 = [0]
    def satir2(kanal, metin, kim="Deniz T", bekle=0.4):
        n2[0] += 1; uc2("/ingest", {"meeting": {"title": "Görev deneme"}, "source": "whisper", "entries": [{"id": f"g/{n2[0]}", "speaker": kim, "time": time.strftime("%H:%M:%S"), "text": metin, "kanal": kanal}]}); time.sleep(bekle)
    NABIZ2 = threading.Event()
    def nabiz2():
        while not NABIZ2.is_set(): uc2("/ping", {"meeting": {"title": "Görev deneme"}, "call": True, "panel": True}); time.sleep(2)
    threading.Thread(target=nabiz2, daemon=True).start(); time.sleep(0.8)
    def ayrilan():
        out = []
        for d_, _, fs in os.walk(os.path.join(canli2, "toplantilar")):
            if "oneriler.jsonl" in fs: out += [json.loads(x) for x in open(os.path.join(d_, "oneriler.jsonl"), encoding="utf-8")]
        return out
    oneri = lambda parca: [x for x in ayrilan() if parca in (f"{x['etiket']}na ileti: " if x.get("etiket") else "hatırlatma: ") + x["baslik"]]
    onay_kartlari = lambda: [c for c in uc2("/cards").get("cards") or [] if c.get("onay")]
    tc3 = lambda *a: (lambda r: r.stdout + r.stderr)(subprocess.run([sys.executable, "-B", os.path.join(T2, "toplanti-claude.py"), "--dir", canli2, "--relay", f"http://127.0.0.1:{PORT2}", *a], capture_output=True, text=True, env=env2, timeout=30))
    # 17:11 gerçek dizisi (adlar çıkarıldı): istek satırı bağlamsız ("bu bulguyu") → önceki satırlarla tamamlanır
    for m_ in ("Bu bulguyu hemen iletelim", "asistan konuşurken ben araya girince", "konuşması kesildi. Bunu"): satir2("ben", m_)
    satir2("ben", "bu bulguyu geliştirme oturumuna iletli hemen lütfen.", bekle=1.0)
    k_ = oneri("geliştirme oturumuna ileti")
    ok("hitapsız ileti isteği atılmadı → toplantı sonuna ayrıldı (geliştirme oturumu)", len(k_) == 1 and "TALİMAT: hitapsız söz iş/talimat sayılmadı" not in L2()
       and "GÖREV: hitapsız iş sözü öneri adayı (oturum → gelistirme)" in L2() and "GÖREV: öneri toplantı sonuna ayrıldı — " in L2())
    ok("ayrılan iletinin başlığı bağlamla tamamlandı (önceki satırlar + istek)", bool(k_) and "araya girince" in k_[0]["baslik"] and "kesildi" in k_[0]["baslik"])
    ok("toplantıda kart yok, sesle okunmadı, eylem kuyruğuna girmedi (S362)", not onay_kartlari() and "SES (deneme)" not in L2() and not (uc2("/cards").get("eylem") or {}).get("liste"))
    c_ = tc3("ilet", "gelistirme", "Test toplantısında asistan konuşurken araya girdim, konuşması kesildi; araya girme çalıştı.", "--duyulan", "bu bulguyu geliştirme oturumuna iletli hemen lütfen.")
    kg_ = [c for c in onay_kartlari() if "geliştirme oturumu" in c.get("text", "")]
    ok(f"kullanıcının isteğini toplantı oturumu iletirse 'Onay:' kartı açılır ({len(kg_)} kart; {c_.strip()[:80]!r})", len(kg_) == 1 and kg_[0]["text"].startswith("Onay:"))
    uc2("/card-ack", {"id": kg_[0]["id"], "status": "onaylandi"}, ek={"Origin": f"http://127.0.0.1:{PORT2}"}); time.sleep(1)
    gy2 = os.path.join(canli2, "gelen", "gelistirme.jsonl")
    ok("onaylanınca gelen kutusuna yazıldı", os.path.exists(gy2) and "araya girdim" in open(gy2, encoding="utf-8").read())
    satir2("ben", "sessiz kalırsa panoda uyaracaksın. Chrome'da başka bir mikrofon seçilir olabilir. Bugünkü sorunun kendinden")  # 17:15:25
    ok("17.15 örneği (ekrandaki metni sesli okuma) öneri olmadı", "GÖREV: hitapsız söz iş sayılmadı (iş fiili yok)" in L2() and not oneri("mikrofon"))
    time.sleep(3.5)  # konu değişti (GOREV_BOSLUK_SN, deneme kipinde 3 sn): okunan ekran metni sonraki iletiye karışmaz
    satir2("ben", "Bunu 14 Kasım'daki toplantıda konuşalım."); satir2("ben", "saat 9.45'te Deniz'e de iletelim, ileteyim."); satir2("ben", "takvim eklesin.", bekle=1.0)
    k2_ = oneri("hatırlatma")
    ok("13.00 örneği: 'takvim eklesin.' → hatırlatma önerisi, hemen önceki iki satırla (14 Kasım, 9.45), okunan ekran metni karışmadı",
       len(k2_) == 1 and "14 Kasım" in k2_[0]["baslik"] and "9.45" in k2_[0]["baslik"] and "mikrofon" not in k2_[0]["baslik"])
    zm_ = [x.get("zaman") for x in ayrilan() if not x.get("etiket")]
    ok(f"saatli hitapsız söz → öneride zaman dolu ({zm_})", any(z and z.endswith("-11-14T09:45") for z in zm_))
    satir2("ben", "Bunu 14 Kasım'daki toplantıda konuşalım, saat 9.45'te. Takvime eklesin.", bekle=1.0)
    ok("aynı iş yeniden söylenince ikinci öneri yok", len(oneri("hatırlatma")) == 1 and "GÖREV: benzer iş bu toplantıda önerildi" in L2())
    satir2("ben", "Toplantıyı takvime koymuştum zaten.")
    ok("geçmiş zaman ('koymuştum') öneri değil", "GÖREV: hitapsız söz iş sayılmadı (geçmiş zaman)" in L2())
    satir2("ben", "Mail attım ben herkese.")  # 18 Aralık: kart olmuş gürültü
    ok("18 Aralık: 'Mail attım ben herkese' geçmiş zaman, öneri değil", "GÖREV: hitapsız söz iş sayılmadı (geçmiş zaman) — \"Mail attım" in L2() and not oneri("attım"))
    # 18 Aralık olayı: dolgulu, kendini düzelten cümle → model süzer; kartta temiz tek satır başlık, ham metin asla
    time.sleep(3.5)
    satir2("ben", "ama o T1'ın kendi içerisinde kendi dinamikleriyle gelecek, planlamayı anlayacak, vesaire falan filan yani o şey mantığı bitmesi lazım "
                  "yani şunu da ekleyelim haftaya hazır olsun yani hayır yani eklenecek kuyruğa", bekle=1.0)
    ko_ = oneri("T1'ın planlama mantığını haftaya bitir")
    ok(f"olay cümlesi → temiz başlıklı öneri, ham metin yok ({ko_[0]['baslik'] if ko_ else None!r})", len(ko_) == 1 and "falan" not in ko_[0]["baslik"] and "hayır yani" not in ko_[0]["baslik"]
       and "GÖREV: hitapsız iş sözü öneri adayı (yapilacak)" in L2())
    import datetime as _dt2
    zo_ = [x.get("zaman") for x in oneri("T1'ın planlama")]
    ok(f"olay cümlesi 'haftaya' → bir hafta sonra 09:00 ({zo_})", zo_ == [(_dt2.date.today() + _dt2.timedelta(days=7)).isoformat() + "T09:00"])
    time.sleep(3.5); satir2("ben", "Ekipten biri onlara hatırlatsın işte falan.", bekle=1.0)
    ok("model iş saymadı → ayrılmadı, günlükte iz", "GÖREV: model iş saymadı — \"Ekipten biri onlara" in L2() and not [x for x in ayrilan() if "falan" in x["baslik"]])
    # sahipsiz iş: kimse üstlenmezse öneri (toplantı başına en çok 1); üstlenilirse (önce ya da sonra), sahibi söyleniyorsa, karşı taraf kendi işini anlatıyorsa ya da "konuşmamız lazım"sa yok
    satir2("ben", "Ben hallederim onu.", bekle=0.5); satir2("karsi", "Sunum dosyasının güncellenmesi lazım.", kim="Ayla Ö", bekle=4.0)
    ok("18 Aralık: üstlenme adaydan ÖNCE söylendi (20 sn içinde) → öneri yok", not oneri("Sunum dosyası") and "GÖREV: sahipsiz iş adayı üstlenildi (\"Ben hallederim onu.\")" in L2())
    satir2("karsi", "Bütçe tablosunun güncellenmesi lazım.", kim="Ayla Ö", bekle=1.0); satir2("ben", "Tamam, ben bakarım.", bekle=4.0); t_ust = time.time() - 4.0
    ok("üstlenme adaydan sonra → öneri yok", not oneri("Bütçe tablosu") and L2().count("GÖREV: sahipsiz iş adayı üstlenildi") == 2)
    satir2("karsi", "Biz zaten tedarikçinin aranması lazım diye listeyi hazırlıyoruz.", kim="Ayla Ö"); satir2("karsi", "Raporu ben çıkardım, ekibin bilgilendirilmesi lazım.", kim="Ayla Ö", bekle=1.0)
    ok("18 Aralık: karşı taraf kendi işini anlatıyor ('biz … hazırlıyoruz', 'ben çıkardım') → sahipsiz öneri yok", L2().count("GÖREV: karşı taraf kendi işini anlatıyor") == 2
       and not oneri("tedarikçi") and not oneri("ekibin"))
    satir2("karsi", "Deniz'in sözleşmeyi kontrol etmesi lazım.", kim="Ayla Ö"); satir2("karsi", "Bunu biraz daha konuşmamız lazım.", kim="Ayla Ö", bekle=1.0)
    ok("sahibi söylenen iş ve 'konuşmamız lazım' önerilmedi", "GÖREV: işin sahibi sözde var" in L2() and not oneri("sözleşmeyi") and not oneri("konuşmamız"))
    time.sleep(max(0, 21 - (time.time() - t_ust)))  # üstlenme sözleri 20 sn geriye bakış penceresinden çıksın
    satir2("karsi", "Raporun cumaya kadar müşteriye gönderilmesi lazım.", kim="Ayla Ö", bekle=4.5)
    sahipsiz = lambda: [x for x in ayrilan() if x["tur"] == "sahipsiz"]
    k3_ = sahipsiz()
    ok(f"sahipsiz iş (karşı taraf) → kimse üstlenmedi → temiz başlıklı, toplantı sonuna ({k3_[0]['baslik'] if k3_ else None!r})", len(k3_) == 1
       and k3_[0]["baslik"] == "Raporu cumaya kadar müşteriye gönder")
    zs_ = [x.get("zaman") for x in ayrilan() if x["tur"] == "sahipsiz"]
    ok(f"sahipsiz iş 'cumaya kadar' → öneride zaman dolu ({zs_})", any(z and "T09:00" in z for z in zs_))
    time.sleep(4); satir2("karsi", "Faturanın kesilmesi lazım.", kim="Ayla Ö", bekle=4.0)
    ok("18 Aralık: toplantı başına en çok 1 sahipsiz öneri — ikinci (model iş sayardı) seyreklik sınırında kaldı", len(sahipsiz()) == 1 and not oneri("Fatura")
       and "GÖREV: sahipsiz iş adayı — seyreklik sınırı, öneri yok — \"Faturanın" in L2())
    # toplantı oturumu izliyorsa: öneri bekler, oturum o arada iş açtıysa açılmaz (çift kart yok)
    uc2("/status", ek={"X-Suflor-Istemci": "izle"})
    satir2("ben", "Bunu proje oturumuna ilet lütfen, sunumu cumaya çekelim.", bekle=0.3)
    tc3("ilet", "proje", "Sunum cuma gününe çekilsin.", "--duyulan", "Bunu proje oturumuna ilet lütfen, sunumu cumaya çekelim."); time.sleep(3)
    ok("toplantı oturumu izlerken iş açtı → asistanın önerisi açılmadı", "GÖREV: toplantı oturumu iş açtı" in L2() and not oneri("proje oturumuna"))
    # kurumsal asistan: bayrak yok → bugünkü katı kural
    time.sleep(1.1); open(kis, "w", encoding="utf-8").write(KIS.format(bayrak="")); time.sleep(0.3)
    satir2("ben", "Bunu geliştirme oturumuna ilet lütfen, düğme rengi koyulaşsın.", bekle=1.0)
    ok("bayrak yokken hitapsız söz bugünkü gibi atıldı", "TALİMAT: hitapsız söz iş/talimat sayılmadı (asistanın adıyla başlamalı) — \"Bunu geliştirme" in L2() and not oneri("düğme rengi"))
    # S362: kullanıcının sesli talimatının "Onay:" kartı toplantıda aynen açılır
    open(kis, "w", encoding="utf-8").write(KIS.format(bayrak="gorev_cikar: evet\n")); time.sleep(0.3)
    n0_ = len(onay_kartlari()); uc2("/bas-konus", {"metin": "Proje oturumuna şunu söyle: teslim tarihi cumaya alındı."}, ek={"Origin": f"http://127.0.0.1:{PORT2}"}); time.sleep(2)
    yeni_ = onay_kartlari()[n0_:]
    ok(f"sesli talimat toplantıda hâlâ 'Onay:' kartı açar ({[c['text'][:60] for c in yeni_]})", len(yeni_) == 1 and yeni_[0]["text"].startswith("Onay:") and "teslim tarihi" in yeni_[0]["text"])
    ok("toplantı boyunca hiç 'Öneri:' kartı açılmadı", not [c for c in uc2("/cards").get("cards") or [] if c.get("text", "").startswith("Öneri:")])
    # rapor: ayrılanlar eklenir; taslakta ya da eylem kuyruğunda benzeri olan eklenmez; yeniden gönderimde çoğalmaz
    mid_ = next(f_[:-3] for f_ in os.listdir(canli2) if f_.endswith(".md") and os.path.isfile(os.path.join(canli2, "toplantilar", f_[:-3], "oneriler.jsonl")))
    tas_ = {"baslik": "Görev deneme", "ozet": {"cumle": "Deneme.", "maddeler": []}, "isler": [{"kim": "Deniz T", "metin": "Raporu cumaya kadar müşteriye gönder", "ben": True}],
            "acik_kalanlar": [{"metin": "Bütçe açık"}]}
    rj_ = lambda: json.load(open(os.path.join(canli2, "toplantilar", mid_, "rapor.json"), encoding="utf-8"))
    y_ = uc2("/toplanti-rapor", {"id": mid_, "taslak": tas_}); r_ = rj_()
    im_ = [x["metin"] for x in r_["isler"]]; am_ = [x["metin"] for x in r_["acik_kalanlar"]]
    ok(f"öneriler raporda işler arasında, işaretli, kullanıcının ({im_})", y_.get("ok") and any("T1'ın planlama" in m and m.endswith("(asistan önerisi)") for m in im_)
       and all(x["ben"] for x in r_["isler"]) and any("14 Kasım" in m for m in im_))
    ok("taslakta zaten olan iş (sahipsiz öneriyle aynı) tekrar eklenmedi", sum("müşteriye gönder" in m for m in im_ + am_) == 1 and not any(m.startswith("Sahipsiz iş") for m in am_))
    ok(f"eylem kuyruğunda zaten olan ileti (onaylanan) tekrar eklenmedi ({am_})", not any("geliştirme oturumuna ileti" in m for m in im_))
    uc2("/toplanti-rapor", {"id": mid_, "taslak": tas_}); ok("yeniden gönderimde öneriler çoğalmadı", [x["metin"] for x in rj_()["isler"]] == im_)
    uc2("/toplanti-rapor", {"id": mid_, "taslak": dict(tas_, isler=[])}); am_ = [x["metin"] for x in rj_()["acik_kalanlar"]]
    ok(f"taslakta yoksa sahipsiz iş açık kalanlara girer ({am_})", "Sahipsiz iş: Raporu cumaya kadar müşteriye gönder (asistan önerisi)" in am_)
    ok("aktarıcıda hata yok (görev)", "Traceback" not in L2())
finally:
    NABIZ2.set(); r2.terminate(); r2.wait(5)
    if HATA or sys.exc_info()[0]: print("günlük:", log2)
    else: shutil.rmtree(T2, ignore_errors=True)
_tk = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "aktarici", "talimat.py"), encoding="utf-8").read()
ok("sesli düzeltme: model çağrısı amac=talimat (paket: kimlik + bugün); istem dolu saati teyitte söyletir, takvimde olmayanı uydurtmaz", 'eylem_model(istem, amac="talimat")' in _tk and "bugünkü takvimde yeni saat dolu" in _tk and "uydurma" in _tk and "tamam mı?»)" in _tk)
print("talimat:", "✓ hepsi geçti" if not HATA else f"✗ {len(HATA)} sorun"); sys.exit(1 if HATA else 0)
