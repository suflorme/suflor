// ---- Bugün satırları, Araştırmalar ve çıktılar (gecmis), Tazı raporu, Tepkiler, Yaklaşan tarihler. (Dosya adı eski; Kararlar ve işler sayfası kaldırıldı.)
// Onay yuvarlağı yok: işaretleme düğmeyle (Onayla). Eylem kuyruğu satırı İncele ile yan panelde (Onayla / Reddet).
// Toplantının kullanıcıya görünen adı: dosya adı (2026-11-03-1000-…) gösterilmez. Sıra: son toplantılar kaydının başlığı (özet) → kaydın kendi başlığı;
// hiçbiri yoksa dosya adından tarih öneki atılır (son çare). Dosya adı yalnız title'da.
const tpDos=d=>String(d||'').replace(/\.md$/,'').split('/').pop()
function toplantiAdi(dosya,yedek){const d=tpDos(dosya),bul=ls=>(ls||[]).find(x=>d&&tpDos(x.dosya)===d)
  const r=bul((last||{}).son_toplantilar),b=r&&r.baslik||yedek||''
  if(b&&!/^\d{4}-\d\d-\d\d-\d{4}-/.test(b))return b;const t=(b||d).replace(/^\d{4}-\d\d-\d\d-\d{4}-/,'').replace(/-/g,' ').trim();return t||b||d}
// Senden beklenenler — tek tanım (başlıktaki N, kenar rozeti): senden onay bekleyen eylemler
function bnBeklenen(s){const bek=s?bnBekleyen(s):[];return{bek,n:bek.length}}
const bsSat=x=>`<div class="sat bs" data-id="${esc(x.id||'')}"${x.ek||''}>${x.ikon?`<span class=sik aria-hidden=true>${ic(x.ikon)}</span>`:`<span class="nokta ${x.nokta||''}" aria-hidden=true></span>`}<div class=m><div class=t>${x.t}</div>${x.a?`<div class=a>${x.a}</div>`:''}</div><div class=eylem>${x.e||''}${x.d||''}${x.x||''}</div></div>`
const bsTarih=t=>t?goreliSpan(String(t).slice(0,10),''):''
function bsEylem(x){const ay=x.ayrinti&&x.tur!=='izin'?esc(ayGor(x.ayrinti).replace(/\s+/g,' ').slice(0,140)):''
  return bsSat({id:x.id,nokta:'bek',t:esc(x.baslik||'')+(x.kim?' — '+esc(x.kim):''),a:[esc(EYT[x.tur]||x.tur),ay].filter(Boolean).join(' · '),e:`<span class="etiket bekliyor">${L('Onay bekliyor')}</span>`,d:`<button type=button class=b data-bn=panel data-ref="e:${esc(x.id)}">${L('İncele')}</button>`})}
