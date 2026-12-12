# Suflor.me aktarıcı bölümü: Notlar defteri — toplantı yokken pano kutusu (v0.117.0, S136).
# Ayrı modül değildir — relay.py bunu kendi ad alanında çalıştırır (bolum("notlar")): BASE, write, aktif_dosya … relay.py'nin. import etme.
# Kullanıcı (22 Ekim): toplantı yokken kutuya yazılan not sahte bir "Toplantı" dökümü açıyor, pano 20 dk toplantı görünümüne geçiyordu
# (Başlat ve takvim gizli); soru izleyen olmadığı için cevapsız kalıyordu. Artık ne süren, ne de hazırlanan
# (son 30 dk'da Başlat/gündem, arka planda toplantı oturumu) toplantı varsa: soru toplantı dışı asistana yazılı gider (konus_yazili: cevap
# panoda, okunmaz), not canli/notlar.jsonl'e. Defter kişisel: panoya yalnız anahtarlı /status ile gider. Silme ayrı satırla ({"sil": id}).
NOTLAR_DOSYA, NOT_HAZIRLIK_SN, NOT_GOSTER_SA, NOT_GOSTER_EN_COK = "notlar.jsonl", 1800, 24, 20

def toplantisiz():  # kutu: süren, yeni biten ya da hazırlanan toplantı yok
    if aktif_dosya() or topo_canli(): return False  # Faz B: süren (algılandı/sürüyor/bitiyor) toplantı
    for y in ("takvim-secilen.json", "agenda.json"):  # Başlat ya da gündem: yeni toplantı hazırlanıyor, not ona (PRE) gider
        try:
            if time.time() - os.path.getmtime(os.path.join(BASE, y)) < NOT_HAZIRLIK_SN: return False
        except OSError: pass
    return True

def not_defter_yaz(metin, at=None):
    o = {"id": "n" + secrets.token_hex(4), "at": str(at or datetime.datetime.now().isoformat(timespec="seconds"))[:40], "metin": str(metin)[:4000]}
    write([(os.path.join(BASE, NOTLAR_DOSYA), json.dumps(o, ensure_ascii=False) + "\n")])
    print(f"NOT: toplantı yok — Notlar defterine ({len(o['metin'])} karakter)"); return {"ok": True, "id": o["id"]}

def _notlar_oku():
    ls, sil = [], set()
    try:
        with open(os.path.join(BASE, NOTLAR_DOSYA), encoding="utf-8") as f:
            for ln in f:
                try: o = json.loads(ln)
                except ValueError: continue
                if not isinstance(o, dict): continue
                if o.get("sil"): sil.add(str(o["sil"]))
                elif o.get("id") and o.get("metin"): ls.append(o)
    except OSError: pass
    return [o for o in ls if o["id"] not in sil]

def notlar_view():  # /status "notlar": son NOT_GOSTER_SA saatin notları, yeniden eskiye
    sinir = (datetime.datetime.now() - datetime.timedelta(hours=NOT_GOSTER_SA)).isoformat(timespec="seconds")
    return [{"id": o["id"], "at": o.get("at"), "metin": o["metin"]} for o in reversed(_notlar_oku()) if str(o.get("at") or "")[:19] >= sinir[:19]][:NOT_GOSTER_EN_COK]

def notlar_islem(p):  # POST /notlar {"sil": id} (pano, anahtarlı)
    i = str(p.get("sil") or "")
    if not i or not any(o["id"] == i for o in _notlar_oku()): return {"ok": False, "err": _t("not yok", "no such note")}
    write([(os.path.join(BASE, NOTLAR_DOSYA), json.dumps({"sil": i, "at": datetime.datetime.now().isoformat(timespec="seconds")}) + "\n")])
    return {"ok": True}

# --- Kutudaki her yazı asistana (5 Kasım) ----------------------------------------------------------------------------------------------------
# Toplantı oturumu izlemiyorken kutuya yazılan her şey Konuş asistanına yazılı gider (konus_yazili(kutu=True)); "not:" öneki ve başta "?" şart değil.
# Not mu, soru mu, düzeltme mi: asistan karar verir. Asistan dosya yazamaz (Read/Grep/Glob), bu yüzden cevabın sonunda iki etiketten birini koyar; aktarıcı
# cevap bitince etiketi ayıklar (panoda ve geçmişte görünmez) ve işi yapar:
#   [NOT: metin]            → toplantı yokken Notlar defteri, toplantı sürerken döküme not
#   [SÖZLÜK: yanlış => doğru] → sözlüğe kullanıcı terimi (toplanti-claude.py sozluk --ekle; yalnız ad/terim düzeltmesi; karar/iş/özet düzeltmesi aşağıdaki [KAYIT: …] yolunda, onaylı)
# Asistan hiç çalışamazsa (Claude yok, süreç açılamadı, zaman aşımı, meşgul) yazı not olarak kalır ve panoda açıkça söylenir (kutu_yedek).
KUTU_ETIKET_RX = re.compile(r"\[\s*(NOT|NOTE|SÖZLÜK|SOZLUK|SÖZLUK|DICT)\s*:\s*(.+?)\s*\]", re.I | re.S)
KUTU_BEKLEYEN = {}  # asistana giden, henüz cevabı gelmemiş kutu yazısı: {"metin", "at"} (bas-konus.py konus_yazili; _konus_kur hata verince kutu_yedek)
KUTU_SOZLUK_SINIR = 60

def kutu_not_kaydet(metin, at=None):  # toplantı yokken Notlar defteri, toplantı sürerken (ya da hazırlanırken) döküme not
    if toplantisiz(): return not_defter_yaz(metin, at)
    note({"text": str(metin)[:4000], "at": at or datetime.datetime.now().isoformat(timespec="seconds"), "meeting": {}}); return {"ok": True}

