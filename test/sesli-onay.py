#!/usr/bin/env python3
# Sesli onay Aşama 1b (6 Kasım): "evet ama …" düzeltmesi — kota harcamadan (Claude yerine SUFLOR_TEST_DUZELT sahte model cevabı), Whisper'sız.
#  1) sesli_duzeltme ayrıştırma tablosu (düzeltme / yalın evet-hayır-sonra değişmedi)
#  2) süreç içi düzenek (brifing-ses.py sesli_cevap + talimat.py): "evet ama saat 3'te olsun" → onaylanmaz, kuralla ya da (sahte) modelle düzeltilir, teyit sorulur, "evet" düzeltilmiş işi onaylar;
#     "hayır, yeni istek" de düzeltme; yalın evet/hayır eskisi gibi; model cevap vermezse eski öneri aynen bekler
#  3) sesle iş ekleme kalktı: talimat.py'de iş ayrıştırma kalmadığı denetlenir
#   PYTHONDONTWRITEBYTECODE=1 python3 test/sesli-onay.py
import ast, contextlib, datetime, glob, io, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, threading, time, urllib.request
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bosport import bos_port
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = bos_port(8786)
T = tempfile.mkdtemp(prefix="sesli-onay-"); canli = os.path.join(T, "canli"); os.makedirs(canli); HATA = []
def ok(ad, k):
    print(("✓ " if k else "✗ ") + ad, flush=True)
    if not k: HATA.append(ad)
bs = open(os.path.join(KOD, "aktarici", "brifing-ses.py"), encoding="utf-8").read(); ts = open(os.path.join(KOD, "aktarici", "talimat.py"), encoding="utf-8").read()
# 1) ayrıştırma
_ad = {"SES_CEVAP", "SES_PEKISTIRME", "SES_AMA", "SES_DOLGU", "SES_DUZELT_BAS", "sesli_ayir", "sesli_duzeltme", "sesli_cevap", "EYLEM_FIIL", "SORU_YENIDEN", "SORU_UZUN", "SORU_BIRAK", "SORU",
       "kullanici_ilk_ad", "_eylem_fiil", "_izin_turu", "_kayit_izin", "_fiil_x", "_soru_metni", "_yeniden_sor", "_cumle"}
def sec(kaynak, adlar): return ast.Module([n for n in ast.parse(kaynak).body if (isinstance(n, ast.Assign) and any(getattr(x, "id", None) in adlar for x in n.targets)) or (isinstance(n, ast.FunctionDef) and n.name in adlar)], [])
EY = []; SOYLENEN = []; KONUS = []; KARAR = []; GUN = datetime.date.today()
def _yama(x, **k): x.update(k)
def ekle(p): x = dict(p, id="e1790000000%04dab" % len(EY), at=datetime.datetime.now().isoformat(timespec="seconds"), durum="bekliyor", file=None); EY.append(x); return x
def karar(p, kaynak): x = next(x for x in EY if x["id"] == p["id"]); x["durum"] = p["durum"]; KARAR.append((p["id"], p["durum"], kaynak))
ns = {"re": re, "os": os, "json": json, "time": time, "datetime": datetime, "subprocess": subprocess, "threading": threading, "urllib": urllib, "AYAR": {"ad": "Deniz T"}, "ARAYUZ_DILI": "tr", "_t": lambda a, b: a,
      "BASE": tempfile.mkdtemp(), "LOCK": threading.RLock(), "EYLEMLER": EY, "_eylem_yama": _yama, "write": lambda x: None, "toplanti_var": lambda: False, "GERI_AL_SN": 0, "CARDS": [],
      "EYLEM_TUR": {"yapilacak": "Yapılacak", "takvim": "Takvim", "is": "İş", "oturum": "Oturuma talimat"}, "eylem_sonuc": lambda p: None, "soru_baslat": lambda ids: None,
      "seslendir": lambda m, *a, **k: SOYLENEN.append(m), "add_card": lambda c: None, "eylem_ekle": ekle, "eylem_gorunen": lambda: EY, "eylem_karar": karar,
      "_konus_kur": lambda **k: KONUS.append(k), "soru_sonraki": lambda: None, "soru_bitir": lambda n: None}
exec(compile(sec(bs, _ad), "brifing-ses", "exec"), ns)
TABLO = [("Evet ama saat üçte olsun.", True), ("Olur ama Ali'ye değil Ayşe'ye.", True), ("Tamam, konuyu şöyle yaz: bütçe onayı bekliyor.", True), ("Evet, Ali'nin raporunu da ekle lütfen.", True),
         ("Hayır, yarın cuma yap.", True), ("Hayır, Ayşe'ye gönder.", True), ("Evet ama sonra bildir.", False), ("Ama saat üçte olsun.", True), ("Evet gönder ama önce bana oku", True),
         ("Evet.", False), ("Evet, yaz.", False), ("Hayır.", False), ("Hayır, gerek yok.", False), ("Sonra.", False), ("Hayır hayır, gönderme bunu.", False), ("Evet yazma.", False), ("Evet ama.", False),
         ("Hayır, bunu şimdi değil.", False), ("Evet, evet, gönder. Kabul ediyorum, ilet.", False), ("Bunu yarın sabah ilk iş olarak yaz.", False), ("Sus.", False), ("Hepsini onayla.", False), ("", False)]