// 12 Aralık (yeni pano tasarımı): süren toplantı tek odak (künye oluğunda kırmızı "Şimdi", saat, süre; serif başlık; Toplantıyı başlat + Hazırlığı aç), altında günün çizelgesi (Hat).
// Sıradaki toplantı (süren yoksa) tek satır: saat · ad · platform, kişi, "1 sa 52 dk sonra" · Başlat ve Hazırlığı aç sessiz düğme. ikincil: ekranda başka dolu düğme var (Kapandı bölümü)
function bsSira(o,s,hat,kala,ikincil){const hd=hzDurum(o,s),ks=o.kisi_sayisi||(o.katilimcilar||[]).length,sure=Math.max(0,bnDk(o.bitis_saat)-bnDk(o.saat)),kim=o.katilimcilar||[]
  const kisi=ks?(kim.length?kim.slice(0,3).map(bnIlk).join(', ')+(ks>3?' '+L('+{n} kişi',{n:ks-3}):''):L('{n} kişi',{n:ks})):'',pl=o.platform?(PL[o.platform]||o.platform):'',ekS=izSatir(o)+epSatir(o),cz=hat?`<div class=cz>${hat}</div>`:''
  if(o.suruyor)return`<section class="bolum bol${ikincil?'':' odak'} sira2" aria-label="${L('Şimdi')}"><div class=kunye><div class=simdi-et><i></i>${L('Şimdi')}</div><div class="saat-b mono">${esc(o.saat)}</div><div class="saat-k mono">${esc(L('{n} dk',{n:sure}))}</div></div>`
    +`<div class=icb><h2>${esc(o.baslik||L('(başlıksız)'))}</h2><p class=meta>${[pl,kisi].filter(Boolean).map(esc).concat(`<b>${esc(L(hd==='eksik'?'Hazırlık eksik':HZW[hd]||HZW.yok))}</b>`).join(' · ')}</p>${ekS?`<div class=siraek>${ekS}</div>`:''}`
    +`<div class=eylem><button type=button class="b ${ikincil?'':'ana '}iri" data-bn=bas data-id="${esc(o.id)}">${ic('video')}${L('Toplantıyı başlat')}</button><button type=button class="b iri" data-bn=panel data-ref="t:${esc(o.id)}">${L('Hazırlığı aç')}</button></div></div>${cz}</section>`
  const ne=kala!=null&&kala>0?L('{t} sonra',{t:bnSureY(kala)}):''
  return`<section class="bolum bol sira2" aria-label="${L('Sıradaki toplantı')}"><div class=kunye>${L('Sıradaki')}</div><div class=icb><div class=sirada><span class="mono saat">${esc(o.saat)}</span><div class=sm><span class=ad>${esc(o.baslik||L('(başlıksız)'))}</span><span class=alt>${esc([pl,kisi,ne,L(HZW[hd]||HZW.yok)].filter(Boolean).join(' · '))}</span></div>`
    +`<div class=eylem><button type=button class="b sade" data-bn=bas data-id="${esc(o.id)}">${L('Başlat')}</button><button type=button class="b sade git2" data-bn=panel data-ref="t:${esc(o.id)}">${L('Hazırlığı aç')}${ic('ileri')}</button></div></div>${ekS?`<div class=siraek>${ekS}</div>`:''}</div>${cz}</section>`}
// durum hapı: asistan konuşuyor/dinliyor/düşünüyor, değilse panonun durum satırının kısa hâli (Hazır, uyarı)
function bnHap(s){const k=s.konus||{},d=durum(s);let c=String(d.c||'nt').split(' ')[0],m=String(d.m||'').split(' — ')[0]
  if(c==='nt'&&!d.a)m=L('{ad} hazır',{ad:asGor(k)});if(bnDin||k.durum==='konusuyor'){c='ok';m=L('Konuşuyor')}  // 12 Aralık: "Marvin hazır" (taslak a)
  else if(k.durum==='yaziya'||k.durum==='dinliyor'){c='ok';m=L('Dinliyor')}else if(k.durum==='dusunuyor'){c='ok';m=L('Düşünüyor')}
  return`<span class="hap ${c==='wa'?'wa':c==='er'?'er':''}" role=status title="${esc(d.a||'')}"><i aria-hidden=true></i>${esc(m)}</span>`}
// ---- Yaklaşan tarihler (GET /yaklasan-tarihler) ve Araştırmalar (GET /arastirma): uç yoksa, izin yoksa ya da boşsa blok gizli. Eylemler POST'la; taslak hiçbir şey göndermez.
let ytV=null,arV=null,arDetay={},bnEkT=0,bnEkYuk=false
const dkKapali=new Set()  // elle kapatılan döküm kontrolleri (arka uç kaydedene kadar gizli)
async function bnEkYukle(zorla){if(bnEkYuk||(!zorla&&Date.now()-bnEkT<60000))return;bnEkYuk=true;bnEkT=Date.now()
  const al=async u=>{try{return await j(u)}catch(e){return null}},[k,a]=await Promise.all([al('/yaklasan-tarihler'),al('/arastirma')]),ayni=(x,y)=>JSON.stringify(x)===JSON.stringify(y);let d=false
  const k2=k&&k.ok&&Array.isArray(k.tarihler)?k:null,a2=a&&Array.isArray(a.kayitlar)?a:null
  if(!ayni(k2,ytV)){ytV=k2;d=true}if(!ayni(a2,arV)){arV=a2;d=true}
  bnEkYuk=false;if(d&&last)bnCiz(last)}
