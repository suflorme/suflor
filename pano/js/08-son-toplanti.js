// toplantı sonu: Claude özeti kaydedince (ozet-hazir) pano boşken son 7 günün en yeni 3 toplantısı — karar/iş/açık sayısı, kararlar, öneri, özeti aç
function gunTxt(at){const d=new Date(at),sa=String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')
  return goreliTarih(d)+' '+sa}  // v0.107.0 Mac tarih dili; tasarım sistemi: tek yardımcı (Bugün / Dün / 3 gün önce / 19 Eki) + saat
function cikti(c){const p=ciktiP(c);return p.length?` <span class=chip>${esc(p.join(' · '))}</span>`:''}
// 5 Kasım: iş sayısı tarihsiz işleri de söyler ("4 iş (2'si tarihsiz)"; tile'da "İş · 2'si tarihsiz"); iyelik eki sayının okunuşuna göre
function iyelik(n){n=+n||0;const b=n%10;return(b?{1:"'i",2:"'si",3:"'ü",4:"'ü",5:"'i",6:"'sı",7:"'si",8:"'i",9:"'u"}[b]:{0:"'ı",10:"'u",20:"'si",30:"'u",40:"'ı",50:"'si",60:"'ı",70:"'i",80:"'i",90:"'ı"}[n%100])||"'i"}
function isMetin(c,tile){const n=c.is||0,t=c.tarihsiz||0
  if(!t||t>n)return tile?L('İş'):L('{n} iş',{n})
  if(t===n)return tile?L('İş · hepsi tarihsiz'):L('{n} iş (hepsi tarihsiz)',{n})
  return tile?L("İş · {t}{ek} tarihsiz",{t,ek:iyelik(t)}):L("{n} iş ({t}{ek} tarihsiz)",{n,t,ek:iyelik(t)})}
// v0.117.0 (S136): toplantı yokken kutudan yazılan notlar — son 24 saat (aktarici/notlar.py); toplantıda gizli. ✕ notu siler.
function renderNotlar(s){const ls=s.notlar||[],sec=document.getElementById('nts');sec.hidden=!!s.aktif||!ls.length;if(sec.hidden)return
  document.getElementById('ntn').textContent=ls.length
  setH(document.getElementById('nt'),ls.map(x=>`<div class=nt><span class=z>${esc(gunTxt(x.at))}</span><span class=m>${esc(x.metin)}</span><button class="ib gh" data-not-sil="${esc(x.id)}" title="${L('Notu sil')}" aria-label="${L('Notu sil')}">${ic('x')}</button></div>`).join(''))}
document.getElementById('nt').addEventListener('click',async ev=>{const b=ev.target.closest('[data-not-sil]');if(!b)return;let r={};try{r=await j('/notlar',{method:'POST',body:JSON.stringify({sil:b.dataset.notSil})})}catch(e){}
  if(!r.ok)geciciDurum(L('Not silinemedi'),r.err||'');refresh()})
// Son toplantılar (30 Ekim): başlık + tek satır gri meta (Dün 14:30 · 4 karar · 10 iş · 4 açık); değerlendirme ve öneri yalnız satıra dokununca, Özeti aç orada; ⋯ dışarı aktar
const snAcik=new Set()
const ciktiS=c=>{c=c||{};return[['karar','{n} karar'],['is','{n} iş'],['acik','{n} açık konu']].filter(([k])=>c[k]>0).map(([k,m])=>L(m,{n:c[k]}))}  // 12 Aralık: Son toplantılar satırı ve Kapandı bölümü ("2 karar · 3 iş · 1 açık konu")
function ciktiP(c){c=c||{};return[['karar','{n} karar'],['is','{n} iş'],['acik','{n} açık']].filter(([k])=>c[k]>0).map(([k,m])=>k==='is'?isMetin(c):L(m,{n:c[k]}))}
function renderSon(s){const ls=(s.son_toplantilar||[]).slice(0,4),sec=document.getElementById('sns');sec.hidden=!!s.aktif||!ls.length;if(sec.hidden)return
  setH(document.getElementById('sn'),ls.map(r=>{const ac=snAcik.has(r.id),de=r.degerlendirme&&!/^(yok|-|—)\.?$/i.test(String(r.degerlendirme).trim())?r.degerlendirme:''
    const z=r===ls[0]&&r.harita
    return `<div class="sn${z?' sn-z':''}${ac?' acik':''}"><span class=eyi>${ic('chat')}</span><div class=t data-snac="${esc(r.id)}" title="${esc(r.ad||'')}"><div class=b>${esc(r.baslik||r.ad)}</div><div class=m>${esc([gunTxt(r.at),...ciktiP(r.cikti)].join(' · '))}</div>`
      +(ac?`<div class=snx>${de?`<div class=d>${esc(de)}</div>`:''}${r.oneri?`<div class=d><b>${L('Öneri')}:</b> ${esc(r.oneri)}</div>`:''}${(r.tazi||[]).length?`<div class=d><b>${esc(r.tazi_etiket||'Tazı')} · ${L('Tazı notu')}:</b><ul>${r.tazi.map(x=>`<li>${esc(x.satir)}</li>`).join('')}</ul></div>`:''}<div class=bt><button class=gh data-son="${esc(r.id)}">${L('Özeti aç')}</button></div></div>`:'')
      +`</div>${z?`<span class=snz><button class=pri data-son="${esc(r.id)}" data-tur=harita>${esc(sonTurAd(r))}</button><button class=gh data-son="${esc(r.id)}" data-tur=pdf title="${L('PDF dosyası hazırlar, Finder\'da gösterir')}">PDF</button></span>`:''}<span class=akw><button class="ib akd" data-aktar="sn:${esc(r.id)}" aria-haspopup=menu aria-expanded="${akAcik==='sn:'+r.id}" title="${r.gorsel==='karar_is'?L('Karar ve iş panosu, dışarı aktar'):L('Zihin haritası, dışarı aktar')}" aria-label="${r.gorsel==='karar_is'?L('Karar ve iş panosu, dışarı aktar'):L('Zihin haritası, dışarı aktar')}">${ic('dahasi')}</button>${akAcik==='sn:'+r.id?akMenu('sn:'+r.id,-1,r.harita?`<button class=aki data-son="${esc(r.id)}" data-tur=harita role=menuitem>${ic('harita',r.gorsel==='karar_is'?L('Karar ve iş panosu'):L('Zihin haritası'))}</button><button class=aki data-son="${esc(r.id)}" data-tur=pdf role=menuitem>${ic('belge',r.gorsel==='karar_is'?L('Panoyu PDF olarak hazırla'):L('Haritayı PDF olarak hazırla'))}</button><button class=aki data-son="${esc(r.id)}" data-tur=pdf data-posta=1 role=menuitem>${ic('posta',L('PDF, Mail taslağına ekli'))}</button><hr>`:''):''}</span></div>`}).join('')+soSatir(s))}
