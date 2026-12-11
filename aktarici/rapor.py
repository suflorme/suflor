# Suflor.me toplantı raporu (rapor.json şema v1; plan Aşama 2). Saf işlevler: dosya, ağ, saat okuma yok (simdi dışarıdan gelir) — kolay test.
# Bölüm DEĞİLDİR: relay.py'nin ad alanına yüklenmez; aktarici/toplantilar.py kendi ad alanında çalıştırır (profil.py gibi), testler doğrudan yükler. Python 3.9 uyumlu.
# Akış: Claude taslak yazar → taslak_dogrula (bilinen alanlar, tür ve uzunluk; bozuk öğe atılır, hata listesi döner) → rapor_kur aktarıcının
# hesapladığı alanları ekler: başlangıç/bitiş/süre, bölüm bitişi/dakikası/ekranları, işin bölümü ve dökümde doğrulanmış saati, ekranın bölümü,
# konuşma payı (satır sürelerinden), ses alanı (tam.json). Döküm saati yerel "SS:DD[:ss]"; toplantı başından saniye (sn) gece yarısını geçse de artar.
import datetime, re

SURUM = 1
SAAT_RX = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")
TARIH_RX = re.compile(r"^\d{4}-\d{2}-\d{2}$")
GUN = 86400
ONCE_PAY = 3600       # toplantı adındaki saatten en çok 1 sa önceki satır "önce" sayılır (gerisi gece yarısı geçişi)
SATIR_EN_UZUN = 45    # konuşma payında bir satırın en uzun süresi (sn): uzun sessizlik konuşmaya yazılmasın
SAAT_TOL = 120        # işin saati dökümde ±2 dk içinde bir satıra denk gelmeli
BOLUM_TOL = 30        # bölüm başından en çok 30 sn önceki an o bölüme sayılır (saat yuvarlaması)
ALANLAR = {"baslik", "katilimcilar", "ozet", "bolumler", "isler", "sorular", "ekranlar", "proje", "duzeltmeler", "dokum_notu"}

def _m(v, n):  # tek satır, kırpılmış metin; metin değilse ""
    return " ".join(v.split())[:n] if isinstance(v, str) else ""
def _uzun(v, n):  # satır sonları korunur (bölüm metni, döküm notu)
    return v.strip()[:n] if isinstance(v, str) else ""
def saat_sn(s):  # "SS:DD[:ss]" → günün saniyesi; geçersiz → None
    m = SAAT_RX.match(str(s or "").strip())
    if not m: return None
    h, d, n = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    return h * 3600 + d * 60 + n if h < 24 and d < 60 and n < 60 else None
def _saat_metin(sn):  # günün saniyesi (gece yarısını geçmiş olabilir) → "SS:DD:ss"
    sn = int(sn) % GUN; return f"{sn // 3600:02d}:{sn % 3600 // 60:02d}:{sn % 60:02d}"
def _iso(v):  # "YYYY-AA-GGTSS:DD[:ss]" → datetime; geçersiz → None
    try: return datetime.datetime.fromisoformat(str(v or "")[:19])
    except ValueError: return None

# --- Taslak doğrulama ------------------------------------------------------------------------------------------------------------------------------
def _saat_temiz(v, yer, hatalar, zorunlu=False):
    if v in (None, ""):
        if zorunlu: hatalar.append(f"{yer}: saat yok")
        return None
    if saat_sn(v) is None: hatalar.append(f"{yer}: saat geçersiz ({_m(str(v), 20)})"); return None
    return str(v).strip()
def _liste(taslak, ad, hatalar, en_cok):
    v = taslak.get(ad)
    if v is None: return []
    if not isinstance(v, list): hatalar.append(f"{ad}: liste değil"); return []
    if len(v) > en_cok: hatalar.append(f"{ad}: {len(v)} öğe, ilk {en_cok} alındı")
    return v[:en_cok]

