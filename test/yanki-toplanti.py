#!/usr/bin/env python3
# Yanlış YANKI kartı (16 Aralık): kulaklıkla bile "Hoparlör sesi mikrofona giriyor" DUR kartı geliyordu. Bu test:
#  1) toplanti-claude.py Kesme: metinden yankı sayımı yok — tek ortak sözcük (ör. "evet") iki kanalda üst üste YANKI üretmez; söz kesme hâlâ çalışır.
#  2) toplanti-claude.py yanki_kart_mi: sayaç toplantıya özgü (yanki_toplanti); önceki toplantıların birikmiş whisper.yanki'si kart üretmez; eski aktarıcıda
#     (alan yok) izlenin ilk gördüğü değer taban; kulaklık + ses düzeyinde yankı yok → kart yok; kulaklık + ses düzeyinde yankı → kart; kulaklık yok → kart.
#  3) aktarici/whisper-hat.py YANKI_TP: _yanki_say toplantıya özgü sayar, yeni kayıtta (yanki_toplanti_sifirla / kimlik değişimi) sıfırlanır.
#  4) aktarici/whisper-hat.py _yanki_bosalt: ses düzeyi "yankisiz" bölgede kullanıcının tek "Evet."i atılmaz; bölge yokken (None, eski yol) gerçek
#     tek sözcüklük yankı atılır; "ara" bölge kendi süzgeciyle.
# Tanımlar AST ile kaynak dosyalardan alınır (kopya kural yok). Adlar ve metinler uydurma.
#   PYTHONDONTWRITEBYTECODE=1 python3 test/yanki-toplanti.py      (kaldı → çıkış 1)
import ast, os, re, sys, threading, time
sys.dont_write_bytecode = True
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HATA = []
def ok(ad, k, ek=""):
    print(("✓ " if k else "✗ ") + ad + (f" — {ek}" if ek and not k else ""), flush=True)
    if not k: HATA.append(ad)
def al(dosya, adlar, ns):
    agac = ast.parse(open(os.path.join(KOD, dosya), encoding="utf-8").read())
    sec = [n for n in agac.body if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in adlar)
           or (isinstance(n, ast.Assign) and any(getattr(x, "id", None) in adlar for x in n.targets))]
    exec(compile(ast.Module(sec, []), dosya, "exec"), ns)
    eksik = {a for a in adlar if a not in ns}
    if eksik: print(f"✗ {dosya}: tanım bulunamadı {sorted(eksik)}"); sys.exit(1)

# --- 1) Kesme ---------------------------------------------------------------------------------------------------------------------------------------------------
tc = {"re": re, "BEN_ESKI": {"mikrofon"}}
al("toplanti-claude.py", {"kanal_n", "Kesme", "yanki_kart_mi", "KESME_PENCERE_SN", "KESME_ESIK", "KESME_ARALIK_SN", "DINLE_ARALIK_SN", "KESME_ONAY_SN", "KESME_UST_SN", "KESME_AKIS_SN", "KESME_DEVAM_SN", "KESME_BEKLE_SN"}, tc)
Kesme = tc["Kesme"]
def satir(kanal, t0, t1, metin, kim): return {"src": "whisper", "kanal": kanal, "t0": t0, "t1": t1, "text": metin, "speaker": kim}
k = Kesme("Ali Örnek"); cikti = []
for i in range(6):  # 6 kez: karşı uzun cümle, kullanıcı üst üste "Evet." — eski kural 2'de YANKI veriyordu
    b = 100 + i * 40
    cikti += k.besle(satir("karsi", b, b + 6, "Evet bunu da perşembe günü konuşuruz evet", "Ayşe Deneme"))
    cikti += k.besle(satir("ben", b + 2, b + 3.2, "Evet.", "Ali Örnek"))
ok("Kesme: tek ortak sözcük üst üste YANKI üretmez", not any(x.startswith("YANKI") for x in cikti), cikti)
ok("Kesme: metin-yankı sayacı yok (ozet'te yanki alanı yok)", "yanki" not in k.ozet() and not hasattr(k, "yanki"), k.ozet())
ok("Kesme: yanki_bildirildi alanı duruyor (izle YANKI'yı bir kez verir)", k.yanki_bildirildi is False)
# söz kesme: kullanıcı karşıyı 3 kez keser (karşı kesildikten sonra kısa sürede susar)
k = Kesme("Ali Örnek"); out = []
for i in range(3):
    b = 1000 + i * 60
    out += k.besle(satir("karsi", b, b + 6, "Teklifin ayrıntılarını şimdi tek tek anlatayım", "Ayşe Deneme"))
    out += k.besle(satir("ben", b + 2, b + 7, "Bir saniye, fiyat kısmını sonra konuşalım lütfen", "Ali Örnek"))
