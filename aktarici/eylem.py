# Suflor.me aktarıcı bölümü: Eylem kuyruğu (Faz 4). Ayrı modül değildir — relay.py bunu kendi ad alanında, eski yerinde çalıştırır (bolum("eylem")):
# STATE, LOCK, AYAR, write, _t … relay.py'nin; buradaki tanımlar da relay.py'ye aittir. import etme. Python 3.9 uyumlu.
# --- Eylem kuyruğu (Faz 4) --------------------------------------------------------------------------------------
# Toplantıda konuşulan iş (kayıt, takvim/e-posta taslağı, belge değişikliği, takip e-postası) kart göstermeden kuyruğa girer
# (toplanti-claude.py eylem ekle). Toplantı sonunda Claude listeyi sunar (eylem sun): panoda Onayla/Reddet + "Hepsini onayla", ya da
# kullanıcı sohbette onaylar (eylem onay). Karar yalnız anahtarlı istemciden; Claude yalnız onaylananı, ayrıntıda yazıldığı gibi
# uygular ve sonucu yazar (eylem sonuc). E-posta yalnız taslak, takvim bildirim gönderilmeden — kural metni TOPLANTI-KURALLARI-AYRINTI §8.
EYLEM_TUR = {"kayit": "Kayıt", "takvim": "Takvim", "eposta": "E-posta", "belge": "Belge", "takip": "Takip e-postası", "mesaj": "Ekip mesajı", "diger": "Diğer", "oturum": "Oturuma talimat", "yapilacak": "Yapılacak"}  # v0.75.0: son ikisi yerel (talimat.py uygular)
EYLEMLER = []; EYLEM_SAAT = 12  # bu kadar saatten eski eylem panoda görünmez
def _eylem_temiz(x, n): return " ".join(str(x or "").split())[:n]
def eylem_yukle():
    sinir = (datetime.datetime.now() - datetime.timedelta(hours=EYLEM_SAAT)).isoformat(); by = {}
    try:
        for raw in open(os.path.join(BASE, "eylemler.jsonl"), encoding="utf-8"):
            try: x = json.loads(raw)
            except ValueError: continue
            if "tur" in x:
                if str(x.get("at", "")) >= sinir: EYLEMLER.append(x); by[x["id"]] = x
            elif x.get("id") in by: by[x["id"]].update({k: v for k, v in x.items() if k not in ("id", "at")})
    except FileNotFoundError: pass
def eylem_ekle(p):
    tur = p.get("tur") if p.get("tur") in EYLEM_TUR else None; baslik = _eylem_temiz(p.get("baslik"), 160)
    if not tur or not baslik: return None
    ayr = str(p.get("ayrinti") or "").strip()[:4000]; now = datetime.datetime.now()
    x = {"id": "e" + str(int(time.time() * 1000)) + secrets.token_hex(2), "at": now.isoformat(timespec="seconds"), "file": aktif_dosya(),
         "tur": tur, "baslik": baslik, "ayrinti": ayr, "kim": _eylem_temiz(p.get("kim"), 60) or None, "durum": "bekliyor", "sunuldu": False}
    with LOCK:
        EYLEMLER.append(x); _log("eylemler.jsonl", x)
        if x["file"]: _md(f"| {now.strftime('%H:%M:%S')} | **EYLEM** | kuyruğa ({EYLEM_TUR[tur]}): {baslik.replace('|', '¦')} | |")  # toplantı bittiyse dökümde yer yok
    return x
def _eylem_yama(x, **k):  # LOCK içinde
    x.update(k); _log("eylemler.jsonl", dict({"id": x["id"], "at": datetime.datetime.now().isoformat(timespec="seconds")}, **k))
def eylem_sun():
    with LOCK:
        xs = [x for x in eylem_gorunen() if x["durum"] == "bekliyor" and not x.get("sunuldu") and not x.get("yerel")]
        for x in xs: _eylem_yama(x, sunuldu=True)
    soru_baslat([x["id"] for x in xs])  # sesli "yazayım mı?"
    return len(xs)
def eylem_karar(p, kaynak):
    d = p.get("durum") if p.get("durum") in ("onaylandi", "reddedildi") else None
    if not d: return 0
    ek = {"karar_t": round(time.time(), 3), "ses_metin": _eylem_temiz(p.get("ses_metin"), 200)} if kaynak == "ses" else {}  # Geri al süresi + ne duyuldu
    with LOCK:
        xs = [x for x in eylem_gorunen() if x["durum"] == "bekliyor" and (p.get("id") == "hepsi" and x.get("sunuldu") or x["id"] == p.get("id"))]
        for x in xs: _eylem_yama(x, durum=d, karar_at=datetime.datetime.now().isoformat(timespec="seconds"), yetkili=True, kaynak=kaynak, **ek)
    for x in xs:
        if x.get("yerel") and x["tur"] == "izin" and "izin_karar" in globals(): izin_karar(x, d)  # v0.97.0: kullanıcı izni (izin.py)
        elif x.get("yerel") and x["tur"] == "baslat" and "oto_karar" in globals(): oto_karar(x, d)  # S162: "Toplantı algılandı — Claude'u başlat" kartı
        elif x.get("yerel") and "talimat_karar" in globals(): talimat_karar(x, d)  # v0.75.0: aktarıcının kendi uyguladığı iş
    if xs and d == "onaylandi" and "duyuru_eylem" in globals(): duyuru_eylem(xs)  # v0.80.0: toplantıda duyuru (ayar toplanti_duyuru)
    if xs: print(f"EYLEM: {len(xs)} iş {'onaylandı' if d == 'onaylandi' else 'reddedildi'} ({kaynak})" + (f" · duyulan \"{ek['ses_metin']}\"" if ek else ""))
    if kaynak != "ses" and xs: ses_durdur()  # sesli kararda geri okuma ("Takvim onaylandı.") kuyrukta, kesilmez
    if xs and p.get("id") == "hepsi": soru_bitir("hepsi")
    elif xs and SORU["aktif"] in {x["id"] for x in xs}: soru_sonraki()
    return len(xs)