// 5 Kasım (panogor): Bugün'de son toplantı (Son toplantılar'ın ilk satırı, tekrarsız). En yeni kayıt, panosu/haritası varsa; toplantı bitince ertesi toplantıya kadar (kayıt 7 gün tutulur) görünür.
// Pano düğmesi tarayıcıda açar; PDF aktarıcıda hazırlanır (Chrome yazdırma), Finder'da seçili gösterilir ve dosya yolu panoya kopyalanır; Mail taslağı ayrı menüde, gönderme yok.
function sonTurAd(r){return r&&r.gorsel==='karar_is'?L('Karar ve iş panosu'):L('Zihin haritası')}
async function sonIs(id,tur,posta,dug){if(dug)dug.disabled=true;let r={};try{r=await j('/son-ac',{method:'POST',body:JSON.stringify({id,tur:tur||'',posta:!!posta})})}catch(e){}
  if(dug)dug.disabled=false
  if(!r.ok)geciciDurum(tur==='pdf'?L('PDF hazırlanamadı'):tur==='harita'?L('Zihin haritası açılamadı'):L('Özet açılamadı'),r.err||'')
  else if(tur==='pdf')geciciDurum(L('PDF hazır'),(r.ad||'')+(posta?'':' · '+L('Finder\'da gösterildi, dosya yolu panoda')),9000)
  return r}
// 3 Kasım (öğrenen sözlük): son toplantıların altında tek satır — son 7 günde öğrenilen biçim ve bekleyen aday (/status sozluk_ogrenme)
// Geçmiş sayfasında aynı bilgi sade satır (12 px, soluk): toplantı sonu öğrenen sözlüğün sayıları; ayrıntı sözlük onay kuyruğunda (döküm kontrolü / tc sozluk)
const gcSoSatir=s=>{const so=s.sozluk_ogrenme;return so&&(so.yeni||so.bekleyen)?`<p class=gcbilgi data-so=1>${esc(L('Sözlük: {n} yeni biçim öğrenildi, {m} aday bekliyor',{n:so.yeni||0,m:so.bekleyen||0}))}</p>`:''}
function soSatir(s){const so=s.sozluk_ogrenme;return so&&(so.yeni||so.bekleyen)?`<div class=m data-so=1>${esc(L('Sözlük: {n} yeni biçim öğrenildi, {m} aday bekliyor',{n:so.yeni||0,m:so.bekleyen||0}))}</div>`:''}
document.getElementById('sn').addEventListener('click',async ev=>{if(akTik(ev,renderSon))return;const b=ev.target.closest('[data-son]')
  if(!b){const a=ev.target.closest('[data-snac]');if(a&&!ev.target.closest('button')){const id=a.dataset.snac;if(snAcik.has(id))snAcik.delete(id);else snAcik.add(id);if(last)renderSon(last)}return}
  sonIs(b.dataset.son,b.dataset.tur||'',!!b.dataset.posta)})
// Bugün (toplantı yokken, 30 Ekim — kullanıcı onayladı: "sırada ne var, beni ne bekliyor, ne oldu"): başlık satırı (tarih + Bugün, Bugün | Bu hafta), sıradaki
// toplantı kartı (solda hazırlık şeridi — hafta görünümünün hazir/eksik/yok'u; saat, başlık, platform · kişi · hazırlık; Hazırlık / Başlat), altında tek satır
// "Sonra …". Bugün toplantı kalmadıysa ilk gelecek toplantı (Yarın 09:30): /takvim?hafta=0 (gerekirse 1), hazırlık da oradan. Claude izlerken gizli.
let bgHz=[],bgHzT=0,bgHzYuk=false,hzAc=null
async function bgHzYukle(zorla){if(bgHzYuk||(!zorla&&Date.now()-bgHzT<60000))return;bgHzYuk=true;bgHzT=Date.now()
  try{let ol=[];for(const h of [0,1]){const t=await j('/takvim?hafta='+h);ol=ol.concat((t.olaylar||[]).filter(o=>!o.gecmis&&!o.tum_gun&&o.baslatilir&&!o.paylasilan));if(ol.length>=3||!(t.en_cok>=1))break}
    if(JSON.stringify(ol)!==JSON.stringify(bgHz)){bgHz=ol;if(last){renderTakvim(last);renderBrifing(last)}}}catch(e){}
  bgHzYuk=false}
