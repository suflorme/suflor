// ===== Bugün ana sayfası (v0.189.0; onaylı tasarım, 5 Kasım): selam → durum paragrafı → gün şeridi → senden beklenenler → sıradaki toplantı → son toplantı. Yalnız mevcut veri: takvim (/takvim?hafta=0), hazırlık/brifing (s.brifing),
// eylem kuyruğu (s.eylem), son toplantılar (s.son_toplantilar, çıktı sayıları). Veri yoksa bölüm ya da cümle yok. Kurallar ve renkler pano/bugun.css, renk.css, yazi.css. =====
Object.entries({oynat:'<path d="M8 5.5v13l10.5-6.5z"/>',gun:'<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/>',menu:'<path d="M4 7h16M4 12h16M4 17h10"/>',ara:'<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',video:'<rect x="3.5" y="6.5" width="12" height="11" rx="2"/><path d="M15.5 10.5l5-3v9l-5-3z"/>',saatDunya:'<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.4 3.6 5.2 3.6 8.5s-1.1 6.1-3.6 8.5c-2.5-2.4-3.6-5.2-3.6-8.5S9.5 5.9 12 3.5z"/>'}).forEach(([k,v])=>{if(!ICO[k])ICO[k]=v})
let prD={durum:'yok'},prBusy=false,prHata='',prKisi=[],prForm={konu:'',baglam:'',belge:''},prT=0
let bnOlay=[],bnSonraki=null,bnTakOk=false,bnHazir=false,bnT=0,bnYuk=false,bnRef=null,bnGeri=null,bnBildT=null,bnDin=null
const bnGizli=new Set()
let bnOzetMetin=''  // Dinle'nin okuyacağı düz metin
let bnGor='bugun'
const bnTarih=()=>{const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
const bnDk=h=>{const [a,b]=String(h||'0:0').split(':').map(Number);return (a||0)*60+(b||0)}
const bnIlk=a=>String(a||'').trim().split(/\s+/)[0]
const bnBas=a=>String(a||'').trim().split(/\s+/).map(x=>x[0]||'').join('').slice(0,2).toUpperCase()
async function bnYukle(zorla){if(bnYuk||(!zorla&&Date.now()-bnT<60000))return;bnYuk=true;bnT=Date.now()
  try{const t=await j('/takvim?hafta=0'),g=bnTarih(),ol=(t.olaylar||[]).filter(o=>o.tarih===g&&!o.tum_gun&&!o.reddettin&&!o.paylasilan).sort((a,b)=>bnDk(a.saat)-bnDk(b.saat))
    const sn=(t.olaylar||[]).filter(o=>o.tarih>g&&!o.tum_gun&&!o.reddettin&&!o.paylasilan).sort((a,b)=>String(a.tarih+a.saat).localeCompare(String(b.tarih+b.saat)))[0]||null  // bugün toplantı yoksa tek satırda sıradaki
    bnTakOk=t.durum==='ok'||(t.olaylar||[]).length>0  // takvim okunamıyorsa "toplantı yok" denmez
    const ilk=!bnHazir;bnHazir=true;if(ilk||JSON.stringify(ol)!==JSON.stringify(bnOlay)||JSON.stringify(sn)!==JSON.stringify(bnSonraki)){bnOlay=ol;bnSonraki=sn;if(last)bnCiz(last)}}catch(e){}
  bnYuk=false}
const bnYuzler=k=>`<span class=yuzler>${k.slice(0,5).map(x=>`<span class=kisi-yuz title="${esc(x)}">${esc(bnBas(x))}</span>`).join('')}</span>`
const bnOldu=t=>`<span class=oldu>${ic('check')}${esc(t)}</span>`
const bnVarlik=(ref,t)=>`<span style="white-space:nowrap"><button type=button class=varlik data-bn=panel data-ref="${esc(ref)}">${esc(t)}</button></span>`
// Bugün verisi (/bugun-veri): ad ve okunmamış sesli talimat sayısı. Veri yoksa bölüm görünmez.
let bnV=null,bnVT=0,bnVYuk=false,bnBekAcik=false,bnDfzAcik=false,izV=null
async function bnVeriYukle(zorla){if(!zorla&&(bnVYuk||Date.now()-bnVT<30000))return;bnVYuk=true;bnVT=Date.now()
  try{const v=await j('/bugun-veri');if(v&&v.ok){const ilk=!bnV;if(ilk||JSON.stringify(v)!==JSON.stringify(bnV)){bnV=v;if(last)bnCiz(last)}}}catch(e){}
  try{const z=await j('/izleme');if(z&&z.ok&&JSON.stringify(z)!==JSON.stringify(izV)){izV=z;if(last)bnCiz(last)}}catch(e){}  // İzleme (aktarici/izleme.py): ayar izleme_dosyasi yoksa {acik:false}, bölüm görünmez
  bnVYuk=false}
// İzleme (aktarici/izleme.py): başka panonun Drive'a yazdığı anlık görüntü, yalnız okunur. Sapma/kırmızı hesabı dosyada hazırdır; burada aynen gösterilir. Kart başlığı bağlantıysa dış sekmede açılır (https).
const izBag=(t,u)=>u&&/^https:\/\//.test(u)?`<a href="${esc(u)}" target=_blank rel="noopener noreferrer">${esc(t)}</a>`:esc(t)
const izOk=(a,b)=>a==null?'–':b==null||b===a?String(a):a+(a>b?' ↑':' ↓')  // önceki dönemle yön; yorum yok
const izSat=(t,a,e)=>`<div class="sat dis"><span class=kaynakn aria-hidden=true></span><div class=m><div class=t>${t}</div><div class=a>${a}</div></div><div class=eylem>${e||''}</div></div>`
const izGun=n=>n==null?'':`<span class=vade>${esc(L('{n} gün',{n}))}</span>`
const izNedenler=x=>x.neden||x.metin||x.kod||''
function izBolum(){const z=izV;if(!z||!z.acik)return'';const ad=esc(z.ad||'')
  if(z.durum==='bicim')return`<section class="bolum iz"><p class="giris kucuk">${ad}: ${L('biçim tanınmadı')}</p></section>`
  if(!z.uretim&&!z.kimde)return`<section class="bolum iz"><p class="giris kucuk">${L('Monitör verisi henüz yok')}</p></section>`  // dosya yok ya da okunamıyor, son geçerli veri de yok
  const eski=z.eski?` <span class="etiket bekliyor">${esc(L('veri eski ({n} saat)',{n:z.eski_saat}))}</span>`:'',bz=z.durum==='bozuk'?` <span class="etiket bekliyor">${esc(L('dosya okunamadı, son geçerli veri'))}</span>`:''
  // Ekip'te İzleme (onaylı taslak): başlık satırı kaynak · N yeni sapma · göreli zaman, nabız hapları, sapma satırları (ad yeşil bağlantı, birim · kişi, sağda durum etiketi + gün mono), "N sapma daha". Kimde bekliyor ve sahipsiz kart ayrıntıları Tümü panelinde.
  const tum=z.yeni_sapmalar||[],sp=tum.slice(0,5),sh=z.sahipsiz||{},nb=z.nabiz||[],say=z.yeni_sapma_sayi!=null?z.yeni_sapma_sayi:tum.length,fazla=Math.max(0,say-sp.length),zm=goreliSaat(z.kaynak_okuma||z.uretim)
  const bilgi=[`<b>${ad}</b>`,say?esc(L('{n} yeni sapma',{n:say})):'',zm?esc(zm):''].filter(Boolean).join(' · ')
  const hap=(b,t)=>`<span class=izhap><b>${esc(b)}</b><span>${t}</span></span>`
  const haps=nb.map(n=>hap(n.birim,`${esc(L('Biten'))} ${izOk(n.biten.sayi,n.biten.onceki)} · ${esc(L('Yeni'))} ${izOk(n.yeni.sayi,n.yeni.onceki)} · ${esc(L('Sapma'))} ${izOk(n.sapma.sayi,n.sapma.onceki)}`)).join('')+(sh.toplam?hap(L('Sahipsiz'),esc(L('{n} kart',{n:sh.toplam}))):'')
  return`<section class="bolum iz"><p class="giris kucuk izb">${bilgi}${eski}${bz}</p>`
    +(haps?`<div class=izhaps>${haps}</div>`:'')
    +(sp.length?`<div class=ince>${sp.map(x=>izSat(izBag(x.baslik||x.id,x.url),[x.birim,x.sahip].filter(Boolean).map(esc).join(' · '),(izNedenler(x)?`<span class="etiket uyari">${esc(izNedenler(x))}</span>`:'')+izGun(x.gun))).join('')}</div>`:'')
    +`<div class=izalt><button type=button class=bag data-bn=panel data-ref=iz>${fazla?esc(L('{n} sapma daha',{n:fazla})):L('Tümü')}</button></div></section>`}
function izSatir(o){const e=((izV||{}).eslesen||{})[o.id];if(!e||!e.adaylar.length)return''  // takvim toplantısı dosyadaki bir toplantıyla eşleşirse adayları hazırlıkta
  return`<div class="haz gundem">${ic('liste')}<span><b>${L('Gündem adayları ({ad}): {n}',{ad:esc(izV.ad||''),n:e.adaylar.length})}</b> ${esc(e.adaylar.slice(0,2).map(m=>m.baslik).join(' · '))}${e.adaylar.length>2?' …':''}</span><button type=button class="b sade" data-bn=izac data-id="${esc(o.id)}">${L('Aç')}</button></div>`}
function izPanel(ref,bas){const z=izV||{},blok=(t,h)=>h?`<div class=blok>${t?`<h4>${esc(t)}</h4>`:''}${h}</div>`:'',li=(a,b)=>`<li><span class=mt>${a}</span>${b||''}</li>`
  if(ref==='iz'){const eski=z.eski?esc(L('veri eski ({n} saat)',{n:z.eski_saat})):''
    return bas(L('İzleme'),z.ad||'',eski)
      +blok(L('Yeni sapmalar: {n}',{n:z.yeni_sapma_sayi||0}),(z.yeni_sapmalar||[]).length?`<ul>${z.yeni_sapmalar.map(x=>li(izBag(x.baslik||x.id,x.url)+(izNedenler(x)?' — '+esc(izNedenler(x)):'')+(x.sahip?' · '+esc(x.sahip):''),izGun(x.gun))).join('')}</ul>`:'')
      +blok(L('Kimde bekliyor'),(z.kimde||[]).length?`<ul>${z.kimde.map(k=>li(`<b>${esc(k.ad)}</b> — ${esc(L('{n} açık',{n:k.acik}))}, ${esc(L('{n} onay bekliyor',{n:k.onay}))}`+(k.onayEnUzun!=null?', '+esc(L('en uzun {n} gün',{n:k.onayEnUzun})):'')+(k.kartlar||[]).map(c=>`<br>${izBag(c.baslik||c.id,c.url)}${c.asama?' · '+esc(c.asama):''}`).join(''))).join('')}</ul>`:'')
      +blok(L('Sahipsiz: {n} kart',{n:(z.sahipsiz||{}).toplam||0}),((z.sahipsiz||{}).kartlar||[]).length?`<ul>${z.sahipsiz.kartlar.map(c=>li(izBag(c.baslik||c.id,c.url),c.asama?`<span class=vade>${esc(c.asama)}</span>`:'')).join('')}</ul>`:'')
      +blok(L('Nabız'),(z.nabiz||[]).length?`<ul>${z.nabiz.map(n=>li(`<b>${esc(n.birim)}</b> — ${esc(L('Biten'))} ${izOk(n.biten.sayi,n.biten.onceki)}, ${esc(L('Yeni'))} ${izOk(n.yeni.sayi,n.yeni.onceki)}, ${esc(L('Sapma'))} ${izOk(n.sapma.sayi,n.sapma.onceki)}`)).join('')}</ul>`:'')
      +`<p class=alt2>${esc(L('Yalnız okunur; veri başka bir panodan gelir ve günde birkaç kez yenilenir.'))}</p>`}
  const id=ref.slice(4),e=(z.eslesen||{})[id],o=bnOlay.find(x=>x.id===id)
  return bas(L('Gündem adayları ({ad})',{ad:z.ad||''}),o?o.baslik||'':'',e?L('{n} aday',{n:e.adaylar.length}):'')+(e&&e.adaylar.length?`<div class=blok><ul>${e.adaylar.map(c=>li(izBag(c.baslik||c.id,c.url)+(c.nedenler||[]).map(n=>'<br>'+esc(n.metin||n.kod)).join(''),c.asama?`<span class=vade>${esc(c.asama)}</span>`:'')).join('')}</ul></div>`:`<p class=alt2>${L('Aday yok.')}</p>`)}
const bnYaz=(yol,govde)=>j(yol,{method:'POST',body:JSON.stringify(govde)})
function bnBekleyen(s){return(((s.eylem||{}).liste)||[]).filter(x=>x.sunuldu&&x.durum==='bekliyor'&&!bnGizli.has(x.id))}
function bnBrifing(o,s){const b=(s.brifing||{})[o.id]||{};return b.durum==='hazir'&&b.sonuc?b.sonuc:(o.hazirlik_sonuc||null)}
function bnHazMetin(o,s,hd){const b=(s.brifing||{})[o.id]||{},so=bnBrifing(o,s)
  if(b.durum==='calisiyor')return{c:'eksik',i:'clock',m:`<b>${L('Hazırlanıyor…')}</b>`}
  if(hd==='hazir')return{c:'hazir',i:'check',m:`<b>${L('Hazır.')}</b>${so&&so.ozet?' '+esc(String(so.ozet).slice(0,220)):''}`}
  if(hd==='eksik')return{c:'eksik',i:'uyari',m:`<b>${L('Hazırlık eksik.')}</b> ${L('Bağlam var, brifing hazırlanmadı.')}`}
  return{c:'yok',i:'clock',m:L('Hazırlık henüz yok.')}}
// 12 Aralık (yeni pano tasarımı, "Hat"): günün toplantıları eşit aralıklı duraklar — geçmiş dolu gri nokta ve soluk yazı, şimdiki kırmızı nokta ve kalın ad, gelecek boş halka.
// Durağın altında saat (mono), ad (en çok iki satır), süre; duraklar arasında "3 sa 20 dk boş" · "art arda" · "N dk çakışıyor". Geçmiş çizgi düz, gelecek kesikli; iki toplantı arasındaysak
// kırmızı işaret geçen süreyle orantılı yerde. Kalabalık günde ve dar ekranda yatay kayar. Durak hazırlık panelini (data-bn=panel), boş alan Takvim'in gün görünümünü açar. Veri: bnOlay.
const bnSureY=dk=>{dk=Math.max(0,Math.round(dk));const sa=Math.floor(dk/60),d=dk%60;return sa?(d?L('{s} sa {d} dk',{s:sa,d}):L('{s} sa',{s:sa})):L('{n} dk',{n:d})}
function bnHat(ol,now,bitti){
  if(!ol.length)return`<div class="hat bosgun" data-bn=git data-g=takvim data-m=gun><i class=cg></i><p class=cz-bos>${esc(L('Bugün takvimde toplantı yok.'))} <button type=button class="bag git2" data-bn=kmk data-k=elle>${esc(L('Elle başlat'))}${ic('ileri')}</button></p></div>`
  const bs=o=>bnDk(o.saat),bt=o=>{const b=o.bitis_saat?bnDk(o.bitis_saat):bs(o)+30;return b<bs(o)?b+1440:b},dur=o=>bitti(o)||bt(o)<=now?'bitti':bs(o)<=now?'su':'gel',suVar=ol.some(o=>dur(o)==='su')
  return`<div class=hat role=list aria-label="${esc(L('Günün toplantıları'))}" data-bn=git data-g=takvim data-m=gun>`+ol.map((o,i)=>{const n=ol[i+1],ara=n?bs(n)-bt(o):0
    const bos=n?`<span class="bos${ara<0?' cak':''}">${esc(ara<0?L('{n} dk çakışıyor',{n:-ara}):ara===0?L('art arda'):L('{t} boş',{t:bnSureY(ara)}))}</span>`:''
    const sim=n&&!suVar&&now>=bt(o)&&now<bs(n)?`<i class=cz-simdi style="left:${Math.round((now-bt(o))/Math.max(1,bs(n)-bt(o))*100)}%"></i>`:''  // iki toplantı arası: şimdi işareti
    return`<div class="dr ${dur(o)}${n?'':' son'}" role=listitem><i class="cg${n&&bs(n)<=now?' gecti':''}"></i>${bos}${sim}<button type=button class=drb data-bn=panel data-ref="t:${esc(o.id)}" title="${esc(o.saat+(o.bitis_saat?'–'+o.bitis_saat:'')+' · '+(o.baslik||''))}"><i class=n></i><span class=st><span class=mono>${esc(o.saat)}</span><span class=ad>${esc(o.baslik||L('(başlıksız)'))}</span><span class=sr>${esc(bnSureY(bt(o)-bs(o)))}</span></span></button></div>`}).join('')+'</div>'}
function bnSatir(x){const kim=x.kim?' — '+esc(x.kim):'',ay=x.ayrinti&&x.tur!=='izin'?esc(ayGor(x.ayrinti).replace(/\s+/g,' ').slice(0,140)):''
  return`<div class=sat data-id="${esc(x.id)}"><button type=button class="onay karar" data-bn=onay data-id="${esc(x.id)}" aria-label="${L('Onayla')}">${ic('check')}</button>
    <div class=m><div class=t>${esc(x.baslik||'')}${kim}</div><div class=a><span class="etiketk karar">${esc(EYT[x.tur]||x.tur)}</span>${ay?`<span>${ay}</span>`:''}</div></div>
    <div class=eylem><button type=button class="b sade" data-bn=panel data-ref="e:${esc(x.id)}">${L('Aç')}</button><button type=button class="b sade" data-bn=ret data-id="${esc(x.id)}">${L('Reddet')}</button></div></div>`}
function bnKartTop(o,s,hd){const hz=bnHazMetin(o,s,hd),ks=o.kisi_sayisi||(o.katilimcilar||[]).length,kim=o.katilimcilar||[],kala=bnDk(o.saat)-(new Date().getHours()*60+new Date().getMinutes())
  const kd=[o.suruyor?L('Şimdi'):kala>0&&kala<=60?L('{n} dk sonra',{n:kala}):'',o.platform?(PL[o.platform]||o.platform):''].filter(Boolean).join(' · ')
  const so=bnBrifing(o,s),dl=hd==='hazir'&&so&&so.ozet?`<button type=button class="b sade" data-bn=dinle data-id="${esc(o.id)}">${ic('hoparlor')}${L('Hazırlık notunu dinle')}</button>`:''
  return`<article class=kart><div class=kbas><span class="saat mono">${esc(o.saat)}</span><span class=ad>${esc(o.baslik||L('(başlıksız)'))}</span><span class="zaman mono">${esc(o.bitis_saat)}${kd?' · '+esc(kd):''}</span></div>
    ${ks?`<div class=kisiler>${bnYuzler(kim)}<span>${esc(kim.length?kim.slice(0,4).map(bnIlk).join(', ')+(ks>4?' '+L('+{n} kişi',{n:ks-4}):''):L('{n} kişi',{n:ks}))}</span></div>`:''}
    <div class="haz ${hz.c}">${ic(hz.i)}<span>${hz.m}</span></div>${izSatir(o)}${epSatir(o)}
    <div class=keylem><button type=button class="b ana" data-bn=bas data-id="${esc(o.id)}">${ic('video')}${L(o.suruyor?'Toplantıyı başlat':'Başlat')}</button><button type=button class=b data-bn=panel data-ref="t:${esc(o.id)}">${ic('belge')}${L(hd==='hazir'?'Hazırlık':'Hazırla')}</button>${dl}</div></article>`}
function bnOdakOnce(o,s,hd,kala,hat,ikincil){const hz=bnHazMetin(o,s,hd),kim=o.katilimcilar||[],ks=o.kisi_sayisi||kim.length,so=bnBrifing(o,s)
  const acik=so&&so.acik&&so.acik.length?`<div class=mini><h4>${L('Açık kalanlar')}</h4><ul>${so.acik.slice(0,4).map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div>`:'',dik=so&&so.dikkat&&so.dikkat.length?`<div class=mini><h4>${L('Dikkat')}</h4><ul>${so.dikkat.slice(0,4).map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div>`:''
  const kisi=ks?esc(kim.length?kim.slice(0,4).map(bnIlk).join(', ')+(ks>4?' '+L('+{n} kişi',{n:ks-4}):''):L('{n} kişi',{n:ks})):'',pl=o.platform?esc(PL[o.platform]||o.platform):''
  return`<section class="bolum bol${ikincil?'':' odak'} sira2" aria-label="${L('Toplantıya hazırlık')}"><div class=kunye><div class=kn-et>${L('Toplantıya hazırlık')}</div><div class="saat-b mono">${esc(o.saat)}</div><div class=saat-k>${esc(L('{n} dk sonra',{n:kala}))}</div></div>
    <div class=icb><h2>${esc(o.baslik||L('(başlıksız)'))}</h2>${pl||kisi?`<p class=meta>${[pl,kisi].filter(Boolean).join(' · ')}</p>`:''}<div class="haz ${hz.c}">${ic(hz.i)}<span>${hz.m}</span></div>${izSatir(o)}${epSatir(o)}${acik||dik?`<div class=ikili>${acik}${dik}</div>`:''}
    <div class=eylem><button type=button class="b ${ikincil?'':'ana '}iri" data-bn=bas data-id="${esc(o.id)}">${ic('video')}${L('Başlat')}</button>${o.baglanti?`<button type=button class="b iri" data-bn=katil data-id="${esc(o.id)}">${L('Suflor.me olmadan katıl')}</button>`:''}<button type=button class="b iri" data-bn=panel data-ref="t:${esc(o.id)}">${L(hd==='hazir'?'Hazırlık':'Hazırla')}</button></div></div>${hat?`<div class=cz>${hat}</div>`:''}</section>`}
function bnSonDug(r,ana){const har=!!r.harita;return`<div class=keylem>${har?`<button type=button class="b ${ana?'ana iri':''}" data-bn=son data-id="${esc(r.id)}" data-tur=harita>${ic('harita')}${esc(sonTurAd(r))}</button><button type=button class="b ${ana?'iri':''}" data-bn=son data-id="${esc(r.id)}" data-tur=pdf title="${L('PDF dosyası hazırlar, Finder\'da gösterir')}">${ic('belge')}PDF</button><button type=button class="b sade ${ana?'iri':''}" data-bn=son data-id="${esc(r.id)}" data-tur=pdf data-posta=1>${ic('posta')}${L('Mail taslağına ekle')}</button>`:''}<button type=button class="b ${har?'sade':''} ${ana&&!har?'ana iri':ana?'iri':''}" data-bn=son data-id="${esc(r.id)}" data-tur="">${L('Özeti aç')}</button></div>`}
function bnSonKart(r,ust){const cp=ciktiP(r.cikti),d=new Date(r.at),z=ust?(d.toLocaleTimeString(L('tr-TR'),{hour:'2-digit',minute:'2-digit'})):gunTxt(r.at)
  const sy=ust&&r.cikti?`<div class=sayim>${[['karar','Karar'],['is','İş'],['acik','Açık']].filter(([k])=>r.cikti[k]>0).map(([k,a])=>`<div><b>${r.cikti[k]}</b><span>${esc(k==='is'?isMetin(r.cikti,true):L(a))}</span></div>`).join('')}</div>`:''
  const de=(r.degerlendirme&&!/^(yok|-|—)\.?$/i.test(String(r.degerlendirme).trim())?`<div class=sakin>${esc(r.degerlendirme)}</div>`:'')
    +(r.eposta?`<div class="sakin eposta">${ic('posta')}${L('Bir dahakine e-postayla çözülebilirdi')}: ${esc(r.eposta)}</div>`:'')  // özet yapısındaki eposta_yeterdi (karar çıkmamış, gerekçeli)
  if(ust)return`<section class=kararkart aria-label="${L('Son toplantı')}"><div class=bbas><h2>${esc(L('Son toplantı'))}: ${esc(r.baslik||r.ad)}</h2><span class=sag>${esc(z)}${sy?'':cp.length?' · '+esc(cp.join(', ')):''}</span></div>${sy}${de}${bnSonDug(r,true)}</section>`
  return`<article class=kart><div class=kbas><span class=ad>${esc(r.baslik||r.ad)}</span><span class="zaman mono">${esc(z)}</span></div>${cp.length?`<div class=sakin>${esc(cp.join(' · '))}</div>`:''}${de}${bnSonDug(r,false)}</article>`}
// Türkçede saate ek: dakika sıfırsa saate, değilse dakikaya göre (18:00’de, 09:30’da, 11:15’te); İngilizcede ek yok
const bnSaatEk=s=>{if(DIL==='en')return s;const [h,m]=String(s||'').split(':').map(Number),n=m?m:(h||0),son=n%10||n;return s+'’'+({0:'da',1:'de',2:'de',3:'te',4:'te',5:'te',6:'da',7:'de',8:'de',9:'da',10:'da',20:'de',30:'da',40:'ta',50:'de',60:'ta',70:'te',80:'de',90:'da'}[son]||'de')}
// Paragrafta bir toplantı bir kez anılır: kısa ad (parantez içi atılır; tam ad kartta ve yan panelde), tek toplantıda hazırlık ve "N dakika sonra" aynı cümlede
// ("… toplantın var; hazırlığı hazır."), birden çok toplantıda sıra sözcüğüyle ("İlkinin hazırlığı eksik."; sıra = kalan toplantıların sırası, sıradaki hep ilki)
const bnKisaAd=o=>{const t=String(o.baslik||''),k=t.replace(/\s*\([^()]*\)/g,'').replace(/\s{2,}/g,' ').trim();return k||t}
const bnSiraSoz=i=>[L('ilkinin'),L('ikincisinin'),L('üçüncüsünün'),L('dördüncüsünün'),L('beşincisinin')][i]||''
// bitiş dakikası: bitiş yoksa başlangıç + 30; gece yarısını aşan toplantıda + 1440 (23:40–00:25 bitmiş sayılmasın)
const bnBitDk=o=>{const b=bnDk(o.saat),e=o.bitis_saat?bnDk(o.bitis_saat):b+30;return e<b?e+1440:e}
function bnDurum(s,ol,now,sira,kala,hdS,bek,son,ek,bitti){const P=[],kalan=ol.filter(o=>bnBitDk(o)>now&&!(bitti&&bitti(o))),ad_=o=>bnVarlik('t:'+o.id,bnKisaAd(o)),adSaat=o=>L('{saat} {ad}',{saat:bnSaatEk(o.saat),ad:ad_(o)})
  const lst=ks=>{const a=ks.slice(0,2).map(adSaat);return ks.length>2?a.join(', ')+' '+L('ve {n} toplantı daha',{n:ks.length-2}):a.join(' '+L('ve')+' ')}  // toplantılar adı ve saatiyle: ilk ikisi + "ve N toplantı daha"
  const bas=t=>t.charAt(0).toLocaleUpperCase(DIL==='en'?'en':'tr')+t.slice(1),birles=(c,k)=>c.replace(/\.$/,'')+'; '+k+'.'  // cümle başı büyük harf (İ) · iki cümle noktalı virgülle
  if(ol.length){const liste=lst(kalan),tek=kalan.length===1,hepsi=kalan.length===ol.length,yakin=!!(sira&&kala!=null&&kala>=0&&kala<=15)
    let c=hepsi?(ol.length===1?L('Bugün {liste} toplantın var.',{liste}):ol.length===2?L('Bugün {liste} toplantıların var.',{liste}):L('Bugün {liste} var.',{liste}))
      :kalan.length?L('Bugün {b} toplantın bitti; sırada {liste} var.',{b:ol.length-kalan.length,liste}):L('Bugünkü {n} toplantın bitti.',{n:ol.length})
    const eksik=kalan.filter(o=>hzDurum(o,s)==='eksik'),hazir=!!(sira&&hdS==='hazir'),kuyruk=[]  // tek toplantıda cümleye eklenen kuyruk; bitmiş toplantı varsa ayrı cümle
    if(tek&&yakin)kuyruk.push(L('{n} dakika sonra başlıyor',{n:kala}));else if(tek&&hazir)kuyruk.push(L('hazırlığı hazır'));else if(tek&&eksik.length)kuyruk.push(L('hazırlığı eksik'))
    else if(!tek&&yakin)kuyruk.push(L('ilki {n} dakika sonra başlıyor',{n:kala}))
    if(kuyruk.length&&hepsi)c=birles(c,kuyruk[0]);P.push(c);if(kuyruk.length&&!hepsi)P.push(bas(kuyruk[0])+'.')
    if(!tek){const ek=eksik.filter(o=>!(yakin&&o===sira)).slice(0,2),sz=ek.map(o=>bnSiraSoz(kalan.indexOf(o)))
      if(ek.length&&sz.every(Boolean))P.push(bas(L('{k} hazırlığı eksik.',{k:sz.join(' '+L('ve')+' ')})));else ek.forEach(o=>P.push(L('{ad} için hazırlık eksik.',{ad:ad_(o)})))
      if(hazir&&!yakin)P.push(bas(L('{k} hazırlığı hazır.',{k:bnSiraSoz(0)})))}}
  if(bek.length)P.push(L('Senden onay bekleyen {x} var.',{x:bnVarlik('bek',L('{n} iş',{n:bek.length}))}))
  if(son&&Date.now()-new Date(son.at)<108e5&&ciktiP(son.cikti).length)P.push(L('{ad} bitti: {c}.',{ad:bnVarlik('son',son.baslik||son.ad||''),c:ciktiP(son.cikti).join(', ')}))
  if(!P.length)P.push(L('Bugün senden bekleyen bir şey yok.'))
  if(bnHazir&&!ol.length&&(s.takvim||{}).durum==='ok')P.push(L('Takviminde bugün toplantı yok.'))
  if(ek&&ek.length){if(P.length===1&&/bekleyen bir şey yok|nothing waiting/i.test(P[0]))P.length=0;P.splice(Math.max(2,4-ek.length));P.push(...ek)}  // e-posta ve yakın tarih cümlesi kesilmez (sayaçla aynı sayı görünür)
  return P.slice(0,4).join(' ')}  // Günün özeti kısa kalır: en çok dört cümle
function bnCiz(s){const el=document.getElementById('bgn');if(!el||(s.aktif&&!bnToplantida()))return
  const d=new Date(),now=d.getHours()*60+d.getMinutes(),ol=bnHazir?bnOlay:[],rk=s.rapor_son&&!toplantidaMi(s)?new Date(s.rapor_son.kuruldu||0):null,rkDk=rk&&!isNaN(rk)&&rk.toDateString()===d.toDateString()?rk.getHours()*60+rk.getMinutes():null
  const bitti=o=>rkDk!=null&&bnDk(o.saat)<=rkDk&&rkDk<bnBitDk(o)  // 12 Aralık: raporu kurulan (bitirilen) toplantı takvim süresi dolmadan "Şimdi · Toplantıyı başlat" diye geri gelmez
  const kalan=ol.filter(o=>bnBitDk(o)>now&&!bitti(o)),sira=kalan[0]||null,kala=sira?bnDk(sira.saat)-now:null,bek=bnBekleyen(s),sl=(s.son_toplantilar||[]),son=sl[0]||null
  const taze=son&&Date.now()-new Date(son.at)<72e5&&(son.harita||ciktiP(son.cikti).length),odakOnce=sira&&kala>=0&&kala<=15  // taze: son 2 saat
  const sa=d.getHours(),selam=sa<12?L('Günaydın'):sa<18?L('İyi günler'):L('İyi akşamlar'),ad=bnIlk(s.ad),loc=L('tr-TR')
  const tarihG=d.toLocaleDateString(loc,{weekday:'long'})+', '+d.toLocaleDateString(loc,{day:'numeric',month:'long'}),saatS=String(sa).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')
  const hdS=sira?hzDurum(sira,s):'',dtgt=kalan.find(o=>{const so=bnBrifing(o,s);return so&&so.ozet&&hzDurum(o,s)==='hazir'}),ses=!(s.ayarlar&&s.ayarlar.deger&&s.ayarlar.deger.konusma===false)
  const sn=dtgt?Math.max(5,Math.round(String(bnBrifing(dtgt,s).ozet).split(/\s+/).length/2.4)):0,dk=sn?Math.max(1,Math.round(sn/60)):0
  const dinliyor=!!bnDin,dusunuyor=prBusy||prD.durum==='dusunuyor'
  const hat=bnHazir&&(ol.length||bnTakOk)?bnHat(ol,now,bitti):''  // takvim okunamıyorsa çizelge yok
  const html=`<div class=ana><div class="icerik y-${bnGor}">${bnGor==='gecmis'?gecmisIc(s):bugunIc()}</div></div>`
  if(el.__h===html)return
  const odak=document.activeElement&&el.contains(document.activeElement)?document.activeElement.id:'',deg={}
  const kay=[];for(let n=el;n;n=n.parentElement)if(n.scrollTop>0)kay.push([n,n.scrollTop]);const wy=window.scrollY  // yeniden çizim sayfayı başa atmasın
  const hs=el.querySelector('.hat'),hsl=hs?hs.scrollLeft:null
  el.innerHTML=html;el.__h=html
  {const h=el.querySelector('.hat');if(h&&h.scrollWidth>h.clientWidth+1){if(hsl!=null)h.scrollLeft=hsl;else{const t=h.querySelector('.cz-simdi,.dr.su,.dr.gel'),d=t&&t.closest('.dr');if(d)h.scrollLeft=Math.max(0,d.getBoundingClientRect().left-h.getBoundingClientRect().left-d.offsetWidth)}}}  // 12 Aralık: dar ekranda kalabalık çizelge kayar; ilk çizimde şimdiye kaydır, sonra kullanıcının konumu korunur
  kay.forEach(([n,y])=>{if(n.scrollTop!==y)n.scrollTop=y});if(window.scrollY!==wy)window.scrollTo(0,wy)
  if(odak){const y=document.getElementById(odak);if(y&&el.contains(y)&&y.matches('input')){y.focus();try{y.setSelectionRange(y.value.length,y.value.length)}catch(e){}}}  // Yazarken yeniden çizim odağı bozmaz
  if(bnRef)bnPanelCiz(s)
  // ---- Bugün (adım 3, onaylı taslak Main): başlık (tarih + "senden N şey bekleniyor", durum hapı) → Günün özeti (Dinle, sayaçlar) → Sıradaki + saat şeridi → Senden beklenenler (≤ 5 + Tümü) → Önemli e-postalar · Yaklaşan tarihler
  function bugunIc(){const bb=bnBeklenen(s),dkk=s.dokum_kontrol,dl=dkk?(dkk.liste||[]).filter(x=>!x.bitti&&!x.geride&&!dkKapali.has(x.ad)).slice(0,3):[]
    const R=[]
    if(s.toplanti_hatirlat&&!toplantidaMi(s))R.push(bsSat({nokta:'vurgu',t:esc(s.toplanti_hatirlat.cumle),a:esc(L('Toplantı hatırlatma')),d:`<button type=button class=b data-bn=thaz data-id="${esc(s.toplanti_hatirlat.id)}">${L('Hazırlık')}</button>${s.toplanti_hatirlat.baglanti?`<button type=button class=b data-bn=that data-id="${esc(s.toplanti_hatirlat.id)}">${L('Katıl')}</button>`:''}`,x:`<button type=button class=em data-bn=thkap data-id="${esc(s.toplanti_hatirlat.id)}" title="${L('Kapat')}" aria-label="${L('Kapat')}">${ic('x')}</button>`}))  // planlı toplantı hatırlatması (aktarici/toplanti-hatirlat.py)
    R.push(...bek.map(bsEylem))
    if(dl.length)R.push(bsSat({nokta:'vurgu',t:esc(L('{baslik} dökümünü kontrol et',{baslik:dl[0].baslik})),a:esc(L('Öncelikli {n} satır · yaklaşık {m} dk',{n:dl[0].oncelikli,m:Math.round(dl[0].tahmin_dk||0)}))+dl.slice(1).map(x=>` · <button type=button class=varlik data-bn=dkac data-t="${esc(x.ad)}" title="${esc(x.baslik)}">${esc(goreliTarih(x.tarih))}</button>`).join(''),e:`<span class="etiket notr">${L('Döküm')}</span>`,d:`<button type=button class=b data-bn=dkac data-t="${esc(dl[0].ad)}">${L('Başla')}</button>`,x:`<button type=button class=em data-bn=dkkapat data-t="${esc(dl[0].ad)}" title="${L('Kapat')}" aria-label="${L('Kapat')}">${ic('x')}</button>`}))  // toplantı sonrası döküm kontrolü (yalnız geliştirici; aktarici/dokum-kontrol.py)
    const N=bb.n,gor=bnBekAcik||R.length<=4?R:R.slice(0,4)
    const isaret=`<span class="varlikisaret${dinliyor?' dinliyor':''}${dusunuyor?' dusunuyor':''}" id=bnIsaret><span class=nefes aria-hidden=true></span><span class=dalga aria-hidden=true><i></i><i></i><i></i><i></i></span>${dusunuyor?`<span class=dusunce>${L('düşünüyor…')}</span>`:''}</span>`
    const bas=`<div class="sayfab bnbas"><div class=sbas><span class=tarih>${esc(tarihG)} · <span class=mono>${saatS}</span></span><h1>${esc(selam+(ad?' '+ad:''))}${N?esc('. '+L('Bugün senden {n} şey bekleniyor.',{n:N})):''}${dinliyor||dusunuyor?' '+isaret:''}</h1></div><div class=sag>${bnHap(s)}${sayfaMenu('bugun')}</div></div>`  // 12 Aralık: selam küçük (serif 18), tarih üstte; nefes noktası yalnız dinlerken/düşünürken
    // Günün özeti: durum cümleleri (bnDurum) + yakın tarih; Dinle hazır brifingi okur; altta sayaç bağlantıları
    const ek=[],yk=((ytV&&ytV.tarihler)||[]).find(x=>{const g=goreliKok(x.tarih);return g&&g.g>=0&&g.g<=1&&x.tur!=='etkinlik'})
    if(yk)ek.push(goreliKok(yk.tarih).g?L('Yarın: {m}.',{m:esc(yk.metin)}):L('Bugün: {m}.',{m:esc(yk.metin)}))
    const say=[[bek.length,'{n} onay','data-bn=panel data-ref=bek']].filter(x=>x[0]>0).map(([n,m,a])=>`<button type=button class=bag ${a}>${esc(L(m,{n}))}</button>`)  // 12 Aralık: "N toplantı" bağlantısı kalktı (çizelge zaten gösteriyor)
    const dp=bnDurum(s,ol,now,sira,kala,hdS,bek,son,ek,bitti),dmetin=(()=>{const t=document.createElement('div');t.innerHTML=dp;return(t.textContent||'').replace(/\s+/g,' ').trim()})()  // Dinle brifing yokken de görünür: kartın düz metni okunur
    bnOzetMetin=dmetin
    const dsn=dtgt?sn:Math.max(5,Math.round(dmetin.split(/\s+/).length/2.4)),ddk=Math.max(1,Math.round(dsn/60))
    const ozet=`<section class="bolum bol ozet" aria-label="${L('Günün özeti')}"><div class=kunye>${L('Günün özeti')}</div><div class=icb><p>${dp}</p>${(sira&&bnBrifing(sira,s))||(ses&&(dtgt||dmetin))||say.length?`<div class=eylem>${ses&&(dtgt||dmetin)?`<button type=button class="b sade dinle${dinliyor?' on':''}" data-bn=dinle ${dtgt?`data-id="${esc(dtgt.id)}"`:'data-metin=1'}>${ic(dinliyor?'dur':'oynat')}<span>${dinliyor?L('Durdur'):L('Dinle')}</span><span class=mono>${esc(L('~{n} dk',{n:dtgt?dk:ddk}))}</span></button>`:''}${sira&&bnBrifing(sira,s)?`<button type=button class="b sade" data-bn=panel data-ref="t:${esc(sira.id)}">${L('Brifingi aç')}</button>`:''}${say.length?`<span class=sayac2>${say.join('')}</span>`:''}</div>`:''}</div></section>`
    const rpKb=!toplantidaMi(s)&&s.rapor_son?rpKart(s.rapor_son):''  // 12 Aralık (Aşama 4): toplantı sonu "Kapandı" bölümü en üstte (08-son-toplanti.js)
    const siraB=odakOnce?bnOdakOnce(sira,s,hdS,kala,hat,!!rpKb):sira?bsSira(sira,s,hat,kala,!!rpKb):hat?`<section class="bolum bol sira2" aria-label="${L('Günün toplantıları')}">${ol.length?`<div class=cz>${hat}</div>`:`<div class=kunye>${L('Bugün')}</div><div class=icb>${hat}</div>`}</section>`:''  // boş gün: künye + tek satır; dolu ama şimdi/sıradaki yok: yalnız çizelge (tam genişlik)
    const bekB=`<section class="bolum bekl" aria-label="${L('Senden beklenenler')}"><div class=bbas><h2>${L('Senden beklenenler')}</h2></div>${R.length?`<div class=liste>${gor.join('')}</div>`:`<p class=sakin>${L('Şu an senden beklenen bir şey yok.')}</p>`}${R.length>4?`<div class=keylem><button type=button class="b sade" data-bn=bekac>${bnBekAcik?L('Daha az göster'):L('{n} tane daha',{n:R.length-4})}</button></div>`:''}`
      +`</section>`
    const ktB=ytBlok()
    // Tek "Bekleyenler" satırı: okunmamış sesli talimat (gelen kutusu) · sözlük önerisi (onay sorusu açık aday); sıfırlar yazılmaz, hepsi sıfırsa satır yok. Yeni veri yok: /bugun-veri, /status
    const bkp=[[bnV&&bnV.bekleyen_talimat||0,'{n} talimat','data-bn=panel data-ref=bek'],[(s.sozluk_ogrenme&&s.sozluk_ogrenme.sorulan)||0,'{n} sözlük önerisi','data-bn=dksz']].filter(x=>x[0]>0)
    const bkB=bkp.length?`<p class="sakin bekler">${esc(L('Bekleyenler'))}: ${bkp.map(([n,m,a])=>`<button type=button class=bag ${a}>${esc(L(m,{n}))}</button>`).join(' · ')}</p>`:''
    // 19 Kasım (pano sadeleştirme 3. dalga, Y5): en üstte Sıradaki toplantı; ilk ekranda en çok 3 blok, kalanı "Daha fazla" altında katlı (açık/kapalı bnDfzAcik, sayfa içinde)
    // Bugün'de son toplantıların raporları (Toplantılar sayfasına bağlantı)
    const rpB=sl.length?`<section class="bolum bol sontop" aria-label="${L('Son toplantılar')}"><div class=kunye>${L('Son toplantılar')}</div><div class=liste>${sl.slice(0,3).map(r=>`<div class=srt data-id="${esc('rp-'+r.id)}"><div class=m><div class=ad>${esc(r.baslik||r.ad||'')}</div><div class=alt>${esc([gunTxt(r.at),...ciktiS(r.cikti)].join(' · '))}</div></div><button type=button class="b sade git2" data-bn=tpac data-id="${esc(String(r.dosya||'').replace(/\.md$/,''))}">${L('Raporu aç')}${ic('ileri')}</button></div>`).join('')}<div class="srt dfz"><span class=dfy></span><button type=button class="b sade" data-bn=git data-g=toplantilar>${L('Tüm toplantılar')}</button></div></div></section>`:''
    const blk=[rpKb,siraB,ozet,rpB,bekB+bkB,ktB,taze&&!rpKb?bnSonKart(son,true):'',tzBlok(s),ksBlok(s)].filter(Boolean),ilk=rpKb?4:3,dfz=blk.slice(ilk)
    const dfB=dfz.length?`<button type=button class="b sade" data-bn=dfzac aria-expanded="${bnDfzAcik}">${ic(bnDfzAcik?'asagi':'arti')}${bnDfzAcik?L('Daha az göster'):L('Daha fazla')+' · '+dfz.length}</button>`:''  // 12 Aralık: "Daha fazla · N" Son toplantılar'ın son satırında (yoksa ayrı satır)
    const g=blk.slice(0,ilk).join(''),gy=rpB&&g.includes(rpB)?g.replace('<span class=dfy></span>',dfB):g+(dfB?`<div class="keylem dahafazla">${dfB}</div>`:'')
    return bas+gy+(bnDfzAcik?dfz.join('').replace('<span class=dfy></span>',''):'')}}
