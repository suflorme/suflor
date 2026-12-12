#!/usr/bin/env python3
# İkinci dalga (9 Kasım): asistanın KAYIT komutlarından sesle toplantı başlat/bitir (toplanti_baslat, toplanti_bitir) ve sesli onay katmanı. Onaylı; hiçbiri bir şey göndermez.
# Kalkan komutlar (kayit_taslak, gundem_ekle, karar/iş komutları) izin listesinde yok. İşlev düzeyinde: aktarici/notlar.py (+ izin.py, brifing-ses.py'nin ilgili dilimleri) sahte ad alanında çalışır.
# aktarici/notlar.py (toplanti_*), izin.py (izin_iste), brifing-ses.py (soru_baslat, KAYIT_FIIL_OZEL) değişince koştur:
#   PYTHONDONTWRITEBYTECODE=1 python3 test/ikinci-dalga.py      (kaldı → çıkış 1)
import datetime, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.parse
sys.dont_write_bytecode = True
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, KOD)
T = os.path.realpath(tempfile.mkdtemp(prefix="dalga-")); d = os.path.join(T, "canli"); os.makedirs(d); HATA = []; AT = chr(64)
def ok(ad, k):
    print(("✓ " if k else "✗ ") + ad)
    if not k: HATA.append(ad)
os.environ["SUFLOR_TEST_BASLAT"] = "1"
ayar_yol = os.path.join(T, "ayar.json"); json.dump({"ad": "Deniz T", "alan": "Deneme", "eposta_adres": "deniz.t" + AT + "firma.test"}, open(ayar_yol, "w")); os.environ["SUFLOR_AYAR"] = ayar_yol
import yapi  # _etkinlik_zamani (takvim olayının başlangıcı)
simdi = datetime.datetime.now().astimezone()
def ev(i, baslik, sa, kisi=3, **ek): return dict({"id": i, "baslik": baslik, "baslangic": (simdi + datetime.timedelta(hours=sa)).isoformat(), "bitis": (simdi + datetime.timedelta(hours=sa + 1)).isoformat(), "kisi_sayisi": kisi,
                                                  "katilimcilar": ["Ayla Kurgu", "Deniz T"], "katilimci_eposta": []}, **ek)
TAKVIM = [ev("e1", "Haftalık Operasyon", 3), ev("e2", "Executive Planning Toplantısı", 26), ev("e3", "Executive Planning Toplantısı", 120), ev("e4", "Executive Review", 50), ev("e5", "Yarın Sabah Sync", 30)]
izin_iste_log, TOP = [], {"aktif": None}; karar_sira = ["onaylandi"]; kayit_log = {"bitir": [], "baslat": []}
import threading as _th
ns = {"gizli_acik": lambda: False,  # 19 Kasım: gizli kip denetimi fail-closed (işlev yoksa gizli sayılır)
      "AYAR": {"ad": "Deniz T"}, "_t": lambda a, b: a, "re": re, "os": os, "json": json, "time": time, "datetime": datetime, "threading": _th, "subprocess": subprocess, "urllib": urllib, "BASE": d, "LOCK": _th.Lock(), "KONUS": {},
      "_yapi_mod": lambda: yapi, "_kem_takvim": lambda: TAKVIM, "_izin_kayit": lambda o: None, "print": lambda *a, **k: None}
import baglayici as _bag; ns["_baglayici_mod"] = lambda: _bag
def izin_iste(tur, ne, ayrinti=None, sesli=True, oturum=False, sure_sn=None, toplantida_sesli=False):
    izin_iste_log.append({"tur": tur, "ne": ne, "ayrinti": ayrinti, "sesli": sesli, "toplantida_sesli": toplantida_sesli}); return f"i{len(izin_iste_log)}"
