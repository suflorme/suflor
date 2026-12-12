#!/usr/bin/env python3
# Suflor.me — toplantı arşivi için yerel MCP sunucusu (Model Context Protocol; Claude Desktop / Claude Code araç olarak bağlar).
# Yalnız bu Mac: stdio taşıması (satır başına bir JSON-RPC iletisi), ağ portu açmaz. Bağımlılıksız, Python 3.9, yalnız standart kütüphane.
# Veri kaynağı (çift kaynak yok):
#  - toplantı listesi, arama, döküm: aktarıcının /toplantilar uçları (127.0.0.1, X-Suflor-Anahtar = <canlı klasör>/kart-anahtari.txt; anahtar yoksa
#    ya da reddedilirse araç hata döner). Aktarıcı kapalıysa bu araçlar "aktarıcı yanıt vermiyor" der.
#  - özet: aktarıcının kayıt dosyası son-toplantilar.jsonl'in gösterdiği özet kopyası (canlı klasörün içinde olmalı).
#  - v0.262.0: karar, iş ve açık soru araçları kalktı (Suflor ayrı kayıt tutmaz; takip ilgili projede).
# Gizli toplantılar (dökümde **GİZLİ** satırı ya da özet kaydında gizli: true) hiçbir araçta dönmez; listede, aramada, kararda, işte yok.
# Kullanım (örnek yapılandırma KILAVUZ.md "Claude'dan arşive erişim"): python3 -B arsiv-mcp.py [--dir <canlı klasör>] [--relay http://127.0.0.1:<port>]
import argparse, json, os, re, sys, urllib.error, urllib.parse, urllib.request
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SURUM = "1.0.0"
PROTOKOLLER = ("2025-06-18", "2025-03-26", "2024-11-05")
AYAR_YOL = os.environ.get("SUFLOR_AYAR") or os.path.expanduser("~/Library/Application Support/Suflor/ayar.json")
def ayar_oku():
    v = {"port": 8765, "uygulama": "~/Library/Application Support/Suflor"}
    try: v.update(json.load(open(AYAR_YOL, encoding="utf-8")))
    except (OSError, ValueError): pass
    v["uygulama"] = os.path.expanduser(str(v["uygulama"])); return v
AYAR = ayar_oku()
ap = argparse.ArgumentParser(description="Suflor.me toplantı arşivi MCP sunucusu (stdio)")
ap.add_argument("--dir", default=os.path.join(AYAR["uygulama"], "canli")); ap.add_argument("--relay", default=f"http://127.0.0.1:{AYAR['port']}")
ARG = ap.parse_args()
DIR = ARG.dir; RELAY = ARG.relay.rstrip("/")
if not re.match(r"^http://(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$", RELAY): sys.exit("yalnız yerel aktarıcı (127.0.0.1)")
ID_RX = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{4}-[^/\\]+$")
TARIH_RX = re.compile(r"^\d{4}-\d{2}-\d{2}$")

class AracHatasi(Exception): pass
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # yerel adres: ortam vekili kullanılmaz

def anahtar():
    try: k = open(os.path.join(DIR, "kart-anahtari.txt"), encoding="utf-8").read().strip()
    except OSError: k = ""
    if not k: raise AracHatasi("yerel anahtar yok (kart-anahtari.txt okunamadı): Suflor.me kurulu ve açık mı?")
    return k
def aktarici(yol, parametre=None):
    url = RELAY + yol + ("?" + urllib.parse.urlencode(parametre) if parametre else "")
    try: return json.loads(_OPENER.open(urllib.request.Request(url, headers={"X-Suflor-Anahtar": anahtar()}), timeout=15).read())
    except urllib.error.HTTPError as e:
        raise AracHatasi("aktarıcı yerel anahtarı reddetti (401)" if e.code == 401 else f"aktarıcı hata verdi ({e.code})")
    except (urllib.error.URLError, OSError, ValueError): raise AracHatasi("aktarıcı yanıt vermiyor (Suflor.me açık mı?)")

# --- gizli toplantı (ortak kaynak: yapi.py — pano Bugün ucuyla aynı kural) -----------------------------------------------
import yapi
def _kayitlar(): return yapi.son_kayitlar(DIR)
def gizli_mi(i, kayitlar=None): return yapi.gizli_mi(DIR, i, kayitlar)

