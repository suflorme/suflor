#!/usr/bin/env python3
# Söküm 1 (v0.261.0): defter varsayılan kapalı (ayar `defter`, Ayarlar'da görünmez). Tek kapı yapi.defter_acik: okuyanlar boş, yazanlar DefterKapali;
# veritabanı silinmez; kişi eş adları açık kalır. Aktarıcı: /status defter false, yazan uçlar {ok: false, err: "kapalı"}, okuyan uçlar boş, e-posta takibi
# ayarı açık olsa da çalışmaz. Pano: menüde Kararlar ve işler / Ekip yok, komut penceresinde defter komutu yok, Bugün'de e-posta bölümü yok, son toplantılar
# Toplantılar'a bağlı. Asistan: kayıt araçları ve kayıt komutları kapalı, "projede tutuluyor" der. Hazırlıkta yazışma bulma posta.py ile sürer.
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/defter-kapali.py      (kaldı → çıkış 1)
AT = "\x40"  # e-posta biçimi kaynakta geçmesin (açık depo taraması)
import ast, datetime, json, os, shutil, subprocess, sys, tempfile, time, urllib.request
sys.dont_write_bytecode = True; KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(KOD, "test")); sys.path.insert(0, KOD)
os.environ.pop("SUFLOR_DEFTER", None)
import yapi; from bosport import bos_port; from pano_kaynak import pano_js
from ortak_yol import ORTAK as ORTAK_YOL
hata = []
def bak(ad, k):
    print(("✓ " if k else "✗ ") + ad)
    if not k: hata.append(ad)