function goreliSaat(t){const d=new Date(t);if(!t||isNaN(d))return'';const dk=Math.round((Date.now()-d)/6e4);if(dk<1)return L('az önce');if(dk<60)return L('{n} dk önce',{n:dk});if(dk<1440&&d.getDate()===new Date().getDate())return L('{n} saat önce',{n:Math.round(dk/60)});return goreliTarih(d)}
function ytBlok(){const v=ytV,ls=v?(v.tarihler||[]).slice(0,4):[];if(!ls.length)return'';const iz=v.izinler||{},kay=[iz.kisiler?L('Kişiler'):'',iz.takvim?L('Takvim'):'',iz.animsaticilar?L('Anımsatıcılar'):''].filter(Boolean).join(' · '),dg=ls.find(x=>x.tur==='dogum_gunu'&&x.kisi)
  return`<section class=blk aria-label="${L('Yaklaşan tarihler')}"><div class=bbas><h2>${L('Yaklaşan tarihler')}</h2>${kay?`<span class=sag>${esc(kay)}</span>`:''}</div><div class=bliste>`
    +ls.map(x=>`<div class=ktr><span class="ne mono" title="${esc(goreliTam(x.tarih))}">${esc(goreliTarih(x.tarih))}</span><span class=km>${esc(x.metin||'')}</span></div>`).join('')
    +`</div>${dg?`<div class=keylem><button type=button class=b data-bn=ktkut data-tarih="${esc(dg.tarih)}" data-kisi="${esc(dg.kisi)}" title="${esc(dg.metin||'')}">${L('Kutlama mesajı taslağı')}</button></div>`:''}</section>`}
async function ytKutla(b){b.disabled=true;let r={};try{r=await bnYaz('/yaklasan-tarihler',{islem:'taslak',tarih:b.dataset.tarih,kisi:b.dataset.kisi})}catch(e){}b.disabled=false
  bnBildir(r.ok?(r.sonuc||L('Taslak açıldı; göndermek sende')):r.err==='toplantida'?L('Toplantı bitince yeniden dene'):L('Taslak açılamadı')+(r.err?' — '+r.err:''))}
// ---- Geçmiş (adım 2): Toplantılarda ara + Dökümler + Konuşma geçmişi, son toplantılar (özet / karar ve iş panosu, satır ⋯ ve sağ tık: PDF · Kopyala · .md · e-posta), Araştırmalar (GET /arastirma)
let gcAk=null
function gcSatir(r){const har=!!r.harita,ad=r.gorsel==='karar_is',ac=gcAk===r.id
  const men=ac?akMenu('sn:'+r.id,-1,(har?`<button class=aki data-son="${esc(r.id)}" data-tur=harita role=menuitem>${ic('harita',ad?L('Karar ve iş panosu'):L('Zihin haritası'))}</button><button class=aki data-son="${esc(r.id)}" data-tur=pdf role=menuitem>${ic('belge',ad?L('Panoyu PDF olarak hazırla'):L('Haritayı PDF olarak hazırla'))}</button><button class=aki data-son="${esc(r.id)}" data-tur=pdf data-posta=1 role=menuitem>${ic('posta',L('PDF, Mail taslağına ekli'))}</button>`:'')+`<button class=aki data-son="${esc(r.id)}" data-tur="" role=menuitem>${ic('belge',L('Özeti aç'))}</button><hr>`):''
  return bsSat({id:'gc-'+r.id,ek:` data-gc="${esc(r.id)}"`,ikon:'chat',t:esc(r.baslik||r.ad),a:[esc(gunTxt(r.at)),...ciktiP(r.cikti).map(esc)].join(' · '),
    e:`<span class="etiket notr">${esc(har?(ad?L('Karar ve iş panosu'):L('Zihin haritası')):L('Özet'))}</span>`,d:`<button type=button class=b data-bn=son data-id="${esc(r.id)}" data-tur="${har?'harita':''}">${L('Aç')}</button>`,
    x:`<span class=akw><button type=button class=em data-bn=gcak data-id="${esc(r.id)}" aria-haspopup=menu aria-expanded="${ac}" title="${L('Dışarı aktar')}" aria-label="${L('Dışarı aktar')}">${ic('dahasi')}</button>${men}</span>`})}
