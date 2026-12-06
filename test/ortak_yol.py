# Testlerin kullandığı ortak modeller klasörü (6 Aralık): SUFLOR_TEST_ORTAK > gerçek ayarın "ortak"ı > eski varsayılan /Users/Shared/Suflor.
import json, os
def ortak():
    e = os.environ.get("SUFLOR_TEST_ORTAK")
    if e: return e
    try: o = json.load(open(os.path.expanduser("~/Library/Application Support/Suflor/ayar.json"), encoding="utf-8")).get("ortak")
    except Exception: o = None
    return os.path.expanduser(str(o)) if o else "/Users/Shared/Suflor"
ORTAK = ortak()
