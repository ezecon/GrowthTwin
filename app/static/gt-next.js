/* GrowthTwin UI 3.0 — dashboard analytics strip. Read-only: mirrors values the existing dashboard already renders. */
(()=>{
const $=id=>document.getElementById(id);
const bn='০১২৩৪৫৬৭৮৯',num=t=>{const v=parseFloat(String(t||'').replace(/[০-৯]/g,d=>bn.indexOf(d)).replace(/[^0-9.\-]/g,''));return isFinite(v)?v:null};
const M=[['sdMoisture','Measured','মাপা আর্দ্রতা',100,'%','--a-lime'],['sdPrediction','Predicted','মডেল অনুমান',100,'%','--a-sky'],['sdCorrected','Corrected','সংশোধিত',100,'%','--a-mint'],['sdTemperature','Air temp','তাপমাত্রা',50,'°C','--a-sun'],['sdHumidity','Humidity','বাতাসের আর্দ্রতা',100,'%','--a-clay']];
function build(){
  const anchor=document.querySelector('#gtSensorDash .sd-field');if(!anchor||$('gtCompare'))return;
  const c=document.createElement('article');c.id='gtCompare';c.className='sd-card sd-full gt-compare';
  const bn_=document.documentElement.lang!=='en';
  c.innerHTML='<div class="sd-row"><div><h3 style="margin:0">'+(bn_?'পাশাপাশি বিশ্লেষণ':'Side-by-side analysis')+'</h3><span class="sd-sub">'+(bn_?'মাপা, অনুমান ও সংশোধিত মান এবং পরিবেশ':'Measured, predicted, corrected and environment')+'</span></div><span class="sd-pill" id="gtGap">—</span></div><div class="gt-cols">'+
   M.map(m=>'<div class="gt-col" style="--c:var('+m[5]+')"><div class="gt-bar"><i data-k="'+m[0]+'"></i></div><b data-v="'+m[0]+'">—</b><span>'+(bn_?m[2]:m[1])+'</span></div>').join('')+'</div>';
  anchor.parentNode.insertBefore(c,anchor);update();
}
function update(){
  if(!$('gtCompare'))return;const vals={};
  M.forEach(m=>{const v=num($(m[0])&&$(m[0]).textContent);vals[m[0]]=v;
    const bar=document.querySelector('#gtCompare [data-k="'+m[0]+'"]'),lab=document.querySelector('#gtCompare [data-v="'+m[0]+'"]');
    bar.style.height=v==null?'0%':Math.max(2,Math.min(100,v/m[3]*100))+'%';lab.textContent=v==null?'—':(Math.round(v*10)/10)+m[4]});
  const g=$('gtGap'),a=vals.sdMoisture,b=vals.sdCorrected;
  g.textContent=(a==null||b==null)?'—':'Δ '+((b-a)>=0?'+':'')+(Math.round((b-a)*10)/10)+'%';
}
function init(){build();M.forEach(m=>{const e=$(m[0]);if(e&&!e._gt){e._gt=1;new MutationObserver(update).observe(e,{childList:true,characterData:true,subtree:true})}})}
document.addEventListener('DOMContentLoaded',init);window.addEventListener('load',init);document.addEventListener('gt-view',()=>setTimeout(init,50));
})();