// Araştırmalar satırı (13 Kasım): ⋯ menüsü Geçmiş satırınınkiyle aynı (akMenu): üstte İlet (talimat hedefinin gelen kutusu · asistana «derinleştir»), ortada dışarı aktar
// (PDF · Kopyala · .md · E-posta taslağı — alıcısız, gönderen kullanıcı), altta Gizle. Gizlenen kayıt silinmez (aktarıcıda gizlenen.jsonl); Geri al ve «Gizlenenler» listesinden Geri getir.
let arAk=null,arGzAcik=false,arGz=null
function arSatir(x,gz){const ac=!gz&&arAk===x.id,hd=(arV&&arV.hedefler)||{},i=esc(x.id)
  const ib=(bn,ikon,t,ek)=>`<button class=aki data-bn=${bn} data-id="${i}"${ek||''} role=menuitem>${ic(ikon,t)}</button>`
  const ilet=(hd.oturum||[]).map(o=>ib('arot','sohbet',L('İlet: {h}',{h:o.etiket||o.ad}),` data-h="${esc(o.ad)}"`)).join('')+(hd.asistan||[]).map(a=>ib('aras','chat',L('{ad}: derinleştir',{ad:a.gorunen||a.ad}),` data-a="${esc(a.ad)}"`)).join('')
  const men=ac?akMenu('ar:'+x.id,-1,(ilet?ilet+'<hr>':''),'<hr>'+ib('argiz','x',L('Gizle'))):''
  return bsSat({id:(gz?'arg-':'ar-')+x.id,ek:gz?'':` data-arm="${i}"`,ikon:'ara',t:esc(x.konu||''),a:[bsTarih(x.at),esc(L('{n} kaynak',{n:x.kaynak_sayisi||0}))].filter(Boolean).join(' · '),e:x.durum==='hata'?`<span class="etiket gec">${L('Hata')}</span>`:'',
    d:gz?`<button type=button class=b data-bn=argos data-id="${i}">${L('Geri getir')}</button>`:`<button type=button class=b data-bn=panel data-ref="ar:${i}">${L('Aç')}</button>`,
    x:gz?'':`<span class=akw><button type=button class=em data-bn=arak data-id="${i}" aria-haspopup=menu aria-expanded="${ac}" title="${L('Eylemler')}" aria-label="${L('Eylemler')}">${ic('dahasi')}</button>${men}</span>`})}
