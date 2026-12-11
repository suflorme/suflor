# Suflor.me aktarıcı bölümü: Toplantılar — dökümler listesi, toplantılarda arama, dökümü panoda okuma (v0.116.0, eski aktarici/arsiv.py), toplantı raporu
# (rapor.json, şema v1: aktarici/rapor.py), ekranlar ve toplantı sesi (plan Aşama 2, 11 Aralık).
# Ayrı modül değildir — relay.py bunu kendi ad alanında çalıştırır (bolum("toplantilar")): BASE, _t … relay.py'nin. import etme. Python 3.9 uyumlu.
# Arama dizine (baglam.py) bağlı değil: dökümler küçük (22 Ekim: 56 dosya, 590 KB, tam tarama ~20 ms) ve süren toplantı da hemen
# aranabilsin diye .md dosyaları doğrudan okunur. Türkçe ek için kök eşleşmesi: 7+ harfte son iki, 5–6 harfte son harf düşer ("sözlük" → "sözlüğe";
# daha kısa kök "sözler"i de buluyordu). Özetin kopyası varsa (canli/ozetler/) onun satırları da aranır. Arama ses kaydına bakmaz.
# Dökümler kişi adı içerir: yalnız anahtarlı okuma uçlarından (VERI_GET) panoya gider.
import subprocess, unicodedata, urllib.parse
ARSIV_DOSYA_RX = re.compile(r"^(\d{4})-(\d{2})-(\d{2})-(\d{2})(\d{2})-(.+)\.md$")
ARSIV_SATIR_RX = re.compile(r"^\|\s*(\d{1,2}:\d{2}(?::\d{2})?)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")
ARSIV_ARA_EN_COK, ARSIV_DOKUM_EN_COK, ARSIV_METIN_EN_COK = 60, 6000, 400  # sonuç · panoda gösterilen satır · sonuçtaki metin (karakter)
_ARSIV = {}  # dosya adı → (mtime, boyut, ayrıştırılmış döküm)

def _ar_norm(s):  # küçük harf, Türkçe i/ı ve aksan sade (ğ → g, ş → s): arama ve vurgu aynı biçimle
    return "".join("i" if c in "İIı" else (unicodedata.normalize("NFKD", c)[:1] or c).lower() for c in str(s or ""))
def _ar_kok(w): return w[:-2] if len(w) >= 7 else w[:-1] if len(w) >= 5 else w
def _ar_kokler(q): return list(dict.fromkeys(_ar_kok(w) for w in re.findall(r"\w+", _ar_norm(q)) if len(w) >= 2))[:8]
def _ar_eslesir(kok, kelimeler): return any(k.startswith(kok) for k in kelimeler)

def _ar_oku(f):  # → {"baslik", "satirlar": [(saat, kim, metin, isaret, sistem)]} · mtime/boyut değişmedikçe önbellekten
    yol = os.path.join(BASE, f)
    try: st = os.stat(yol)
    except OSError: return None
    on = _ARSIV.get(f)
    if on and on[0] == st.st_mtime and on[1] == st.st_size: return on[2]
    baslik, kaynak, satirlar = None, None, []
    try:
        with open(yol, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                if baslik is None and ln.startswith("# "): baslik = ln[2:].strip().split(" — ", 1)[-1]; continue
                if kaynak is None and ln.startswith("**Başlangıç:"): kaynak = ln.strip()[:600]; continue  # platform buradan (_tp_platform)
                m = ARSIV_SATIR_RX.match(ln.rstrip("\n"))
                if not m or m.group(1) == "Saat": continue
                kim = m.group(2).strip(); sistem = kim.startswith("**")
                satirlar.append((m.group(1), kim.strip("* ").strip(), m.group(3).strip(), m.group(4).strip(), sistem))
    except OSError: return None
    d = {"baslik": baslik, "kaynak": kaynak, "satirlar": satirlar}
    if len(_ARSIV) > 400: _ARSIV.clear()
    _ARSIV[f] = (st.st_mtime, st.st_size, d); return d

def _ar_ozetler():  # döküm dosya adı → son özet kaydı (son-toplantilar.jsonl tümü; SON bellekte yalnız son 20)
    o = {}
    try:
        with open(os.path.join(BASE, "son-toplantilar.jsonl"), encoding="utf-8") as fh:
            for ln in fh:
                try: r = json.loads(ln)
                except ValueError: continue
                if isinstance(r, dict) and r.get("dosya"): o[str(r["dosya"])] = r
    except OSError: pass
    return o

def _ar_dosyalar():  # yeniden eskiye; yalnız döküm adları (yan dosyalar .md değil)
    try: ls = [f for f in os.listdir(BASE) if ARSIV_DOSYA_RX.match(f)]
    except OSError: return []
    return sorted(ls, reverse=True)

def _ar_ozet(f, d, oz):  # listede ve aramada bir toplantının özeti
    m = ARSIV_DOSYA_RX.match(f); r = oz.get(f) or {}
    konusan = [s for s in d["satirlar"] if not s[4]]
    sure = None
    if len(d["satirlar"]) >= 2:
        def dk(s): h, mi = s.split(":")[:2]; return int(h) * 60 + int(mi)
        sure = (dk(d["satirlar"][-1][0]) - dk(d["satirlar"][0][0])) % (24 * 60)
    kisiler = [k for k, _ in collections.Counter(s[1] for s in konusan).most_common(4)]
    return {"id": f[:-3], "baslik": r.get("baslik") or d["baslik"] or m.group(6).replace("-", " "),
            "at": f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}:{m.group(5)}", "sure_dk": sure, "satir": len(konusan),
            "kisiler": kisiler, "ozet": r.get("id") if r.get("kopya") and os.path.isfile(str(r["kopya"])) else None}