yanlis = [(m, b) for m, b in TABLO if bool(ns["sesli_duzeltme"](m)) != b]
ok(f"sesli_duzeltme tablosu {len(TABLO) - len(yanlis)}/{len(TABLO)}" + (f" — yanlış: {yanlis}" if yanlis else ""), not yanlis)
ok("yalın evet/hayır/sonra sınıfı (sesli_ayir) değişmedi", [ns["sesli_ayir"](m) for m in ("Evet.", "Hayır.", "Sonra.", "Evet ama saat üçte olsun.", "Evet, yaz.")] == ["onay", "red", "sonra", "uzun", "onay"])
# 2) süreç içi düzenek (brifing-ses.py'nin sesli bölümü + talimat.py aynı ad alanında; relay.py'deki gibi)
n2 = ns
exec(compile(ts, "talimat.py", "exec"), n2)
n2["SORU"].update(liste=[], aktif=None, t=0)
def bekle(f, sn=5):
    t0 = time.time()
    while time.time() - t0 < sn and not f(): time.sleep(0.05)
    return f()
def sor(x, metin):  # sesli cevap → hemen okunan cevap; düzeltme iş parçacığı bitene dek bekle
    n2["SORU"]["aktif"] = x["id"]; SOYLENEN.clear(); KONUS.clear()
    with contextlib.redirect_stdout(io.StringIO()): c = n2["sesli_cevap"](metin, x["id"])
    bekle(lambda: "duzeltme" not in n2["SORU"]); time.sleep(0.1); return c
def yeni(tur, baslik, ay=None, kim=None):
    x = ekle({"tur": tur, "baslik": baslik, "ayrinti": json.dumps(ay, ensure_ascii=False) if ay is not None else "", "kim": kim}); x["yerel"] = True if tur in ("yapilacak", "is", "oturum") else False; return x