out += k.tik(1000 + 3 * 60 + 60)
ok("Kesme: söz kesme hâlâ çalışır (KESME olayı)", any(x.startswith("KESME") for x in out) and k.ozet()["ben_kesti"] >= 3, f"{out} {k.ozet()}")

# --- 2) yanki_kart_mi ----------------------------------------------------------------------------------------------------------------------------------------------
kart = tc["yanki_kart_mi"]
KUL = {"konus": {"kulaklik": True}}; HOP = {"konus": {"kulaklik": False}}
ok("kart: önceki toplantıların birikmiş whisper.yanki'si (40) yeni toplantıda kart üretmez", kart({"yanki": 40, "yanki_toplanti": 0, "yanki_ses_toplanti": 0}, HOP, {"n": None}) == 0)
ok("kart: hoparlörde bu toplantıda 3 yankı → kart", kart({"yanki": 43, "yanki_toplanti": 3, "yanki_ses_toplanti": 0}, HOP, {"n": None}) == 3)
ok("kart: tek yankı yetmez (≥ 2)", kart({"yanki": 1, "yanki_toplanti": 1, "yanki_ses_toplanti": 1}, HOP, {"n": None}) == 0)
ok("kart: kulaklık + ses düzeyinde yankı yok → kart yok (metin kuralı 5 saydı)", kart({"yanki": 5, "yanki_toplanti": 5, "yanki_ses_toplanti": 0}, KUL, {"n": None}) == 0)
ok("kart: kulaklık + ses düzeyinde yankı var → kart", kart({"yanki": 5, "yanki_toplanti": 5, "yanki_ses_toplanti": 2}, KUL, {"n": None}) == 5)
ok("kart: masaüstü mikrofonun kulaklık bilgisi de sayılır", kart({"yanki_toplanti": 5, "yanki_ses_toplanti": 0}, {"masaustu_mic": {"kulaklik": True}}, {"n": None}) == 0)
taban = {"n": None}
ok("kart (eski aktarıcı, alan yok): ilk görülen 40 taban, kart yok", kart({"yanki": 40}, HOP, taban) == 0 and taban["n"] == 40)
ok("kart (eski aktarıcı): tabandan 2 artınca kart", kart({"yanki": 42}, HOP, taban) == 2)
ok("kart: whisper bilgisi yoksa taban kurulmaz", kart({}, HOP, {"n": None}) == 0)

# --- 3) YANKI_TP (toplantıya özgü sayaç) ---------------------------------------------------------------------------------------------------------------------------
wh = {"re": re, "threading": threading, "time": time, "STATE": {"whisper": {"yanki": 0}}, "TOPLANTI": {"aktif": {"id": "k1"}}, "print": lambda *a, **k: None}
al("aktarici/sozluk.py", {"_nc", "sade"}, wh)
al("aktarici/whisper-hat.py", {"YANKI_KAPSAM", "_yk", "_yanki_mi", "YANKI_TP", "_yanki_kayit", "yanki_toplanti_sifirla", "yanki_toplanti_view", "_yanki_say",
                               "yanki_metin_kurali", "_yanki_bosalt"}, wh)
