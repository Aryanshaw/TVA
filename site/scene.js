import * as T from 'three';
/* One fixed scene behind the page: a moving gradient, and a drawer of source files that the scroll takes apart and puts back. */
const $=s=>document.querySelector(s),cv=$('#gl'),tag=$('#tag'),caps=[...document.querySelectorAll('.cap')],still=matchMedia('(prefers-reduced-motion: reduce)').matches;
const r=new T.WebGLRenderer({canvas:cv,antialias:true});r.setPixelRatio(Math.min(devicePixelRatio,2));r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;
const sc=new T.Scene(),cam=new T.PerspectiveCamera(27,1,.1,100);

const bg=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({depthTest:false,depthWrite:false,uniforms:{t:{value:0},v:{value:0},s:{value:0}},
vertexShader:'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,1.,1.);}',
fragmentShader:`varying vec2 u;uniform float t,v,s;
float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
void main(){vec2 p=u;
 float a=n(p*1.7+vec2(t*.05,s*1.3)),b=n(p*2.3+vec2(4.+a*1.6,-t*.06+s*.9)),c=n(p*3.1+vec2(b*2.,t*.04+7.));
 float d=mix(u.x,(1.-u.y)*.96,v);
 float k=smoothstep(.36,1.12,d+(b-.5)*.55*smoothstep(.2,.7,d)+(1.-u.y)*.16*(1.-v));
 vec3 c1=vec3(.085,.16,.80),c2=vec3(.22,.42,1.),c3=vec3(.47,.76,1.),c4=vec3(1.,.64,.80),c5=vec3(1.,.82,.64);
 vec3 o=mix(c1,c2,smoothstep(0.,.32,k));o=mix(o,c3,smoothstep(.22,.55,k));o=mix(o,c4,smoothstep(.45,.80,k));o=mix(o,c5,smoothstep(.74,1.,k));
 o+=(c-.5)*.09*smoothstep(.1,.5,k)-.035*a*(1.-k);
 vec2 q=gl_FragCoord.xy/3.,g=q-vec2(t*14.,sin(q.x*.04-t)*4.);
 o+=(n(g)-.5)*.08*(1.+.6*sin(q.x*.025+q.y*.012-t*1.4));gl_FragColor=vec4(o,1.);}`}));
bg.frustumCulled=false;bg.renderOrder=-1;sc.add(bg);

sc.add(new T.HemisphereLight(0xffffff,0xa9b6ff,2));
const sun=new T.DirectionalLight(0xfff4ec,2);sun.position.set(-5,9,8);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.radius=7;sun.shadow.bias=-.0006;Object.assign(sun.shadow.camera,{left:-9,right:9,top:9,bottom:-9,far:34});sc.add(sun,sun.target);
const root=new T.Group(),grp=new T.Group();sc.add(root);root.add(grp);
const floor=new T.Mesh(new T.PlaneGeometry(40,40),new T.ShadowMaterial({color:0x0b1a80,opacity:.3}));floor.rotation.x=-Math.PI/2;floor.position.y=-1.52;floor.receiveShadow=true;root.add(floor);

const SW=2.7,SH=3,N=24,GAP=.3,hot={9:['api/app/reports.py:6','Database queries outside crud.py'],16:['web/src/Card.tsx:14','No hardcoded colors']};
let seed=9;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
const TINT=['#1A2FD8','#3F74FF','#E8559A','#F08A4B','#8A5CF0','#18A7C9'];
function page(name,bad,col){const c=document.createElement('canvas');c.width=540;c.height=600;const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,540,600);
  x.fillStyle=col;x.fillRect(0,0,540,70);x.fillStyle='#fff';x.font='600 28px "JetBrains Mono",monospace';x.fillText(name,28,45);
  let ind=0;for(let i=0;i<20;i++){const y=98+i*24.5;x.fillStyle='#c3cbe8';x.fillRect(28,y,14,8);if(i===bad)continue;if(rnd()<.14){ind=0;continue}
    let px=66+ind*30;const n=1+rnd()*3|0;for(let k=0;k<=n;k++){const w=26+rnd()*88;if(px+w>505)break;x.fillStyle=k===0?col:['#1a2050','#1a2050','#96a0cc','#7f8cc4'][rnd()*4|0];x.beginPath();x.roundRect(px,y,w,11,5);x.fill();px+=w+10}ind=Math.max(0,Math.min(3,ind+(rnd()*3|0)-(ind?1:0)))}
  const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return t}