def taslak_dogrula(taslak):  # → (temiz, hatalar); temiz yalnız bilinen alanlar, bozuk öğe atılır (hatalarda yazar)
    hatalar = []
    if not isinstance(taslak, dict): return {}, ["taslak sözlük değil"]
    for k in sorted(set(taslak) - ALANLAR): hatalar.append(f"bilinmeyen alan atıldı: {_m(str(k), 40)}")
    t = {}
    if taslak.get("baslik") is not None:
        t["baslik"] = _m(taslak["baslik"], 160)
        if not t["baslik"]: hatalar.append("baslik: boş ya da metin değil"); t.pop("baslik")
    oz = taslak.get("ozet")
    if isinstance(oz, dict):
        ma = oz.get("maddeler") if isinstance(oz.get("maddeler"), list) else []
        t["ozet"] = {"cumle": _m(oz.get("cumle"), 600), "maddeler": [x for x in (_m(m, 500) for m in ma[:20]) if x]}
        if not t["ozet"]["cumle"]: hatalar.append("ozet.cumle yok")
    elif oz is not None: hatalar.append("ozet: sözlük değil")
    else: hatalar.append("ozet yok")
    kat = []
    for i, k in enumerate(_liste(taslak, "katilimcilar", hatalar, 60)):
        if isinstance(k, str): k = {"ad": k}
        ad = _m(k.get("ad"), 80) if isinstance(k, dict) else ""
        if not ad: hatalar.append(f"katilimcilar[{i}]: ad yok"); continue
        ep = _m(k.get("eposta"), 120)
        kat.append({"ad": ad, "tam": _m(k.get("tam"), 120) or ad, "eposta": ep if "@" in ep else None})
    if kat: t["katilimcilar"] = kat
    bl = []
    for i, b in enumerate(_liste(taslak, "bolumler", hatalar, 40)):
        if not isinstance(b, dict): hatalar.append(f"bolumler[{i}]: sözlük değil"); continue
        s = _saat_temiz(b.get("bas"), f"bolumler[{i}]", hatalar, True); bas = _m(b.get("baslik"), 160)
        if s is None: continue
        if not bas: hatalar.append(f"bolumler[{i}]: başlık yok"); continue
        bl.append({"bas": s, "baslik": bas, "metin": _uzun(b.get("metin"), 4000)})
    t["bolumler"] = bl
    isl = []
    for i, x in enumerate(_liste(taslak, "isler", hatalar, 80)):
        if not isinstance(x, dict): hatalar.append(f"isler[{i}]: sözlük değil"); continue
        me = _m(x.get("metin"), 600)
        if not me: hatalar.append(f"isler[{i}]: metin yok"); continue
        tr = _m(x.get("tarih"), 10) or None
        if tr and not TARIH_RX.match(tr): hatalar.append(f"isler[{i}]: tarih geçersiz ({tr})"); tr = None
        g = x.get("gonderim") if isinstance(x.get("gonderim"), dict) else None
        isl.append({"kim": _m(x.get("kim"), 80), "metin": me, "tarih": tr, "tarih_metin": _m(x.get("tarih_metin"), 80) or None,
                    "saat": _saat_temiz(x.get("saat"), f"isler[{i}]", hatalar), "ben": x.get("ben") is True,
                    **({"gonderim": {"hedef": _m(g.get("hedef"), 40) or None, "durum": _m(g.get("durum"), 40) or None, "id": _m(g.get("id"), 200) or None}} if g else {})})
    t["isler"] = isl
    so = []
    for i, x in enumerate(_liste(taslak, "sorular", hatalar, 60)):
        if not isinstance(x, dict): hatalar.append(f"sorular[{i}]: sözlük değil"); continue
        me = _m(x.get("metin"), 600)
        if not me: hatalar.append(f"sorular[{i}]: metin yok"); continue
        so.append({"saat": _saat_temiz(x.get("saat"), f"sorular[{i}]", hatalar), "kim": _m(x.get("kim"), 80), "metin": me, "not": _m(x.get("not"), 600) or None})
    t["sorular"] = so
    ek = []
    for i, x in enumerate(_liste(taslak, "ekranlar", hatalar, 200)):
        n = x.get("n") if isinstance(x, dict) else None
        if not isinstance(n, int) or isinstance(n, bool) or n < 1: hatalar.append(f"ekranlar[{i}]: n geçersiz"); continue
        ek.append({"n": n, "aciklama": _m(x.get("aciklama"), 400)})
    t["ekranlar"] = ek
    pr = taslak.get("proje")
    if isinstance(pr, dict) and _m(pr.get("ad"), 120):
        try: gv = max(0.0, min(1.0, float(pr.get("guven")))) if pr.get("guven") is not None else None
        except (TypeError, ValueError): gv = None; hatalar.append("proje.guven sayı değil")
        t["proje"] = {"ad": _m(pr.get("ad"), 120), "klasor": _m(pr.get("klasor"), 400) or None, "neden": _m(pr.get("neden"), 300) or None,
                      "guven": gv, "elle": pr.get("elle") is True}
    elif pr is not None: hatalar.append("proje: ad yok ya da sözlük değil")
    dz = []
    for x in _liste(taslak, "duzeltmeler", hatalar, 100):
        if isinstance(x, str) and _m(x, 300): dz.append(_m(x, 300))
        elif isinstance(x, dict):
            d = {k: _m(x.get(k), 300) for k in ("once", "sonra", "neden") if _m(x.get(k), 300)}
            if d: dz.append(d)
    t["duzeltmeler"] = dz
    t["dokum_notu"] = _uzun(taslak.get("dokum_notu"), 2000) or None
    return t, hatalar