const HZW={hazir:'Hazır',eksik:'Eksik',yok:'Hazırlık yok'}
function hzDurum(o,s){const b=((s&&s.brifing)||{})[o.id]||{};return b.durum==='hazir'||o.hazirlik==='hazir'?'hazir':b.durum==='calisiyor'||b.durum==='hata'?'eksik':(o.hazirlik||'yok')}
function gunAd(o){const [y,m,d]=String(o.tarih||'').split('-').map(Number);if(!y)return'';const b=new Date();b.setHours(0,0,0,0);const g=Math.round((new Date(y,m-1,d)-b)/864e5)
  return g<=0?'':g===1?L('Yarın'):new Date(y,m-1,d).toLocaleDateString(L('tr-TR'),{weekday:'long'})}
// Hazırlık bağlantısı: hazırsa (ya da hazırlanıyor/hata) kartın altındaki brifingi açar-kapar; değilse brifingi başlatır (/brifing, hafta görünümündeki Hazırla ile aynı) ve açar
async function hazirlikTik(id,b){const o=tkBul(id);if(!o)return;const s=last||{},bd=((s.brifing||{})[id]||{}).durum
  if(hzAc===id)hzAc=null
  else if(bd||hzDurum(o,s)==='hazir')hzAc=id
  else{b.disabled=true;let r={};try{r=await j('/brifing',{method:'POST',body:JSON.stringify({olay:id})})}catch(e){}b.disabled=false
    if(!r.ok){geciciDurum(L('Brifing başlatılamadı'),r.err||'');return}hzAc=id;bgHzT=0}
  tkGor=id;if(last){renderTakvim(last);renderBrifing(last)}refresh()}
function renderTakvim(s){const sur=!!((s.oto_toplanti&&s.oto_toplanti.oturum)||(s.toplanti_oturum&&['aciliyor','calisiyor','bekliyor','izliyor'].includes(s.toplanti_oturum.durum))),t=s.takvim||{},ca=s.claude_age_s,izliyor=ca!=null&&ca<120,sec=document.getElementById('tks')
  // toplantı sürerken büyük kart yok: durum cümlesindeki Başlat yalnız formu açar
  const top=!!s.aktif,form=!document.getElementById('tkf').hidden
  if(top&&!hfOnceTop){if(hfAcik)hfAc(false);if(stAcik)stAc(false)}hfOnceTop=top  // toplantı başlayınca hafta görünümü kapanır (Şimdi bölümü görünsün)
  // 3 Kasım (ardışık toplantı): takvim ve Başlat yalnız canlı toplantıda gizli — bitiyor/bitti'de ve Claude toplantı sonunu yaparken (izliyor) görünür
  sec.hidden=top&&!form
  ;['tk','tkh','tkalt'].forEach(i=>document.getElementById(i).style.display=top?'none':'');sonCiz(s,top);if(top)return
  bgHzYukle()
  tkOlaylar=t.olaylar||[];const h=document.getElementById('tkh'),loc=L('tr-TR'),nw=new Date()
  h.textContent=!t.uygulama?L('Takvim bağlı değil — toplantıyı elle başlatabilirsin.'):t.durum==='izin_yok'?L('Takvim izni yok — Sistem Ayarları → Gizlilik ve Güvenlik → Takvimler → Suflor Takvim.'):t.durum==='bekliyor'?L('takvim okunuyor…'):(t.durum&&t.durum!=='ok'?L(t.hata||t.durum):'')
  setH(document.getElementById('tktr'),esc(nw.toLocaleDateString(loc,{weekday:'long'})+', '+nw.toLocaleDateString(loc,{day:'numeric',month:'long'})))
  const hz=Object.fromEntries(bgHz.map(x=>[x.id,x])),bid=new Set(tkOlaylar.map(x=>x.id)),an=Date.now()
  tkListe=[...tkOlaylar.map(x=>Object.assign({},hz[x.id],x)),...bgHz.filter(x=>!bid.has(x.id)&&!x.reddettin&&+new Date(x.baslangic)>an).map(x=>Object.assign({},x,{dk:Math.round((+new Date(x.baslangic)-an)/6e4)}))]
  if(!tkListe.some(x=>x.id===tkGor))tkGor=tkListe.length?tkListe[0].id:null
  const o=tkListe.find(x=>x.id===tkGor),ilk=o&&o===tkListe[0];let html
  if(o){const hd=hzDurum(o,s),bd=((s.brifing||{})[o.id]||{}).durum,gn=gunAd(o),ks=o.kisi_sayisi||(o.katilimcilar||[]).length,ac=hzAc===o.id
    const e=[o.suruyor?L('Şimdi'):gn||(ilk?L('Sıradaki'):L('Bugün')),`${o.saat}–${o.bitis_saat}`,!o.suruyor&&!gn&&o.dk>0&&o.dk<=60?L('{n} dk sonra',{n:o.dk}):''].filter(Boolean).join(' · ')
    const alt=[o.platform?`<span class=pl>${ic('video')}${esc(PL[o.platform]||o.platform)}</span>`:'',ks?esc(L('{n} kişi',{n:ks})):'',o.ben_duzenleyen?esc(L('düzenleyen sen')):'',o.reddettin?esc(L('daveti reddettin')):'',`<span class="hzw hz-${esc(hd)}">${esc(L(HZW[hd]||HZW.yok))}</span>`].filter(Boolean).join('<i class=nk>·</i>')
    const hzl=bd==='calisiyor'?L('Hazırlanıyor…'):hd==='hazir'||bd==='hata'?L('Hazırlık'):L('Hazırla')
    html=`<div class="sira hz-${esc(hd)}" data-sec="${esc(o.id)}"><div class=t><div class=e>${esc(e)}</div><div class=b title="${esc(o.baslik||'')}">${esc(o.baslik||L('(başlıksız)'))}</div><div class=sp>${alt}</div></div><div class=ss><button class="gh lnk" data-hz="${esc(o.id)}" aria-expanded="${ac}" title="${L('{asistan} geçmiş görüşmelere, açık sorulara ve belgelere bakıp kısa bir brifing hazırlar.')}">${esc(hzl)}</button><button class=pri data-bas="${esc(o.id)}">${L(sur&&o.suruyor?'Toplantı sürüyor':'Başlat')}</button></div></div>`
    const dig=tkListe.filter(x=>x!==o).slice(0,2)
    if(dig.length)html+=`<div class=sonra><span>${L(ilk?'Sonra':'Diğer')}</span> ${dig.map(x=>{const g=gunAd(x);return`<button type=button class=lnk data-sec="${esc(x.id)}" title="${esc(x.baslik||'')}">${esc((g?g+' ':'')+x.saat+' '+(x.baslik||''))}</button>`}).join('<i class=nk>·</i>')}</div>`}
  else html=`<div class="sira bos"><div class=t><div class=b>${L('Takvimde yakın toplantı yok')}</div></div><div class=ss><button class=pri data-bas="">${L(sur?'Toplantı sürüyor':'Toplantı başlat')}</button></div></div>`
  setH(document.getElementById('tk'),html)
  document.getElementById('tke').hidden=!o}
