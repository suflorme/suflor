#!/usr/bin/env python3
# Asistan kayıt yazar, her yazmada kullanıcının tek tık onayıyla (5 Kasım): asistan (kutu ya da Konuş) cevabın sonuna [KAYIT: {"komut", "arg", "neden"}] koyar;
# aktarıcı izin listesinden doğrular, panoda onay kartı açar; Onayla → aktarıcı yazar ve sonuç cevabın altına düşer; Reddet → yazılmaz.
# İzin listesi dışı komut/argüman/kimlik/özet adı → kart açılmaz; gizli kipte yazılmaz; turda en çok 5 öneri; aynı öneri yeniden sorulmaz; sesli cevapta etiket okunmaz.
# Brifing.app kayıt kipi (brifing.swift --kayit): asıl özet dosyası (izinli özet klasöründe) ve projenin kendi kayıt betiği (ayar kayit_komutu; kurgu betik) —
# imza/süre/tek kullanım, klasör sınırı, tam bir eşleşme, alt komut/bayrak izin listesi, kabuksuz argüman, zaman aşımı, ayar yokken kapalı (ikili doğrudan da çalıştırılır).
# Sahte "claude" (kota yok), Brifing.app açık süreç kipi (swiftc ile derlenir). aktarici/notlar.py (kayit_*), bas-konus.py (KAYIT_*) değişince koştur:
#   PYTHONDONTWRITEBYTECODE=1 python3 test/asistan-yazma.py      (kaldı → çıkış 1)
import hashlib, hmac, json, os, shutil, sqlite3, subprocess, sys, tempfile, time, urllib.request
os.environ.setdefault("SUFLOR_DEFTER", "1")  # Söküm 1: eski defter testi defteri açık sınar
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bosport import bos_port
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = bos_port(8793)
T = os.path.realpath(tempfile.mkdtemp(prefix="yazma-")); proje = os.path.join(T, "proje"); os.makedirs(proje); d = os.path.join(T, "canli"); os.makedirs(os.path.join(d, "ozetler"))
HATA = []
AT = chr(64)  # tarama düz e-posta görmesin
def ok(ad, k):
    print(("✓ " if k else "✗ ") + ad)
    if not k: HATA.append(ad)
try: _uyg = json.load(open(os.path.expanduser("~/Library/Application Support/Suflor/ayar.json"), encoding="utf-8")).get("uygulama")
except (OSError, ValueError): _uyg = None
kaynak = os.path.join(os.path.expanduser(_uyg or "~/Library/Application Support/Suflor"), "Suflor Brifing.app")
if not os.path.isdir(kaynak) or not shutil.which("swiftc"): sys.exit("atlandı: Brifing.app ya da swiftc yok")
app = os.path.join(T, "Suflor Brifing.app"); shutil.copytree(kaynak, app, symlinks=True)
subprocess.run(["swiftc", "-O", "-D", "SUFLOR_DENEME", "-o", os.path.join(app, "Contents/MacOS/SuflorBrifing"), os.path.join(KOD, "brifing.swift")], check=True, capture_output=True)
subprocess.run(["codesign", "-s", "-", "--force", "--deep", app], capture_output=True)
# Sahte claude: sorudaki "ETIKET:<json>" parçalarını [KAYIT: <json>] olarak cevabın sonuna koyar; istemde blok ve kural geldiyse söyler.
os.makedirs(os.path.join(T, "bin")); sahte = os.path.join(T, "bin", "claude")
open(sahte, "w").write('''#!/usr/bin/env python3
import json, re, sys, time
pr = lambda o: (sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\\n"), sys.stdout.flush())
n = 0
for l in sys.stdin:
    q = json.loads(l)["message"]["content"]; n += 1; soru = q.strip().splitlines()[-1]
    c = ["Onayına sundum."]
    c += [" Kural geldi." if "[Kayıt yazma]" in q else " Kural yok.", " Blok geldi." if "k1 · karar · teyit bekliyor" in q else " Blok yok."]
    c += [" Gizli sızdı." if "Gizli karar" in q else "", " Sonuç geldi." if "[Önerdiğin kayıtların sonucu" in q else ""]
    c += [" Proje kuralı." if "proje_kayit {alt: karar | olay | uyu" in q and "--kim" in q else ""]
    for e in re.findall(r"ETIKET:(\\{.*?\\})(?=\\s*ETIKET:|\\s*$)", soru): c.append("\\n[KAYIT: " + e + "]")
    for p in c: time.sleep(0.05); pr({"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": p}}})
    pr({"type": "result", "duration_api_ms": 100, "total_cost_usd": 0.01 * n, "num_turns": n, "usage": {"input_tokens": 5, "cache_read_input_tokens": 95}})
''')
os.chmod(sahte, 0o755)
for f in ("relay.py", "manifest.json", "toplanti-claude.py", "baglayici.py", "baglam.py", "whisper-isci.py", "yapi.py"): shutil.copy(os.path.join(KOD, f), T)
shutil.copytree(os.path.join(KOD, "aktarici"), os.path.join(T, "aktarici")); shutil.copytree(os.path.join(KOD, "pano"), os.path.join(T, "pano"))
# kayıtlar: açık toplantı A (k1 teyit bekliyor, k2 onaylı, s3 açık iş, q4 açık soru) ve gizli toplantı G (k5)
sys.path.insert(0, T); import yapi
from ortak_yol import ORTAK as ORTAK_YOL
A_, G_ = "2026-11-04-1000-Plan-Toplantisi", "2026-11-04-1500-Gizli-Toplanti"  # S236: adında "Deneme" geçen toplantı deneme sayılır, kayıtları blokta görünmez
c = yapi._db(d)
with c:
    for i, (top, tur, metin, sahip, durum) in enumerate([(A_, "karar", "Bütçe onaylandı (teyit bekliyor — örtük kabul)", None, "acik"), (A_, "karar", "Lansman ertelendi", None, "acik"),
                                                         (A_, "is", "Raporu hazırla", "Deniz T", "acik"), (A_, "soru", "Fiyat ne olacak?", None, "acik"), (G_ + ".md", "karar", "Gizli karar metni", None, "acik")], 1):
        c.execute("INSERT INTO kayit (id, toplanti, baslik, tarih, tur, sahip, metin, durum) VALUES (?,?,?,?,?,?,?,?)", (i, top if top.endswith(".md") else top + ".md", "Deneme toplantısı", "2026-11-04", tur, sahip, metin, durum))