def eylem_geri_al(p):  # sesli kararın 10 sn'lik Geri al'ı: iş bekliyor'a döner, soru yeniden okunur
    with LOCK:
        x = next((x for x in eylem_gorunen() if x["id"] == p.get("id")), None)
        if not x or x.get("kaynak") != "ses" or x["durum"] not in ("onaylandi", "reddedildi") or time.time() - (x.get("karar_t") or 0) > GERI_AL_SN + 2: return False
        _eylem_yama(x, durum="bekliyor", geri_alindi=True, kaynak=None, karar_at=None, karar_t=None)
        if SORU["aktif"] and SORU["aktif"] != x["id"]: SORU["liste"].insert(0, SORU["aktif"])
        SORU["liste"] = [x["id"]] + [i for i in SORU["liste"] if i != x["id"]]; SORU["aktif"] = None
    print(f"EYLEM: {x['id']} sesli karar geri alındı"); ses_durdur(); seslendir(_t("Geri aldım.", "Undone."), kuyruk=True); soru_sonraki()
    return True
def eylem_sonuc(p):
    d = p.get("durum") if p.get("durum") in ("yapildi", "hata") else None
    with LOCK:
        x = next((x for x in EYLEMLER if x["id"] == p.get("id")), None)
        if not x or not d or x["durum"] not in ("onaylandi", "yapildi", "hata"): return False
        _eylem_yama(x, durum=d, sonuc=_eylem_temiz(p.get("sonuc"), 300))
    return True
def eylem_gorunen():
    sinir = (datetime.datetime.now() - datetime.timedelta(hours=EYLEM_SAAT)).isoformat()
    return [x for x in EYLEMLER if x["at"] >= sinir]
GERI_AL_SN = 10  # sesli karar bu kadar sn geri alınabilir; toplantı oturumu (eylem bekle) kararı ancak sonra alır
def _geri_al_sn(x):
    if x.get("kaynak") != "ses" or x["durum"] not in ("onaylandi", "reddedildi"): return 0
    return max(0, round(GERI_AL_SN - (time.time() - (x.get("karar_t") or 0)), 1))
def eylem_view():
    xs = eylem_gorunen(); soru_zaman()
    # izin işinin ayrıntısı makine verisidir (JSON: araç, özet, ne); kullanıcıya yalnız başlık cümlesi gösterilir (31 Ekim: kartta ham JSON görünüyordu)
    return {"liste": [dict({k: x.get(k) for k in ("id", "at", "tur", "baslik", "ayrinti", "kim", "durum", "sunuldu", "sonuc", "kaynak", "ses_metin", "yerel")},
                           geri_al_sn=_geri_al_sn(x), **({"ayrinti": ""} if x["tur"] == "izin" else {})) for x in xs],
            "bekleyen": sum(1 for x in xs if x["durum"] == "bekliyor"), "sesli": SORU["aktif"]} if xs else None