// panodan güncelleme düğmesi; aktarıcı yeni sürümle kalkınca pano kendini yeniler
let ilkSurum=null
function guncellemeCiz(s){const g=s.guncelleme||{},b=document.getElementById('gun')
  if(!ilkSurum)ilkSurum=s.surum;else if(s.surum&&s.surum!==ilkSurum){try{sessionStorage.setItem("guncellendi",JSON.stringify({v:s.surum,t:Date.now()}))}catch(e){};location.reload();return}
  const goster=g.durum==="calisiyor"||g.durum==="hata"||(g.durum==="var"&&!s.aktif);b.hidden=!goster;if(!goster)return
  b.className=g.durum==="var"?"pri":"";b.disabled=g.durum==="calisiyor";b.title=g.durum==="hata"?(g.hata||""):""
  if(b.dataset.onay&&g.durum==="var")return;b.textContent=g.durum==="var"?L(g.acil?"Önemli güncelleme":"Güncelle"):g.durum==="calisiyor"?L("Güncelleniyor…"):L("Güncelleme başarısız — yeniden dene");if(g.durum==="var")b.title=L(g.acil?"Güvenlik ya da kurulum düzeltmesi — toplantı yokken güncelle":"Yeni sürüm hazır")}
// ilk tıklama onay ister (5 sn), ikincisi günceller — tarayıcının onay penceresi yerine
document.getElementById('gun').onclick=async ev=>{const b=ev.currentTarget
  if(!b.dataset.onay){b.dataset.onay="1";b.textContent=L("Onayla — birkaç saniye kesilir");setTimeout(()=>{delete b.dataset.onay;if(last)guncellemeCiz(last)},5000);return}
  delete b.dataset.onay;b.disabled=true;b.textContent=L("Güncelleniyor…");let r={};try{r=await j('/guncelle',{method:'POST',body:"{}"})}catch(e){}
  if(!r.ok){b.disabled=false;b.textContent=L("Güncelleme başarısız — yeniden dene");geciciDurum(L("Güncellenemedi"),r.err||"")}}
const TOS_D={aciliyor:"açılıyor…",calisiyor:"çalışıyor",izliyor:"toplantıyı izliyor",bekliyor:"cevabını bekliyor",kapali:"kapandı",hata:"durdu",terminalde:"Terminal'de"}
// v0.115.0 (kullanıcı, 22 Ekim: Claude'un ne yaptığı görünmüyordu): tek satır canlı durum — panoda, mini panoda ve Mac panelinde aynı
function tosSatir(o){if(!o)return"";if((o.izinler||[]).length)return L("{asistan} iznini bekliyor")
  if(o.durum==="aciliyor")return L("{asistan} açılıyor…");if(o.durum==="izliyor")return L("{asistan} şu an: toplantıyı izliyor")
  if(o.durum!=="calisiyor")return"";const e=o.etkinlik,sn=e?e.sn:o.sn
  return (e?L("{asistan} şu an: {m}…",{m:e.metin}):L("{asistan} şu an: düşünüyor…"))+(sn>=15?" · "+L("{n} sn",{n:sn}):"")}