c.close()
kopya = os.path.join(d, "ozetler", "deneme-ozeti.md"); open(kopya, "w", encoding="utf-8").write("# Deneme\n\nKararlar: Bütçe 120 bin TL olarak onaylandı.\n")
asil = os.path.join(T, "baska", "deneme-ozeti.md"); os.makedirs(os.path.dirname(asil)); open(asil, "w", encoding="utf-8").write("asıl dosya: Bütçe 120 bin TL\n")
B_ = "2026-11-04-1200-Ikinci-Toplanti"; gor = os.path.join(proje, "gorusmeler"); os.makedirs(gor)
kopyaB = os.path.join(d, "ozetler", "ikinci-ozeti.md"); open(kopyaB, "w", encoding="utf-8").write("# İkinci\n\nTeslim tarihi 12 Kasım.\n")
asilB = os.path.join(gor, "ikinci-ozeti.md"); open(asilB, "w", encoding="utf-8").write("# İkinci (asıl)\n\nTeslim tarihi 12 Kasım.\n")
# kurgu proje kayıt betiği: argümanlarını olduğu gibi kaydeder; "uyu" alt komutu zaman aşımına düşer
betik = os.path.join(proje, "araclar", "kayit.py"); os.makedirs(os.path.dirname(betik)); IZ = os.path.join(T, "betik-iz.jsonl")
open(betik, "w").write(f"import json, sys, time\nopen({IZ!r}, 'a').write(json.dumps(sys.argv[1:], ensure_ascii=False) + '\\n')\n"
                       "if 'uyu' in sys.argv: time.sleep(20)\nprint('karar #7 yazıldı')\n")
def iz(): return [json.loads(l) for l in open(IZ, encoding="utf-8")] if os.path.exists(IZ) else []
open(os.path.join(d, "son-toplantilar.jsonl"), "w", encoding="utf-8").write(
    json.dumps({"id": "s1", "at": "2026-11-04T11:00:00", "dosya": A_ + ".md", "baslik": "Deneme toplantısı", "ozet": asil, "kopya": kopya}) + "\n" +
    json.dumps({"id": "s2", "at": "2026-11-04T16:00:00", "dosya": G_ + ".md", "baslik": "Gizli", "ozet": kopya, "kopya": kopya, "gizli": True}) + "\n" +
    json.dumps({"id": "s3", "at": "2026-11-04T13:00:00", "dosya": B_ + ".md", "baslik": "İkinci toplantı", "ozet": asilB, "kopya": kopyaB}) + "\n")
AYAR_PK = {"kayit_komutu": ["/usr/bin/python3", betik, "--yazan", "toplanti"], "kayit_alt_komutlar": ["karar", "olay", "uyu"], "kayit_bayraklar": ["--kim"], "kayit_sure_sn": 2}
yol = os.path.join(T, "ayar.json"); json.dump({**AYAR_PK, "alan": "Deneme", "ad": "Deniz T", "port": PORT, "uygulama": T, "proje": proje, "ortak": ORTAK_YOL,
    "claude": sahte, "konus_zaman_asimi_sn": 0, "konus_bekle_sn": 0, "konus_ara_sn": 0, "konus_on_ac": False, "pocket_python": "/yok/python", "pocket_hf": "/yok"}, open(yol, "w"))
json.dump({"adlar": {"ayse ornek": {"ad": "Ayşe Örnek", "eposta": "ayse.ornek" + chr(64) + "firma.test", "kaynak": "elle", "guven": 1.0}}}, open(os.path.join(d, "kimlik.json"), "w"))  # kurgu kişi (ata)
P = None
def db(sql): c = sqlite3.connect(os.path.join(d, "karar-grafi.sqlite")); r = c.execute(sql).fetchall(); c.close(); return r
class Uc:
    def __init__(s, port, anahtar): s.port, s.h = port, {"X-Suflor-Anahtar": anahtar, "Origin": f"http://127.0.0.1:{port}"}
    def post(s, yol, v): return json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.port}{yol}", data=json.dumps(v).encode(), headers=s.h), timeout=20).read())
    def status(s): return json.loads(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.port}/status", headers=s.h), timeout=10).read())
    def kartlar(s): return [k for k in s.status().get("cards") or [] if k.get("izin") == "kayit" and k.get("status") == "acik"]
    def bekle(s, parca, sn=40):
        t0 = time.time()
        while time.time() - t0 < sn:
            k = s.status()["konus"]
            if parca in (k.get("soru") or "") and k["durum"] in ("hazir", "hata"): return k
            time.sleep(0.25)
        return s.status()["konus"]
    def cevap_bekle(s, parca, sn=10):
        t0 = time.time()
        while time.time() - t0 < sn:
            k = s.status()["konus"]
            if parca in (k.get("cevap") or ""): return k
            time.sleep(0.2)
        return s.status()["konus"]