def arsiv_liste():  # GET /toplantilar — konuşma satırı ya da özeti olmayan dosya (ör. toplantısızken yazılan not) listeye girmez
    oz = _ar_ozetler(); out = []
    for f in _ar_dosyalar():
        d = _ar_oku(f)
        if not d or not d["satirlar"]: continue
        x = _ar_ozet(f, d, oz)
        if x["satir"] or x["ozet"]: out.append(_tp_liste_ek(x, d))
    return {"toplantilar": out, "toplam": len(out)}

def _ar_parcala(metin, kokler):  # metni [parça, eşleşti mi] listesine böler (panoda vurgu; HTML aktarıcıda üretilmez)
    out = []
    for p in re.split(r"(\w+)", metin):
        if not p: continue
        e = bool(re.match(r"\w", p)) and any(_ar_norm(p).startswith(k) for k in kokler)
        if out and out[-1][1] == e: out[-1][0] += p
        else: out.append([p, e])
    return out

def _ar_ozet_satirlari(r):  # özetin kopyasından aranacak satırlar: (saat yok, "Özet", metin, "", sistem=False)
    try:
        with open(str(r.get("kopya") or ""), encoding="utf-8", errors="replace") as fh: ls = fh.read(300000).splitlines()
    except OSError: return []
    out = []
    for ln in ls:
        if ln.lstrip().startswith("#"): continue  # başlık ("Kararlar", "Sözlük") sonuç olmasın
        t = re.sub(r"^\s*(?:[-*+]|\d+[.)]|>)\s*", "", ln).replace("**", "").strip()
        if len(t) >= 3 and not t.startswith("|---"): out.append(("", _t("Özet", "Summary"), t, "", False))
    return out

def arsiv_ara(q):  # GET /toplantilar?q=… — her satır bütün sözcükleri içermeli; yoksa en çok sözcüğü içerenler
    kokler = _ar_kokler(q)
    if not kokler: return {"q": q, "sonuclar": [], "toplam": 0}
    oz = _ar_ozetler(); adaylar = []
    for f in _ar_dosyalar():
        d = _ar_oku(f)
        if not d: continue
        r = oz.get(f) or {}
        for i, s in [(-1, x) for x in (_ar_ozet_satirlari(r) if r.get("kopya") else [])] + list(enumerate(d["satirlar"])):
            kel = re.findall(r"\w+", _ar_norm(s[1] + " " + s[2]))
            n = sum(1 for k in kokler if _ar_eslesir(k, kel))
            if n: adaylar.append((n, f, i, s, d))
    tam = [a for a in adaylar if a[0] == len(kokler)]
    secilen = tam or sorted(adaylar, key=lambda a: -a[0])
    out, toplantilar = [], {}
    for n, f, i, s, d in secilen:
        if f not in toplantilar: toplantilar[f] = _ar_ozet(f, d, oz)
        if len(out) < ARSIV_ARA_EN_COK:
            out.append({"id": f[:-3], "baslik": toplantilar[f]["baslik"], "at": toplantilar[f]["at"], "satir": i, "saat": s[0], "kim": s[1],
                        "sistem": s[4], "ozet": i < 0, "ozet_id": toplantilar[f]["ozet"], "parcalar": _ar_parcala(s[2][:ARSIV_METIN_EN_COK], kokler)})
    return {"q": q, "kokler": kokler, "tam": bool(tam), "sonuclar": out, "toplam": len(secilen), "toplanti_sayisi": len(toplantilar)}

