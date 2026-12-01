'use strict';
// Los campos se muestran en formato argentino, pero el servidor sigue recibiendo decimales canónicos.
const moneySelector='input[data-money]';
function canonical(el){return el.dataset.moneyReady ? el.value.replace(/\./g,'').replace(',','.') : el.value;}
function moneyValue(el){return Number(canonical(el))||0;}
window.moneyValue=moneyValue;
function formatLocal(raw){
  const neg=raw.startsWith('-'); let [whole,dec]=raw.replace(/-/g,'').split(',');
  whole=whole.replace(/^0+(?=\d)/,'');
  if(dec!==undefined && !whole)whole='0';
  return (neg?'-':'')+whole.replace(/\B(?=(\d{3})+(?!\d))/g,'.')+(dec!==undefined?','+dec:'');
}
function validateMoney(el){
  const v=canonical(el); let msg='';
  if(v && !/^-?\d+(?:\.\d{0,2})?$/.test(v))msg='Ingresá un importe válido.';
  else if(v && (!Number.isFinite(+v)||Math.abs(+v)>100000000000))msg='Importe fuera de rango.';
  else if(v && el.dataset.min!==undefined && +v < +el.dataset.min)msg='El importe debe ser mayor o igual a '+el.dataset.min.replace('.',',')+'.';
  el.setCustomValidity(msg);
}
function initMoney(root=document){
  root.querySelectorAll(moneySelector).forEach(el=>{
    if(el.dataset.moneyReady)return;
    let initial=el.value; const min=el.getAttribute('min'); if(min!==null)el.dataset.min=min;
    el.type='text'; el.inputMode='decimal'; el.autocomplete='off'; el.dataset.moneyReady='1';
    el.value=formatLocal(initial.replace('.',',')); validateMoney(el);
    el.addEventListener('beforeinput',e=>{
      // Si se borra justo al lado del separador, borrar el dígito vecino en lugar de dejar un punto inmóvil.
      if(el.selectionStart!==el.selectionEnd)return;
      let pos=el.selectionStart;
      if(e.inputType==='deleteContentBackward'&&el.value[pos-1]==='.'&&pos>=2){el.setSelectionRange(pos-2,pos);}
      if(e.inputType==='deleteContentForward'&&el.value[pos]==='.'&&pos+1<el.value.length){el.setSelectionRange(pos,pos+2);}
    });
    el.addEventListener('input',()=>{
      const current=el.value, pos=el.selectionStart??current.length;
      const count=current.slice(0,pos).replace(/[^\d,\-]/g,'').length;
      let stripped=current.replace(/[^\d,\-]/g,''); const neg=stripped.startsWith('-')&&(el.dataset.min===undefined||+el.dataset.min<0);
      stripped=stripped.replace(/-/g,''); const ix=stripped.indexOf(',');
      if(ix>=0)stripped=stripped.slice(0,ix)+','+stripped.slice(ix+1).replace(/,/g,'').slice(0,2);
      el.value=formatLocal((neg?'-':'')+stripped);
      let cursor=0,seen=0; while(cursor<el.value.length&&seen<count){if(el.value[cursor]!=='.')seen++;cursor++;}
      el.setSelectionRange(cursor,cursor); validateMoney(el);
    });
    el.addEventListener('blur',()=>{if(el.value.endsWith(','))el.value=el.value.slice(0,-1);validateMoney(el);});
  });
}
window.initMoney=initMoney;
function initClient(form){
  const client=form.querySelector('select[name=client]'),name=form.querySelector('input[name=name]'); if(!client||!name)return;
  let particular=client.value?'':name.value;
  const sync=()=>{if(client.value){name.value=client.selectedOptions[0].textContent.trim();name.readOnly=true;name.setAttribute('aria-readonly','true');}else{name.readOnly=false;name.removeAttribute('aria-readonly');name.value=particular;}};
  name.addEventListener('input',()=>{if(!name.readOnly)particular=name.value;});client.addEventListener('change',sync);sync();
}
function initSale(){
  const preview=document.getElementById('preview'),amount=document.getElementById('amount');if(!preview||!amount)return;
  const form=amount.form,payer=form.querySelector('#cost-payer'),payerField=form.querySelector('#cost-payer-field'),payerNote=form.querySelector('#cost-payer-note');
  // Calcular con enteros, replicando el redondeo de centavos del backend.
  function rational(s){let [mantissa,exponent='0']=String(s).toLowerCase().split('e');let [a,b='']=mantissa.split('.');let n=BigInt((a||'0')+b),power=Number(exponent)-b.length;return power>=0?[n*10n**BigInt(power),1n]:[n,10n**BigInt(-power)];}
  function roundDiv(a,b){return (2n*a+b)/(2n*b);}
  const fmt=x=>(Number(x)/100).toLocaleString('es-AR',{style:'currency',currency:'ARS'});
  function update(){
    const selected=form.querySelector('input[name=mult]:checked');if(!selected)return;
    let a=0n;try{const [n,d]=rational(canonical(amount)||'0');a=n>0n?roundDiv(n*100n,d):0n;}catch(e){}
    const [m,md]=rational(selected.value),[inv,id]=rational(preview.dataset.inv),[share,sd]=rational(preview.dataset.share);
    const atCost=m===md;
    payerField.hidden=!atCost;payer.disabled=!atCost;
    const romina=atCost&&payer.value==='Romina';
    payerNote.textContent=romina?'Se descuenta del saldo pendiente de Romina, sin generar ganancia.':payer.value==='Diego'?'No modifica el saldo pendiente de Romina.':'Registro histórico sin responsable asignado.';
    const op=roundDiv(a*md,m),p=a-op,i=roundDiv(p*inv,id*100n),mine=roundDiv((p-i)*share,sd*100n),h=romina?-a:p-i-mine;
    document.getElementById('separate-label').textContent=romina?'Total a separar de dinero nuevo':'Total a separar';
    for(const [key,value] of Object.entries({oper:op,investment:i,helper:h,mine,separate:romina?0n:a-mine}))preview.querySelector(`[data-result=${key}]`).textContent=fmt(value);
  }
  form.addEventListener('input',update);form.addEventListener('change',update);update();
}
initMoney();
document.querySelectorAll('form').forEach(form=>{
  initClient(form);
  form.addEventListener('formdata',e=>{
    const fields=[...form.querySelectorAll(moneySelector)].filter(el=>el.name&&!el.disabled);
    for(const name of new Set(fields.map(el=>el.name))){e.formData.delete(name);for(const el of fields.filter(el=>el.name===name))e.formData.append(name,canonical(el));}
  });
});
initSale();if(typeof total==='function'&&document.getElementById('items'))total();
document.querySelectorAll('form[data-delete]').forEach(f=>f.addEventListener('submit',e=>{if(!confirm('¿Eliminar este registro? Los saldos se recalcularán.'))e.preventDefault();}));
const root=document.documentElement;
document.getElementById('theme-toggle').addEventListener('click',()=>{if(document.getElementById('theme-options')){document.getElementById('theme-options').scrollIntoView({behavior:'smooth',block:'nearest'});return;}const current=normalizeTheme(root.dataset.theme);if(current!=='minimal')localStorage.setItem('last-dark-theme',current);let next=current==='minimal'?normalizeTheme(localStorage.getItem('last-dark-theme')):'minimal';if(next==='minimal'&&current==='minimal')next='dark';applyTheme(next);localStorage.setItem('theme',next);});
const sidebar=document.getElementById('sidebar-toggle');function sidebarState(){const expanded=root.dataset.sidebar!=='collapsed';sidebar.setAttribute('aria-expanded',String(expanded));sidebar.querySelector('span').textContent=expanded?'Contraer menú':'Expandir menú';}
sidebar.addEventListener('click',()=>{root.dataset.sidebar=root.dataset.sidebar==='collapsed'?'expanded':'collapsed';localStorage.setItem('sidebar',root.dataset.sidebar);sidebarState();});sidebarState();

const purchaseCategory=document.getElementById('purchase-category');if(purchaseCategory){function toggleFilament(){document.querySelectorAll('[data-filament]').forEach(label=>{label.hidden=purchaseCategory.value!=='Filamentos';label.querySelectorAll('input').forEach(el=>el.disabled=label.hidden);});}purchaseCategory.addEventListener('change',toggleFilament);toggleFilament();}
async function updateServerClock(){try{const r=await fetch('/server-clock',{cache:'no-store'});if(!r.ok)throw Error();const t=await r.json();document.getElementById('server-date').textContent=t.date;document.getElementById('server-time').textContent=t.time;document.getElementById('server-zone').textContent=t.zone;}catch(e){document.getElementById('server-time').textContent='Sin conexión';}}updateServerClock();setInterval(updateServerClock,1000);