# --- Zaman çizgisi ---------------------------------------------------------------------------------------------------------------------------------
def _satirlar(ds):  # (saat, kim, metin, isaret, sistem) ya da {"saat","kim","metin","sistem"} → [{saat, sod, kim, metin, sistem}]
    out = []
    for x in ds or []:
        if isinstance(x, dict): s, k, me, si = x.get("saat"), x.get("kim"), x.get("metin"), bool(x.get("sistem"))
        elif isinstance(x, (list, tuple)) and len(x) >= 3: s, k, me, si = x[0], x[1], x[2], bool(x[4]) if len(x) > 4 else False
        else: continue
        sod = saat_sn(s)
        if sod is not None: out.append({"saat": str(s).strip(), "sod": sod, "kim": str(k or ""), "metin": str(me or ""), "sistem": si})
    return out

class _Cizgi:  # toplantı başından saniye: ref = toplantı adındaki saat (yoksa ilk satır); gece yarısını geçen satır ertesi güne sayılır
    def __init__(s, bas_iso, satirlar):
        ref = _iso(bas_iso)
        if ref is None and satirlar:  # tarih bilinmiyorsa bugünün tarihi uydurulmaz: yalnız saat
            ref = datetime.datetime(2000, 1, 1) + datetime.timedelta(seconds=satirlar[0]["sod"])
        s.tarih_bilinir = _iso(bas_iso) is not None
        s.ref = ref or datetime.datetime(2000, 1, 1)
        s.ref_sod = s.ref.hour * 3600 + s.ref.minute * 60 + s.ref.second
        ofs = [s._ref_ofs(x["sod"]) for x in satirlar]
        s.ilk = min(ofs) if ofs else 0; s.son = max(ofs) if ofs else 0
        s.bas = s.ref + datetime.timedelta(seconds=s.ilk); s.bit = s.ref + datetime.timedelta(seconds=s.son)
    def _ref_ofs(s, sod):
        d = (sod - s.ref_sod) % GUN
        return d - GUN if d > GUN - ONCE_PAY else d
    def sn(s, saat):  # "SS:DD[:ss]" → toplantı başından saniye (None: geçersiz)
        sod = saat_sn(saat)
        return None if sod is None else s._ref_ofs(sod) - s.ilk
    def sure(s): return s.son - s.ilk

def _bolum_bul(bolumler, sn):
    if sn is None: return None
    i = None
    for j, b in enumerate(bolumler):
        if b.get("sn") is not None and b["sn"] <= sn + BOLUM_TOL: i = j
    return i

def _konusma_payi(satirlar, cz):
    ks = sorted(((cz.sn(x["saat"]), x) for x in satirlar if not x["sistem"] and x["kim"].strip()), key=lambda a: a[0])  # yalnız saate göre: aynı saniyede iki satır sözlükleri karşılaştırmasın
    pay, adet = {}, {}
    for i, (sn, x) in enumerate(ks):
        tahmin = max(2.0, len(x["metin"].split()) * 0.45)
        ara = ks[i + 1][0] - sn if i + 1 < len(ks) else 0
        d = min(ara if ara > 0 else tahmin, SATIR_EN_UZUN)
        pay[x["kim"]] = pay.get(x["kim"], 0.0) + d; adet[x["kim"]] = adet.get(x["kim"], 0) + 1
    top = sum(pay.values()) or 1.0
    return [{"kim": k, "sn": round(v), "oran": round(100.0 * v / top, 1), "satir": adet[k]} for k, v in sorted(pay.items(), key=lambda a: -a[1])]