/* ===== Dashboard: 3 fixed boxes (weather | sections | pump & everything else), no page scroll ===== */
(()=>{
const $=id=>document.getElementById(id),L=(b,e)=>document.documentElement.lang!=='en'?b:e;
const W={0:['☀️','পরিষ্কার','Clear'],1:['🌤','প্রায় পরিষ্কার','Mostly clear'],2:['⛅','আংশিক মেঘ','Partly cloudy'],3:['☁️','মেঘলা','Overcast'],45:['🌫','কুয়াশা','Fog'],51:['🌦','গুঁড়ি বৃষ্টি','Drizzle'],61:['🌧','বৃষ্টি','Rain'],65:['⛈','ভারী বৃষ্টি','Heavy rain'],80:['🌦','বৃষ্টির ঝাপটা','Showers'],95:['⛈','বজ্রসহ বৃষ্টি','Thunderstorm']};
const wx=c=>W[c]||W[Object.keys(W).filter(k=>k<=c).pop()]||W[0];
const SQ=[['#s1','🌱','চাষের পরামর্শ','Crop advice'],['#s2','◈','প্লট টুইন','Plot Twin'],['#fair-market','৳','ফেয়ার মার্কেট','FairMarket'],['#ai-assistant','✦','AI সহকারী','AI Assistant'],['#s3','☏','WhatsApp / SMS','WhatsApp / SMS'],['#s4','♧','কৃষকের ভরসা','Farmer outcomes'],['#x','♙','বিশেষজ্ঞ','Experts'],['#overview','▦','সব সেবা','All services'],['#top','⌂','হোম','Home']];
function shell(){
  const root=$('sentinel-monitor');if(!root||$('dash3'))return;
  const bar=root.querySelector('.gt-sensor-controlbar');if(!bar)return;
  const d=document.createElement('div');d.id='dash3';
  d.innerHTML='<section class="d3 d3-main" id="dashBox3"><div class="d3-tabs" id="d3Tabs"></div><div class="d3-body" id="d3Body"></div></section>';
  root.insertBefore(d,root.firstChild);root.classList.add('dash3on');
  const body=$('d3Body'),tabs=$('d3Tabs');
  // keep the original tab buttons (their logic is untouched); add two more
  const mt=bar.querySelector('.gt-sensor-tabs');
  const mk=(n,t)=>{const b=document.createElement('button');b.type='button';b.className='gt-sensor-tab';b.dataset.gtModule=n;b.textContent=t;b.setAttribute('role','tab');return b};
  const real=mk('real','📡 '+L('সেন্সর','Sensors')),mkt=mk('market','💹 '+L('দাম ও সংবাদ','Prices & news'));
  mt.insertBefore(real,mt.children[1]);mt.appendChild(mkt);
  tabs.appendChild(bar);
  const pane=document.createElement('div');pane.id='d3Market';pane.className='hidden';
  pane.innerHTML='<div class="d3-mk"><div><h5>'+L('আজকের ফসলের দাম','Crop prices today')+'</h5><ul id="dhPr"></ul><small id="dhPrS"></small></div><div><h5>'+L('কৃষি সংবাদ','Farm news')+'</h5><ul id="dhNw"></ul></div></div>';
  ['irrigation','solarflow','sensor-real-pane','sensor-simulation-pane'].forEach(i=>{const e=$(i);if(e)body.appendChild(e)});body.appendChild(pane);
  const old=root.querySelector('.gt-sentinel-wrap');if(old)old.classList.add('d3-gone');
  const sw=root.querySelector('.gt-source-switch-wrap');if(sw)sw.classList.add('d3-src');
  document.querySelectorAll('#sentinel-monitor [data-gt-module]').forEach(b=>b.addEventListener('click',()=>pane.classList.toggle('hidden',b.dataset.gtModule!=='market')));
  const ir=bar.querySelector('[data-gt-module="irrigation"]');ir&&setTimeout(()=>ir.click(),0);
  feed();
}
async function weather(){
  const go=async(la,lo)=>{try{const r=await(await fetch('https://api.open-meteo.com/v1/forecast?latitude='+la+'&longitude='+lo+'&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m&hourly=temperature_2m,precipitation_probability&daily=precipitation_probability_max,temperature_2m_max,temperature_2m_min,sunrise,sunset&timezone=auto&forecast_days=2')).json(),c=r.current,dd=r.daily,w=wx(c.weather_code);
    $('d3T').textContent=w[0]+' '+Math.round(c.temperature_2m)+'°';$('d3C').textContent=w[L(1,2)];$('d3F').textContent=L(' অনুভূত ',' feels ')+Math.round(c.apparent_temperature)+'°';
    const rain=dd.precipitation_probability_max[0],hm=t=>t.slice(11,16);
    $('d3S').innerHTML=[['💧',c.relative_humidity_2m+'%',L('আর্দ্রতা','Humidity')],['🌬',Math.round(c.wind_speed_10m)+' km/h',L('বাতাস','Wind')],['☔',rain+'%',L('বৃষ্টির সম্ভাবনা','Rain chance')],['↕',Math.round(dd.temperature_2m_min[0])+'–'+Math.round(dd.temperature_2m_max[0])+'°',L('নিম্ন–উচ্চ','Low–High')],['🌅',hm(dd.sunrise[0]),L('সূর্যোদয়','Sunrise')],['🌇',hm(dd.sunset[0]),L('সূর্যাস্ত','Sunset')]].map(s=>'<div><i>'+s[0]+'</i><b>'+s[1]+'</b><small>'+s[2]+'</small></div>').join('');
    const nowH=new Date().getHours(),hs=r.hourly,i0=Math.max(0,hs.time.findIndex(t=>+t.slice(11,13)>=nowH&&t.slice(0,10)===r.current.time.slice(0,10)));
    const ix=[...Array(8)].map((_,k)=>i0+k*2).filter(i=>i<hs.time.length),mx=Math.max(...ix.map(i=>hs.temperature_2m[i])),mn=Math.min(...ix.map(i=>hs.temperature_2m[i]));
    $('d3H').innerHTML=ix.map(i=>{const t=hs.temperature_2m[i],h=30+(mx===mn?20:(t-mn)/(mx-mn)*50);return '<div><small>'+Math.round(t)+'°</small><i style="height:'+h+'%"></i><em>'+(hs.precipitation_probability[i]||0)+'%</em><span>'+hs.time[i].slice(11,13)+'</span></div>'}).join('');
    $('d3Tip').textContent=rain>=60?L('বৃষ্টির সম্ভাবনা বেশি: আজ সেচ ও সার প্রয়োগ পিছিয়ে দিন।','High rain chance: hold irrigation and fertiliser today.'):c.temperature_2m>=35?L('অতিরিক্ত গরম: ভোরে বা সন্ধ্যায় সেচ দিন।','Very hot: irrigate early morning or evening.'):L('আবহাওয়া স্বাভাবিক: নির্ধারিত সেচ চালিয়ে যান।','Normal weather: keep your usual irrigation.')}
  catch(e){$('d3C').textContent=L('আবহাওয়া পাওয়া যায়নি','Weather unavailable');$('d3F').textContent=L(' ইন্টারনেট দেখুন',' check connection')}};
  go(23.87,90.40);if(navigator.geolocation)navigator.geolocation.getCurrentPosition(p=>go(p.coords.latitude,p.coords.longitude),()=>{},{timeout:4000});
}
async function feed(){
  try{const f=await(await fetch('/dashboard/feed')).json();
    $('dhPr').innerHTML=f.prices.slice(0,8).map(p=>'<li><span>'+p.crop+'</span><b>'+p.price+' <small>'+p.unit+'</small></b></li>').join('');
    $('dhPrS').textContent=f.prices_source==='live'?L('লাইভ বাজারদর','Live market data'):L('নমুনা দর — যাচাই করুন','Sample rates — verify');
    $('dhNw').innerHTML=f.news.slice(0,6).map(n=>'<li>'+(n.url?'<a href="'+n.url+'" target="_blank" rel="noopener">'+n.title+'</a>':n.title)+'</li>').join('')}
  catch(e){$('dhPr').innerHTML=$('dhNw').innerHTML='<li>'+L('ডেটা লোড হয়নি','Could not load')+'</li>'}
}
document.addEventListener('DOMContentLoaded',shell);window.addEventListener('load',shell);
})();

