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

def _tp_tam_json(i):  # tam.json (t0, sn, bitis): önce toplantilar/<id>/ (12 Aralık, ses karışımdan sonra kanal dosyası kalmaz), yoksa eski ses arşivi → dict | None
    for kl in (_tp_klasor(i), os.path.join(_sa_kok(), i)):
        try: j = json.load(open(os.path.join(kl, "tam.json"), encoding="utf-8"))
        except (OSError, ValueError): continue
        if isinstance(j, dict) and "bitis" in j: return j  # kayıt sürüyor (tam.json kapanışta "bitis" alır): yarım dosya sayılmaz
    return None
def _tp_ses_kaynak(i):  # karıştırılabilir tam kayıt (tam.json + tam-ben/karsi .wav ya da .m4a; toplantilar/<id>/ ya da eski ses arşivi) → {"kl", "json"} | None
    for kl in (_tp_klasor(i), os.path.join(_sa_kok(), i)):
        try: j = json.load(open(os.path.join(kl, "tam.json"), encoding="utf-8"))
        except (OSError, ValueError): continue
        if not isinstance(j, dict) or "bitis" not in j: continue  # kayıt sürüyor: yarım dosya karıştırılmaz
        if any(os.path.isfile(os.path.join(kl, f"tam-{k}.{u}")) for k in ("ben", "karsi") for u in ("wav", "m4a")): return {"kl": kl, "json": j}
    return None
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

# Ses saklama (12 Aralık): toplantı sesi (toplanti.m4a, kalan tam-*.wav/m4a) toplanti_sesi_gun (60) günden eskiyse ya da toplam toplanti_sesi_gb (15) GB'ı aşıyorsa en eski toplantıdan
# başlayarak silinir. YALNIZ ses gider: döküm, rapor, ekranlar, zarf.json, tam.json kalır. Kayıt sürerken (tam*.json'da "bitis" yok ve ses dosyası son 6 saatte değişmiş) dokunulmaz.
# Eski ses arşivi klasörleri bu temizliğe girmez (kendi kuralı whisper-hat.py ses arşivi bloğunda). Günde bir (açılıştan 2 dk sonra, sonra 24 saatte bir) çalışır; silinen her toplantı günlüğe yazılır.
TP_SES_RX = re.compile(r"^(toplanti\.m4a|tam(-\d+)?-(ben|karsi)\.(wav|m4a))$")
def _tp_ses_dosyalari(kl):  # → [(yol, bayt, mtime)]
    out = []
    try:
        for f in os.listdir(kl):
            y = os.path.join(kl, f)
            if TP_SES_RX.match(f) and os.path.isfile(y) and not os.path.islink(y): st = os.stat(y); out.append((y, st.st_size, st.st_mtime))
    except OSError: pass
    return out
def _tp_kayit_suruyor(kl, dosyalar, simdi):  # tam*.json'da bitis yok ve ses son 6 saatte değişmiş
    try: js = [f for f in os.listdir(kl) if re.match(r"^tam(-\d+)?\.json$", f)]
    except OSError: return False
    acik = False
    for f in js:
        try: j = json.load(open(os.path.join(kl, f), encoding="utf-8"))
        except (OSError, ValueError): j = {}
        if not isinstance(j, dict) or "bitis" not in j: acik = True
    return acik and any(simdi - m < 6 * 3600 for _, _, m in dosyalar)
def ses_saklama_temizle(gun=None, sinir_bayt=None, kok=None, simdi=None):  # → silinen toplantı sayısı (yalnız ses dosyaları)
    try:
        kok = os.path.realpath(kok or TOPLANTILAR_DIR); simdi = simdi or time.time()
        gun = float(gun if gun is not None else AYAR.get("toplanti_sesi_gun") or 60)
        sinir = sinir_bayt if sinir_bayt is not None else float(AYAR.get("toplanti_sesi_gb") or 15) * 1024 ** 3
        if not os.path.isdir(kok): return 0
        ds = []
        for ad in os.listdir(kok):
            kl = os.path.join(kok, ad)
            if os.path.islink(kl) or not os.path.isdir(kl) or os.path.dirname(os.path.realpath(kl)) != kok: continue
            fs = _tp_ses_dosyalari(kl)
            if not fs or _tp_kayit_suruyor(kl, fs, simdi): continue
            try: bitis = float(json.load(open(os.path.join(kl, "tam.json"), encoding="utf-8")).get("bitis"))
            except (OSError, ValueError, TypeError, AttributeError): bitis = max(m for _, _, m in fs)
            ds.append((bitis, ad, kl, fs, sum(b for _, b, _ in fs)))
        ds.sort(key=lambda x: x[0]); n = 0
        def sil(x, neden):
            nonlocal n
            for y, _, _ in x[3]:
                try: os.remove(y)
                except OSError: pass
            n += 1; print(f"TOPLANTI SESİ: silindi ({neden}) — {x[1]}: {len(x[3])} ses dosyası, {x[4] // (1024 * 1024)} MB")
        for x in list(ds):
            if simdi - x[0] > gun * 86400: sil(x, f"{gun:g} günden eski"); ds.remove(x)
        top = sum(x[4] for x in ds)
        while top > sinir and ds: x = ds.pop(0); sil(x, "toplam sınır aşıldı"); top -= x[4]
        return n
    except Exception as e: print(f"TOPLANTI SESİ: saklama temizliği yapılamadı ({e.__class__.__name__})"); return 0
def _tp_saklama_dongu():
    time.sleep(120)
    while True:
        ses_saklama_temizle(); time.sleep(86400)
def tp_saklama_baslat():
    if os.environ.get("SUFLOR_TEST_SAKLAMA_YOK"): return
    threading.Thread(target=_tp_saklama_dongu, daemon=True, name="ses-saklama").start()