def _tarih_ara(a, b):
    for t in (a, b):
        if t and not TARIH_RX.match(str(t)): raise AracHatasi("tarih YYYY-AA-GG biçiminde olmalı")
def _aralikta(tarih, a, b): return (not a or tarih >= a) and (not b or tarih <= b)
def _sayi(v, varsayilan, en_az, en_cok):
    try: n = int(v)
    except (TypeError, ValueError): return varsayilan
    return max(en_az, min(en_cok, n))

# --- okuma araçları ---------------------------------------------------------------------------------------------------
def t_liste(a):
    _tarih_ara(a.get("baslangic"), a.get("bitis"))
    ky = _kayitlar(); ls = [x for x in aktarici("/toplantilar").get("toplantilar") or [] if not gizli_mi(x["id"], ky) and _aralikta(x["at"][:10], a.get("baslangic"), a.get("bitis"))]
    n, ofs = _sayi(a.get("limit"), 20, 1, 100), _sayi(a.get("baslangic_sirasi"), 0, 0, 100000)
    return {"toplam": len(ls), "gosterilen": len(ls[ofs:ofs + n]), "baslangic_sirasi": ofs, "toplantilar": ls[ofs:ofs + n]}
def t_ara(a):
    q = str(a.get("sorgu") or "").strip()[:200]
    if not q: raise AracHatasi("sorgu gerekli")
    _tarih_ara(a.get("baslangic"), a.get("bitis"))
    ky = _kayitlar(); r = aktarici("/toplantilar", {"q": q})
    out = []
    for x in r.get("sonuclar") or []:
        if gizli_mi(x["id"], ky) or not _aralikta(x["at"][:10], a.get("baslangic"), a.get("bitis")): continue
        out.append({"id": x["id"], "baslik": x["baslik"], "at": x["at"], "saat": x["saat"], "kim": x["kim"], "ozet_satiri": bool(x["ozet"]),
                    "metin": "".join(p[0] for p in x["parcalar"])})
    n = _sayi(a.get("limit"), 20, 1, 60)
    return {"sorgu": q, "tum_sozcukler": r.get("tam"), "sonuc_sayisi": len(out), "sonuclar": out[:n]}
def _ozet_dosyasi(id_):
    r = _kayitlar().get(id_ + ".md") or {}
    yol = os.path.realpath(str(r.get("kopya") or "")) if r.get("kopya") else ""
    if yol and yol.endswith(".md") and os.path.isfile(yol) and (yol + os.sep).startswith(os.path.realpath(DIR) + os.sep): return yol, r
    return None, r
def _gorunur_toplanti(id_):
    id_ = str(id_ or "")
    if not ID_RX.match(id_) or gizli_mi(id_): raise AracHatasi("toplantı bulunamadı")
    return id_
def t_ozet(a):
    i = _gorunur_toplanti(a.get("id")); yol, r = _ozet_dosyasi(i)
    if not yol: raise AracHatasi("bu toplantının özeti yok (özet kopyası kaydedilmemiş)")
    metin = open(yol, encoding="utf-8", errors="replace").read(60000)
    return {"id": i, "baslik": r.get("baslik"), "at": r.get("at"), "ozet": metin}