/* ===== Dashboard (Overview page): live weather + today's MOA crop prices above the section cards ===== */
(()=>{
const $=id=>document.getElementById(id),L=(b,e)=>document.documentElement.lang!=='en'?b:e;
const W={0:['☀️','পরিষ্কার','Clear'],1:['🌤','প্রায় পরিষ্কার','Mostly clear'],2:['⛅','আংশিক মেঘ','Partly cloudy'],3:['☁️','মেঘলা','Overcast'],45:['🌫','কুয়াশা','Fog'],51:['🌦','গুঁড়ি বৃষ্টি','Drizzle'],61:['🌧','বৃষ্টি','Rain'],65:['⛈','ভারী বৃষ্টি','Heavy rain'],80:['🌦','বৃষ্টির ঝাপটা','Showers'],95:['⛈','বজ্রসহ বৃষ্টি','Thunderstorm']};
const wx=c=>W[c]||W[Object.keys(W).filter(k=>k<=c).pop()]||W[0];
function build(){
  const h=$('dashLive');if(!h||h.dataset.b)return;h.dataset.b=1;
  h.innerHTML='<article class="dl-card dl-wx"><h4>'+L('আজকের আবহাওয়া','Today\'s weather')+'</h4><div class="dl-row"><div class="dl-now"><span id="dlT">—</span><b id="dlC">'+L('লোড হচ্ছে…','Loading…')+'</b><small id="dlF"></small></div><div class="dl-stats" id="dlS"></div></div><div class="dl-hr" id="dlH"></div><p class="dl-tip" id="dlTip"></p></article>'+
  '<article class="dl-card dl-pr"><h4>'+L('আজকের ফসলের দাম','Crop prices today')+'</h4><div class="dl-rot" id="dlP"><div class="dl-sub">'+L('লোড হচ্ছে…','Loading…')+'</div></div><div class="dl-dots" id="dlD"></div><div class="dl-foot"><small id="dlPS"></small><a href="#fair-market">'+L('ফেয়ার মার্কেটে যাচাই করুন','Check in FairMarket')+' ↗</a></div></article>';
  weather();prices();
}
async function weather(){
  const go=async(la,lo)=>{try{const r=await(await fetch('https://api.open-meteo.com/v1/forecast?latitude='+la+'&longitude='+lo+'&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m&hourly=temperature_2m,precipitation_probability&daily=precipitation_probability_max,temperature_2m_max,temperature_2m_min&timezone=auto&forecast_days=2')).json(),c=r.current,dd=r.daily,w=wx(c.weather_code),rain=dd.precipitation_probability_max[0];
    $('dlT').textContent=w[0]+' '+Math.round(c.temperature_2m)+'°';$('dlC').textContent=w[L(1,2)];$('dlF').textContent=L('অনুভূত ','Feels ')+Math.round(c.apparent_temperature)+'°';
    $('dlS').innerHTML=[['💧',c.relative_humidity_2m+'%',L('আর্দ্রতা','Humidity')],['🌬',Math.round(c.wind_speed_10m)+' km/h',L('বাতাস','Wind')],['☔',rain+'%',L('বৃষ্টির সম্ভাবনা','Rain')],['↕',Math.round(dd.temperature_2m_min[0])+'–'+Math.round(dd.temperature_2m_max[0])+'°',L('নিম্ন–উচ্চ','Low–High')]].map(s=>'<div><i>'+s[0]+'</i><b>'+s[1]+'</b><small>'+s[2]+'</small></div>').join('');
    const hs=r.hourly,n=new Date().getHours(),i0=Math.max(0,hs.time.findIndex(t=>t.slice(0,10)===c.time.slice(0,10)&&+t.slice(11,13)>=n)),ix=[...Array(8)].map((_,k)=>i0+k*2).filter(i=>i<hs.time.length),mx=Math.max(...ix.map(i=>hs.temperature_2m[i])),mn=Math.min(...ix.map(i=>hs.temperature_2m[i]));
    $('dlH').innerHTML=ix.map(i=>{const t=hs.temperature_2m[i];return '<div><small>'+Math.round(t)+'°</small><i style="height:'+(30+(mx===mn?20:(t-mn)/(mx-mn)*50))+'%"></i><em>'+(hs.precipitation_probability[i]||0)+'%</em><span>'+hs.time[i].slice(11,13)+'</span></div>'}).join('');
    $('dlTip').textContent=rain>=60?L('বৃষ্টির সম্ভাবনা বেশি: আজ সেচ ও সার প্রয়োগ পিছিয়ে দিন।','High rain chance: hold irrigation and fertiliser today.'):c.temperature_2m>=35?L('অতিরিক্ত গরম: ভোরে বা সন্ধ্যায় সেচ দিন।','Very hot: irrigate early morning or evening.'):L('আবহাওয়া স্বাভাবিক: নির্ধারিত সেচ চালিয়ে যান।','Normal weather: keep your usual irrigation.')}
  catch(e){$('dlC').textContent=L('আবহাওয়া পাওয়া যায়নি','Weather unavailable');$('dlF').textContent=L('ইন্টারনেট দেখুন','Check connection')}};
  go(23.87,90.40);if(navigator.geolocation)navigator.geolocation.getCurrentPosition(p=>go(p.coords.latitude,p.coords.longitude),()=>{},{timeout:4000});
}
let rot=null;
async function prices(){
  try{const f=await(await fetch('/dashboard/feed')).json(),moa=f.prices_source==='moa',P=f.prices.slice(0,12);
    $('dlPS').textContent=moa?L('সূত্র: কৃষি সেবা পোর্টাল (MOA)','Source: MOA Krishi Seba portal'):L('নমুনা দর — MOA ডেটা লোড করুন','Sample rates — load MOA data');
    if(!P.length){$('dlP').innerHTML='<div class="dl-sub">'+L('দাম নেই','No prices')+'</div>';return}
    let i=0;const box=$('dlP'),dots=$('dlD')||document.createElement('div');
    dots.innerHTML=P.map(()=>'<i></i>').join('');
    const draw=()=>{const p=P[i];box.innerHTML='<div class="dl-slide"><strong class="dl-crop">'+p.crop+'</strong><div class="dl-price">৳ '+p.price+'<small> / kg</small></div><small class="dl-m">'+(p.markets?p.markets+L(' বাজারের গড় · ',' markets avg · '):'')+(p.date||'')+'</small></div>';
      [...dots.children].forEach((d,k)=>d.classList.toggle('on',k===i))};
    draw();clearTimeout(rot);
    const next=()=>{const sl=box.firstChild;if(!document.body.contains(box))return;sl&&sl.classList.add('out');
      rot=setTimeout(()=>{i=(i+1)%P.length;draw();rot=setTimeout(next,5000)},450)};
    rot=setTimeout(next,5000)}
  catch(e){$('dlP').innerHTML='<div class="dl-sub">'+L('দাম লোড হয়নি','Could not load prices')+'</div>'}
}
document.addEventListener('DOMContentLoaded',build);window.addEventListener('load',build);
})();