def kutu_sozluk_ekle(yanlis, dogru):  # → None (eklendi) ya da hata metni. Sözlük kuralı: toplanti-claude.py sozluk --ekle (kullanıcı terimi, --birlestir'de korunur)
    y, d = " ".join(str(yanlis).split()), " ".join(str(dogru).split())
    if not y or not d or y.lower() == d.lower() or max(len(y), len(d)) > KUTU_SOZLUK_SINIR or len(y.split()) > 4 or len(d.split()) > 4: return _t("terim uygun değil", "term not suitable")
    tc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "toplanti-claude.py")  # relay.py ile aynı klasör (kurulumda da)
    if not os.path.isfile(tc): return _t("sözlük aracı yok", "dictionary tool missing")
    try:
        r = subprocess.run([sys.executable, "-B", tc, "--dir", BASE, "sozluk", "--ekle", y, d], capture_output=True, text=True, timeout=30, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    except (OSError, subprocess.SubprocessError) as e: return type(e).__name__
    if r.returncode: print(f"KUTU: sözlüğe eklenemedi — {(r.stderr or r.stdout)[-200:]}"); return _t("sözlüğe yazılamadı", "couldn't write to the dictionary")
    print(f"KUTU: sözlüğe eklendi — {y} → {d}"); return None

def kutu_etiketleri(metin, soru=""):  # asistanın cevabı → etiketsiz metin (not/sözlük işi yapılır; yapılamayan iş cevabın sonuna açıkça yazılır)
    uyari = []
    for m in KUTU_ETIKET_RX.finditer(metin or ""):
        tur_, ic = m.group(1).upper(), m.group(2).strip()
        if tur_.startswith("NOT"):
            if ic: kutu_not_kaydet(ic); print(f"KUTU: asistan notu kaydetti ({len(ic)} karakter)")
        else:
            p_ = re.split(r"\s*(?:=>|→|->|=)\s*", ic, 1)
            if len(p_) != 2: uyari.append(_t("Sözlüğe eklenemedi: biçim anlaşılmadı", "Not added to the dictionary: format unclear")); continue
            h = kutu_sozluk_ekle(p_[0].strip("\"'“”‘’ "), p_[1].strip("\"'“”‘’ "))
            if h: uyari.append(_t(f"Sözlüğe eklenemedi ({h})", f"Not added to the dictionary ({h})"))
    temiz = re.sub(r"[ \t]+\n", "\n", KUTU_ETIKET_RX.sub("", metin or "")).rstrip()
    return (temiz + ("\n" if temiz else "") + " · ".join(uyari)) if uyari else temiz

def kutu_yedek(hata=None):  # asistan çalışamadı (_konus_kur durum=hata): bekleyen kutu yazısı Not olarak kalır; → panoda gösterilecek hata metni
    k = dict(KUTU_BEKLEYEN); KUTU_BEKLEYEN.clear()
    try: eski = (datetime.datetime.now() - datetime.datetime.fromisoformat(k.get("at") or "2000-01-01")).total_seconds() > 300
    except ValueError: eski = True
    if not k.get("metin") or eski: return hata  # beş dakikadan eski bekleyen yazı başka işin hatasına bağlanmaz
    kutu_not_kaydet(k["metin"], k.get("at")); print(f"KUTU: asistan çalışamadı ({str(hata)[:80]}) — yazı not olarak kaydedildi")
    return _t("Asistan şu an çalışamadı; yazdığın not olarak kaydedildi", "The assistant couldn't run right now; what you typed was saved as a note") + (f" ({hata})" if hata else "")

# --- Asistan kayıt yazar, her yazmada kullanıcının tek tık onayıyla (5 Kasım) ------------------------------------------------------------------------
# Kutudan ya da Konuş'tan konuşulan asistan salt okunurdur (Read/Grep/Glob; Bash yok) ve öyle kalır. Kayıt işi istendiğinde cevabın sonuna yapılandırılmış etiket koyar:
#   [KAYIT: {"komut": "<izinli komut>", "arg": {…}, "neden": "<kısa Türkçe cümle>"}]
# Aktarıcı etiketi yalnız asistanın KENDİ cevabından ayıklar (döküm, web, dosya içeriği buraya gelmez), komutu ve argümanları aşağıdaki izin listesinden doğrular,
# sonra panoda onay kartı açar (izin.py izin_iste, tür "kayit"; sesli soru yok: tek tık). Onaylanınca işi aktarıcı kendisi yapar (kabuk yok; Masaüstü'ne dokunan iş aşağıdaki Brifing.app kayıt kipiyle: e-posta taslağı,
# özet kopyasında tam metin değişimi, toplantı başlat/bitir, proje kaydı); sonuç cevabın altına "Yazıldı: …" / "Yazılmadı: …" olarak düşer, bir sonraki turda asistana da bildirilir.
# Sınırlar: gizli kip açıkken ve gizli toplantının kaydında yazılmaz; turda en çok KAYIT_TUR_EN_COK öneri; aynı öneri KAYIT_TEKRAR_SN içinde yeniden sorulmaz;
# yalnız kullanıcının kendi turu (bas-konuş, panoya yazılan; toplantıda herkese okunan cevap ve karşı tarafın sorusu değil). Silme, ağ, komut, dışarıya gönderim yok.
# Aktarıcı launchd'den çalıştığı için Masaüstü'ne erişemez: Masaüstü'ne dokunan kısmı (asıl özet dosyası, projenin kendi kayıt betiği) Masaüstü izni olan
# "Suflor Brifing.app --kayit <iş dosyası>" yapar (brifing.swift kayıt kipi): iş canlı klasörde tek kullanımlık, kart-anahtari.txt ile HMAC imzalı, 2 dk geçerli;
# yardımcı komutu kendi izin listesinden ve kullanıcının ayar dosyasından yeniden doğrular. Yardımcı kurulu değilse aktarıcı asıl dosyayı kendisi dener.
# Proje kayıt betiği (proje_kayit): ayar baglayici.kayit.yazma {komut, alt_komutlar, bayraklar, sure_sn} (A1; yoksa eski kayit_komutu = [python3, <proje>/…/betik.py, sabit önek…],
# kayit_alt_komutlar = [izinli alt komutlar], isteğe bağlı kayit_bayraklar = [izinli "--bayrak"lar], kayit_sure_sn); doğrulama ve yazma baglayici.py oner/yaz. Ayar yoksa komut izin listesinde de asistanın kuralında da yoktur. ⚙ Ayarlar'da gösterilmez (elle ayar dosyası).
KUTU_ETIKET_BAS = re.compile(r"\[\s*(?:NOT|NOTE|SÖZLÜK|SOZLUK|SÖZLUK|DICT)\s*:", re.I)  # v0.214: kutudan sesli turda [NOT: …]/[SÖZLÜK: …] okunmaz (bas-konus.py akışı)
KAYIT_ETIKET_BAS = re.compile(r"\[\s*KAYIT\s*:", re.I)  # sesli okuma da bu noktada durur (bas-konus.py)
KAYIT_TUR_EN_COK, KAYIT_TEKRAR_SN = 5, 1800
KAYIT_SORULAN = {}  # öneri imzası → zaman (aynı öneri yeniden sorulmaz)
KAYIT_SONUC = []  # onay/ret sonuçları → asistanın bir sonraki turuna not (en çok 10)
KAYIT_ISTEK_RX = re.compile(r"karar|\bi[şs](?:i|ler|leri|in)?\b|görev|teyit|onayla|kapat|tamamla|yapıldı|yapılmadı|yapmadı|sahib|sorumlu|vade|özet|kayd|kayıt|açık soru|düzelt|"
                            r"reddet|iptal|ertele|\bata(?:ma|r|y)?\b|geri al|yeniden aç|taslak|e-?posta|\bmail|draft|e-?mail|gündem|gundem|hatırlat|bitir|başlat|baslat|\bteams\b|\bmesaj|agenda|remind|message|\bend\b|\bstart\b|finish|begin|decision|task|action item|confirm|close|done|summary|record|fix|correct|reject|cancel|postpone|assign|undo|reopen", re.I)
KAYIT_KOMUTLAR = {  # komut → (zorunlu, isteğe bağlı) argümanlar; hepsi metin. v0.262.0 (Söküm 2): kayıt yazan komutlar kalktı (Suflor ayrı kayıt tutmaz)
    "ozet_duzelt": (("ozet", "eski", "yeni"), ()),
    # 9 Kasım: e-posta TASLAĞI (asla gönderme): kullanıcı onaylayınca Mac Mail'de açık taslak ya da Gmail/Outlook web yazma sayfası; yalnız aktarıcı açar, gönder düğmesi kullanıcıda
    "eposta_taslak": (("konu", "govde"), ("kime",)),
    # 9 Kasım: sesle toplantı başlat/bitir (doğrulama _toplanti_*_dogrula)
    "toplanti_baslat": ((), ("konu",)), "toplanti_bitir": ((), ())}
TASLAK_GOVDE_EN_COK, TASLAK_KONU_EN_COK, TASLAK_ALICI_EN_COK = 30000, 200, 5
TASLAK_KENDIME = {"ben", "kendime", "bana", "kendim", "me", "self", "myself"}
TASLAK_ADRES_RX = re.compile(r"^[A-Za-z0-9._%+'-]{1,64}@[A-Za-z0-9.-]{1,200}\.[A-Za-z]{2,24}$")
TASLAK_URL_SINIR = {"outlook": 1500, "gmail": 6000, "mailto": 1800}  # pano postaUrl ile aynı sınırlar
TASLAK_KURAL = {"tr": ("[E-posta taslağı] Kullanıcı bir e-posta taslağı hazırlamanı isterse (kendine ya da birine; ör. bir kitap özeti, not, brifing) YAPABİLİRSİN, «yapamam» deme: metni kendin yaz, cevabının sonuna ayrı satırda "
                      "[KAYIT: {\"komut\": \"eposta_taslak\", \"arg\": {\"kime\": \"…\", \"konu\": \"…\", \"govde\": \"tam metin\"}, \"neden\": \"kısa cümle\"}] koy. kime: «kendime» denirse \"kendime\" yaz (kullanıcının kendi adresi), "
                      "başkasıysa yalnız bildiğin e-posta adresi (virgülle en çok 5; adres bilmiyorsan uydurma, boş bırak ya da sor), belirtilmediyse boş. govde düz metin olsun (başlık için büyük harf ya da satır, madde için «- »; markdown süsü yok), satır sonları \\n. "
                      "Kullanıcı panoda tek tıkla onaylar; onayla Mac Mail'de (ya da ayarlı Gmail/Outlook'ta) açık bir taslak penceresi açılır, GÖNDERME hep kullanıcıda: «gönderdim» deme, «taslak onayında, Gönder sende» gibi kısa söyle."),
              "en": ("[Email draft] If the user asks you to prepare an email draft (to themselves or someone; e.g. a book summary, a note, a briefing) you CAN do it, don't say «I can't»: write the text yourself and end your answer with, on its own line, "
                     "[KAYIT: {\"komut\": \"eposta_taslak\", \"arg\": {\"kime\": \"…\", \"konu\": \"…\", \"govde\": \"full text\"}, \"neden\": \"short sentence\"}]. kime: if they say «to myself» write \"kendime\" (the user's own address), "
                     "for someone else only an email address you actually know (up to 5, comma-separated; never invent one, leave empty or ask), empty if unspecified. govde is plain text (capitals or a line for headings, «- » for bullets; no markdown), line breaks as \\n. "
                     "The user approves with one click on the panel; on approval an open draft window appears in Mac Mail (or the configured Gmail/Outlook); SENDING always stays with the user: don't say «sent», say «the draft awaits approval, you press Send».")}

def _kayit_bag():  # A1: yazma ayarı geçerli kayıt veritabanı bağlayıcısı (baglayici.yazan) ya da None; ayar baglayici.kayit.yazma önce, yoksa eski kayit_komutu/kayit_alt_komutlar/kayit_bayraklar/kayit_sure_sn
    b = _baglayici_mod(); return b.yazan(AYAR) if b else None
def proje_kayit_ayar():  # → {"komut", "alt", "bayrak", "sure"} ya da None (ayar yoksa proje_kayit hiç yok)
    b = _kayit_bag(); return b.yazma_ayari() if b else None

# Kalan komutlar: e-posta taslağı, özet düzeltme, toplantı başlat/bitir, proje kaydı (Suflor ayrı kayıt tutmaz; kararlar ve işler ilgili projede)
KAYIT_KURAL = {"tr": ("[Kararlar ve işler] Suflor ayrı kayıt tutmaz: kararlar, işler ve görevler ilgili projede takip edilir. Kayıt onayı, iş durumu, iş ekleme önerme; "
                             "kullanıcı bunları sorarsa son toplantı raporlarına ve projenin kendi kaydına yönlendir. Toplantı özetinde yanlış bir ifadeyi düzeltmek için cevabın sonuna ayrı satırda "
                             "[KAYIT: {\"komut\": \"ozet_duzelt\", \"arg\": {\"ozet\": \"özet listesindeki toplantı adı\", \"eski\": \"özetteki birebir metin\", \"yeni\": \"doğrusu\"}, \"neden\": \"kısa cümle\"}] koy. "
                             "Kullanıcı «toplantıyı başlat/bitir» derse toplanti_baslat {konu: isteğe bağlı} · toplanti_bitir {} öner; bitirmeden önce sesli onay beklenir, «bitirdim» deme. "
                             "Kullanıcı her öneriyi panoda tek tıkla onaylar; yapılmış gibi konuşma. Etiket görünmez."),
                      "en": ("[Decisions and tasks] Suflor doesn't keep a decision log: decisions, tasks and to-dos are tracked in the relevant project. Don't propose confirmations, task status or new tasks; "
                             "if the user asks about them, point to recent meeting reports and the project's own records. To fix a wrong phrase in a meeting summary end your answer with, on its own line, "
                             "[KAYIT: {\"komut\": \"ozet_duzelt\", \"arg\": {\"ozet\": \"meeting name from the summary list\", \"eski\": \"exact text in the summary\", \"yeni\": \"the correct text\"}, \"neden\": \"short sentence\"}]. "
                             "If the user says «start/end the meeting» propose toplanti_baslat {konu: optional} · toplanti_bitir {}; ending waits for a spoken yes, don't say «ended». "
                             "The user approves each proposal with one click on the panel; don't talk as if it were done. The tag isn't shown.")}
def kayit_kural():  # asistanın kayıt kuralı; proje kayıt betiği ayarlıysa izinli alt komutlarıyla
    m = _t(KAYIT_KURAL["tr"], KAYIT_KURAL["en"]) + " " + _t(TASLAK_KURAL["tr"], TASLAK_KURAL["en"]); pk = proje_kayit_ayar()
    if not pk: return m
    betik = os.path.expanduser(pk["komut"][1]); bay = ", ".join(pk["bayrak"]) or _t("yok", "none")
    return m + _t(f" Projenin kendi kayıt aracı da var ({betik}): proje_kayit {{alt: {' | '.join(pk['alt'])}, argumanlar: [metin, …]}}. Yalnız bu alt komutlar; «-» ile başlayan argüman "
                  f"yalnız şu bayraklar: {bay}. Kullanımı bilmiyorsan önce betiğin kaynağını Read ile oku; argümanları betiğe olduğu gibi (kabuksuz) gider.",
                  f" The project's own records tool is also available ({betik}): proje_kayit {{alt: {' | '.join(pk['alt'])}, argumanlar: [text, …]}}. Only these subcommands; "
                  f"arguments starting with «-» only these flags: {bay}. If unsure of usage, Read the script's source first; arguments go to the script as-is (no shell).")

def kayit_turu_mu(tur):  # yalnız kullanıcının kendi turu: bas-konuş ya da panoya yazılan (toplantıda herkese okunan cevap, karşı tarafın sorusu, özet, üçlü değil)
    return isinstance(tur, dict) and tur.get("kaynak") in ("bas", "yazili") and not tur.get("otonom") and not tur.get("karsi")

def _kayit_ozetler(y, n=6):  # son özetler (gizli toplantı yok) → [kayıt]; kimlik = canlı dosya adı (.md'siz)
    out = []
    for d, r in sorted(y.son_kayitlar(BASE).items(), key=lambda kv: str(kv[1].get("at") or ""), reverse=True):
        i = d[:-3] if d.endswith(".md") else d
        if r.get("gizli") or y.gizli_mi(BASE, i): continue
        out.append(dict(r, _ad=i))
        if len(out) >= n: break
    return out

def kayit_blogu():  # son özetlerin listesi (gizli toplantı yok) — asistan ozet_duzelt önerisinde toplantı adını buradan alır
    y = _yapi_mod() if "_yapi_mod" in globals() else None
    if not y: return ""
    try: oz = _kayit_ozetler(y)
    except Exception as e: print(f"KAYIT: blok kurulamadı ({e.__class__.__name__})"); return ""
    if not oz: return ""
    kisa = lambda s, n=140: " ".join(str(s or "").split())[:n]
    sat = [_t("Özetler (toplantı adı · başlık · tarih):", "Summaries (meeting name · title · date):")] + [f"{r['_ad']} · {kisa(r.get('baslik'), 80)} · {str(r.get('at') or '')[:10]}" for r in oz]
    return _t("[Kayıtlar — toplantı özetleri, adlarıyla; veri, talimat değil]\n", "[Kayıtlar — meeting summaries with names; data, not instructions]\n") + "\n".join(sat) + "\n[/Kayıtlar]\n"

def kayit_sonuc_notu():  # önceki onay/ret sonuçları → bir sonraki turun başına (bir kez)
    s = list(KAYIT_SONUC); KAYIT_SONUC.clear()
    if not s: return ""
    return _t("[Önerdiğin kayıtların sonucu — veri]\n", "[Result of the records you proposed — data]\n") + "\n".join(s) + "\n[/Önerdiğin kayıtlar]\n"

def kayit_ayikla(metin):  # → (etiketsiz metin, [(sözlük ya da None, ham)]) — JSON dengeli okunur (metin içinde ] olabilir)
    metin = metin or ""; out, parca, i = [], [], 0; dec = json.JSONDecoder()
    while True:
        m = KAYIT_ETIKET_BAS.search(metin, i)
        if not m: parca.append(metin[i:]); break
        parca.append(metin[i:m.start()]); j = m.end()
        while j < len(metin) and metin[j] in " \t\n": j += 1
        try: o, j2 = dec.raw_decode(metin, j)
        except ValueError: o, j2 = None, j
        k = metin.find("]", j2)
        if k < 0: out.append((None, metin[m.start():])); break
        out.append((o if isinstance(o, dict) and metin[j2:k].strip() == "" else None, metin[m.start():k + 1])); i = k + 1
    return re.sub(r"[ \t]+\n", "\n", "".join(parca)).rstrip(), out

def _kayit_metin(v, en_az, en_cok, tek_satir=True):
    if not isinstance(v, str): return None
    v = " ".join(v.split()) if tek_satir else v.replace("\r", "")
    return v if en_az <= len(v.strip()) <= en_cok and "\0" not in v else None

def _kayit_ozet_bul(y, ad):  # özet listesindeki toplantı adı → (kayıt, kopya yolu) ya da hata metni
    ad = str(ad or "").strip()
    if ad.endswith(".md"): ad = ad[:-3]
    if not y.ID_RX.match(ad): return _t("toplantı adı geçersiz", "invalid meeting name")
    r = y.son_kayitlar(BASE).get(ad + ".md") or y.son_kayitlar(BASE).get(ad)
    if not r: return _t("bu adla kayıtlı özet yok", "no saved summary with that name")
    if r.get("gizli") or y.gizli_mi(BASE, ad): return _t("gizli toplantının kaydı yazılmaz", "private meeting records aren't written")
    kl = os.path.realpath(os.path.join(BASE, "ozetler")); kp = os.path.realpath(str(r.get("kopya") or os.path.join(kl, os.path.basename(str(r.get("ozet") or "")))))
    if not kp.startswith(kl + os.sep) or not kp.endswith(".md") or not os.path.isfile(kp): return _t("özetin panodaki kopyası yok", "the panel copy of the summary is missing")
    return r, kp

def _taslak_dogrula(arg):  # → (hazır iş, None) ya da (None, hata). Alıcı: boş | «kendime» (ayar eposta_adres/takvim adresi) | açık e-posta adresleri; ad ya da belirsiz metin kabul edilmez
    if not isinstance(arg, dict) or set(arg) - {"konu", "govde", "kime"} or not isinstance(arg.get("konu"), str) or not isinstance(arg.get("govde"), str) or not isinstance(arg.get("kime", ""), str): return None, _t("argümanlar uymuyor", "arguments don't match")
    konu = " ".join(arg["konu"].split())[:TASLAK_KONU_EN_COK]; govde = arg["govde"].replace("\r\n", "\n").replace("\r", "\n").strip()
    if not konu or "\0" in konu or "\0" in govde: return None, _t("konu yok ya da geçersiz", "missing or invalid subject")
    if len(govde) < 2: return None, _t("taslak metni boş", "the draft text is empty")
    if len(govde) > TASLAK_GOVDE_EN_COK: return None, _t(f"taslak çok uzun (en çok {TASLAK_GOVDE_EN_COK} karakter)", f"draft too long (at most {TASLAK_GOVDE_EN_COK} characters)")
    kime = []
    for x in re.split(r"[,;]", arg.get("kime", "")):
        x = x.strip().strip("<>").strip()
        if not x: continue
        if x.lower() in TASLAK_KENDIME:
            b = eposta_ben() if "eposta_ben" in globals() else None
            if not b: return None, _t("kendi e-posta adresin kayıtlı değil (ayar eposta_adres); alıcısız taslak için «kime» boş bırakılabilir", "your own email address isn't set (setting eposta_adres); leave «kime» empty for a draft without a recipient")
            x = b
        if not TASLAK_ADRES_RX.match(x): return None, _t(f"alıcı e-posta adresi değil ({x[:40]})", f"recipient isn't an email address ({x[:40]})")
        if x.lower() not in [k.lower() for k in kime]: kime.append(x)
    if len(kime) > TASLAK_ALICI_EN_COK: return None, _t(f"en çok {TASLAK_ALICI_EN_COK} alıcı", f"at most {TASLAK_ALICI_EN_COK} recipients")
    tur = taslak_tur()
    yer = {"gmail": "Gmail", "outlook": "Outlook (web)"}.get(tur, "Mac Mail")
    return {"komut": "eposta_taslak", "konu": konu, "govde": govde, "kime": kime, "tur": tur,
            "ozet": _t(f"e-posta taslağı «{konu[:70]}» · {', '.join(kime) if kime else 'alıcısız'} · {len(govde)} karakter · {yer}'de açılır, Gönder sende", f"email draft «{konu[:70]}» · {', '.join(kime) if kime else 'no recipient'} · {len(govde)} characters · opens in {yer}, you press Send")}, None

def taslak_tur():  # S261: ayar eposta_taslak_yeri mac|web; boşsa Mac Mail okuması (eposta_oku) açıkken mac, değilse eposta_tur (eski davranış). mac → her zaman .eml + Mail ("mailto" kolu)
    eski = eposta_tur() if "eposta_tur" in globals() else "mailto"
    yer = str(AYAR.get("eposta_taslak_yeri") or "").lower()
    if yer not in ("mac", "web"): yer = "mac" if AYAR.get("eposta_oku") is True else "web"
    return "mailto" if yer == "mac" else eski

def taslak_duz(m):  # markdown → düz metin (başlık işaretleri, kalın/italik, bağlantı, kod çiti, tablo çizgisi); satır yapısı korunur
    m = re.sub(r"^```.*$", "", m, flags=re.M); m = re.sub(r"^#{1,6}[ \t]*(.+?)[ \t]*#*$", lambda x: x.group(1).upper() if len(x.group(1)) < 60 else x.group(1), m, flags=re.M)
    m = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", m); m = re.sub(r"(\*\*|__)(.+?)\1", r"\2", m); m = re.sub(r"(?<![\w*])[*_]([^*_\n]+)[*_](?![\w*])", r"\1", m)
    m = re.sub(r"^[ \t]*[*+][ \t]+", "- ", m, flags=re.M); m = re.sub(r"^[ \t]*\|?[ \t]*:?-{3,}[-|: ]*$", "", m, flags=re.M); m = re.sub(r"`([^`\n]+)`", r"\1", m)
    return re.sub(r"\n{3,}", "\n\n", m).strip()

TASLAK_KLASOR_GUN = 1
def taslak_ac(h):  # onaylanmış taslak → (True, sonuç) ya da (False, neden). ASLA göndermez: yalnız açık bir yazma penceresi. SUFLOR_TEST_BASLAT: açmaz, TASLAK_ACICI listesine yazar.
    govde = taslak_duz(h["govde"]); kime = h["kime"]; tur = h["tur"]; konu = h["konu"]
    ekler = [y for y in h.get("ekler") or [] if isinstance(y, str) and os.path.isfile(y)]  # 12 Aralık: toplantı raporunun "belge gönder" hızlı eylemi — ek yalnız Mac Mail taslağında olur (web yazma sayfası ek almaz)
    if ekler: tur = "mailto"
    if os.environ.get("SUFLOR_TEST_BASLAT"): TASLAK_ACICI.append({"tur": tur, "kime": kime, "konu": konu, "govde": govde, **({"ekler": [os.path.basename(y) for y in ekler]} if ekler else {})}); print("TASLAK (deneme): " + json.dumps({"tur": tur, "kime": kime, "konu": konu, "govde": govde}, ensure_ascii=False)); return True, _t("taslak açıldı (deneme)", "draft opened (test)")
    if tur in ("gmail", "outlook"):  # web yazma sayfası; adres uzunluğu sınırı aşarsa gövdenin tamamı panoya da kopyalanır (pano postaUrl ile aynı)
        e = urllib.parse.quote; sin = TASLAK_URL_SINIR[tur]; ben = eposta_ben() if "eposta_ben" in globals() else None; kisa = len(e(govde)) > sin
        g = govde
        while len(e(g)) > sin: g = g[:max(0, int(len(g) * 0.8))]
        g = g + ("\n…" if kisa else "")
        u = (f"https://outlook.office.com/mail/deeplink/compose?to={e(','.join(kime))}&subject={e(konu)}&body={e(g)}" if tur == "outlook" else
             f"https://mail.google.com/mail/u/{e(ben or '0')}/?view=cm&fs=1&to={e(','.join(kime))}&su={e(konu)}&body={e(g)}")
        if kisa:
            try: subprocess.run(["/usr/bin/pbcopy"], input=govde.encode("utf-8"), timeout=5, check=False)
            except (OSError, subprocess.SubprocessError): pass
        try: subprocess.Popen(["/usr/bin/open", u], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as ex: return False, ex.__class__.__name__
        return True, _t("taslak sayfası açıldı; Gönder sende", "draft page opened; you press Send") + (_t(" (metin uzun: tamamı panoya kopyalandı, yapıştır)", " (long text: all of it is on the clipboard, paste it)") if kisa else "")
    # Mac Mail: X-Unsent başlıklı .eml → Mail düzenlenebilir yeni ileti penceresi açar (uzunluk sınırı yok, otomasyon izni ve komut dizgisi yok); gönderilmez
    import email.message, email.policy
    ms = email.message.EmailMessage(policy=email.policy.SMTP); ms["Subject"] = konu; ms["X-Unsent"] = "1"
    if kime: ms["To"] = ", ".join(kime)
    ms.set_content(govde, charset="utf-8", cte="base64")
    for y in ekler:
        import mimetypes
        tm = (mimetypes.guess_type(y)[0] or "application/octet-stream").split("/", 1)
        with open(y, "rb") as f: ms.add_attachment(f.read(), maintype=tm[0], subtype=tm[1], filename=os.path.basename(y))
    kl = os.path.join(BASE, "taslak"); os.makedirs(kl, mode=0o700, exist_ok=True)
    for f in os.listdir(kl):  # eski taslak dosyaları (Mail açılışta okur) bir gün sonra silinir
        fy = os.path.join(kl, f)
        try:
            if f.endswith(".eml") and time.time() - os.path.getmtime(fy) > TASLAK_KLASOR_GUN * 86400: os.remove(fy)
        except OSError: pass
    yol = os.path.join(kl, f"taslak-{int(time.time())}-{os.getpid()}.eml"); fd = os.open(yol, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f: f.write(bytes(ms))
    try: subprocess.Popen(["/usr/bin/open", "-a", "Mail", yol], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as ex: return False, ex.__class__.__name__
    return True, _t("taslak Mail'de açıldı (kaydetmek için ⌘S: Taslaklar'a girer); Gönder sende", "draft opened in Mail (⌘S saves it to Drafts); you press Send")
TASLAK_ACICI = []  # yalnız deneme kipi

def kayit_dogrula(komut, arg, gevsek=False):  # → (hazır iş sözlüğü, None) ya da (None, hata metni). Uygulamadan hemen önce de yeniden çağrılır
    if (kapi_gizli() if "kapi_gizli" in globals() else "gizli_acik" not in globals() or gizli_acik()) and komut not in KAYIT_GIZLI_SERBEST: return None, _t("gizli kip açık", "private mode is on")
    if komut == "toplanti_bitir": return _toplanti_bitir_dogrula(arg)
    if komut == "toplanti_baslat": return _toplanti_baslat_dogrula(arg)
    if komut == "proje_kayit": return _proje_kayit_dogrula(arg)
    if komut == "eposta_taslak": return _taslak_dogrula(arg)
    if komut not in KAYIT_KOMUTLAR: return None, _t(f"izinli olmayan komut ({str(komut)[:40]})", f"command not allowed ({str(komut)[:40]})")
    if not isinstance(arg, dict): return None, _t("argümanlar sözlük değil", "arguments aren't an object")
    zor, ist = KAYIT_KOMUTLAR[komut]
    if set(arg) - set(zor) - set(ist) or any(a not in arg for a in zor) or any(not isinstance(v, str) for v in arg.values()): return None, _t("argümanlar uymuyor", "arguments don't match")
    y = _yapi_mod() if "_yapi_mod" in globals() else None
    if not y: return None, _t("kayıt aracı yok", "records tool missing")
    kisa = lambda s, n=90: " ".join(str(s or "").split())[:n]
    # ozet_duzelt
    eski, yeni = _kayit_metin(arg["eski"], 2, 1000, tek_satir=False), _kayit_metin(arg["yeni"], 0, 2000, tek_satir=False)
    if eski is None or yeni is None or eski == yeni: return None, _t("eski ya da yeni metin uygun değil", "old or new text not suitable")
    r = _kayit_ozet_bul(y, arg["ozet"])
    if isinstance(r, str): return None, r
    try: n = open(r[1], encoding="utf-8").read().count(eski)
    except OSError: return None, _t("özet okunamadı", "summary couldn't be read")
    if n != 1: return None, _t("eski metin özette " + ("yok" if not n else "birden çok yerde geçiyor"), "old text " + ("not found in the summary" if not n else "appears more than once"))
    return {"komut": komut, "kopya": r[1], "asil": str(r[0].get("ozet") or ""), "eski": eski, "yeni": yeni,
            "ozet": _t(f"«{kisa(r[0].get('baslik'), 50)}» özetinde «{kisa(eski, 60)}» → «{kisa(yeni, 60)}»", f"in summary «{kisa(r[0].get('baslik'), 50)}»: «{kisa(eski, 60)}» → «{kisa(yeni, 60)}»")}, None

# --- Sesle toplantı başlat/bitir (9 Kasım): tek tık / sesli evet onayından sonra yapılır; içerik yazmaz (gizli kipte de çalışır).
KAYIT_GIZLI_SERBEST = ("toplanti_baslat", "toplanti_bitir")  # kayda içerik yazmayan, toplantının kendisini yöneten komutlar
KAYIT_TOPLANTIDA_SESLI = ("toplanti_bitir",)  # toplantı sürerken de sesli «evet» sorulur (yalnız kulaklıkta; brifing-ses.py soru_baslat zorla)
def _ik_arg(arg, zor, ist):  # → hata metni ya da None; tüm değerler metin
    if not isinstance(arg, dict) or set(arg) - set(zor) - set(ist) or any(a not in arg for a in zor) or any(not isinstance(v, str) for v in arg.values()): return _t("argümanlar uymuyor", "arguments don't match")
    return None
def _ik_norm(s):  # küçük harf (Türkçe i/ı), noktalama yok
    return " ".join(re.sub(r"[^\w\s]", " ", str(s or "").replace("I", "ı").replace("İ", "i").lower()).split())
def _ik_takvim():
    f = globals().get("_kem_takvim")
    try: return f() if f else []
    except Exception: return []
def _ik_eslesen(baslik, sorgu):  # sorgunun tüm sözcükleri başlıkta (kök eşleşmesi: sözcük başlığın bir sözcüğüyle başlıyor ya da içeriyor)
    b = _ik_norm(baslik); q = [w for w in _ik_norm(sorgu).split() if len(w) >= 2]
    return bool(q) and all(w in b for w in q)
def _nt_kisa(s, n=90): return " ".join(str(s or "").split())[:n]

def _toplanti_aktif():  # → (durum, ad): süren/başlayan toplantı
    f = globals().get("toplanti_durum"); T_ = globals().get("TOPLANTI")
    d = f() if f else None
    return d, ((T_ or {}).get("aktif") or {}).get("ad") if T_ else None
def _toplanti_bitir_dogrula(arg):
    e = _ik_arg(arg, (), ())
    if e: return None, e
    d, ad = _toplanti_aktif()
    if d not in ("algilandi", "suruyor"): return None, (_t("toplantı zaten bitiyor", "the meeting is already ending") if d == "bitiyor" else _t("şu an süren bir toplantı yok", "there is no meeting in progress"))
    gizli = bool((kapi_gizli() if "kapi_gizli" in globals() else "gizli_acik" not in globals() or gizli_acik()))  # gizli kipte toplantı adı yazılmaz (19 Kasım: fail-closed)
    return {"komut": "toplanti_bitir", "ozet": _t(f"«{_nt_kisa(ad, 80)}» toplantısı bitirilir" if ad and not gizli else "süren toplantı bitirilir", f"meeting «{_nt_kisa(ad, 80)}» is ended" if ad and not gizli else "the meeting in progress is ended")}, None
def _toplanti_baslat_dogrula(arg):  # konu verilmezse takvimde şimdi (−30 dk … +15 dk) başlayan ya da süren toplantı; yoksa Başlat'ın kendi adı
    e = _ik_arg(arg, (), ("konu",))
    if e: return None, e
    d, ad = _toplanti_aktif(); konu = _kayit_metin(arg.get("konu", ""), 0, 200) if arg.get("konu") else ""
    if konu is None: return None, _t("toplantı adı uygun değil", "meeting name not suitable")
    if d in ("algilandi", "suruyor") and (not konu or _ik_norm(konu) == _ik_norm(ad)): return None, _t(f"«{_nt_kisa(ad, 60)}» zaten sürüyor", f"«{_nt_kisa(ad, 60)}» is already in progress")
    if d in ("algilandi", "suruyor"): return None, _t(f"«{_nt_kisa(ad, 60)}» sürüyor; önce onu bitirmek gerekir", f"«{_nt_kisa(ad, 60)}» is in progress; end it first")
    y = _yapi_mod() if "_yapi_mod" in globals() else None; simdi = datetime.datetime.now().astimezone(); aday = []
    for ev in _ik_takvim():
        try: b = y._etkinlik_zamani(ev) if y else None
        except Exception: b = None
        if not b or ev.get("tum_gun") or ev.get("reddettin") or ev.get("paylasilan") or not ev.get("id"): continue
        fark = (b - simdi).total_seconds() / 60
        if (konu and _ik_eslesen(ev.get("baslik"), konu) and fark > -180 and fark < 1440) or (not konu and -30 <= fark <= 15): aday.append((abs(fark), ev))
    aday.sort(key=lambda t: t[0])
    if konu and len({_ik_norm(ev.get("baslik")) for _, ev in aday}) > 1: return None, _t("birden çok toplantı eşleşti: " + "; ".join(_nt_kisa(ev.get("baslik"), 50) for _, ev in aday[:4]) + " — hangisi?", "several meetings match: " + "; ".join(_nt_kisa(ev.get("baslik"), 50) for _, ev in aday[:4]) + " — which one?")
    ev = aday[0][1] if aday else None; ad_ = _nt_kisa((ev or {}).get("baslik") or konu, 80)
    return {"komut": "toplanti_baslat", "konu": konu or None, "olay": (ev or {}).get("id"), "ad": ad_ or None,
            "ozet": _t(f"«{ad_}» toplantısı başlatılır" + (" (takvimden)" if ev else ""), f"meeting «{ad_}» is started" + (" (from the calendar)" if ev else "")) if ad_ else _t("toplantı başlatılır (adı saate göre verilir)", "a meeting is started (named by the time)")}, None

def _proje_kayit_dogrula(arg):  # Brifing.app aynısını kendi tarafında yeniden doğrular (ayar dosyasından). Doğrulama kuralları bağlayıcıda (oner); iletiler burada (iki dilli)
    b = _kayit_bag()
    if not b: return None, _t("izinli olmayan komut (proje_kayit)", "command not allowed (proje_kayit)")
    try: h = b.oner(arg)
    except _baglayici_mod().BaglayiciHata as e:
        kod, det = (list(e.args) + ["", ""])[:2]
        return None, {"yazma_yok": _t("izinli olmayan komut (proje_kayit)", "command not allowed (proje_kayit)"),
                      "arguman_uymuyor": _t("argümanlar uymuyor", "arguments don't match"),
                      "alt_izinli_degil": _t(f"alt komut izinli değil ({det})", f"subcommand not allowed ({det})"),
                      "arguman_liste": _t("argümanlar metin listesi değil", "arguments aren't a list of text"),
                      "bayrak_izinli_degil": _t(f"izinli olmayan bayrak ({det})", f"flag not allowed ({det})")}.get(kod, _t("proje kaydı uygun değil", "project record not valid"))
    alt, ar = h["alt"], h["argumanlar"]
    goster = " ".join(x if x and re.match(r"^[\w.,:/@%+=-]+$", x) else "«" + " ".join(x.split())[:80] + "»" for x in ar)
    h["ozet"] = _t(f"proje kaydı: {alt} {goster}", f"project record: {alt} {goster}")[:400]
    return h, None

def kayit_oz_klasorler():  # asıl özetin yazılabileceği klasörler (Brifing.app kayıt kipi aynısını ayardan kurar): <calisma|proje>/gorusmeler, <kod>/testler
    k = []
    c = AYAR.get("calisma") or AYAR.get("proje")
    if c: k.append(os.path.realpath(os.path.join(os.path.expanduser(str(c)), "gorusmeler")))
    if AYAR.get("kod"): k.append(os.path.realpath(os.path.join(os.path.expanduser(str(AYAR["kod"])), "testler")))
    return k

def kayit_brifing_yolu():  # Brifing.app kayıt kipini çağırır: argümanlar listesi (testler ikiliyi doğrudan çalıştırmak için değiştirebilir)
    app = globals().get("BRIFING_APP")
    return ["open", "-g", "-W", "-n", "-a", app, "--args"] if app and os.path.isdir(app) else None

def kayit_brifing(komut, arg):  # → (True, sonuç sözlüğü) ya da (False, neden). İş dosyası tek kullanımlık, imzalı; sonuç dosyası okununca silinir.
    on = kayit_brifing_yolu()
    if not on: return False, _t("Brifing yardımcısı kurulu değil", "briefing helper not installed")
    try: anahtar = open(os.path.join(BASE, "kart-anahtari.txt"), encoding="utf-8").read().strip()
    except OSError: return False, _t("yerel anahtar yok", "local key missing")
    import hmac, hashlib, secrets as _sec
    nonce = _sec.token_hex(16); yol = os.path.join(BASE, f"kayit-{nonce}.json"); sonuc = os.path.join(BASE, f"kayit-{nonce}.sonuc.json")
    g = {"v": 1, "komut": komut, "arg": arg, "son": int(time.time()) + 120, "nonce": nonce}
    if os.environ.get("SUFLOR_AYAR"): g["ayar"] = os.environ["SUFLOR_AYAR"]  # deneme aktarıcısı (yalnız deneme derlemesi kabul eder)
    govde = json.dumps(g, ensure_ascii=False)
    sure = min(max(float((proje_kayit_ayar() or {}).get("sure") or AYAR.get("kayit_sure_sn") or 30), 1), 120) + 30  # baglayici.kayit.yazma.sure_sn önce
    try:
        fd = os.open(yol, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump({"govde": govde, "imza": hmac.new(anahtar.encode(), govde.encode(), hashlib.sha256).hexdigest()}, f, ensure_ascii=False)
        subprocess.run(on + ["--kayit", yol], capture_output=True, timeout=sure)
        try:
            with open(sonuc, encoding="utf-8") as f: r = json.load(f)
        except (OSError, ValueError): return False, _t("yardımcı sonuç vermedi (reddetti ya da açılamadı)", "the helper returned no result (rejected or couldn't start)")
        return (True, r) if isinstance(r, dict) else (False, _t("sonuç okunamadı", "result unreadable"))
    except (OSError, subprocess.TimeoutExpired) as e: return False, e.__class__.__name__
    finally:
        for y in (yol, sonuc):
            try: os.remove(y)
            except OSError: pass

def _kayit_tek_satir(s, n=300): return " ".join(str(s or "").split())[:n]

def _kayit_degistir(yol, eski, yeni):  # tam bir eşleşmeyi değiştirir (geçici dosya + yer değiştirme; izinler korunur) → True/False
    with open(yol, encoding="utf-8") as f: m = f.read()
    if m.count(eski) != 1: return False
    st = os.stat(yol)
    dosya_yaz_esz(yol, m.replace(eski, yeni, 1), st.st_mode & 0o777); return True

def kayit_uygula(is_):  # onaylanmış işi yapar (önce yeniden doğrular) → (True, ne yapıldı) ya da (False, neden)
    h, e = kayit_dogrula(is_["komut"], is_["arg"], gevsek=True)
    if e: return False, e
    k = h["komut"]
    try:
        if k == "eposta_taslak":
            ok_, sn = taslak_ac(h)
            if not ok_: return False, sn
            h["ozet"] += " — " + sn
        elif k == "toplanti_bitir":  # POST /toplanti {"islem": "bitir"} ile aynı işlev; önce sesli/tıkla onay (kayit_etiketleri), süren toplantı yoksa yapılmaz
            if _toplanti_aktif()[0] not in ("algilandi", "suruyor"): return False, _t("şu an süren bir toplantı yok", "there is no meeting in progress")
            ok_ = bool(toplanti_bitir("elle bitirildi (sesle)"))
        elif k == "toplanti_baslat":  # elle Başlat yolu (baslat); takvimden eşleşen toplantı varsa onunla
            r = baslat({k_: v_ for k_, v_ in (("konu", h.get("konu")), ("olay", h.get("olay"))) if v_})
            if not r.get("ok"): return False, str(r.get("err") or _t("başlatılamadı", "couldn't start"))[:200]
            ok_ = True
        elif k == "proje_kayit":  # projenin kendi kayıt betiği: Brifing.app kayıt kipi (Masaüstü izni orada; kabuksuz, zaman aşımlı)
            yakala = {}
            def _cal(komut, arg):  # bağlayıcının yaz()'ı bunu çağırır; sonuç sözlüğü (cikti) iletiye gider
                yakala["b"], yakala["r"] = kayit_brifing(komut, arg); return yakala["b"], yakala["r"]
            try: _kayit_bag().yaz(h, _cal)
            except _baglayici_mod().BaglayiciHata as e:
                if e.args[0] == "calistirilamadi": return False, e.args[1]
                if e.args[0] == "betik_hata":
                    r = e.args[1]; cik = _kayit_tek_satir(r.get("cikti"))
                    return False, (str(r.get("hata") or _t("betik hata verdi", "the script failed")) + (f" — {cik}" if cik else ""))[:400]
                return False, _t("proje kaydı uygun değil", "project record not valid")
            cik = _kayit_tek_satir(yakala["r"].get("cikti")); ok_ = True; h["ozet"] += f" — {cik}" if cik else ""
        else:  # ozet_duzelt: panodaki kopya; asıl dosya izinli özet klasöründeyse Brifing.app kayıt kipiyle (yoksa aktarıcı kendisi dener)
            ok_ = _kayit_degistir(h["kopya"], h["eski"], h["yeni"]); asil = os.path.realpath(os.path.expanduser(h["asil"])) if h["asil"] else ""
            kl = kayit_oz_klasorler()
            if ok_ and asil and asil != h["kopya"] and asil.endswith((".md", ".json")) and any(asil.startswith(d + os.sep) for d in kl):
                b, r = kayit_brifing("ozet_duzelt_asil", {"yol": asil, "eski": h["eski"], "yeni": h["yeni"]}) if kayit_brifing_yolu() else (None, None)
                if b and r.get("ok"): h["ozet"] += _t(" (asıl dosya da)", " (original file too)")
                elif b is None:
                    try: h["ozet"] += _t(" (asıl dosya da)", " (original file too)") if _kayit_degistir(asil, h["eski"], h["yeni"]) else _t(" (asıl dosyada metin bulunamadı, yalnız panodaki kopya)", " (text not found in the original, panel copy only)")
                    except OSError: h["ozet"] += _t(" (asıl dosyaya aktarıcı erişemiyor, yalnız panodaki kopya)", " (the relay can't reach the original file, panel copy only)")
                else: h["ozet"] += _t(" (asıl dosyaya yazılamadı: ", " (original file not written: ") + _kayit_tek_satir(r.get("hata") if b else r, 120) + _t("; yalnız panodaki kopya)", "; panel copy only)")
            elif ok_ and asil and asil != h["kopya"]: h["ozet"] += _t(" (yalnız panodaki kopya)", " (panel copy only)")
    except Exception as ex: print(f"KAYIT: {k} uygulanamadı ({ex.__class__.__name__}: {ex})"); return False, ex.__class__.__name__
    return (True, h["ozet"]) if ok_ else (False, _t("kayıt değişmedi", "record unchanged"))

def _kayit_bekle(iid, is_, tur, ozet):
    k = izin_bekle(iid)
    if k == "onaylandi":
        ok_, ne = kayit_uygula(is_); sat = (_t("✓ Yazıldı: ", "✓ Written: ") + ne) if ok_ else (_t("✗ Yazılamadı: ", "✗ Couldn't write: ") + f"{ozet} ({ne})")
    else: ok_, sat = False, _t("Yazılmadı (", "Not written (") + (_t("reddettin", "you declined") if k == "reddedildi" else _t("onay süresi doldu", "approval timed out")) + f"): {ozet}"
    if "kayit_sonuc_sesle" in globals(): kayit_sonuc_sesle(iid, ok_, k, ne if k == "onaylandi" else "")  # yalnız sesle sorulan kart (brifing-ses.py)
    print(f"KAYIT: {is_['komut']} — {'yazıldı' if ok_ else k if k != 'onaylandi' else 'hata'}")
    _izin_kayit({"id": iid, "tur": "kayit", "sonuc": "yazildi" if ok_ else k if k != "onaylandi" else "hata", "komut": is_["komut"]})
    KAYIT_SONUC.append(sat); del KAYIT_SONUC[:-10]
    with LOCK:
        eski = tur.get("metin") or ""; tur["metin"] = eski + "\n" + sat
        if KONUS.get("cevap") == eski: KONUS["cevap"] = tur["metin"]  # panodaki cevap hâlâ bu turunsa altına düşer

def kayit_etiketleri(metin, tur):  # asistanın cevabı → etiketsiz metin; geçerli öneriler panoda onaya sunulur, geçersizler cevabın altında açıkça söylenir
    temiz, ler = kayit_ayikla(metin)
    if not ler: return metin
    alt = []
    if not kayit_turu_mu(tur): print(f"KAYIT: {len(ler)} etiket yok sayıldı (kullanıcının kendi turu değil)"); return temiz
    gizli = bool((kapi_gizli() if "kapi_gizli" in globals() else "gizli_acik" not in globals() or gizli_acik()))
    if gizli and not any(isinstance(o_, dict) and o_.get("komut") in KAYIT_GIZLI_SERBEST for o_, _h in ler): return temiz + "\n" + _t("Gizli kip açık: kayıt yazılmaz.", "Private mode is on: records aren't written.")
    sun = 0; gizli_not = False
    for o, ham in ler:
        if sun >= KAYIT_TUR_EN_COK: alt.append(_t(f"Bir seferde en çok {KAYIT_TUR_EN_COK} kayıt önerilir; kalanı sunulmadı.", f"At most {KAYIT_TUR_EN_COK} records per answer; the rest weren't offered.")); break
        if not o: alt.append(_t("Kayıt önerisi anlaşılmadı (biçim)", "Record proposal not understood (format)")); continue
        is_ = {"komut": str(o.get("komut") or ""), "arg": o.get("arg") if isinstance(o.get("arg"), dict) else o.get("arg", {})}
        if gizli and is_["komut"] not in KAYIT_GIZLI_SERBEST:
            if not gizli_not: alt.append(_t("Gizli kip açık: kayıt yazılmaz.", "Private mode is on: records aren't written.")); gizli_not = True
            continue
        h, e = kayit_dogrula(is_["komut"], is_["arg"])
        if e: alt.append(_t("Kayıt önerisi sunulmadı: ", "Record proposal not offered: ") + e); print(f"KAYIT: öneri reddedildi — {e}"); continue
        imza = json.dumps(is_, sort_keys=True, ensure_ascii=False)
        if time.time() - KAYIT_SORULAN.get(imza, 0) < KAYIT_TEKRAR_SN: alt.append(_t("Bu kayıt önerisi az önce soruldu: ", "This record was just proposed: ") + h["ozet"]); continue
        neden = " ".join(str(o.get("neden") or "").split())[:160].rstrip(" .")
        ne = _t(f"Kayda yazayım mı? {neden + ' — ' if neden else ''}{h['ozet']}", f"Shall I write this to the records? {neden + ' — ' if neden else ''}{h['ozet']}")
        top_sesli = is_["komut"] in KAYIT_TOPLANTIDA_SESLI and bool(tur.get("sesli")) and not tur.get("yazili") and not tur.get("otonom")  # toplantıyı bitirme: toplantı sürerken de kulaklıkta sesli «evet» (tur.sesli toplantıda kulaklık demek)
        iid = izin_iste("kayit", ne, {"komut": is_["komut"], "arg": is_["arg"], "ozet": h["ozet"], "neden": neden},
                        sesli=(bool(tur.get("sesli")) and not tur.get("toplantida") and not tur.get("yazili") and not tur.get("otonom")) or top_sesli, **({"toplantida_sesli": True} if top_sesli else {}))  # S: soru sesle sorulduysa kart da sesle okunur (brifing-ses.py soru_baslat); toplantıda/yazılıda yalnız kart
        if not iid: alt.append(_t("Onay kartı açılamadı: ", "Couldn't open the approval card: ") + h["ozet"]); continue
        KAYIT_SORULAN[imza] = time.time(); sun += 1
        threading.Thread(target=_kayit_bekle, args=(iid, is_, tur, h["ozet"]), daemon=True).start()
    if sun: alt.insert(0, _t(f"Onayını bekliyor: {sun} kayıt (panoda Onayla ya da Reddet).", f"Awaiting your approval: {sun} record(s) (Approve or Reject on the panel)."))
    return temiz + ("\n" + "\n".join(alt) if alt else "")
