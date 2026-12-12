#!/usr/bin/env python3
# Kayıt sökümü izi kalmadı (Söküm 2, v0.262.0): karar ve iş kaydı, Ekip sayfası, e-posta takibi, gün planı, değerlendirici, proaktif öneri, mutabakat, iş kopyası, belge önerisi,
# kapanış turu, dış kayıt, ortak bulut, Basecamp okuma, Anımsatıcı eşitlemesi ve karar grafı koddan çıktı. Bu test geri dönüşü yakalar: aktarıcı kaynağı ve rota tablosu,
# yalıtılmış aktarıcıda kalkan uçlar ve /status alanları, pano menüsü, /bugun-veri, asistan araç listeleri, ayar kümesi (eski ayar dosyasıyla da), "karar-grafi.sqlite" adı.
# Not: /status'taki toplantı bölümü alanı (S48) KALIR; ona bakılmaz.
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/defter-kapali.py      (kaldı → çıkış 1)
AT = "\x40"  # e-posta biçimi kaynakta geçmesin (açık depo taraması)
import json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
sys.dont_write_bytecode = True; KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KOD, "test")); sys.path.insert(0, KOD)
from bosport import bos_port; from pano_kaynak import pano_js, pano_kaynak
from ortak_yol import ORTAK as ORTAK_YOL
hata = []
def bak(ad, k):
    print(("✓ " if k else "✗ ") + ad)
    if not k: hata.append(ad)
def oku(p): return open(os.path.join(KOD, p), encoding="utf-8").read()
DF = "def" + "ter"  # kalkan ayar adı ve işlev öneki; kaynakta düz yazılmaz
KALKAN_UC = ["/kayitlar", "/kayit-menu", "/kayit-eylem", "/kayit-not", "/karar-onay", "/is-durum", "/disa-aktar", "/belge-oneri", "/mutabakat", "/is-kopya", "/ortak", "/eposta-onemli",
             "/proaktif", "/gundem-taslagi", "/kapanis-turu", "/dusunme", "/animsatici", "/mail-ac"]
KALKAN_AYAR = [DF, "dis_" + DF, "eposta_takip", "eposta_onemsiz", "eposta_vip", "eposta_hatirlat", "eposta_hatirlat_sesli", "eposta_mail_uyari", "eposta_claude_siralama", "mutabakat",
               "proaktif_oneri", "toplanti_sonrasi_sesli", "basecamp_oku", "animsatici"]