const names=['auth.py','cache.ts','charts.tsx','client.ts','crud.py','db.py','dates.ts','events.py','health.py','reports.py','jobs.py','layout.tsx','mailer.py','models.py','nav.tsx','orders.py','Card.tsx','routes.py','search.py','store.ts','tasks.py','theme.ts','users.py','utils.ts'];
const geo=new T.BoxGeometry(SW,SH,.045),S=[];
function build(){for(let i=0;i<N;i++){const h=hot[i],col=TINT[(i*5+((i/6)|0))%6],e=new T.MeshStandardMaterial({color:new T.Color(col).lerp(new T.Color('#fff'),.62),roughness:.8});
  const m=new T.Mesh(geo,[e,e,e,e,new T.MeshStandardMaterial({map:page(names[i],h?7:-1,col),roughness:.75}),e]);m.castShadow=m.receiveShadow=true;grp.add(m);
  const j=i===9?12:i<9?i:i<=12?i-1+0:i, s={m,h,gx:(j%5-2)*1.55+(rnd()-.5)*.22,gy:(2-(j/5|0))*1.76+(rnd()-.5)*.25,gz:(rnd()-.5)*1.6,ph:rnd()*6.28,rz:(rnd()-.5)*.16};
  if(h){const mk=(c,z)=>{const g=new T.PlaneGeometry(2.2,.13);g.translate(1.1,0,0);const q=new T.Mesh(g,new T.MeshBasicMaterial({color:c}));q.position.set(-1.05,SH/2-(98+7*24.5+5)/600*SH,z);m.add(q);return q};s.dark=mk(0x1a2050,.024);s.dark.scale.x=.72;s.dark.scale.y=.45;s.red=mk(0xe0182d,.027);s.red.scale.set(.001,1.4,1)}
  S.push(s)}}

let mx=0,my=0,tx=0,ty=0;addEventListener('pointermove',e=>{tx=e.clientX/innerWidth-.5;ty=e.clientY/innerHeight-.5},{passive:true});
const cl=x=>Math.min(1,Math.max(0,x)),ez=x=>{x=cl(x);return x*x*(3-2*x)},rg=(x,a,b)=>ez((x-a)/(b-a)),mix=(a,b,k)=>a+(b-a)*k,V=new T.Vector3();
let vw=0,vh=0,dim={},sp=0;
function size(){vw=innerWidth;vh=innerHeight;r.setSize(vw,vh,false);cam.aspect=vw/vh;cam.updateProjectionMatrix();
  const top=e=>e.getBoundingClientRect().top+scrollY,q=$('#story'),l=$('#lite');dim={st:top(q),se:top(q)+q.offsetHeight-vh,lt:top(l),lb:top(l)+l.offsetHeight,en:top($('#end'))}}