Z = (datetime.datetime.now() + datetime.timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
# 2a) saatli yapılacak: yalın saat değişimi → kural (model çağrısı yok: SUFLOR_TEST_DUZELT yok)
os.environ.pop("SUFLOR_TEST_DUZELT", None)
x = yeni("yapilacak", "Ali'yi ara", {"hedef": None, "metin": "Ali'yi ara", "zaman": Z.strftime("%Y-%m-%dT%H:%M")})
c = sor(x, "Evet ama saat 3'te olsun.")
a = json.loads(x["ayrinti"])
ok(f"evet ama saat üçte → onaylanmadı, saat kuralla 15:00 (gün aynı): {a.get('zaman')}", x["durum"] == "bekliyor" and not KARAR and a["zaman"] == Z.strftime("%Y-%m-%dT") + "15:00" and c == "Düzeltiyorum.")
ok(f"teyit sorusu sesli okundu: {SOYLENEN[-1:]}", any("saat 15.00 olarak ekliyorum, tamam mı?" in m for m in SOYLENEN) and x.get("duzeltildi") is True)
ok("teyitten sonra soru hâlâ aynı işte, 'evet' düzeltilmiş işi onaylar", n2["SORU"]["aktif"] == x["id"] and (sor(x, "Evet.") or True) and x["durum"] == "onaylandi" and KARAR[-1] == (x["id"], "onaylandi", "ses"))
# 2b) yalnız gün: saat kalır
x = yeni("yapilacak", "Ali'yi ara", {"hedef": None, "metin": "Ali'yi ara", "zaman": Z.strftime("%Y-%m-%dT%H:%M")}); KARAR.clear()
sor(x, "Olur ama yarın olsun."); a = json.loads(x["ayrinti"]); y1 = (GUN + datetime.timedelta(days=1)).isoformat()
ok(f"yalnız gün söylendi → gün yarın, saat 10:00 kaldı: {a['zaman']}", a["zaman"] == y1 + "T10:00" and x["durum"] == "bekliyor")
# 2c) serbest düzeltme (kural yetmez) → model: Claude'a öneri + düzeltme gider, cevap uygulanır
sahte = os.path.join(T, "sahte-model.txt"); os.environ["SUFLOR_TEST_DUZELT"] = sahte
open(sahte, "w").write('Tamam.\n{"baslik": "Ayşe\'ye teklif gönder", "metin": "Ayşe\'ye teklifi gönder", "teyit": "Ayşe\'ye gönderiyorum, tamam mı?"}')
x = yeni("oturum", "Ali'ye teklifi gönder", {"hedef": "proje", "etiket": "proje oturumu", "metin": "Ali'ye teklifi gönder"}); KARAR.clear()
sor(x, "Olur ama Ali'ye değil Ayşe'ye."); a = json.loads(x["ayrinti"])
ok(f"model düzeltmesi: ileti metni ve başlık güncellendi, onaylanmadı: {x['baslik']!r}", x["baslik"] == "Ayşe'ye teklifi gönder" and a["metin"] == "Ayşe'ye teklifi gönder" and a["hedef"] == "proje" and x["durum"] == "bekliyor" and not KARAR)
ok("model teyit cümlesi okundu, 'tamam mı?' ile bitiyor", SOYLENEN[-1] == "Ayşe'ye gönderiyorum, tamam mı?")
# 2d) yerel olmayan tür (toplantı oturumunun uyguladığı): başlık + ayrıntı güncellenir
open(sahte, "w").write('{"baslik": "Perşembe 15.00 tekrar toplantısı", "ayrinti": "Perşembe 15.00, Ali ve Ayşe", "teyit": "Perşembe saat 15.00 olarak ekliyorum."}')
x = yeni("takvim", "Perşembe 14.00 tekrar toplantısı", None); x["ayrinti"] = "Perşembe 14.00, Ali ve Ayşe"; sor(x, "Evet ama saat üçte olsun, öğleden sonra.")
ok(f"takvim: başlık ve ayrıntı güncellendi, teyit '?' ile: {SOYLENEN[-1]!r}", x["baslik"] == "Perşembe 15.00 tekrar toplantısı" and x["ayrinti"] == "Perşembe 15.00, Ali ve Ayşe" and SOYLENEN[-1].endswith("tamam mı?") and x["durum"] == "bekliyor")
# 2e) hayır + yeni istek de düzeltme (gün söylendi → kural)
x = yeni("yapilacak", "Ali'yi ara", {"hedef": None, "metin": "Ali'yi ara", "zaman": Z.strftime("%Y-%m-%dT%H:%M")}); KARAR.clear(); sor(x, "Hayır, cuma günü yap bunu."); a = json.loads(x["ayrinti"])
ok(f"'hayır, cuma günü yap bunu' → reddedilmedi, düzeltildi (cuma, saat 10:00 kaldı): {a['zaman']}", x["durum"] == "bekliyor" and not KARAR and datetime.datetime.fromisoformat(a["zaman"]).weekday() == 4 and a["zaman"].endswith("T10:00"))
# 2f) model cevap vermezse: eski öneri aynen, iş bekliyor, yeniden soru
open(sahte, "w").write("anlamadım")
x = yeni("oturum", "Raporu ilet", {"hedef": "proje", "metin": "Raporu ilet"}); KARAR.clear(); n2["SORU"]["deneme"] = 0; sor(x, "Evet ama başlığı değiştir bence.")
ok(f"model çıktısı okunamadı: iş değişmedi, onaylanmadı, bir daha soruldu: {SOYLENEN[-1:]}", x["baslik"] == "Raporu ilet" and x["durum"] == "bekliyor" and not KARAR and "emin olayım" in SOYLENEN[-1] and not x.get("duzeltildi"))
# 2g) yalın evet / hayır / sonra eskisi gibi
for m, d in (("Evet.", "onaylandi"), ("Hayır, gerek yok.", "reddedildi")):
    x = yeni("oturum", "Raporu ilet", {"hedef": "proje", "metin": "Raporu ilet"}); KARAR.clear(); sor(x, m)
    ok(f"yalın {m!r} → doğrudan {d}, düzeltme yolu çalışmadı", x["durum"] == d and KARAR[-1][2] == "ses" and not x.get("duzeltildi"))
# 2h) düzeltme hazırlanırken gelen "evet" eski öneriyi onaylamaz
x = yeni("oturum", "Raporu ilet", {"hedef": "proje", "metin": "Raporu ilet"}); KARAR.clear(); n2["SORU"].update(aktif=x["id"], duzeltme=x["id"]); SOYLENEN.clear()
with contextlib.redirect_stdout(io.StringIO()): n2["sesli_cevap"]("Evet.", x["id"])
ok("düzeltme sürerken 'evet' → onay yok, 'bir saniye'", x["durum"] == "bekliyor" and not KARAR and "Bir saniye" in SOYLENEN[-1]); n2["SORU"].pop("duzeltme", None)
# 2i) ayar kapatır
n2["AYAR"]["sesli_duzeltme"] = False; n2["SORU"]["deneme"] = 0; x = yeni("oturum", "Raporu ilet", {"hedef": "proje", "metin": "Raporu ilet"}); KARAR.clear(); sor(x, "Evet ama saat üçte olsun.")
ok("ayar sesli_duzeltme: false → eski davranış (uzun cevap: yeniden sorar, onaylamaz)", x["durum"] == "bekliyor" and not KARAR and "emin olayım" in SOYLENEN[-1]); n2["AYAR"].pop("sesli_duzeltme")
# 3) iş ekleme ("bana iş ekle", "Ali'ye iş ata") kalktı: söz iş kaydına dönüşmez
try:
    exec(ts[ts.index("TALIMAT_FIIL ="):ts.index("def _talimat_kayit")], {"re": re})
except Exception as e: ok(f"talimat.py başlık bölümü yüklenir: {e}", False)
ok("talimat.py: IS_ATA_RX ve _is_kaydet kalmadı", "IS_ATA_RX" not in ts and "_is_kaydet" not in ts and "_is_ek" not in ts)
print("sesli-onay:", "✓ hepsi geçti" if not HATA else f"✗ {len(HATA)} sorun: {HATA}"); sys.exit(1 if HATA else 0)