async function arIcerik(id){let k=arDetay[id];if(!k){try{k=await j('/arastirma?id='+encodeURIComponent(id))}catch(e){k=null}if(!k||k.hata)return null;arDetay[id]=k}
  const oz=String(k.sesli||'').trim()||(String(k.metin||'').split(/\n\s*\n/).find(p=>p.trim()&&!/^\s*[#>|-]/.test(p))||'').trim(),kay=(k.kaynaklar||[]).filter(x=>/^https?:\/\//.test(x.url||'')),d=k.at?new Date(k.at):new Date()
  const ks=kay.length?`\n## ${L('Kaynaklar')}\n`+kay.map(x=>`- [${String(x.baslik||x.url).replace(/[\[\]]/g,'')}](${x.url})`).join('\n')+'\n':'',bas=`# ${k.konu||''}\n${goreliTam(k.at)}\n\n`
  return {baslik:L('Araştırma')+' — '+(k.konu||''),dosya:akDosya(L('Araştırma')+' - '+(k.konu||''),isNaN(d)?undefined:d),alicilar:[],alicisiz:true,md:bas+oz+'\n'+ks,tam:bas+String(k.metin||'')+'\n'+ks}}
async function arGzYukle(){let r=null;try{r=await j('/arastirma?gizli=1')}catch(e){}arGz=r&&Array.isArray(r.kayitlar)?r.kayitlar:[];if(last)bnCiz(last)}
async function arGizle(id,gizle){if(gizle&&arV){arV={...arV,kayitlar:(arV.kayitlar||[]).filter(x=>x.id!==id),gizli_sayi:(arV.gizli_sayi||0)+1};arAk=null;if(last)bnCiz(last)}  // hemen düşer; doğrusu aktarıcıdan gelir
  let r={};try{r=await bnYaz('/arastirma',{islem:gizle?'gizle':'goster',id})}catch(e){}
  await bnEkYukle(true);if(arGzAcik)await arGzYukle()
  if(!r.ok){bnBildir(L('Yapılamadı.'));return}
  if(gizle)bnBildir(L('Araştırma gizlendi'),()=>arGizle(id,false));else bnBildir(L('Araştırma geri getirildi'))}
async function arOturum(id,h){arAk=null;if(last)bnCiz(last);let r={};try{r=await bnYaz('/arastirma',{islem:'oturum',id,hedef:h})}catch(e){}
  bnBildir(r.ok?(r.sonuc||L('Gelen kutusuna bırakıldı')):r.err==='kapalı'?L('Oturuma iletme kapalı (ayar talimat)'):L('İletilemedi'))}
// {asistan}: derinleştir — sohbet paneli açılır, kayıt aktarıcıda veri bloğu olarak Konuş'un yazılı turuna gider
async function arAsistan(id,a){const x=((arV&&arV.kayitlar)||[]).find(y=>y.id===id)||{},as=(((arV||{}).hedefler||{}).asistan||[]).find(y=>y.ad===a)||{},ad=as.gorunen||a;arAk=null;if(last)bnCiz(last)
  const t=L('{ad}, «{k}» kaydını derinleştir: eksikler, çelişkiler ve sonraki adımlar',{ad,k:x.konu||''}),pn=shGonder(t);let r={};try{r=await bnYaz('/arastirma',{islem:'asistan',id,asistan:a})}catch(e){}
  const ok=!!r.ok;shGonderSonuc(pn,t,ok)
  if(!ok)bnBildir(r.err==='gizli'?L('Gizli kipte asistana verilmez.'):/hâlâ cevaplıyor|still answering/.test(String(r.err||''))?L('{ad} hâlâ cevaplıyor; bitince yeniden dene.',{ad}):L('Yapılamadı.'))
  refresh()}
// Araştırmalar ve çıktılar (eski Geçmiş sayfasından kalan): son toplantıların özet/harita/dışa aktarma satırları ve araştırmalar. Liste, arama ve döküm Toplantılar sayfasında.
function gecmisIc(s){const sl=s.son_toplantilar||[],ar=(arV&&arV.kayitlar)||[]
  let h=`<div class=sayfab><div class=sbas><button type=button class=bag data-bn=git data-g=toplantilar>${L('‹ Toplantılar')}</button><h1>${L('Araştırmalar ve çıktılar')}</h1><span class=alt>${esc(L('Toplantı özetleri, haritalar ve araştırmalar'))}</span></div><div class=sag>${sayfaMenu('gecmis')}</div></div>`
  h+=`<section class=bolum aria-label="${L('Son toplantılar')}"><div class=bbas><h2>${L('Son toplantılar')}</h2><button type=button class=bag data-bn=git data-g=toplantilar>${L('Tüm toplantılar')}</button></div>${sl.length?`<div class=liste>${sl.map(gcSatir).join('')}</div>`:`<p class=sakin>${L('Henüz özeti çıkmış toplantı yok.')}</p>`}${gcSoSatir(s)}</section>`
  const gzn=(arV&&arV.gizli_sayi)||0
  if(ar.length||gzn)h+=`<section class=bolum aria-label="${L('Araştırmalar')}"><div class=bbas><h2>${L('Araştırmalar')}</h2>${arV.aktif?`<span class=sag>${L('Araştırılıyor…')}</span>`:''}${gzn?`<button type=button class=bag data-bn=argz aria-expanded="${arGzAcik}">${arGzAcik?L('Gizlenenleri kapat'):L('Gizlenenler ({n})',{n:gzn})}</button>`:''}</div>${ar.length?`<div class=liste>${ar.map(x=>arSatir(x)).join('')}</div>`:`<p class=sakin>${L('Görünen araştırma yok.')}</p>`}${arGzAcik&&gzn?`<div class="liste argz" aria-label="${L('Gizlenen araştırmalar')}">${(arGz||[]).map(x=>arSatir(x,true)).join('')||`<p class=sakin>${L('Yükleniyor…')}</p>`}</div>`:''}</section>`
  return h}
// ---- Tazı raporu (v0.228.0): Bugün'de son raporlar (s.tazi.raporlar), tıklayınca sağ panelde okunur (bnRef tz:<dosya>; POST /tazi islem=rapor). Metin esc'li mdHtml ile çizilir.
let tzDetay={},tzAcik=false  // liste kapalı gelir; açık/kapalı durumu oturum içinde bellekte (yeniden çizimde korunur)
const tzTarih=x=>{const m=String(x.dosya||'').match(/(\d{4})-?(\d{2})-?(\d{2})/);return m?`${m[1]}-${m[2]}-${m[3]}`:new Date((x.t||0)*1000).toISOString().slice(0,10)}
const tzAd=x=>x.tur==='tazi'?L('Tazı raporu'):x.tur==='toplanti'?L('Toplantı katılımcıları'):String(x.dosya||'').replace(/\.md$/,'').replace(/-?(?:\d{8}|\d{4}-\d{2}-\d{2})$/,'').replace(/-/g,' ').replace(/(^|\s)\S/g,c=>c.toLocaleUpperCase('tr'))
async function tzDetayAl(f){let r=null;try{r=await j('/tazi',{method:'POST',body:JSON.stringify({islem:'rapor',dosya:f})})}catch(e){}tzDetay[f]=r&&r.ok?r:null;if(bnRef==='tz:'+f&&last)bnPanelCiz(last)}
// Dışarı aktar yolu (akYap, tur 'tz'): Kopyala · E-postayla paylaş (yalnız taslak açar) · PDF olarak kaydet (yazdırma penceresi)
function tzIcerik(f){const k=tzDetay[f];if(!k||!k.metin)return null;const g=tzTarih(k),d=new Date(g+'T12:00:00');return{baslik:tzAd(k)+' — '+g,dosya:akDosya(tzAd(k),isNaN(d)?undefined:d),alicilar:[],md:k.metin}}
function tzEylem(f){const b=(k,t)=>`<button type=button class="b sade" data-ak=${k} data-kay="${esc('tz:'+f)}">${t}</button>`
  return `<div class="keylem tzeylem">${b('kopyala',L('Kopyala'))}${b('mail-o',L('E-posta'))}${b('pdf','PDF')}</div>`}
function tzBlok(s){const ls=(s.tazi&&s.tazi.acik&&s.tazi.raporlar)||[];if(!ls.length)return ''
  return `<section class="bolum tzb" aria-label="${L('Tazı raporu')}"><div class=bbas><h2><button type=button class=tzbas data-bn=tzac aria-expanded="${tzAcik}" aria-controls=tzliste>${esc(L('Tazı raporu ({n})',{n:ls.length}))}</button></h2></div><div class=liste id=tzliste${tzAcik?'':' hidden'}>${ls.map(x=>bsSat({id:'tz-'+x.dosya,ikon:'ara',ek:` data-bn=panel data-ref="tz:${esc(x.dosya)}"`,t:esc(tzAd(x)),a:bsTarih(tzTarih(x)),d:tpDug('tazi',x.dosya)+`<button type=button class=b data-bn=panel data-ref="tz:${esc(x.dosya)}">${L('Aç')}</button>`})).join('')}</div></section>`}
// ---- Tepkiler (12 Kasım): Tazı raporu ve Kesişim satırlarında küçük "işe yaradı / yanlış"; seçim işaretli kalır (tarayıcıda), POST /tepki yalnız kaynak+kimlik+değer yazar (metin yok)
let tpSec={};try{tpSec=JSON.parse(localStorage.getItem('tepki')||'{}')||{}}catch(e){}
const tpDug=(k,id)=>{const d=tpSec[k+':'+id],bt=(v,ik,ad)=>`<button type=button class="em${d===v?' on':''}" data-bn=tepki data-k="${k}" data-id="${esc(id)}" data-d=${v} aria-pressed="${d===v}" title="${esc(ad)}" aria-label="${esc(ad)}">${ic(ik)}</button>`
  return`<span class=tepki role=group aria-label="${L('Tepki')}">${bt('iyi','check',L('İşe yaradı'))}${bt('yanlis','x',L('Yanlış'))}</span>`}
function tpYap(b){const k=b.dataset.k,id=b.dataset.id,d=b.dataset.d,a=k+':'+id,yeni=tpSec[a]===d?'':d  // aynı düğmeye yeniden basmak seçimi kaldırır (arka uca yalnız seçim gider)
  if(yeni)tpSec[a]=yeni;else delete tpSec[a];try{localStorage.setItem('tepki',JSON.stringify(tpSec))}catch(e){}
  const g=b.parentElement;if(g)g.querySelectorAll('button').forEach(x=>{const o=x.dataset.d===yeni;x.classList.toggle('on',o);x.setAttribute('aria-pressed',o)})
  if(yeni)bnYaz('/tepki',{kaynak:k,id,deger:yeni}).catch(()=>{})}
function ksBlok(s){const k=s.kesisim;if(!k)return'';const d=k.duzeltilen||0,a=k.arastirilan||0,q=(k.cozulemeyen_onemli||[]).filter(x=>x&&x.id).length;if(!d&&!a&&!q)return''  // F3: Bugün'de yalnız bağlantı; ayrıntı ve tepki /kesisim sayfasında
  const p=[];if(d)p.push(L('{n} düzeltme',{n:d}));if(a)p.push(L('{n} araştırma',{n:a}));if(q)p.push(L('{n} soru',{n:q}))
  return`<button type=button class=ksbag data-bn=ksac aria-label="${esc(L('Kesişim sayfasını aç'))}">${esc(L('Kesişim: bugün {x}',{x:p.join(', ')}))} →</button>`}
async function arDetayAl(id){let r=null;try{r=await j('/arastirma?id='+encodeURIComponent(id))}catch(e){}arDetay[id]=r&&!r.hata?r:null;if(bnRef==='ar:'+id&&last)bnPanelCiz(last)}
const arMd=m=>mdHtml(String(m||'')).replace(/\[([^\]]+)\]\((https?:\/\/[^)\s"<]+)\)/g,(_,t,u)=>`<a href="${u}" target=_blank rel="noopener noreferrer">${t}</a>`)  // iddia kaynakları bağlantı (yeşil); metin önce kaçırılır
