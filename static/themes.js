'use strict';
const defaultColors=['#192731','#111c25','#21343f','#0d9488','#e8f0f5'];
const validThemes=['dark','red','midnight','orange','minimal','violet','custom'];
function normalizeTheme(id){return id==='light'?'minimal':validThemes.includes(id)?id:'dark';}
const colorKeys=['bg','side','panel','primary','text'];
function readCustom(){try{return JSON.parse(localStorage.getItem('theme-custom'))||{}}catch(e){return {}}}
function validColors(c){return Object.fromEntries(colorKeys.map((k,i)=>[k,/^#[0-9a-f]{6}$/i.test(c[k]||'')?c[k]:defaultColors[i]]))}
function mix(a,b,t){return '#'+[1,3,5].map(i=>Math.round(parseInt(a.slice(i,i+2),16)*(1-t)+parseInt(b.slice(i,i+2),16)*t).toString(16).padStart(2,'0')).join('')}
function luminance(c){return [1,3,5].map(i=>parseInt(c.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((n,v,i)=>n+v*[.2126,.7152,.0722][i],0)}
function contrast(a,b){let x=luminance(a),y=luminance(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)}
function applyTheme(id,custom=readCustom()){
 const r=document.documentElement; for(const k of ['bg','side','panel','primary','text','field','line','muted','accent','hover','select','green','cyan','blue','danger','button-text','color-scheme'])r.style.removeProperty(k==='color-scheme'?k:'--'+k);
 id=normalizeTheme(id); r.dataset.theme=id;
 if(id==='custom'){const c=validColors(custom);for(const [k,v] of Object.entries(c))r.style.setProperty('--'+k,v);const light=luminance(c.bg)>.45;const readable=contrast(c.primary,c.panel)>=4.5?c.primary:c.text;for(const [k,v] of Object.entries({field:mix(c.panel,c.bg,.35),line:mix(c.panel,c.text,.23),muted:mix(c.text,c.panel,.20),accent:readable,hover:mix(c.primary,c.text,.12),select:mix(c.side,c.primary,.25),green:light?'#167c53':'#79e0ac',cyan:light?'#94600b':'#e9b86b',blue:light?'#265fa1':'#8bbcf5',danger:light?'#b33449':'#ff9ca5','button-text':contrast(c.primary,'#ffffff')>=contrast(c.primary,'#000000')?'#ffffff':'#000000'}))r.style.setProperty('--'+k,v);r.style.colorScheme=light?'light':'dark';}
}
applyTheme(localStorage.getItem('theme')||'dark');
document.addEventListener('DOMContentLoaded',()=>{
 const box=document.getElementById('theme-options');if(!box)return;let chosen=normalizeTheme(localStorage.getItem('theme')),custom=validColors(readCustom());const controls=document.getElementById('custom-colors');
 function preview(id){id=normalizeTheme(id);chosen=id;applyTheme(id,custom);controls.hidden=id!=='custom';box.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.id===id)));document.getElementById('theme-message').textContent='Vista previa sin guardar';}
 box.querySelectorAll('button[data-id]').forEach(b=>b.addEventListener('click',()=>preview(b.dataset.id)));
 controls.querySelectorAll('input').forEach(el=>{el.value=custom[el.dataset.color];el.oninput=()=>{custom[el.dataset.color]=el.value;preview('custom')}});
 preview(chosen);document.getElementById('theme-message').textContent='';
 document.getElementById('apply-theme').onclick=()=>{localStorage.setItem('theme',chosen);if(chosen!=='minimal')localStorage.setItem('last-dark-theme',chosen);localStorage.setItem('theme-custom',JSON.stringify(custom));document.getElementById('theme-message').textContent='Tema guardado.'};
 document.getElementById('cancel-theme').onclick=()=>{custom=validColors(readCustom());controls.querySelectorAll('input').forEach(el=>el.value=custom[el.dataset.color]);preview(localStorage.getItem('theme')||'dark');document.getElementById('theme-message').textContent='Vista previa cancelada.'};
 document.getElementById('reset-theme').onclick=()=>{localStorage.setItem('theme','dark');localStorage.setItem('last-dark-theme','dark');localStorage.removeItem('theme-custom');custom=validColors({});controls.querySelectorAll('input').forEach(el=>el.value=custom[el.dataset.color]);preview('dark');document.getElementById('theme-message').textContent='Tema original restaurado.'};
});
