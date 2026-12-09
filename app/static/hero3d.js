/* GrowthTwin home hero: 3D chilli-farm scene (Three.js r128) + golden-chilli mini game.
   Needs #top, #hx-scene, #hx-hud, #hx-tag, #hx-tag2 in index.html; language comes from the app's 'gt-lang' event. */
(()=>{
const T={
 bn:{
  h:'ফসল বেচার আগে জেনে নিন, ন্যায্য দাম কত',
  s:'বোনার আগে ঝুঁকি দেখুন, প্রতিদিনের যত্ন লিখে রাখুন, আর দালালের দাম বাজারদরের সাথে মিলিয়ে নিন। অ্যাপ না থাকলেও SMS বা WhatsApp-এ চলে।',
  c1:'ন্যায্য দাম দেখুন',c2:'মাঠের যত্ন শুরু করুন',
  tag:'দালাল ৮০ ৳<br>ন্যায্য <b>১১১–১৩৩ ৳</b>/কেজি (মরিচ, উদাহরণ)',
  tag2:'সেচ পাম্প<br>পরের সেচ: <b>২ দিন পর</b> (উদাহরণ)',
  gl:'সোনালি মরিচ সংগ্রহ',gh:'ভাসমান সোনালি মরিচে ক্লিক বা ট্যাপ করুন',win:'🎉 ন্যায্য দাম আনলক! মরিচ ১১১–১৩৩ ৳/কেজি',lv:['নতুন চাষি','দক্ষ চাষি','মাঠের তারকা','মাঠের রাজা']},
 en:{
  h:'Know the fair price before you sell your crop',
  s:"Check risk before planting, log daily care, and compare a broker's offer with market prices. It works over SMS or WhatsApp too, no app needed.",
  c1:'Check a price',c2:'Start field care',
  tag:'Broker 80 ৳<br>Fair <b>111–133 ৳</b>/kg (chilli, example)',
  tag2:'Irrigation pump<br>Next watering: <b>in 2 days</b> (example)',
  gl:'Golden chillies collected',gh:'Click or tap the floating golden chillies',win:'🎉 Fair price unlocked! Chilli 111–133 ৳/kg',lv:['Seedling farmer','Skilled farmer','Field star','Field champion']}
};
const hero=document.getElementById('top'),cv=document.getElementById('hx-scene');
const tag=document.getElementById('hx-tag'),tag2=document.getElementById('hx-tag2');
let L='bn';try{L=localStorage.getItem('gt_lang')==='en'?'en':'bn'}catch(e){}
const setL=l=>{L=l;hero.querySelectorAll('[data-i]').forEach(e=>e.textContent=T[l][e.dataset.i]);tag.innerHTML=T[l].tag;tag2.innerHTML=T[l].tag2};
setL(L);
document.addEventListener('gt-lang',e=>{setL(e.detail==='en'?'en':'bn');try{hud()}catch(e){}});

if(!window.THREE)return;
let R;try{R=new THREE.WebGLRenderer({canvas:cv,antialias:true})}catch(e){return}
const reduce=matchMedia('(prefers-reduced-motion:reduce)').matches;
R.setPixelRatio(Math.min(devicePixelRatio,2));
const S=new THREE.Scene(),C=new THREE.PerspectiveCamera(50,1,.1,500);
S.fog=new THREE.Fog(0xf2c6a0,30,125);
const M=(c,o)=>new THREE.MeshLambertMaterial(Object.assign({color:c,flatShading:true},o));
const rnd=(a,b)=>a+Math.random()*(b-a);

S.add(new THREE.Mesh(new THREE.SphereGeometry(300,24,16),new THREE.ShaderMaterial({side:THREE.BackSide,depthWrite:false,fog:false,
 uniforms:{a:{value:new THREE.Color(0x0d3a4a)},b:{value:new THREE.Color(0xf6c295)}},
 vertexShader:'varying float h;void main(){h=normalize(position).y;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
 fragmentShader:'varying float h;uniform vec3 a,b;void main(){gl_FragColor=vec4(mix(b,a,smoothstep(0.,.55,h)),1.);}'})));
S.add(new THREE.HemisphereLight(0xffe6c8,0x3a5a2a,.95));
const sun=new THREE.DirectionalLight(0xffd29a,1.1);sun.position.set(-30,18,-40);S.add(sun);
const gc=document.createElement('canvas');gc.width=gc.height=128;
{const x=gc.getContext('2d'),g=x.createRadialGradient(64,64,0,64,64,64);g.addColorStop(0,'rgba(255,244,200,1)');g.addColorStop(.25,'rgba(255,214,140,.55)');g.addColorStop(1,'rgba(255,190,120,0)');x.fillStyle=g;x.fillRect(0,0,128,128)}
const glow=new THREE.Sprite(new THREE.SpriteMaterial({map:new THREE.CanvasTexture(gc),fog:false,depthWrite:false,blending:THREE.AdditiveBlending}));
glow.scale.set(95,95,1);glow.position.set(-48,16,-170);S.add(glow);

const tc=document.createElement('canvas');tc.width=64;tc.height=4;
{const q=tc.getContext('2d');q.fillStyle='#4f8034';q.fillRect(0,0,64,4);q.fillStyle='#35571f';q.fillRect(0,0,24,4)}
const gt=new THREE.CanvasTexture(tc);gt.wrapS=gt.wrapT=THREE.RepeatWrapping;gt.repeat.set(285,1);
const ground=new THREE.Mesh(new THREE.PlaneGeometry(400,400),new THREE.MeshLambertMaterial({map:gt}));ground.rotation.x=-Math.PI/2;S.add(ground);

/* chili plants: foliage, ripening fruit (green, orange, red) and white flowers */
const plants=[];
for(let k=-9;k<9;k++)for(let z=-62;z<9;z+=1.1)plants.push({x:k*1.4+.7+rnd(-.08,.08),z:z+rnd(-.2,.2),s:rnd(.8,1.15)});
const fg=new THREE.IcosahedronGeometry(.42,0);fg.scale(1,.85,1);fg.translate(0,.45,0);
const foliage=new THREE.InstancedMesh(fg,M(0xffffff),plants.length);
const cg=new THREE.ConeGeometry(.05,.24,5);cg.rotateX(Math.PI);cg.translate(0,-.12,0);
const chili=new THREE.InstancedMesh(cg,M(0xffffff),plants.length*2);
const flg=new THREE.SphereGeometry(.05,5,4);
const flowers=new THREE.InstancedMesh(flg,M(0xfffaf0),plants.length);
const col=new THREE.Color(),ripe=[0x4a9a2e,0x4a9a2e,0xe08a2a,0xd6322b,0xd6322b];
plants.forEach((p,i)=>{foliage.setColorAt(i,col.setHSL(rnd(.26,.31),rnd(.5,.65),rnd(.26,.36)));
 chili.setColorAt(i*2,col.set(ripe[Math.floor(Math.random()*5)]));chili.setColorAt(i*2+1,col.set(ripe[Math.floor(Math.random()*5)]))});
S.add(foliage,chili,flowers);
const P=new THREE.Object3D(),c1=new THREE.Object3D(),c2=new THREE.Object3D(),c3=new THREE.Object3D();P.add(c1,c2,c3);
c1.position.set(.25,.4,.1);c2.position.set(-.2,.34,-.2);c3.position.set(.05,.82,.18);
function sway(t){
 plants.forEach((p,i)=>{
  P.position.set(p.x,0,p.z);P.scale.set(p.s,p.s*.9,p.s);
  P.rotation.set(Math.sin(t*1.1+p.z*.4)*.05,0,Math.sin(t*1.3+p.x*.5+p.z*.3)*.09);
  P.updateMatrixWorld(true);
  foliage.setMatrixAt(i,P.matrixWorld);chili.setMatrixAt(i*2,c1.matrixWorld);chili.setMatrixAt(i*2+1,c2.matrixWorld);flowers.setMatrixAt(i,c3.matrixWorld);
 });
 foliage.instanceMatrix.needsUpdate=chili.instanceMatrix.needsUpdate=flowers.instanceMatrix.needsUpdate=true;
}

/* far paddy, palms, hut */
const tg=new THREE.ConeGeometry(.5,1.6,5);tg.translate(0,.8,0);
const paddy=new THREE.InstancedMesh(tg,M(0xffffff),1300),D=new THREE.Object3D();
for(let i=0;i<1300;i++){D.position.set(rnd(-120,120),0,rnd(-135,-64));D.rotation.set(0,rnd(0,6),0);D.scale.set(rnd(.8,1.5),rnd(.8,1.4),rnd(.8,1.5));D.updateMatrix();paddy.setMatrixAt(i,D.matrix);paddy.setColorAt(i,col.setHSL(rnd(.14,.2),rnd(.45,.6),rnd(.4,.5)))}
S.add(paddy);
const palms=[];
for(let i=0;i<12;i++){
 const g=new THREE.Group(),h=rnd(6,9);
 const tr=new THREE.Mesh(new THREE.CylinderGeometry(.16,.28,h,6),M(0x6b4a2c));tr.position.y=h/2;g.add(tr);
 for(let j=0;j<7;j++){const f=new THREE.Mesh(new THREE.ConeGeometry(.28,3.4,4),M(0x2f6b2a));f.geometry.translate(0,1.7,0);f.position.y=h;f.rotation.set(1.2,j*.9,0,'YXZ');g.add(f)}
 g.position.set(rnd(-70,70),0,rnd(-110,-70));g.userData.o=rnd(0,6);palms.push(g);S.add(g);
}
const hut=new THREE.Group();
{const w=new THREE.Mesh(new THREE.BoxGeometry(4,2,3),M(0xc79a5f));w.position.y=1;const r=new THREE.Mesh(new THREE.ConeGeometry(3.5,1.7,4),M(0x8a8f93));r.position.y=2.85;r.rotation.y=Math.PI/4;hut.add(w,r);hut.position.set(13,0,-30);S.add(hut)}

/* irrigation canal with banks, and a pump with pipe */
const canal=new THREE.Mesh(new THREE.PlaneGeometry(1.8,90),new THREE.MeshLambertMaterial({color:0x3f9db5}));
canal.rotation.x=-Math.PI/2;canal.position.set(-15,.04,-38);S.add(canal);
for(const dx of[-1.2,1.2]){const b=new THREE.Mesh(new THREE.BoxGeometry(.6,.14,90),M(0x7a5a38));b.position.set(-15+dx,.05,-38);S.add(b)}
const pump=new THREE.Group();
{const bx=new THREE.Mesh(new THREE.BoxGeometry(.9,.7,.7),M(0x2f6f8a));bx.position.y=.35;
 const pp=new THREE.Mesh(new THREE.CylinderGeometry(.09,.09,1.6,8),M(0x8a8f93));pp.rotation.z=Math.PI/2;pp.position.set(-.9,.6,0);
 const dr=new THREE.Mesh(new THREE.CylinderGeometry(.14,.14,.5,8),M(0x444a4d));dr.position.set(.1,.95,0);
 pump.add(bx,pp,dr);pump.position.set(-13.4,0,-9)}
S.add(pump);

/* sun-drying red chilies by the hut, sacks and crates, scarecrow */
const dry=new THREE.Group();
{const mat=new THREE.Mesh(new THREE.BoxGeometry(3.4,.06,2.2),M(0xa8743a));mat.position.y=.04;dry.add(mat);
 const dg=cg.clone();dg.scale(1.3,1.3,1.3);const dc=new THREE.InstancedMesh(dg,M(0xc3281f),150);
 for(let i=0;i<150;i++){D.position.set(rnd(-1.5,1.5),.1,rnd(-.95,.95));D.rotation.set(0,rnd(0,6),Math.PI/2+rnd(-.3,.3));D.scale.set(1,1,1);D.updateMatrix();dc.setMatrixAt(i,D.matrix)}
 dry.add(dc);dry.position.set(8.6,0,-27.5);S.add(dry)}
for(let i=0;i<3;i++){const s=new THREE.Mesh(new THREE.CylinderGeometry(.22,.3,.6,7),M(0xd8c59a));s.position.set(-4.3+i*.55,.3,-6.2);S.add(s)}
for(let i=0;i<2;i++){const c=new THREE.Mesh(new THREE.BoxGeometry(.7,.35,.5),M(0x9a6b34));c.position.set(-2.8,.18+i*.35,-5.3);S.add(c);
 const t=new THREE.Mesh(new THREE.SphereGeometry(.28,7,5),M(0xd6322b));t.scale.y=.45;t.position.set(-2.8,.4+i*.35,-5.3);S.add(t)}
const sc=new THREE.Group();
{const po=new THREE.Mesh(new THREE.CylinderGeometry(.05,.05,2.2,5),M(0x6b4a2c));po.position.y=1.1;
 const ar=new THREE.Mesh(new THREE.CylinderGeometry(.04,.04,1.6,5),M(0x6b4a2c));ar.rotation.z=Math.PI/2;ar.position.y=1.55;
 const sh=new THREE.Mesh(new THREE.BoxGeometry(.5,.7,.25),M(0xb9573a));sh.position.y=1.35;
 const hd=new THREE.Mesh(new THREE.SphereGeometry(.2,8,6),M(0xd8c59a));hd.position.y=2;
 const ht=new THREE.Mesh(new THREE.ConeGeometry(.3,.22,8),M(0xd9b96a));ht.position.y=2.22;
 sc.add(po,ar,sh,hd,ht);sc.position.set(7,0,-12);S.add(sc)}

/* clouds and birds */
const cm=new THREE.MeshBasicMaterial({color:0xfff1e0,transparent:true,opacity:.85,fog:false}),clouds=[];
for(let i=0;i<7;i++){const g=new THREE.Group();for(let j=0;j<5;j++){const s=new THREE.Mesh(new THREE.SphereGeometry(rnd(5,9),8,6),cm);s.position.set(j*7-14,rnd(-1,2),rnd(-3,3));s.scale.y=.45;g.add(s)}
 g.position.set(rnd(-180,180),rnd(34,55),rnd(-190,-130));g.userData.v=rnd(.5,1.2);clouds.push(g);S.add(g)}
const wm=new THREE.MeshBasicMaterial({color:0x1d2b2e,side:THREE.DoubleSide,fog:false}),birds=[];
for(let i=0;i<7;i++){const g=new THREE.Group(),wg=new THREE.PlaneGeometry(.9,.25);
 const a=new THREE.Mesh(wg,wm),b=new THREE.Mesh(wg,wm);a.geometry.translate(-.45,0,0);b.geometry=wg.clone().translate(.45,0,0);g.add(a,b);g.userData={a,b,v:rnd(3,5.5),o:rnd(0,6)};
 g.position.set(rnd(-60,60),rnd(15,26),rnd(-95,-40));birds.push(g);S.add(g)}

/* game: collect floating golden chillies */
const GT=new THREE.CanvasTexture(gc),gold=[],parts=[],rc=new THREE.Raycaster(),ndc=new THREE.Vector2(),hudEl=document.getElementById('hx-hud');
const gBody=new THREE.ConeGeometry(.2,.8,6);gBody.rotateX(Math.PI);
const place3=g=>{g.position.set(rnd(-9,9),rnd(1.5,4.2),rnd(-24,-7));g.userData.by=g.position.y};
for(let i=0;i<7;i++){
 const g=new THREE.Group(),b=new THREE.Mesh(gBody,M(0xffc21a,{emissive:0xb06a00})),st=new THREE.Mesh(new THREE.CylinderGeometry(.04,.04,.25,5),M(0x2f7a2a)),
  sp=new THREE.Sprite(new THREE.SpriteMaterial({map:GT,fog:false,depthWrite:false,blending:THREE.AdditiveBlending}));
 st.position.y=.5;sp.scale.set(2.2,2.2,1);g.add(b,st,sp);g.rotation.z=.4;
 g.userData={gold:true,on:true,o:rnd(0,6),t:0};place3(g);gold.push(g);S.add(g);
}
const pm=new THREE.MeshBasicMaterial({color:0xffd24a,fog:false}),pg=new THREE.SphereGeometry(.09,5,4);
for(let i=0;i<14;i++){const p=new THREE.Mesh(pg,pm);p.visible=false;p.userData={v:new THREE.Vector3(),life:0};parts.push(p);S.add(p)}
let n=0;
function respawn(g){place3(g);g.userData.on=true;g.visible=true}
function collect(g){
 n++;g.userData.on=false;g.visible=false;g.userData.t=2.5;
 if(reduce)respawn(g);
 else parts.forEach(p=>{p.position.copy(g.position);p.userData.v.set(rnd(-3,3),rnd(1,5),rnd(-3,3));p.userData.life=.7;p.visible=true});
 hud();if(reduce){game(2,0);R.render(S,C)}
}
function game(t,dt){
 gold.forEach(g=>{const u=g.userData;
  if(u.on){g.position.y=u.by+Math.sin(t*1.6+u.o)*.25;g.rotation.y=t*1.5+u.o;g.scale.setScalar(1.5+Math.sin(t*3+u.o)*.1)}
  else{u.t-=dt;if(u.t<=0)respawn(g)}});
 parts.forEach(p=>{const u=p.userData;if(u.life>0){u.life-=dt;p.position.addScaledVector(u.v,dt);u.v.y-=7*dt;p.scale.setScalar(Math.max(u.life,0)/.7+.01);if(u.life<=0)p.visible=false}});
}
hero.addEventListener('pointerdown',e=>{
 if(e.target.closest&&e.target.closest('a,button,aside'))return;
 const r=cv.getBoundingClientRect();if(!r.width)return;
 ndc.set((e.clientX-r.left)/r.width*2-1,-((e.clientY-r.top)/r.height)*2+1);rc.setFromCamera(ndc,C);
 for(const h of rc.intersectObjects(gold,true)){let o=h.object;while(o&&!o.userData.gold)o=o.parent;if(o&&o.userData.on){collect(o);break}}
});
function hud(){
 const l=T[L],i=n<3?0:n<6?1:n<10?2:3;
 document.getElementById('hx-sc').textContent=Math.min(n,10)+'/10';
 document.getElementById('hx-bf').style.width=Math.min(n,10)*10+'%';
 document.getElementById('hx-lv').textContent=l.lv[i];
 document.getElementById('hx-hint').textContent=n>=10?l.win:l.gh;
 hudEl.classList.toggle('win',n>=10);
}
hud();hudEl.style.display='block';

/* vehicles and farm accessories (no text added; existing labels and score card stay clear) */
const bx=(w,h,d,c,x,y,z)=>{const m=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),M(c));m.position.set(x,y,z);return m};
const cy=(r,h,c,x,y,z,side)=>{const m=new THREE.Mesh(new THREE.CylinderGeometry(r,r,h,12),M(c));m.position.set(x,y,z);if(side)m.rotation.z=Math.PI/2;return m};
function wheel(r,w,x,y,z,list){
 const g=new THREE.Group();g.position.set(x,y,z);g.add(cy(r,w,0x1f1f1f,0,0,0,1),cy(r*.5,w+.03,0xd9a21b,0,0,0,1));
 for(let i=0;i<10;i++){const a=i/10*Math.PI*2,l=bx(w,.09,.14,0x151515,0,r*Math.cos(a),r*Math.sin(a));l.rotation.x=a;g.add(l)}
 if(list)list.push({g,r});return g;
}
/* tractor driving along the track on the right, with a driver */
const tr=new THREE.Group(),trW=[];
tr.add(bx(1.1,.5,2.6,0x2b2b2b,0,.9,0),bx(1,.7,1.3,0xc92f22,0,1.3,1),bx(.5,.1,.5,0x222222,0,1.5,-.55),bx(1.4,.08,1.3,0x2f6f8a,0,2.95,-.55),
 cy(.05,.9,0x444444,.3,2.05,1.2),cy(.22,.1,0x888888,0,1.9,.4,0));