tp_saklama_baslat()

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
    if r: return dict(r, ok=True, ses=dict(r.get("ses") or {}, var=bool(sd)), ses_durum=sd, kart=tp_kart(r))  # kart: projeye gönderim ve hızlı eylem durumu (sayfa)
    d = _ar_oku(i + ".md")
    if not d: return {"ok": False, "err": _t("döküm yok", "no transcript")}
    oz = _ar_ozetler().get(i + ".md") or {}; om = None
    if oz.get("kopya"):
        try:
            with open(str(oz["kopya"]), encoding="utf-8", errors="replace") as fh: om = fh.read(300000)
        except OSError: om = None
    k = _tp_tam_json(i)
    v = _tp_mod()["eski_gorunum"](_tp_meta(i, d), d["satirlar"], _tp_ekranlar(i), k, om, oz.get("id") if om else None)
    return dict(v, ok=True, ses=dict(v["ses"], var=bool(sd)), ses_durum=sd)
def _tp_oneri_ekle(i, taslak):  # S362: toplantıda kart açılmadan ayrılan asistan önerileri (talimat.py _oneri_ayir → oneriler.jsonl) taslağa eklenir
    xs = []
    try:
        with open(os.path.join(_tp_klasor(i), "oneriler.jsonl"), encoding="utf-8") as fh:
            for ln in fh:
                try: x = json.loads(ln)
                except ValueError: continue
                if isinstance(x, dict): xs.append(x)
    except OSError: return taslak
    mevcut = []
    with LOCK:
        for x in globals().get("EYLEMLER", []):
            if x.get("file") != i + ".md": continue
            try: a = json.loads(x.get("ayrinti") or "{}")
            except (ValueError, TypeError): a = {}
            a = a if isinstance(a, dict) else {}
            mevcut.append((str(a.get("metin") or x.get("baslik") or ""), str(a.get("duyulan") or "") if x.get("tur") == "oturum" else ""))
    try:
        return _tp_mod()["oneri_ekle"](taslak, xs, mevcut, ben=str(AYAR.get("ad") or ""), isaret=_t("asistan önerisi", "assistant suggestion"),
                                       sahipsiz=_t("Sahipsiz iş", "Unowned task"), ileti=_t("{}na ileti", "message to the {}"))
    except Exception as e: print(f"RAPOR: asistan önerileri eklenemedi ({e.__class__.__name__})"); return taslak
def toplanti_rapor_yaz(p):  # POST /toplanti-rapor {id, taslak[, katilimcilar]} (pano ya da toplanti-claude.py, anahtarlı) → {ok, id, yeni, uyarilar}
    i = _tp_id(p.get("id"))
    if not i: return {"ok": False, "err": _t("geçersiz toplantı", "invalid meeting")}
    if not isinstance(p.get("taslak"), dict): return {"ok": False, "err": _t("taslak yok", "no draft")}
    d = _ar_oku(i + ".md")
    if not d: return {"ok": False, "err": _t("döküm yok", "no transcript")}
    k = _tp_tam_json(i)
    r, hatalar = _tp_mod()["rapor_kur"](_tp_oneri_ekle(i, p["taslak"]), d["satirlar"], _tp_ekranlar(i), k, p.get("katilimcilar") if isinstance(p.get("katilimcilar"), list) else None,
                                        _tp_meta(i, d), datetime.datetime.now())
    fp = os.path.join(_tp_klasor(i), "rapor.json")
    with _TP_LOCK:  # aynı toplantı için iki eşzamanlı yazım: ikincisi birincinin sonucunu görür (yeni: false)
        eski = _tp_rapor_oku(i); yeni = eski is None
        r["proje"] = _tp_proje_sec(r, eski, i)  # kullanıcının seçtiği proje Claude'un önerisiyle ya da tahminle ezilmez
        _tp_madde_sec(r, eski)  # S353: madde başına proje (elle seçim korunur)
        if eski:
            gon = {x.get("metin"): x.get("gonderim") for x in eski.get("isler") or [] if isinstance(x, dict) and isinstance(x.get("gonderim"), dict)}
            for x in r["isler"]:
                g = gon.get(x["metin"])
                if g and g.get("durum") not in (None, "yok", "bekliyor"): x["gonderim"] = g  # gönderilmiş iş yeniden gönderilmez
            r["ilk_kuruldu"] = eski.get("ilk_kuruldu") or eski.get("kuruldu")
            for k in ("disa", "takip_durum", "kart_kapali", "bildirildi"):  # dışa aktarım, takip taslağı, kart ve bildirim durumu korunur
                if eski.get(k) is not None: r[k] = eski[k]
        else: r["ilk_kuruldu"] = r.get("kuruldu")
        bildir = not r.get("bildirildi")
        if bildir: r["bildirildi"] = datetime.datetime.now().isoformat(timespec="seconds")
        try:
            os.makedirs(_tp_klasor(i), exist_ok=True)
            dosya_yaz_esz(fp, r, ensure_ascii=False, indent=1)
        except OSError as e:
            print(f"RAPOR: yazılamadı ({e.__class__.__name__})"); return {"ok": False, "err": _t("diske yazılamadı", "could not write")}
        if (tp_son_id() or "") <= i: _TP["son"] = i
    print(f"RAPOR: {'yazıldı' if yeni else 'güncellendi'} · {len(r['bolumler'])} bölüm, {len(r['isler'])} iş" + (f", {len(hatalar)} uyarı" if hatalar else "")
          + ("" if bildir else " · bildirim ve ses yok (bu toplantı için zaten bildirildi)"))
    if bildir:
        try: _tp_bildir(r)
        except Exception as e: print(f"RAPOR: bildirim gönderilemedi ({e.__class__.__name__})")
        if "kart_bildir" in globals(): kart_bildir()
    pr = r.get("proje") or {}
    return {"ok": True, "id": i, "yeni": yeni, "bildirildi": bildir, "proje": pr.get("ad"), "proje_tahmin": bool(pr.get("ad")) and not pr.get("elle"),
            "projeler": len(tp_projeler()), "maddeler": _tp_madde_ozet(r), "uyarilar": hatalar[:30]}

