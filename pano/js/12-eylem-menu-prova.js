// ---- Prova odası: bir karar ya da sunumu karşı taraf kişilikleriyle sına (aktarıcıda aktarici/prova.py; /prova) ----
{document.body.insertAdjacentHTML('beforeend',`<dialog id=prd aria-label="${L('Prova odası')}"><div class=prb><div><div class=eb>${L('Prova odası')}</div><h2 id=prh></h2></div><span class=prnokta id=prn aria-hidden=true></span><button type=button class=ikon id=prx aria-label="${L('Kapat')}">${ic('x')}</button></div><div id=prg></div></dialog>`)}
const prKapat=()=>{clearTimeout(prT);const d=bnE('prd');if(d.open)d.close()}
function prKisiler(izin){const ks=prD.durum==='yok'?prKisi:(prD.kisiler||[]);const sil=izin&&ks.length>3
  return`<div class=prk><div class=eb>${L('Karşı taraf')}</div><div class=prkl>${ks.map(k=>`<span class=prkc title="${esc(k.odak||'')}">${esc(k.ad)}${sil?`<button type=button data-pr=cikar data-ad="${esc(k.ad)}" aria-label="${L('Çıkar')}">×</button>`:''}</span>`).join('')||`<span class=prsoluk>${L('Boş bırakırsan konuya göre 3–5 kişilik önerilir.')}</span>`}</div>
    ${izin&&ks.length<5?`<div class=prkekle><input id=prke type=text maxlength=80 placeholder="${L('Kişilik ekle (ör. CFO — maliyet)')}" aria-label="${L('Kişilik ekle')}"><button type=button class="b sade" data-pr=ekle>${L('Ekle')}</button>${prD.durum==='yok'?`<button type=button class="b sade" data-pr=oner>${L('Öner')}</button>`:''}</div>`:''}</div>`}
function prRapor(r){const T={veri:L('Veri'),belge:L('Belge'),cumle:L('Cümle')}
  return`<div class=prpuan><span class=prp>${r.puan}<small>/100</small></span><div><div class=eb>${L('Hazır mısın')}</div><p>${esc(r.puan_gerekce||'')}</p></div></div>${r.genel?`<p class=prgenel>${esc(r.genel)}</p>`:''}
  <div class=prb2><h4>${L('En zayıf 3 nokta')}</h4><ol>${(r.zayif||[]).map(x=>`<li><b>${esc(x.nokta)}</b>${x.neden?`<span>${esc(x.neden)}</span>`:''}</li>`).join('')}</ol></div>
  <div class=prb2><h4>${L('Cevabı ikna etmeyen itirazlar')}</h4>${(r.ikna_etmeyen||[]).length?`<ul>${r.ikna_etmeyen.map(x=>`<li><b>${esc(x.kisi)}</b><span>${esc(x.soru)}${x.neden?' — '+esc(x.neden):''}</span></li>`).join('')}</ul>`:`<p class=prsoluk>${L('Yok.')}</p>`}</div>
  <div class=prb2><h4>${L('Önerilen hazırlık')}</h4><ul>${(r.hazirlik||[]).map(x=>`<li><b>${esc(T[x.tur]||x.tur)}</b><span>${esc(x.oneri)}</span></li>`).join('')}</ul></div>
  <div class=keylem><button type=button class="b ana" data-pr=kopyala>${ic('kopya')}<span>${L('Raporu kopyala')}</span></button><button type=button class=b data-pr=indir>${L('.md olarak indir')}</button><button type=button class="b sade" data-pr=sifirla>${L('Yeni prova')}</button></div>`}
