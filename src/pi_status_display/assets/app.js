'use strict';
const el = id => document.getElementById(id);
const form = document.querySelector('form');
const types = {ip:'IP-Adresse',uptime:'Laufzeit',temperature:'CPU-Temperatur',power:'Power',username:'Username',hostname:'Hostname',cpu:'CPU-Auslastung',ram:'RAM-Belegung',storage:'Speicherbelegung',service:'Dienststatus'};
const tiles = ['Oben links','Oben rechts','Unten links','Unten rechts'].map(position => {
  const label = document.createElement('label'), select = document.createElement('select');
  label.textContent = position;
  for (const [key,name] of Object.entries(types)) select.add(new Option(name,key));
  label.append(select); el('tiles').append(label); return select;
});
let remaining = [], first = '', timer, revision = 0;
async function api(op,settings) {
  const response = await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op,settings})});
  const result = await response.json();
  if (!response.ok) throw Error(result.error || 'Anfrage fehlgeschlagen');
  return result;
}
function values() {
  const service = el('service').value.trim();
  return {label:el('label').value,username:el('username').value,percent:+el('percent').value,interval:+el('interval').value,
    rotation:el('rotate').checked?270:90,tiles:tiles.map(s=>s.value),...(service===first?{}:{services:service?[service,...remaining.filter(v=>v!==service)]:[]})};
}
async function preview() {
  const id = ++revision;
  try {const result = await api('preview',values()); if(id===revision) el('preview').src='data:image/png;base64,'+result.png;}
  catch(e){if(id===revision) el('message').textContent=e.message;}
}
function theme() {document.documentElement.dataset.theme=el('theme').value; localStorage.setItem('display-theme',el('theme').value);}
el('theme').value=localStorage.getItem('display-theme')||'auto'; theme(); el('theme').onchange=theme;
async function status() {
  const s=await api('status');
  el('version').textContent='v'+s.version;
  el('status').textContent=(s.available?'SPI verfügbar':'SPI-Gerät /dev/spidev0.0 fehlt')+' · Anzeigedienst '+(s.displayService===true?'aktiv':s.displayService===false?'inaktiv':'unbekannt');
}
async function init() {
  const {settings:v,linuxUser}=await api('read');
  for(const key of ['label','username','percent','interval']) el(key).value=v[key];
  el('username').placeholder=linuxUser||'Automatisch'; el('brightness').value=v.percent+' %';
  el('rotate').checked=v.rotation===270; tiles.forEach((s,i)=>s.value=v.tiles[i]);
  [first='',...remaining]=v.services; el('service').value=first;
  await status(); form.querySelector('button').disabled=false;
  await preview();
  el('choices').replaceChildren();
  for(const name of (await api('services')).services) el('choices').append(new Option(name));
}
form.oninput=()=>{el('brightness').value=el('percent').value+' %';clearTimeout(timer);if(form.checkValidity())timer=setTimeout(preview,450);};
form.onsubmit=async e=>{e.preventDefault();try{await api('save',values()); await init();el('message').textContent='Einstellungen übernommen.';}catch(err){el('message').textContent=err.message;}};
init().catch(e=>el('message').textContent=e.message);
setInterval(()=>status().catch(e=>el('status').textContent=e.message),15000);
