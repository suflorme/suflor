// Worker konu eşleştirmesi (5 Aralık, #109/#110): aynı toplantının ikinci raporu, ilk konu arama dizinine girmeden gelse de yoruma gitmeli.
// Koşturma: node test/geri-bildirim-worker.mjs  (ağ yok; fetch sahte)
import { readFileSync } from "node:fs";
const kaynak = new URL("../sunucu/geri-bildirim-worker.js", import.meta.url);
const anahtar = readFileSync(kaynak, "utf8").match(/BETA_ANAHTAR\s*=\s*"([^"]+)"/)[1];
const W = (await import(kaynak.href)).default;
let hata = 0; const ok = (ad, k) => { console.log(`${k ? "✓" : "✗"} ${ad}`); if (!k) hata++; };
function sahte({ liste = [], arama = [] }) {
  const cagri = [];
  globalThis.fetch = async (url, o = {}) => {
    const u = String(url); cagri.push([o.method || "GET", u]);
    let j = {};
    if (u.includes("/search/issues")) j = { items: arama };
    else if (u.includes("/issues?state=open")) j = liste;
    else if (u.endsWith("/comments")) j = { id: 1 };
    else if (u.endsWith("/issues")) j = { number: 999 };
    return { ok: true, status: 200, json: async () => j };
  };
  return cagri;
}
const paket = { tur: "toplanti_sonu", toplanti_kimlik: "a21681ee0e42", kaynak: "aktarici", ortam: { kurulum: "ac8b39532246", kod: "0.255.2" }, toplanti: { sure_dk: 83, satir: 1114 } };
const gonder = () => W.fetch(new Request("https://x/", { method: "POST", headers: { "X-Suflor-Beta": anahtar }, body: JSON.stringify(paket) }), { GITHUB_TOKEN: "t", REPO: "o/r" }).then(r => r.json());
const ilk = { number: 109, body: "…\n<!-- parmak:toplanti-a21681ee0e42 -->" };

let c = sahte({ liste: [{ number: 108, body: "<!-- parmak:toplanti-ffffffffffff -->" }, ilk], arama: [] });
let r = await gonder();
ok("dizin boşken listeden bulur → yorum", r.ok && r.konu === 109 && r.yeni === false);
ok("listede bulunca aramaya gitmez", !c.some(([, u]) => u.includes("/search/")));
ok("liste etiketle süzülür", c.some(([, u]) => u.includes("labels=toplant")));

c = sahte({ liste: [], arama: [{ number: 50 }] });
r = await gonder();
ok("listede yoksa arama yedeği → yorum", r.ok && r.konu === 50 && r.yeni === false);

c = sahte({ liste: [{ number: 7, body: "parmak:toplanti-a21681ee0e42 düz metin, imza değil" }], arama: [] });
r = await gonder();
ok("imza yalnız HTML yorumunda sayılır → yeni konu", r.ok && r.yeni === true && r.konu === 999);

c = sahte({ liste: [{ number: 5, pull_request: {}, body: ilk.body }], arama: [] });
r = await gonder();
ok("çekme isteği konu sayılmaz", r.yeni === true);
process.exit(hata ? 1 : 0);
