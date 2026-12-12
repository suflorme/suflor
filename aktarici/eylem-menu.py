# Suflor.me aktarıcı bölümü: Eylem çağrısı ve hızlı toplantı bağlantısı. Ayrı modül değildir — relay.py bunu kendi ad alanında çalıştırır (bolum("eylem-menu")): AYAR, BASE, BEYIN,
# claude_yolu, BRIFING_APP, beyin_tek, claude_json, claude_yalin (brifing-ses.py) relay.py'nindir.
#   eylem_model: tek model çağrısı (talimat, e-posta taslağı …), Claude kapısından geçer (aktarici/kapi.py).
#   toplanti_hazirla: toplantı raporunun hızlı eylemi (aktarici/toplantilar.py) için Teams / Google Takvim / Zoom bağlantısı; davet GİTMEZ, açılan ekranda gönderen kullanıcıdır.
# v0.262.0 (Söküm 2): kayıt eylem menüsü, belgeden iş önerisi ve kayıt turu kalktı.
EYLEM_ZAMAN_SN = 120
def _kem_takvim(): return takvim_ham()  # takvimin tüm olayları süzgeçsiz (eşleme yapi.py'de); tek okuyucu kisi-modeli.py
def eylem_model(istem, amac=None, soru=None, maske=None, is_adi=None, model=None, zaman=None, sema=None):  # sema: K3 yapılandırılmış cevap şeması (dict; claude-code + destekleyen Brifing yardımcısında --json-schema)  # is_adi: ölçüm iş adı (varsayılan eylem), model: claude-code modeli (varsayılan beyin.prova), zaman: çağrı süresi sn (varsayılan EYLEM_ZAMAN_SN; düşünme turu uzun ister)
    # amac verilirse (talimat) istemin başına kişi modelinin paketi (profil + öğrenilenler …; aktarici/kisi-modeli.py baglam_paketi) eklenir; gizlilik süzgeci pakette.
    # → (ham metin, hata metni ya da None). v0.243.0 (K1): Claude kapısından geçer (aktarici/kapi.py kapi_iste: izin çağrıdan önce, ortak sıra, tek kayıt); iş türü is_adi/amac'tan
    # (kapi_is_turu: talimat, eposta_taslak, eylem …). Kapı engellerse (None, "kapı: <neden>"). Kapının içinden gelen çağrı kapıya yeniden girmez.
    y = globals().get("KAPI_YEREL")
    if "kapi_iste" not in globals() or (y is not None and getattr(y, "is_turu", None)): return _eylem_cagri(istem, amac, soru, maske, is_adi, model, zaman, sema)
    k = kapi_iste(kapi_is_turu(is_adi, amac), lambda: _eylem_cagri(istem, amac, soru, maske, is_adi, model, zaman, sema))
    if k["sonuc"] == "engel": return None, "kapı: " + k["neden"]
    return k["ham"], k["hata"]
def _eylem_cagri(istem, amac=None, soru=None, maske=None, is_adi=None, model=None, zaman=None, sema=None):
    # Tek model çağrısı (prova_model gibi): başka sağlayıcıysa beyin_tek, claude-code ise Brifing.app --istek (Masaüstü izni uygulamada).
    # İstek/çıktı dosyası çağrı başına benzersiz (kapi_dosya; eskiden canli/eylem/istek.json + cikti.json paylaşılıyordu). S141: kapı kuralı "claude" ise metin yalnız claude-code uyarlayıcısına.
    try:
        if amac and "baglam_paketi" in globals():
            paket = baglam_paketi(amac, soru=soru)
            if paket and maske: paket = maske(paket)  # çağıranın kendi gizlilik maskesi (ör. e-posta değerlendirmesinde adres maskesi)
            if paket: istem = paket + "\n" + istem
        y = globals().get("KAPI_YEREL"); is_kapi = getattr(y, "is_turu", None) if y is not None else None
        is_ = is_adi or is_kapi or "eylem"
        yalniz_claude = "kapi_saglayici" in globals() and kapi_saglayici(is_kapi or is_) == "claude"
        sec = BEYIN.secim(AYAR, "prova"); claude_var = bool(claude_yolu()) and os.path.isdir(BRIFING_APP); ham = None
        if sec["tur"] != "claude-code" and not yalniz_claude:
            if "kapi_gercek_cagri" in globals(): kapi_gercek_cagri()
            ham, olc = beyin_tek("prova", sec, istem, json_kip=False, sistem=None, zaman=zaman or EYLEM_ZAMAN_SN)
            if olc and not olc.get("hata"): return ham, None
            if not (claude_var and BEYIN.yedek_var(AYAR, sec)): return None, "yanıt gelmedi"
            print(BEYIN.yedek_satiri("prova", sec, ham if olc else "çıktı okunamadı"))
        if not claude_var: return None, "Claude Code yok"
        d = os.path.join(BASE, "eylem"); t0 = time.time(); model = model or BEYIN.claude_secim(AYAR, "prova")["model"]
        ham = kapi_brifing({"claude": claude_yolu(), "args": BEYIN.prova_args(AYAR, istem, model, sema=sema if sema and "brifing_sema_destek" in globals() and brifing_sema_destek() else None), "cwd": d, "sure": zaman or EYLEM_ZAMAN_SN}, "eylem", zaman or EYLEM_ZAMAN_SN, d)  # v0.244.0: tek Brifing.app istemcisi (kapi.py)
        if ham is None: return None, "Claude yanıt vermedi"
        metin, _ = claude_json(ham, is_, t0, bool(claude_yalin()), "claude-code", model)
        return metin, None
    except Exception as e: return None, e.__class__.__name__