KALKAN_STATUS = ["proaktif", "proaktif_durum", "gun_plani", "animsatici", "mutabakat", "is_kopya"]
T = tempfile.mkdtemp(prefix="suflor-defterk-"); C = os.path.join(T, "canli"); os.makedirs(C); rl = None
try:
    # --- 1. aktarıcı kaynağı ve rota tablosu ------------------------------------------------------------------------------
    rs = oku("relay.py")
    bak("relay.py: kalkan uçlar kaynakta geçmez", not [u for u in KALKAN_UC if f'"{u}"' in rs])
    bak("relay.py: rota() kayıt kapısı bağımsız değişkeni almaz, kayıt üçlü (f, pano, tam)", "def rota(yontem, *yollar, pano=False, tam=False):" in rs and "t[y] = (f, pano, tam)" in rs and DF + "_acik" not in rs)
    bak("relay.py: kalkan bölümler yüklenmez (animsatici, mutabakat, dusunme, eposta-takip, is-kopya, ortak-klasor, toplanti-sonrasi, degerlendir, basecamp-oku, ortak_bulut)",
        not [b for b in ("animsatici", "mutabakat", "dusunme", "eposta-takip", "is-kopya", "ortak-klasor", "toplanti-sonrasi", "degerlendir", "basecamp-oku", "ortak_bulut") if f'bolum("{b}")' in rs or f"{b}.py" in rs])
    bak("kalkan dosyalar yok", not [f for f in ("aktarici/animsatici.py", "aktarici/mutabakat.py", "aktarici/dusunme.py", "aktarici/eposta-takip.py", "aktarici/is-kopya.py", "aktarici/ortak-klasor.py", "aktarici/toplanti-sonrasi.py",
                                                  "aktarici/degerlendir.py", "aktarici/basecamp-oku.py", "ortak_bulut.py", "basecamp-baglan.py") if os.path.exists(os.path.join(KOD, f))])
    gr = rs[rs.index("GIZLI_RED = {"):]; gr = gr[:gr.index("}")]
    bak("GIZLI_RED'de kalkan uçlar yok; tepki kaynakları yalnız tazi ve kesisim", not [u for u in KALKAN_UC if f'"{u}"' in gr] and 'TEPKI_KAYNAK, TEPKI_DEGER = ("tazi", "kesisim")' in rs)
    ay_blok = rs[rs.index("AYAR_PANO = {"):rs.index("def kisilik_listesi")]
    bak("AYAR_PANO: kalkan ayar anahtarı yok", not [k for k in KALKAN_AYAR if f'"{k}":' in ay_blok])
    # --- 2. yalıtılmış aktarıcı: eski ayar dosyasıyla açılır, kalkan uçlar yok, /status alanları yok ---------------------------
    PORT = bos_port(8794); U = f"http://127.0.0.1:{PORT}"; AY = os.path.join(T, "ayar.json")
    json.dump({"durum": "ok", "olaylar": []}, open(os.path.join(T, "takvim.json"), "w"))
    json.dump({"alan": "Deneme", "ad": "Ayşe Deneme", "uygulama": T, "proje": T, "ortak": ORTAK_YOL, "port": PORT, "gelistirici": True, "konusma": False, "yerel_ses": False,
               "eposta_oku": True, DF: True, "eposta_takip": True, "dis_" + DF: [{"ad": "Eski", "yol": "/yok"}], "animsatici": True, "mutabakat": True, "proaktif_oneri": True,
               "eposta_vip": ["x" + AT + "ornek.test"], "toplanti_sonrasi_sesli": True, "basecamp_oku": True}, open(AY, "w"))
    rl = subprocess.Popen([sys.executable, "relay.py", "--dir", C, "--port", str(PORT)], cwd=KOD, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_TEST_BASLAT="1", SUFLOR_AYAR=AY),
                          stdout=open(os.path.join(T, "relay.log"), "w"), stderr=subprocess.STDOUT)
    for _ in range(60):
        if os.path.exists(os.path.join(C, "kart-anahtari.txt")): break
        time.sleep(0.25)
    time.sleep(1); key = open(os.path.join(C, "kart-anahtari.txt")).read().strip()
    def al(yol, govde=None):
        r = urllib.request.Request(U + yol, data=json.dumps(govde).encode() if govde is not None else None, headers={"X-Suflor-Anahtar": key, "Content-Type": "application/json",
                                   "Origin": U, "Referer": U + "/"}, method="POST" if govde is not None else "GET")
        try:
            b = urllib.request.urlopen(r, timeout=15).read()
            try: return json.loads(b)
            except ValueError: return {"_html": True}
        except urllib.error.HTTPError as e: return {"_kod": e.code}
    st = al("/status")
    bak("eski ayar dosyasıyla (kalkan kayıt ayarları, eposta_takip …) aktarıcı hatasız açılır, /status gelir", "ad" in st and "Traceback" not in open(os.path.join(T, "relay.log"), errors="replace").read())
    bak("/status: kalkan alanlar yok (proaktif, proaktif_durum, gun_plani, animsatici, mutabakat, is_kopya)", not [k for k in KALKAN_STATUS if k in st])
    gv = (st.get("ayarlar") or {}); dg, vr = gv.get("deger") or {}, gv.get("varsayilan") or {}
    bak("ayarlar görünümü: kalkan ayarlar ne değerde ne varsayılanda; eski dosyadaki değer görünmez", bool(dg) and not [k for k in KALKAN_AYAR if k in dg or k in vr])
    bak("kalkan uçlar kapalı: GET ve POST 404 ya da JSON değil (pano kabuğuna düşmez, veri dönmez)", all(
        (lambda r: r.get("_kod") in (404, 400, 403, 405) or r.get("_html") or r.get("ok") is False)(al(u)) and (lambda r: r.get("_kod") in (404, 400, 403, 405) or r.get("_html") or r.get("ok") is False)(al(u, {}))
        for u in KALKAN_UC))
    bak("kalkan uçlar kayıt, belge, e-posta verisi dönmez", all(not any(k in al(u) for k in ("kayitlar", "oneriler", "blok", "kendi", "teyit", "adaylar")) for u in KALKAN_UC))
    b = al("/bugun-veri")
    bak("/bugun-veri yalnız ok, ad, bekleyen_talimat", set(b) == {"ok", "ad", "bekleyen_talimat"})
    ek = al("/status")
    bak("kalkan ayarlar status'tan sonra da görünmez; veritabanı dosyası oluşmaz", not [k for k in KALKAN_AYAR if k in ((ek.get("ayarlar") or {}).get("deger") or {})] and not os.path.exists(os.path.join(C, "karar-grafi.sqlite")))
    # --- 3. pano ---------------------------------------------------------------------------------------------------------
    js, pk = pano_js(), pano_kaynak()
    bak("pano: menüde Kararlar ve işler / Ekip yok", "L('Kararlar ve işler')" not in js and "L('Ekip')" not in js and "o('kayit'" not in js and "o('ekip'" not in js)
    bak("pano: kalkan kayıt bölümü izi yok (dfAcik, AY_" + DF.upper() + ", epBlok)", not [x for x in ("dfAcik", "AY_" + DF.upper(), "epBlok", "s." + DF + "?", "last." + DF) if x in js])
    bak("pano: kalkan uç adları betikte geçmez", not [u for u in KALKAN_UC if re.search(re.escape("'" + u + "'") + "|" + re.escape('"' + u + '"') + "|" + re.escape("`" + u), pk)])
    # --- 4. asistan araç listeleri ----------------------------------------------------------------------------------------
    bk, tcl, am = oku("aktarici/bas-konus.py"), oku("toplanti-claude.py"), oku("arsiv-mcp.py")
    vt_mcp = re.search(r'VT_MCP_ARACLAR = "([^"]*)"', bk).group(1)
    bak("Konuş: VT_MCP_ARACLAR'da kayit_listele/kayit_tarihce yok (kalan: vt_sema, vt_sor, kisi_bul, kisi_ozet)", not re.search(r"kayit_(listele|tarihce)", vt_mcp) and vt_mcp.count("mcp__suflorvt__") == 4)
    vt_ar = tcl[tcl.index("VT_ARACLAR = ["):tcl.index("VT_ARACLAR = [") + 6000]; vt_ar = vt_ar[:vt_ar.index("\n]\n")] if "\n]\n" in vt_ar else vt_ar
    bak("toplanti-claude.py: VT_ARACLAR'da kayit_listele/kayit_tarihce yok", not re.search(r'"name": "kayit_(listele|tarihce)"', tcl) and "def kayit_listele" not in tcl and "def kayit_tarihce" not in tcl)
    ar_ad = re.findall(r'^\s+\("([a-z_]+)",', am[am.index("ARACLAR = ["):], re.M)
    bak("arsiv-mcp.py: yalnız 4 toplantı aracı; karar/iş/açık soru aracı yok", ar_ad == ["toplanti_ara", "toplanti_listesi", "toplanti_ozeti", "toplanti_dokumu"] and not re.search(r"t_(karar|is|sorular|kararlar|isler)", am))
    nt = oku("aktarici/notlar.py")
    import ast
    kd = next(n.value for n in ast.parse(nt).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "KAYIT_KOMUTLAR")
    bak("notlar.py: kayıt komutları yalnız ozet_duzelt, eposta_taslak, toplanti_baslat, toplanti_bitir (karar/iş komutu yok)",
        sorted(k.value for k in kd.keys) == ["eposta_taslak", "ozet_duzelt", "toplanti_baslat", "toplanti_bitir"])
    # --- 5. karar grafı adı yalnız göç kodunda ----------------------------------------------------------------------------
    sayac = {}
    for kok, dizinler, dosyalar in os.walk(KOD):
        dizinler[:] = [d for d in dizinler if d not in (".git", "test", "testler", "__pycache__", "node_modules") and not d.startswith(".claude")]
        for f in dosyalar:
            if not f.endswith((".py", ".js", ".html", ".swift", ".command", ".json", ".sh", ".css")): continue
            try: s = open(os.path.join(kok, f), encoding="utf-8").read()
            except (OSError, UnicodeDecodeError): continue
            if "karar-grafi.sqlite" in s: sayac[os.path.relpath(os.path.join(kok, f), KOD)] = s.count("karar-grafi.sqlite")
    bak(f"kod: 'karar-grafi.sqlite' yalnız yapi.py göç işlevinde ({sayac})", list(sayac) == ["yapi.py"] and "karar-grafi.sqlite" in oku("yapi.py").split("def _kisi_es_gocu")[1].split("\ndef ")[0])
    bak("yapi.py: graf ve kayıt işlevleri yok (graf_yaz, _db, kayit_listesi, bugun_veri, soz_ekle, kapı işlevi)", not re.search(r"^def (graf_yaz|_db|kayit_listesi|bugun_veri|soz_ekle|" + DF + r"_acik)\b|^class " + DF.capitalize() + "Kapali", oku("yapi.py"), re.M))
finally:
    if rl: rl.terminate(); rl.wait(5)
    shutil.rmtree(T, ignore_errors=True)
print("\n" + ("hepsi geçti" if not hata else f"KALDI: {hata}")); sys.exit(1 if hata else 0)