def oku(p): return open(os.path.join(KOD, p), encoding="utf-8").read()
T = tempfile.mkdtemp(prefix="suflor-defterk-"); C = os.path.join(T, "canli"); os.makedirs(C); rl = None
bugun = datetime.date.today(); GUN = lambda n: (bugun + datetime.timedelta(days=n)).isoformat()
try:
    # --- 1. yapi.py kapısı ---------------------------------------------------------------------------------------------
    AY = os.path.join(T, "ayar.json"); os.environ["SUFLOR_AYAR"] = AY
    json.dump({"ad": "Ayşe Deneme"}, open(AY, "w")); bak("ayar dosyasında defter yok → kapalı", yapi.defter_acik() is False)
    json.dump({"ad": "Ayşe Deneme", "defter": True}, open(AY, "w")); time.sleep(0.01); os.utime(AY, (time.time() + 2, time.time() + 2))
    bak("ayar defter: true → açık", yapi.defter_acik() is True)
    D1 = GUN(-1) + "-1000-Butce"
    open(os.path.join(C, D1 + ".md"), "w", encoding="utf-8").write("# Canlı transkript — B\n\n| Saat | Konuşmacı | Metin | İşaret |\n|---|---|---|---|\n| 10:00:00 | Ayşe Deneme | merhaba | |\n")
    yapi.graf_yaz(C, {"baslik": "Bütçe", "tarih": GUN(-1), "maddeler": [{"baslik": "G", "ogeler": [{"tur": "karar", "metin": "Bütçe 120 bin", "netlik": "ortuk"},
                  {"tur": "is", "metin": "Tabloyu güncelle", "sahip": "Ayşe Deneme", "tarih": GUN(-2)}]}]}, D1 + ".md")
    yapi.kisi_es_ekle(C, "Aise D", "Ayşe Deneme")
    acik_v = yapi.bugun_veri(C, "Ayşe Deneme")
    bak("defter açıkken kayıtlar okunur (hazırlık)", len(acik_v["kendi"]) == 1 and len(acik_v["teyit"]) == 1)
    db = os.path.join(C, "karar-grafi.sqlite"); boy = os.path.getsize(db)
    json.dump({"ad": "Ayşe Deneme"}, open(AY, "w")); os.utime(AY, (time.time() + 4, time.time() + 4))
    bak("ayar silinince kapalı", yapi.defter_acik() is False)
    bv = yapi.bugun_veri(C, "Ayşe Deneme"); kl = yapi.kayit_listesi(C, "Ayşe Deneme")
    bak("okuyan: bugun_veri boş, kayit_listesi boş, sozler boş, graf_kisi boş", bv["kendi"] == [] and bv["teyit"] == [] and bv["son_karar"] is None and kl["kayitlar"] == []
        and yapi.sozler(C) == [] and yapi.graf_kisi(C, "Ayşe Deneme") == [] and yapi.onay_listesi(C) == [])
    kt = yapi.kapanis_turu(C, ["Ayşe Deneme"], "Ayşe Deneme")
    bak("kapanış turu boş → blok yok (boş '0 karar' cümlesi yok)", yapi.kapanis_blogu(kt) == "")
    g = yapi.guncellik(C, ["Ayşe Deneme"], "Ayşe Deneme", "Bütçe", "Gündem:\n- Bütçe durumu\n- Tedarikçi")
    gb = yapi.guncellik_blogu(g)
    bak("güncellik: davet gündemi kalır, kayıt adayı yok; blokta karar/iş satırı yok", [x["baslik"] for x in g["gundem"]] == ["Bütçe durumu", "Tedarikçi"] and not g["kararlar"]
        and "Tabloyu güncelle" not in gb and "120 bin" not in gb)
    def red(f):
        try: f(); return False
        except yapi.DefterKapali: return True
    bak("yazan: soz_ekle, graf_yaz, kayit_durum → DefterKapali", red(lambda: yapi.soz_ekle(C, "Ayşe", "Yeni iş metni")) and red(lambda: yapi.graf_yaz(C, {"maddeler": []}, D1 + ".md"))
        and yapi.kayit_durum(C, "s2", "yapildi") in (None, (None, None)))
    bak("eylem_esle / sozler_tasi / belge_onerileri zararsız boş", yapi.eylem_esle(C, [{"tur": "eposta", "id": "e1", "baslik": "x"}], "Ayşe") == 0 and yapi.sozler_tasi(C) == 0
        and yapi.belge_onerileri(C)["oneriler"] == [])
    bak("kişi eş adları defterden bağımsız (liste, ekle)", ("Aise D", "Ayşe Deneme") in yapi.kisi_es_liste(C) and yapi.kisi_es_ekle(C, "Aişe", "Ayşe Deneme"))
    bak("veritabanı silinmedi, taşınmadı", os.path.exists(db) and os.path.getsize(db) >= boy)
    # --- 2. aktarıcı ------------------------------------------------------------------------------------------------------
    PORT = bos_port(8799); U = f"http://127.0.0.1:{PORT}"
    json.dump({"durum": "ok", "olaylar": []}, open(os.path.join(T, "takvim.json"), "w"))
    json.dump({"alan": "Deneme", "ad": "Ayşe Deneme", "uygulama": T, "proje": T, "ortak": ORTAK_YOL, "port": PORT, "gelistirici": True, "konusma": False, "yerel_ses": False,
               "eposta_oku": True, "eposta_takip": True, "animsatici": True, "mutabakat": True}, open(AY, "w"))
    rl = subprocess.Popen([sys.executable, "relay.py", "--dir", C, "--port", str(PORT)], cwd=KOD, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_TEST_BASLAT="1", SUFLOR_AYAR=AY,
                          SUFLOR_TEST_ET_DONGU_YOK="1"), stdout=open(os.path.join(T, "relay.log"), "w"), stderr=subprocess.STDOUT)
    for _ in range(60):
        if os.path.exists(os.path.join(C, "kart-anahtari.txt")): break
        time.sleep(0.25)
    time.sleep(1); key = open(os.path.join(C, "kart-anahtari.txt")).read().strip()
    def al(yol, govde=None):
        r = urllib.request.Request(U + yol, data=json.dumps(govde).encode() if govde is not None else None, headers={"X-Suflor-Anahtar": key, "Content-Type": "application/json",
                                   "Origin": U, "Referer": U + "/"}, method="POST" if govde is not None else "GET")
        try: return json.load(urllib.request.urlopen(r, timeout=15))
        except urllib.error.HTTPError as e: return {"_kod": e.code}
    st = al("/status")
    bak("/status defter false; mutabakat ve anımsatıcı ayarı açık olsa da kapalı", st.get("defter") is False and st.get("mutabakat") is None
        and not ((st.get("animsatici") or {}).get("acik")))
    k = al("/kayitlar"); b = al("/bugun-veri")
    bak("okuyan uçlar boş: /kayitlar, /bugun-veri, /belge-oneri, /kapanis-turu", k.get("kayitlar") == [] and b.get("kendi") == [] and b.get("teyit") == []
        and (al("/belge-oneri").get("oneriler") or []) == [] and not al("/kapanis-turu").get("blok"))
    for yol, gv in (("/karar-onay", {"idler": ["k1"]}), ("/is-durum", {"id": "s2", "durum": "yapildi"}), ("/kayit-eylem", {"id": "s2", "eylem": "ertele", "vade": GUN(3)}),
                    ("/kayit-not", {"id": "s2", "metin": "not"}), ("/disa-aktar", {"bicim": "csv"}), ("/belge-oneri", {"islem": "reddet", "id": "o1"}), ("/mutabakat", {"islem": "calistir"}),
                    ("/is-kopya", {"islem": "ayri"}), ("/ortak", {"islem": "esitle"}), ("/eposta-onemli", {"islem": "yoksay", "id": "1"}), ("/proaktif", {"islem": "gordu"})):
        r = al(yol, gv); bak(f"yazan uç kapalı: {yol}", r == {"ok": False, "err": "kapalı"})
    e = al("/eposta-onemli")
    bak("e-posta takibi: ayarda eposta_takip ve eposta_oku açık olsa da çalışmaz", e.get("izin") is False and e.get("kapali") is True)
    ay = st.get("ayarlar") or {}
    dg = ay.get("deger") or {}
    bak("ayar defter AYAR_PANO'da (varsayılan kapalı), 'varsayılana dön' değiştirmez; eposta_takip varsayılan kapalı",
        '"defter": ("bool", False, None)' in oku("relay.py") and '"eposta_takip": ("bool", False, None)' in oku("relay.py") and "defter" not in (ay.get("varsayilan") or {"defter": 1}))
    with open(os.path.join(C, "karar-grafi.sqlite"), "rb") as f: bak("aktarıcı açıldıktan sonra da veritabanı yerinde", len(f.read(16)) == 16)
    # tc: yazan alt komutlar bir şey yazmaz, graf silmez
    E = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_AYAR=AY)
    r = subprocess.run([sys.executable, "-B", "toplanti-claude.py", "--dir", C, "--relay", U, "graf", "--hepsini-sil"], cwd=KOD, capture_output=True, text=True, timeout=60, env=E)
    bak("tc graf --hepsini-sil: defter kapalı, silmez", "defter kapalı" in r.stdout and os.path.exists(os.path.join(C, "karar-grafi.sqlite")))
    r = subprocess.run([sys.executable, "-B", "toplanti-claude.py", "--dir", C, "--relay", U, "soz", "ekle", "Rapor gönderecek", "--kim", "Can Örnek"], cwd=KOD, capture_output=True, text=True, timeout=60, env=E)
    bak("tc soz ekle: defter kapalı, yazmaz", "defter kapalı" in r.stdout and r.returncode == 0)
    r = subprocess.run([sys.executable, "-B", "toplanti-claude.py", "--dir", C, "--relay", U, "kapanis"], cwd=KOD, capture_output=True, text=True, timeout=60, env=E)
    bak("tc kapanis: kapalı denir", "defter kapalı" in r.stdout)
    # --- 3. hazırlıkta yazışma bulma (posta.py; e-posta takibi kapalı) -------------------------------------------------------
    src = oku("aktarici/brifing-ses.py"); agac = ast.parse(src); ns = {"time": time, "datetime": datetime, "AYAR": {"eposta_oku": True}}
    parca = [n for n in agac.body if (isinstance(n, ast.FunctionDef) and n.name == "_guncellik_epostalar") or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "GUNCELLIK_POSTA_GUN" for t in getattr(n.targets[0], "elts", [])))]
    exec(compile(ast.Module(body=parca, type_ignores=[]), "brifing-ses.py", "exec"), ns)
    simdi = datetime.datetime.now().astimezone()
    ns.update(et_view=lambda: {"ok": True, "izin": False, "kapali": True}, posta_acik=lambda: ns["AYAR"]["eposta_oku"] is True,
              POSTA={"durum": "ok", "iletiler": [{"t": (simdi - datetime.timedelta(days=1)).isoformat(), "ad": "Can Örnek", "adres": "can" + AT + "ornek.test", "konu": "Bütçe tablosu"},
                                                 {"t": (simdi - datetime.timedelta(days=40)).isoformat(), "ad": "Eski", "adres": "e" + AT + "ornek.test", "konu": "Eski konu"}]})
    ep = ns["_guncellik_epostalar"]()
    bak("hazırlık: takip kapalıyken posta.py iletilerinden son 14 günün konuları (eski ileti yok)", [x["konu"] for x in ep] == ["Bütçe tablosu"] and ep[0]["ad"] == "Can Örnek")
    g2 = yapi.guncellik(C, ["Can Örnek"], "Ayşe Deneme", "Bütçe", "Gündem:\n- Bütçe tablosu", epostalar=ep)
    bak("hazırlık: yazışma gündem maddesine bağlanır (defter kapalıyken de)", any(a.get("tur") == "eposta" for m in g2["gundem"] for a in m["adaylar"]))
    ns["AYAR"]["eposta_oku"] = False; bak("eposta_oku kapalıyken yazışma yok", ns["_guncellik_epostalar"]() == [])
    # --- 4. pano ve asistan (kaynak) ---------------------------------------------------------------------------------------
    js = pano_js()
    bak("pano: kenar çubuğunda Kararlar ve işler / Ekip yalnız s.defter ile", "+(s.defter?o('kayit'" in js and "L('Ekip')):'')" in js)
    bak("pano: git() ve bnCiz defter kapalıyken bu sayfalara gitmez (kısayol, komut, derin bağlantı)", "if((g==='kayit'||g==='ekip')&&last&&!last.defter)g='bugun'" in js and "if(!s.defter&&(bnGor==='kayit'||bnGor==='ekip'))" in js)
    bak("pano: komut penceresinde defter komutları süzülür", js.count("{df:1,") == 5 and "(!c.df||dfAcik())" in js)
    bak("pano: Bugün e-posta bölümü ve sayacı kapalı; son toplantılar Toplantılar'a bağlı", "function epBlok(){if(!dfAcik())return''" in js and "epV&&dfAcik()?" in js and "data-bn=tpac" in js and "a==='tpac'" in js)
    bak("pano: Ayarlar'da defter satırları gizli", "AY_DEFTER=new Set(['dis_defter','eposta_onem_duzeyi'" in js and "(dfAcik()||!AY_DEFTER.has(k))" in js)
    bk, nt, tl = oku("aktarici/bas-konus.py"), oku("aktarici/notlar.py"), oku("aktarici/talimat.py")
    bak("asistan: Konuş kayıt araçları (kayit_listele/kayit_tarihce) defter kapalıyken yok; istemde 'projede takip edilir'", "def konus_vt_araclar()" in bk and "konus_vt_araclar() if vt" in bk
        and "kararlar, işler ve görevler ilgili projede takip edilir" in bk)
    bak("asistan: kayıt komutları tek kapıda reddedilir, kural metni projeye yönlendirir; sesli iş ekleme kapalı", "if komut in DEFTER_KOMUTLARI and not defter_acik()" in nt and "KAYIT_KAPALI_KURAL" in nt
        and '_is_ayir(m) if "_is_ayir" in globals() and defter_acik()' in tl)
    bak("arka plan: anımsatıcı, iş kopyası, düşünme, mutabakat, ortak klasör, toplantı sonrası hatırlatma, e-posta takibi defterle kapanır",
        all("defter_acik()" in oku(f"aktarici/{m}.py") for m in ("animsatici", "is-kopya", "dusunme", "mutabakat", "ortak-klasor", "toplanti-sonrasi", "eposta-takip")))
    bak("arsiv-mcp: defter araçları kapalıyken listelenmez", "if not yapi.defter_acik(): ARACLAR = [a for a in ARACLAR if a[0] not in DEFTER_ARACLARI]" in oku("arsiv-mcp.py"))
finally:
    if rl: rl.terminate()
    shutil.rmtree(T, ignore_errors=True)
print("\n" + ("hepsi geçti" if not hata else f"KALDI: {hata}")); sys.exit(1 if hata else 0)