for(const sx of[-.62,.62])for(const sz of[-1.1,.1])tr.add(cy(.04,1.4,0x444444,sx,2.25,sz));
for(const sx of[-1,1]){tr.add(wheel(.75,.45,sx*.95,.75,-.7,trW));tr.add(wheel(.42,.25,sx*.8,.42,1.5,trW))}
const dr=farmer(0x2f6f8a,0x333333);dr.scale.setScalar(.85);dr.position.set(0,.92,-.55);
dr.L.rotation.x=dr.R.rotation.x=-1.5;dr.AL.rotation.x=dr.AR.rotation.x=-1.2;tr.add(dr);
tr.scale.setScalar(1.4);S.add(tr);
let tz=-34,td=1;
/* parked power tiller with rotary blades */
const pt=new THREE.Group();
pt.add(bx(.7,.6,.9,0x2a8f4a,0,1,0),bx(.5,.35,.5,0x555555,0,1.45,.1),cy(.12,.8,0x555555,0,.5,.55,1));
for(let i=0;i<8;i++){const a=i/8*Math.PI*2,b=bx(.8,.05,.3,0xb8b8b8,0,.5+.55*Math.cos(a),.55+.55*Math.sin(a));b.rotation.x=a;pt.add(b)}
for(const sx of[-.3,.3]){const h=bx(.06,.06,1.7,0x222222,sx,1.35,-1.1);h.rotation.x=.3;pt.add(h)}
pt.add(bx(.8,.06,.06,0x222222,0,1.6,-1.9));pt.position.set(11.5,0,-20);pt.rotation.y=.6;pt.scale.setScalar(1.3);S.add(pt);
/* wheelbarrow full of chillies, knapsack sprayer, electric pole, straw stack */
const wb=new THREE.Group(),hp=new THREE.Mesh(new THREE.SphereGeometry(.3,8,6),M(0xd6322b));hp.scale.y=.5;hp.position.y=.78;
wb.add(bx(.7,.3,.9,0x2f6f8a,0,.55,0),hp,cy(.25,.08,0x222222,0,.25,.6,1),bx(.05,.05,.9,0x8a5a2b,-.25,.6,-.7),bx(.05,.05,.9,0x8a5a2b,.25,.6,-.7));
wb.position.set(2.8,0,-5.2);wb.rotation.y=.3;S.add(wb);
const sp2=new THREE.Group();sp2.add(cy(.2,.5,0x3b78c0,0,.25,0),cy(.05,.3,0x222222,0,.62,0),bx(.04,.04,.9,0x222222,.2,.4,.4));sp2.position.set(5.2,0,-6.4);S.add(sp2);
const pole=new THREE.Group();pole.add(cy(.12,7,0x6b6b6b,0,3.5,0),bx(2,.1,.1,0x4a3a2a,0,6.6,0),bx(1.2,.1,.1,0x4a3a2a,0,5.9,0));pole.position.set(15,0,-11);S.add(pole);
const hay=new THREE.Mesh(new THREE.ConeGeometry(1.4,2.2,8),M(0xd9c27a));hay.position.set(9.5,1.1,-34);S.add(hay);
function veh(t,dt){
 tz+=td*1.4*dt;if(tz>-14)td=-1;if(tz<-34)td=1;
 tr.position.set(17.5,Math.sin(t*14)*.01,tz);tr.rotation.y=td>0?0:Math.PI;
 trW.forEach(w=>{w.g.rotation.x+=dt/w.r});
}