function prCiz(){const d=bnE('prd');if(!d)return;const g=bnE('prg'),du=prD.durum,mesgul=prBusy||du==='dusunuyor';let h=''
  bnE('prh').textContent=du==='yok'?L('Neyi sınayalım?'):(prD.konu||L('Prova'));bnE('prn').className='prnokta'+(mesgul?' dusunuyor':'')
  if(mesgul)h=`<div class=prduz><span class=prnokta2></span><span>${L('Düşünüyor…')}</span></div><p class=prsoluk>${L('Soru ya da rapor hazırlanıyor; bu bir dakika sürebilir.')}</p>`
  else if(du==='yok')h=`<div class=prf><label><span class=eb>${L('Konu')}</span><textarea id=prkonu rows=2 maxlength=2000 placeholder="${L('Sınanacak karar, öneri ya da sunum')}">${esc(prForm.konu)}</textarea></label>
      <label><span class=eb>${L('Bağlam (isteğe bağlı)')}</span><textarea id=prbag rows=4 maxlength=8000 placeholder="${L('Sunum metni, rakamlar, gerekçe')}">${esc(prForm.baglam)}</textarea></label>
      <label><span class=eb>${L('Belge yolu (isteğe bağlı)')}</span><input id=prbel type=text value="${esc(prForm.belge)}" placeholder="~/Documents/oneri.md" autocomplete=off></label>${prKisiler(true)}
      <p class=prsoluk>${L('Konu ve bağlam yalnız asistanın yapay zekâ servisine gider.')}</p>
      <div class=keylem><button type=button class="b ana iri" data-pr=baslat>${L('Provayı başlat')}</button><button type=button class="b sade iri" data-pr=kapat>${L('Kapat')}</button></div></div>`
  else if(du==='bekliyor'){const sn=prD.siradaki||{},gec=(prD.gecmis||[]).filter(x=>x.cevap!==null&&x.cevap!==undefined),cevapli=gec.length>0
    h=`<div class=prilerle><span class="eb mono">${L('Soru {n}/{m}',{n:prD.soru_no||1,m:prD.soru_toplam||'?'})}</span></div><div class=prsoru><div class=eb>${esc(sn.kisi||'')}</div><p class=prs>${esc(sn.soru||'')}</p></div>
      <textarea id=prcev rows=5 maxlength=4000 placeholder="${L('Cevabın')}" aria-label="${L('Cevabın')}"></textarea>
      <div class=keylem><button type=button class="b ana" data-pr=cevap>${L('Yanıtla')}</button><button type=button class=b data-pr=atla>${L('Atla')}</button><button type=button class="b sade" data-pr=bitir ${cevapli?'':'disabled'}>${L('Bitir ve rapor al')}</button></div>
      ${gec.length?`<details class=prgec><summary>${L('Önceki sorular')} (${gec.length})</summary>${gec.map(x=>`<div class=prgi><b>${esc(x.kisi)}</b> ${esc(x.soru)}<div class=prcv>${esc(x.cevap||L('(atlandı)'))}</div></div>`).join('')}</details>`:''}${prKisiler(true)}`}
  else if(du==='tamam')h=`<p class=prgenel>${L('Sorular bitti. Raporu alabilir ya da yeni bir kişilik ekleyip devam edebilirsin.')}</p><div class=keylem><button type=button class="b ana iri" data-pr=bitir>${L('Rapor al')}</button></div>${prKisiler(true)}`
  else if(du==='hata')h=`<p class=prgenel>${L('Soru hazırlanamadı.')}</p><div class=keylem><button type=button class="b ana" data-pr=yeniden>${L('Yeniden dene')}</button>${(prD.gecmis||[]).some(x=>x.cevap!==null&&x.cevap!==undefined)?`<button type=button class=b data-pr=bitir>${L('Bitir ve rapor al')}</button>`:''}<button type=button class="b sade" data-pr=sifirla>${L('Vazgeç')}</button></div>`
  else if(du==='bitti')h=prRapor(prD.rapor||{})
  const hata=prHata||(du==='hata'?prD.hata:'');if(hata)h+=`<p class=prhata role=alert>${esc(hata)}</p>`
  if(g.__h!==h){const kk=g.querySelector('#prcev'),kv=kk?kk.value:'',ke=g.querySelector('#prke'),ev=ke?ke.value:'';g.innerHTML=h;g.__h=h;const k2=g.querySelector('#prcev');if(k2&&kv)k2.value=kv;const e2=g.querySelector('#prke');if(e2&&ev)e2.value=ev}}