TOPLANTI_PLATFORM = ("teams", "meet", "zoom"); TOPLANTI_SURE_DK = 30
def _at_platformlar():
    l = AYAR.get("toplanti_platformlari"); l = l if isinstance(l, list) else []
    out = [p for p in dict.fromkeys(str(a).strip().lower() for a in l) if p in TOPLANTI_PLATFORM]
    return out or list(TOPLANTI_PLATFORM)
def _at_zoom():
    u = str(AYAR.get("zoom_baglanti") or "").strip()
    return u if re.match(r"^https://[^\s]{4,300}$", u) else ""
def toplanti_hazirla(x, platform, davetli, simdi=None, en=False, zoom_baglanti="", acil=True):
    # saf işlev: kayıt + platform + davetliler → {"url", "kopyala"?, "konu", "gundem", "baslangic", "bitis"}; ağa dokunmaz. acil=False: konuya "Acil:" eklenmez (toplantı raporunun hızlı eylemi)
    import urllib.parse; Q = lambda t: urllib.parse.quote(str(t), safe="")
    simdi = (simdi or datetime.datetime.now().astimezone()).replace(second=0, microsecond=0); bit = simdi + datetime.timedelta(minutes=TOPLANTI_SURE_DK)
    metin = str(x.get("metin") or "")
    metin = re.sub(r"\s*\(teyit bekliyor(?:\s*[—-]\s*.*)?\)\s*$", "", metin).strip()
    es = [str(d.get("eposta") or "").strip().lower() for d in davetli if "@" in str(d.get("eposta") or "")][:10]
    konu = ((("Urgent: " if en else "Acil: ") if acil else "") + metin[:70]).strip()[:120]
    top = str(x.get("baslik") or "").strip(); gun = x.get("tarih") or ""
    try: gun = _at_tarih(gun, en)
    except Exception: pass
    yer = f"{top} ({gun})" if top and gun else top or gun
    gundem = (("Agenda: " if en else "Gündem: ") + metin[:500]) + (("\n" + (f"Source: {yer}" if en else f"Kaynak: {yer} toplantısı")) if yer else "")
    out = {"konu": konu, "gundem": gundem, "baslangic": simdi.isoformat(timespec="seconds"), "bitis": bit.isoformat(timespec="seconds")}
    if platform == "teams":
        out["url"] = ("https://teams.microsoft.com/l/meeting/new?subject=" + Q(konu) + "&attendees=" + ",".join(Q(e) for e in es) + "&startTime=" + Q(out["baslangic"]) + "&endTime=" + Q(out["bitis"]) + "&content=" + Q(gundem))
        return out
    utc = lambda t: t.astimezone(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if platform == "zoom" and not zoom_baglanti:
        out["url"] = "https://zoom.us/start"
        out["kopyala"] = "\n".join([konu, ("Attendees: " if en else "Davetliler: ") + ", ".join(es), gundem])
        return out
    det = gundem + (("\nZoom: " + zoom_baglanti) if platform == "zoom" else "")
    out["url"] = ("https://calendar.google.com/calendar/render?action=TEMPLATE&text=" + Q(konu) + "&dates=" + utc(simdi) + "/" + utc(bit) + "&add=" + ",".join(Q(e) for e in es) + "&details=" + Q(det)
                  + (("&location=" + Q(zoom_baglanti)) if platform == "zoom" else ""))
    return out
def _at_tarih(t, en):
    y = _yapi_mod(); return y.tarih_okunur(t, en) if y else t