def arsiv_dokum(i):  # GET /toplantilar/dokum?id=<dosya adı .md'siz>
    f = str(i or "") + ".md"
    if not ARSIV_DOSYA_RX.match(f) or "/" in f or f.startswith("."): return {"ok": False, "err": _t("geçersiz toplantı", "invalid meeting")}
    d = _ar_oku(f)
    if not d: return {"ok": False, "err": _t("döküm yok", "no transcript")}
    s = d["satirlar"]; m = _tp_mod(); cz = m["_Cizgi"](_tp_bas(f[:-3]), m["_satirlar"](s))  # sn: toplantı başından saniye (rapor.json ile aynı çizgi; gece yarısını geçse de artar)
    return {"ok": True, **_ar_ozet(f, d, _ar_ozetler()), "kesildi": len(s) > ARSIV_DOKUM_EN_COK, "sure_sn": cz.sure(),
            "satirlar": [{"saat": x[0], "sn": cz.sn(x[0]), "kim": x[1], "metin": asistan_goster(x[2]), "isaret": asistan_goster(x[3]), "sistem": x[4]} for x in s[:ARSIV_DOKUM_EN_COK]]}  # S133: eski dökümlerde "Claude:" hitabı

def arsiv_ozet_kaydi(i):  # son_ac'ın yedeği: SON bellekte yalnız son 20 kaydı tutar; arşivdeki eski toplantının "Özeti aç"ı için
    return next((r for r in _ar_ozetler().values() if r.get("id") == str(i or "")), None)

def arsiv_istek(yol, tam_yol):  # relay do_GET: /toplantilar[?q=…] · /toplantilar/dokum?id=… · /toplantilar/rapor?id=… · /toplantilar/zarf?id=…
    qs = urllib.parse.parse_qs(str(tam_yol).partition("?")[2])
    if yol == "/toplantilar/dokum": return arsiv_dokum((qs.get("id") or [""])[0])
    if yol == "/toplantilar/rapor": return tp_rapor((qs.get("id") or [""])[0])
    if yol == "/toplantilar/zarf": return tp_zarf((qs.get("id") or [""])[0])
    q = (qs.get("q") or [""])[0].strip()[:200]
    return arsiv_ara(q) if q else arsiv_liste()

# --- Toplantılar: rapor, ekranlar, ses (plan Aşama 2, 11 Aralık) ---------------------------------------------------------------------------------------
# Her toplantının tek kaydı canli/toplantilar/<id>/rapor.json (id = döküm dosyası kökü), tek yazarı aktarıcı: Claude taslağı POST /toplanti-rapor ile gelir,
# rapor_kur (aktarici/rapor.py) hesaplanan alanlarla birleştirir. Aynı id yeniden gelirse kayıt güncellenir ({"yeni": false}); elle seçilen proje ve
# gönderilmiş işin gönderim durumu korunur. rapor.json'u olmayan toplantı {tur: "eski"} görünümüyle açılır.
# Ses: ses arşivindeki tam kayıt (tam-ben + tam-karsi, whisper-hat.py) ilk istekte arka planda tek stereo AAC dosyaya (sol = ben, sağ = karşı)
# canli/toplantilar/<id>/toplanti.m4a olarak karıştırılır. <audio> başlık gönderemediği için ses ucu anahtar yerine kısa ömürlü bilet kabul eder
# (POST /toplantilar/ses-bilet, pano anahtarıyla; bilet yalnız bellekte, tek toplantıya bağlı, 2 saat). Ses yalnız 127.0.0.1'den sunulur, ağa gitmez.
TOPLANTILAR_DIR = os.path.join(BASE, "toplantilar")
TP_BILET_SN, TP_BILET_EN_COK, TP_PARCA = int(os.environ.get("SUFLOR_TEST_BILET_SN") or 7200), 200, 64 * 1024  # bilet ömrü (sn); ortam değişkeni yalnız test
TP_ZARF_ADIM = 0.5  # ses zarfı: kanal başına yarım saniyelik düzey (0–99)
_TP = {"bilet": {}, "uretim": set(), "zarf": set(), "rapor": {}, "mod": None}
_TP_LOCK = threading.Lock()

def _tp_mod():  # aktarici/rapor.py kendi ad alanında (saf işlevler; bölüm değil)
    if _TP["mod"] is None:
        ns = {}; yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "aktarici", "rapor.py")
        exec(compile(open(yol, encoding="utf-8").read(), yol, "exec"), ns); _TP["mod"] = ns
    return _TP["mod"]
def _tp_id(i):  # döküm kökü; yol kaçışı (/, \, .., gizli dosya, denetim karakteri) reddedilir → None
    i = str(i or "")
    if not i or len(i) > 200 or "/" in i or "\\" in i or ".." in i or i.startswith(".") or any(ord(c) < 32 for c in i): return None
    return i if ARSIV_DOSYA_RX.match(i + ".md") else None