# --- Toplantı sonu tek tur (plan Aşama 4, 12 Aralık): "Rapor hazır" kartı, proje tahmini, projeye dışa aktarım, hızlı eylemler -------------------------------
# Bildirim ve (ayar ozet_sesli açıksa) sesli okuma toplantı KİMLİĞİNE bağlı: rapor.json'da "bildirildi" yazılıysa aynı toplantının ikinci gönderimi kaydı günceller,
# yeniden bildirmez, yeniden okumaz (iki kez okunan özetin kök çözümü; aktarıcı yeniden başlasa da geçerli).
# Proje: ayar rapor_projeleri [{ad, klasor, anahtar, kisiler}]; tahmin aktarici/rapor.py proje_tahmin (başlık, katılımcı, takvim adı, aynı dizinin önceki seçimi).
# Claude'un taslağındaki proje yalnız ayardaki bir projenin adıysa alınır (klasör hep ayardan). Kullanıcının seçimi (elle) yeniden gönderimde ezilmez.
# Dışa aktarım (POST /toplantilar/gonder): <klasör>/toplantilar/<id>/ altına rapor.md, rapor.html (tek dosya), dokum.md (ayar rapor_dokum, varsayılan açık), ekranlar/.
# SES GİTMEZ. Gizli toplantı (dökümde gizli bölüm) ve gizli kip açıkken dışa aktarım ve hızlı eylem yok. Yalnız kendi alt klasörüne yazar: hedef bağlantı (symlink)
# olamaz; var olan klasörde .suflor-rapor.json işareti (aynı toplantı) yoksa ve klasör boş değilse üzerine yazmaz; önceki gönderimin listesinde olup artık
# gönderilmeyen dosyayı (dokum.md) siler, başka dosyaya dokunmaz. Yeniden gönderim zararsız (aynı dosyalar yenilenir).
# S353 (16 Aralık): madde başına proje. Ana projeden farklı etiketli maddeler kendi projesinin toplantilar/<id>/ klasörüne gider: yalnız rapor.md + rapor.html
# (başlık, tarih, katılımcılar, o projenin maddeleri, "ana rapor" satırı). Aynı güvenlik denetimleri; işaret dosyasında kapsam: madde.
TP_SON_SAAT = 24        # "Rapor hazır" kartı bu kadar saat görünür (kapatılmazsa)
TP_HTML_RESIM_MB = 8    # tek sayfa HTML'e gömülen ekranın en büyük boyu
TP_ISARET = ".suflor-rapor.json"

def tp_projeler():  # ayardaki projeler (yalnız adı ve klasörü olanlar)
    out = []
    for p in AYAR.get("rapor_projeleri") or []:
        if isinstance(p, dict) and str(p.get("ad") or "").strip() and str(p.get("klasor") or "").strip(): out.append(p)
    return out
def _tp_proje_bul(ad):
    return next((p for p in tp_projeler() if str(p.get("ad")).strip() == str(ad or "").strip()), None)
def _tp_gizli(i):  # dökümde gizli bölüm ya da gizli kip açık → dışarıya (proje klasörü, taslak) hiçbir şey gitmez
    if "gizli_acik" in globals() and gizli_acik(): return True
    y = _yapi_mod() if "_yapi_mod" in globals() else None
    if y and hasattr(y, "gizli_mi"):
        try: return bool(y.gizli_mi(BASE, i))
        except Exception: return True
    try:
        with open(os.path.join(BASE, i + ".md"), encoding="utf-8", errors="replace") as fh: return any("GİZLİ" in ln for ln in fh)
    except OSError: return False
def _tp_gecmis(haric=None, en_cok=200):  # önceki raporlarda kullanıcının seçtiği ya da gönderdiği proje → [{baslik, proje}]
    try: ls = sorted((d for d in os.listdir(TOPLANTILAR_DIR) if d != haric and _tp_id(d)), reverse=True)[:en_cok]
    except OSError: return []
    out = []
    for d in ls:
        r = _tp_rapor_oku(d) or {}; pr = r.get("proje") or {}
        if pr.get("ad") and (pr.get("elle") or (r.get("disa") or {}).get("durum") == "gonderildi"): out.append({"baslik": r.get("baslik"), "proje": pr["ad"]})
    return out
def _tp_takvim_adi(i):  # bu toplantının takvimdeki adı (Başlat'ta seçilen olay ya da aynı saatte başlayan olay); yoksa None
    try:
        b = _tp_bas(i); g = b[:10]; s = b[11:16]
        for x in list(globals().get("TAKVIM_TAM", {}).values()):
            if str(x.get("baslangic") or "")[:10] == g and str(x.get("baslangic") or "")[11:16] == s: return str(x.get("baslik") or "")[:160] or None
    except Exception: pass
    return None
def _tp_proje_sec(r, eski, i):  # rapor.json'a yazılacak proje: elle seçim korunur → Claude'un önerisi (ayarda varsa) → tahmin → None
    if eski and (eski.get("proje") or {}).get("elle"): return eski["proje"]
    t = r.get("proje") or {}; p = _tp_proje_bul(t.get("ad")) if t else None
    if p: return {"ad": str(p["ad"]).strip(), "klasor": str(p["klasor"]), "neden": t.get("neden") or _t("toplantıyı yazan asistanın önerisi", "suggested by the assistant"), "guven": t.get("guven"), "elle": False}
    try: return _tp_mod()["proje_tahmin"](r, tp_projeler(), _tp_gecmis(i), _tp_takvim_adi(i))
    except Exception as e: print(f"RAPOR: proje tahmini yapılamadı ({e.__class__.__name__})"); return None
