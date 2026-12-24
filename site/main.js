const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)],still=matchMedia('(prefers-reduced-motion: reduce)').matches;
const REPO='https://raw.githubusercontent.com/Aryanshaw/TVA/main';
const INSTALL=`curl -fsSL ${REPO}/install.sh | sh`;
const PROMPT=`Set up TVA in this repository so our codebase rules are checked.

1. If \`tva --help\` fails, install it:
   ${INSTALL}
2. Download ${REPO}/plugin/skills/init/SKILL.md with curl, read all of it, and follow it here. Files it mentions are in the same folder as that URL.
3. If you are not Claude Code, put the rules pointer line in AGENTS.md.`;
$$('[data-copy]').forEach(b=>{const icon=b.querySelector('use'),name=b.querySelector('b'),label=name.textContent,set=(i,t)=>{icon.setAttribute('href','#'+i);name.textContent=t};
  b.onclick=async()=>{try{await navigator.clipboard.writeText(b.dataset.copy==='prompt'?PROMPT:INSTALL);set('ok','Copied')}catch{set('copy','Failed')}setTimeout(()=>set('copy',label),1500)}});

/* ---------- editor ---------- */
const K=s=>s.replace(/\b(from|import|async|def|return|await)\b/g,'<span class="kw">$1</span>').replace(/\b(refunds|execute|list_refunds)(?=\()/g,'<span class="fn">$1</span>');
const A='async def refunds():',B='    return await session.execute(REFUNDS)',C='    return await crud.list_refunds()';
const row=(n,t,c='',m='')=>`<div class="l ${c}"><i>${n}</i><u>${m}</u><span>${t}</span></div>`;
function code(a,b,o={}){$('#ed').innerHTML=row(1,K('from app import crud'))+row(2,K('from app.db import session'))+row(3,K('orders = session.execute(ORDERS)')+'<em>on main</em>',o.old?'old':'')+row(4,'')+row(5,K(a)+(o.c===1?'<span class="car"></span>':''),a?'new':'',a?'+':'')+row(6,K(b)+(o.c===2?'<span class="car"></span>':''),b?(o.v?'v':'new'):'',b?'+':'')+'<div class="sweep"></div>'}
const find=$('#find'),btn=$$('.stg button'),HOLD=[900,3400,3200];let run=0,bar;
const wait=(ms,id)=>new Promise(r=>setTimeout(()=>id===run&&r(),ms));
async function stage(i,auto){
  const id=++run;if(bar)bar.cancel();btn.forEach((b,j)=>{b.setAttribute('aria-pressed',j===i);b.classList.toggle('auto',!!auto)});
  if(auto)bar=btn[i].animate([{transform:'scaleY(0)'},{transform:'scaleY(1)'}],{duration:[3100,4300,4700][i],pseudoElement:'::after',fill:'forwards'});
  if(i===0){find.classList.remove('on','ok');
    if(still)code(A,B);else{for(let k=0;k<=A.length;k++){code(A.slice(0,k),'',{c:1});await wait(34,id)}for(let k=4;k<=B.length;k++){code(A,B.slice(0,k),{c:2});await wait(34,id)}code(A,B)}}
  if(i===1){find.classList.remove('on','ok');code(A,B);
    if(!still){const h=$('#ed').clientHeight;$('.sweep').animate([{transform:'translateY(-90px)',opacity:1},{transform:`translateY(${h}px)`,opacity:1}],{duration:1100,easing:'cubic-bezier(.5,0,.3,1)'});await wait(850,id)}
    code(A,B,{v:1,old:1});$('#fn').textContent=1;$('#ft').textContent='Database queries outside crud.py';find.classList.add('on')}
  if(i===2){code(A,B,{v:1,old:1});find.classList.add('on');
    if(!still){for(let k=B.length;k>16;k--){code(A,B.slice(0,k),{v:1,old:1});await wait(15,id)}for(let k=16;k<=C.length;k++){code(A,C.slice(0,k),{c:2,old:1});await wait(30,id)}}
    code(A,C,{old:1});find.classList.add('ok');$('#fn').textContent=0;$('#ft').textContent='Nothing to block'}
  if(auto){await wait(HOLD[i],id);stage((i+1)%3,true)}
}
btn.forEach((b,i)=>b.onclick=()=>stage(i,false));stage(1,false);
let seen=false;if(!still)new IntersectionObserver((e,o)=>{if(e[0].isIntersecting&&!seen){seen=true;o.disconnect();stage(0,true)}},{threshold:.4}).observe($('.ide'));

/* ---------- tiles ---------- */
const io=new IntersectionObserver(es=>es.forEach(e=>e.isIntersecting&&(e.target.classList.add('go'),io.unobserve(e.target))),{threshold:.35});
$$('.tile').forEach(t=>{io.observe(t);t.onmouseenter=()=>{t.classList.remove('go');void t.offsetWidth;t.classList.add('go')}});

const P=$$('.doc p'),J=$$('.js div'),W=$$('.wire path');let cur=0,hold=false;
const link=i=>{cur=i;[P,J,W].forEach(l=>l.forEach((e,j)=>e.classList.toggle('on',j===i)))};link(0);
[P,J].forEach(l=>l.forEach((e,i)=>{e.onmouseenter=()=>{hold=true;link(i)};e.onmouseleave=()=>hold=false}));
if(!still)setInterval(()=>hold||link((cur+1)%3),2200);

new IntersectionObserver(e=>$('#hd').classList.toggle('off',e[0].isIntersecting),{rootMargin:'0px 0px -55% 0px'}).observe($('footer'));
new IntersectionObserver(e=>$('#hd').classList.toggle('dk',e[0].isIntersecting),{rootMargin:'-38px 0px -95% 0px'}).observe($('#lite'));
