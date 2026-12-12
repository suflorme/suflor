#!/usr/bin/env python3
# Asistan kayıt yazar (özet düzeltme, e-posta taslağı, toplantı başlat/bitir, proje kaydı), her yazmada kullanıcının tek tık onayıyla (5 Kasım): asistan (kutu ya da Konuş) cevabın sonuna [KAYIT: {"komut", "arg", "neden"}] koyar;
# aktarıcı izin listesinden doğrular, panoda onay kartı açar; Onayla → aktarıcı yazar ve sonuç cevabın altına düşer; Reddet → yazılmaz.
# İzin listesi dışı komut/argüman/kimlik/özet adı → kart açılmaz; gizli kipte yazılmaz; turda en çok 5 öneri; aynı öneri yeniden sorulmaz; sesli cevapta etiket okunmaz.
# Brifing.app kayıt kipi (brifing.swift --kayit): asıl özet dosyası (izinli özet klasöründe) ve projenin kendi kayıt betiği (ayar kayit_komutu; kurgu betik) —
# imza/süre/tek kullanım, klasör sınırı, tam bir eşleşme, alt komut/bayrak izin listesi, kabuksuz argüman, zaman aşımı, ayar yokken kapalı (ikili doğrudan da çalıştırılır).
# Sahte "claude" (kota yok), Brifing.app açık süreç kipi (swiftc ile derlenir). aktarici/notlar.py (kayit_*), bas-konus.py (KAYIT_*) değişince koştur:
#   PYTHONDONTWRITEBYTECODE=1 python3 test/asistan-yazma.py      (kaldı → çıkış 1)
import hashlib, hmac, json, os, shutil, subprocess, sys, tempfile, time, urllib.request
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bosport import bos_port
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = bos_port(8793)
T = os.path.realpath(tempfile.mkdtemp(prefix="yazma-")); proje = os.path.join(T, "proje"); os.makedirs(proje); d = os.path.join(T, "canli"); os.makedirs(os.path.join(d, "ozetler"))
HATA = []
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
    c += [" Kural geldi." if '"ozet_duzelt"' in q else " Kural yok.", " Blok geldi." if "2026-11-04-1000-Plan-Toplantisi · " in q else " Blok yok."]
    c += [" Gizli sızdı." if "Gizli-Toplanti" in q else "", " Sonuç geldi." if "[Önerdiğin kayıtların sonucu" in q else ""]
    c += [" Proje kuralı." if "proje_kayit {alt: karar | olay | uyu" in q and "--kim" in q else ""]
    for e in re.findall(r"ETIKET:(\\{.*?\\})(?=\\s*ETIKET:|\\s*$)", soru): c.append("\\n[KAYIT: " + e + "]")
    for p in c: time.sleep(0.05); pr({"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": p}}})
    pr({"type": "result", "duration_api_ms": 100, "total_cost_usd": 0.01 * n, "num_turns": n, "usage": {"input_tokens": 5, "cache_read_input_tokens": 95}})