def _tp_madde_sec(r, eski):  # S353: madde projeleri — elle seçim (aynı metin) korunur → Claude'un etiketi (ayarda varsa) → madde tahmini → alan yok (ana projede)
    ana = str((r.get("proje") or {}).get("ad") or "").strip() or None; ps = tp_projeler(); adlar = {str(p["ad"]).strip() for p in ps}
    M = _tp_mod(); n = 0
    for g in M["MADDE_GRUP"]:
        elle = {x.get("metin"): (True if x.get("proje_dis") is True else x.get("proje")) for x in (eski or {}).get(g) or [] if isinstance(x, dict) and x.get("proje_kaynak") == "elle"}
        for x in r.get(g) or []:
            if not isinstance(x, dict): continue
            pj = str(x.pop("proje", None) or "").strip(); x.pop("proje_kaynak", None); x.pop("proje_dis", None)
            if elle.get(x.get("metin")) is True: x["proje_dis"] = True; x["proje_kaynak"] = "elle"; continue  # projelerim dışı: yalnız kullanıcı seçer, korunur
            if x.get("metin") in elle and elle[x["metin"]] in adlar: x["proje"] = elle[x["metin"]]; x["proje_kaynak"] = "elle"; continue
            if pj in adlar: kay = "model"
            else:
                try: pj = M["madde_proje_tahmin"](x, ps, ana) or ""
                except Exception: pj = ""
                kay = "tahmin"
            if pj and pj != ana: x["proje"] = pj; x["proje_kaynak"] = kay; n += 1
    if n: print(f"RAPOR: {n} madde ana projeden farklı projede")  # günlüğe proje adı yazılmaz
def _tp_madde_ozet(r):  # kart göstergesi: yalnız ana projeden farklı etiketli ya da projelerim dışı madde varsa → {ana, dagilim: [{ad, n, dis?}], diger: n, dis: n}
    M = _tp_mod(); ana = (r.get("proje") or {}).get("ad"); dg = M["madde_dagilim"](r)
    diger = sum(d["n"] for d in dg if d["ad"] and d["ad"] != ana); dis = sum(d["n"] for d in dg if d.get("dis"))
    return {"ana": ana, "dagilim": dg, "diger": diger, "dis": dis} if diger or dis else None
def _tp_bildir(r):  # yalnız ilk gönderimde (çağıran denetler)
    if "bildirim" not in globals(): return
    pr = (r.get("proje") or {}).get("ad")
    if "_BILDIRIM_YEREL" in globals(): _BILDIRIM_YEREL.asistan = True
    try: bildirim("Suflor.me", _t("Toplantı raporu hazır", "Meeting report ready"), (r.get("baslik") or r.get("id") or "") + (f" · {pr}" if pr else ""))
    finally:
        if "_BILDIRIM_YEREL" in globals(): _BILDIRIM_YEREL.asistan = False
    if AYAR.get("ozet_sesli") is True and "seslendir" in globals() and ("_ses_serbest" not in globals() or _ses_serbest()):  # v0.256.1: varsayılan kapalı
        cu = " ".join(str((r.get("ozet") or {}).get("cumle") or "").split())[:400]
        if seslendir(_t("Rapor hazır. ", "The report is ready. ") + cu, kuyruk=True, ozet=True): print("SES: rapor özeti okunuyor")
    else: print("SES: rapor hazır — sesli okuma kapalı (ayar ozet_sesli)")
def _tp_kaydet(i, r):  # kilit içinde çağrılır
    os.makedirs(_tp_klasor(i), exist_ok=True); dosya_yaz_esz(os.path.join(_tp_klasor(i), "rapor.json"), r, ensure_ascii=False, indent=1)
def tp_son_id():  # en yeni rapor (kart için); ilk çağrıda klasörden, sonra yazımlarda güncellenir
    if "son" not in _TP:
        try: _TP["son"] = next((d for d in sorted(os.listdir(TOPLANTILAR_DIR), reverse=True) if _tp_id(d) and os.path.isfile(os.path.join(TOPLANTILAR_DIR, d, "rapor.json"))), None)
        except OSError: _TP["son"] = None
    return _TP["son"]
def _tp_kart_hizli(r):
    out = []
    for k, x in enumerate(r.get("isler") or []):
        if not isinstance(x, dict) or x.get("tur") != "hizli" or not isinstance(x.get("eylem"), dict): continue
        e = x["eylem"]; g = x.get("gonderim") or {}
        out.append({"i": k, "metin": x.get("metin"), "tip": e.get("tip"), "kime": ", ".join(e.get("kime") or [])[:160], "durum": g.get("durum") if g.get("durum") not in (None, "yok") else None})
    return out
def tp_kart(r, gizli=None):  # rapor → kartın verisi (pano, mini pano, Toplantılar sayfası); klasör yolu yalnız kısaltılmış görünür
    pr = r.get("proje") or {}; ds = r.get("disa") or {}; tk = r.get("takip_durum") or {}
    return {"id": r.get("id"), "baslik": r.get("baslik"), "cumle": (r.get("ozet") or {}).get("cumle") or "", "kuruldu": r.get("ilk_kuruldu") or r.get("kuruldu"),
            "proje": {"ad": pr.get("ad"), "neden": pr.get("neden"), "guven": pr.get("guven"), "elle": bool(pr.get("elle"))} if pr.get("ad") else None,
            "projeler": [str(p["ad"]).strip() for p in tp_projeler()][:30], "disa": {"durum": ds.get("durum"), "proje": ds.get("proje"), "t": ds.get("t"), "yol": ds.get("yol_kisa"),
                                                                               **({"ikincil": [{"proje": x.get("proje"), "madde": x.get("madde"), "yol": x.get("yol_kisa")} for x in ds["ikincil"]]} if ds.get("ikincil") else {})} if ds else None,
            "maddeler": _tp_madde_ozet(r),
            "hizli": _tp_kart_hizli(r), "takip": {"durum": tk.get("durum")}, "gizli": bool(_tp_gizli(r.get("id")) if gizli is None else gizli), "is": len(r.get("isler") or []),
            "cikti": {"karar": len(r.get("kararlar") or []), "is": len(r.get("isler") or []), "acik": len(r.get("acik_kalanlar") or [])}}  # Kapandı sayım satırı