def E(_k, **arg): return "ETIKET:" + json.dumps({"komut": _k, "arg": arg, "neden": "Kullanıcı istedi"}, ensure_ascii=False)
try:
    P = subprocess.Popen([sys.executable, "relay.py", "--dir", d, "--port", str(PORT)], cwd=T, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_AYAR=yol, SUFLOR_TEST_BASLAT="1", SUFLOR_TEST_KULAKLIK="0", SUFLOR_TEST_METIN="1"),
                         stdout=open(os.path.join(T, "relay.log"), "w"), stderr=subprocess.STDOUT)
    for _ in range(60):
        if os.path.exists(os.path.join(d, "kart-anahtari.txt")): break
        time.sleep(0.2)
    time.sleep(1); u = Uc(PORT, open(os.path.join(d, "kart-anahtari.txt")).read().strip()); log = lambda: open(os.path.join(T, "relay.log"), encoding="utf-8").read()
    # 1) kutu: kararı onayla → kart → Onayla → yazılır
    u.post("/girdi", {"text": "k1 kararını onayla " + E("karar_onayla", id="k1")}); k = u.bekle("k1 kararını")
    kr = u.kartlar()
    if os.environ.get("HATA_AYIKLA"): print(k, "\n", log()[-3000:])
    ok("istemde kayıt kuralı ve kimlikli kayıt bloğu var; gizli toplantının kaydı blokta yok", "Kural geldi" in (k.get("cevap") or "") and "Blok geldi" in k.get("cevap", "") and "Gizli sızdı" not in k.get("cevap", ""))
    ok("proje kayıt betiği ayarlı: kuralda izinli alt komutlar ve bayraklar", "Proje kuralı" in (k.get("cevap") or ""))
    ok("öneri panoda tek onay kartı açtı (metinde neden ve ne yazılacağı); etiket cevapta görünmez", len(kr) == 1 and "Kayda yazayım mı?" in kr[0]["text"] and "Kullanıcı istedi" in kr[0]["text"] and "Bütçe onaylandı" in kr[0]["text"]
       and "[KAYIT" not in k.get("cevap", "") and "Onayını bekliyor: 1" in k.get("cevap", ""))
    ok("onaydan önce yazılmadı", db("SELECT onay FROM kayit WHERE id = 1")[0][0] == "bekliyor")  # ortak katman: teyit metinde değil onay alanında
    u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); k = u.cevap_bekle("Yazıldı")
    ok("Onayla → karar onaylandı (teyit eki kalktı), cevabın altına «Yazıldı» düştü", db("SELECT metin, onay FROM kayit WHERE id = 1")[0] == ("Bütçe onaylandı", "onaylandi") and "✓ Yazıldı" in (k.get("cevap") or ""))
    # 2) Konuş (bas): iş yapıldı → Reddet → yazılmaz; sonraki turda asistana sonuç bildirilir; sesli okunan kısımda etiket yok
    time.sleep(0.5); u.post("/bas-konus", {"metin": "s3 işini yapıldı işaretle " + E("is_durum", id="s3", durum="yapildi")}); k = u.bekle("s3 işini")
    kr = u.kartlar()
    ok("Konuş turunda da kart açıldı; sesli okunan metinde etiket yok", len(kr) == 1 and "Raporu hazırla" in kr[0]["text"] and not any("KAYIT" in l and "SES" in l for l in log().splitlines()))
    u.post("/card-ack", {"id": kr[0]["id"], "status": "reddedildi"}); k = u.cevap_bekle("Yazılmadı")
    ok("Reddet → iş açık kaldı, cevapta «Yazılmadı (reddettin)»", db("SELECT durum FROM kayit WHERE id = 3")[0][0] == "acik" and "reddettin" in (k.get("cevap") or ""))
    time.sleep(0.5); u.post("/girdi", {"text": "teşekkürler"}); k = u.bekle("teşekkürler")
    ok("sonraki turda asistana önceki önerinin sonucu gider", "Sonuç geldi" in (k.get("cevap") or ""))
    time.sleep(0.5); u.post("/bas-konus", {"metin": "bugün hava nasıl"}); k = u.bekle("hava nasıl")
    ok("kayıt konusu geçmeyen Konuş turunda kural ve blok eklenmez", "Kural yok" in (k.get("cevap") or "") and "Blok yok" in k.get("cevap", ""))
    # 3) aynı öneri yeniden sorulmaz
    time.sleep(0.5); u.post("/girdi", {"text": "yine s3 işini yapıldı işaretle " + E("is_durum", id="s3", durum="yapildi")}); k = u.bekle("yine s3")
    ok("aynı öneri yarım saat içinde yeniden sorulmaz (kart yok, cevapta söylenir)", not u.kartlar() and "az önce soruldu" in (k.get("cevap") or ""))
    # 4) izin listesi dışı: komut, ek argüman, gizli toplantının kaydı, yol kaçışı, biçim bozuk → kart yok
    time.sleep(0.5)
    u.post("/girdi", {"text": "kötü öneriler kaydı " + " ".join([E("dosya_sil", yol="/etc/hosts"), E("karar_onayla", id="k1", komut="rm -rf"), E("karar_duzelt", id="k5", metin="sızdır"),
                                                        E("ozet_duzelt", ozet="../../../etc/passwd", eski="a", yeni="b"), E("is_durum", id="s3; rm", durum="yapildi"), E("is_ekle", metin=["liste"])]) + " ETIKET:{bozuk}"})
    k = u.bekle("kötü öneriler")
    ok("izin listesi dışı komut/argüman/kimlik/yol: kart açılmadı, her biri cevapta «sunulmadı»", not u.kartlar() and (k.get("cevap") or "").count("sunulmadı") == 6 and "anlaşılmadı" in k.get("cevap", ""))
    ok("gizli toplantının kararı değişmedi", db("SELECT metin FROM kayit WHERE id = 5")[0][0] == "Gizli karar metni")
    # 5) özet düzeltmesi: panodaki kopya; asıl dosya izinli özet klasörü dışında → dokunulmaz
    time.sleep(0.5); u.post("/girdi", {"text": "özette tutarı düzelt " + E("ozet_duzelt", ozet=A_, eski="120 bin TL", yeni="125 bin TL")}); k = u.bekle("tutarı düzelt")
    kr = u.kartlar(); ok("özet düzeltme kartı", len(kr) == 1 and "120 bin TL" in kr[0]["text"] and "125 bin TL" in kr[0]["text"])
    if kr: u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); k = u.cevap_bekle("Yazıldı")
    ok("Onayla → panodaki kopya düzeldi; izinli klasör dışındaki asıl dosyaya dokunulmadı ve söylendi", "125 bin TL" in open(kopya, encoding="utf-8").read() and "120 bin TL" in open(asil, encoding="utf-8").read() and "yalnız panodaki kopya" in (k.get("cevap") or ""))
    # 6) iş ekleme + karar düzeltme + soru kapatma birlikte; tur başı sınır (7 öneri → 5 kart)
    time.sleep(0.5)
    et = [E("is_ekle", metin="Teklifi gönder", kim="Ali", tarih="2026-11-10", toplanti=A_), E("karar_duzelt", id="k2", metin="Lansman bir ay ertelendi"), E("soru_kapat", id="q4")] + \
         [E("is_ekle", metin=f"Ek iş {i}") for i in range(4)]
    u.post("/girdi", {"text": "toplu kayıt " + " ".join(et)}); k = u.bekle("toplu kayıt"); kr = u.kartlar()
    ok("turda en çok 5 öneri sunulur, kalanı için cevapta not", len(kr) == 5 and "en çok 5" in (k.get("cevap") or ""))
    for x in kr[:3]: u.post("/card-ack", {"id": x["id"], "status": "onaylandi"})
    for x in kr[3:]: u.post("/card-ack", {"id": x["id"], "status": "reddedildi"})
    time.sleep(1.5)
    ok("onaylanan üçü yazıldı (yeni iş sahip/vade/toplantıyla, karar metni, soru kapandı), reddedilen ikisi yok",
       db("SELECT sahip, son_tarih, toplanti FROM kayit WHERE metin = 'Teklifi gönder'") == [("Ali", "2026-11-10", A_ + ".md")] and db("SELECT metin FROM kayit WHERE id = 2")[0][0] == "Lansman bir ay ertelendi"
       and db("SELECT durum FROM kayit WHERE id = 4")[0][0] == "cevaplandi" and not db("SELECT id FROM kayit WHERE metin LIKE 'Ek iş%'"))
    # 7) gizli kip: onay beklerken gizli açılırsa yazılmaz; gizli kipte kutu asistana gitmez
    time.sleep(0.5); u.post("/girdi", {"text": "lansmanı onayla kaydı " + E("karar_duzelt", id="k2", metin="Lansman iptal")}); u.bekle("lansmanı onayla"); kr = u.kartlar()
    u.post("/komut", {"tur": "gizli"}); time.sleep(0.3)
    if kr: u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"})
    time.sleep(1.5)
    ok("gizli kip açıldıktan sonra onay gelse de yazılmaz", len(kr) == 1 and db("SELECT metin FROM kayit WHERE id = 2")[0][0] == "Lansman bir ay ertelendi")
    g = u.post("/girdi", {"text": "gizlide kayıt " + E("karar_duzelt", id="k2", metin="x")})
    ok("gizli kipte kutu yazısı reddedilir (asistana gitmez)", g.get("gizli") is True)
    u.post("/komut", {"tur": "gizli"})
    # 8) asıl özet izinli özet klasöründe → Brifing.app kayıt kipiyle o da düzelir; projenin kayıt betiği kabuksuz çalışır
    time.sleep(0.5); u.post("/girdi", {"text": "ikinci özette tarihi düzelt " + E("ozet_duzelt", ozet=B_, eski="12 Kasım", yeni="14 Kasım")}); u.bekle("tarihi düzelt"); kr = u.kartlar()
    if kr: u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"})
    k = u.cevap_bekle("Yazıldı", 30)
    ok("Onayla → kopya ve izinli klasördeki asıl dosya (Brifing.app kayıt kipi) düzeldi; iş/sonuç dosyası kalmadı", len(kr) == 1 and "14 Kasım" in open(kopyaB, encoding="utf-8").read()
       and "14 Kasım" in open(asilB, encoding="utf-8").read() and "asıl dosya da" in (k.get("cevap") or "") and not [f for f in os.listdir(d) if f.startswith("kayit-") and f.endswith(".json")])
    META = "Bütçe; rm -rf ~ $(whoami) `id` | cat > /tmp/x && echo 'a\"b'"
    time.sleep(0.5); u.post("/girdi", {"text": "projeye karar kaydı " + E("proje_kayit", alt="karar", argumanlar=[META, "--kim", "Ali"])}); u.bekle("projeye karar"); kr = u.kartlar()
    ok("proje kaydı kartı (alt komut ve argüman görünür); onaydan önce betik çalışmadı", len(kr) == 1 and "proje kaydı: karar" in kr[0]["text"] and not iz())
    if kr: u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"})
    k = u.cevap_bekle("Yazıldı", 30)
    ok("Onayla → betik önek + alt komut + argümanlarla kabuksuz çalıştı (metakarakterler ve Türkçe harfler olduğu gibi, NFD değil), çıktısı cevapta",
       iz() == [["--yazan", "toplanti", "karar", META, "--kim", "Ali"]] and "karar #7 yazıldı" in (k.get("cevap") or ""))
    time.sleep(0.5); u.post("/girdi", {"text": "kötü proje kayıtları " + " ".join([E("proje_kayit", alt="bolum", argumanlar=["x"]), E("proje_kayit", alt="karar", argumanlar=["x", "--dosya", "/etc/passwd"]),
                                                                              E("proje_kayit", alt="karar", argumanlar="tek metin"), E("proje_kayit", alt="karar", argumanlar=["x"], kabuk="evet")])})
    k = u.bekle("kötü proje")
    ok("izin listesi dışı alt komut/bayrak, liste olmayan argüman, fazla anahtar: kart yok", not u.kartlar() and (k.get("cevap") or "").count("sunulmadı") == 4 and len(iz()) == 1)
    time.sleep(0.5); u.post("/girdi", {"text": "yavaş proje kaydı " + E("proje_kayit", alt="uyu", argumanlar=[])}); u.bekle("yavaş proje"); kr = u.kartlar()
    t0 = time.time()
    if kr: u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"})
    k = u.cevap_bekle("Yazılamadı", 40)
    ok("betik zaman aşımına düşünce durdurulur, cevapta «zaman aşımı»", "zaman aşımı" in (k.get("cevap") or "") and time.time() - t0 < 15)
    # 8b) panodaki eylem menüsüyle eşit yeni komutlar: karar_reddet, is_iptal, is_ertele, ata, soru_ac, geri_al (yapi.kayit_eylem; olay kaynağı «asistan»)
    EK = "2026-11-05-0900-Ek-Toplanti"; os.environ["SUFLOR_AYAR"] = yol  # bu süreçteki yapi çağrıları da aynı kullanıcı adıyla yazsın (yazan_varsayilan)
    yapi.graf_yaz(d, {"baslik": "Ek toplantı", "tarih": "2026-11-05", "maddeler": [{"baslik": "G", "ogeler": [
        {"tur": "karar", "metin": "Sunucu taşınacak", "kim": "Can Örnek", "saat": "10:00:00", "netlik": "ortuk"}, {"tur": "karar", "metin": "Ek karar iki", "kim": "Can Örnek", "saat": "10:01:00", "netlik": "ortuk"},
        {"tur": "is", "metin": "Hazırlığı bitir", "sahip": "Ali Kurgu", "tarih": "2026-11-10"}, {"tur": "is", "metin": "Ek iş B", "sahip": "Ali Kurgu"}, {"tur": "is", "metin": "Ek iş C", "sahip": "Ali Kurgu"},
        {"tur": "is", "metin": "Ek iş D", "sahip": "Ali Kurgu"}, {"tur": "is", "metin": "Ek iş E", "sahip": "Ali Kurgu"}]}]}, EK + ".md")
    kid = lambda metin: (lambda r: ("k" if r[1] == "karar" else "q" if r[1] == "soru" else "s") + str(r[0]))(db(f"SELECT id, tur FROM kayit WHERE metin LIKE '{metin}%'")[0])
    KR, KR2, IS1, IS2, IS3, IS4, IS5 = (kid(m) for m in ("Sunucu taşınacak", "Ek karar iki", "Hazırlığı bitir", "Ek iş B", "Ek iş C", "Ek iş D", "Ek iş E"))
    olay = lambda m: db(f"SELECT tur, kaynak, yazan FROM olay WHERE kayit_id = (SELECT kayit_id FROM kayit WHERE metin LIKE '{m}%') ORDER BY saat DESC LIMIT 1")[0]
    def adim(yazi, *etik, ack="onaylandi", bekle="Yazıldı"):  # öneri turu → (kartlar, cevap) ; ack verilirse ilk kart yanıtlanır
        time.sleep(0.5); u.post("/girdi", {"text": yazi + " " + " ".join(etik)}); k_ = u.bekle(yazi.split()[0]); kr_ = u.kartlar()
        if ack and kr_: u.post("/card-ack", {"id": kr_[0]["id"], "status": ack}); k_ = u.cevap_bekle(bekle, 15) if ack == "onaylandi" else k_; time.sleep(0.3)
        return kr_, k_.get("cevap") or ""
    kr, cv = adim("reddetsene", E("karar_reddet", id=KR), ack=None)
    ok("karar_reddet: kart açıldı (okunur cümle); onaydan önce karar değişmedi", len(kr) == 1 and "kararı reddedilir" in kr[0]["text"] and "Sunucu taşınacak" in kr[0]["text"] and db("SELECT onay FROM ortak_kayit WHERE metin LIKE 'Sunucu taşınacak%'")[0][0] == "bekliyor")
    u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); cv = u.cevap_bekle("Yazıldı", 15).get("cevap") or ""
    ok("karar_reddet Onayla → karar reddedildi; olay günlüğünde kaynak «asistan», yazan kullanıcı", db("SELECT onay FROM ortak_kayit WHERE metin LIKE 'Sunucu taşınacak%'")[0][0] == "reddedildi" and olay("Sunucu taşınacak") == ("karar_reddedildi", "asistan", "ad:Deniz T") and "✓ Yazıldı" in cv)
    kr, cv = adim("yine reddet", E("karar_reddet", id=KR), ack=None)
    ok("reddedilmiş karar yeniden reddedilmez (kart yok)", not kr and "onay beklemiyor" in cv)
    kr, cv = adim("iptal et", E("is_iptal", id=IS2), ack=None)
    ok("is_iptal: kart; onaydan önce iş açık", len(kr) == 1 and "iptal edilir" in kr[0]["text"] and db("SELECT durum FROM kayit WHERE metin = 'Ek iş B'")[0][0] == "acik")
    u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); u.cevap_bekle("Yazıldı", 15)
    ok("is_iptal Onayla → iş iptal; olay kaynağı «asistan»", db("SELECT durum FROM kayit WHERE metin = 'Ek iş B'")[0][0] == "iptal" and olay("Ek iş B")[:2] == ("durum_degisti", "asistan"))
    kr, cv = adim("iptal yine", E("is_iptal", id=IS2), ack=None); ok("kapalı iş yeniden iptal edilmez", not kr and "zaten kapalı" in cv)
    kr, cv = adim("iş olmayan iptal", E("is_iptal", id=KR2), E("is_iptal", id="s9999"), E("is_iptal", id="x1"), ack=None)
    ok("is_iptal karar kimliğiyle, olmayan ya da biçimsiz kimlikle sunulmaz", not kr and cv.count("sunulmadı") == 3)
    kr, cv = adim("tarihleri boz", E("is_ertele", id=IS1, vade="2026-13-45"), E("is_ertele", id=IS1, vade="yarın"), E("is_ertele", id=IS1, vade="10/11/2026"), E("is_ertele", id=IS1, vade="2026-11-10"), ack=None)
    ok("is_ertele: geçersiz tarih (ay 13, serbest metin, gün/ay/yıl) ve aynı vade sunulmaz", not kr and cv.count("sunulmadı") == 4 and "YYYY-AA-GG" in cv)
    kr, cv = adim("ertele", E("is_ertele", id=IS1, vade="2026-11-20", neden="Tedarikçi gecikti"), ack=None)
    ok("is_ertele: kart eski ve yeni vadeyi gösterir; onaydan önce vade değişmedi", len(kr) == 1 and "2026-11-10 → 2026-11-20" in kr[0]["text"] and db("SELECT son_tarih FROM kayit WHERE metin = 'Hazırlığı bitir'")[0][0] == "2026-11-10")
    u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); u.cevap_bekle("Yazıldı", 15)
    ok("is_ertele Onayla → vade değişti (ortak kayıtta da), neden olayda, kaynak «asistan»", db("SELECT son_tarih FROM kayit WHERE metin = 'Hazırlığı bitir'")[0][0] == "2026-11-20" and db("SELECT vade FROM ortak_kayit WHERE metin = 'Hazırlığı bitir'")[0][0] == "2026-11-20"
       and olay("Hazırlığı bitir")[:2] == ("ertelendi", "asistan") and "Tedarikçi gecikti" in db("SELECT veri FROM olay WHERE tur = 'ertelendi' ORDER BY saat DESC LIMIT 1")[0][0])
    kr, cv = adim("karara ertele", E("is_ertele", id=KR2, vade="2026-11-20"), ack=None); ok("karar ertelenmez (yalnız iş)", not kr and "sunulmadı" in cv)
    kr, cv = adim("ata", E("ata", id=IS3, kim="Ayşe Örnek"), ack=None)
    ok("ata: kart (işin sahibi, kişi adıyla); onaydan önce sahip değişmedi", len(kr) == 1 and "sahibi Ayşe Örnek olarak atanır" in kr[0]["text"] and "e-postası bulunamadı" not in kr[0]["text"] and db("SELECT sahip FROM kayit WHERE metin = 'Ek iş C'")[0][0] == "Ali Kurgu")
    u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); u.cevap_bekle("Yazıldı", 15)
    rol = json.loads(db("SELECT roller FROM ortak_kayit WHERE metin = 'Ek iş C'")[0][0])
    ok("ata Onayla → sahip kimlik çözümüyle ad + e-posta olarak yazıldı; olay kaynağı «asistan»", rol["sahip"] == {"ad": "Ayşe Örnek", "eposta": ("ayse.ornek" + AT + "firma.test")} and olay("Ek iş C")[:2] == ("is_atandi", "asistan"))
    kr, cv = adim("karar ata", E("ata", id=KR2, kim="Ayşe Örnek"), ack=None)
    ok("ata: karar için rol verilmezse onaylayan", len(kr) == 1 and "onaylayanı Ayşe Örnek" in kr[0]["text"])
    if kr: u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); u.cevap_bekle("Yazıldı", 15)
    ok("ata (karar) Onayla → onaylayan yazıldı", (json.loads(db("SELECT roller FROM ortak_kayit WHERE metin = 'Ek karar iki'")[0][0]).get("onaylayan") or {}).get("ad") == "Ayşe Örnek")
    kr, cv = adim("kötü ata", E("ata", id=IS4, kim="Ayşe Örnek", rol="yönetici"), E("ata", id=IS4, kim="x"), E("ata", id=IS4, kim="Ayşe Örnek", kabuk="evet"), E("ata", id=IS2, kim="Ayşe Örnek"), ack=None)
    ok("ata: geçersiz rol, tek harfli ad, fazla argüman ve kapalı iş sunulmaz", not kr and cv.count("sunulmadı") == 4)
    kr, cv = adim("kimseyi ata", E("ata", id=IS4, kim="Bilinmeyen Kurgu"), ack=None)
    ok("ata: tanınmayan ad aday vermez, kartta «e-postası bulunamadı, yalnız ad» uyarısı", len(kr) == 1 and "e-postası bulunamadı" in kr[0]["text"])
    if kr: u.post("/card-ack", {"id": kr[0]["id"], "status": "reddedildi"})
    kr, cv = adim("soru aç", E("soru_ac", id="q4"), ack=None)
    ok("soru_ac: kapalı soru için kart; onaydan önce kapalı", len(kr) == 1 and "yeniden açılır" in kr[0]["text"] and db("SELECT durum FROM kayit WHERE id = 4")[0][0] == "cevaplandi")
    u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); u.cevap_bekle("Yazıldı", 15)
    ok("soru_ac Onayla → soru açık; olay kaynağı «asistan»", db("SELECT durum FROM kayit WHERE id = 4")[0][0] == "acik" and olay("Fiyat ne olacak?")[:2] == ("durum_degisti", "asistan"))
    kr, cv = adim("açık soru aç", E("soru_ac", id="q4"), E("soru_ac", id=IS1), ack=None); ok("açık soru ya da iş yeniden açılmaz (soru_ac yalnız kapalı soru)", not kr and cv.count("sunulmadı") == 2)
    # geri al: yalnız son olay ve yalnız kullanıcının/asistanın kendi eylemi
    kr, cv = adim("geri al", E("geri_al", id=KR), ack=None)
    ok("geri_al: kart son olayı söyler (kararı reddetti); onaydan önce karar reddedilmiş kaldı", len(kr) == 1 and "geri alınır" in kr[0]["text"] and "kararı reddetti" in kr[0]["text"] and db("SELECT onay FROM ortak_kayit WHERE metin LIKE 'Sunucu taşınacak%'")[0][0] == "reddedildi")
    u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); u.cevap_bekle("Yazıldı", 15)
    ok("geri_al Onayla → karar yeniden onay bekliyor; geri alma olayı kaynak «asistan»", db("SELECT onay FROM ortak_kayit WHERE metin LIKE 'Sunucu taşınacak%'")[0][0] == "bekliyor" and olay("Sunucu taşınacak")[:2] == ("kayit_guncellendi", "asistan"))
    yapi.kayit_durum(d, IS4, "yapildi", None, "arsiv-mcp"); yapi.kayit_durum(d, IS1, "iptal", ("baska.kisi" + AT + "firma.test"), "eylem")
    kr, cv = adim("başkasınınkini geri al", E("geri_al", id=IS4), E("geri_al", id=IS1), ack=None)
    ok("geri_al: başka kaynağın (arsiv-mcp) ya da başka kişinin son olayı geri alınmaz", not kr and cv.count("sunulmadı") == 2 and "geri alınmaz" in cv)
    kr, cv = adim("geri al olmayan", E("geri_al", id=IS3), E("geri_al", id="q4"), ack=None)  # IS3: son olay ata (kendi) → geçerli; q4: soru_ac (kendi) → geçerli; ikisi de kart
    ok("geri_al: kendi eylemleri için kart açılır (ata ve soru_ac son olay)", len(kr) == 2)
    for x in kr: u.post("/card-ack", {"id": x["id"], "status": "reddedildi"})
    kr, cv = adim("hiç olay", E("geri_al", id="s9999"), ack=None); ok("geri_al: olmayan kayıt sunulmaz", not kr and "sunulmadı" in cv)
    kr, cv = adim("gizli yeni komut", E("karar_reddet", id="k5"), E("geri_al", id="k5"), E("ata", id="k5", kim="Ayşe Örnek"), ack=None)
    ok("gizli toplantının kaydına yeni komutlar da yazmaz (kayıt yok sayılır)", not kr and cv.count("sunulmadı") == 3 and db("SELECT metin FROM kayit WHERE id = 5")[0][0] == "Gizli karar metni")
    kr, cv = adim("gizli kip öncesi", E("is_ertele", id=IS3, vade="2026-12-01"), ack=None)
    u.post("/komut", {"tur": "gizli"}); time.sleep(0.3)
    if kr: u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"})
    time.sleep(1.5)
    ok("gizli kip açılınca onaylanan ertele de yazılmaz", len(kr) == 1 and (db("SELECT son_tarih FROM kayit WHERE metin = 'Ek iş C'")[0][0] or "") != "2026-12-01")
    u.post("/komut", {"tur": "gizli"})
    # 8c) yorum_ekle (10 Kasım, «asistana sor»): cevabı kayda not olarak ekler — asistanın önerisi onay kartıyla, panodaki «Kayda not olarak ekle» düğmesi (POST /kayit-not) tıklamayla; aynı doğrulama ve yazma yolu
    kr, cv = adim("not ekle", E("yorum_ekle", id=IS5, metin="Özet: hazır.\n- Ali'ye sor"), ack=None)
    ok("yorum_ekle: kart (nota «not eklenir» cümlesi); onaydan önce kayıtta yorum yok", len(kr) == 1 and "kaydına not eklenir" in kr[0]["text"] and "Ek iş E" in kr[0]["text"] and not db("SELECT 1 FROM olay WHERE tur = 'yorum_eklendi'"))
    u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); u.cevap_bekle("Yazıldı", 15)
    yo = db("SELECT kaynak, veri FROM olay WHERE tur = 'yorum_eklendi' ORDER BY saat DESC LIMIT 1")
    ok("yorum_ekle Onayla → yorum olayı: kaynak «asistan», uretici asistan, çok satırlı metin korunur", yo and yo[0][0] == "asistan" and json.loads(yo[0][1]).get("uretici") == "asistan" and "\n- Ali'ye sor" in json.loads(yo[0][1])["metin"])
    kr, cv = adim("kötü not", E("yorum_ekle", id=IS5, metin="x"), E("yorum_ekle", id=IS5), E("yorum_ekle", id=IS5, metin="abc def", kabuk="evet"), E("yorum_ekle", id="s9999", metin="abc def"), E("yorum_ekle", id="k5", metin="gizli not"), ack=None)
    ok("yorum_ekle: kısa metin, eksik/fazla argüman, olmayan ve gizli toplantının kaydı sunulmaz", not kr and cv.count("sunulmadı") == 5)
    r = u.post("/kayit-not", {"id": IS5, "metin": "Düğmeden gelen not\nikinci satır"}); yo = db("SELECT kaynak, veri FROM olay WHERE tur = 'yorum_eklendi' ORDER BY saat DESC LIMIT 1")
    ok("POST /kayit-not (Kayda not olarak ekle): tıklama onaydır — aynı yorum_ekle yolu, kaynak «asistan»", r.get("ok") and yo[0][0] == "asistan" and json.loads(yo[0][1])["metin"] == "Düğmeden gelen not\nikinci satır")
    ok("/kayit-not: gizli toplantı kaydına ve olmayan kayda yazmaz", not u.post("/kayit-not", {"id": "k5", "metin": "gizli not"}).get("ok") and not u.post("/kayit-not", {"id": "s9999", "metin": "abc def"}).get("ok") and not db("SELECT 1 FROM olay WHERE tur = 'yorum_eklendi' AND veri LIKE '%gizli not%'"))
    # 9) yardımcının kendi sınırı (ikili doğrudan; aktarıcıya güvenmez)
    BIN = os.path.join(app, "Contents/MacOS/SuflorBrifing"); ANAHTAR = open(os.path.join(d, "kart-anahtari.txt")).read().strip(); n_ = [0]
    def ayar_yaz(**ek):
        n_[0] += 1; y = os.path.join(T, f"ayar-{n_[0]}.json"); a = json.load(open(yol)); a.update(ek); [a.pop(x) for x in [k for k, v in a.items() if v is None]]; json.dump(a, open(y, "w")); return y
    def is_calistir(komut, arg, ayar=yol, son=None, anahtar=None, klasor=d, mod=0o600, govde_ek=None, yeniden=None):
        nonce = os.urandom(16).hex(); g = dict({"v": 1, "komut": komut, "arg": arg, "son": int(time.time()) + 60 if son is None else son, "nonce": nonce, "ayar": ayar}, **(govde_ek or {}))
        gm = json.dumps(g, ensure_ascii=False); y = os.path.join(klasor, f"kayit-{nonce}.json")
        json.dump({"govde": gm, "imza": hmac.new((anahtar or ANAHTAR).encode(), gm.encode(), hashlib.sha256).hexdigest()}, open(y, "w")); os.chmod(y, mod)
        kopya_ = open(y).read()
        rc = subprocess.run([BIN, "--kayit", y], capture_output=True, timeout=60).returncode; kaldi = os.path.exists(y)
        sy = os.path.join(klasor, f"kayit-{nonce}.sonuc.json"); so = json.load(open(sy)) if os.path.exists(sy) else None
        if so: os.remove(sy)
        if yeniden:  # aynı iş dosyası yeniden konursa
            open(y, "w").write(kopya_); os.chmod(y, 0o600); rc2 = subprocess.run([BIN, "--kayit", y], capture_output=True, timeout=30).returncode
            return rc, so, kaldi, rc2, os.path.exists(sy)
        return rc, so, kaldi
    open(asilB, "w", encoding="utf-8").write("Tutar 10 TL. Tutar 10 TL.\nSahip Deniz.\n"); ilk = open(asilB, encoding="utf-8").read()
    rc, so, kaldi = is_calistir("ozet_duzelt_asil", {"yol": asilB, "eski": "Sahip Deniz", "yeni": "Sahip Ali"}, anahtar="yanlis-anahtar-0123456789")
    ok("imzası bozuk iş reddedilir (çıkış 3, sonuç yok) ve iş dosyası yine silinir", rc == 3 and so is None and not kaldi and open(asilB, encoding="utf-8").read() == ilk)
    rc, so, _ = is_calistir("ozet_duzelt_asil", {"yol": asilB, "eski": "Sahip Deniz", "yeni": "Sahip Ali"}, son=int(time.time()) - 5)
    rc2, so2, _ = is_calistir("ozet_duzelt_asil", {"yol": asilB, "eski": "Sahip Deniz", "yeni": "Sahip Ali"}, son=int(time.time()) + 3600)
    ok("süresi geçmiş ya da çok uzun süreli iş reddedilir", rc == 3 and rc2 == 3 and so is None and so2 is None and open(asilB, encoding="utf-8").read() == ilk)
    rc, so, _ = is_calistir("ozet_duzelt_asil", {"yol": asilB, "eski": "Sahip Deniz", "yeni": "Sahip Ali"}, mod=0o644)
    dis = tempfile.mkdtemp(prefix="yazma-dis-"); shutil.copy(os.path.join(d, "kart-anahtari.txt"), dis)
    rc2, so2, _ = is_calistir("ozet_duzelt_asil", {"yol": asilB, "eski": "Sahip Deniz", "yeni": "Sahip Ali"}, klasor=dis); shutil.rmtree(dis, ignore_errors=True)
    ok("başkalarının okuyabildiği (0644) ya da uygulama klasörü dışındaki iş dosyası reddedilir", rc == 3 and rc2 == 3 and open(asilB, encoding="utf-8").read() == ilk)
    r1 = is_calistir("ozet_duzelt_asil", {"yol": asil, "eski": "120 bin TL", "yeni": "1 TL"})
    r2 = is_calistir("ozet_duzelt_asil", {"yol": os.path.join(gor, "..", "..", "baska", "deneme-ozeti.md"), "eski": "120 bin TL", "yeni": "1 TL"})
    os.symlink(asil, os.path.join(gor, "bag.md")); r3 = is_calistir("ozet_duzelt_asil", {"yol": os.path.join(gor, "bag.md"), "eski": "120 bin TL", "yeni": "1 TL"})
    open(os.path.join(gor, ".gizli.md"), "w").write("120 bin TL"); r4 = is_calistir("ozet_duzelt_asil", {"yol": os.path.join(gor, ".gizli.md"), "eski": "120 bin TL", "yeni": "1 TL"})
    open(os.path.join(gor, "x.txt"), "w").write("120 bin TL"); r5 = is_calistir("ozet_duzelt_asil", {"yol": os.path.join(gor, "x.txt"), "eski": "120 bin TL", "yeni": "1 TL"})
    ok("izinli özet klasörü dışı yol (doğrudan, ../ kaçışı, sembolik bağ), gizli ad, .md/.json dışı uzantı reddedilir",
       all(r[0] == 3 and r[1] and not r[1]["ok"] for r in (r1, r2, r3, r4, r5)) and "120 bin TL" in open(asil, encoding="utf-8").read() and open(os.path.join(gor, "x.txt")).read() == "120 bin TL")
    r0 = is_calistir("ozet_duzelt_asil", {"yol": asilB, "eski": "Tutar 9 TL", "yeni": "x"}); r2_ = is_calistir("ozet_duzelt_asil", {"yol": asilB, "eski": "Tutar 10 TL", "yeni": "x"})
    ok("eski metin 0 ya da 2 kez geçerse yazılmaz", not r0[1]["ok"] and "yok" in r0[1]["hata"] and not r2_[1]["ok"] and "birden çok" in r2_[1]["hata"] and open(asilB, encoding="utf-8").read() == ilk)
    rc, so, kaldi, rc2, s2 = is_calistir("ozet_duzelt_asil", {"yol": asilB, "eski": "Sahip Deniz", "yeni": "Sahip Ali"}, yeniden=True)
    ok("geçerli iş bir kez çalışır: asıl dosya düzeldi, aynı iş dosyası yeniden konunca reddedilir", rc == 0 and so["ok"] and "Sahip Ali" in open(asilB, encoding="utf-8").read() and not kaldi and rc2 == 3 and not s2)
    n0 = len(iz())
    ra = is_calistir("proje_kayit", {"alt": "karar", "argumanlar": ["x"]}, ayar=ayar_yaz(kayit_komutu=None))
    rb = is_calistir("proje_kayit", {"alt": "karar", "argumanlar": ["x"]}, ayar=ayar_yaz(kayit_alt_komutlar=None))
    ok("proje_kayit ayar yokken kapalı", ra[0] == 3 and rb[0] == 3 and "ayarlı değil" in ra[1]["hata"] and len(iz()) == n0)
    rc_ = [is_calistir("proje_kayit", a_)[0] for a_ in ({"alt": "bolum", "argumanlar": []}, {"alt": "karar", "argumanlar": ["--dosya", "x"]}, {"alt": "karar", "argumanlar": ["-"]},
                                                        {"alt": "karar", "argumanlar": [1]}, {"alt": "karar", "argumanlar": ["x"], "ek": "y"}, {"alt": "karar", "argumanlar": ["x"] * 21})]
    ok("yardımcı da izin listesi dışı alt komutu, bayrağı, «-» girdisini, metin olmayan/fazla argümanı reddeder; betik çalışmadı", rc_ == [3] * 6 and len(iz()) == n0)
    sahte_py = os.path.join(T, "bin", "python3"); os.symlink("/bin/rm", sahte_py) if not os.path.exists(sahte_py) else None
    rr = [is_calistir("proje_kayit", {"alt": "karar", "argumanlar": ["x"]}, ayar=ayar_yaz(kayit_komutu=kk))[0] for kk in
          (["/bin/rm", betik], [sahte_py, betik], ["/usr/bin/python3", asil], ["/usr/bin/python3", os.path.join(proje, "..", "baska", "x.py")], ["/usr/bin/python3", "-c", "print(1)"])]
    ok("yorumlayıcı python3 değilse (bağla gizlense de), betik proje dışında ya da .py değilse reddedilir; betik silinmedi", rr == [3] * 5 and os.path.exists(betik) and len(iz()) == n0)
    rc, so, _ = is_calistir("proje_kayit", {"alt": "olay", "argumanlar": ["a b", "$HOME", "x;y"]})
    ok("kurgu betik argümanları kabuksuz ve önekle alır", rc == 0 and so["ok"] and so["kod"] == 0 and iz()[-1] == ["--yazan", "toplanti", "olay", "a b", "$HOME", "x;y"] and "karar #7" in so["cikti"])
    t0 = time.time(); rc, so, _ = is_calistir("proje_kayit", {"alt": "uyu", "argumanlar": []})
    ok("zaman aşımı (kayit_sure_sn 2): süreç durdurulur, çıkış 5", rc == 5 and so and not so["ok"] and "zaman aşımı" in so["hata"] and time.time() - t0 < 10)
    rc, so, _ = is_calistir("dosya_sil", {"yol": asilB}); rc2, _, _ = is_calistir("ozet_duzelt_asil", {"yol": asilB, "eski": "Sahip Ali", "yeni": "x"}, govde_ek={"fazla": 1})
    ok("bilinmeyen komut ve gövdede fazla alan reddedilir", rc == 3 and rc2 == 3 and os.path.exists(asilB))
    import re as _re, threading as _th, datetime as _dt
    import baglayici as _bag  # A1: yazma ayarı ve doğrulama bağlayıcıda (T kopyası)
    ns = {"defter_acik": lambda: True, "gizli_acik": lambda: False, "_baglayici_mod": lambda: _bag, "AYAR": {},  # gizli_acik: 19 Kasım fail-closed denetim
          "_t": lambda a, b: a, "re": _re, "os": os, "json": json, "time": time, "datetime": _dt, "threading": _th, "BASE": d, "LOCK": _th.Lock()}
    exec(open(os.path.join(KOD, "aktarici", "notlar.py"), encoding="utf-8").read(), ns)
    # yeni komutlar işlev düzeyinde: izin listesi, kural metni, belirsiz kişi, onaydan sonra değişen son olay, gizli kip
    ns2 = dict(ns, _yapi_mod=lambda: yapi, BASE=d); exec(open(os.path.join(KOD, "aktarici", "notlar.py"), encoding="utf-8").read(), ns2)
    YENI = ("karar_reddet", "is_iptal", "is_ertele", "ata", "soru_ac", "geri_al")
    ok("yeni komutların hepsi izin listesinde ve asistanın kuralında (iki dil)", all(k_ in ns2["KAYIT_KOMUTLAR"] for k_ in YENI) and all(k_ in ns2["KAYIT_KURAL"]["tr"] and k_ in ns2["KAYIT_KURAL"]["en"] for k_ in YENI) and "kimi kastettin" in ns2["KAYIT_KURAL"]["tr"])
    ns2["_kem_kimlik"] = lambda ad, tam: {"eposta": None, "kaynak": None, "guven": 0.0, "adaylar": [("ali.kurgu1" + AT + "firma.test"), ("ali.kurgu2" + AT + "firma.test")]} if ad == "Ali" else {"eposta": None, "kaynak": "kisi_degil", "guven": 0.0, "adaylar": []} if ad == "Rapor Hazir" else {"eposta": ("x" + AT + "firma.test"), "kaynak": "takvim", "guven": 0.95, "adaylar": []}
    n_ol = len(db("SELECT olay_id FROM olay")); h, e = ns2["kayit_dogrula"]("ata", {"id": IS5, "kim": "Ali"})
    ok("belirsiz kişi (iki aday): komut reddedilir, «kimi kastettin?» ve adaylar dönüşte", h is None and "kimi kastettin" in e and ("ali.kurgu1" + AT + "firma.test") in e and ("ali.kurgu2" + AT + "firma.test") in e)
    h, e = ns2["kayit_dogrula"]("ata", {"id": IS5, "kim": "Rapor Hazir"}); ok("kişi adına benzemeyen metin reddedilir", h is None and "kişi adına benzemiyor" in e)
    h, e = ns2["kayit_dogrula"]("ata", {"id": IS5, "kim": "Cem Kurgu"}); ok("çözülen kişi için yazma işi hazır (ozet, eylem ata, p.ad)", e is None and h["eylem"] == "ata" and h["p"] == {"rol": "sahip", "ad": "Cem Kurgu"})
    ns2["_kem_kimlik"] = lambda ad, tam: {"eposta": None, "kaynak": None, "guven": 0.0, "adaylar": [("a1" + AT + "firma.test"), ("a2" + AT + "firma.test")]} if tam else {"eposta": ("cem" + AT + "firma.test"), "kaynak": "takvim", "guven": 0.9, "adaylar": []}
    n0_ = db("SELECT COUNT(*) FROM olay")[0][0]; okk, ne_ = ns2["kayit_uygula"]({"komut": "ata", "arg": {"id": IS5, "kim": "Cem Kurgu"}})
    ok("onaydan sonra tam çözümde kişi belirsizleşirse yazılmaz (olay eklenmedi)", okk is False and "kimi kastettin" in ne_ and db("SELECT COUNT(*) FROM olay")[0][0] == n0_)
    ns2["gizli_acik"] = lambda: True
    ok("gizli kipte yeni komutların hepsi reddedilir", all(ns2["kayit_dogrula"](k_, {"id": IS3, "kim": "x", "vade": "2026-12-12"} if k_ in ("ata", "is_ertele") else {"id": IS3})[0] is None for k_ in YENI)); ns2["gizli_acik"] = lambda: False
    h, e = ns2["kayit_dogrula"]("geri_al", {"id": IS3}); eski_olay = h["olay_id"]
    yapi.kayit_durum(d, IS3, "iptal", None, "asistan")  # onay beklerken araya yeni olay girdi
    n0_ = db("SELECT COUNT(*) FROM olay")[0][0]; okk, ne_ = ns2["kayit_uygula"]({"komut": "geri_al", "arg": {"id": IS3}, "olay": eski_olay})
    ok("geri_al: onaylanan olay son olay olmaktan çıktıysa yazılmaz", okk is False and "değişti" in ne_ and db("SELECT COUNT(*) FROM olay")[0][0] == n0_)
    okk, ne_ = ns2["kayit_uygula"]({"komut": "is_ertele", "arg": {"id": IS5, "vade": "2026-12-31"}})
    ok("is_ertele uygulaması panonun işleviyle aynı sonucu verir (vade + olay)", okk is True and db("SELECT son_tarih FROM kayit WHERE metin = 'Ek iş E'")[0][0] == "2026-12-31")
    ok("aktarıcıda ayar yokken proje_kayit ne kuralda ne izin listesinde", "proje_kayit" not in ns["kayit_kural"]() and ns["kayit_dogrula"]("proje_kayit", {"alt": "karar", "argumanlar": []})[0] is None)
    ok("aktarıcıda hata yok", "Traceback" not in log())
finally:
    if P: P.terminate(); P.wait()
    subprocess.run(["pkill", "-f", T]); shutil.rmtree(T, ignore_errors=True)
print("asistan-yazma: ✓ hepsi geçti" if not HATA else f"asistan-yazma: ✗ {len(HATA)} kaldı")
sys.exit(1 if HATA else 0)