def _ses(tam_json, cz):  # tam.json → {var, t0, sure_sn, ofset_sn}; ses konumu = ofset_sn + sn (toplantı başından saniye)
    if not isinstance(tam_json, dict) or not isinstance(tam_json.get("t0"), (int, float)): return {"var": False, "t0": None, "sure_sn": None, "ofset_sn": None}
    sure = tam_json.get("sn")
    ofs = round(cz.bas.timestamp() - float(tam_json["t0"]), 2) if cz.tarih_bilinir else None  # yerel saat (döküm) ↔ epoch (ses)
    return {"var": True, "t0": round(float(tam_json["t0"]), 3), "sure_sn": round(float(sure), 2) if isinstance(sure, (int, float)) else None, "ofset_sn": ofs}

def _sozcukler(s): return {w[:5] for w in re.findall(r"\w{4,}", str(s or "").lower())}  # ilk 5 harf: Türkçe ek ("tablosunu" ~ "tablosuna")
def _saat_dogrula(is_, satirlar, cz):  # → (saat, sn, dogru): verilen saat ±SAAT_TOL içinde bir satıra denk geliyorsa doğru; yoksa metin benzerliğiyle satır aranır
    adaylar = [(cz.sn(x["saat"]), x) for x in satirlar if not x["sistem"]]
    if is_.get("saat"):
        h = cz.sn(is_["saat"])
        yakin = [a for a in adaylar if abs(a[0] - h) <= SAAT_TOL]
        if yakin: return is_["saat"], h, True
    w = _sozcukler(is_.get("metin"))
    if len(w) >= 2:
        en, sec = 0.0, None
        for sn, x in adaylar:
            o = len(w & _sozcukler(x["metin"])) / len(w)
            if o > en: en, sec = o, (sn, x)
        if sec and en >= 0.4 and len(w & _sozcukler(sec[1]["metin"])) >= 2: return sec[1]["saat"], sec[0], True
    if is_.get("saat"): return is_["saat"], cz.sn(is_["saat"]), False
    return None, None, False

def _katilimcilar(verilen, satirlar):
    out, gor = [], set()
    for k in verilen or []:
        if isinstance(k, str): k = {"ad": k}
        if not isinstance(k, dict) or not _m(k.get("ad"), 80) or _m(k.get("ad"), 80).lower() in gor: continue
        ep = _m(k.get("eposta"), 120); gor.add(_m(k["ad"], 80).lower())
        out.append({"ad": _m(k["ad"], 80), "tam": _m(k.get("tam"), 120) or _m(k["ad"], 80), "eposta": ep if "@" in ep else None})
    if out: return out
    for x in satirlar:  # aktarıcı da Claude da vermediyse dökümde konuşanlar
        k = x["kim"].strip()
        if k and not x["sistem"] and k.lower() not in gor: gor.add(k.lower()); out.append({"ad": k, "tam": k, "eposta": None})
    return out

def _ekranlar(ekranlar, cz, aciklama=None):
    aciklama = aciklama or {}; out = []
    for e in ekranlar or []:
        if not isinstance(e, dict) or not isinstance(e.get("n"), int): continue
        out.append({"n": e["n"], "dosya": str(e.get("dosya") or ""), "saat": str(e.get("saat") or "") or None, "sn": cz.sn(e.get("saat")),
                    "aciklama": aciklama.get(e["n"]) or None, "bolum": None})
    return sorted(out, key=lambda e: e["n"])