def cards_view():
    ertele_kontrol(); sus_kontrol()
    # (kullanıcı) pano yeniden açılınca önceki toplantının kartları görünmez — yalnız süren toplantının (aktif dosya)
    # ve henüz dosyası belli olmayan (PRE'de bekleyen) kartlar
    # dosyası belli olmayan kayıt (toplantı dışında sorulan soru, PRE kartı) yalnız 30 dk görünür — yoksa eski bir
    # "test" sorusu panoda ve şeritte süresiz "1 soru bekliyor" diye kalıyordu
    af = gorunen_dosya(); yeni = lambda r: (datetime.datetime.now() - datetime.datetime.fromisoformat(r.get("at") or "2000-01-01T00:00:00")).total_seconds() < 1800
    bu = lambda r: r.get("file") == af if r.get("file") is not None else yeni(r)
    cs = [c for c in CARDS if bu(c)]; qs_ = [q for q in QUESTIONS if bu(q)]
    answered = {c.get("reply_to") for c in CARDS if c.get("reply_to")}
    kartlar = [c if c.get("kind") in CARD_KINDS else dict(c, kind=kart_turu(c.get("kind")), **({"gizli": True} if c.get("kind") == "deginme" else {}))
               for c in cs if c.get("kind") != "duygu"]
    open_ = sorted((c for c in kartlar if c.get("status") == "acik" and not c.get("ertele") and not tutulan(c) and not tavanda(c)), key=lambda c: c.get("geri") or c.get("at") or "")
    ertelenen = sum(1 for c in kartlar if c.get("status") == "acik" and c.get("ertele"))
    # tavanda bekleyen kartlar görünür olsun (31 Ekim: bekleme hiçbir yerde görünmüyordu, kart gelmedi sanıldı): sayı + en erken çıkış (epoch, kalan sn)
    tv = [max(c.get("tavan_t") or 0, c.get("sus_t") or 0) for c in kartlar if c.get("status") == "acik" and not c.get("ertele") and not tutulan(c) and tavanda(c)]
    tavan = {"n": len(tv), "t": round(min(tv), 1), "kalan_sn": max(1, round(min(tv) - time.time()))} if tv else None
    closed = [dict(c, text=c["text"] + " → " + c["sonuc"]) if c.get("sonuc") else c  # v0.272.0: onay kartının sonucu ayrı kart değil, kartın yanında
              for c in sorted((c for c in kartlar if c.get("status") not in ("acik", "ozetlendi")), key=lambda c: c.get("acted_at") or "")[-5:]]
    tone = next(({"ton": c["ton"], "at": c["at"]} for c in reversed(cs) if c.get("kind") == "duygu" and not c.get("kim")), None)
    tone_kisi = {}  # kişi başına son duygu etiketi (kullanıcı, 2 Ekim)
    for c in cs:
        if c.get("kind") == "duygu" and c.get("kim"): tone_kisi[c["kim"]] = {"ton": c["ton"], "at": c["at"]}
    ki = STATE["kanit_iste"]; ki = ki if ki and time.time() - ki["t"] < 20 else None
    bi = STATE.get("bildirim"); bi = bi if bi and time.time() - bi["t"] < 120 else None  # menü uygulamasının göstereceği bildirim
    pa = STATE.get("pano_ac"); pa = {"id": pa["id"], **({"gorunum": pa["gorunum"]} if pa.get("gorunum") else {}), **({"bolum": pa["bolum"]} if pa.get("bolum") else {})} if pa and time.time() - pa["t"] < 30 else None  # menü uygulaması pano penceresini açsın (/pano-ac)
    return {"uyari": disk_warning(), "tone": tone, "tone_kisi": tone_kisi, "cards": open_, "closed": closed, "questions": [q for q in qs_ if q["id"] not in answered and not (q.get("tur") == "girdi" and (datetime.datetime.now() - datetime.datetime.fromisoformat(q["at"])).total_seconds() > 45)][-5:],
            "sure": sure_view() if gundem_gorunur() else None, "pay": pay_view(af) if af else None, "acik": acik_view() if gundem_gorunur() else [], "dil": dil_view(),
            "bildirim": bi, "pano_ac": pa, "kanit_iste": {"id": ki["id"], "not": ki.get("not", ""), "kaynak": ki.get("kaynak", "pano"), **({"hedef": ki["hedef"]} if ki.get("hedef") else {})} if ki else None, "kanit_n": len(STATE["kanitlar"].get(af, [])) if af else 0,
            "whisper": whisper_view(), "komut": STATE.get("komut"), "sessiz": sessiz_view(), "gizli": gizli_view(), "ertelenen": ertelenen, "tavan": tavan, "eylem": eylem_view(),
            "baglam": baglam_view(), "yaparken": yaparken_view(), "sesli_ceviri": sesli_ceviri_view(), "anlik": anlik_view(), "soyle_web": ts_web_view(), "veri_yok": veri_yok_view() if "veri_yok_view" in globals() else None,  # Mac kart katmanı da gösterir (Chrome arka plandayken uyarı kaçmasın)
           
            "son": {k: v for k, v in (STATE.get("son_satir") or {}).items() if k != "file"} if (STATE.get("son_satir") or {}).get("file") == af and af else None}
# şerit uzun yoklaması — GET /cards?bekle=25&imza=<son> şeridin gösterdiği durum değişene kadar (en çok 25 sn)
# bekler, değişince hemen döner. Her POST (kart, ✓/✕, soru, kanıt isteği, komut, satır) bekleyenleri uyandırır; POST dışı değişiklik
# (süre, Whisper satırı) en geç 1 sn'de yakalanır. Ölçüm (headless, 12 kart): kart → şerit ortanca 2,1 sn → bkz. BRIEF.
KART_KOSUL = threading.Condition()
def kart_bildir():
    with KART_KOSUL: KART_KOSUL.notify_all()