def t_dokum(a):
    i = _gorunur_toplanti(a.get("id")); d = aktarici("/toplantilar/dokum", {"id": i})
    if not d.get("ok"): raise AracHatasi(str(d.get("err") or "döküm yok"))
    sat = d["satirlar"]; boy = _sayi(a.get("sayfa_boyutu"), 200, 20, 500); sayfa = _sayi(a.get("sayfa"), 1, 1, 100000)
    sayfa_sayisi = max(1, -(-len(sat) // boy)); parca = sat[(sayfa - 1) * boy: sayfa * boy]
    return {"id": i, "baslik": d.get("baslik"), "at": d.get("at"), "sure_dk": d.get("sure_dk"), "sayfa": sayfa, "sayfa_sayisi": sayfa_sayisi,
            "toplam_satir": len(sat), "aktarici_kesti": bool(d.get("kesildi")),
            "satirlar": [f"{x['saat']} {x['kim']}: {x['metin']}" for x in parca]}
# --- yazma araçları (önce onay_gerekli) ---------------------------------------------------------------------------------
def _sema(ozellikler, gerekli=()): return {"type": "object", "properties": ozellikler, "required": list(gerekli), "additionalProperties": False}
S, SAY = {"type": "string"}, {"type": "integer"}
TARIHLER = {"baslangic": {"type": "string", "description": "YYYY-AA-GG"}, "bitis": {"type": "string", "description": "YYYY-AA-GG"}}
OKU = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
ARACLAR = [
    ("toplanti_ara", "Toplantı dökümlerinde ve özetlerinde anahtar sözcükle arar (Türkçe ek toleranslı; bütün sözcükleri içeren satırlar önce). İsteğe bağlı tarih aralığı.",
     _sema({"sorgu": S, "limit": SAY, **TARIHLER}, ["sorgu"]), OKU, t_ara),
    ("toplanti_listesi", "Toplantıları yeniden eskiye listeler (kimlik, başlık, tarih, süre, kişiler). Tarih aralığı ve sayfalama isteğe bağlı.",
     _sema({"limit": SAY, "baslangic_sirasi": SAY, **TARIHLER}), OKU, t_liste),
    ("toplanti_ozeti", "Bir toplantının kaydedilmiş özetini (Markdown) döndürür.", _sema({"id": S}, ["id"]), OKU, t_ozet),
    ("toplanti_dokumu", "Bir toplantının dökümünü sayfa sayfa döndürür (saat, konuşmacı, metin). Uzun toplantıda sayfa ve sayfa_boyutu kullan.",
     _sema({"id": S, "sayfa": SAY, "sayfa_boyutu": SAY}, ["id"]), OKU, t_dokum),
]
TABLO = {a[0]: a for a in ARACLAR}

# --- JSON-RPC (stdio, satır başına bir ileti) -------------------------------------------------------------------------
def yanit(i, sonuc=None, hata=None):
    m = {"jsonrpc": "2.0", "id": i}
    if hata: m["error"] = hata
    else: m["result"] = sonuc
    sys.stdout.write(json.dumps(m, ensure_ascii=False) + "\n"); sys.stdout.flush()
def arac_cagir(ad, args):
    a = TABLO.get(ad)
    if not a: return None
    if not isinstance(args, dict): args = {}
    try: s = a[4](args); hata = False
    except AracHatasi as e: s, hata = {"hata": str(e)}, True
    except Exception as e: s, hata = {"hata": f"beklenmeyen hata ({e.__class__.__name__})"}, True
    return {"content": [{"type": "text", "text": json.dumps(s, ensure_ascii=False, indent=1)}], "isError": hata}
def isle(m):
    if not isinstance(m, dict) or m.get("jsonrpc") != "2.0": return
    i, yontem, p = m.get("id"), m.get("method"), m.get("params") or {}
    bildirim = "id" not in m
    if not isinstance(yontem, str): return  # istemcinin yanıtı ya da bozuk ileti
    if yontem == "initialize":
        ist = p.get("protocolVersion"); yanit(i, {"protocolVersion": ist if ist in PROTOKOLLER else PROTOKOLLER[0], "capabilities": {"tools": {"listChanged": False}},
                                                  "serverInfo": {"name": "suflor-arsiv", "title": "Suflor.me toplantı arşivi", "version": SURUM},
                                                  "instructions": "Suflor.me toplantı arşivi (yalnız bu Mac). Yazma araçları önce onay_gerekli döner; kullanıcı onaylamadan onayla: true gönderme."})
    elif yontem == "ping": yanit(i, {}) if not bildirim else None
    elif yontem == "tools/list": yanit(i, {"tools": [{"name": a[0], "description": a[1], "inputSchema": a[2], "annotations": a[3]} for a in ARACLAR]})
    elif yontem == "tools/call":
        s = arac_cagir(p.get("name"), p.get("arguments"))
        if s is None: yanit(i, hata={"code": -32602, "message": f"bilinmeyen araç: {p.get('name')}"})
        else: yanit(i, s)
    elif not bildirim: yanit(i, hata={"code": -32601, "message": f"yöntem yok: {yontem}"})
def main():
    for ln in sys.stdin:
        ln = ln.strip()
        if not ln: continue
        try: m = json.loads(ln)
        except ValueError: yanit(None, hata={"code": -32700, "message": "geçersiz JSON"}); continue
        if isinstance(m, list):
            for x in m: isle(x)
        else: isle(m)
if __name__ == "__main__":
    try: main()
    except (KeyboardInterrupt, BrokenPipeError): pass