function farmer(shirt,lungi){
 const g=new THREE.Group(),sk=M(0xb5784b);
 const limb=(par,x,y,w,h,m)=>{const p=new THREE.Group();p.position.set(x,y,0);const b=new THREE.Mesh(new THREE.BoxGeometry(w,h,w),m);b.position.y=-h/2;p.add(b);par.add(p);return p};
 g.L=limb(g,-.13,.8,.18,.8,sk);g.R=limb(g,.13,.8,.18,.8,sk);
 const lu=new THREE.Mesh(new THREE.CylinderGeometry(.27,.33,.55,8),M(lungi));lu.position.y=.85;g.add(lu);
 const up=new THREE.Group();up.position.y=.95;g.add(up);g.up=up;
 const to=new THREE.Mesh(new THREE.BoxGeometry(.46,.62,.26),M(shirt));to.position.y=.31;up.add(to);
 const hd=new THREE.Mesh(new THREE.SphereGeometry(.15,10,8),sk);hd.position.y=.76;up.add(hd);
 const hat=new THREE.Mesh(new THREE.ConeGeometry(.34,.24,10),M(0xd9b96a));hat.position.y=.93;up.add(hat);
 g.AL=limb(up,-.3,.58,.12,.55,sk);g.AR=limb(up,.3,.58,.12,.55,sk);
 return g;
}
const f1=farmer(0x3b6fb0,0x7a3b2e),f2=farmer(0xe8e1cf,0x2c5d63),f3=farmer(0xc2563a,0x3a3a5c);
f1.position.set(-2.8,0,-4);f1.rotation.y=Math.PI/2;
f3.position.set(4.2,0,-7);f3.rotation.y=-.45;
const basket=new THREE.Group();
{const b=new THREE.Mesh(new THREE.CylinderGeometry(.3,.22,.25,10),M(0xa8743a));const t=new THREE.Mesh(new THREE.SphereGeometry(.26,8,6),M(0xd6322b));t.scale.y=.5;t.position.y=.14;basket.add(b,t);basket.position.y=1.1;f2.up.add(basket)}
S.add(f1,f2,f3);
let zw=-34,dir=1;