ns["izin_iste"] = izin_iste; ns["izin_bekle"] = lambda iid: karar_sira[0]
ns["toplanti_durum"] = lambda: (TOP["aktif"] or {}).get("durum") or "bos"; ns["TOPLANTI"] = TOP
ns["toplanti_bitir"] = lambda neden, dosya=None: (kayit_log["bitir"].append(neden), True)[1]
def baslat(p): kayit_log["baslat"].append(p); return {"ok": True}
ns["baslat"] = baslat
exec(open(os.path.join(KOD, "aktarici", "notlar.py"), encoding="utf-8").read(), ns)
dog, uyg, etk = ns["kayit_dogrula"], ns["kayit_uygula"], ns["kayit_etiketleri"]
def acici(): a = list(ns["TASLAK_ACICI"]); ns["TASLAK_ACICI"].clear(); return a
try:
    ok("kalkan komutlar (kayit_taslak, gundem_ekle) izin listesinde ve asistanın kuralında yok; kalanlar var", not any(k in ns["KAYIT_KOMUTLAR"] or k in ns["KAYIT_KURAL"]["tr"] for k in ("kayit_taslak", "gundem_ekle"))
       and all(k in ns["KAYIT_KOMUTLAR"] and k in ns["KAYIT_KURAL"]["tr"] and k in ns["KAYIT_KURAL"]["en"] for k in ("toplanti_baslat", "toplanti_bitir")))
    h, e = dog("kayit_taslak", {"id": "s1", "kanal": "teams", "govde": "Selam"}); ok("kayit_taslak artık izinli komut değil", h is None and "izinli olmayan" in e)
    # --- 3) toplantı bitir / başlat ----------------------------------------------------------------------------------------------------------------------------------------------------
    TOP["aktif"] = None; h, e = dog("toplanti_bitir", {}); ok("toplantı yokken bitir kibarca reddedilir", h is None and "süren" in e)
    okk, ne = uyg({"komut": "toplanti_bitir", "arg": {}}); ok("toplantı yokken onay gelse de bitirilmez (uygulamada yeniden denetlenir)", okk is False and not kayit_log["bitir"])
    TOP["aktif"] = {"durum": "bitiyor", "ad": "X"}; h, e = dog("toplanti_bitir", {}); ok("toplantı zaten bitiyorsa reddedilir", h is None and "bitiyor" in e)
    TOP["aktif"] = {"durum": "suruyor", "ad": "Haftalık Operasyon"}; h, e = dog("toplanti_bitir", {}); ok("toplantı sürerken bitir kurulur, özette toplantı adı", e is None and "Haftalık Operasyon" in h["ozet"])
    h, e = dog("toplanti_bitir", {"x": "y"}); ok("bitir argüman almaz", h is None)
    karar_sira[0] = "reddedildi"; izin_iste_log.clear(); kayit_log["bitir"].clear()
    cev = etk('Soruyorum. [KAYIT: {"komut": "toplanti_bitir", "arg": {}, "neden": "Kullanıcı bitir dedi"}]', {"kaynak": "bas", "sesli": True, "toplantida": True}); time.sleep(0.4)
    ok("toplantı sürerken sesli tur: kart sesli (toplantida_sesli) açılır; «hayır» → toplantı bitirilmez", len(izin_iste_log) == 1 and izin_iste_log[0]["sesli"] is True and izin_iste_log[0]["toplantida_sesli"] is True and not kayit_log["bitir"] and "Onayını bekliyor" in cev)
    karar_sira[0] = "onaylandi"; izin_iste_log.clear(); ns["KAYIT_SORULAN"].clear()
    etk('[KAYIT: {"komut": "toplanti_bitir", "arg": {}, "neden": "x"}]', {"kaynak": "bas", "sesli": True, "toplantida": True}); time.sleep(0.5)
    ok("açık «evet» (onay) gelince toplantı bir kez bitirilir", kayit_log["bitir"] == ["elle bitirildi (sesle)"])
    izin_iste_log.clear(); karar_sira[0] = "reddedildi"; ns["KAYIT_SORULAN"].clear()
    etk('[KAYIT: {"komut": "toplanti_bitir", "arg": {}, "neden": "x"}]', {"kaynak": "yazili", "yazili": True}); ns["KAYIT_SORULAN"].clear()
    ok("yazılı turda kart sesli değildir (yalnız panoda tık)", len(izin_iste_log) == 1 and izin_iste_log[0]["sesli"] is False and not izin_iste_log[0]["toplantida_sesli"])
    izin_iste_log.clear(); ns["KAYIT_SORULAN"].clear()
    etk('[KAYIT: {"komut": "toplanti_bitir", "arg": {}, "neden": "x"}]', {"kaynak": "bas", "sesli": False, "toplantida": True})
    ok("toplantıda kulaklık yoksa (tur.sesli yok) sesli sorulmaz, yalnız kart", len(izin_iste_log) == 1 and izin_iste_log[0]["sesli"] is False)
    izin_iste_log.clear(); ns["KAYIT_SORULAN"].clear()
    etk('[KAYIT: {"komut": "toplanti_bitir", "arg": {}, "neden": "x"}]', {"kaynak": "bas", "sesli": True, "karsi": "Ali"})
    ok("karşı tarafın sorusunda bitirme önerisi yok sayılır", not izin_iste_log)
    ns["gizli_acik"] = lambda: True; h, e = dog("toplanti_bitir", {}); ok("gizli kipte de bitirme çalışır ama toplantı adı yazılmaz", e is None and "Haftalık" not in h["ozet"])
    ns["KAYIT_SORULAN"].clear(); izin_iste_log.clear(); karar_sira[0] = "reddedildi"
    cev = etk('[KAYIT: {"komut": "ozet_duzelt", "arg": {"ozet": "x", "eski": "aa", "yeni": "bb"}, "neden": "x"}] [KAYIT: {"komut": "toplanti_bitir", "arg": {}, "neden": "x"}]', {"kaynak": "bas", "sesli": True, "toplantida": True}); time.sleep(0.3)
    ok("gizli kipte yalnız toplanti_bitir/baslat geçer, içerik yazan komutlar yok sayılır", len(izin_iste_log) == 1 and izin_iste_log[0]["ayrinti"]["komut"] == "toplanti_bitir" and "Gizli kip açık" in cev); ns.__setitem__("gizli_acik", lambda: False)
    # başlat
    TOP["aktif"] = {"durum": "suruyor", "ad": "Haftalık Operasyon"}; h, e = dog("toplanti_baslat", {}); ok("toplantı sürerken başlat reddedilir (zaten sürüyor)", h is None and "sürüyor" in e)
    TOP["aktif"] = None; TAKVIM[:] = [ev("eS", "Şimdiki Sync", -0.1), ev("eG", "Geç Toplantı", 5)]
    h, e = dog("toplanti_baslat", {}); ok("başlat: takvimde şimdi başlayan toplantı varsa onunla (özette ad, olay kimliği)", e is None and h["olay"] == "eS" and "Şimdiki Sync" in h["ozet"])
    okk, ne = uyg({"komut": "toplanti_baslat", "arg": {}}); ok("onaydan sonra elle Başlat yolu (baslat) bir kez çağrılır, olay kimliğiyle", okk and kayit_log["baslat"] == [{"olay": "eS"}])
    kayit_log["baslat"].clear(); TAKVIM[:] = []; h, e = dog("toplanti_baslat", {}); okk, ne = uyg({"komut": "toplanti_baslat", "arg": {}})
    ok("takvimde yakın toplantı yoksa konusuz Başlat (adı Başlat kendisi verir)", e is None and okk and kayit_log["baslat"] == [{}])
    kayit_log["baslat"].clear(); okk, ne = uyg({"komut": "toplanti_baslat", "arg": {"konu": "Deneme Sohbet"}}); ok("konu verilirse Başlat o konuyla", okk and kayit_log["baslat"] == [{"konu": "Deneme Sohbet"}])
    # --- 4) sesli onay katmanı (izin.py + brifing-ses.py dilimleri) ------------------------------------------------------------------------------------------------------------------------
    iz = open(os.path.join(KOD, "aktarici", "izin.py"), encoding="utf-8").read(); soru_log = []; top_v = [True]
    ns3 = {"os": os, "json": json, "time": time, "datetime": datetime, "threading": threading, "AYAR": {}, "BASE": d, "LOCK": threading.Lock(), "_t": lambda a, b: a, "EYLEM_TUR": {}, "EYLEM_SORU": {}, "EYLEM_FIIL": {},
           "eylem_ekle": lambda o: dict(o, id="e1", durum="bekliyor"), "_eylem_yama": lambda *a, **k: None, "add_card": lambda c: None, "kart_bildir": lambda: None, "write": lambda *a, **k: None,
           "toplanti_var": lambda: top_v[0], "soru_baslat": lambda ids, zorla=False: soru_log.append((ids, zorla)), "print": lambda *a, **k: None}
    exec(iz, ns3); ns3["izin_iste"]("kayit", "x", {"komut": "toplanti_bitir"}, sesli=True); n_ = len(soru_log)
    ns3["izin_iste"]("kayit", "x", {"komut": "toplanti_bitir"}, sesli=True, toplantida_sesli=True)
    ok("izin_iste: toplantıda normalde sesli soru yok; toplantida_sesli ile zorla sorulur; toplantı dışında eskisi gibi", n_ == 0 and soru_log == [(["e1"], True)] and (top_v.__setitem__(0, False) or ns3["izin_iste"]("kayit", "x", {}, sesli=True) or soru_log[-1] == (["e1"], False)))
    bs = open(os.path.join(KOD, "aktarici", "brifing-ses.py"), encoding="utf-8").read()
    dilim = bs[bs.index("def _izin_turu(x):"):bs.index("def _yeniden_sor(")]; dil2 = bs[bs.index("def soru_baslat("):bs.index("def soru_sonraki(")]
    ns4 = {"json": json, "re": re, "datetime": datetime, "AYAR": {"ad": "Deniz T", "konusma": True}, "ARAYUZ_DILI": "tr", "_t": lambda a, b: a, "LOCK": threading.Lock(), "SORU": {"liste": [], "aktif": None},
           "EYLEM_FIIL": {"kayit_izin": (("Kayda yazayım mı?", "Yazıyorum.", "Peki, yazmıyorum."), ("Shall I write it to the records?", "Writing it.", "Okay, not writing it.")), "diger": (("Yapayım mı?", "Yapıyorum.", "Peki, yapmıyorum."), ("", "", ""))},
           "_cumle": lambda x: " ".join(str(x or "").split()), "_ses_serbest": lambda: False, "soru_sonraki": lambda: ns4.setdefault("sonraki", 0) or ns4.__setitem__("sonraki", ns4["sonraki"] + 1)}
    exec(dilim, ns4); exec(dil2, ns4); ns4["kullanici_ilk_ad"] = lambda: "Deniz"
    x_ = {"id": "e9", "tur": "izin", "baslik": "Kayda yazayım mı? toplantı bitirilir", "ayrinti": json.dumps({"izin": "kayit", "komut": "toplanti_bitir", "ozet": "«X» toplantısı bitirilir", "neden": "bitir dedi"})}
    ok("sesli soru metni: «Deniz, toplantıyı bitireyim mi?» (kayda yazayım mı değil); onay/red sözleri kendi cümlesi", ns4["_soru_metni"](x_) == "Deniz, toplantıyı bitireyim mi?" and ns4["_fiil_x"](x_)[1] == "Bitiriyorum." and ns4["_fiil_x"](x_)[2] == "Peki, bitirmiyorum.")
    x2 = dict(x_, ayrinti=json.dumps({"izin": "kayit", "komut": "ozet_duzelt", "ozet": "«Y» düzeltilir", "neden": "n"}))
    ok("diğer kayıt kartlarının (özet düzeltme) sorusu değişmedi (Kayda yazayım mı?)", ns4["_fiil_x"](x2)[0] == "Kayda yazayım mı?" and "Kayda yazayım mı?" in ns4["_soru_metni"](x2))
    ns4["soru_baslat"](["e9"]); a0 = ns4["SORU"]["liste"][:]; ns4["soru_baslat"](["e9"], zorla=True)
    ok("soru_baslat: toplantıda (ses serbest değil) soru sorulmaz; zorla verilirse sorulur", a0 == [] and ns4["SORU"]["liste"] == ["e9"] and ns4.get("sonraki") == 1)
    ok("hiçbir yerde gönderme komutu yok (e-posta/Teams yeni kodda yalnız açar)", not re.search(r"\bsend_message|outlook_send|\bsend_draft|osascript|NSAppleScript|\bsmtplib|\.sendmail", open(os.path.join(KOD, "aktarici", "notlar.py"), encoding="utf-8").read()))
finally: shutil.rmtree(T, ignore_errors=True)
print("ikinci-dalga: ✓ hepsi geçti" if not HATA else f"ikinci-dalga: ✗ {len(HATA)} kaldı")
sys.exit(1 if HATA else 0)