const LOOP=15,start={9:3.3,16:8.6};
function frame(t){
  const y=scrollY;if(y>dim.lt&&y+vh<dim.lb){tag.style.opacity=0;return}
  mx+=(tx-mx)*.05;my+=(ty-my)*.05;
  const nar=vw<900,p=still?(y<dim.st*.5?-1:.55):(y-dim.st)/(dim.se-dim.st),end=y>dim.lt;
  sp+=((end?1.1:cl(p))-sp)*(still?1:.12);const q=end?1.1:p<0?p:sp;
  caps.forEach((c,i)=>c.classList.toggle('on',!end&&p<1.05&&[p>.03&&p<.31,p>=.31&&p<.66,p>=.66][i]));
  const a=end?0:rg(q,-.12,.16)*(1-rg(q,.74,.96)),f=end?0:rg(q,.30,.44)*(1-rg(q,.70,.82)),red=rg(q,.40,.47)*(1-rg(q,.60,.66));
  // files leave with the page after the story, and come up again with the last section
  const wh=7.4,off=end?-(dim.en-y)/vh*wh:Math.max(0,y-dim.se)/vh*wh;
  const k=t%LOOP,hero=end?0:1-ez(a*4),pos=k<3.3?k/3.3*9:k<7.4?9:k<8.6?9+(k-7.4)/1.2*7:k<12.6?16:16+(k-12.6)/2*10;
  let lab=null;
  S.forEach((s,i)=>{let dy=Math.exp(-((i-pos)**2)/3.2)*.34*hero*(k<14.8?1:0),up=0,rd=0;
    if(s.h){const b=k-start[i];up=ez(b/.9)*(1-ez((b-3.2)/.8))*hero;rd=ez((b-.5)/.45)*(1-ez((b-2.5)/.4))*hero;dy+=up*SH*.86;if(up>.6)lab={s,ok:b>2.7}}
    const F=i===9?f:0,wave=Math.exp(-((s.gx-s.gy*.4-mix(-7,7,cl((q-.12)/.2)))**2)/1.6)*1.5*a;
    const x=mix(0,mix(s.gx+.55,nar?0:-.35,F),a),yy=mix(dy,mix(s.gy+Math.sin(t*.7+s.ph)*.09,0,F),a),z=mix((N/2-i)*GAP,mix(s.gz+wave-f*1.6,nar?4.6:3.4,F),a),sc=mix(1,mix(.52,1,F),a);
    s.m.position.set(x,yy,z);s.m.scale.setScalar(sc);s.m.castShadow=a<.3;s.m.rotation.set(-up*.1,a*(1-F)*Math.sin(t*.5+s.ph)*.12+F*-.12,a*(1-F)*s.rz);
    if(s.h){if(i===9)rd=Math.max(rd,red*a);s.red.scale.x=Math.max(.001,rd)}});
  if(f>.55)lab={s:S[9],ok:q>.63};
  grp.rotation.y=(-.56+mx*.22+Math.sin(t*.25)*.03)*(1-a)+mx*.18*a;grp.rotation.x=my*.08*a;
  const big=nar?mix(.45,.6,a):mix(.8,1,a);root.scale.setScalar(big);root.position.set(nar?0:1.62*cam.aspect*(cam.aspect<1.45?1.08:1),(nar?mix(-1.85,-1.35,a):mix(-.42,0,a))+off,0);
  floor.material.opacity=.3*(1-ez(a*2.5));floor.visible=a<.4;
  const cy=mix(nar?3.6:4.6,.0,a);cam.position.set(0,cy,16);cam.lookAt(0,nar?0:mix(.72,0,a),0);
  bg.material.uniforms.t.value=t;bg.material.uniforms.v.value=nar?1:0;bg.material.uniforms.s.value=y/vh*.22;
  r.render(sc,cam);
  if(lab&&Math.abs(off)<.8){V.set(SW/2,f>.55?-.42:-.12,.05);lab.s.m.localToWorld(V);V.project(cam);const w=tag.offsetWidth,X=nar?vw-w-16:Math.min((V.x+1)/2*vw-(f>.55?tag.offsetWidth*.62:-14),vw-w-20),Y=nar?vh-92:(1-V.y)/2*vh;
    const html=lab.ok?`<b>Pruned</b>${lab.s.h[0]}`:`<b>${lab.s.h[1]}</b>${lab.s.h[0]}`;if(tag._h!==html){tag.innerHTML=html;tag._h=html}tag.classList.toggle('ok',lab.ok);
    tag.style.transform=`translate(${X}px,${Y}px)`;tag.style.opacity=1}else tag.style.opacity=0}
document.fonts.load('600 28px "JetBrains Mono"').finally(()=>{build();size();addEventListener('resize',size);new ResizeObserver(size).observe(document.body);
  // On slow machines, drop the resolution before dropping frames.
  const c=new T.Clock();let slow=0,cut=false;r.setAnimationLoop(()=>{const dt=c.getDelta();slow=slow*.95+(dt<.2?dt:0)*.05;
    if(!cut&&c.elapsedTime>4&&slow>.026){cut=true;r.setPixelRatio(1);size()}
    frame(still?5:c.elapsedTime)})});
