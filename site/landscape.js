(()=>{
const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
/* ---------- footer: a landscape in the page's own colors. The name rises between the ridges and reflects in the lake. ---------- */
(function(){
  const cv=document.querySelector('#wm'),gl=cv.getContext('webgl',{alpha:false,antialias:false});if(!gl)return;
  const FS=`precision highp float;uniform vec2 R,M;uniform float T,B,K,P;uniform vec4 W;uniform sampler2D N,F;
  float h(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
  float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
  float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*n(p);p=p*2.03+17.;a*=.5;}return s;}
  float rd(float x,float f,float s){return fb(vec2(x*f+s,s*3.7));}
  const float H=.37;
  vec3 land(vec2 p,float A,float px){
    float y=(p.y-H)/(1.-H);
    vec3 c=mix(vec3(1.,.87,.70),vec3(1.,.70,.80),smoothstep(0.,.26,y));
    c=mix(c,vec3(.66,.70,1.),smoothstep(.20,.50,y));c=mix(c,vec3(.27,.46,1.),smoothstep(.44,.76,y));c=mix(c,vec3(.085,.16,.80),smoothstep(.70,1.05,y));
    vec2 su=vec2(A*K,H+.40);float d=length(p-su);
    c+=vec3(1.,.62,.42)*.42*exp(-d*4.2);c=mix(c,vec3(1.,.97,.90),smoothstep(.062,.062-px*2.5,d));
    float cl=fb(vec2(p.x*1.5+T*.012,p.y*6.5)+fb(p*2.2+T*.01)*.9);cl=smoothstep(.52,.86,cl)*smoothstep(.10,.30,y)*smoothstep(1.,.55,y);
    c=mix(c,mix(vec3(1.,.80,.84),vec3(1.,.96,.95),smoothstep(.2,.6,y)),cl*.75);
    float mx=M.x*P;
    float r1=H+.10+.27*rd(p.x+mx*.015,1.35,2.3);
    c=mix(c,mix(vec3(1.,.76,.82),vec3(.70,.64,.97),smoothstep(H,r1,p.y)),smoothstep(px,-px,p.y-r1));
    vec2 q=(p-W.xy)/W.zw;if(q.x>0.&&q.x<1.&&q.y>0.&&q.y<1.){float a=texture2D(N,q).a;c=mix(c,mix(vec3(1.,.90,.90),vec3(1.),smoothstep(.0,.55,q.y)),a*.97);}
    if(y>0.&&y<1.){vec4 f=texture2D(F,vec2(p.x/A,y));c=c*(1.-f.a)+f.rgb;}
    float r2=H+.015+.20*rd(p.x+mx*.03,2.0,9.1)*(.55+.45*smoothstep(0.,A*.34,abs(p.x-A*.5)));
    c=mix(c,mix(vec3(.93,.68,.88),vec3(.44,.47,.95),smoothstep(H,r2,p.y)),smoothstep(px,-px,p.y-r2));
    float r3=H-.015+.17*rd(p.x+mx*.05,2.9,21.7)*(.25+.95*smoothstep(A*.10,A*.5,abs(p.x-A*.5)));
    c=mix(c,mix(vec3(.55,.50,.93),vec3(.18,.26,.80),smoothstep(H,max(r3,H+.001),p.y)),smoothstep(px,-px,p.y-r3)*step(H,p.y));
    return c;}
  void main(){float A=R.x/R.y,px=1./R.y;vec2 p=gl_FragCoord.xy/R.y;vec3 c;
    if(p.y>=H)c=land(p,A,px);else{
      float z=(H-p.y)/H;float w=(n(vec2(p.x*7.,p.y*90.-T*.55))-.5)*.7+(n(vec2(p.x*22.+T*.25,p.y*210.+T*.4))-.5)*.16;
      vec2 m=vec2(M.y,M.x*0.);float dd=length((p-vec2((M.x*.5+.5)*A,M.y))*vec2(1.,3.2));
      float rp=sin(dd*95.-T*7.)*exp(-dd*9.)*P*step(M.y,H);
      vec2 q=vec2(p.x+w*(.004+.024*z)+rp*.012,H+(H-p.y)*1.28+rp*.012+w*.012*z);
      c=land(q,A,px*2.);c=mix(c,vec3(.10,.17,.72),.12+.42*z);
      c+=vec3(1.,.85,.80)*.10*smoothstep(.22,.5,w)*(1.-z);c+=vec3(1.,.9,.85)*.20*exp(-(H-p.y)*170.);}
    float gr=B+.055*rd(p.x+M.x*P*.08,1.5,40.)+.055*smoothstep(A*.2,A*.5,abs(p.x-A*.5));
    float bl=(n(vec2(p.x*150.,3.))*.5+n(vec2(p.x*330.,8.))*.5)*.028;
    c=mix(c,mix(vec3(.030,.045,.20),vec3(.09,.12,.44),smoothstep(B*.5,gr+.03,p.y)),smoothstep(px,-px,p.y-gr-bl));
    c+=(h(gl_FragCoord.xy*.71+fract(T))-.5)*.022;gl_FragColor=vec4(c,1.);}`;
  const pr=gl.createProgram(),sh=(t,c)=>{const o=gl.createShader(t);gl.shaderSource(o,c);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))console.error(gl.getShaderInfoLog(o));gl.attachShader(pr,o)};
  sh(gl.VERTEX_SHADER,'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}');sh(gl.FRAGMENT_SHADER,FS);gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS)){console.error(gl.getProgramInfoLog(pr));return}gl.useProgram(pr);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.bindAttribLocation(pr,0,'a');const loc=gl.getAttribLocation(pr,'a');gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);
  const U=k=>gl.getUniformLocation(pr,k),u={R:U('R'),M:U('M'),T:U('T'),B:U('B'),K:U('K'),P:U('P'),W:U('W')};gl.uniform1i(U('N'),0);gl.uniform1i(U('F'),1);const sky=document.createElement('canvas'),k=sky.getContext('2d');let mask,flyT,ratio=2,on=false,mx=0,my=.2,tx=0,ty=.2;
  function name(){const c=document.createElement('canvas'),g=c.getContext('2d'),F='600 800px "Inter Tight"';g.font=F;g.letterSpacing='-24px';const m=g.measureText('tva'),L=m.actualBoundingBoxLeft,w=Math.ceil(L+m.actualBoundingBoxRight)+8,hh=Math.ceil(m.actualBoundingBoxAscent+m.actualBoundingBoxDescent)+8;
    c.width=w;c.height=hh;g.font=F;g.letterSpacing='-24px';g.fillStyle='#fff';g.fillText('tva',L+4,m.actualBoundingBoxAscent+4);ratio=w/hh;mask=c;
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);flyT=gl.createTexture();for(const[unit,tex,img]of[[1,flyT,sky],[0,gl.createTexture(),c]]){gl.activeTexture(gl.TEXTURE0+unit);gl.bindTexture(gl.TEXTURE_2D,tex);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img);for(const[k,v]of[[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE],[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR]])gl.texParameteri(gl.TEXTURE_2D,k,v)}}
  /* ---- birds and the dragon. Units are the canvas height; y runs up, as in the shader. ---- */
  const H=.37,sm=(a,b,x)=>{x=Math.min(1,Math.max(0,(x-a)/(b-a)));return x*x*(3-2*x)},mixc=(a,b,f)=>`rgb(${a.map((v,i)=>v+(b[i]-v)*f|0)})`;
  const flock=[...Array(15)].map((_,i)=>{const r=n=>{const x=Math.sin(i*91.7+n*47.3)*43758.5;return x-Math.floor(x)},side=i%2?1:-1,row=Math.ceil(i/2);return i<9
    ?{x:-row*.052+(r(1)-.5)*.012,y:.845+side*row*.017+(r(2)-.5)*.01,s:.021+r(3)*.005,v:.052,d:.62,ph:r(4)*6}
    :{x:-.55-r(1)*.45,y:.70+r(2)*.09,s:.010+r(3)*.004,v:.033,d:.45,ph:r(4)*6}});
  let t0=20;
  function bird(x,y,s,t,ph){const glide=sm(.2,.8,Math.sin(t*.6+ph)),f=Math.sin(t*7.5+ph)*(1-glide*.85)+glide*.25,up=f*s*.62,tip=f*s*.42-s*.10;
    k.beginPath();k.moveTo(x-s,-(y+tip));k.quadraticCurveTo(x-s*.55,-(y+up+s*.30),x,-(y+s*.05));k.quadraticCurveTo(x+s*.55,-(y+up+s*.30),x+s,-(y+tip));k.quadraticCurveTo(x+s*.5,-(y+up*.8+s*.06),x+s*.10,-(y-s*.12));k.lineTo(x-s*.16,-(y-s*.10));k.quadraticCurveTo(x-s*.5,-(y+up*.8+s*.06),x-s,-(y+tip));k.fill()}
  // The path is tied to the letters, so the dragon only changes depth in the gaps: behind the t, in front of the v, behind the a.
  let lx,ly,lw,lh;const at=u=>{const g=(u-lx)/lw;return [u,ly+lh*(.62-.25*Math.cos((g-.24)*6)+.025*Math.sin(g*15))]};
  const inFront=x=>{const g=(x-lx)/lw;return g>.25&&g<.665||g>1.02};
  function dragon(u0,q,t,front){const M=110,ds=.0092*q,pt=[],HEAD=[13,24,120],MID=[70,86,240],TAIL=[255,150,205];
    for(let i=0;i<=M;i++){const u=u0-i*ds,p=at(u),n=at(u+.002),a=Math.atan2(n[1]-p[1],n[0]-p[0]),f=i/M;pt.push({x:p[0],y:p[1],a,f,w:.0265*q*(.52+.48*sm(0,.22,f))*(1-Math.pow(f,2.3))+.0008,z:inFront(p[0])})}
    const col=f=>f<.6?mixc(HEAD,MID,f/.6):mixc(MID,TAIL,(f-.6)/.4),L=(x0,y0,x1,y1)=>{k.beginPath();k.moveTo(x0,-y0);k.lineTo(x1,-y1);k.stroke()};k.lineCap='round';k.lineJoin='round';
    const each=f=>{for(let i=M-1;i>=0;i--)if(pt[i].z===front)f(pt[i],pt[i+1],i,-Math.sin(pt[i].a),Math.cos(pt[i].a))};
    // mane: soft strands that trail back from the spine
    each((a,b,i,nx,ny)=>{const wv=Math.sin(t*4-i*.35),h=a.w*(.62+.22*wv)*(i<26?1.2:1),bx=-Math.cos(a.a)*a.w*1.1,by=-Math.sin(a.a)*a.w*1.1;k.strokeStyle=mixc([255,160,205],[255,212,170],a.f);k.lineWidth=a.w*.62;k.beginPath();k.moveTo(a.x+nx*a.w*.3,-(a.y+ny*a.w*.3));k.quadraticCurveTo(a.x+nx*h,-(a.y+ny*h),a.x+nx*h*.95+bx,-(a.y+ny*h*.95+by));k.stroke()});
    each((a,b,i)=>{if(i!==20&&i!==24&&i!==58&&i!==62)return;const la=a.a-2.3+Math.sin(t*2.4+i)*.25,x1=a.x+Math.cos(la)*a.w*1.25,y1=a.y+Math.sin(la)*a.w*1.25,x2=x1+Math.cos(la+1.1)*a.w*.7,y2=y1+Math.sin(la+1.1)*a.w*.7;k.strokeStyle=col(a.f);k.lineWidth=a.w*.34;L(a.x,a.y,x1,y1);k.lineWidth=a.w*.22;L(x1,y1,x2,y2);k.lineWidth=a.w*.11;for(const c of[-.6,0,.6])L(x2,y2,x2+Math.cos(la+1.1+c)*a.w*.4,y2+Math.sin(la+1.1+c)*a.w*.4)});
    each((a,b,i)=>{k.strokeStyle=col(a.f);k.lineWidth=a.w;L(a.x,a.y,b.x,b.y)});
    each((a,b,i,nx,ny)=>{k.strokeStyle=mixc([120,160,255],[255,200,225],a.f);k.lineWidth=a.w*.17;L(a.x-nx*a.w*.27,a.y-ny*a.w*.27,b.x-nx*a.w*.27,b.y-ny*a.w*.27)});
    const h=pt[0];if(h.z!==front)return;const s=.031*q;k.save();k.translate(h.x,-h.y);k.rotate(-h.a);
    k.strokeStyle='rgb(255,169,207)';k.lineWidth=s*.17;for(let i=0;i<5;i++){const y=-s*.35+i*s*.17,wv=Math.sin(t*4+i)*s*.16;k.beginPath();k.moveTo(-s*.1,y);k.quadraticCurveTo(-s*.9,y-s*.35+wv,-s*(1.7-i*.12),y-s*.05+i*s*.08-wv);k.stroke()}
    k.fillStyle=mixc(HEAD,MID,.05);k.beginPath();k.moveTo(-s*.45,s*.34);k.quadraticCurveTo(-s*.5,-s*.42,s*.15,-s*.5);k.quadraticCurveTo(s*.55,-s*.42,s*.8,-s*.2);k.quadraticCurveTo(s*1.25,-s*.34,s*1.5,-s*.08);k.quadraticCurveTo(s*1.52,s*.1,s*1.3,s*.12);k.lineTo(s*.62,s*.13);k.lineTo(s*1.18,s*.32);k.quadraticCurveTo(s*.6,s*.56,-s*.45,s*.34);k.fill();
    k.strokeStyle='rgb(255,226,190)';k.lineWidth=s*.13;for(const o of[0,.24]){k.beginPath();k.moveTo(s*(.05-o),-s*.42);k.quadraticCurveTo(-s*(.35+o),-s*.72,-s*(.8+o),-s*1.12);k.stroke();k.beginPath();k.moveTo(-s*(.36+o),-s*.76);k.lineTo(-s*(.28+o),-s*1.08);k.stroke()}
    k.lineWidth=s*.065;for(const o of[-1,1]){k.beginPath();k.moveTo(s*1.4,0);k.bezierCurveTo(s*1.75,o*s*.5,s*1.2,o*s*.95+Math.sin(t*3)*s*.2,s*.35,o*s*.9+Math.cos(t*3+o)*s*.25);k.stroke()}
    k.fillStyle='#FFE9C9';k.beginPath();k.ellipse(s*.42,-s*.19,s*.12,s*.085,.2,0,7);k.fill();k.restore()}
  function fly(t,A,x,y,tw,th){const w=Math.min(1500,cv.width),S=w/A,hh=Math.max(1,S*(1-H)|0);if(sky.width!==w||sky.height!==hh){sky.width=w;sky.height=hh}
    k.setTransform(1,0,0,1,0,0);k.clearRect(0,0,w,hh);k.setTransform(S,0,0,S,0,S);const q=Math.min(1,.42+A*.34);
    for(const b of flock){const span=A+1.5,X=((b.x+A*.42+t*b.v+span*4)%span)-.35;k.globalAlpha=b.d+.25;k.fillStyle='#17238C';bird(X,b.y+Math.sin(t*.5+b.ph)*.004,b.s*(.6+q*.4),t,b.ph)}
    k.globalAlpha=1;[lx,ly,lw,lh]=[x,y,tw,th];const len=110*.0092*q,span=A+len+.9,u=still?A*.62:((t*.095+.12)%span)-.06;
    dragon(u,q,t,false);k.save();k.globalCompositeOperation='destination-out';k.drawImage(mask,x,-(y+th),tw,th);k.restore();
    dragon(u,q,t,true)}
  function draw(t){const d=Math.min(devicePixelRatio||1,1.5),w=cv.clientWidth*d|0,hh=cv.clientHeight*d|0;if(cv.width!==w||cv.height!==hh){cv.width=w;cv.height=hh}
    gl.viewport(0,0,w,hh);mx+=(tx-mx)*.06;my+=(ty-my)*.12;const A=w/hh,tw=Math.min(A*(A<1?.84:.60),.36*ratio),th=tw/ratio;
    gl.uniform2f(u.R,w,hh);gl.uniform2f(u.M,mx,my);gl.uniform1f(u.T,t);gl.uniform1f(u.B,(A<1?112:88)/cv.clientHeight);gl.uniform1f(u.K,A<1?.76:.84);gl.uniform1f(u.P,still?0:1);gl.uniform4f(u.W,(A-tw)/2,.37+.035,tw,th);
    fly(t-t0,A,(A-tw)/2,.405,tw,th);gl.activeTexture(gl.TEXTURE1);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,sky);gl.drawArrays(gl.TRIANGLES,0,3)}
  document.fonts.load('600 800px "Inter Tight"').finally(()=>{name();draw(20);if(still){addEventListener('resize',()=>draw(20));return}
    let first=true;new IntersectionObserver(e=>{on=e[0].isIntersecting;if(on&&first){first=false;t0=20+performance.now()/1000}},{threshold:.35}).observe(cv);new IntersectionObserver(e=>on=e[0].isIntersecting).observe(cv);addEventListener('pointermove',e=>{const b=cv.getBoundingClientRect();tx=(e.clientX-b.left)/b.width*2-1;ty=1-(e.clientY-b.top)/b.height},{passive:true});
    (function f(t){if(on)draw(20+(t||0)/1000);requestAnimationFrame(f)})()});
})();
})();