''')
os.chmod(sahte, 0o755)
for f in ("relay.py", "manifest.json", "toplanti-claude.py", "baglayici.py", "baglam.py", "whisper-isci.py", "yapi.py"): shutil.copy(os.path.join(KOD, f), T)
shutil.copytree(os.path.join(KOD, "aktarici"), os.path.join(T, "aktarici")); shutil.copytree(os.path.join(KOD, "pano"), os.path.join(T, "pano"))
from ortak_yol import ORTAK as ORTAK_YOL
A_, G_ = "2026-11-04-1000-Plan-Toplantisi", "2026-11-04-1500-Gizli-Toplanti"  # S236: adında "Deneme" geçen toplantı deneme sayılır, özet listesinde görünmez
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
P = None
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
    # 1) kutu: özet düzeltmesi öner → kart → Onayla → panodaki kopya düzelir; asıl dosya izinli özet klasörü dışında → dokunulmaz
    u.post("/girdi", {"text": "özette tutarı düzelt " + E("ozet_duzelt", ozet=A_, eski="120 bin TL", yeni="125 bin TL")}); k = u.bekle("tutarı düzelt")
    kr = u.kartlar()
    if os.environ.get("HATA_AYIKLA"): print(k, "\n", log()[-3000:])
    ok("istemde kayıt kuralı ve özet listesi bloğu var; gizli toplantı blokta yok", "Kural geldi" in (k.get("cevap") or "") and "Blok geldi" in k.get("cevap", "") and "Gizli sızdı" not in k.get("cevap", ""))
    ok("proje kayıt betiği ayarlı: kuralda izinli alt komutlar ve bayraklar", "Proje kuralı" in (k.get("cevap") or ""))
    ok("öneri panoda tek onay kartı açtı (eski ve yeni metin, neden); etiket cevapta görünmez", len(kr) == 1 and "Kayda yazayım mı?" in kr[0]["text"] and "Kullanıcı istedi" in kr[0]["text"] and "120 bin TL" in kr[0]["text"]
       and "125 bin TL" in kr[0]["text"] and "[KAYIT" not in k.get("cevap", "") and "Onayını bekliyor: 1" in k.get("cevap", ""))
    ok("onaydan önce yazılmadı", "120 bin TL" in open(kopya, encoding="utf-8").read())
    u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"}); k = u.cevap_bekle("Yazıldı")
    ok("Onayla → panodaki kopya düzeldi; izinli klasör dışındaki asıl dosyaya dokunulmadı ve söylendi", "125 bin TL" in open(kopya, encoding="utf-8").read() and "120 bin TL" in open(asil, encoding="utf-8").read()
       and "yalnız panodaki kopya" in (k.get("cevap") or "") and "✓ Yazıldı" in (k.get("cevap") or ""))
    # 2) Konuş (bas): öneri → Reddet → yazılmaz; sonraki turda asistana sonuç bildirilir; sesli okunan kısımda etiket yok
    time.sleep(0.5); u.post("/bas-konus", {"metin": "tutarı yine düzelt " + E("ozet_duzelt", ozet=A_, eski="125 bin TL", yeni="130 bin TL")}); k = u.bekle("tutarı yine")
    kr = u.kartlar()
    ok("Konuş turunda da kart açıldı; sesli okunan metinde etiket yok", len(kr) == 1 and "130 bin TL" in kr[0]["text"] and not any("KAYIT" in l and "SES" in l for l in log().splitlines()))
    u.post("/card-ack", {"id": kr[0]["id"], "status": "reddedildi"}); k = u.cevap_bekle("Yazılmadı")
    ok("Reddet → özet değişmedi, cevapta «Yazılmadı (reddettin)»", "125 bin TL" in open(kopya, encoding="utf-8").read() and "reddettin" in (k.get("cevap") or ""))
    time.sleep(0.5); u.post("/girdi", {"text": "teşekkürler"}); k = u.bekle("teşekkürler")
    ok("sonraki turda asistana önceki önerinin sonucu gider", "Sonuç geldi" in (k.get("cevap") or ""))
    time.sleep(0.5); u.post("/bas-konus", {"metin": "bugün hava nasıl"}); k = u.bekle("hava nasıl")
    ok("kayıt konusu geçmeyen Konuş turunda kural ve blok eklenmez", "Kural yok" in (k.get("cevap") or "") and "Blok yok" in k.get("cevap", ""))
    # 3) aynı öneri yeniden sorulmaz
    time.sleep(0.5); u.post("/girdi", {"text": "yine tutarı düzelt " + E("ozet_duzelt", ozet=A_, eski="125 bin TL", yeni="130 bin TL")}); k = u.bekle("yine tutarı")
    ok("aynı öneri yarım saat içinde yeniden sorulmaz (kart yok, cevapta söylenir)", not u.kartlar() and "az önce soruldu" in (k.get("cevap") or ""))
    # 4) izin listesi dışı: komut, ek argüman, gizli toplantının özeti, yol kaçışı, kalkan kayıt komutları, biçim bozuk → kart yok
    time.sleep(0.5)
    u.post("/girdi", {"text": "kötü öneriler kaydı " + " ".join([E("dosya_sil", yol="/etc/hosts"), E("karar_onayla", id="k1"), E("is_durum", id="s3", durum="yapildi"), E("is_ekle", metin="Yeni iş"),
                                                        E("ozet_duzelt", ozet="../../../etc/passwd", eski="a", yeni="b"), E("ozet_duzelt", ozet=G_, eski="bordro", yeni="x"), E("ozet_duzelt", ozet=A_, eski="125 bin TL", yeni="x", ek="y")]) + " ETIKET:{bozuk}"})
    k = u.bekle("kötü öneriler")
    ok("izin listesi dışı komut/argüman/yol, gizli toplantı ve kalkan kayıt komutları: kart açılmadı, her biri cevapta «sunulmadı»", not u.kartlar() and (k.get("cevap") or "").count("sunulmadı") == 7 and "anlaşılmadı" in k.get("cevap", ""))
    # 5) tur başı sınır: 7 öneri → 5 kart; onaylanan üçü yazılır, reddedilen ikisi yazılmaz
    time.sleep(0.5)
    et = [E("ozet_duzelt", ozet=A_, eski=x, yeni=x + "X") for x in ("Deneme", "Kararlar", "Bütçe", "olarak", "onaylandı", "bin TL", "125")]
    u.post("/girdi", {"text": "toplu kayıt " + " ".join(et)}); k = u.bekle("toplu kayıt"); kr = u.kartlar()
    ok("turda en çok 5 öneri sunulur, kalanı için cevapta not", len(kr) == 5 and "en çok 5" in (k.get("cevap") or ""))
    for x in kr[:3]: u.post("/card-ack", {"id": x["id"], "status": "onaylandi"})
    for x in kr[3:]: u.post("/card-ack", {"id": x["id"], "status": "reddedildi"})
    time.sleep(1.5); s_ = open(kopya, encoding="utf-8").read()
    ok("onaylanan üçü yazıldı, reddedilen ikisi yazılmadı", "DenemeX" in s_ and "KararlarX" in s_ and "BütçeX" in s_ and "olarakX" not in s_ and "onaylandıX" not in s_)
    # 6) gizli kip: onay beklerken gizli açılırsa yazılmaz; gizli kipte kutu asistana gitmez
    time.sleep(0.5); u.post("/girdi", {"text": "tutarı onayla kaydı " + E("ozet_duzelt", ozet=A_, eski="125", yeni="126")}); u.bekle("tutarı onayla"); kr = u.kartlar()
    u.post("/komut", {"tur": "gizli"}); time.sleep(0.3)
    if kr: u.post("/card-ack", {"id": kr[0]["id"], "status": "onaylandi"})
    time.sleep(1.5)
    ok("gizli kip açıldıktan sonra onay gelse de yazılmaz", len(kr) == 1 and "125 bin TL" in open(kopya, encoding="utf-8").read() and "126" not in open(kopya, encoding="utf-8").read())
    g = u.post("/girdi", {"text": "gizlide kayıt " + E("ozet_duzelt", ozet=A_, eski="125", yeni="x")})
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
    sys.path.insert(0, T); import baglayici as _bag  # A1: yazma ayarı ve doğrulama bağlayıcıda (T kopyası)
    ns = {"gizli_acik": lambda: False, "_baglayici_mod": lambda: _bag, "AYAR": {},  # gizli_acik: 19 Kasım fail-closed denetim
          "_t": lambda a, b: a, "re": _re, "os": os, "json": json, "time": time, "datetime": _dt, "threading": _th, "BASE": d, "LOCK": _th.Lock()}
    exec(open(os.path.join(KOD, "aktarici", "notlar.py"), encoding="utf-8").read(), ns)
    ok("izin listesinde yalnız kalan komutlar var; kalkan kayıt komutları ne listede ne asistanın kuralında", set(ns["KAYIT_KOMUTLAR"]) == {"ozet_duzelt", "eposta_taslak", "toplanti_baslat", "toplanti_bitir"}
       and not any(k_ in ns["KAYIT_KURAL"]["tr"] + ns["KAYIT_KURAL"]["en"] for k_ in ("karar_onayla", "karar_duzelt", "is_durum", "is_ekle", "karar_reddet", "is_iptal", "is_ertele", "geri_al", "yorum_ekle", "soru_kapat")))
    ok("aktarıcıda ayar yokken proje_kayit ne kuralda ne izin listesinde", "proje_kayit" not in ns["kayit_kural"]() and ns["kayit_dogrula"]("proje_kayit", {"alt": "karar", "argumanlar": []})[0] is None)
    ok("aktarıcıda hata yok", "Traceback" not in log())
finally:
    if P: P.terminate(); P.wait()
    subprocess.run(["pkill", "-f", T]); shutil.rmtree(T, ignore_errors=True)
print("asistan-yazma: ✓ hepsi geçti" if not HATA else f"asistan-yazma: ✗ {len(HATA)} kaldı")
sys.exit(1 if HATA else 0)