// v0.115.0: arka plandaki oturumun araç izni ayrı kart değil — Claude bölümünde ve mini panoda Onayla / Reddet (/eylem-karar, anahtarlı)
function tosIzinHtml(o){return (o.izinler||[]).map(x=>`<div class=tiz><div class=d>${esc(x.metin)}</div><div class=tsc><button class=pri data-tiz="${esc(x.id)}" data-d=onaylandi>${esc(L("Onayla"))}</button><button class=gh data-tiz="${esc(x.id)}" data-d=reddedildi>${esc(L("Reddet"))}</button></div></div>`).join('')}
function tosMd(t){return esc(t).replace(/\*\*([^*\n]+)\*\*/g,'<b>$1</b>').replace(/`([^`\n]+)`/g,'<code>$1</code>')}
// 12 Aralık (plan Aşama 4): toplantı oturumu artık ileti günlüğü değil, küçük durum kartı (#tsk) — tek satır durum, araç izni (Onayla/Reddet),
// seçenekli soru, hata; Durdur · Terminal'de göster · Kapat. Toplantı sonu soru sormaz; kart oturum çalışırken ya da izin/soru beklerken görünür.
// Kutudaki yazı yalnız canlı toplantıda oturuma gider (aktarıcı /girdi); toplantı dışında normal sohbet.
function renderOturum(s){const o=s.toplanti_oturum,sec=document.getElementById('tsk'),ta=document.getElementById('n');if(!sec)return
  const iz=(o&&o.izinler)||[],sor=o&&o.soru&&o.soru.secenek?o.soru:null,canli=o&&["aciliyor","calisiyor","bekliyor","izliyor"].includes(o.durum)
  sec.hidden=!o||!(iz.length||sor||o.durum==="hata"||(canli&&(s.aktif||o.durum!=="izliyor")))
  const cevap=!!(o&&s.aktif&&(o.durum==="bekliyor"||sor))
  if(ta){if(cevap)ta.dataset.cevap=1;else delete ta.dataset.cevap;ta.placeholder=cevap?L("Cevabını yaz"):yazIpucu(document)}
  if(sec.hidden)return
  document.getElementById('tosd').textContent=L(TOS_D[o.durum]||o.durum)+(o.konu?" · "+o.konu:"")
  document.getElementById('tosx').hidden=o.durum!=="calisiyor";{const k=document.getElementById('tosk');k.hidden=!canli;if(!canli){k.dataset.emin="";k.textContent=L("Kapat")}}document.getElementById('tost').hidden=!(o.terminal&&o.durum!=="terminalde")
  {const t=tosSatir(o),l=document.getElementById('tol');l.hidden=!t;l.textContent=t;l.title=t;l.classList.toggle('iz',!!iz.length)
   const z=document.getElementById('tiz'),zs=iz.map(x=>x.id).join();if(z.dataset.sig!==zs){z.dataset.sig=zs;setH(z,tosIzinHtml(o))}
   const q=document.getElementById('tsq'),qs=sor?sor.i+'|'+sor.secenek.join('|'):'';if(q.dataset.sig!==qs){q.dataset.sig=qs;setH(q,sor?`<div class=d>${tosMd(String(sor.metin||'').slice(-400))}</div>${tosSecHtml(sor)}`:'')}}
  const b=document.getElementById('tob');b.className='tob'+(o.durum==="hata"?' er':'');b.textContent=o.durum==="hata"?(o.hata||L("Oturum kapandı")):""}
document.getElementById('tosx').onclick=async ev=>{ev.currentTarget.disabled=true;try{await fetch('/toplanti-oturum',{method:'POST',body:JSON.stringify({islem:"durdur"})})}catch(e){}ev.currentTarget.disabled=false;refresh()}
document.getElementById('tost').onclick=async ev=>{ev.currentTarget.disabled=true;try{const r=await (await fetch('/toplanti-oturum',{method:'POST',body:JSON.stringify({islem:"terminal"})})).json();if(!r.ok)geciciDurum(r.err||L("Açılamadı"),"",6000)}catch(e){}ev.currentTarget.disabled=false;refresh()}
// Kapat iki adımlı (onay penceresi Mac penceresinde açılmayabilir): ilk basış "Emin misin?", 4 sn içinde ikinci basış kapatır
document.getElementById('tosk').onclick=async ev=>{const b=ev.currentTarget
  if(!b.dataset.emin){b.dataset.emin="1";b.textContent=L("Emin misin? Kapat");setTimeout(()=>{if(b.dataset.emin){b.dataset.emin="";b.textContent=L("Kapat")}},4000);return}
  b.dataset.emin="";b.disabled=true;b.textContent=L("Kapat");try{await fetch('/toplanti-oturum',{method:'POST',body:JSON.stringify({islem:"kapat"})})}catch(e){}b.disabled=false;refresh()}
// ---- "Rapor hazır" kartı (12 Aralık, plan Aşama 4): toplantı sonu tek tur — başlık, tek cümle, tahmin edilen proje (tek tıkla değişir), Projeye gönder,
// Raporu aç, Takip e-postası taslağı, hızlı eylem düğmeleri. Bugün'ün en üstünde (bnCiz) ve mini panoda kısa hâli. Hiçbir şey kendiliğinden gönderilmez.
const RP_TIP={eposta:'E-posta taslağı',toplanti:'Toplantı ayarla',belge:'Belgeyi gönder'},rpBek=new Set()
const rpB=(tur,kisa)=>kisa?(tur==='ana'?'pri':'gh'):`b-${tur} b-k b${tur==='iki'?'':' '+tur}`  // mini panoda panel düğmeleri (pri/gh), pano sayfalarında tasarım sistemi düğmesi (.b-ana mürekkep)
function rpHizli(id,x,kisa,yalnizTur){const bit=x.durum==='acildi',ad=L(RP_TIP[x.tip]||'Aç')  // yalnizTur: Toplantılar sayfasında iş metni satırda zaten yazılı
  return `<button type=button class="${rpB('sade',kisa)} rpHz${bit?' bitti':''}" data-rp=eylem data-id="${esc(id)}" data-i="${x.i}" title="${esc(x.metin+(x.kime?' · '+x.kime:''))}"${rpBek.has(id+':'+x.i)?' disabled':''}>${bit?ic('check'):''}<span>${esc(ad)}${yalnizTur?'':': '+esc(x.metin)}</span></button>`}
function rpKart(r,kisa){if(!r)return''
  const id=r.id,ds=r.disa||{},gon=ds.durum==='gonderildi',pr=r.proje&&r.proje.ad||'',ps=r.projeler||[],gz=!!r.gizli
  const sec=ps.length?`<select class=rpSec data-rp=proje data-id="${esc(id)}" aria-label="${esc(L('Proje'))}"${gz?' disabled':''}><option value=""${pr?'':' selected'}>${esc(L('Proje seç…'))}</option>${ps.map(p=>`<option${p===pr?' selected':''}>${esc(p)}</option>`).join('')}</select>`:''
  const yol=gz?`<p class=rpNot>${esc(L('Gizli toplantı: rapor projeye gönderilmez, taslak açılmaz.'))}</p>`
    :!ps.length?`<p class=rpNot>${esc(L('Raporu bir projeye göndermek için önce proje ekle: Ayarlar → Kayıt ve ekip → Rapor projeleri.'))} <button type=button class=bag data-rp=ayar>${esc(L('Ayarlara git'))}</button></p>`:''
  const gd=gon?`<span class=rpGon>${ic('check')}${esc(rpGonMetin(ds,pr))}</span>`:''
  const dug=(gz||!ps.length?'':`<button type=button class="${rpB(gon?'iki':'ana',kisa)}" data-rp=gonder data-id="${esc(id)}"${pr&&!rpBek.has(id+':g')?'':' disabled'}>${esc(gon?L('Yeniden gönder'):L('Projeye gönder'))}</button>`)
    +`<button type=button class="${rpB('sade',kisa)}" data-rp=ac data-id="${esc(id)}">${esc(L('Raporu aç'))}</button>`
    +(gz?'':`<button type=button class="${rpB('sade',kisa)}" data-rp=takip data-id="${esc(id)}"${rpBek.has(id+':t')?' disabled':''}>${(r.takip||{}).durum==='acildi'?ic('check'):''}${esc(L('Takip e-postası taslağı'))}</button>`)
  const hz=gz?'':(r.hizli||[]).map(x=>rpHizli(id,x,kisa)).join('')
  if(kisa)return `<div class=rpUst><b>${esc(L('Rapor hazır'))}</b><button type=button class="${rpB('sade',kisa)} rpX" data-rp=kapat data-id="${esc(id)}" aria-label="${esc(L('Kapat'))}" title="${esc(L('Kapat'))}">${ic('x')}</button></div><div class=rpBas>${esc(r.baslik||'')}</div>`
    +(gz?yol:`<div class=rpPr>${sec||''}${gd}</div>`+(ps.length?'':yol)+rpMadde(r))+`<div class=rpDug>${dug}</div>${hz?`<div class=rpHzl>${hz}</div>`:''}`
  // 12 Aralık (yeni pano tasarımı, "Toplantı kapandı"): oluk künyesinde ✓ Kapandı + saat; serif başlık ve tek cümle; mono sayım (Son toplantılar kaydından); Proje seçici + "{asistan} önerdi"
  // (tahmin gerekçesi title'da); tek dolu düğme Projeye gönder, Raporu aç ve Takip e-postası taslağı eşit ikincil; Hızlı işler tam satır düğme (simge · tür · metin · kime · Taslağı aç ›)
  const sk=((last||{}).son_toplantilar||[]).find(x=>x.id===id||tpDos(x.dosya)===id),cs=r.cikti?ciktiS(r.cikti):sk&&sk.cikti?ciktiS(sk.cikti):(r.is?[L('{n} iş',{n:r.is})]:[])
  const kt=r.kuruldu?new Date(r.kuruldu):null,ks=kt&&!isNaN(kt)?String(kt.getHours()).padStart(2,'0')+':'+String(kt.getMinutes()).padStart(2,'0'):'',bm=/^\d{4}-\d\d-\d\d-(\d\d)(\d\d)-/.exec(id||'')
  // başlangıç toplantı kimliğinden (YYYY-AA-GG-SSDD-…), bitiş yaklaşık rapor saati (rapor toplantı bitince kurulur); süre ancak ikisi aynı gündeyse
  const bdk=bm?+bm[1]*60+ +bm[2]:null,kdk=kt&&!isNaN(kt)?kt.getHours()*60+kt.getMinutes():null,sure=bdk!=null&&kdk!=null&&kdk>=bdk&&String(id).slice(0,10)===[kt.getFullYear(),String(kt.getMonth()+1).padStart(2,'0'),String(kt.getDate()).padStart(2,'0')].join('-')?kdk-bdk:null
  const on=pr&&r.proje&&!r.proje.elle?`<span class=rpNeden title="${esc(r.proje.neden?L('tahmin: {n}',{n:r.proje.neden}):'')}">${esc(L('{ad} önerdi',{ad:asGor((last||{}).konus)}))}</span>`:''
  const dug2=(gz||!ps.length?'':`<button type=button class="${rpB(gon?'iki':'ana',kisa)}" data-rp=gonder data-id="${esc(id)}"${pr&&!rpBek.has(id+':g')?'':' disabled'}>${esc(gon?L('Yeniden gönder'):L('Projeye gönder'))}</button>`)
    +`<button type=button class="${rpB('iki',kisa)}" data-rp=ac data-id="${esc(id)}">${esc(L('Raporu aç'))}</button>`
    +(gz?'':`<button type=button class="${rpB('iki',kisa)}" data-rp=takip data-id="${esc(id)}"${rpBek.has(id+':t')?' disabled':''}>${(r.takip||{}).durum==='acildi'?ic('check'):''}${esc(L('Takip e-postası taslağı'))}</button>`)
  const hs=gz?'':(r.hizli||[]).map(x=>rpHizSatir(id,x)).join('')
  return `<section class="bolum bol rpk" aria-label="${esc(L('Toplantı kapandı'))}"><div class=kunye><div class=rpEt>${ic('check')}${esc(L('Kapandı'))}</div>${ks?`<div class="saat-b mono">${esc(bm&&sure&&bm[1]+':'+bm[2]!==ks?bm[1]+':'+bm[2]+'–'+ks:ks)}</div>`:''}${sure?`<div class=saat-k>${esc(bnSureY(sure))}</div>`:''}</div>`
    +`<div class=icb><div class=rpUst><h2 class=rpBas>${esc(r.baslik||'')}</h2><button type=button class="b-sade b-k b sade rpX" data-rp=kapat data-id="${esc(id)}" aria-label="${esc(L('Kapat'))}" title="${esc(L('Kapat'))}">${ic('x')}</button></div>${r.cumle?`<p class=rpCumle>${esc(r.cumle)}</p>`:''}${cs.length?`<p class="rpSay mono">${esc(cs.join(' · '))}</p>`:''}`
    +(gz||!ps.length?yol:`<div class=rpPr><span class=rpEt2>${esc(L('Proje'))}</span>${sec}${on}${gd}</div>`+rpMadde(r))
    +`<div class=rpDug>${dug2}</div></div>${hs?`<div class="kunye rpHk">${esc(L('Hızlı işler'))}</div><div class="icb rpHk"><div class=rpHzl>${hs}</div><p class=rpNot2>${esc(L('Hepsi taslak açar; sen göndermeden hiçbir şey gitmez.'))}</p></div>`:''}</section>`}
const RP_GIT={eposta:'Taslağı aç',toplanti:'Daveti aç',belge:'Belgeyi aç'},RP_IC={eposta:'posta',toplanti:'takvim',belge:'belge'}
// S353 (16 Aralık): madde başına proje — kartta yalnız ana projeden farklı etiketli madde varsa tek satır dağılım; değiştirme Toplantılar sayfasında maddenin etiketinde
// "Projelerim dışı" (dis): yalnız kullanıcı seçer; madde hiçbir projeye gitmez, Suflor'un raporunda kalır. Seçicide değer '__dis__' → uca {dis: true}
const rpMdAd=d=>d.dis?L('Projelerim dışı'):d.ad||L('projesiz'),rpMdSatir=m=>(m.dagilim||[]).map(d=>L('{p}: {n} madde',{p:rpMdAd(d),n:d.n})).join(' · ')
function rpMadde(r){const m=r&&!r.gizli&&r.maddeler;if(!m||!(m.diger||m.dis))return''
  const ls=rpMdSatir(m)
  return`<p class=rpMd>${esc(ls)}. ${esc(L('Değiştirmek için raporda maddeye tıkla.'))}</p>`}
function rpGonMetin(ds,pr){const ik=(ds.ikincil||[]).map(x=>L('{p}: {n} madde',{p:x.proje,n:x.madde}))
  return ik.length?L('Gönderildi → {p} tam rapor · {x}',{p:ds.proje||pr,x:ik.join(' · ')}):L('Gönderildi → {p}',{p:ds.proje||pr})}
function rpGonMsj(r){if(!r.ok)return''
  const ik=(r.ikincil||[]).map(x=>L('{p}: {n} madde',{p:x.proje,n:x.madde})),hata=(r.ikincil_hata||[]).map(x=>L('{p} yazılamadı: {e}',{p:x.proje,e:x.err}))
  return(ik.length?L('Rapor gönderildi: {p} tam rapor · {x}',{p:r.proje,x:ik.join(' · ')}):L('Rapor projeye gönderildi: {p}',{p:r.proje}))+(hata.length?' · '+hata.join(' · '):'')
    +(r.dis?' · '+(r.dis_dokum?L('{n} madde projelerim dışı: rapora girmedi (döküm tam gitti)',{n:r.dis}):L('{n} madde projelerim dışı: rapora girmedi',{n:r.dis})):'')}
function rpHizSatir(id,x){const bit=x.durum==='acildi'
  return `<button type=button class="rpHz${bit?' bitti':''}" data-rp=eylem data-id="${esc(id)}" data-i="${x.i}" title="${esc(x.metin+(x.kime?' · '+x.kime:''))}"${rpBek.has(id+':'+x.i)?' disabled':''}>${ic(RP_IC[x.tip]||'liste')}<span class=tur>${esc(L(RP_TIP[x.tip]||'Aç'))}</span><span class=mt>${esc(x.metin)}${x.kime?` <small>· ${esc(x.kime)}</small>`:''}</span><span class=git>${bit?ic('check')+esc(L('Açıldı')):esc(L(RP_GIT[x.tip]||'Aç'))+ic('ileri')}</span></button>`}
async function rpIslem(b,d){const a=b.dataset.rp,id=b.dataset.id;let r={},msj=''
  if(a==='ayar'){if(typeof git==='function')git('ayar');return}
  if(a==='ac'){if(d!==document){try{await j('/toplantilar/islem',{method:'POST',body:JSON.stringify({id,islem:'ac'})})}catch(e){}return}git('toplantilar',{id});return}
  const k=a==='gonder'?id+':g':a==='takip'?id+':t':a==='eylem'?id+':'+b.dataset.i:'';if(k){rpBek.add(k);b.disabled=true}
  try{if(a==='gonder'){r=await j('/toplantilar/gonder',{method:'POST',body:JSON.stringify({id})});msj=rpGonMsj(r)}
    else if(a==='madde'){const dis=b.value==='__dis__';r=await j('/toplantilar/islem',{method:'POST',body:JSON.stringify({id,islem:'madde',grup:b.dataset.g,i:+b.dataset.i,proje:dis?'':b.value,dis})});msj=r.ok?L('Madde: {p}',{p:r.dis?L('Projelerim dışı'):r.proje||L('projesiz')}):''}
    else if(a==='proje'){r=await j('/toplantilar/islem',{method:'POST',body:JSON.stringify({id,islem:'proje',proje:b.value})});msj=r.ok?(b.value?L('Proje: {p}',{p:b.value}):L('Proje seçimi kaldırıldı')):''}
    else if(a==='takip'||a==='kapat')r=await j('/toplantilar/islem',{method:'POST',body:JSON.stringify({id,islem:a})})
    else if(a==='eylem')r=await j('/toplantilar/islem',{method:'POST',body:JSON.stringify({id,islem:'eylem',i:+b.dataset.i})})
  }catch(e){r={ok:false,err:L('Aktarıcıya ulaşılamadı')}}
  if(k)rpBek.delete(k);if(!r.ok)geciciDurum(r.err||L('Yapılamadı'),'',7000);else if(msj||r.mesaj)geciciDurum(msj||r.mesaj,'',6000)
  if(typeof TOP!=='undefined'&&TOP.tazele)TOP.tazele(id);refresh()}
function rpBagla(d){d.addEventListener('click',ev=>{const b=ev.target.closest('button[data-rp]');if(b&&!b.disabled)rpIslem(b,d)});d.addEventListener('change',ev=>{const b=ev.target.closest('select[data-rp]');if(b)rpIslem(b,d)})}
rpBagla(document)
function rpMini(d,s){const e=d.getElementById('mrp');if(!e)return;const r=!toplantidaMi(s)&&s.rapor_son;e.hidden=!r;if(!r){e.dataset.h='';return}const h=rpKart(r,true);if(e.dataset.h!==h){e.dataset.h=h;setH(e,h)}}
// mini panodan "Raporu aç": aktarıcı rapor_ac'ı yayınlar; pano penceresi o toplantıyı bir kez açar
let rpAcT=0
function rpAcDinle(s){const a=s.rapor_ac;if(!a||!a.t||a.t<=rpAcT)return;rpAcT=a.t;if(Date.now()/1000-a.t<60)git('toplantilar',{id:a.id})}
// v0.112.0: Claude'un seçim sorusu ([[seç: …]]) — düğmeler panoda ve mini panoda; basınca seçim oturuma gider
function tosSecHtml(q){return `<div class=tsc>${q.secenek.map(x=>`<button class=gh data-tsec="${esc(x)}" data-ti="${q.i}">${esc(x)}</button>`).join('')}</div>`}
function tosSecBagla(d){d.addEventListener('click',async ev=>{const z=ev.target.closest('button[data-tiz]');if(z){z.closest('.tsc').querySelectorAll('button').forEach(x=>x.disabled=true);eylemKarar(z.dataset.tiz,z.dataset.d);return}
  const b=ev.target.closest('button[data-tsec]');if(!b)return;b.closest('.tsc').querySelectorAll('button').forEach(x=>x.disabled=true)
  let r={};try{r=await (await fetch('/toplanti-oturum',{method:'POST',body:JSON.stringify({islem:"sec",i:+b.dataset.ti,secim:b.dataset.tsec})})).json()}catch(e){}
  if(!r.ok){geciciDurum(r.err||L("gönderilemedi"),"",5000);b.closest('.tsc').querySelectorAll('button').forEach(x=>x.disabled=false)}refresh()})}
tosSecBagla(document)
// mini pano (ve Mac paneli): açık soru — son ileti, varsa seçenek düğmeleri; cevap mini kutudan da yazılır
function miniOturum(d,s){const e=d.getElementById("mto"),o=s.toplanti_oturum,q=o&&o.soru,mn=d.getElementById("mn");if(!e)return
  if(mn){if(q)mn.dataset.cevap=1;else delete mn.dataset.cevap;mn.placeholder=q?L("Cevabını yaz"):yazIpucu()}
  const iz=(o&&o.izinler)||[]
  if(iz.length){const sig="iz|"+iz.map(x=>x.id).join();e.hidden=false;if(e.dataset.sig===sig)return;e.dataset.sig=sig
    setH(e,`<div class=meta><b>${esc(L("{asistan} iznini bekliyor"))}</b></div>${tosIzinHtml(o)}`);return}
  if(!q){const t=tosSatir(o);e.hidden=!t;if(!t){e.dataset.sig="";return}const sig="t|"+t;if(e.dataset.sig===sig)return;e.dataset.sig=sig;setH(e,`<div class=meta>${esc(t)}</div>`);return}
  const sig=q.i+"|"+(q.secenek?1:0);e.hidden=false;if(e.dataset.sig===sig)return;e.dataset.sig=sig
  setH(e,`<div class=meta><b>${esc(L("{asistan} soruyor"))}</b></div><div class=d>${tosMd(q.metin.length>=400?"…"+q.metin:q.metin)}</div>${q.secenek?tosSecHtml(q):`<div class=meta>${esc(L("Cevabı aşağıdaki kutuya yaz."))}</div>`}`)}
// Faz D2: Deneme toplantısı penceresi — /status duman (aktarici/duman.py); koşarken canlı ✓ ✗ ? …, bitince özet. Kip toplantıya hiçbir şey yazmaz.
let DM_ID=null;const DM_SIM={ok:'✓',hata:'✗','?':'?',bekliyor:'…',atla:'—'}
function dumanCiz(s,zorla){const d=s&&s.duman,w=document.getElementById('dmd');if(!d||!w)return
  if(d.aktif&&(zorla||DM_ID!==d.t0)){DM_ID=d.t0;if(!w.open)w.showModal()}
  if(!w.open)return
  document.getElementById('dmy').textContent=d.aktif?L('Süre: {g}/{s} sn',{g:d.gecen,s:d.sure})+' · '+(d.yonerge||[]).join(' '):(d.ozet||'')
  document.getElementById('dmi').innerHTML=(d.maddeler||[]).map(x=>'<div class="dr '+esc(x.durum)+'"><b>'+(DM_SIM[x.durum]||'?')+'</b><span>'+esc(x.ad)+'<small>'+esc(x.not||'')+'</small></span></div>').join('')+(!d.aktif&&d.ozet?'<div class=dr><b></b><span><b>'+esc(d.ozet)+'</b></span></div>':'')
  const b=document.getElementById('dmb');b.textContent=d.aktif?L('Bitir'):L('Kapat');b.onclick=async()=>{if(d.aktif){try{await j('/duman',{method:'POST',body:JSON.stringify({islem:'bitir'})})}catch(e){}refresh()}else w.close()}}
{const x=document.getElementById('dmx');if(x){x.innerHTML=ic('x');x.onclick=()=>document.getElementById('dmd').close()}}