def rapor_kur(taslak, dokum_satirlari, ekranlar=None, tam_json=None, katilimcilar=None, meta=None, simdi=None):
    # taslak: Claude'un taslağı (doğrulanmamış da olabilir) · dokum_satirlari: _ar_oku satırları · ekranlar: [{n, dosya, saat}] · tam_json: ses arşivi tam.json
    # katilimcilar: aktarıcının listesi (yoksa taslaktaki, o da yoksa dökümde konuşanlar) · meta: {id, baslik, bas (ISO, toplantı adındaki saat), platform}
    # → (rapor, hatalar)
    meta = meta or {}; t, hatalar = taslak_dogrula(taslak)
    st = _satirlar(dokum_satirlari); cz = _Cizgi(meta.get("bas"), st)
    bl = []
    for b in t.get("bolumler") or []: bl.append(dict(b, sn=cz.sn(b["bas"])))
    bl.sort(key=lambda b: b["sn"])
    for i, b in enumerate(bl):
        bit_sn = bl[i + 1]["sn"] if i + 1 < len(bl) else max(cz.sure(), b["sn"])
        b["bit"] = _saat_metin(cz.ref_sod + cz.ilk + bit_sn); b["bit_sn"] = bit_sn; b["dk"] = max(0, round((bit_sn - b["sn"]) / 60)); b["ekranlar"] = []
    ek = _ekranlar(ekranlar, cz, {e["n"]: e["aciklama"] for e in t.get("ekranlar") or [] if e["aciklama"]})
    bilinen = {e["n"] for e in ek}
    for e in t.get("ekranlar") or []:
        if e["n"] not in bilinen: hatalar.append(f"ekran {e['n']}: kayıtta yok, açıklaması atıldı")
    for e in ek:
        e["bolum"] = _bolum_bul(bl, e["sn"])
        if e["bolum"] is not None: bl[e["bolum"]]["ekranlar"].append(e["n"])
    isl = []
    for x in t.get("isler") or []:
        s, sn, dogru = _saat_dogrula(x, st, cz)
        g = x.get("gonderim") or {"hedef": None, "durum": "yok", "id": None}  # kendiliğinden gönderim yok: tarih ve takip ilgili projede; hızlı eylem kullanıcı basınca işlenir
        isl.append(dict(x, saat=s, sn=sn, saat_dogru=dogru, bolum=_bolum_bul(bl, sn), gonderim=g))
    so = [dict(x, sn=cz.sn(x["saat"]) if x["saat"] else None, bolum=_bolum_bul(bl, cz.sn(x["saat"]) if x["saat"] else None)) for x in t.get("sorular") or []]
    simdi = simdi if isinstance(simdi, datetime.datetime) else None
    r = {"surum": SURUM, "tur": "rapor", "id": str(meta.get("id") or ""), "baslik": t.get("baslik") or _m(meta.get("baslik"), 160) or str(meta.get("id") or ""),
         "bas": cz.bas.isoformat(timespec="seconds") if cz.tarih_bilinir else None, "bit": cz.bit.isoformat(timespec="seconds") if cz.tarih_bilinir else None,
         "sure_sn": cz.sure(), "platform": meta.get("platform") or None,
         "katilimcilar": _katilimcilar(katilimcilar or t.get("katilimcilar"), st),
         "ozet": t.get("ozet") or {"cumle": "", "maddeler": []}, "bolumler": bl, "isler": isl, "sorular": so, "ekranlar": ek,
         "konusma_payi": _konusma_payi(st, cz), "ses": _ses(tam_json, cz), "proje": t.get("proje"),
         "duzeltmeler": t.get("duzeltmeler") or [], "dokum_notu": t.get("dokum_notu"), "satir": sum(1 for x in st if not x["sistem"]),
         **({"kuruldu": simdi.isoformat(timespec="seconds")} if simdi else {})}
    return r, hatalar

def eski_gorunum(meta, dokum_satirlari, ekranlar=None, tam_json=None, ozet_md=None, ozet_id=None):
    # rapor.json'u olmayan toplantı: döküm, ekranlar, ses ve (varsa) eski özetin metni. Döküm satırları ayrı uçtan (/toplantilar/dokum) gelir.
    meta = meta or {}; st = _satirlar(dokum_satirlari); cz = _Cizgi(meta.get("bas"), st)
    return {"surum": SURUM, "tur": "eski", "id": str(meta.get("id") or ""), "baslik": _m(meta.get("baslik"), 160) or str(meta.get("id") or ""),
            "bas": cz.bas.isoformat(timespec="seconds") if cz.tarih_bilinir else None, "bit": cz.bit.isoformat(timespec="seconds") if cz.tarih_bilinir else None,
            "sure_sn": cz.sure(), "platform": meta.get("platform") or None, "katilimcilar": _katilimcilar(None, st),
            "ekranlar": _ekranlar(ekranlar, cz), "konusma_payi": _konusma_payi(st, cz), "ses": _ses(tam_json, cz),
            "satir": sum(1 for x in st if not x["sistem"]), "ozet_md": ozet_md if isinstance(ozet_md, str) and ozet_md.strip() else None, "ozet_id": ozet_id or None}