wh["STATE"]["whisper"]["yanki"] = 37  # önceki toplantılardan birikmiş
wh["yanki_toplanti_sifirla"]("k1")
wh["_yanki_say"]("Evet."); wh["_yanki_say"]("", ses=True); wh["_yanki_say"]("Merhabalar herkese.")
v = wh["yanki_toplanti_view"]()
ok("sayaç: bu toplantıda 3 (1 ses düzeyinde), toplam 40", v == {"yanki_toplanti": 3, "yanki_ses_toplanti": 1} and wh["STATE"]["whisper"]["yanki"] == 40, f"{v} {wh['STATE']['whisper']}")
wh["TOPLANTI"]["aktif"] = {"id": "k2"}
ok("sayaç: yeni kayıt (k2) açılınca görünüm 0 (sıfırlama çağrılmadan da)", wh["yanki_toplanti_view"]() == {"yanki_toplanti": 0, "yanki_ses_toplanti": 0})
wh["yanki_toplanti_sifirla"]("k2"); wh["_yanki_say"]("Tamam.")
ok("sayaç: yeni toplantıda yalnız kendi yankısı (1)", wh["yanki_toplanti_view"]() == {"yanki_toplanti": 1, "yanki_ses_toplanti": 0})
wh["TOPLANTI"]["aktif"] = {"id": "k3"}; wh["_yanki_say"]("Evet.")
ok("sayaç: kimlik değişince _yanki_say kendisi sıfırlar", wh["yanki_toplanti_view"]() == {"yanki_toplanti": 1, "yanki_ses_toplanti": 0})
ok("sayaç: toplantı başında aktarıcı sıfırlıyor (toplanti.py _kayit_ac)", "yanki_toplanti_sifirla(a[\"id\"])" in open(os.path.join(KOD, "aktarici/toplanti.py"), encoding="utf-8").read())
ok("sayaç: /status whisper görünümünde", "**yanki_toplanti_view()" in open(os.path.join(KOD, "aktarici/whisper-hat.py"), encoding="utf-8").read())

# --- 4) _yanki_bosalt ses düzeyi bölgesine göre ---------------------------------------------------------------------------------------------------------------------
YAZILAN = []
wh.update(_whisper_yaz=lambda is_, metin, ses=None, model=None: YAZILAN.append(metin), _karsi_bekleniyor=lambda t0, t1: False,
          _yt_ara_suz=lambda is_, metin: " ".join(w for w in metin.split() if w.lower().strip(".,") != "evet"))
def bosalt(bolge, ben="Evet.", karsi="Evet, bunu perşembe günü konuşuruz."):
    YAZILAN.clear(); wh["TOPLANTI"]["aktif"] = {"id": "b-" + str(bolge) + ben}; wh["YANKI_KARSI"] = [(10.0, 14.0, wh["_yk"](karsi), [])]
    is_ = {"t0": 11.0, "t1": 12.0, **({"yt_bolge": bolge} if bolge is not None else {})}
    wh["YANKI_BEKLEYEN"] = [(is_, ben, None, None, 0.0)]; wh["YANKI_LOCK"] = threading.Lock()
    wh["_yanki_bosalt"](zorla=True); return list(YAZILAN), wh["yanki_toplanti_view"]()["yanki_toplanti"]
y, n = bosalt("yankisiz")
ok("bosalt: yankısız bölgede kullanıcının tek \"Evet.\"i atılmaz, sayılmaz", y == ["Evet."] and n == 0, f"{y} {n}")
y, n = bosalt(None, "Evet.", "Evet.")
ok("bosalt: bölge yok (eski yol) — gerçek tek sözcüklük yankı atılır, sayılır", y == [] and n == 1, f"{y} {n}")
y, n = bosalt(None, "Bütçeyi gelecek hafta netleştireceğiz.", "Bütçeyi gelecek hafta netleştireceğiz, teklif cuma gelir.")
ok("bosalt: bölge yok — çok sözcüklü yankı atılır", y == [] and n == 1, f"{y} {n}")
y, n = bosalt("yankisiz", "Bütçeyi gelecek hafta netleştireceğiz.", "Bütçeyi gelecek hafta netleştireceğiz, teklif cuma gelir.")
ok("bosalt: yankısız bölgede metin benzese de yazılır (ses ölçümü yankı görmedi)", y == ["Bütçeyi gelecek hafta netleştireceğiz."] and n == 0, f"{y} {n}")
y, n = bosalt("ara", "Evet olur", "Evet, bunu perşembe günü konuşuruz.")
ok("bosalt: ara bölge kendi süzgeciyle (yalnız ortak sözcük çıkar)", y == ["olur"] and n == 0, f"{y} {n}")
ok("metin kuralı: yankisiz/ara hayır, None evet", [wh["yanki_metin_kurali"](b) for b in ("yankisiz", "ara", None)] == [False, False, True])

print(f"yankı (toplantı): {'✓ hepsi geçti' if not HATA else f'{len(HATA)} kaldı: ' + '; '.join(HATA)}")
sys.exit(1 if HATA else 0)