def serit_imza(v):
    import hashlib
    sv = v.get("sure") or {}
    ss = v.get("sessiz") or {}
    x = [kart_katmani_acik() if "kart_katmani_acik" in globals() else None,  # Mac kart katmanı açılıp kapanınca şerit ve panel hemen uyansın
         [(c.get("id"), c.get("status"), c.get("geri")) for c in v["cards"]], [q.get("id") for q in v["questions"]], v.get("uyari"), v.get("dil"), (sv.get("kalan_dk"), sv.get("kayma")),
         (ss.get("acik"), (ss.get("kalan_sn") or 0) // 60, len(ss.get("tutulan") or [])), v.get("ertelenen"), [(v.get("tavan") or {}).get(k) for k in ("n", "t")], bool(v.get("gizli")),
         [(x["id"], x["durum"], x.get("sunuldu")) for x in ((v.get("eylem") or {}).get("liste") or [])],
         (v.get("kanit_iste") or {}).get("id"), (v.get("bildirim") or {}).get("id"), v.get("kanit_n"), bool(v.get("yaparken")), ((v.get("sesli_ceviri") or {}).get("kis") or {}).get("id"), (v.get("komut") or {}).get("id"), (v.get("anlik") or {}).get("id"), bool(v.get("veri_yok")), [(v.get("soyle_web") or {}).get(k) for k in ("id", "dur")], str((v.get("son") or {}).get("at") or "")[:18]]  # son satır 10 sn adımla
    x.append((v.get("pano_ac") or {}).get("id"))
    return hashlib.sha1(json.dumps(x, default=str, sort_keys=True).encode()).hexdigest()[:16]
def cards_bekle(imza, sn):
    son = time.time() + max(0, min(sn, 25))
    while True:
        v = cards_view(); v["imza"] = serit_imza(v)
        kalan = son - time.time()
        if v["imza"] != imza or kalan <= 0: return v
        with KART_KOSUL: KART_KOSUL.wait(min(1.0, kalan))
# Kart tavanı (v0.32.12, Faz 5): soruya bağlı olmayan SÖYLE/NOT araya en çok kart_tavan_sn'de (60) bir girer — 13 Ekim: 4 türe
# geçilen 7 Ekim'den beri bu kartların 103'ünden 33'ü öncekinden < 60 sn sonra geldi (bir toplantıda 18 NOT'un 9'u). Kart atılmaz:
# pencere dolana kadar görünmez, aynı pencerede gelenler birlikte görünür. DUR, CEVAP, onay, fısıltılı ve sessizde bekleyen kart
# dışarıda. TAVAN["son"]: son araya girme anı (gelecekteyse bekleyen bir toplu gösterim). Ayar kart_tavan_sn: 0 kapatır.
TAVAN = {"son": 0.0}
def tavan_uygula(c):  # LOCK içinde
    w = AYAR.get("kart_tavan_sn", 60)
    if os.environ.get("SUFLOR_KART_TAVAN_SN"): w = float(os.environ["SUFLOR_KART_TAVAN_SN"])  # tarayıcı testleri (gerçek ayarı okur) art arda kart gönderir
    if not isinstance(w, (int, float)) or w <= 0 or c["kind"] not in ("soyle", "not"): return
    if any(c.get(k) for k in ("reply_to", "onay", "fisilti", "sessiz", "sessiz_ozet", "replik")): return
    now = time.time()
    if TAVAN["son"] > now: c["tavan_t"] = TAVAN["son"]  # bekleyen toplu gösterime katıl
    elif now - TAVAN["son"] < w: c["tavan_t"] = TAVAN["son"] = TAVAN["son"] + w
    else: TAVAN["son"] = now
def tavanda(c): return (c.get("tavan_t") or 0) > time.time() or bool(c.get("sus_t"))  # sus_t: SÜRE/Kapat kartı konuşma susana kadar bekliyor (kart kapısı)
# --- Kart kapısı (v0.272.0; 4–18 Aralık kart kalite ölçümü: yararlı %42, gürültü + yanlış %26) -----------------------------------
# Her kart add_card'dan geçer (toplanti-claude.py kart → /card, talimat, izin, masaüstü uyarısı); kapı da burada, kart yazılmadan önce:
#  1) Sonuç kartı ("Hatırlatma … kuyruğuna eklendi", "Kayda yazıldı", "takvime eklendi", ya da kart --sonuc kN) ayrı kart açmaz: son
#     onaylanan/reddedilen onay kartının "sonuc" alanına yazılır, kapalı kartlar listesinde o kartın yanında görünür (10 kart, hepsi "okundu").
#  2) Dış işler kişiliğinin (Roxie) ya da Tazı'nın "bulunamadı / kayıt yok / dosya yok" kartı açılmaz (bilgi taşımıyor).
#  3) Yineleme: aynı toplantıda son KK_YINELEME_SN içindeki bir kartla kök örtüşmesi ≥ KK_ORTUSME (kk_ortusme; yeni sayı yoksa) → atlanır, tür fark etmez
#     (aynı yorum önce SÖYLE sonra CEVAP; sales@ kartı 6 dk arayla iki kez). Soruya cevap (reply_to) hiç atlanmaz (kullanıcı aynı soruyu
#     iki kez sorabilir); cevap, açık duran bir kartın yinelemesiyse o önceki kart kapanır ("ozetlendi", yerine = cevap).
#  4) Az önce söylendi: kullanıcının son KK_SOYLENDI_SN'deki kendi satırlarında kartın sayıları ve ana sözcükleri (≥ KK_ORTUSME) geçiyorsa,
#     ya da kart saat/gün eksik diyor ("saat seçilecek", "tarih söylenmedi") ve kullanıcı az önce saat/gün söylediyse → atlanır; kullanıcı saati/günü
#     kart açıldıktan sonraki KK_BAYAT_SN içinde söylerse kart bayatlar ve kapanır (bayat_kontrol).
#  5) Zamanlama: SÜRE/Kapat kartı (kart --sure ya da metni/nedeni "Kapat:", "N dk kaldı", "Kalan N dk", "Süre …") son satır
#     KK_SUS_SN'den yeniyken gelirse konuşma susana kadar bekler (sus_t), en geç KK_SUS_EN_COK_SN sonra görünür.
# Onay kartı, sessiz özeti ve "Ne diyeyim?" kapıdan geçmez. Atlanan kart günlüğe ("KART KAPISI: …") ve canli/kart-kapisi.jsonl'e yazılır.
KK_YINELEME_SN, KK_ORTUSME, KK_SOYLENDI_SN, KK_SUS_SN, KK_SUS_EN_COK_SN = 600, 0.6, 15, 3, 30
if os.environ.get("SUFLOR_TEST_SUS_SN"): KK_SUS_EN_COK_SN = float(os.environ["SUFLOR_TEST_SUS_SN"])  # test/kart-kapisi.py: 30 sn beklemesin
_KK_DUR = {"ve", "ile", "için", "bir", "bu", "şu", "o", "da", "de", "ki", "mi", "ama", "gibi", "daha", "çok", "en", "ya", "veya", "the", "and", "for",
           "olarak", "sonra", "önce", "kadar", "şimdi", "evet", "hayır", "yani", "şey", "abi", "tamam", "olur", "değil", "var", "yok", "ise", "diye", "dedi",
           "kart", "kayıtta", "kayıt", "söyle", "sor", "iste", "yorum", "konu", "teyitli", "not"}
def _kk_kucuk(s): return str(s or "").replace("İ", "i").replace("I", "ı").lower()
def _kk_kokler(s):  # → (kökler, sayılar): sözcüğün ilk 5 harfi (Türkçe ekleri kabaca atar), sayılar ayrı ve tam
    k, n = set(), set()
    for w in re.findall(r"\d+(?:[.:,]\d+)?|[^\W\d_]+", _kk_kucuk(s)):
        if w[0].isdigit(): n.add(w.replace(":", ".").replace(",", "."))
        elif len(w) > 2 and w not in _KK_DUR: k.add(w[:5])
    return k, n
def kk_ortusme(yeni, eski):  # yeni kartın köklerinden eskide de geçenlerin oranı. Yeni kartta eskide olmayan sayı varsa yeni bilgi sayılır (0):
    # 9 dk → 7 dk kaldı, farklı tarih/tutar. Kısa kart (< 4 kök) ölçülmez. Ayar: 1090 kartlık geçmişte (Eylül–Aralık) ≥ %60 olan 26 çiftin çoğu deneme yinelemesi.
    (ky, ny), (ke, ne) = _kk_kokler(yeni), _kk_kokler(eski)
    if len(ky) < 4 or len(ke) < 3 or not ny <= ne: return 0.0
    if not _kk_adlar(yeni) <= _kk_adlar(eski): return 0.0  # 18 Aralık: yeni özel ad (ör. iki ayrı "Gmail'de taslak hazır: <kişi>") yeni bilgi sayılır
    return len(ky & ke) / len(ky)
def _kk_adlar(m):  # cümle başı dışındaki büyük harfle başlayan sözcükler (özel ad, firma, kısaltma), ilk 5 harf
    return {w[:5].lower() for w in re.findall(r"(?<![.!?]\s)(?<!^)\b[A-ZÇĞİÖŞÜ][\w'’-]+", str(m or "").strip())}
KK_SONUC_RX = re.compile(r"^\W*(?:hatırlatma|açık\s+işlere|kayda|kayıt|iş\s+kaydı|takvim\w*|yapılacak\w*|ileti|mesaj|not)\b[^:]{0,60}?\b(?:eklendi|yazıldı|alındı|açıldı|açılmadı|kaydedildi|oluşturuldu|iletildi|silindi)\b"
                         r"|\btakvime\s+eklendi\b")
KK_ROXIE_RX = re.compile(r"^\W*(?:[^\W\d_][\w.'’-]{0,30}\s*·\s*(?:web|tazı)\b|tazı\b)")
def _kk_tirnaksiz(t):  # 22 Aralık: «'kırmızı bulunmadı' denemez» — tırnak içindeki alıntı "bulunamadı" sonucu sayılmaz
    return re.sub(r"(?<!\w)[\"'‘“«][^\"'‘’“”«»]{1,80}[\"'’”»]", " ", str(t or ""))  # açılış tırnağı harften sonra gelmez («Ali'nin» kesme işareti alıntı değil)
KK_BOS_RX = re.compile(r"\b(?:bulunamadı|bulunmadı|kayıt\s+yok|dosya\s+yok|bilgi\s+yok|sonuç\s+yok|eşleşme\s+yok)")
KK_EKSIK_SAAT = re.compile(r"\bsaat\w*\s+(?:seçilecek|seçilmedi|söylenmedi|belirsiz|belli\s+değil|verilmedi|netleşmedi|yok|sor|iste|al|belirle)\b")
KK_EKSIK_GUN = re.compile(r"\b(?:tarih|gün)\w*\s+(?:seçilecek|seçilmedi|söylenmedi|belirsiz|belli\s+değil|verilmedi|netleşmedi|yok|sor|iste|al|belirle)\b")
KK_SAAT = re.compile(r"\b\d{1,2}[.:]\d{2}\b|\bsaat\s+\d{1,2}\b|\b\d{1,2}\s*['’]?\s*(?:de|da|te|ta)\b")
KK_GUN = re.compile(r"\b(?:pazartesi|salı|çarşamba|perşembe|cuma|cumartesi|pazar|yarın|bugün|haftaya)\b|\b\d{1,2}\s+(?:ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)\b")
KK_SURE_RX = re.compile(r"^\W*(?:kapat|kapanış)\b|^\W*(?:kalan\s+)?\d+\s*dk\b|\bdk\s+kaldı\b|^\W*süre\b")
KK_SURE_NEDEN_RX = re.compile(r"\bsüre\b|\bdk\s+kaldı\b|\bkapanış\b")
def kk_soylendi(metin, satirlar, tur="soyle"):  # metin: kart; satirlar: kullanıcının son satırları → neden ya da None (saf işlev; test/kart-kapisi.py)
    # Sözcük örtüşmesi yalnız SÖYLE'de (kullanıcıya "şunu de/sor" diyor, o da az önce dedi); NOT kullanıcının kendi sözünü kayda geçirebilir
    # ("Söz: … paylaşacaksın"), onda yalnız saat/gün eksik deyip kullanıcının az önce söylediği saat/günü görmeyen kart atlanır.
    if not satirlar: return None
    u = " ".join(satirlar); m = _kk_kucuk(metin); uk, un = _kk_kokler(u); kk, kn = _kk_kokler(metin)
    if (KK_EKSIK_SAAT.search(m) and KK_SAAT.search(_kk_kucuk(u))) or (KK_EKSIK_GUN.search(m) and KK_GUN.search(_kk_kucuk(u))):
        return "az önce söylendi (saat/gün)"
    if tur == "soyle" and len(kk) >= 3 and kn <= un and len(kk & uk) / len(kk) >= KK_ORTUSME: return "az önce söylendi"
    return None
def kk_sure_karti(c, p): return bool(p.get("sure")) or bool(KK_SURE_RX.search(_kk_kucuk(c.get("text")))) or bool(KK_SURE_NEDEN_RX.search(_kk_kucuk(c.get("why"))))
def _kk_son_satir_yasi(now):  # son döküm satırından bu yana sn (satır yoksa çok büyük)
    t = max([x[0] for x in SON_SATIRLAR[-1:]] + [0.0])
    try: t = max(t, datetime.datetime.fromisoformat((STATE.get("son_satir") or {}).get("at")).timestamp())
    except (TypeError, ValueError): pass
    return now - t if t else 1e9
def _kk_atla(c, neden, ek=None):  # LOCK içinde: günlük + canli/kart-kapisi.jsonl (kart sayılmaz, panoya düşmez)
    print(f"KART KAPISI: atlandı ({neden}) — \"{c['text'][:80]}\"")
    _log("kart-kapisi.jsonl", dict({"at": c["at"], "file": c.get("file"), "kind": c["kind"], "text": c["text"], "neden": neden}, **(ek or {})))
    return dict(c, atlandi=neden, **(ek or {}))
def kart_kapisi(c, p):  # LOCK içinde, c["file"] belli; → None (kart açılır) ya da atlanan kartın kaydı (add_card bunu döner)
    if c.get("onay") or c.get("sessiz_ozet") or c.get("replik"): return None
    now = time.time(); bu = [x for x in CARDS if x.get("file") == c.get("file") and x.get("kind") != "duygu" and x.get("text")]
    sonuc_of = str(p.get("sonuc_of") or "").strip()
    if c["kind"] in ("not", "soyle", "cevap") and not c.get("reply_to") and (sonuc_of or KK_SONUC_RX.search(_kk_kucuk(c["text"]))):
        sinir = (datetime.datetime.now() - datetime.timedelta(seconds=KK_YINELEME_SN)).isoformat(timespec="seconds")
        o = next((x for x in reversed(bu) if x["id"] == sonuc_of), None) if sonuc_of else \
            next((x for x in reversed(bu) if x.get("onay") and x.get("status") in ("onaylandi", "reddedildi") and str(x.get("acted_at") or "") >= sinir), None)
        if o:
            o["sonuc"] = c["text"]; _log("kartlar.jsonl", {"id": o["id"], "at": c["at"], "sonuc": c["text"]})
            _md(f"| {datetime.datetime.now().strftime('%H:%M:%S')} | **KART sonuç** | {o['text'][:80].replace('|', '¦')} → {c['text'].replace('|', '¦')} | |")
            return _kk_atla(c, "sonuç onay kartına yazıldı", {"sonuc_kart": o["id"]})
    if c["kind"] != "dur" and not c.get("reply_to") and KK_ROXIE_RX.search(_kk_kucuk(c["text"])) and KK_BOS_RX.search(_kk_tirnaksiz(_kk_kucuk(c["text"]))):
        return _kk_atla(c, "dış kaynakta bulunamadı")
    sinir = (datetime.datetime.now() - datetime.timedelta(seconds=KK_YINELEME_SN)).isoformat(timespec="seconds")
    es = None if kk_sure_karti(c, p) else \
        next((x for x in reversed(bu) if str(x.get("at") or "") >= sinir and not x.get("onay") and kk_ortusme(c["text"], x["text"]) >= KK_ORTUSME), None)  # SÜRE/Kapat özeti öncekini anar: yineleme sayılmaz
    if es and c.get("reply_to"):  # gerçek cevap kalır; aynı şeyi söyleyen açık kart kapanır
        if es.get("status") == "acik" and not es.get("reply_to"):
            es["status"] = "ozetlendi"; es["acted_at"] = c["at"]; es["yerine"] = c["id"]
            _log("kartlar.jsonl", {"id": es["id"], "at": c["at"], "status": "ozetlendi", "yerine": c["id"]})
            print(f"KART KAPISI: cevap önceki açık kartın yinelemesi — önceki kapandı ({es['id']})")
    elif es: return _kk_atla(c, "yineleme", {"benzer": es["id"]})
    if c["kind"] in ("soyle", "not") and not c.get("reply_to"):
        ben = [m for t_, _k, m, b in list(SON_SATIRLAR) if b and now - t_ <= KK_SOYLENDI_SN]
        n_ = kk_soylendi(c["text"], ben, c["kind"])
        if n_: return _kk_atla(c, n_)
        if kk_sure_karti(c, p) and _kk_son_satir_yasi(now) < KK_SUS_SN: c["sus_t"] = now + KK_SUS_EN_COK_SN
        m = _kk_kucuk(c["text"]); e_ = "saat" if KK_EKSIK_SAAT.search(m) else "gun" if KK_EKSIK_GUN.search(m) else None
        if e_: KK_EKSIK[c["id"]] = (e_, now)  # kullanıcı birkaç sn sonra saati/günü söylerse kart bayatlar (sus_kontrol kapatır)
    return None
KK_EKSIK = {}; KK_BAYAT_SN = 30  # 18 Aralık: "… saat seçilecek" kartı 16:55:15'te geldi, kullanıcı 4 sn sonra "perşembe 14.30" dedi; kart açık kaldı
def sus_kontrol():  # SÜRE/Kapat kartı: konuşma sustuysa (son satır ≥ KK_SUS_SN) ya da en geç KK_SUS_EN_COK_SN sonra görünür (görünümler 1–2 sn'de bir çağırır);
    # saat/gün eksik diyen kart, kullanıcı KK_BAYAT_SN içinde saati/günü söyleyince bayatlar ve kapanır ("ozetlendi", bayat)
    if KK_EKSIK: bayat_kontrol()
    bek = [c for c in CARDS if c.get("sus_t") and c.get("status") == "acik"]
    if not bek: return
    now = time.time(); sustu = _kk_son_satir_yasi(now) >= KK_SUS_SN
    with LOCK:
        for c in bek:
            if not c.get("sus_t") or not (sustu or now >= c["sus_t"]): continue
            neden = "sessizlik" if sustu and now < c["sus_t"] else "en geç süre"
            c.pop("sus_t", None); c["sus_bitti"] = datetime.datetime.now().isoformat(timespec="seconds")
            print(f"KART KAPISI: SÜRE/Kapat kartı gösterildi ({neden}) — \"{c['text'][:60]}\"")
            _md(f"| {datetime.datetime.now().strftime('%H:%M:%S')} | **KART ▶ gösterildi** | {c['text'].replace('|', '¦')} ({neden}) | |")
    kart_bildir()
def bayat_kontrol():
    now = time.time(); kapanan = []
    with LOCK:
        for kid, (tur, t0) in list(KK_EKSIK.items()):
            c = next((x for x in reversed(CARDS) if x["id"] == kid), None)
            if not c or c.get("status") != "acik" or now - t0 > KK_BAYAT_SN + 5: KK_EKSIK.pop(kid, None); continue
            rx = KK_SAAT if tur == "saat" else KK_GUN
            soz = next((m for t_, _k, m, b in list(SON_SATIRLAR) if b and t0 < t_ <= t0 + KK_BAYAT_SN and rx.search(_kk_kucuk(m))), None)
            if not soz: continue
            KK_EKSIK.pop(kid, None); at = datetime.datetime.now().isoformat(timespec="seconds")
            c["status"] = "ozetlendi"; c["acted_at"] = at; c["bayat"] = True
            _log("kartlar.jsonl", {"id": kid, "at": at, "status": "ozetlendi", "bayat": True})
            _log("kart-kapisi.jsonl", {"at": at, "file": c.get("file"), "kind": c["kind"], "text": c["text"], "neden": "bayat (kullanıcı " + ("saati" if tur == "saat" else "günü") + " söyledi)", "id": kid})
            print(f"KART KAPISI: kart bayatladı, kapandı (kullanıcı {'saati' if tur == 'saat' else 'günü'} söyledi: \"{soz[:40]}\") — \"{c['text'][:60]}\""); kapanan.append(kid)
    if kapanan: kart_bildir()
def add_card(p):
    ham = p.get("kind"); kind = kart_turu(ham)
    text = " ".join(str(p.get("text") or "").split())[:400]
    if not text: return None
    now = datetime.datetime.now()
    c = {"id": "k" + str(int(time.time() * 1000)) + secrets.token_hex(2), "at": now.isoformat(timespec="seconds"), "file": None,
         "kind": kind, "text": text, "why": " ".join(str(p.get("why") or "").split())[:300], "status": "acik"}
    if kind == "dur" and (p.get("gizli") or ham == "deginme"): c["gizli"] = True
    if p.get("onay"): c["onay"] = True  # onay kartı (#76): Onayla / Reddet — yalnız anahtarlı istemciden
    if p.get("reply_to"):
        c["reply_to"] = str(p["reply_to"])[:40]
        q = next((q for q in QUESTIONS if q["id"] == c["reply_to"]), None)
        if q: c["q"] = q["text"][:200]  # cevap kartında hangi soruya cevap olduğu görünsün
        if q and q.get("tur") == "ozet": c["replik"] = True; c.pop("q", None)  # "Ne diyeyim?" kartı: başlık "Ne diyeyim", soru satırı yok
    if isinstance(p.get("agenda_i"), int): c["agenda_i"] = p["agenda_i"]
    if p.get("durum"): c["durum"] = " ".join(str(p["durum"]).split())[:160]  # kartın altındaki tek satır (Ne diyeyim?: şu an ne konuşuluyor)
    if p.get("fisilti"): c["fisilti"] = " ".join(str(p["fisilti"]).split()[:4])[:60]  # kulaklıkta okunacak ≤ 4 sözcük (ayar fisilti)
    if p.get("sessiz_ozet") and SESSIZ["id"]: c["sessiz_ozet"] = SESSIZ["id"]  # sessizin özeti: bekleyenleri kapatır, kendisi beklemez
    # sessizde DUR ve her CEVAP geçer: soruya bağlı (--cevap q…) olmayan cevap da (12 Ekim deneme 7: ❓ satırına verilen cevap bekletildi)
    elif sessiz_acik() and kind not in ("dur", "cevap") and not c.get("reply_to"): c["sessiz"] = SESSIZ["id"]
    with LOCK:
        c["file"] = aktif_dosya()
        atla = kart_kapisi(c, p)  # v0.272.0: sonuç, Roxie "bulunamadı", yineleme, az önce söylendi; SÜRE/Kapat kartına sus_t
        if atla: return atla
        tavan_uygula(c)
        CARDS.append(c); _log("kartlar.jsonl", c)
        _md(f"| {now.strftime('%H:%M:%S')} | **{asistan_buyuk()} · {'NE DİYEYİM' if c.get('replik') else CARD_KINDS[kind]}** | {c['text'].replace('|', '¦')}{(' — ' + c['durum'].replace('|', '¦')) if c.get('durum') else ''} |{' 🔇 bekliyor ' if c.get('sessiz') else ' ⏳ tavan ' if c.get('tavan_t') else ' ⏳ sessizlik bekliyor ' if c.get('sus_t') else ' '}|", c, "kartlar.jsonl")
        if c.get("sessiz_ozet"):
            for x in CARDS:
                if x.get("sessiz") == c["sessiz_ozet"] and x.get("status") == "acik":
                    x["status"] = "ozetlendi"; x["acted_at"] = c["at"]; _log("kartlar.jsonl", {"id": x["id"], "at": c["at"], "status": "ozetlendi"})
    fisilti_kart(c)
    return c
def etiket(p):  # duygu etiketi: genel (kim yok) ya da kişi başına; aynı kişinin önceki etiketinin yerine geçer
    ton = p.get("ton") if p.get("ton") in TONES else None
    if not ton: return None
    now = datetime.datetime.now()
    c = {"id": "e" + str(int(time.time() * 1000)) + secrets.token_hex(2), "at": now.isoformat(timespec="seconds"), "file": None,
         "kind": "duygu", "ton": ton, "text": "", "status": "etiket"}
    if p.get("kim"): c["kim"] = " ".join(str(p["kim"]).split())[:60]
    with LOCK:
        c["file"] = aktif_dosya(); CARDS.append(c); _log("kartlar.jsonl", c)
        _md(f"| {now.strftime('%H:%M:%S')} | **DUYGU** | {(c['kim'] + ': ') if c.get('kim') else ''}{TONES[ton]} (tahmin) | |", c, "kartlar.jsonl")
    return c
ACK_MD = {"yapildi": "✓ yaptım", "okundu": "👁 okudum", "gecildi": "✕ gerek yok", "onaylandi": "✓ ONAYLANDI", "reddedildi": "✕ REDDEDİLDİ"}
def ack_card(p, yetkili=False):
    # üç ayrı anlam — yapildi (✓ yaptım), okundu (👁 okudum: kapat, reddetme), gecildi (✕ gerek yok: bir daha önerme).
    # Onay kartı yalnız onaylandi / reddedildi ile kapanır (karta dokunmak onay değildir) ve yalnız anahtarlı istemciden (#76);
    # kayıtta "yetkili" işareti izle'nin ONAY olayına dayanaktır.
    if p.get("status") == "ertele": return ertele_card(p)
    st = p.get("status") if p.get("status") in ACK_MD else None
    with LOCK:
        c = next((c for c in CARDS if c["id"] == p.get("id")), None)
        if not c or not st or c.get("status") != "acik" and c.get("onay"): return False
        if bool(c.get("onay")) != (st in ("onaylandi", "reddedildi")) or (c.get("onay") and not yetkili): return False
        now = datetime.datetime.now(); c["status"] = st; c["acted_at"] = now.isoformat(timespec="seconds")
        _log("kartlar.jsonl", dict({"id": c["id"], "at": c["acted_at"], "status": st}, **({"yetkili": True} if yetkili else {})))
        _md(f"| {now.strftime('%H:%M:%S')} | **KART {ACK_MD[st]}** | {c['text'].replace('|', '¦')} | |")
    if c.get("eylem") and st in ("onaylandi", "reddedildi"): eylem_karar({"id": c["eylem"], "durum": st}, "kart")  # v0.75.0: talimat onay kartı
    return True
# (kullanıcı, 3 Ekim) not ve soru tek kutu. Metin "?", "soru", asistanın adı ya da iki boşlukla başlıyorsa soru,
# değilse not. "?" ve ayrı sözcük "soru" (ardından boşluk, ":" "," "." "-" ya da metin sonu) baştan atılır; "sorun …" not kalır.
# Asistanın adıyla başlayan olduğu gibi soru olur ("<ad>: dinleyiciyim" talimat olarak tanınır gelsin; S133: "Claude" artık ad değil). Ayrım ham metinle (istemci kırpmaz).
GIRDI_SORU = re.compile(r"^(?:\?+|soru(?=[\s:,.\-]|$)[:,.\-]?)\s*", re.I)
def girdi_ayir(ham):
    ham = str(ham or "").replace("\r", "")
    if ham.startswith("  "): return "soru", ham.strip()
    t = ham.strip(); m = GIRDI_SORU.match(t)
    if m: return "soru", t[m.end():].strip() or t
    adlar = set(asistan_adlari()) | {a for k in kisilikler() for a in k["hitap"]}
    if any(re.match(re.escape(a) + r"\b", t, re.I) for a in adlar if a): return "soru", t
    return "not", t
def ask(p):
    # tur "ozet" = "Ne diyeyim?" (Option + Shift + O, panodaki düğme; eski "Son 1 dk"): izle son 2 dk'nın satırlarını, gündemi ve açık
    # soruları ekler, Claude tek cümlelik replik + tek satır durum kartı döner (kayıt adı "ozet" eski kayıtlarla uyumlu kalsın diye)
    ozet = p.get("tur") == "ozet"
    text = str(p.get("text") or "").strip()[:1000] or ("Ne diyeyim?" if ozet else "")
    if not text: return None
    now = datetime.datetime.now()
    with LOCK:
        if ozet:  # çift tıklama: cevaplanmamış, 60 sn'den yeni özet isteği varsa yenisi açılmaz
            answered = {c.get("reply_to") for c in CARDS if c.get("reply_to")}
            q = next((q for q in reversed(QUESTIONS) if q.get("tur") == "ozet" and q["id"] not in answered and (now - datetime.datetime.fromisoformat(q["at"])).total_seconds() < 60), None)
            if q: return q
        q = {"id": "q" + str(int(time.time() * 1000)) + secrets.token_hex(2), "at": now.isoformat(timespec="seconds"), "file": aktif_dosya(), "text": text}
        if ozet: q["tur"] = "ozet"
        if p.get("tur") == "girdi": q["tur"] = "girdi"; QUESTIONS.append(q); _log("sorular.jsonl", q); return q  # dökümde not satırı zaten var
        QUESTIONS.append(q); _log("sorular.jsonl", q)
        _md(f"| {now.strftime('%H:%M:%S')} | **{'NE DİYEYİM? İSTENDİ' if ozet else 'SORU → ' + asistan_buyuk()}** | {' / '.join(text.replace('|', '¦').splitlines())} | |", q, "sorular.jsonl")
    return q