function prFormOku(){const g=bnE('prg'),k=g.querySelector('#prkonu');if(k){prForm.konu=k.value;prForm.baglam=g.querySelector('#prbag').value;prForm.belge=g.querySelector('#prbel').value}}
async function prCagir(govde){prFormOku();prBusy=true;prHata='';prCiz();if(last)bnCiz(last);let r={}
  try{r=await bnYaz('/prova',govde)}catch(e){r={hata:L('Aktarıcıya ulaşılamadı')}}
  prBusy=false;if(r&&r.durum){prD=r;prHata=r.hata||''}else if(r&&r.kisiler){prKisi=r.kisiler}else if(r&&r.hata)prHata=r.hata
  prCiz();if(last)bnCiz(last);prYokla();return r}
async function prYokla(){clearTimeout(prT);if(prBusy||!bnE('prd').open)return
  if(prD.durum==='dusunuyor')prT=setTimeout(async()=>{try{const v=await j('/prova');if(v&&v.durum)prD=v}catch(e){}prCiz();if(last)bnCiz(last);prYokla()},2000)}
async function provaAc(konu){const d=bnE('prd');try{const v=await j('/prova');if(v&&v.durum)prD=v}catch(e){}
  if(konu&&(prD.durum==='yok'))prForm.konu=konu
  prHata='';prCiz();if(!d.open)d.showModal();const k=bnE('prg').querySelector('#prkonu')||bnE('prg').querySelector('#prcev');if(k)k.focus();prYokla()}
bnE('prd').addEventListener('close',()=>{clearTimeout(prT)})
bnE('prx').addEventListener('click',prKapat)
bnE('prg').addEventListener('click',async ev=>{const b=ev.target.closest('[data-pr]');if(!b)return;const a=b.dataset.pr,g=bnE('prg')
  if(a==='kapat')return prKapat()
  if(a==='baslat'){prFormOku();const bel=prForm.belge.trim();return prCagir({islem:'baslat',konu:prForm.konu,baglam:prForm.baglam,belge:bel||undefined,kisiler:prKisi.length?prKisi:undefined})}
  if(a==='oner'){prFormOku();return prCagir({islem:'oner',konu:prForm.konu||prForm.baglam.slice(0,300),baglam:prForm.baglam,n:4})}
  if(a==='ekle'||a==='cikar'){const ad=a==='cikar'?b.dataset.ad:(g.querySelector('#prke')||{}).value||'';if(!ad.trim())return
    if(prD.durum==='yok'){prFormOku();if(a==='cikar')prKisi=prKisi.filter(k=>k.ad!==ad);else{const m=ad.split(/\s*(?:—|–| - |:)\s*/,2);if(prKisi.length<5&&!prKisi.some(k=>k.ad.toLowerCase()===m[0].trim().toLowerCase()))prKisi.push({ad:m[0].trim(),odak:(m[1]||'').trim()})}prCiz();return}
    const m=a==='ekle'?ad.split(/\s*(?:—|–| - |:)\s*/,2):[ad];return prCagir({islem:'kisi',kisi_islem:a,ad:m[0].trim(),odak:(m[1]||'').trim()})}
  if(a==='cevap'){const t=(g.querySelector('#prcev')||{}).value||'';if(!t.trim()){prHata=L('Cevap boş');prCiz();return}return prCagir({islem:'cevap',metin:t})}
  if(a==='atla')return prCagir({islem:'atla'})
  if(a==='bitir')return prCagir({islem:'bitir'})
  if(a==='yeniden')return prCagir({islem:'yeniden'})
  if(a==='sifirla'){prKisi=[];prForm={konu:'',baglam:'',belge:''};return prCagir({islem:'sifirla'})}
  if(a==='kopyala'){try{await navigator.clipboard.writeText(prD.rapor_md||'');b.querySelector('span').textContent=L('Kopyalandı')}catch(e){prHata=L('Kopyalanamadı');prCiz()}return}
  if(a==='indir'){const u=URL.createObjectURL(new Blob([prD.rapor_md||''],{type:'text/markdown;charset=utf-8'})),x=document.createElement('a');x.href=u;x.download='prova-raporu.md';document.body.appendChild(x);x.click();x.remove();setTimeout(()=>URL.revokeObjectURL(u),2000)}})