def _tp_klasor(i): return os.path.join(TOPLANTILAR_DIR, i)
def _tp_m4a(i): return os.path.join(TOPLANTILAR_DIR, i, "toplanti.m4a")
def _tp_zarf_yol(i): return os.path.join(TOPLANTILAR_DIR, i, "zarf.json")
def _tp_platform(kaynak):  # döküm başlığındaki "Kaynak: …" → teams | meet | zoom | None
    k = str(kaynak or "")
    return next((kod for ad, kod in (("Google Meet", "meet"), ("Teams", "teams"), ("Zoom", "zoom")) if ad in k), None)
def _tp_bas(i):  # id'deki tarih ve saat → ISO (toplantı adındaki saat)
    m = ARSIV_DOSYA_RX.match(i + ".md"); return f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}:{m.group(5)}:00" if m else None
def _tp_meta(i, d):
    return {"id": i, "baslik": (d or {}).get("baslik") or ARSIV_DOSYA_RX.match(i + ".md").group(6).replace("-", " "), "bas": _tp_bas(i), "platform": _tp_platform((d or {}).get("kaynak"))}

def _tp_ekranlar(i):  # kanıt kayıtları (<id>.jsonl {"kanit": "kanit/<id>/SSDDss-n.png", "n", "at"}); dosyası silinmiş olan girmez
    out, gor = [], set()
    try:
        with open(os.path.join(BASE, i + ".jsonl"), encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                if '"kanit"' not in ln: continue
                try: r = json.loads(ln)
                except ValueError: continue
                rel = str(r.get("kanit") or "") if isinstance(r, dict) else ""
                if not rel.startswith(f"kanit/{i}/") or not isinstance(r.get("n"), int) or r["n"] in gor or not os.path.isfile(os.path.join(BASE, rel)): continue
                gor.add(r["n"]); out.append({"n": r["n"], "dosya": rel, "saat": str(r.get("at") or "")[11:19] or None})
    except OSError: pass
    return out
def _tp_ekran_sayisi(i):
    try: return sum(1 for f in os.listdir(os.path.join(KANIT_DIR, i)) if f.endswith(".png"))
    except OSError: return 0

def _tp_ses_kaynak(i):  # ses arşivindeki tam kaydın ilk bölümü (tam.json + tam-ben/karsi .wav ya da .m4a) → {"kl", "json"} | None
    kl = os.path.join(_sa_kok(), i)
    try: j = json.load(open(os.path.join(kl, "tam.json"), encoding="utf-8"))
    except (OSError, ValueError): return None
    if not isinstance(j, dict) or "bitis" not in j: return None  # kayıt sürüyor (tam.json kapanışta "bitis" alır): yarım dosya karıştırılmaz
    if not any(os.path.isfile(os.path.join(kl, f"tam-{k}.{u}")) for k in ("ben", "karsi") for u in ("wav", "m4a")): return None
    return {"kl": kl, "json": j}
def _tp_ses_durum(i):  # hazir (toplanti.m4a var) | hazirlaniyor | kaynak (üretilebilir) | None
    if os.path.isfile(_tp_m4a(i)): return "hazir"
    if i in _TP["uretim"]: return "hazirlaniyor"
    return "kaynak" if _tp_ses_kaynak(i) else None

class _TpWav:  # yalnız PCM wav okuyucu; afconvert'in WAVE_FORMAT_EXTENSIBLE (65534) başlığını da okur (Python 3.9 wave okuyamıyor)
    def __init__(s, yol):
        import struct
        s.f = open(yol, "rb"); b = s.f.read(12)
        if b[:4] != b"RIFF" or b[8:12] != b"WAVE": raise ValueError("wav değil")
        s.kanal = s.genislik = s.hiz = None; s.kalan = 0
        while True:
            u = s.f.read(8)
            if len(u) < 8: raise ValueError("veri yok")
            ad, boy = u[:4], struct.unpack("<I", u[4:])[0]
            if ad == b"fmt ":
                fm = s.f.read(boy + (boy & 1)); bic, s.kanal, s.hiz = struct.unpack("<HHI", fm[:8]); s.genislik = struct.unpack("<H", fm[14:16])[0] // 8
                if bic not in (1, 65534): raise ValueError(f"PCM değil ({bic})")
            elif ad == b"data": s.kalan = boy; break
            else: s.f.seek(boy + (boy & 1), 1)
        if not s.kanal: raise ValueError("fmt yok")
    def oku(s, n):  # n örnek (çerçeve) → bayt
        b = s.f.read(min(n * s.kanal * s.genislik, s.kalan)); s.kalan -= len(b); return b[:len(b) // (s.kanal * s.genislik) * s.kanal * s.genislik]
    def close(s): s.f.close()
# Ses zarfı (konuşma şeridindeki çubukların yüksekliği): kanal başına TP_ZARF_ADIM saniyelik RMS, kanalın kendi %99'luk düzeyine göre 0–99 (karşı ses ve
# kendi sesin ayrı ölçekte). Karışım sırasında aynı bloklardan hesaplanır; karışım yokken yalnız wav kaynaktan (ucuz: dosya bir kez okunur). zarf.json
# toplanti.m4a'nın yanında durur; ses değil, yalnız sayı dizisidir.
def _tp_rms(b):  # 16 bit PCM bayt → RMS; audioop yoksa (Python ≥ 3.13) seyrek örnekle
    if not b: return 0
    try:
        import audioop
        return audioop.rms(b, 2)
    except ImportError:
        import array
        a = array.array("h"); a.frombytes(b[:len(b) // 2 * 2]); a = a[::8]
        return int((sum(x * x for x in a) / len(a)) ** 0.5) if a else 0
def _tp_zarf_ekle(ham, b, sr):  # bir bloğun baytlarından pencere pencere RMS ekler (blok boyu pencerenin katı)
    n = max(1, int(sr * TP_ZARF_ADIM)) * 2
    for o in range(0, len(b), n): ham.append(_tp_rms(b[o:o + n]))
def _tp_zarf_olcekle(ham):
    if not ham: return []
    ref = max(300, sorted(ham)[min(len(ham) - 1, int(len(ham) * 0.99))])  # kanalın yüksek düzeyine göre; taban 300 (16 bit RMS): sessiz kanalın gürültüsü büyütülmez
    return [min(99, int(round(99 * min(1.0, x / ref) ** 0.8))) for x in ham]
def _tp_zarf_yaz(hedef, ham):  # ham: {"ben": [...], "karsi": [...]}
    tm = f"{hedef}.{os.getpid()}.tmp"  # tam_karistir küçük ad alanında da çalışır (ayrı süreç, test): aktarıcının yazma yardımcısına bağlanmaz
    try:
        with open(tm, "w", encoding="utf-8") as f: json.dump({"surum": 1, "adim_sn": TP_ZARF_ADIM, **{k: _tp_zarf_olcekle(v) for k, v in ham.items()}}, f, separators=(",", ":"))
        os.replace(tm, hedef)
    except OSError as e: print(f"TOPLANTI SESİ: zarf yazılamadı ({e.__class__.__name__})")
def _tp_zarf_uret(i):  # karışım yokken, arka planda: yalnız wav kaynaktan (m4a kaynak karışımı bekler)
    with _TP_LOCK:
        if i in _TP["zarf"] or i in _TP["uretim"]: return
        _TP["zarf"].add(i)
    def is_():
        ac = {}
        try:
            k = _tp_ses_kaynak(i)
            if not k: return
            for ad in ("ben", "karsi"):
                w = os.path.join(k["kl"], f"tam-{ad}.wav")
                if os.path.isfile(w): ac[ad] = _TpWav(w)
            if not ac or any(w.kanal != 1 or w.genislik != 2 for w in ac.values()): return
            ham = {ad: [] for ad in ac}
            for ad, w in ac.items():
                while True:
                    b = w.oku(w.hiz * 60)
                    if not b: break
                    _tp_zarf_ekle(ham[ad], b, w.hiz)
            os.makedirs(_tp_klasor(i), exist_ok=True); _tp_zarf_yaz(_tp_zarf_yol(i), ham)
        except Exception as e: print(f"TOPLANTI SESİ: zarf üretilemedi ({e.__class__.__name__})")
        finally:
            for w in ac.values():
                try: w.close()
                except Exception: pass
            with _TP_LOCK: _TP["zarf"].discard(i)
    threading.Thread(target=is_, daemon=True, name="toplanti-zarfi").start()
def tp_zarf(i):  # GET /toplantilar/zarf?id= → {ok, adim_sn, ben, karsi} | {ok: False, hazirlaniyor} (birkaç saniye sonra yeniden sor) | {ok: False}
    i = _tp_id(i)
    if not i: return {"ok": False, "err": _t("geçersiz toplantı", "invalid meeting")}
    try:
        z = json.load(open(_tp_zarf_yol(i), encoding="utf-8"))
        if isinstance(z, dict) and isinstance(z.get("adim_sn"), (int, float)): return dict(z, ok=True)
    except (OSError, ValueError): pass
    if i in _TP["zarf"] or i in _TP["uretim"]: return {"ok": False, "hazirlaniyor": True}
    k = _tp_ses_kaynak(i)
    if k and any(os.path.isfile(os.path.join(k["kl"], f"tam-{ad}.wav")) for ad in ("ben", "karsi")): _tp_zarf_uret(i); return {"ok": False, "hazirlaniyor": True}
    return {"ok": False}

# ---- ekran görüntüsünün küçüğü (Toplantılar sayfası; plan Aşama 3). Kanıt PNG'si ekran çözünürlüğünde (~1 MB): liste, film şeridi ve kenar sütunu küçüğünü ister
# (GET /kanit/…png?kucuk=1). Mac'in kendi aracıyla (sips) yerelde üretilir, toplantilar/<id>/kucuk/ altında saklanır; üretilemezse None (çağıran aslını verir).
TP_KUCUK_EN = 960
_TP_KUCUK_SIRA = threading.BoundedSemaphore(2)
def tp_kucuk(fp):
    try:
        i = _tp_id(os.path.basename(os.path.dirname(fp)))
        if not i: return None
        hedef = os.path.join(_tp_klasor(i), "kucuk", os.path.basename(fp)[:-4] + ".jpg")
        if not (os.path.isfile(hedef) and os.path.getmtime(hedef) >= os.path.getmtime(fp)):
            os.makedirs(os.path.dirname(hedef), exist_ok=True); tm = hedef + f".{threading.get_ident()}.tmp.jpg"
            with _TP_KUCUK_SIRA:
                r = subprocess.run(["/usr/bin/sips", "-Z", str(TP_KUCUK_EN), "-s", "format", "jpeg", "-s", "formatOptions", "72", fp, "--out", tm], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            if r.returncode != 0 or not os.path.isfile(tm) or os.path.getsize(tm) < 200:
                try: os.remove(tm)
                except OSError: pass
                return None
            os.replace(tm, hedef)
        with open(hedef, "rb") as f: return f.read()
    except Exception: return None
def tam_karistir(klasor, hedef=None):  # ses arşivi klasörü → stereo AAC (sol = ben, sağ = karşı); → hedef yolu | None
    # 60 sn'lik bloklarla okunur (uzun toplantı belleğe alınmaz); kanalı eksik olan sessiz kalır. Kayıt sonrası m4a'ya çevrilmişse önce wav'a açılır.
    import array, wave
    hedef = hedef or _tp_m4a(os.path.basename(os.path.normpath(klasor))); gec = []; ac = {}
    try:
        os.makedirs(os.path.dirname(hedef), exist_ok=True); kay = {}
        for k in ("ben", "karsi"):
            w, m = os.path.join(klasor, f"tam-{k}.wav"), os.path.join(klasor, f"tam-{k}.m4a")
            if os.path.isfile(w): kay[k] = w
            elif os.path.isfile(m):
                t = gecici_ad(hedef) + f".{k}.wav"; gec.append(t)
                r = subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", m, t], capture_output=True, timeout=1800)
                if r.returncode or not os.path.isfile(t): raise OSError(f"afconvert çıkış {r.returncode}")
                kay[k] = t
        if not kay: return None
        for k, y in kay.items(): ac[k] = _TpWav(y)
        sr = next(iter(ac.values())).hiz
        if any(w.kanal != 1 or w.genislik != 2 or w.hiz != sr for w in ac.values()): raise ValueError("biçim")
        tw = gecici_ad(hedef) + ".wav"; gec.append(tw); blok = sr * 60; ham = {k: [] for k in ac}
        with wave.open(tw, "wb") as o:
            o.setnchannels(2); o.setsampwidth(2); o.setframerate(sr)
            while True:
                par = {}
                for k, w in ac.items():
                    bb = w.oku(blok); a = array.array("h"); a.frombytes(bb); _tp_zarf_ekle(ham[k], bb, sr)
                    if sys.byteorder == "big": a.byteswap()
                    par[k] = a
                n = max(len(a) for a in par.values())
                if not n: break
                st = array.array("h", bytes(4 * n))
                for k, yer in (("ben", 0), ("karsi", 1)):
                    a = par.get(k)
                    if a: st[yer:yer + 2 * len(a):2] = a
                if sys.byteorder == "big": st.byteswap()
                o.writeframes(st.tobytes())
        for w in ac.values(): w.close()
        ac = {}; tm = gecici_ad(hedef) + ".m4a"; gec.append(tm)
        r = subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "48000", tw, tm], capture_output=True, timeout=3600)
        if r.returncode or not os.path.isfile(tm) or not os.path.getsize(tm): raise OSError(f"afconvert çıkış {r.returncode}")
        os.replace(tm, hedef); _tp_zarf_yaz(os.path.join(os.path.dirname(hedef), "zarf.json"), ham); print(f"TOPLANTI SESİ: hazır ({os.path.getsize(hedef) // 1024} KB)"); return hedef
    except Exception as e:
        print(f"TOPLANTI SESİ: üretilemedi ({e.__class__.__name__})"); return None
    finally:
        for w in ac.values():
            try: w.close()
            except Exception: pass
        for g in gec:
            try: os.remove(g)
            except OSError: pass
def _tp_ses_uret(i):  # arka planda, toplantı başına tek iş
    with _TP_LOCK:
        if i in _TP["uretim"]: return
        _TP["uretim"].add(i)
    def is_():
        try:
            k = _tp_ses_kaynak(i)
            if k: tam_karistir(k["kl"], _tp_m4a(i))
        finally:
            with _TP_LOCK: _TP["uretim"].discard(i)
    threading.Thread(target=is_, daemon=True, name="toplanti-sesi").start()

def tp_bilet_ver(i):  # POST /toplantilar/ses-bilet {id} (pano, anahtarlı)
    i = _tp_id(i)
    if not i: return {"ok": False, "err": _t("geçersiz toplantı", "invalid meeting")}
    if not _tp_ses_durum(i): return {"ok": False, "err": _t("ses kaydı yok", "no audio")}
    b = secrets.token_urlsafe(24); now = time.time()
    with _TP_LOCK:
        for k in [k for k, v in _TP["bilet"].items() if v[1] < now]: del _TP["bilet"][k]
        while len(_TP["bilet"]) >= TP_BILET_EN_COK: del _TP["bilet"][min(_TP["bilet"], key=lambda k: _TP["bilet"][k][1])]
        _TP["bilet"][b] = (i, now + TP_BILET_SN)
    return {"ok": True, "bilet": b, "sure_sn": TP_BILET_SN, "url": "/toplantilar/ses?id=" + urllib.parse.quote(i) + "&b=" + b}
def tp_bilet_yetkili(yol_tam):  # relay _yetkili: yalnız GET /toplantilar/ses?id=…&b=… — bilet geçerli ve aynı toplantının
    p = urllib.parse.urlsplit(str(yol_tam))
    if p.path != "/toplantilar/ses": return False
    q = urllib.parse.parse_qs(p.query); i = (q.get("id") or [""])[0]; b = (q.get("b") or [""])[0]
    if not i or not b: return False
    with _TP_LOCK: v = _TP["bilet"].get(b)
    return bool(v) and v[1] >= time.time() and secrets.compare_digest(v[0].encode("utf-8"), i.encode("utf-8"))
def tp_ses_sun(h):  # GET /toplantilar/ses?id=…&b=… — audio/mp4, Range → 206 (WKWebView ister), dosya parça parça akar
    i = _tp_id((urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query).get("id") or [""])[0])
    if not i: return h._json({"ok": False, "err": _t("geçersiz toplantı", "invalid meeting")}, 400)
    fp = _tp_m4a(i)
    if not os.path.isfile(fp):
        if i in _TP["uretim"]: return h._json({"ok": False, "hazirlaniyor": True}, 202)
        if _tp_ses_kaynak(i): _tp_ses_uret(i); return h._json({"ok": False, "hazirlaniyor": True}, 202)
        return h._json({"ok": False, "err": _t("ses kaydı yok", "no audio")}, 404)
    boy = os.path.getsize(fp); bas, son, kod = 0, boy - 1, 200
    m = re.fullmatch(r"\s*bytes=(\d*)-(\d*)\s*", str(h.headers.get("Range") or ""))  # tek aralık; çoklu ya da bozuk aralık yok sayılır (tamamı, 200)
    if m and (m.group(1) or m.group(2)):
        if m.group(1): bas = int(m.group(1)); son = min(int(m.group(2)), boy - 1) if m.group(2) else boy - 1
        else: bas = max(0, boy - int(m.group(2))); son = boy - 1 if int(m.group(2)) else -1
        if bas >= boy or bas > son:
            h.send_response(416); h._cors(); h.send_header("Content-Range", f"bytes */{boy}"); h.send_header("Content-Length", "0"); h.end_headers(); return
        kod = 206
    h.send_response(kod); h._cors()
    for k, v in (("Content-Type", "audio/mp4"), ("Accept-Ranges", "bytes"), ("Content-Length", str(son - bas + 1)), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")): h.send_header(k, v)
    if kod == 206: h.send_header("Content-Range", f"bytes {bas}-{son}/{boy}")
    h.end_headers()
    try:
        with open(fp, "rb") as f:
            f.seek(bas); kalan = son - bas + 1
            while kalan > 0:
                b = f.read(min(TP_PARCA, kalan))
                if not b: break
                h.wfile.write(b); kalan -= len(b)
    except (BrokenPipeError, ConnectionResetError): pass  # oynatıcı aralığı yarıda bırakır (ileri sarma)

def _tp_rapor_oku(i):  # canli/toplantilar/<id>/rapor.json; mtime değişmedikçe önbellekten (kilit almaz)
    fp = os.path.join(_tp_klasor(i), "rapor.json")
    try: st = os.stat(fp)
    except OSError: return None
    on = _TP["rapor"].get(i)
    if on and on[0] == (st.st_mtime, st.st_size): return on[1]
    try: r = json.load(open(fp, encoding="utf-8"))
    except (OSError, ValueError): return None
    if not isinstance(r, dict): return None
    if len(_TP["rapor"]) > 400: _TP["rapor"].clear()
    _TP["rapor"][i] = ((st.st_mtime, st.st_size), r); return r
def _tp_liste_ek(x, d):  # liste satırına: ad, bas, sure_sn, platform, ekran sayısı, rapor/ses var mı, proje, iş sayısı (eski alanlar aynen kalır)
    i = x["id"]; r = _tp_rapor_oku(i) or {}
    x.update(ad=r.get("baslik") or x["baslik"], bas=x["at"], sure_sn=r["sure_sn"] if isinstance(r.get("sure_sn"), int) else (x["sure_dk"] * 60 if x["sure_dk"] is not None else None),
             platform=r.get("platform") or _tp_platform(d.get("kaynak")), ekran=_tp_ekran_sayisi(i), rapor=bool(r), ses=bool(_tp_ses_durum(i)),
             proje=(r.get("proje") or {}).get("ad") or None, is_sayisi=len(r.get("isler") or []) if r else None)
    return x
def tp_rapor(i):  # GET /toplantilar/rapor?id= — rapor.json varsa o, yoksa eski görünüm; ses_durum anlık
    i = _tp_id(i)
    if not i: return {"ok": False, "err": _t("geçersiz toplantı", "invalid meeting")}
    r = _tp_rapor_oku(i); sd = _tp_ses_durum(i)
    if r: return dict(r, ok=True, ses=dict(r.get("ses") or {}, var=bool(sd)), ses_durum=sd)
    d = _ar_oku(i + ".md")
    if not d: return {"ok": False, "err": _t("döküm yok", "no transcript")}
    oz = _ar_ozetler().get(i + ".md") or {}; om = None
    if oz.get("kopya"):
        try:
            with open(str(oz["kopya"]), encoding="utf-8", errors="replace") as fh: om = fh.read(300000)
        except OSError: om = None
    k = _tp_ses_kaynak(i)
    v = _tp_mod()["eski_gorunum"](_tp_meta(i, d), d["satirlar"], _tp_ekranlar(i), k and k["json"], om, oz.get("id") if om else None)
    return dict(v, ok=True, ses=dict(v["ses"], var=bool(sd)), ses_durum=sd)
def toplanti_rapor_yaz(p):  # POST /toplanti-rapor {id, taslak[, katilimcilar]} (pano ya da toplanti-claude.py, anahtarlı) → {ok, id, yeni, uyarilar}
    i = _tp_id(p.get("id"))
    if not i: return {"ok": False, "err": _t("geçersiz toplantı", "invalid meeting")}
    if not isinstance(p.get("taslak"), dict): return {"ok": False, "err": _t("taslak yok", "no draft")}
    d = _ar_oku(i + ".md")
    if not d: return {"ok": False, "err": _t("döküm yok", "no transcript")}
    k = _tp_ses_kaynak(i)
    r, hatalar = _tp_mod()["rapor_kur"](p["taslak"], d["satirlar"], _tp_ekranlar(i), k and k["json"], p.get("katilimcilar") if isinstance(p.get("katilimcilar"), list) else None,
                                        _tp_meta(i, d), datetime.datetime.now())
    fp = os.path.join(_tp_klasor(i), "rapor.json")
    with _TP_LOCK:  # aynı toplantı için iki eşzamanlı yazım: ikincisi birincinin sonucunu görür (yeni: false)
        eski = _tp_rapor_oku(i); yeni = eski is None
        if eski:
            if (eski.get("proje") or {}).get("elle"): r["proje"] = eski["proje"]  # kullanıcının seçtiği proje Claude'un tahminiyle ezilmez
            gon = {x.get("metin"): x.get("gonderim") for x in eski.get("isler") or [] if isinstance(x, dict) and isinstance(x.get("gonderim"), dict)}
            for x in r["isler"]:
                g = gon.get(x["metin"])
                if g and g.get("durum") not in (None, "yok", "bekliyor"): x["gonderim"] = g  # gönderilmiş iş yeniden gönderilmez
            r["ilk_kuruldu"] = eski.get("ilk_kuruldu") or eski.get("kuruldu")
        else: r["ilk_kuruldu"] = r.get("kuruldu")
        try:
            os.makedirs(_tp_klasor(i), exist_ok=True)
            dosya_yaz_esz(fp, r, ensure_ascii=False, indent=1)
        except OSError as e:
            print(f"RAPOR: yazılamadı ({e.__class__.__name__})"); return {"ok": False, "err": _t("diske yazılamadı", "could not write")}
    print(f"RAPOR: {'yazıldı' if yeni else 'güncellendi'} · {len(r['bolumler'])} bölüm, {len(r['isler'])} iş" + (f", {len(hatalar)} uyarı" if hatalar else ""))
    return {"ok": True, "id": i, "yeni": yeni, "uyarilar": hatalar[:30]}