def tp_son_view():  # /status rapor_son — son TP_SON_SAAT saatteki rapor; kapatılmışsa ya da yoksa None
    i = tp_son_id()
    if not i: return None
    r = _tp_rapor_oku(i)
    if not r or r.get("kart_kapali"): return None
    t = _tp_mod()["_iso"](r.get("ilk_kuruldu") or r.get("kuruldu"))
    if not t or (datetime.datetime.now() - t).total_seconds() > TP_SON_SAAT * 3600: return None
    return tp_kart(r)

def _tp_disa_kok(klasor):  # ayardaki proje klasörü → gerçek yol | hata metni
    y = os.path.expanduser(str(klasor or "").strip())
    if not y or not os.path.isabs(y): return None, _t("proje klasörü tam yol olmalı", "the project folder must be a full path")
    k = os.path.realpath(y)
    if not os.path.isdir(k): return None, _t("proje klasörü yok", "the project folder doesn't exist")
    if k in ("/", os.path.realpath(os.path.expanduser("~"))) or k == os.path.realpath(BASE) or k.startswith(os.path.realpath(BASE) + os.sep): return None, _t("bu klasöre yazılmaz", "can't write to that folder")
    return k, None
def _tp_yaz_dosya(hedef, veri):  # aynı klasörde geçici dosya + os.replace (hedef bir bağlantıysa bağlantının kendisi değişir, izlenmez)
    tm = os.path.join(os.path.dirname(hedef), f".{os.path.basename(hedef)}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tm, "wb") as f: f.write(veri if isinstance(veri, bytes) else str(veri).encode("utf-8"))
        os.replace(tm, hedef)
    except BaseException:
        try: os.remove(tm)
        except OSError: pass
        raise
def _tp_resimler(i, r):  # tek sayfa HTML için ekranlar → data: adresi (küçüğü varsa o; yoksa aslı; çok büyük olan atlanır)
    import base64
    out = {}
    for e in r.get("ekranlar") or []:
        fp = os.path.join(BASE, str(e.get("dosya") or ""))
        if not str(e.get("dosya") or "").startswith(f"kanit/{i}/") or not os.path.isfile(fp): continue
        b = tp_kucuk(fp) if "tp_kucuk" in globals() else None; tur = "jpeg" if b else "png"
        if not b:
            if os.path.getsize(fp) > TP_HTML_RESIM_MB * 1024 * 1024: continue
            b = open(fp, "rb").read()
        out[e["n"]] = f"data:image/{tur};base64," + base64.b64encode(b).decode("ascii")
    return out
def _tp_hedef(kok, i):  # <proje>/toplantilar/<id>/ hazırla → (hedef, önceki işaret, None) | (None, None, hata); bağlantı, yabancı dosya ve yol kaçışı reddedilir
    tk = os.path.join(kok, "toplantilar")
    if os.path.islink(tk) or (os.path.lexists(tk) and not os.path.isdir(tk)): return None, None, _t("proje klasöründeki toplantilar/ bir bağlantı ya da dosya", "toplantilar/ in the project folder is a link or a file")
    os.makedirs(tk, exist_ok=True); hedef = os.path.join(tk, i)
    if os.path.lexists(hedef):
        if os.path.islink(hedef) or not os.path.isdir(hedef): return None, None, _t("hedef bir bağlantı ya da dosya; üzerine yazılmadı", "the target is a link or a file; not overwritten")
        try: isr = json.load(open(os.path.join(hedef, TP_ISARET), encoding="utf-8"))
        except (OSError, ValueError): isr = None
        if not (isinstance(isr, dict) and isr.get("id") == i) and os.listdir(hedef): return None, None, _t("hedef klasörde başka dosyalar var; üzerine yazılmadı", "the target folder has other files; not overwritten")
    else: os.mkdir(hedef, 0o755); isr = None
    if os.path.realpath(hedef) != os.path.join(os.path.realpath(tk), i): return None, None, _t("hedef yol uymuyor", "target path mismatch")
    return hedef, isr, None
def _tp_paket_yaz(hedef, i, yaz, ek, isr, ekbilgi=None):  # dosyaları yazar, önceki gönderimde olup artık gitmeyen kendi dosyasını siler, işareti yeniler → dosya listesi
    if ek:
        ed = os.path.join(hedef, "ekranlar")
        if os.path.islink(ed) or (os.path.lexists(ed) and not os.path.isdir(ed)): raise ValueError(_t("ekranlar/ bir bağlantı", "ekranlar/ is a link"))
        os.makedirs(ed, exist_ok=True)
        for e in ek: _tp_yaz_dosya(os.path.join(ed, os.path.basename(e["dosya"])), open(os.path.join(BASE, e["dosya"]), "rb").read())
    for ad_, v in yaz.items(): _tp_yaz_dosya(os.path.join(hedef, ad_), v)
    liste = sorted(yaz) + [f"ekranlar/{os.path.basename(e['dosya'])}" for e in ek]
    for eski in (isr or {}).get("dosyalar") or []:  # önceki gönderimde olup artık gitmeyen kendi dosyası (ör. döküm kapatıldı ya da klasör artık yalnız madde alıyor)
        if isinstance(eski, str) and eski not in liste and re.fullmatch(r"(rapor\.md|rapor\.html|dokum\.md|ekranlar/[\w.-]+\.png)", eski):
            try: os.remove(os.path.join(hedef, eski))
            except OSError: pass
    _tp_yaz_dosya(os.path.join(hedef, TP_ISARET), json.dumps(dict({"id": i, "surum": 1, "t": datetime.datetime.now().isoformat(timespec="seconds"), "dosyalar": liste}, **(ekbilgi or {})), ensure_ascii=False))
    return liste
def _tp_kisa(y):
    ev = os.path.realpath(os.path.expanduser("~")); return ("~" + y[len(ev):]) if y.startswith(ev + os.sep) else y
def tp_gonder(p):  # POST /toplantilar/gonder {id, proje?} (pano kökeni + anahtar) → {ok, proje, yol, dosyalar, ikincil: [{proje, yol, madde, dosyalar}], ikincil_hata: [{proje, err}]}
    i = _tp_id(p.get("id"))
    if not i: return {"ok": False, "err": _t("geçersiz toplantı", "invalid meeting")}
    if _tp_gizli(i): return {"ok": False, "err": _t("gizli toplantı projeye gönderilmez", "a private meeting isn't sent to a project"), "gizli": True}
    with _TP_LOCK: r = _tp_rapor_oku(i)
    if not r: return {"ok": False, "err": _t("bu toplantının raporu yok", "this meeting has no report")}
    ad = str(p.get("proje") or (r.get("proje") or {}).get("ad") or "").strip()
    pr = _tp_proje_bul(ad)
    if not pr: return {"ok": False, "err": _t("proje seçilmedi ya da ayarlarda yok", "no project chosen, or it isn't in Settings"), "proje_yok": True}
    kok, h = _tp_disa_kok(pr["klasor"])
    if h: return {"ok": False, "err": h}
    d = _ar_oku(i + ".md") or {"satirlar": [], "baslik": None}
    M = _tp_mod()
    try:
        hedef, isr, h = _tp_hedef(kok, i)
        if h: return {"ok": False, "err": h}
        rr = dict(r, proje={"ad": str(pr["ad"]).strip(), "klasor": str(pr["klasor"]), "neden": (r.get("proje") or {}).get("neden"), "guven": (r.get("proje") or {}).get("guven"),
                           "elle": bool(p.get("proje")) or bool((r.get("proje") or {}).get("elle"))})
        ra = M["ana_rapor_suz"](rr)  # projelerim dışı maddeler ana projenin rapor.md/html'ine girmez (dokum.md kısıtlanmaz: döküm tamamıyla gider)
        yaz = {"rapor.md": M["rapor_md"](ra), "rapor.html": M["rapor_html"](ra, _tp_resimler(i, ra))}
        if AYAR.get("rapor_dokum", True) is not False: yaz["dokum.md"] = M["dokum_md"](rr.get("baslik"), d["satirlar"])
        ek = [e for e in rr.get("ekranlar") or [] if str(e.get("dosya") or "").startswith(f"kanit/{i}/") and os.path.isfile(os.path.join(BASE, e["dosya"]))]
        try: liste = _tp_paket_yaz(hedef, i, yaz, ek, isr)
        except ValueError as e: return {"ok": False, "err": str(e)}
    except OSError as e:
        print(f"RAPOR: projeye yazılamadı ({e.__class__.__name__})"); return {"ok": False, "err": _t("proje klasörüne yazılamadı", "couldn't write to the project folder")}
    kisa = _tp_kisa(hedef); ana = rr["proje"]["ad"]
    # S353: ana projeden farklı etiketli maddeler kendi projesine — yalnız rapor.md + rapor.html (kısa bağlam ve o projenin maddeleri); döküm ve ekran gitmez.
    # Güvenlik denetimleri ana projeyle aynı (_tp_disa_kok, _tp_hedef); biri yazılamazsa ana gönderim geçerli kalır, hata ayrıca döner.
    ikincil, ikincil_hata = [], []
    for ad2 in M["ikincil_projeler"](rr):
        p2 = _tp_proje_bul(ad2)
        if not p2: ikincil_hata.append({"proje": ad2, "err": _t("proje ayarlarda yok", "project isn't in Settings")}); continue
        kok2, h = _tp_disa_kok(p2["klasor"])
        if not h and kok2 == kok: h = _t("ana projeyle aynı klasör", "same folder as the main project")
        if h: ikincil_hata.append({"proje": ad2, "err": h}); continue
        r2 = M["ikincil_rapor"](rr, ad2, ana); n2 = len(r2["kararlar"]) + len(r2["isler"]) + len(r2["acik_kalanlar"])
        try:
            hed2, isr2, h = _tp_hedef(kok2, i)
            if h: ikincil_hata.append({"proje": ad2, "err": h}); continue
            l2 = _tp_paket_yaz(hed2, i, {"rapor.md": M["rapor_md"](r2), "rapor.html": M["rapor_html"](r2, {})}, [], isr2, {"kapsam": "madde"})
        except (OSError, ValueError) as e:
            print(f"RAPOR: ikinci projeye yazılamadı ({e.__class__.__name__})"); ikincil_hata.append({"proje": ad2, "err": _t("proje klasörüne yazılamadı", "couldn't write to the project folder")}); continue
        ikincil.append({"proje": ad2, "yol": _tp_kisa(hed2), "madde": n2, "dosyalar": l2})
    with _TP_LOCK:
        r = _tp_rapor_oku(i) or rr
        r["proje"] = rr["proje"]; r["disa"] = {"durum": "gonderildi", "proje": ana, "t": datetime.datetime.now().isoformat(timespec="seconds"), "yol_kisa": kisa, "dosya": len(liste),
                                               **({"ikincil": [{"proje": x["proje"], "yol_kisa": x["yol"], "madde": x["madde"]} for x in ikincil]} if ikincil else {})}
        try: _tp_kaydet(i, r)
        except OSError: pass
    print(f"RAPOR: projeye gönderildi · {len(liste)} dosya" + (f" · {len(ikincil)} projeye yalnız maddeler" if ikincil else "") + (f" · {len(ikincil_hata)} projeye yazılamadı" if ikincil_hata else ""))  # günlüğe proje adı ve yol yazılmaz
    dis = sum(1 for g in M["MADDE_GRUP"] for x in rr.get(g) or [] if M["madde_dis"](x))
    return {"ok": True, "id": i, "proje": ana, "yol": kisa, "dosyalar": liste, "ikincil": ikincil, **({"ikincil_hata": ikincil_hata} if ikincil_hata else {}),
            **({"dis": dis, "dis_dokum": "dokum.md" in liste} if dis else {})}  # dis_dokum: döküm tam gittiği için dış maddenin konuşması dökümde durur

def _tp_adresler(kime, r):  # ad ya da adres → (adresler, adresi bulunamayan adlar); katılımcı listesi, sonra kimlik modülü (yerel)
    adr, yok = [], []
    kat = {str(k.get(a) or "").strip().lower(): k.get("eposta") for k in r.get("katilimcilar") or [] if isinstance(k, dict) for a in ("ad", "tam") if k.get("eposta")}
    for x in kime or []:
        x = str(x).strip()
        if "@" in x and _tp_mod()["ADRES_RX"].match(x): a = x
        else:
            a = kat.get(x.lower()) or next((v for k, v in kat.items() if k.split()[:1] == x.lower().split()[:1]), None)
            if not a and "kimlik_coz" in globals():
                try: a = (kimlik_coz(x, kisiler=False, yaz=False) or {}).get("eposta")
                except Exception: a = None
        if a and a.lower() not in [y.lower() for y in adr]: adr.append(a)
        elif not a: yok.append(x)
    return adr, yok
def _tp_belge_yol(i, b):  # hızlı eylemin belgesi: bu toplantının ekranı (n) ya da toplantıya eklenen dosya (bağlam kaynağı, adıyla) → yol | None
    if not isinstance(b, dict): return None
    if b.get("ekran"):
        e = next((e for e in _tp_ekranlar(i) if e["n"] == b["ekran"]), None)
        return os.path.join(BASE, e["dosya"]) if e else None
    ad = str(b.get("ad") or "")
    ks = []
    try: ks += list((json.load(open(os.path.join(BASE, "baglam.json"), encoding="utf-8")) or {}).get("kaynaklar") or [])
    except (OSError, ValueError): pass
    try:
        with open(os.path.join(BASE, "baglam-arsiv.jsonl"), encoding="utf-8") as fh:
            for ln in fh:
                try: ks.append(json.loads(ln))
                except ValueError: pass
    except OSError: pass
    for k in reversed(ks):
        if isinstance(k, dict) and k.get("tur") == "dosya" and os.path.basename(str(k.get("file") or "")) == i + ".md" and (k.get("ad") == ad or os.path.basename(str(k.get("deger") or "")) == ad):
            y = os.path.expanduser(str(k.get("deger") or ""))
            if os.path.isfile(y): return y
    return None
def _tp_ac_url(u):  # takvim öneri sayfası (tarayıcıda; kendiliğinden davet gitmez)
    if os.environ.get("SUFLOR_TEST_BASLAT"):
        if "TASLAK_ACICI" in globals(): TASLAK_ACICI.append({"tur": "takvim", "url": u})
        print("TAKVİM (deneme): öneri sayfası"); return True, _t("takvim sayfası açıldı (deneme)", "calendar page opened (test)")
    try: subprocess.Popen(["/usr/bin/open", u], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e: return False, e.__class__.__name__
    return True, _t("takvim sayfası açıldı; Kaydet'e sen basarsın", "calendar page opened; you press Save")
def _tp_eylem(i, r, k):  # hızlı eylem → (ok, mesaj, gonderim)
    x = (r.get("isler") or [None] * (k + 1))[k] if 0 <= k < len(r.get("isler") or []) else None
    if not isinstance(x, dict) or x.get("tur") != "hizli" or not isinstance(x.get("eylem"), dict): return False, _t("bu iş hızlı eylem değil", "this item isn't a quick action"), None
    e = x["eylem"]; adr, yok = _tp_adresler(e.get("kime"), r); tip = e.get("tip")
    if tip in ("eposta", "belge"):
        ekler = []
        if tip == "belge":
            y = _tp_belge_yol(i, e.get("belge"))
            if not y: return False, _t("belge bulunamadı (toplantıya eklenen dosya ya da ekran olmalı)", "document not found"), None
            ekler = [y]
        h, hata = _taslak_dogrula({"konu": e.get("konu") or x.get("metin")[:160], "govde": e.get("metin") or x.get("metin"), "kime": ", ".join(adr)})
        if hata: return False, hata, None
        if ekler: h["ekler"] = ekler
        ok, m = taslak_ac(h); hedef = "eposta"
    elif tip == "toplanti":
        en = str(AYAR.get("dil") or "") == "en"; pl = (r.get("platform") if r.get("platform") in _at_platformlar() else None) or _at_platformlar()[0]
        yarin = (datetime.datetime.now().astimezone() + datetime.timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
        while yarin.weekday() >= 5: yarin += datetime.timedelta(days=1)
        tt = toplanti_hazirla({"metin": e.get("konu") or x.get("metin"), "baslik": r.get("baslik"), "tarih": str(r.get("bas") or "")[:10]}, pl, [{"eposta": a} for a in adr], simdi=yarin, en=en,
                              zoom_baglanti=_at_zoom(), acil=False)
        if tt.get("kopyala"):
            try: subprocess.run(["/usr/bin/pbcopy"], input=tt["kopyala"].encode("utf-8"), timeout=5, check=False)
            except (OSError, subprocess.SubprocessError): pass
        ok, m = _tp_ac_url(tt["url"]); hedef = "takvim"
    else: return False, _t("bilinmeyen eylem", "unknown action"), None
    g = {"hedef": hedef, "durum": "acildi" if ok else "hata", "id": None, "t": datetime.datetime.now().isoformat(timespec="seconds"), **({"adressiz": len(yok)} if yok else {})}
    return ok, m + (_t(f" · {len(yok)} kişinin adresi bulunamadı, taslağa sen ekle", f" · {len(yok)} address(es) not found, add them yourself") if yok else ""), g
def tp_islem(p):  # POST /toplantilar/islem {id, islem: proje|madde|eylem|takip|kapat|ac, …} (pano kökeni + anahtar)
    i = _tp_id(p.get("id")); isl = p.get("islem")
    if not i: return {"ok": False, "err": _t("geçersiz toplantı", "invalid meeting")}
    if isl == "ac":  # mini panodan "Raporu aç": pano penceresi o toplantıyı açar (/status rapor_ac)
        STATE["rapor_ac"] = {"id": i, "t": time.time()}
        if time.time() - STATE.get("_menu_yokluyor", 0) <= 60: STATE["pano_ac"] = {"id": "p" + str(int(time.time() * 1000)), "t": time.time()}; kart_bildir(); return {"ok": True, "pencere": True}
        return {"ok": True, "pencere": False}
    with _TP_LOCK: r = _tp_rapor_oku(i)
    if not r: return {"ok": False, "err": _t("bu toplantının raporu yok", "this meeting has no report")}
    if isl == "kapat":
        with _TP_LOCK: r = dict(_tp_rapor_oku(i) or r, kart_kapali=True); _tp_kaydet(i, r)
        return {"ok": True}
    if isl == "proje":
        ad = str(p.get("proje") or "").strip(); pr = _tp_proje_bul(ad) if ad else None
        if ad and not pr: return {"ok": False, "err": _t("proje ayarlarda yok", "project isn't in Settings")}
        with _TP_LOCK:
            r = dict(_tp_rapor_oku(i) or r); r["proje"] = {"ad": ad, "klasor": str(pr["klasor"]), "neden": _t("senin seçimin", "your choice"), "guven": None, "elle": True} if pr else None
            _tp_kaydet(i, r)
        return {"ok": True, "kart": tp_kart(r)}
    if isl == "madde":  # S353: {grup: kararlar|isler|acik_kalanlar, i, proje (boş: ana projeye döner), dis? (true: projelerim dışı), metin?} → kalıcı (proje_kaynak: elle)
        g = p.get("grup"); ad = str(p.get("proje") or "").strip(); pr = _tp_proje_bul(ad) if ad else None
        if g not in _tp_mod()["MADDE_GRUP"]: return {"ok": False, "err": _t("geçersiz madde grubu", "invalid item group")}
        if ad and not pr: return {"ok": False, "err": _t("proje ayarlarda yok", "project isn't in Settings")}
        try: k = int(p.get("i"))
        except (TypeError, ValueError): return {"ok": False, "err": _t("madde numarası yok", "no item number")}
        with _TP_LOCK:
            r = dict(_tp_rapor_oku(i) or r); ls = [dict(x) if isinstance(x, dict) else x for x in r.get(g) or []]
            if not (0 <= k < len(ls)) or not isinstance(ls[k], dict) or (p.get("metin") is not None and ls[k].get("metin") != p.get("metin")):
                return {"ok": False, "err": _t("madde bulunamadı (rapor değişmiş olabilir)", "item not found (the report may have changed)")}
            x = ls[k]; x.pop("proje", None); x.pop("proje_kaynak", None); x.pop("proje_dis", None)
            if p.get("dis") is True: x["proje_dis"] = True; x["proje_kaynak"] = "elle"
            elif pr: x["proje"] = str(pr["ad"]).strip(); x["proje_kaynak"] = "elle"
            r[g] = ls; _tp_kaydet(i, r)
        return {"ok": True, "kart": tp_kart(r), "grup": g, "i": k, "proje": _tp_mod()["madde_projesi"](x, (r.get("proje") or {}).get("ad")), "dis": x.get("proje_dis") is True}
    if _tp_gizli(i): return {"ok": False, "err": _t("gizli toplantıda taslak açılmaz", "no drafts for a private meeting"), "gizli": True}
    if isl == "takip":
        en = str(AYAR.get("dil") or "") == "en"; tk = _tp_mod()["takip_taslak"](r, AYAR.get("ad"), en); adr, yok = _tp_adresler(tk.get("kime"), r)
        h, hata = _taslak_dogrula({"konu": tk.get("konu") or "", "govde": tk.get("metin") or "", "kime": ", ".join(adr)})
        if hata: return {"ok": False, "err": hata}
        ok, m = taslak_ac(h)
        with _TP_LOCK: r = dict(_tp_rapor_oku(i) or r, takip_durum={"durum": "acildi" if ok else "hata", "t": datetime.datetime.now().isoformat(timespec="seconds")}); _tp_kaydet(i, r)
        print(f"RAPOR: takip e-postası taslağı {'açıldı' if ok else 'açılamadı'}")
        return {"ok": ok, "mesaj": m + (_t(f" · {len(yok)} kişinin adresi bulunamadı", f" · {len(yok)} address(es) not found") if yok else ""), **({} if ok else {"err": m})}
    if isl == "eylem":
        try: k = int(p.get("i"))
        except (TypeError, ValueError): return {"ok": False, "err": _t("iş numarası yok", "no item number")}
        ok, m, g = _tp_eylem(i, r, k)
        if g:
            with _TP_LOCK:
                r = _tp_rapor_oku(i) or r
                if 0 <= k < len(r.get("isler") or []): r["isler"][k]["gonderim"] = g; _tp_kaydet(i, r)
        print(f"RAPOR: hızlı eylem {'açıldı' if ok else 'açılamadı'}")
        return {"ok": ok, "mesaj": m, "gonderim": g, **({} if ok else {"err": m})}
    return {"ok": False, "err": _t("bilinmeyen işlem", "unknown action")}
