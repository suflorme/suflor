#!/usr/bin/env python3
# Kişi eş adları (yapi.py kisi_es_*): hatalı ya da İngilizce yazılmış kişi adı → doğru ad. v0.262.0'dan beri eşleme canli/kisi-es.json dosyasında (0600).
# Sınanan: ekle/sil/liste/oku/tablo, harf-boşluk-Türkçe karakter duyarsız anahtar, zincir, dosya izni, eski veritabanı tablosundan tek seferlik göç
# (dosya yokken, salt okunur), bozuk dosya, komut satırı. Kurgu adlarla.   PYTHONDONTWRITEBYTECODE=1 python3 test/kisi-es.py      (kaldı → çıkış 1)
import json, os, shutil, sqlite3, subprocess, sys, tempfile
sys.dont_write_bytecode = True; KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, KOD)
import yapi
hata = []
def bak(ad, k, ek=""):
    print(("✓ " if k else "✗ ") + ad + ("" if k or not ek else "\n" + ek))
    if not k: hata.append(ad)
T = tempfile.mkdtemp(prefix="suflor-kisies-"); C = os.path.join(T, "canli"); os.makedirs(C)
dosya = lambda d: os.path.join(d, "kisi-es.json")
try:
    # eşleme yokken boş
    bak("dosya yokken: oku/tablo/liste boş, dosya oluşmaz", yapi.kisi_es_oku(C) == {} and yapi.kisi_es_tablo(C) == {} and yapi.kisi_es_liste(C) == [] and not os.path.exists(dosya(C)))
    bak("eş ad ekle; boş ve aynı ad eklenmez", yapi.kisi_es_ekle(C, "Zed K", "Zeynep Kaya") == ("Zed K", "Zeynep Kaya") and yapi.kisi_es_ekle(C, "Johnny Orman", "Cahit Orman")
        and yapi.kisi_es_ekle(C, "", "X") is None and yapi.kisi_es_ekle(C, "X", "") is None and yapi.kisi_es_ekle(C, "zeynep kaya", "ZEYNEP KAYA") is None)
    bak("dosya kisi-es.json, izin 0600", os.path.isfile(dosya(C)) and oct(os.stat(dosya(C)).st_mode & 0o777) == "0o600")
    es = yapi.kisi_es_oku(C)
    bak("oku: anahtar → doğru ad", sorted(es.values()) == ["Cahit Orman", "Zeynep Kaya"] and es[yapi.kisi_anahtar("Zed K")] == "Zeynep Kaya")
    bak("anahtar harf, boşluk ve Türkçe karakter duyarsız", yapi.kisi_ad(es, "ZED   k") == "Zeynep Kaya" and yapi.kisi_ad(es, " johnny ORMAN ") == "Cahit Orman" and yapi.kisi_ad(es, "Başka Biri") == "Başka Biri"
        and yapi.kisi_anahtar("Şükrü  İlhan") == yapi.kisi_anahtar("sukru ilhan"))
    bak("kisi_ad: boş ad ve boş eşleme olduğu gibi döner", yapi.kisi_ad(es, "") == "" and yapi.kisi_ad({}, "Zed K") == "Zed K" and yapi.kisi_ad(None, "Zed K") == "Zed K")
    bak("zincir: doğru ad da eş adsa asıl adına bağlanır", yapi.kisi_es_ekle(C, "Zeynep K", "zed k") == ("Zeynep K", "Zeynep Kaya") and yapi.kisi_es_oku(C)[yapi.kisi_anahtar("Zeynep K")] == "Zeynep Kaya")
    bak("zincir: sonradan asıl adı değişince eskiler yeni adı gösterir", yapi.kisi_es_ekle(C, "Zeynep Kaya", "Zeynep Kaya Aras") and set(yapi.kisi_es_oku(C).values()) == {"Zeynep Kaya Aras", "Cahit Orman"})
    tab = yapi.kisi_es_tablo(C)
    bak("tablo: anahtar → {yanlis, dogru}, yanlış ad ilk yazıldığı gibi", tab[yapi.kisi_anahtar("Zed K")] == {"yanlis": "Zed K", "dogru": "Zeynep Kaya Aras"})
    bak("liste: (yanlış, doğru) çiftleri doğru ada göre sıralı", yapi.kisi_es_liste(C)[0][1] == "Cahit Orman" and ("Zed K", "Zeynep Kaya Aras") in yapi.kisi_es_liste(C))
    bak("sil: büyük/küçük harf duyarsız, olmayan 0, silinen listede yok", yapi.kisi_es_sil(C, "ZED K") == 1 and yapi.kisi_es_sil(C, "yok biri") == 0 and "Zed K" not in [a for a, _ in yapi.kisi_es_liste(C)])
    bak("sil sonrası dosya 0600 kalır", oct(os.stat(dosya(C)).st_mode & 0o777) == "0o600")
    # bozuk dosya
    C2 = os.path.join(T, "bozuk"); os.makedirs(C2); open(dosya(C2), "w").write("{bozuk")
    bak("bozuk dosya: çökmez, boş döner", yapi.kisi_es_oku(C2) == {} and yapi.kisi_es_liste(C2) == [])
    open(dosya(C2), "w").write(json.dumps({"a": {"yanlis": "A", "dogru": ""}, "b": "metin", "c": {"yanlis": "C", "dogru": "Cem"}}))
    bak("dosyada geçersiz girdiler süzülür (doğru adsız ya da sözlük olmayan)", yapi.kisi_es_oku(C2) == {"c": "Cem"})
    # eski veritabanından tek seferlik göç (dosya yokken): şema _kisi_es_gocu'daki sorgudan (anahtar, yanlis, dogru)
    C3 = os.path.join(T, "gocmen"); os.makedirs(C3); db = os.path.join(C3, "karar-grafi.sqlite")
    c = sqlite3.connect(db); c.execute("CREATE TABLE kisi_es (anahtar TEXT PRIMARY KEY, yanlis TEXT, dogru TEXT)")
    c.executemany("INSERT INTO kisi_es VALUES (?,?,?)", [(yapi.kisi_anahtar("Zed K"), "Zed K", "Zeynep Kaya"), (yapi.kisi_anahtar("Boş Ad"), "Boş Ad", ""), (yapi.kisi_anahtar("Sam Ket"), "Sam Ket", "Samet Kaya")]); c.commit(); c.close()
    ham0 = open(db, "rb").read()
    bak("göç: dosya yokken eski tablodan okunur (doğru adı boş olan satır alınmaz)", yapi.kisi_es_oku(C3) == {yapi.kisi_anahtar("Zed K"): "Zeynep Kaya", yapi.kisi_anahtar("Sam Ket"): "Samet Kaya"})
    bak("göç: kisi-es.json yazıldı (0600), eski veritabanına dokunulmadı", os.path.isfile(dosya(C3)) and oct(os.stat(dosya(C3)).st_mode & 0o777) == "0o600" and open(db, "rb").read() == ham0)
    c = sqlite3.connect(db); c.execute("DELETE FROM kisi_es"); c.commit(); c.close()
    bak("göç tek seferlik: dosya varken tablo bir daha okunmaz", len(yapi.kisi_es_oku(C3)) == 2)
    bak("göçten sonra ekle/sil dosyada çalışır", yapi.kisi_es_ekle(C3, "Ali V", "Ali Veli") and yapi.kisi_es_sil(C3, "Sam Ket") == 1 and sorted(yapi.kisi_es_oku(C3).values()) == ["Ali Veli", "Zeynep Kaya"])
    C4 = os.path.join(T, "bostablo"); os.makedirs(C4); c = sqlite3.connect(os.path.join(C4, "karar-grafi.sqlite")); c.execute("CREATE TABLE baska (x)"); c.commit(); c.close()
    bak("göç: veritabanında kisi_es tablosu yoksa boş döner, çökmez, dosya oluşmaz", yapi.kisi_es_oku(C4) == {} and not os.path.exists(dosya(C4)))
    # komut satırı (yalıtılmış canlı klasörü; gerçek ayar/aktarıcıya dokunmaz)
    T2 = os.path.join(T, "k2"); os.makedirs(os.path.join(T2, "uyg"))
    ay = os.path.join(T2, "ayar.json"); json.dump({"uygulama": os.path.join(T2, "uyg"), "proje": T2, "port": 8791}, open(ay, "w"))
    def tc(*a): return subprocess.run([sys.executable, "-B", os.path.join(KOD, "toplanti-claude.py"), "--dir", T2, *a], capture_output=True, text=True, timeout=60, env=dict(os.environ, SUFLOR_AYAR=ay, PYTHONDONTWRITEBYTECODE="1"))
    r = tc("kisi-es", "--ekle", "Zed K", "Zeynep Kaya"); bak("komut: --ekle", "eş ad eklendi" in r.stdout, r.stdout + r.stderr)
    r = tc("kisi-es"); bak("komut: liste", "Zed K → Zeynep Kaya" in r.stdout, r.stdout + r.stderr)
    r = tc("kisi-es", "--sil", "zed k"); bak("komut: --sil", "silindi: 1" in r.stdout and tc("kisi-es").stdout.strip() == "", r.stdout + r.stderr)
    r = tc("kisi-es", "--kuru"); bak("komut: kalkan --kuru/--uygula seçenekleri tanınmaz", r.returncode != 0)
    bak("yapi.py: kalkan işlevler yok (kisi_es_uygula, kisi_es_sozluk_ekle)", not hasattr(yapi, "kisi_es_uygula") and not hasattr(yapi, "kisi_es_sozluk_ekle"))
finally:
    shutil.rmtree(T, ignore_errors=True)
print(f"\n{'TAMAM' if not hata else 'KALDI: ' + str(len(hata))}")
sys.exit(1 if hata else 0)