# --- Projeye giden sade metin ------------------------------------------------------------------------------------------------------------------------
def _sure_metin(sn):
    dk = int(round((sn or 0) / 60)); return f"{dk // 60} sa {dk % 60} dk" if dk >= 60 else f"{dk} dk"
def _kisa_saat(s): return str(s or "")[:5]
def rapor_md(r):  # rapor.json → Markdown (rapor.md); ekran görüntüleri ekranlar/<dosya adı> olarak yanında durur
    r = r or {}; y = [f"# {r.get('baslik') or r.get('id') or 'Toplantı'}", ""]
    bas = _iso(r.get("bas")); bil = []
    if bas: bil.append(bas.strftime("%Y-%m-%d %H:%M"))
    if r.get("sure_sn"): bil.append(_sure_metin(r["sure_sn"]))
    if r.get("platform"): bil.append(str(r["platform"]))
    if bil: y += [" · ".join(bil), ""]
    if r.get("katilimcilar"): y += ["**Katılımcılar:** " + ", ".join(k.get("tam") or k.get("ad") for k in r["katilimcilar"]), ""]
    if (r.get("proje") or {}).get("ad"): y += [f"**Proje:** {r['proje']['ad']}", ""]
    oz = r.get("ozet") or {}
    if oz.get("cumle") or oz.get("maddeler"):
        y += ["## Özet", ""] + ([oz["cumle"], ""] if oz.get("cumle") else []) + [f"- {m}" for m in oz.get("maddeler") or []] + ([""] if oz.get("maddeler") else [])
    isl = r.get("isler") or []
    if isl:
        y += ["## İşler", ""]
        for x in isl:
            tr = x.get("tarih_metin") or x.get("tarih")
            y.append(f"- [ ] {(x.get('kim') + ': ') if x.get('kim') else ''}{x.get('metin')}" + (f" — {tr}" if tr else ""))
        y.append("")
    ekb = {e["n"]: e for e in r.get("ekranlar") or []}
    for i, b in enumerate(r.get("bolumler") or []):
        y += [f"## {_kisa_saat(b.get('bas'))}–{_kisa_saat(b.get('bit'))} {b.get('baslik')}", ""]
        if b.get("metin"): y += [b["metin"], ""]
        for n in b.get("ekranlar") or []:
            e = ekb.get(n) or {}; ad = str(e.get("dosya") or "").rsplit("/", 1)[-1]
            if ad: y += [f"![Ekran {n}{(': ' + e['aciklama']) if e.get('aciklama') else ''}](ekranlar/{ad})", ""]
    so = r.get("sorular") or []
    if so:
        y += ["## Sorular", ""] + [f"- {(_kisa_saat(x.get('saat')) + ' ') if x.get('saat') else ''}{(x.get('kim') + ': ') if x.get('kim') else ''}{x.get('metin')}"
                                   + (f" ({x['not']})" if x.get("not") else "") for x in so] + [""]
    kalan = [e for e in r.get("ekranlar") or [] if e.get("bolum") is None and str(e.get("dosya") or "")]
    if kalan:
        y += ["## Ekranlar", ""] + [f"![Ekran {e['n']}{(': ' + e['aciklama']) if e.get('aciklama') else ''}](ekranlar/{str(e['dosya']).rsplit('/', 1)[-1]})" for e in kalan] + [""]
    kp = r.get("konusma_payi") or []
    if kp: y += ["## Konuşma payı", ""] + [f"- {x['kim']}: %{x['oran']:g}" for x in kp] + [""]
    if r.get("duzeltmeler") or r.get("dokum_notu"):
        y += ["## Döküm notu", ""] + ([r["dokum_notu"], ""] if r.get("dokum_notu") else [])
        y += [f"- {d}" if isinstance(d, str) else f"- {d.get('once', '')} → {d.get('sonra', '')}" + (f" ({d['neden']})" if d.get("neden") else "") for d in r.get("duzeltmeler") or []]
        if r.get("duzeltmeler"): y.append("")
    return "\n".join(y).rstrip() + "\n"