const V=new THREE.Vector3();let mx=0,my=0,last=0;
hero.addEventListener('pointermove',e=>{const r=cv.getBoundingClientRect();if(!r.width)return;mx=(e.clientX-r.left)/r.width-.5;my=(e.clientY-r.top)/r.height-.5});
let W0=0,H0=0;
function size(){const w=hero.clientWidth,h=hero.clientHeight;if(!w||!h||(w===W0&&h===H0))return false;W0=w;H0=h;R.setSize(w,h,false);C.aspect=w/h;C.fov=w/h<1?64:50;C.updateProjectionMatrix();return true}
size();
const place=(el,x,y,z,dx,dy)=>{V.set(x,y,z).project(C);el.style.transform=`translate(${(V.x*.5+.5)*W0+dx}px,${(-V.y*.5+.5)*H0+dy}px)`};
function update(t,dt){
 sway(t);
 f1.up.rotation.x=.95+Math.sin(t*2.2)*.1;f1.AL.rotation.x=-.45+Math.sin(t*4.4)*.4;f1.AR.rotation.x=-.45+Math.sin(t*4.4+1.6)*.4;
 zw+=dir*1.3*dt;if(zw>-2)dir=-1;if(zw<-34)dir=1;
 const ph=t*4.2;f2.position.set(0,Math.abs(Math.sin(ph))*.04,zw);f2.rotation.y=dir>0?0:Math.PI;
 f2.L.rotation.x=Math.sin(ph)*.55;f2.R.rotation.x=-Math.sin(ph)*.55;f2.AL.rotation.x=f2.AR.rotation.x=-2.75;
 f3.AR.rotation.z=-2.5+Math.sin(t*5)*.35;f3.AL.rotation.x=Math.sin(t*1.5)*.08;f3.up.rotation.z=Math.sin(t*1.2)*.03;
 sc.rotation.z=Math.sin(t*1.4)*.05;game(t,dt);veh(t,dt);
 canal.material.color.setHSL(.53,.5,.45+Math.sin(t*1.5)*.03);
 palms.forEach(p=>{p.rotation.z=Math.sin(t*.9+p.userData.o)*.025});
 clouds.forEach(c=>{c.position.x+=c.userData.v*dt;if(c.position.x>200)c.position.x=-200});
 birds.forEach(b=>{const u=b.userData;b.position.x+=u.v*dt;b.position.y+=Math.sin(t*.7+u.o)*.01;if(b.position.x>70)b.position.x=-70;
  const f=Math.sin(t*8+u.o)*.6;u.a.rotation.z=f;u.b.rotation.z=-f});
 C.position.set(Math.sin(t*.12)*1.6+mx*1.2,3.1-my*.3+Math.sin(t*.2)*.15,11);C.lookAt(0,6.8,-42);
 place(tag,-2.8,2.2+Math.sin(t*2.2)*.05,-4,18,-64);
 place(tag2,-13.4,1.6,-9,14,-50);
}
function loop(ms){requestAnimationFrame(loop);const t=ms/1000,dt=Math.min(t-last,.05);last=t;if(document.hidden||!hero.clientWidth)return;size();update(t,dt);R.render(S,C)}
if(reduce){const ro=new ResizeObserver(()=>{if(size()){update(2,0);R.render(S,C)}});ro.observe(hero);tag.style.opacity=tag2.style.opacity=1}
else{requestAnimationFrame(loop);setTimeout(()=>tag.style.opacity=tag2.style.opacity=1,1200)}
})();
