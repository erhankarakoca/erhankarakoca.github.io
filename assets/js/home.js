/* Home: a 3D globe whose satellites locate a point on Earth; a click dives down to it, where the signals become the I/Q helices.
   journeySim runs the globe (globeSim) and the helices (helixSim); skySim is the flat scene shown when 3D is not available.
   The start-up code is at the end. Three.js comes from three-loader.js, the theme switch from theme.js, the map of land and the light theme's
   Earth from earth.js. No text in the scenes. */
const BG=[7,11,26],TAU=Math.PI*2;
// one palette (Amber). The light theme swaps in a fresh object, so every scene recolours itself on its next frame.
let PAL={fg:[236,232,222],acc:[255,181,71],acc2:[255,96,146]};
const DAY=()=>document.documentElement.dataset.theme==='light';
addEventListener('themechange',()=>{PAL={...PAL};dispatchEvent(new Event('sim-redraw'));});
const C=(c,a)=>`rgba(${c[0]|0},${c[1]|0},${c[2]|0},${a})`;
const mix=(a,b,f)=>a.map((v,i)=>v+(b[i]-v)*f);
const sm=u=>{u=Math.max(0,Math.min(1,u));return u*u*(3-2*u);};
function mulberry(a){return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;}}
const gauss=R=>()=>{let u=0;while(!u)u=R();return Math.sqrt(-2*Math.log(u))*Math.cos(TAU*R());};
const WHITE=[255,255,255];
function glowDot(ctx,x,y,r,c,a,gr){ctx.globalCompositeOperation='lighter';const R=r*(gr||4),g=ctx.createRadialGradient(x,y,0,x,y,R);g.addColorStop(0,C(c,.4*a));g.addColorStop(1,C(c,0));
  ctx.fillStyle=g;ctx.fillRect(x-R,y-R,2*R,2*R);ctx.globalCompositeOperation='source-over';ctx.fillStyle=C(mix(c,WHITE,.45),a);ctx.beginPath();ctx.arc(x,y,r,0,TAU);ctx.fill();}
// where things go: the text block sits left on wide screens and at the bottom on phones; Z is the free area for the animation
function layout(canvas){const hr=canvas.getBoundingClientRect(),ir=document.getElementById('intro').getBoundingClientRect(),cb=document.getElementById('concepts').getBoundingClientRect().bottom-hr.top;
  const w=hr.width,h=hr.height,narrow=w<700,wr=w-(w-Math.min(w,1100))/2-16,tr=ir.right-hr.left,it=ir.top-hr.top;
  const Z=narrow?{x0:0,x1:w,y0:cb+10,y1:Math.max(cb+230,it-12)}:{x0:tr+24,x1:wr,y0:cb+14,y1:h-58};
  return {w,h,narrow,tr,it,Z};}
// things behind the text are drawn dimmer
function textDim(L,x,y){return L.narrow?(y>L.it-4?.3:1):.2+.8*sm((x-L.tr+30)/110);}

/* ===================== The flat scene, for when 3D is not available: one downlink, start to finish ===================== */
// One story on one clock (15 s). A satellite passes and sends symbols down to a ground station. They rise into the sky as a
// noisy, rotated cloud (what was received), fly into a small network drawn like a star chart, come out the other side and
// settle into a clean constellation diagram (what was recovered). Then the three satellites locate a user near a city: they send
// ranging pulses down, their range arcs grow and meet at that user, and a marker locks on. The decoded data goes down to that
// spot, and the city lights up.
// Each step starts when something from the step before reaches it. Only the twinkling and the shooting stars run on their own.
function skySim(){
  const SH=[{name:'16-QAM',pts:[]},{name:'8-PSK',pts:[]},{name:'16-APSK',pts:[]}];
  for(const a of [-3,-1,1,3])for(const b of [-3,-1,1,3])SH[0].pts.push([a/3*.72,b/3*.72]);
  for(let i=0;i<8;i++)SH[1].pts.push([Math.cos(i*TAU/8+TAU/16),Math.sin(i*TAU/8+TAU/16)]);
  for(let i=0;i<4;i++)SH[2].pts.push([.45*Math.cos(i*TAU/4+TAU/8),.45*Math.sin(i*TAU/4+TAU/8)]);
  for(let i=0;i<12;i++)SH[2].pts.push([Math.cos(i*TAU/12+TAU/24),Math.sin(i*TAU/12+TAU/24)]);
  // the lines that join neighbouring points, so a recovered diagram reads like a constellation figure
  for(const sh of SH){const P=sh.pts;let md=1e9;for(let i=0;i<P.length;i++)for(let j=i+1;j<P.length;j++)md=Math.min(md,Math.hypot(P[i][0]-P[j][0],P[i][1]-P[j][1]));
    sh.ed=[];for(let i=0;i<P.length;i++)for(let j=i+1;j<P.length;j++)if(Math.hypot(P[i][0]-P[j][0],P[i][1]-P[j][1])<md*1.08)sh.ed.push([i,j]);}
  const hsh=(a,b)=>{let h=Math.imul((a*374761393)^(b*668265263),1274126177);h^=h>>>13;h=Math.imul(h,1103515245);return((h^h>>>16)>>>0)/4294967296*2-1;};
  const CYC=15,NS=32,LAYS=[4,5,4],TR=.5,RISE=.9,FLY=.6,OUT=.7;
  // story beats, in seconds into the cycle
  const T_TX0=.5,T_TX1=3.4,T_IN=4.5,T_OUT=6.1,T_LOC=8.0,T_DEL0=9.9,T_DEL1=12.1,T_FADE=12.4;
  let S={},stars=[],syms=[],cycN=-1,net=[],edges=[],lights=[],shoot=null,nextShoot=5,glowC=0,dishAng=-Math.PI/2-.5,nightL=[],mw=null,mwPal=null;
  const limbY=x=>S.lcy-Math.sqrt(S.lr*S.lr-(x-S.lcx)**2);
  const q=(a,b,c,u)=>[(1-u)*(1-u)*a[0]+2*(1-u)*u*b[0]+u*u*c[0],(1-u)*(1-u)*a[1]+2*(1-u)*u*b[1]+u*u*c[1]];
  const win=(x,a,b,ra,rb)=>sm((x-a)/ra)*(1-sm((x-b)/rb));
  const satPos=tau=>{const u=tau/CYC;return [S.sx0+(S.sx1-S.sx0)*u,S.sy+S.sa*(2*u-1)**2];};
  function build(c){const R=mulberry(100+c),g=gauss(R),sh=SH[c%SH.length],rot=.32+.22*R(),cr=Math.cos(rot),sr=Math.sin(rot);
    syms=[...Array(NS)].map((_,i)=>{const k=i%sh.pts.length,p=sh.pts[k],te=T_TX0+.25+2.25*i/NS;
      return {k,n:[(p[0]*cr-p[1]*sr)*.9+g()*.16,(p[0]*sr+p[1]*cr)*.9+g()*.16],c:[p[0]+g()*.016,p[1]+g()*.016],te,ta:te+TR,
        tl:T_IN+.8*R(),to:T_OUT+.8*R(),dl:R()*.7,v:[g()*.7,-.5-R()],ph:R()*TAU,inN:i%LAYS[0],outN:(i+1)%LAYS[2]};});
    S.sh=sh;}
  function resize(w,h,L){const R=mulberry(5),g=gauss(R),{Z,narrow}=L,Zw=Z.x1-Z.x0,Zh=Z.y1-Z.y0;
    const hy=narrow?Z.y1+6:h*.865,lr=w*2.4,lcx=narrow?w*.5:(Z.x0+Z.x1)/2;
    S={w,h,L,narrow,Z,Zw,Zh,hy,lcx,lcy:hy+lr,lr,sp:narrow?Math.min(Zw*.095,Zh*.14):Math.min(Zw*.12,Zh*.105)};
    const X=f=>Z.x0+Zw*f,Y=f=>Z.y0+Zh*f;
    S.R=narrow?[X(.17),Y(.6)]:[X(.16),Y(.6)];              // received cloud, low
    S.K=narrow?[X(.83),Y(.42)]:[X(.82),Y(.39)];            // recovered diagram, high: the story rises
    S.nx0=X(narrow?.39:.405);S.nx1=X(narrow?.61:.595);S.ny=Y(narrow?.5:.5);S.nh=Zh*(narrow?.38:.36);
    S.gx=X(narrow?.09:.08);S.gy=limbY(S.gx);S.cityX=narrow?X(.85):X(.86);S.ux=S.cityX-(narrow?13:22);S.uy=limbY(S.ux)-1.5;
    S.sx0=narrow?-30:Z.x0-40;S.sx1=narrow?w+30:Z.x1+40;S.sy=Y(narrow?.03:.05);S.sa=Zh*(narrow?.1:.09);
    // background stars, above the horizon only
    stars=[];const N=narrow?170:320;for(let i=0;i<N;i++){const x=R()*w,y=R()*hy;if(y>limbY(x)-6)continue;stars.push({x,y,r:.3+Math.pow(R(),3)*1.3,ph:R()*TAU,sp:.5+R()*1.8,d:textDim(L,x,y)});}
    // the night side of the earth: towns as faint clusters of light below the horizon
    nightL=[];for(let c=0;c<(narrow?7:14);c++){const cx=R()*w,dp=6+R()*(narrow?30:60),n=4+(R()*10|0);for(let i=0;i<n;i++){const x=cx+g()*(narrow?6:10);nightL.push({x,dp:dp+g()*4,r:.35+R()*.6,ph:R()*TAU,a:(.2+.3*R())*textDim(L,x,limbY(x)+dp)});}}
    for(let i=0;i<(narrow?60:140);i++){const x=R()*w,dp=4+R()*(narrow?40:80);nightL.push({x,dp,r:.3+R()*.4,ph:R()*TAU,a:(.08+.18*R())*textDim(L,x,limbY(x)+dp)});}
    mw=null;
    // the star-chart network
    net=LAYS.map((n,l)=>[...Array(n)].map((_,i)=>({x:S.nx0+(S.nx1-S.nx0)*l/2+(R()-.5)*(narrow?8:14),y:S.ny+(i-(n-1)/2)*S.nh/(Math.max(...LAYS)-1)+(R()-.5)*(narrow?6:10),l,mag:.75+.5*R()})));
    edges=[];for(let l=0;l<2;l++)for(const a of net[l])for(const b of net[l+1])edges.push([a,b]);
    lights=[];for(let i=0;i<60;i++){const x=S.cityX+g()*(narrow?16:28);lights.push({x,y:limbY(x)+1.5+Math.abs(g())*(narrow?4:7),r:.45+R()*.75,ph:R()*TAU,sp:1+R()*3});}
    if(cycN>=0)build(cycN);}
  function step(dt,t){const c=Math.floor(t/CYC),tau=t-c*CYC;if(c!==cycN){cycN=c;build(c);}
    if(t>nextShoot){nextShoot=t+7+Math.random()*7;const {Z,Zw,Zh}=S,dir=Math.random()<.5?-1:1;shoot={x:Z.x0+Zw*(.2+.6*Math.random()),y:Z.y0+Zh*(.05+.2*Math.random()),vx:dir*420,vy:230,t0:t};}
    if(shoot&&t-shoot.t0>.8)shoot=null;
    // the dish turns toward the satellite while it transmits
    const sp=satPos(tau),want=tau>T_TX0-.4&&tau<T_TX1+.3?Math.atan2(sp[1]-S.gy,sp[0]-S.gx):-Math.PI/2-.5;dishAng+=(want-dishAng)*Math.min(1,dt*3);
    glowC+=(win(tau,T_DEL0+.5,T_DEL1+.4,.5,.6)-glowC)*Math.min(1,dt*2.5);}
  // the milky way: a soft band of light and many faint stars, drawn once into its own canvas (again when the colours change)
  function buildMW(){const {w,hy,L,narrow}=S,o=document.createElement('canvas');o.width=Math.ceil(w);o.height=Math.ceil(hy+30);const x=o.getContext('2d'),R=mulberry(41),g=gauss(R);
    const cool=mix(PAL.fg,[140,170,255],.55),warm=mix(PAL.fg,PAL.acc,.4),ax=-w*.05,ay=hy*.98,bx=w*1.05,by=-hy*.2,len=Math.hypot(bx-ax,by-ay),nx=-(by-ay)/len,ny=(bx-ax)/len;
    x.globalCompositeOperation='lighter';
    for(let i=0;i<(narrow?50:90);i++){const u=R(),off=g()*hy*.05,cx=ax+(bx-ax)*u+nx*off,cy=ay+(by-ay)*u+ny*off,rr=hy*(.07+.09*R()),d=textDim(L,cx,cy),c=R()<.3?warm:cool;
      const gr=x.createRadialGradient(cx,cy,0,cx,cy,rr);gr.addColorStop(0,C(c,.03*d));gr.addColorStop(1,C(c,0));x.fillStyle=gr;x.fillRect(cx-rr,cy-rr,2*rr,2*rr);}
    x.globalCompositeOperation='source-over';
    for(let i=0;i<(narrow?14:26);i++){const u=.1+.8*R(),off=hy*.012+g()*hy*.01,cx=ax+(bx-ax)*u+nx*off,cy=ay+(by-ay)*u+ny*off,rr=hy*(.02+.03*R());
      const gr=x.createRadialGradient(cx,cy,0,cx,cy,rr);gr.addColorStop(0,C(BG,.32));gr.addColorStop(1,C(BG,0));x.fillStyle=gr;x.fillRect(cx-rr,cy-rr,2*rr,2*rr);}
    for(let i=0;i<(narrow?900:2400);i++){const u=R(),off=g()*hy*.075,px=ax+(bx-ax)*u+nx*off,py=ay+(by-ay)*u+ny*off;if(py>hy||py<0)continue;
      const d=textDim(L,px,py),a=(.07+.32*R()*R())*d,sz=R()<.92?.7:1.3;x.fillStyle=C(R()<.18?warm:PAL.fg,a);x.fillRect(px,py,sz,sz);}
    return o;}
  function satGlyph(ctx,x,y,m,on,t,ph){const {fg,acc,acc2}=PAL,pc=mix(fg,[110,150,255],.5);ctx.save();ctx.translate(x,y);ctx.rotate(-.1);
    if(on>.01){ctx.globalCompositeOperation='lighter';const g=ctx.createRadialGradient(0,0,0,0,0,16*m);g.addColorStop(0,C(acc,.3*on));g.addColorStop(1,C(acc,0));ctx.fillStyle=g;ctx.fillRect(-16*m,-16*m,32*m,32*m);ctx.globalCompositeOperation='source-over';}
    ctx.strokeStyle=C(fg,.55);ctx.beginPath();ctx.moveTo(-4*m,0);ctx.lineTo(4*m,0);ctx.stroke();
    for(const sd of [-1,1]){const x0=sd<0?-13*m:4*m;ctx.fillStyle=C(pc,.8);ctx.fillRect(x0,-1.9*m,9*m,3.8*m);ctx.strokeStyle=C(BG,.7);ctx.beginPath();ctx.moveTo(x0+3*m,-1.9*m);ctx.lineTo(x0+3*m,1.9*m);ctx.moveTo(x0+6*m,-1.9*m);ctx.lineTo(x0+6*m,1.9*m);ctx.stroke();}
    ctx.fillStyle=C(fg,.95);ctx.fillRect(-2.4*m,-2.6*m,4.8*m,5.2*m);
    ctx.strokeStyle=C(fg,.8);ctx.beginPath();ctx.arc(0,4.6*m,2*m,Math.PI*1.1,Math.PI*1.9,true);ctx.stroke();
    ctx.fillStyle=C(acc2,Math.sin(t*4+ph)>.6?.95:.15);ctx.beginPath();ctx.arc(0,-3.8*m,.9*m,0,TAU);ctx.fill();ctx.restore();}
  function sparkle(ctx,x,y,r,col,a){ctx.globalCompositeOperation='lighter';const g=ctx.createRadialGradient(x,y,0,x,y,r*6);g.addColorStop(0,C(col,.32*a));g.addColorStop(1,C(col,0));
    ctx.fillStyle=g;ctx.fillRect(x-r*6,y-r*6,r*12,r*12);ctx.strokeStyle=C(col,.4*a);ctx.lineWidth=.8;ctx.beginPath();ctx.moveTo(x-r*4.5,y);ctx.lineTo(x+r*4.5,y);ctx.moveTo(x,y-r*4.5);ctx.lineTo(x,y+r*4.5);ctx.stroke();
    ctx.lineWidth=1;ctx.globalCompositeOperation='source-over';ctx.fillStyle=C(mix(col,WHITE,.5),a);ctx.beginPath();ctx.arc(x,y,r,0,TAU);ctx.fill();}
  function axes(ctx,cx,cy,e,col,a){if(a<.01)return;ctx.strokeStyle=C(col,a);ctx.beginPath();ctx.moveTo(cx-e,cy);ctx.lineTo(cx+e,cy);ctx.moveTo(cx,cy-e);ctx.lineTo(cx,cy+e);ctx.stroke();}
  function trail(ctx,f,u,col,a,r){ctx.strokeStyle=C(col,.35*a);ctx.lineWidth=1;ctx.beginPath();for(let j=0;j<=5;j++){const [x,y]=f(Math.max(0,u-.05*j));j?ctx.lineTo(x,y):ctx.moveTo(x,y);}ctx.stroke();const [x,y]=f(u);glowDot(ctx,x,y,r,col,a,3.5);}
  function draw(ctx,w,h,t){const {fg,acc,acc2}=PAL,{Z,Zw,Zh,narrow,sp}=S,sky=mix(fg,[120,165,255],.6),tau=t-cycN*CYC;
    const cols=[acc,acc2],pale=k=>mix(fg,cols[k%2],.35);
    if(mwPal!==PAL||!mw){mw=buildMW();mwPal=PAL;}ctx.drawImage(mw,0,0,mw.width,mw.height);
    // background stars; the largest ones sparkle
    for(const s of stars){const tw=.5+.5*Math.sin(t*s.sp+s.ph),a=(.16+.6*tw)*s.d;
      if(s.r>1.4)sparkle(ctx,s.x,s.y,s.r*.75,mix(fg,acc,.15),a*.9);else{ctx.fillStyle=C(fg,a);if(s.r<.8)ctx.fillRect(s.x-.5,s.y-.5,1,1);else{ctx.beginPath();ctx.arc(s.x,s.y,s.r,0,TAU);ctx.fill();}}}
    if(shoot){const k=(t-shoot.t0)/.8,x=shoot.x+shoot.vx*(t-shoot.t0),y=shoot.y+shoot.vy*(t-shoot.t0),n=Math.hypot(shoot.vx,shoot.vy),ux=shoot.vx/n,uy=shoot.vy/n,a=Math.sin(Math.PI*k);
      const gr=ctx.createLinearGradient(x,y,x-ux*90,y-uy*90);gr.addColorStop(0,C(WHITE,.8*a));gr.addColorStop(1,C(WHITE,0));ctx.strokeStyle=gr;ctx.lineWidth=1.3;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x-ux*90,y-uy*90);ctx.stroke();ctx.lineWidth=1;}
    // the earth's edge
    {const atm=ctx.createRadialGradient(S.lcx,S.lcy,S.lr-2,S.lcx,S.lcy,S.lr+70);atm.addColorStop(0,C(sky,.16));atm.addColorStop(1,C(sky,0));ctx.fillStyle=atm;ctx.fillRect(0,S.hy-90,w,h-S.hy+90);
      ctx.beginPath();ctx.arc(S.lcx,S.lcy,S.lr,0,TAU);ctx.fillStyle='rgba(4,6,15,.94)';ctx.fill();
      for(const l of nightL){const x=l.x,y=limbY(x)+l.dp;ctx.fillStyle=C(mix(acc,WHITE,.3),l.a*(.75+.25*Math.sin(t*.8+l.ph)));ctx.fillRect(x-l.r,y-l.r,2*l.r,2*l.r);}
      for(const [lw,a] of [[12,.04],[6,.07],[2.5,.14],[1.1,.5]]){ctx.strokeStyle=C(sky,a);ctx.lineWidth=lw;ctx.beginPath();ctx.arc(S.lcx,S.lcy,S.lr,Math.PI*1.5-.5,Math.PI*1.5+.5);ctx.stroke();}ctx.lineWidth=1;}
    // 1 · the satellite's orbit, and its downlink to the ground station
    const sat=satPos(tau),txA=win(tau,T_TX0,T_TX1,.4,.4);
    ctx.strokeStyle=C(fg,.13);ctx.beginPath();for(let j=0;j<=40;j++){const [x,y]=satPos(j/40*CYC);j?ctx.lineTo(x,y):ctx.moveTo(x,y);}ctx.stroke();
    if(txA>.01){const gr=ctx.createLinearGradient(sat[0],sat[1],S.gx,S.gy);gr.addColorStop(0,C(acc,.26*txA));gr.addColorStop(1,C(acc,.06*txA));
      ctx.globalCompositeOperation='lighter';ctx.fillStyle=gr;ctx.beginPath();ctx.moveTo(sat[0],sat[1]+3);ctx.lineTo(S.gx-(narrow?9:14),S.gy-6);ctx.lineTo(S.gx+(narrow?9:14),S.gy-6);ctx.closePath();ctx.fill();ctx.globalCompositeOperation='source-over';}
    // symbols on their way down (each one is aimed at the dish)
    for(const s of syms){if(tau<s.te||tau>=s.ta)continue;const f=(tau-s.te)/TR;glowDot(ctx,sat[0]+(S.gx-sat[0])*f,sat[1]+(S.gy-8-sat[1])*f,narrow?1.2:1.5,mix(acc,WHITE,.3),.9,3);}
    // the satellites: three on the same orbit, with faint links between neighbours; the one over the ground station transmits
    {const P=[0,1,2].map(j=>satPos((tau+j*CYC/3)%CYC)).sort((a,b)=>a[0]-b[0]);ctx.strokeStyle=C(mix(fg,[140,170,255],.4),.12);ctx.beginPath();
      for(let j=0;j<2;j++){ctx.moveTo(P[j][0]+12,P[j][1]);ctx.lineTo(P[j+1][0]-12,P[j+1][1]);}ctx.stroke();
      for(let j=0;j<3;j++){const [x,y]=satPos((tau+j*CYC/3)%CYC);satGlyph(ctx,x,y,narrow?.85:1.2,Math.max(j?0:txA,win(tau,T_LOC,T_LOC+1.7,.15,.4)),t,j*2.1);}}
    // 2 · the ground station; a ring each time a symbol lands
    {const m=narrow?.9:1.3,x=S.gx,y=S.gy;let land=0;for(const s of syms){const d=tau-s.ta;if(d>=0&&d<.35)land=Math.max(land,1-d/.35);}
      ctx.globalCompositeOperation='lighter';const g=ctx.createRadialGradient(x,y-8*m,0,x,y-8*m,24*m);g.addColorStop(0,C(acc,.1+.3*land));g.addColorStop(1,C(acc,0));ctx.fillStyle=g;ctx.fillRect(x-26*m,y-34*m,52*m,52*m);ctx.globalCompositeOperation='source-over';
      ctx.strokeStyle=C(fg,.7);ctx.lineWidth=1.3;ctx.beginPath();ctx.moveTo(x,y-1);ctx.lineTo(x,y-8*m);ctx.moveTo(x-4*m,y-1);ctx.lineTo(x+4*m,y-1);ctx.stroke();
      ctx.save();ctx.translate(x,y-8*m);ctx.rotate(dishAng+Math.PI/2);ctx.beginPath();ctx.ellipse(0,0,8*m,3.6*m,0,0,Math.PI);ctx.stroke();
      ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(0,3.6*m);ctx.lineTo(0,-7*m);ctx.stroke();ctx.fillStyle=C(mix(acc,WHITE,.4),.95);ctx.beginPath();ctx.arc(0,-7*m,1.6*m,0,TAU);ctx.fill();ctx.restore();ctx.lineWidth=1;}
    // the IQ axes of the received cloud and the recovered diagram
    const cloudA=win(tau,T_TX0+1.2,T_IN+.7,.8,.6),cleanA=win(tau,T_OUT+.7,T_FADE,.6,.9),e=sp*1.42;
    axes(ctx,S.R[0],S.R[1],e,fg,.15*cloudA);axes(ctx,S.K[0],S.K[1],e,fg,.24*cleanA);
    for(const [P,a] of [[S.R,.1*cloudA],[S.K,.16*cleanA]]){if(a<.01)continue;ctx.strokeStyle=C(fg,a);ctx.beginPath();ctx.arc(P[0],P[1],e*1.08,0,TAU);ctx.stroke();ctx.beginPath();
      for(let j=0;j<24;j++){const an=j*TAU/24,l=j%6?3:6;ctx.moveTo(P[0]+Math.cos(an)*e*1.08,P[1]+Math.sin(an)*e*1.08);ctx.lineTo(P[0]+Math.cos(an)*(e*1.08+l),P[1]+Math.sin(an)*(e*1.08+l));}ctx.stroke();}
    // once recovered, neighbouring points are joined like the lines of a constellation
    {const la=win(tau,T_OUT+1.3,T_FADE,.7,.6);if(la>.01){ctx.strokeStyle=C(mix(fg,acc,.3),.22*la);ctx.beginPath();S.sh.ed.forEach(([i,j],n)=>{const k=sm((tau-T_OUT-1.3-n*.025)/.5);if(k<=0)return;
      const A=S.sh.pts[i],B=S.sh.pts[j],ax=S.K[0]+A[0]*sp,ay=S.K[1]-A[1]*sp,bx=S.K[0]+B[0]*sp,by=S.K[1]-B[1]*sp;ctx.moveTo(ax,ay);ctx.lineTo(ax+(bx-ax)*k,ay+(by-ay)*k);});ctx.stroke();}}
    // the route through every step, faint, brighter on the part the story is on
    {const IC=[net[0][0].x,S.ny],OC=[net[2][0].x,S.ny],G=[S.gx,S.gy-14],A=[S.K[0],S.K[1]+e+(narrow?14:20)],B=[S.ux,S.uy-4];
      const segs=[[G,[G[0]+(S.R[0]-G[0])*.15,S.R[1]+(G[1]-S.R[1])*.35],[S.R[0],S.R[1]+e],win(tau,T_TX0+.6,T_IN-.4,.5,.6)],
        [[S.R[0]+e,S.R[1]],[(S.R[0]+e+IC[0])/2,Math.min(S.R[1],IC[1])-Zh*.04],[IC[0]-(narrow?10:16),IC[1]],win(tau,T_IN-.3,T_IN+1.4,.4,.5)],
        [[OC[0]+(narrow?10:16),OC[1]],[(OC[0]+S.K[0]-e)/2,Math.min(OC[1],S.K[1])-Zh*.04],[S.K[0]-e,S.K[1]],win(tau,T_OUT-.2,T_OUT+1.5,.4,.5)],
        [A,[(A[0]+B[0])/2+(narrow?10:24),(A[1]+B[1])/2],B,win(tau,T_DEL0,T_DEL1,.4,.5),sm((tau-T_LOC-1.85)/.4)*(1-sm((tau-T_FADE-.3)/.8))]];
      for(const [a,b,c,on,gt=1] of segs){if(gt<.01)continue;ctx.strokeStyle=C(mix(fg,acc,on),(.1+.22*on)*gt);ctx.beginPath();for(let j=0;j<=18;j++){const [x,y]=q(a,b,c,j/18);j?ctx.lineTo(x,y):ctx.moveTo(x,y);}ctx.stroke();}}
    // 3 · the network: drawn in at the start, then lit by the symbols passing through it
    const lit=[win(tau,T_IN+.5,T_IN+1.5,.3,.4),win(tau,T_IN+.9,T_OUT+.5,.3,.4),win(tau,T_OUT-.2,T_OUT+1.3,.3,.4)],lc=mix(fg,acc,.25);
    edges.forEach(([a,b],j)=>{const k=sm((t-.4-j*.03)/.7);if(k<=0)return;ctx.strokeStyle=C(lc,.15+.12*Math.max(lit[a.l],lit[b.l]));ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(a.x+(b.x-a.x)*k,a.y+(b.y-a.y)*k);ctx.stroke();});
    for(const [a,b] of edges){const st=a.l?T_IN+1.05:T_IN+.65,wa=win(tau,st,st+1,.15,.2);if(wa<.02)continue;const u=((tau-st)/.5)%1;
      ctx.fillStyle=C(mix(acc,WHITE,.35),.85*wa*Math.sin(Math.PI*u));ctx.beginPath();ctx.arc(a.x+(b.x-a.x)*u,a.y+(b.y-a.y)*u,narrow?1.1:1.4,0,TAU);ctx.fill();}
    for(const layer of net)for(const n of layer){const k=sm((t-.2-n.l*.3)/.6);if(k>0)sparkle(ctx,n.x,n.y,((narrow?1.3:1.8)+.7*lit[n.l])*n.mag,mix(fg,acc,.35+.5*lit[n.l]),k*(.7+.3*lit[n.l]));}
    // the symbols themselves: rising from the dish, waiting in the noisy cloud, flying into the network, out again, settling, drifting off
    const r0=narrow?1.2:1.7;
    for(const s of syms){if(tau<s.ta)continue;const N=[S.R[0]+s.n[0]*sp,S.R[1]-s.n[1]*sp],Kp=[S.K[0]+s.c[0]*sp,S.K[1]-s.c[1]*sp],tw=.5+.5*Math.sin(t*2.2+s.ph);
      const IN=net[0][s.inN],OUTn=net[2][s.outN],G=[S.gx,S.gy-14];
      if(tau<s.ta+RISE){const u=sm((tau-s.ta)/RISE);trail(ctx,v=>q(G,[G[0]+(N[0]-G[0])*.15,N[1]+(G[1]-N[1])*.35],N,v),u,pale(s.k),.75,r0);}
      else if(tau<s.tl){const tq=t*9,n0=Math.floor(tq),f=tq-n0,i=syms.indexOf(s),am=sp*.07,jx=(hsh(i,n0)*(1-f)+hsh(i,n0+1)*f)*am,jy=(hsh(i+99,n0)*(1-f)+hsh(i+99,n0+1)*f)*am;
        glowDot(ctx,N[0]+jx,N[1]+jy,r0,pale(s.k),.5+.3*tw,3);}
      else if(tau<s.tl+FLY){const u=sm((tau-s.tl)/FLY),M=[(N[0]+IN.x)/2,Math.min(N[1],IN.y)-Zh*.06];trail(ctx,v=>q(N,M,[IN.x,IN.y],v),u,pale(s.k),.85,r0);}
      else if(tau<s.to)continue;
      else if(tau<s.to+OUT){const u=sm((tau-s.to)/OUT),M=[(OUTn.x+Kp[0])/2,Math.min(OUTn.y,Kp[1])-Zh*.05];trail(ctx,v=>q([OUTn.x,OUTn.y],M,Kp,v),u,mix(pale(s.k),cols[s.k%2],u),.9,r0+.3*u);}
      else if(tau<T_FADE+s.dl)glowDot(ctx,Kp[0],Kp[1],r0+.35,cols[s.k%2],.8+.2*tw,3.5);
      else{const k=(tau-T_FADE-s.dl)/1.5;if(k<1){const a=(1-k)*(1-k);ctx.fillStyle=C(mix(cols[s.k%2],fg,k),a*.9);ctx.beginPath();ctx.arc(Kp[0]+s.v[0]*k*sp*.9,Kp[1]+s.v[1]*k*sp*.9,r0*(1-.4*k),0,TAU);ctx.fill();}}}
    // 4 · localization, done by the satellites: each of the three sends a ranging pulse down; the range arcs grow with the pulses
    // until they meet at the user; a marker locks on; then the data is delivered to exactly that spot
    {const locA=win(tau,T_LOC,T_FADE,.3,.6);if(locA>.01){const U=[S.ux,S.uy],lockK=sm((tau-T_LOC-1.45)/.4),rc=mix(fg,[150,180,255],.45);
      // once the marker has locked, the arcs and range lines fade, so only the marker stays for the delivery
      const fa=1-sm((tau-T_LOC-1.75)/.6);
      for(let j=0;j<3&&fa>.01;j++){const P=satPos((tau+j*CYC/3)%CYC),Rr=Math.hypot(U[0]-P[0],U[1]-P[1]),an=Math.atan2(U[1]-P[1],U[0]-P[0]),g=sm((tau-T_LOC-.15-j*.12)/1.2),rr=Rr*g;
        if(g<=0)continue;ctx.strokeStyle=C(rc,.1*locA*fa);ctx.beginPath();ctx.moveTo(P[0],P[1]);ctx.lineTo(P[0]+Math.cos(an)*rr,P[1]+Math.sin(an)*rr);ctx.stroke();
        // a piece of wavefront, brightest in the middle and fading toward its ends
        const sp2=(narrow?30:52)/Math.max(Rr,1);ctx.lineWidth=1.2;
        for(const [f,aa] of [[1,.12],[.62,.16],[.3,.24]]){ctx.strokeStyle=C(rc,aa*(.5+.5*g)*locA*fa);ctx.beginPath();ctx.arc(P[0],P[1],rr,an-sp2*f,an+sp2*f);ctx.stroke();}ctx.lineWidth=1;
        // the ranging pulse itself, at the front of its wave, travelling from the satellite down to the user
        if(g<.995)glowDot(ctx,P[0]+Math.cos(an)*rr,P[1]+Math.sin(an)*rr,narrow?1.3:1.7,mix(rc,WHITE,.35),.95*locA,3.5);}
      const un=(1-lockK)*(narrow?10:16);if(un>.5){ctx.strokeStyle=C(acc2,.35*locA);ctx.beginPath();ctx.ellipse(U[0],U[1]-1,un*1.4,un*.7,0,0,TAU);ctx.stroke();}
      const bs=(narrow?6:9)*(1+1.4*(1-lockK)),ln=bs*.5,ba=(.25+.65*lockK)*locA*sm((tau-T_LOC-.9)/.4);ctx.strokeStyle=C(acc2,ba);ctx.lineWidth=1.3;ctx.beginPath();
      for(const [sx,sy] of [[-1,-1],[1,-1],[1,1],[-1,1]]){const x=U[0]+sx*bs,y=U[1]-2+sy*bs;ctx.moveTo(x-sx*ln,y);ctx.lineTo(x,y);ctx.lineTo(x,y-sy*ln);}ctx.stroke();ctx.lineWidth=1;
      const tl=tau-T_LOC-1.85;if(tl>0&&tl<.8){ctx.strokeStyle=C(acc2,.45*(1-tl/.8)*locA);ctx.beginPath();ctx.arc(U[0],U[1]-2,bs+tl*(narrow?16:26),0,TAU);ctx.stroke();}
      glowDot(ctx,U[0],U[1]-1,narrow?1.5:1.9,acc2,(.4+.6*lockK)*locA,4);}}
    // 5 · the decoded data goes down to the user, and the city lights up
    const delA=win(tau,T_DEL0,T_DEL1,.4,.4),cy0=limbY(S.cityX);
    if(delA>.01){const A=[S.K[0],S.K[1]+e+(narrow?14:20)],B=[S.ux,S.uy-4],M=[(A[0]+B[0])/2+(narrow?10:24),(A[1]+B[1])/2];
      ctx.strokeStyle=C(acc,.12*delA);ctx.beginPath();for(let j=0;j<=16;j++){const [x,y]=q(A,M,B,j/16);j?ctx.lineTo(x,y):ctx.moveTo(x,y);}ctx.stroke();
      for(let j=0;j<6;j++){const f=((tau-T_DEL0)*.8+j/6)%1;const [x,y]=q(A,M,B,f);glowDot(ctx,x,y,narrow?1.2:1.5,mix(acc,WHITE,.3),delA*Math.sin(Math.PI*f),3);}}
    {ctx.globalCompositeOperation='lighter';const g=ctx.createRadialGradient(S.cityX,cy0,0,S.cityX,cy0,narrow?36:60);g.addColorStop(0,C(acc,.1+.32*glowC));g.addColorStop(1,C(acc,0));ctx.fillStyle=g;ctx.fillRect(S.cityX-64,cy0-64,128,128);ctx.globalCompositeOperation='source-over';
      for(const l of lights){ctx.fillStyle=C(mix(acc,WHITE,.35),(.35+.35*(.5+.5*Math.sin(t*l.sp+l.ph)))*(.65+.45*glowC));ctx.beginPath();ctx.arc(l.x,l.y,l.r*(1+.25*glowC),0,TAU);ctx.fill();}}
  }
  return {resize,step,draw,still:11.2};
}

/* ===================== 3D helpers (Three.js is loaded by three-loader.js) ===================== */
// One renderer is shared by the globe and the helices; each owns a scene and gives it back when it is taken down (dispose).
// Colours are used exactly as given (no colour management), so the 3D scenes match the 2D ones; glows add up like light.
const V={add:(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],sub:(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],mul:(a,s)=>[a[0]*s,a[1]*s,a[2]*s],
  madd:(a,b,s)=>[a[0]+b[0]*s,a[1]+b[1]*s,a[2]+b[2]*s],dot:(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],len:a=>Math.hypot(a[0],a[1],a[2]),
  norm:a=>{const l=Math.hypot(a[0],a[1],a[2])||1;return [a[0]/l,a[1]/l,a[2]/l];},cross:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],
  lerp:(a,b,u)=>[a[0]+(b[0]-a[0])*u,a[1]+(b[1]-a[1])*u,a[2]+(b[2]-a[2])*u]};
const G3={r:null,pr:1,
  renderer(){if(!this.r){THREE.ColorManagement.enabled=false;
      this.r=new THREE.WebGLRenderer({canvas:document.getElementById('gl'),antialias:true,preserveDrawingBuffer:true,powerPreference:'high-performance'});
      this.r.outputColorSpace=THREE.LinearSRGBColorSpace;this.r.setClearColor(new THREE.Color(BG[0]/255,BG[1]/255,BG[2]/255),1);}return this.r;},
  // copy the canvas, as it has just been drawn, into an image of its size. Three.js (r170) does not choose the texture unit when the image is still
  // bound to it, and would then copy into whatever another unit holds
  copy(t){const r=this.r;r.state.activeTexture(r.getContext().TEXTURE0);r.copyFramebufferToTexture(t);},
  size(w,h){const r=this.renderer(),pr=Math.min(devicePixelRatio||1,2);if(r.getPixelRatio()!==pr)r.setPixelRatio(pr);r.setSize(w,h,false);this.pr=pr;},
  // the page's background glow, drawn into the scene so the canvas can be opaque
  background(scene){const m=new THREE.ShaderMaterial({uniforms:{uRes:{value:new THREE.Vector2(1,1)}},depthTest:false,depthWrite:false,
      vertexShader:'void main(){gl_Position=vec4(position.xy,0.,1.);}',
      fragmentShader:'uniform vec2 uRes;void main(){vec2 c=vec2(.72,.52)*uRes;float d=length((gl_FragCoord.xy-c)/(vec2(.8,.75)*uRes))/.7;gl_FragColor=vec4(mix(vec3(14.,22.,51.),vec3(7.,11.,26.),clamp(d,0.,1.))/255.,1.);}'});
    const q=new THREE.Mesh(new THREE.PlaneGeometry(2,2),m);q.frustumCulled=false;q.renderOrder=-10;scene.add(q);return m;},
  // round glowing points; size in CSS pixels at the focus distance (uAtt=1) or fixed (uAtt=0); a negative size draws a soft halo
  ptsMat(att=1){return new THREE.ShaderMaterial({uniforms:{uPR:{value:1},uD:{value:8},uAtt:{value:att},uT:{value:0}},transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,
    vertexShader:`attribute vec4 col;attribute float sz;attribute vec2 tw;uniform float uPR,uD,uAtt,uT;varying vec4 vC;varying float vS;
      void main(){vec4 mv=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*mv;
        float f=1.-tw.x*(.5+.5*sin(uT*(.6+fract(tw.y*7.13)*1.8)+tw.y*6.283));vC=vec4(col.rgb,col.a*f);vS=sz<0.?1.:0.;
        gl_PointSize=max(abs(sz)*uPR*mix(1.,uD/max(-mv.z,.01),uAtt),1.);}`,
    fragmentShader:`varying vec4 vC;varying float vS;void main(){vec2 p=gl_PointCoord*2.-1.;float d=dot(p,p);if(d>1.)discard;
      float a=vS>.5?exp(-d*3.2)*(1.-d):(smoothstep(.17,.0,d)*.9+exp(-d*6.)*.45)*(1.-d);gl_FragColor=vec4(vC.rgb*vC.a*a,1.);}`});},
  // a static point cloud: arrays of positions, colours [r,g,b] 0..255, alphas, sizes, twinkle [amp,phase]
  cloud(P,Cl,A,S,TW,att=1){const T=THREE,n=P.length,g=new T.BufferGeometry(),p=new Float32Array(n*3),c=new Float32Array(n*4),s=new Float32Array(n),w=new Float32Array(n*2);
    for(let i=0;i<n;i++){p.set(P[i],i*3);c[i*4]=Cl[i][0]/255;c[i*4+1]=Cl[i][1]/255;c[i*4+2]=Cl[i][2]/255;c[i*4+3]=A[i];s[i]=S[i];if(TW){w[i*2]=TW[i][0];w[i*2+1]=TW[i][1];}}
    g.setAttribute('position',new T.BufferAttribute(p,3));g.setAttribute('col',new T.BufferAttribute(c,4));g.setAttribute('sz',new T.BufferAttribute(s,1));g.setAttribute('tw',new T.BufferAttribute(w,2));
    const o=new T.Points(g,this.ptsMat(att));o.frustumCulled=false;return o;},
  recolor(o,Cl){const c=o.geometry.attributes.col;for(let i=0;i<Cl.length;i++){c.array[i*4]=Cl[i][0]/255;c.array[i*4+1]=Cl[i][1]/255;c.array[i*4+2]=Cl[i][2]/255;}c.needsUpdate=true;},
  // immediate-mode points, refilled every frame (like drawing on a 2D canvas)
  dyn(scene,NP){const T=THREE,A=(a,n)=>new T.BufferAttribute(a,n).setUsage(T.DynamicDrawUsage);
    const pg=new T.BufferGeometry(),P=new Float32Array(NP*3),Cc=new Float32Array(NP*4),S=new Float32Array(NP);
    pg.setAttribute('position',A(P,3));pg.setAttribute('col',A(Cc,4));pg.setAttribute('sz',A(S,1));pg.setAttribute('tw',new T.BufferAttribute(new Float32Array(NP*2),2));
    const pts=new T.Points(pg,this.ptsMat(1));pts.frustumCulled=false;pts.renderOrder=6;scene.add(pts);
    let np=0;
    return {mat:pts.material,clear(){np=0;},
      p(v,c,a,s){if(np>=NP||a<.004)return;const i=np++;P[i*3]=v[0];P[i*3+1]=v[1];P[i*3+2]=v[2];Cc[i*4]=c[0]/255;Cc[i*4+1]=c[1]/255;Cc[i*4+2]=c[2]/255;Cc[i*4+3]=a;S[i]=s;},
      commit(){pg.setDrawRange(0,np);pg.attributes.position.needsUpdate=true;pg.attributes.col.needsUpdate=true;pg.attributes.sz.needsUpdate=true;}};},
  // centre the scene on the free zone Z and size it to fit: ext = [width,height] of the scene in world units around target
  frame(cam,w,h,L,ext){const {Z}=L,Zw=Z.x1-Z.x0,Zh=Z.y1-Z.y0,th=Math.tan(cam.fov*Math.PI/360),d=Math.max(ext[1]*h/Zh,ext[0]*h/Zw)/(2*th);
    cam.aspect=w/h;cam.setViewOffset(w,h,w/2-(Z.x0+Z.x1)/2,h/2-(Z.y0+Z.y1)/2,w,h);cam.updateProjectionMatrix();return {d,k:(h/2)/th/d};},
  dispose(scene){scene.traverse(o=>{if(o.geometry)o.geometry.dispose();if(o.material){const m=o.material;for(const k in m)if(m[k]&&m[k].isTexture)m[k].dispose();
      if(m.uniforms)for(const k in m.uniforms){const v=m.uniforms[k].value;if(v&&v.isTexture)v.dispose();}m.dispose();}});}
};

// smooth lines of any width: each segment is a screen-facing strip with a soft one-pixel edge, so thin lines don't
// shimmer and nothing is dotted; filled every frame like dyn. Width in CSS pixels; widths under one device pixel fade instead.
G3.rib=function(scene,N){const T=THREE,P=new Float32Array(N*12),Q=new Float32Array(N*12),Cc=new Float32Array(N*16),W=new Float32Array(N*4),SV=new Float32Array(N*8),I=new Uint32Array(N*6);
  for(let i=0;i<N;i++){const v=i*4;I.set([v,v+1,v+2,v+2,v+1,v+3],i*6);SV.set([0,-1,0,1,1,-1,1,1],i*8);}
  const g=new T.BufferGeometry(),A=(a,n)=>new T.BufferAttribute(a,n).setUsage(T.DynamicDrawUsage),aP=A(P,3),aQ=A(Q,3),aC=A(Cc,4),aW=A(W,1);
  g.setAttribute('position',aP);g.setAttribute('pb',aQ);g.setAttribute('col',aC);g.setAttribute('wd',aW);g.setAttribute('sv',new T.BufferAttribute(SV,2));g.setIndex(new T.BufferAttribute(I,1));
  const mat=new T.ShaderMaterial({uniforms:{uRes:{value:new T.Vector2(1,1)},uPR:{value:1}},transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,
    vertexShader:`attribute vec3 pb;attribute vec2 sv;attribute vec4 col;attribute float wd;uniform vec2 uRes;uniform float uPR;varying vec4 vC;varying float vD;varying float vH;
      void main(){mat4 M=projectionMatrix*modelViewMatrix;vec4 a=M*vec4(position,1.),b=M*vec4(pb,1.),me=sv.x<.5?a:b;
        vec2 sa=a.xy/a.w*uRes*.5,sb=b.xy/b.w*uRes*.5,d=sb-sa;float l=length(d);d=l>1e-4?d/l:vec2(1.,0.);
        float px=wd*uPR,hw=max(px*.5,.5),h=hw+1.;me.xy+=vec2(-d.y,d.x)*sv.y*h/(uRes*.5)*me.w;gl_Position=me;
        vC=vec4(col.rgb,col.a*min(1.,px));vD=sv.y*h;vH=hw;}`,
    fragmentShader:`varying vec4 vC;varying float vD;varying float vH;void main(){float a=clamp(vH+.5-abs(vD),0.,1.);gl_FragColor=vec4(vC.rgb*vC.a*a,1.);}`});
  const mesh=new T.Mesh(g,mat);mesh.frustumCulled=false;mesh.renderOrder=5;scene.add(mesh);let n=0;
  const put=(a,b,c,al,w,c2,al2)=>{if(n>=N)return;if(c2===undefined){c2=c;al2=al;}if(al<.004&&al2<.004)return;const i=n++;
    for(let k=0;k<4;k++){P.set(a,i*12+k*3);Q.set(b,i*12+k*3);const cc=k<2?c:c2,aa=Math.min(1,k<2?al:al2);Cc[i*16+k*4]=cc[0]/255;Cc[i*16+k*4+1]=cc[1]/255;Cc[i*16+k*4+2]=cc[2]/255;Cc[i*16+k*4+3]=aa;W[i*4+k]=w;}};
  const o={mesh,mat,clear(){n=0;},
    s:put,
    // a curve f(u), u in [0,1]; the alpha can follow the curve (af(u) multiplies it)
    curve(f,m,c,al,w,af){let pv=f(0),pa=af?af(0):1;for(let j=1;j<=m;j++){const u=j/m,v=f(u),aa=af?af(u):1;put(pv,v,c,al*pa,w,c,al*aa);pv=v;pa=aa;}},
    // a closed polyline through points
    loop(pts,c,al,w){for(let j=0;j<pts.length;j++)put(pts[j],pts[(j+1)%pts.length],c,al,w);},
    size(w,h,pr){mat.uniforms.uRes.value.set(w*pr,h*pr);mat.uniforms.uPR.value=pr;},
    commit(){g.setDrawRange(0,n*6);for(const [at,k] of [[aP,12],[aQ,12],[aC,16],[aW,4]]){at.clearUpdateRanges();at.addUpdateRange(0,Math.max(1,n*k));at.needsUpdate=true;}}};
  return o;};

/* ===================== The light theme's picture ===================== */
// Every scene is drawn as at night: light added to a night sky. By day that is only the sketch. The Earth is in it as a ball of empty sky, which hides what is
// behind it. The canvas is copied into an image, and one pass over the whole canvas paints the day from that: the sky, with the colours of the CSS behind the hero
// (home.css), the Earth in its own colours (earth.js), and the light on top. L: the light at this pixel, without the night sky's own glow (see G3.background);
// a: its strength; h: its hue. Off the Earth light becomes ink: the stronger the light, the more ink, in a deeper shade of its hue; near-white light becomes
// navy. The Earth is dark, so on it light stays light: a little brightens the ground, a lot shows in its own colour. There it also throws a faint shadow to the
// lower right, as the raised coasts do, so that satellites and links are easy to see on sand and snow too.
const DAYFS=`uniform sampler2D tN;uniform vec2 uRes;uniform vec3 uTop,uMid,uBot,uEye,uAhead;uniform mat3 uTurn;uniform float uE,uPR;varying vec3 vD;${EARTH.glsl}
vec3 light(vec2 at,float d){return max(texture2D(tN,at/uRes).rgb-mix(vec3(14.,22.,51.),vec3(7.,11.,26.),d)/255.,0.);}
float most(vec3 c){return max(c.r,max(c.g,c.b));}
void main(){vec2 at=gl_FragCoord.xy,uv=at/uRes;float d=clamp(length((at-vec2(.72,.52)*uRes)/(vec2(.8,.75)*uRes))/.7,0.,1.);
  vec3 L=light(at,d);float a=most(L);vec3 h=L/max(a,1e-4);float sat=smoothstep(.12,.45,1.-min(h.r,min(h.g,h.b)));
  vec3 sky=uv.y>.45?mix(uMid,uTop,(uv.y-.45)/.55):mix(uBot,uMid,uv.y/.45);
  vec4 E=uE>.5?earthAlong(uEye,normalize(vD),uTurn,uAhead):vec4(0.);
  vec3 b=mix(vec3(1.),sky,d)*(1.-E.a)+E.rgb;if(E.a>.93)b*=1.-.5*max(most(light(at+vec2(-1.6,1.6)*uPR,d))-a,0.);
  vec3 ink=mix(b,mix(vec3(36.,48.,79.)/255.,pow(h,vec3(1.6))*.85,sat),clamp(a*1.3,0.,1.));
  vec3 lit=mix(1.-(1.-b)*(1.-clamp(L*1.15,0.,1.)),mix(h,pow(h,vec3(1.35)),sat),smoothstep(.12,.6,a));
  gl_FragColor=vec4(mix(ink,lit,smoothstep(.93,1.,E.a)),1.);}`;
// draw a scene on the canvas. E: the Earth in it, if there is one (see paint)
G3.draw=function(scene,cam,E){const r=this.renderer();r.render(scene,cam);if(DAY())(this.day=this.day||this.makeDay()).paint(cam,E);};
G3.makeDay=function(){const T=THREE,r=this.renderer(),still=matchMedia('(prefers-reduced-motion: reduce)').matches,sz=new T.Vector2(),v1=value=>({value}),v3=()=>v1(new T.Vector3());
  const u={tN:v1(null),uRes:v1(new T.Vector2()),uPR:v1(1),uTop:v3(),uMid:v3(),uBot:v3(),uE:v1(0),uInv:v1(new T.Matrix4()),uEye:v3(),uAhead:v3(),uTurn:v1(new T.Matrix3()),
    uLand:v1(null),uHas:v1(0),uGround:v1(null),uData:v1(null),uTer:v1(0),uCl:v1(1),uT:v1(0),uTr:v3(),uTr2:v3()};
  const pass=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({uniforms:u,depthTest:false,depthWrite:false,fragmentShader:DAYFS,
    vertexShader:'uniform mat4 uInv;uniform vec3 uEye;varying vec3 vD;void main(){vec4 f=uInv*vec4(position.xy,1.,1.);vD=f.xyz/f.w-uEye;gl_Position=vec4(position.xy,0.,1.);}'}));
  const ps=new T.Scene(),pc=new T.Camera();pass.frustumCulled=false;ps.add(pass);
  // on the graphics card, until the theme turns dark: sketch, the copy of the canvas, and the terrain (85 MB, or 21 MB on narrow screens)
  let sketch=null,terrain=null,pal=null;
  const put=(i,picture)=>{const t=u[i?'uData':'uGround'].value=new T.Texture(picture);
    t.minFilter=T.LinearMipmapLinearFilter;t.wrapS=T.RepeatWrapping;t.anisotropy=r.capabilities.getMaxAnisotropy();t.flipY=false;t.needsUpdate=true;r.initTexture(t);};
  return {
    // E: the group that turns with the Earth (spin), the map of land as a texture or null (land), how much of the clouds shows (clouds), and the globe's time (t)
    paint(cam,E){r.getDrawingBufferSize(sz);
      if(!sketch||sketch.image.width!==sz.x||sketch.image.height!==sz.y){if(sketch)sketch.dispose();sketch=u.tN.value=new T.FramebufferTexture(sz.x,sz.y);u.uRes.value.copy(sz);u.uPR.value=G3.pr;}
      G3.copy(sketch);
      if(pal!==PAL){pal=PAL;const css=getComputedStyle(document.documentElement),c=new T.Color();
        for(const [k,name] of [['uTop','--sky-top'],['uMid','--sky-mid'],['uBot','--bg']])u[k].value.setFromColor(c.set(css.getPropertyValue(name).trim()));
        u.uTr.value.fromArray(PAL.acc).divideScalar(255);u.uTr2.value.fromArray(PAL.acc2).divideScalar(255);}
      u.uE.value=E?1:0;
      if(E){const m=cam.matrixWorld,e=m.elements;u.uInv.value.multiplyMatrices(m,cam.projectionMatrixInverse);u.uEye.value.set(e[12],e[13],e[14]);u.uAhead.value.set(-e[8],-e[9],-e[10]);
        u.uTurn.value.setFromMatrix4(E.spin.matrixWorld).transpose();u.uLand.value=E.land;u.uHas.value=E.land?1:0;u.uCl.value=E.clouds;u.uT.value=E.t;}
      // in the signal view too, where there is no Earth, so that it comes back with its terrain. The globe's clock runs on for longer than the terrain's fade
      // before the Earth can be seen again, so there is no fade left then
      if(!terrain)terrain=EARTH.arrival(G3.terrainW,still,put);u.uTer.value=terrain(u.uT.value,G3.busy);
      r.render(ps,pc);},
    shown:()=>u.uTer.value,
    drop(){for(const k of ['tN','uGround','uData'])if(u[k].value){u[k].value.dispose();u[k].value=null;}sketch=terrain=null;u.uTer.value=0;}};};
addEventListener('themechange',()=>{if(G3.day&&!DAY())G3.day.drop();});

// The coastlines (EARTH.map in earth.js), once per page; land stays null if they do not arrive. Positions everywhere use
// G3.ll(lat,lon): lon 0 faces +z, east is +x, north is +y.
G3.ll=(la,lo)=>{const a=la*Math.PI/180,b=lo*Math.PI/180;return [Math.cos(a)*Math.sin(b),Math.sin(a),Math.cos(a)*Math.cos(b)];};
G3.loadLand=function(){return EARTH.map().then(cv=>this.land=cv&&{cv});};

/* ===================== The globe: Istanbul's story, and a dive from any point of the globe ===================== */
// Calm on any screen: land and coastlines come smooth from the Earth's shader (no dot matrix), links, circles and curves are
// smooth lines (nothing dotted), satellite lights are steady and the stars barely twinkle.
// The user is in Istanbul. The Earth turns slowly while Istanbul faces you and swings round faster while it is on the far
// side, so most of the time you watch Istanbul's story. Drag to turn the globe yourself (on a phone, sideways drags; the
// page still scrolls up and down).
// One story (12 s), in the order it happens:
//   1 · three satellites in view locate Istanbul by ranging: their spheres draw circles on the ground that cross there; the
//       three are amber, rose and ice, the colours of the three signals in the I/Q helices;
//   2 · the serving satellite steers its spot beam onto Istanbul;
//   3 · a gateway (a ground station elsewhere: Svalbard, Lisbon, Nairobi ...) sends the data up; it hops along the shortest
//       route of the moment across the inter-satellite links to the serving satellite, comes down the beam, and Istanbul
//       lights up.
// The links change as the satellites move: each satellite keeps its neighbours in its own plane and links to the nearest
// satellite of the next plane while that one is in range, so cross-plane links stretch, fade, switch partners and return.
// A few packets keep hopping across the mesh all the time.
// A click (or tap) on the Earth starts a dive to that point (dive): the Earth stops and turns the point to face you, three
// satellites locate it by ranging, then each of the three steers a beam there in its own colour and sends its signal down it,
// and the camera dives to the ground: the satellites shrink away but their beams stay, and near the ground each beam starts to
// wobble with the wave it carries, the three meeting at the point. undive goes back up. journeySim turns the end of the dive
// into the I/Q helices, where the three signals run together with noise and are separated again.
function globeSim(){
  const T=THREE,R0=mulberry(11),g0=gauss(R0),RT=mulberry(77);
  const CYC=12,NS=28,TR=.45,HOP=.34,T_LOC=.6,T_BEAM=2.6,T_UP=3.2,T_HOP=4.5,T_FADE=10.2;
  // the dive, in seconds since the click: the point turns to face you by A1; the camera dives from Z0 to Z1, down to RZ from
  // the Earth's centre. Back up: the camera rises from OZ0 to OZ1, and the Earth turns back from OU0 to OU1
  const A1=.8,Z0=1.5,Z1=3.5,RZ=1.4,OZ0=1,OZ1=2.9,OU0=1.9,OU1=3.8;
  const ez=u=>{u=Math.max(0,Math.min(1,u));return u<.5?4*u*u*u:1-Math.pow(-2*u+2,3)/2;};
  const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
  const RO=1.3,NPL=6,NPS=10,NSAT=NPL*NPS,INC=.93,OMS=.06,SUN=V.norm([.9,.35,-1]),XMAX=.9;
  // spin: slow while Istanbul faces you, fast on the far side; a story starts only while Istanbul is inside [PH_IN, PH_OUT]
  const WF=.022,WB=.36,PHI0=-.7,PH_IN=-.9,PH_OUT=.6,HOLD=6;
  const wrapA=a=>a-TAU*Math.round(a/TAU);
  const win=(x,a,b,ra,rb)=>sm((x-a)/ra)*(1-sm((x-b)/rb)),ang=(a,b)=>Math.acos(Math.max(-1,Math.min(1,V.dot(a,b))));
  const IST=G3.ll(41.01,28.98);
  // real cities (latitude, longitude), for the night lights
  const CITIES=[[40.7,-74],[34.05,-118.24],[41.88,-87.63],[29.76,-95.37],[43.65,-79.38],[19.43,-99.13],[25.76,-80.19],[37.77,-122.42],[47.61,-122.33],[45.5,-73.57],[33.75,-84.39],
    [32.78,-96.8],[38.9,-77.04],[39.74,-104.99],[4.71,-74.07],[-12.05,-77.04],[-33.45,-70.67],[-34.6,-58.38],[-23.55,-46.63],[-22.91,-43.17],[10.48,-66.9],[-15.79,-47.88],
    [51.5,-.13],[48.86,2.35],[40.42,-3.7],[41.39,2.17],[38.72,-9.14],[41.9,12.5],[45.46,9.19],[52.52,13.4],[52.37,4.9],[50.85,4.35],[48.14,11.58],[48.21,16.37],[52.23,21.01],
    [59.33,18.07],[55.76,37.62],[59.93,30.36],[50.45,30.52],[39.93,32.86],[38.42,27.14],[37.98,23.73],[44.43,26.1],[47.5,19.04],[53.35,-6.26],[55.68,12.57],
    [30.04,31.24],[6.52,3.38],[-4.44,15.27],[-26.2,28.05],[-33.92,18.42],[-1.29,36.82],[9.03,38.74],[33.57,-7.59],[36.75,3.06],[5.6,-.19],[14.72,-17.47],[-6.79,39.21],
    [24.71,46.68],[25.2,55.27],[35.69,51.39],[33.31,44.36],[31.95,35.93],[24.86,67],[31.55,74.34],[28.61,77.21],[19.08,72.88],[22.57,88.36],[12.97,77.59],[13.08,80.27],
    [23.81,90.41],[41.3,69.24],[43.24,76.89],[55.03,82.92],[13.76,100.5],[1.35,103.82],[3.14,101.69],[-6.21,106.85],[14.6,120.98],[10.82,106.63],[21.03,105.85],[22.32,114.17],
    [31.23,121.47],[39.9,116.4],[23.13,113.26],[30.57,104.07],[30.59,114.31],[34.34,108.94],[37.57,126.98],[35.68,139.69],[34.69,135.5],[25.03,121.57],[43.06,141.35],
    [-33.87,151.21],[-37.81,144.96],[-27.47,153.03],[-31.95,115.86],[-36.85,174.76],[-41.29,174.78],[61.22,-149.9],[21.31,-157.86],[64.15,-21.94],[60.17,24.94]].map(([a,b])=>G3.ll(a,b));
  // ground stations that can be the gateway (Svalbard, Tromsø, Reykjavik, Dublin, Lisbon, Marrakesh, Nairobi, Muscat, Almaty, Astana);
  // only those 26°–63° from Istanbul, so the data needs a few hops
  const GWS=[[78.23,15.39],[69.65,18.96],[64.15,-21.94],[53.35,-6.26],[38.72,-9.14],[31.63,-8.0],[-1.29,36.82],[23.59,58.41],[43.24,76.89],[51.17,71.45]]
    .map(([a,b])=>G3.ll(a,b)).filter(v=>{const a=ang(v,IST);return a>.45&&a<1.1;});
  const CL=()=>{const {fg,acc,acc2}=PAL;return [acc,acc2,mix(fg,[110,190,255],.55)];};
  const tang=n=>{const a=Math.abs(n[1])<.9?[0,1,0]:[1,0,0],t1=V.norm(V.cross(a,n));return [t1,V.cross(n,t1)];};

  const scene=new T.Scene(),cam=new T.PerspectiveCamera(30,1,.1,300),bgM=G3.background(scene),PM=[];
  const outer=new T.Group();scene.add(outer);const spin=new T.Group();outer.add(spin);
  const qBase=new T.Quaternion().setFromEuler(new T.Euler(.34,0,.2)),qY=new T.Quaternion(),qP=new T.Quaternion(),qX=new T.Quaternion(),qA=new T.Quaternion(),QI=new T.Quaternion(),XA=new T.Vector3(1,0,0),YA=new T.Vector3(0,1,0);
  // the view: yaw and pitch from dragging (with a little inertia); eS is the Earth's spin angle, wS its speed
  let vy=0,vp=0,vyV=0,dragging=false,lastMove=0,hold=0,eS=null,wS=WF,SG=1,CD=[0,0,1];
  // qX: the extra turn of a dive, which brings the clicked point round to face the camera (none otherwise)
  function applyView(){qY.setFromAxisAngle(YA,vy);qP.setFromAxisAngle(XA,vp);outer.quaternion.copy(qX).multiply(qP).multiply(qY).multiply(qBase);spin.rotation.y=eS||0;scene.updateMatrixWorld(true);}
  const tv=new T.Vector3(),OW=v=>{tv.set(v[0],v[1],v[2]).applyMatrix4(outer.matrixWorld);return [tv.x,tv.y,tv.z];};
  // positions in the globe's own frame: an earth-fixed point at spin angle e, and a satellite at time t
  const earthL=(v,e)=>{const c=Math.cos(e),s=Math.sin(e);return [c*v[0]+s*v[2],v[1],-s*v[0]+c*v[2]];};
  const satL=(p,k,t)=>{const om=p*TAU/NPL+.4,u=OMS*t+k*TAU/NPS+p*TAU/NPS*.4,x=Math.cos(u),z=-Math.sin(u),y1=-z*Math.sin(INC),z1=z*Math.cos(INC),c=Math.cos(om),s=Math.sin(om);
    return [RO*(c*x+s*z1),RO*y1,RO*(-s*x+c*z1)];};
  // Istanbul's angle round the Earth's axis, measured from the meridian facing the camera (negative: still coming round)
  function phiOf(e){const A=OW([0,1,0]),I=OW(earthL(IST,e)),Ip=V.madd(I,A,-V.dot(I,A)),Cp=V.madd(CD,A,-V.dot(CD,A));return SG*Math.atan2(V.dot(A,V.cross(Cp,Ip)),V.dot(Cp,Ip));}
  // the inter-satellite links of the moment: own plane always; nearest satellite of the next plane, fading out when it is far
  // or when another one is about to take over
  function links(U){const L=[],X=new Map();for(let p=0;p<NPL;p++)for(let k=0;k<NPS;k++){const i=p*NPS+k;L.push({a:i,b:p*NPS+(k+1)%NPS,s:1});
      for(const q of [(p+1)%NPL,(p+NPL-1)%NPL]){let d1=9,d2=9,j1=-1;for(let m=0;m<NPS;m++){const j=q*NPS+m,d=ang(U[i],U[j]);if(d<d1){d2=d1;d1=d;j1=j;}else if(d<d2)d2=d;}
        const s=sm((d2-d1)/.1)*(1-sm((d1-XMAX)/.12)),key=Math.min(i,j1)*NSAT+Math.max(i,j1);if(s>.01&&s>(X.get(key)||0))X.set(key,s);}}
    for(const [key,s] of X)L.push({a:Math.floor(key/NSAT),b:key%NSAT,s});
    return L;}
  const satsAt=t=>{const P=[];for(let i=0;i<NSAT;i++)P.push(satL(i/NPS|0,i%NPS,t));return P;};
  // shortest route over the links usable at time t (length along the shell, plus a little per hop)
  function route(a,b,t){const U=satsAt(t).map(V.norm),adj=U.map(()=>[]);for(const l of links(U))if(l.s>.5){adj[l.a].push(l.b);adj[l.b].push(l.a);}
    const dist=new Array(NSAT).fill(1e9),prev=new Array(NSAT).fill(-1),done=new Array(NSAT).fill(false);dist[a]=0;
    for(;;){let x=-1;for(let i=0;i<NSAT;i++)if(!done[i]&&(x<0||dist[i]<dist[x]))x=i;if(x<0||x===b||dist[x]>=1e9)break;done[x]=true;
      for(const y of adj[x]){const d=dist[x]+ang(U[x],U[y])+.15;if(d<dist[y]){dist[y]=d;prev[y]=x;}}}
    const r=[b];while(r[0]!==a&&prev[r[0]]>=0)r.unshift(prev[r[0]]);return r[0]===a?r:[a,b];}

  // the earth at night: dark oceans, land a shade lighter and coastlines a soft glow, both from the land mask (mipmapped, sampled
  // without a seam), gently lit by the sun, with a glow at the rim
  const earthM=new T.ShaderMaterial({uniforms:{uLand:{value:null},uHas:{value:0},uSun:{value:new T.Vector3(...SUN)},uSea:{value:new T.Vector3()},uGround:{value:new T.Vector3()},uSky:{value:new T.Vector3()},uCoast:{value:new T.Vector3()},uTr:{value:new T.Vector3()},uTr2:{value:new T.Vector3()},uT:{value:0}},
    vertexShader:'varying vec3 vN;varying vec3 vW;varying vec3 vL;void main(){vL=position;vec4 w=modelMatrix*vec4(position,1.);vW=w.xyz;vN=normalize(mat3(modelMatrix)*normal);gl_Position=projectionMatrix*viewMatrix*w;}',
    fragmentShader:`uniform sampler2D uLand;uniform float uHas,uT;uniform vec3 uSun,uSea,uGround,uSky,uCoast,uTr,uTr2;varying vec3 vN;varying vec3 vW;varying vec3 vL;
      void main(){vec3 n=normalize(vN),v=normalize(cameraPosition-vW),p=normalize(vL);float lo=atan(p.x,p.z)/6.2831853,la=asin(clamp(p.y,-1.,1.))/3.1415927+.5;
        vec2 ua=vec2(lo+.5,la),ub=vec2(fract(lo+1.),la),dx=dFdx(ua),dy=dFdy(ua),dxb=dFdx(ub),dyb=dFdy(ub);if(abs(dxb.x)+abs(dyb.x)<abs(dx.x)+abs(dy.x)){dx=dxb;dy=dyb;}
        float ld=uHas*textureGrad(uLand,ua,dx,dy).r,day=dot(n,uSun);
        float sl=smoothstep(-.25,.75,day);vec3 c=mix(uSea,uGround,ld)*(.8+.3*sl);c+=uCoast*pow(clamp(4.*ld*(1.-ld),0.,1.),1.3)*(.6+.4*smoothstep(-.3,.6,day));
        // Türkiye: a warm tint inside, a soft light that drifts slowly across it from west to east, a glowing border a couple
        // of pixels wide (from a slightly blurred sample, so it stays smooth on any screen) and a faint glow around it
        float tk=uHas*textureGrad(uLand,ua,dx,dy).g,tb=uHas*textureGrad(uLand,ua,dx*2.6,dy*2.6).g,th=uHas*textureGrad(uLand,ua,dx*9.,dy*9.).g;
        if(th>.003){float lon=lo*360.,gr=clamp((lon-26.)/19.,0.,1.),lit=.78+.22*smoothstep(-.3,.6,day);vec3 tc=mix(uTr,uTr2,gr*.55);
          float sw=mod(uT*2.6,46.)+12.,band=exp(-pow((lon-sw)/3.2,2.));
          c=mix(c,c*.55+tc*.3*lit,tk);c+=tc*band*tk*.2;
          c+=tc*pow(clamp(4.*tb*(1.-tb),0.,1.),1.15)*(.86+.14*sin(uT*.9))*.95*lit;c+=tc*th*(1.-tk)*.16;}
        float rim=pow(1.-max(dot(n,v),0.),3.);c+=uSky*rim*(.06+.38*smoothstep(-.3,.7,day));gl_FragColor=vec4(c,1.);}`});
  // by day: a ball of empty night sky (see The light theme's picture)
  const earthD=new T.ShaderMaterial({uniforms:bgM.uniforms,fragmentShader:bgM.fragmentShader,vertexShader:'void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}'});
  const earth=new T.Mesh(new T.SphereGeometry(1,128,96),earthM);spin.add(earth);
  const atmM=new T.ShaderMaterial({uniforms:{uC:{value:new T.Vector3()},uSun:{value:new T.Vector3(...SUN)}},side:T.BackSide,transparent:true,depthWrite:false,blending:T.AdditiveBlending,
    vertexShader:'varying vec3 vNv;varying vec3 vW;void main(){vNv=normalize(normalMatrix*normal);vW=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:'uniform vec3 uC,uSun;varying vec3 vNv;varying vec3 vW;void main(){float i=pow(clamp(-vNv.z/.42,0.,1.),2.4);float s=.4+.8*smoothstep(-.5,.8,dot(normalize(vW),uSun));gl_FragColor=vec4(uC*i*s*.34,1.);}'});
  const atm=new T.Mesh(new T.SphereGeometry(1.1,72,48),atmM);atm.renderOrder=1;scene.add(atm);
  // city lights: a soft glow and a few steady lights per city; built once the land data has arrived
  let lights=null;
  function buildLand(L){const tx=new T.CanvasTexture(L.cv);tx.generateMipmaps=true;tx.minFilter=T.LinearMipmapLinearFilter;tx.magFilter=T.LinearFilter;tx.wrapS=T.RepeatWrapping;
    tx.anisotropy=G3.renderer().capabilities.getMaxAnisotropy();earthM.uniforms.uLand.value=tx;earthM.uniforms.uHas.value=1;
    const lP=[],lA=[],lS=[],R=mulberry(23),g=gauss(R);
    for(const c of CITIES){const [t1,t2]=tang(c),n=3+(R()*3|0);
      for(let i=0;i<n;i++){const p=V.norm(V.add(c,V.add(V.mul(t1,g()*.012),V.mul(t2,g()*.012))));lP.push(V.mul(p,1.004));lA.push(.35+.3*R());lS.push(2.2+R()*1.2);}
      lP.push(V.mul(c,1.005));lA.push(.12);lS.push(-(16+R()*8));}
    lights=G3.cloud(lP,lP.map(()=>[255,255,255]),lA,lS,null,1);spin.add(lights);PM.push(lights.material);palSeen=null;if(S.d)resizeMats();}
  // the sky (the camera stays put, so the stars do not crawl; they twinkle only a little)
  const sP=[],sA=[],sS=[],sT=[],sMix=[],nMW=V.norm([.7,-.65,.25]),[mb1,mb2]=tang(nMW);
  for(let i=0;i<1500;i++){sP.push(V.mul(V.norm([g0(),g0(),g0()]),60));sMix.push(R0()*.5);sA.push(.35+.6*R0());sS.push(1.6+Math.pow(R0(),3)*3.4);sT.push([.12,R0()]);}
  for(let i=0;i<4500;i++){const a=R0()*TAU;sP.push(V.mul(V.norm(V.madd(V.add(V.mul(mb1,Math.cos(a)),V.mul(mb2,Math.sin(a))),nMW,g0()*.09)),60));sMix.push(.3+R0()*.4);sA.push(.14+.4*R0()*R0());sS.push(1.2+R0()*.8);sT.push([.06,R0()]);}
  const stars=G3.cloud(sP,sP.map(()=>[255,255,255]),sA,sS,sT,0);scene.add(stars);
  const bodyGeo=new T.BoxGeometry(.026,.026,.034),panGeo=new T.PlaneGeometry(.052,.018),bodyM=new T.MeshBasicMaterial(),panM=new T.MeshBasicMaterial({side:T.DoubleSide}),satG=[];
  for(let i=0;i<NSAT;i++){const gr=new T.Group();gr.add(new T.Mesh(bodyGeo,bodyM));for(const sx of [-1,1]){const m=new T.Mesh(panGeo,panM);m.position.x=sx*.043;gr.add(m);}scene.add(gr);satG.push(gr);}
  // beams (cones, narrow at the satellite) and the ranging spheres
  const coneM=()=>new T.ShaderMaterial({uniforms:{uA:{value:0},uC:{value:new T.Vector3()}},transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,
    vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:'uniform float uA;uniform vec3 uC;varying vec2 vUv;void main(){gl_FragColor=vec4(uC*uA*mix(.05,.22,vUv.y),1.);}'});
  const coneGeo=new T.ConeGeometry(1,1,48,1,true),mkCone=()=>{const m=new T.Mesh(coneGeo,coneM());m.renderOrder=3;m.visible=false;scene.add(m);return m;};
  const beamDn=mkCone(),beamUp=mkCone(),beamR=[0,1,2].map(mkCone),DV=new T.Vector3();
  const setCone=(m,from,to,rb,a,c)=>{if(a<.01){m.visible=false;return;}const d=V.sub(to,from),l=V.len(d);m.visible=true;m.position.set(...V.lerp(from,to,.5));DV.set(d[0]/l,d[1]/l,d[2]/l);m.quaternion.setFromUnitVectors(YA,DV);
    m.scale.set(rb,l,rb);m.material.uniforms.uA.value=a;m.material.uniforms.uC.value.set(c[0]/255,c[1]/255,c[2]/255);};
  const shellGeo=new T.SphereGeometry(1,64,40),shells=[0,1,2].map(()=>{const m=new T.ShaderMaterial({uniforms:{uU:{value:new T.Vector3()},uC:{value:new T.Vector3()},uA:{value:0},uS:{value:.17}},
    transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,
    vertexShader:'varying vec3 vW;varying vec3 vN;void main(){vec4 w=modelMatrix*vec4(position,1.);vW=w.xyz;vN=normalize(mat3(modelMatrix)*normal);gl_Position=projectionMatrix*viewMatrix*w;}',
    fragmentShader:'uniform vec3 uU,uC;uniform float uA,uS;varying vec3 vW;varying vec3 vN;void main(){float d=distance(vW,uU);vec3 v=normalize(cameraPosition-vW);float rim=pow(1.-abs(dot(normalize(vN),v)),2.2);gl_FragColor=vec4(uC*uA*(exp(-d*d/(uS*uS))*.13+rim*.05+.004),1.);}'});
    const s=new T.Mesh(shellGeo,m);s.renderOrder=3;s.visible=false;scene.add(s);return s;});
  const D=G3.dyn(scene,6000),Rb=G3.rib(scene,9000);PM.push(D.mat);
  // picking: a ray from the camera through a point of the canvas, against the Earth's sphere
  const RCa=new T.Raycaster(),ND=new T.Vector2(),SPH=new T.Sphere(new T.Vector3(),1),HV=new T.Vector3(),IM=new T.Matrix4(),PV=new T.Vector3();

  // J: the dive in progress ({mode:'in'|'out', u: seconds, P: the earth-fixed point, rg: the three rangers, top of the screen
  // first, which also send the three signals}), or null
  let S={},cyc=null,nStory=0,syms=[],gC=null,rangers=[],serv=0,gsat=0,path=[],glowC=0,palSeen=null,disposed=false,SPL=[],UL=[],LK=[],J=null,tNow=0,tOff=0,hov={x:0,y:0,on:false};
  // the satellites' clock is the globe's minus tOff: it stands still during a dive (as the Earth's spin does), so the three
  // beams the camera follows keep their directions
  // packets that wander across the mesh between and during stories
  const PK=[...Array(7)].map(()=>({a:-1,b:-1,f:0,sp:0}));
  function newCycle(t){const ph=phiOf(eS);if(ph>PH_IN&&ph<PH_OUT){cyc={t0:t,home:true,len:CYC};buildStory(t);}else cyc={t0:t,home:false,len:1};}
  // plan one story from the geometry at its start (the Earth turns at the slow speed WF while a story runs)
  function buildStory(tg){const t0=tg-tOff,c=nStory++,R=mulberry(100+c),e0=eS;
    const at=(v,tau)=>earthL(v,e0+WF*tau),best=(tau,pL)=>{const o=[];for(let i=0;i<NSAT;i++)o.push({i,d:V.dot(V.norm(satL(i/NPS|0,i%NPS,t0+tau)),pL)});return o.sort((a,b)=>b.d-a.d);};
    rangers=best(T_LOC+.8,at(IST,T_LOC+.8)).slice(0,3).map(o=>o.i);const sy=i=>{const p=OW(satL(i/NPS|0,i%NPS,t0+T_LOC+.8));PV.set(p[0],p[1],p[2]).project(cam);return PV.y;};
    rangers.sort((a,b)=>sy(b)-sy(a));serv=best(T_BEAM+4,at(IST,T_BEAM+4))[0].i;
    // the gateway: a ground station on our side, preferring one whose data needs two to four hops; cities as a last resort
    let bs=-1e9;for(const [list,pen] of [[GWS,0],[CITIES,1]]){if(bs>-1e8)break;for(const gv of list){const a=ang(gv,IST);if(a<.45||a>1.1)continue;const gL=at(gv,T_UP),vis=V.dot(OW(gL),CD);if(vis<.3)continue;
      const gs=best(T_UP+.6,gL)[0].i,pth=route(gs,serv,t0+T_HOP),h=pth.length-1,U=satsAt(t0+T_HOP).map(V.norm);let len=0;for(let m=1;m<pth.length;m++)len+=ang(U[pth[m-1]],U[pth[m]]);
      const dt=len/Math.max(.1,ang(U[gs],U[serv])),sv=V.dot(OW(U[gs]),CD),sc=vis+Math.min(0,sv-.5)*3+(h>=2&&h<=4?.5:h===1?.3:0)-4*Math.max(0,dt-1.04)+.25*R()-pen;if(sc>bs){bs=sc;gC=gv;gsat=gs;path=pth;S.detour=dt;}}}
    if(bs<-1e8){gC=GWS[0];gsat=best(T_UP+.6,at(gC,T_UP))[0].i;path=route(gsat,serv,t0+T_HOP);}
    S.hop=Math.min(HOP,1.5/Math.max(1,path.length-1));const tDn=T_HOP+(path.length-1)*S.hop+.15;S.tDn=tDn;
    syms=[...Array(NS)].map((_,i)=>{const te=tDn+2.0*i/NS;return {te,ta:te+TR};});}
  function recolor(){palSeen=PAL;const {fg,acc}=PAL,sky=mix(fg,[120,165,255],.6),u=(v,c,s=1)=>v.set(c[0]/255*s,c[1]/255*s,c[2]/255*s);
    earth.material=DAY()?earthD:earthM;atm.visible=!DAY();u(earthM.uniforms.uSea.value,[7,11,26]);u(earthM.uniforms.uGround.value,[24,36,68]);u(earthM.uniforms.uSky.value,sky);u(atmM.uniforms.uC.value,sky);u(earthM.uniforms.uCoast.value,mix(fg,[150,190,255],.4),.42);u(earthM.uniforms.uTr.value,acc);u(earthM.uniforms.uTr2.value,PAL.acc2||acc);
    bodyM.color.setRGB(fg[0]/255*.88,fg[1]/255*.88,fg[2]/255*.88);const pc=mix(fg,[110,150,255],.5);panM.color.setRGB(pc[0]/255*.72,pc[1]/255*.72,pc[2]/255*.72);
    G3.recolor(stars,sMix.map(m=>mix(fg,[150,180,255],m)));
    if(lights)G3.recolor(lights,[...Array(lights.geometry.attributes.col.count)].map(()=>mix(acc,WHITE,.35)));}
  // a fixed camera (only the globe turns), except during a dive
  function camIdle(){const TG=S.TG,pit=.16;cam.position.set(TG[0],TG[1]+S.d*Math.sin(pit),TG[2]+S.d*Math.cos(pit));cam.lookAt(TG[0],TG[1],TG[2]);cam.updateMatrixWorld();}
  function resizeMats(){for(const m of PM){m.uniforms.uD.value=S.d;m.uniforms.uPR.value=G3.pr*S.ps;}stars.material.uniforms.uPR.value=G3.pr*(S.narrow?.75:1);Rb.size(S.w,S.h,G3.pr);}
  function resize(w,h,L){G3.size(w,h);bgM.uniforms.uRes.value.set(w*G3.pr,h*G3.pr);const narrow=L.narrow;
    const f=G3.frame(cam,w,h,L,narrow?[2.75,2.24]:[2.7,3.38]);
    S={...S,w,h,L,narrow,TG:narrow?[0,.36,0]:[0,.2,0],d:f.d,k:f.k,ps:Math.max(.62,Math.min(1.15,f.k/215))};
    camIdle();CD=V.norm(cam.position.toArray());S.r0=cam.position.length();
    resizeMats();S.ss=(narrow?15:19)/f.k/.13;for(const gr of satG)gr.scale.setScalar(S.ss);
    // first sizing: turn the Earth so Istanbul is just coming round towards the middle
    if(eS===null){eS=0;applyView();let e1=0,b=-9;for(let e=0;e<TAU;e+=.01){const d=V.dot(OW(earthL(IST,e)),CD);if(d>b){b=d;e1=e;}}
      eS=e1;SG=1;if(phiOf(e1+.02)<phiOf(e1))SG=-1;let eb=e1,bd=9;for(let e=e1-2;e<e1+2;e+=.002){const d=Math.abs(phiOf(e)-PHI0);if(d<bd){bd=d;eb=e;}}eS=eb;applyView();}}
  function moveSats(t){SPL=satsAt(t-tOff);UL=SPL.map(V.norm);LK=links(UL);}
  function pkStep(dt){const adj=UL.map(()=>[]);for(const l of LK)if(l.s>.5){adj[l.a].push(l.b);adj[l.b].push(l.a);}
    const next=(i,from)=>{const o=adj[i].filter(j=>j!==from);if(!o.length)return adj[i][0]??((i+1)%NSAT);const w=o.map(j=>Math.pow(Math.max(0,V.dot(OW(UL[j]),CD))+.15,2));let r=RT()*w.reduce((a,b)=>a+b,0);for(let m=0;m<o.length;m++){r-=w[m];if(r<=0)return o[m];}return o[o.length-1];};
    for(const k of PK){if(k.a<0){k.a=(RT()*NSAT)|0;k.b=next(k.a,-1);k.f=RT();k.sp=.45+.25*RT();}
      k.f+=dt*k.sp/Math.max(.2,ang(UL[k.a],UL[k.b]));if(k.f>=1){const n=next(k.b,k.a);k.a=k.b;k.b=n;k.f=0;}}}
  function step(dt,t){if(eS===null)return;tNow=t;if(J)tOff+=dt;
    if(dragging)vyV*=Math.exp(-dt*10);else{vy+=vyV*dt;vyV*=Math.exp(-dt*3.5);}hold=Math.max(0,hold-dt);
    // a dive: the Earth stands still while the point turns to face you; going back up, it turns back and starts spinning again
    if(J){J.u+=dt;const u=J.u;
      if(J.mode==='in'){qX.slerpQuaternions(QI,qA,ez(u/A1));wS=0;}
      else{const k=(u-OU0)/(OU1-OU0);qX.slerpQuaternions(QI,qA,1-ez(k));wS=WF*sm(k);
        if(u>=OU1){J=null;qX.identity();cyc=null;camIdle();resizeMats();for(const gr of satG){gr.scale.setScalar(S.ss);gr.visible=true;}}}}
    applyView();
    if(!J){if(!cyc||t-cyc.t0>=cyc.len)newCycle(t);
      const ph=phiOf(eS),wt=cyc.home||dragging||hold>0?WF:WF+(WB-WF)*sm((Math.abs(ph)-.7)/.8);wS+=(wt-wS)*Math.min(1,dt*1.5);}
    eS+=wS*dt;
    moveSats(t);pkStep(dt);
    glowC+=((cyc&&cyc.home?win(t-cyc.t0,S.tDn+.4,T_FADE,.6,.8):0)-glowC)*Math.min(1,dt*2.5);}
  const ring=(c,n,r,col,a,seg=32,rx=1,ry=1,w=1.3)=>{const [t1,t2]=tang(n),P=[];for(let j=0;j<seg;j++){const an=j/seg*TAU;P.push(V.add(c,V.add(V.mul(t1,Math.cos(an)*r*rx),V.mul(t2,Math.sin(an)*r*ry))));}Rb.loop(P,col,a,w);};
  const onArc=(A,B,f)=>V.mul(V.norm(V.lerp(A,B,f)),V.len(A)*(1-f)+V.len(B)*f),
    arc=(A,B,col,a,w)=>{const n=Math.max(2,Math.ceil(ang(V.norm(A),V.norm(B))/.035));Rb.curve(f=>onArc(A,B,f),n,col,a,w);};
  // a point of the canvas (CSS pixels) → the point it shows on the Earth's surface (world coordinates), or null off the globe
  function pickW(x,y){if(!S.w)return null;ND.set(x/S.w*2-1,1-y/S.h*2);RCa.setFromCamera(ND,cam);return RCa.ray.intersectSphere(SPH,HV)?[HV.x,HV.y,HV.z]:null;}
  // … as an earth-fixed direction, which stays on the same spot of the ground while the Earth turns
  function pick(x,y){const p=pickW(x,y);if(!p)return null;IM.copy(outer.matrixWorld).invert();tv.set(p[0],p[1],p[2]).applyMatrix4(IM);return V.norm(earthL([tv.x,tv.y,tv.z],-eS));}
  // an earth-fixed point → where it is on the canvas (CSS pixels)
  function scr(v){const p=OW(earthL(v,eS));PV.set(p[0],p[1],p[2]).project(cam);return [(PV.x+1)/2*S.w,(1-PV.y)/2*S.h];}
  // how far the camera has dived: 0 at its usual place, 1 just above the ground
  const zoomK=()=>!J?0:J.mode==='in'?sm((J.u-Z0)/(Z1-Z0)):1-sm((J.u-OZ0)/(OZ1-OZ0));
  // the reticle under the mouse: a thin ring with four ticks (the lock after a click is four corner brackets instead)
  function reticle(c,n,r,col,a){const [t1,t2]=tang(n);ring(c,n,r,col,a,40,1,1,1.2);
    for(let j=0;j<4;j++){const an=j*TAU/4+TAU/8,d=V.add(V.mul(t1,Math.cos(an)),V.mul(t2,Math.sin(an)));Rb.s(V.madd(c,d,r*1.3),V.madd(c,d,r*1.75),col,a,1.3);}D.p(c,col,a*.8,3);}
  function render(t){if(eS===null)return;if(palSeen!==PAL)recolor();stars.visible=!DAY();if(lights)lights.visible=!DAY();applyView();if(!SPL.length)moveSats(t);
    // dv: diving in (the locating and the beam play again, for the clicked point, faster than in the story)
    const dv=!!J&&J.mode==='in',home=!J&&cyc&&cyc.home,tau=home?t-cyc.t0:dv?T_LOC+(J.u-.15)*1.8:-99,{fg,acc,acc2}=PAL,narrow=S.narrow;
    const zk=zoomK(),sk=1-sm(zk/.45),P0=J?OW(earthL(J.P,eS)):null,rr0=13/S.k;
    // the dive: the camera moves straight in toward the point and turns to look down at it; lights near the point keep
    // about their size instead of swelling as the camera gets close
    if(J){const r=Math.exp(Math.log(S.r0)*(1-zk)+Math.log(RZ)*zk),lt=V.lerp(S.TG,P0,sm(zk*2.8));cam.position.set(CD[0]*r,CD[1]*r,CD[2]*r);cam.lookAt(lt[0],lt[1],lt[2]);cam.updateMatrixWorld();
      const dep=V.len(V.sub(cam.position.toArray(),P0)),ud=S.d*Math.pow(Math.min(1,dep/(S.r0-1)),.85);for(const m of PM)m.uniforms.uD.value=ud;}
    for(const m of PM)m.uniforms.uT.value=t;earthM.uniforms.uT.value=t;stars.material.uniforms.uT.value=t;
    const rc=mix(fg,[150,180,255],.45),lk=mix(fg,[140,180,255],.5);
    const satP=SPL.map(OW);
    // satellites shrink away as the camera dives past their height
    satG.forEach((gr,i)=>{const p=satP[i];gr.position.set(p[0],p[1],p[2]);gr.lookAt(p[0]+SUN[0],p[1]+SUN[1],p[2]+SUN[2]);if(J){gr.visible=sk>.01;gr.scale.setScalar(S.ss*Math.max(sk,.01));}});
    const U=OW(earthL(IST,eS)),Ub=V.mul(U,1.012);
    D.clear();Rb.clear();
    // the inter-satellite links of the moment: smooth arcs above the ground, hidden behind the earth
    if(sk>.01)for(const l of LK)arc(satP[l.a],satP[l.b],lk,.22*l.s*sk,1);
    // packets wandering across the mesh
    for(const k of PK){if(k.a<0)continue;const A=satP[k.a],B=satP[k.b],pa=(home?.45:.75)*sk,f0=Math.max(0,k.f-.3);if(pa<.01)continue;Rb.curve(u=>onArc(A,B,f0+(k.f-f0)*u),6,mix(acc2,WHITE,.2),pa*.8,1.6,u=>u);
      D.p(onArc(A,B,k.f),mix(acc2,WHITE,.35),pa,5);}
    // satellites: a steady light each; roles glow (ranging, serving, gateway)
    const RG=home?rangers:dv?J.rg:[],SV=home?serv:-1,GS=home?gsat:-1,A=dv?sk:1,CC=CL();
    const rgA=win(tau,T_LOC,T_LOC+1.7,.15,.4),bmA=win(tau,T_BEAM,T_FADE-1.2,.5,.8)*A,upA=win(tau,T_UP,T_HOP+.4,.3,.4);
    satP.forEach((p,i)=>{let on=0;const ri=RG.indexOf(i);if(ri>=0)on=dv?Math.max(rgA,bmA*.8):rgA;if(i===SV)on=Math.max(on,bmA*.8);if(i===GS)on=Math.max(on,upA);
      if(on>.01)D.p(p,ri>=0&&!(i===SV&&rgA<bmA*.8)?CC[ri]:i===SV||i===GS?acc:rc,.4*on*sk,-34);
      D.p(p,mix(acc2,WHITE,.25),.5*sk,2.6);});
    // Istanbul: a steady soft glow, always
    D.p(Ub,acc2,.16,-(narrow?20:26));D.p(Ub,mix(acc2,WHITE,.5),.75,3.4);
    shells.forEach(m=>m.visible=false);beamDn.visible=beamUp.visible=false;beamR.forEach(m=>m.visible=false);
    if(home||dv){
      // the place being served: Istanbul in the story, the clicked point in a dive
      const X=dv?P0:U,Xb=dv?V.mul(P0,1.012):Ub,nX=V.norm(X);
      // 1 · the satellites locate it
      const locA=win(tau,T_LOC,T_FADE,.3,.6)*A,lockK=sm((tau-T_LOC-1.45)/.4),fa=1-sm((tau-T_LOC-2.0)/.8);
      shells.forEach((m,j)=>{if(locA<.01||fa<.01||RG[j]===undefined)return;const P=satP[RG[j]],Rr=V.len(V.sub(X,P)),g=sm((tau-T_LOC-.15-j*.12)/1.2),rr=Rr*g;if(g<=0)return;
        const cj=CC[j];m.visible=true;m.position.set(P[0],P[1],P[2]);m.scale.setScalar(Math.max(rr,.001));const u=m.material.uniforms;u.uU.value.set(X[0],X[1],X[2]);u.uA.value=locA*fa*(.35+.65*g);u.uC.value.set(cj[0]/255,cj[1]/255,cj[2]/255);
        const Pl=V.len(P),h=(Pl*Pl+1-rr*rr)/(2*Pl);if(h<1&&h>-1){const n=V.mul(P,1/Pl),[t1,t2]=tang(n),rho=Math.sqrt(1-h*h),C=[];
          for(let q=0;q<96;q++){const an=q/96*TAU;C.push(V.mul(V.norm(V.add(V.mul(n,h),V.add(V.mul(t1,Math.cos(an)*rho),V.mul(t2,Math.sin(an)*rho)))),1.004));}Rb.loop(C,cj,(.25+.45*g)*locA*fa,1.4);}
        if(g<.995){const fr=V.madd(P,V.norm(V.sub(X,P)),rr);D.p(fr,mix(cj,WHITE,.35),.95*locA,9);Rb.s(P,fr,cj,.05*locA*fa,1.2,cj,.3*locA*fa);}});
      {const un=(1-lockK)*.13;if(locA>.01){if(un>.004)ring(Xb,nX,un,acc2,.4*locA,48,1.4,.7);
        const [t1,t2]=tang(nX),bs=.036*(1+1.4*(1-lockK)),ln=bs*.5,ba=(.25+.65*lockK)*locA*sm((tau-T_LOC-.9)/.4);
        for(const [sx,sy] of [[-1,-1],[1,-1],[1,1],[-1,1]]){const cn=V.add(Xb,V.add(V.mul(t1,sx*bs),V.mul(t2,sy*bs)));Rb.s(V.madd(cn,t1,-sx*ln),cn,acc2,ba,1.5);Rb.s(cn,V.madd(cn,t2,-sy*ln),acc2,ba,1.5);}
        const tl=tau-T_LOC-1.85;if(tl>0&&tl<.8)ring(Xb,nX,bs+tl*.12,acc2,.45*(1-tl/.8)*locA,40);D.p(Xb,acc2,(.4+.6*lockK)*locA,9);}}
      // 2 · in the story the serving satellite steers its spot beam onto it (it starts wide and narrows); in a dive each of the
      // three that located it steers a beam there, in its own colour
      const bw=.045+.13*(1-sm((tau-T_BEAM)/.9));
      if(home){setCone(beamDn,Xb,satP[SV],bw,bmA,acc);if(bmA>.01)ring(Xb,nX,bw,acc,.35*bmA,48);}
      else{beamR.forEach((m,j)=>setCone(m,Xb,satP[RG[j]],bw*.8,bmA*.85,CC[j]));if(bmA>.01)ring(Xb,nX,bw,mix(acc,acc2,.5),.3*bmA,48);}
      if(home){
        // 3 · the gateway sends the data up; it hops along the route to the serving satellite, then comes down the beam
        const G=OW(earthL(gC,eS)),Gt=V.mul(G,1.06),gA=win(tau,T_UP-.4,T_FADE,.4,.8);
        if(gA>.01){Rb.s(G,Gt,fg,.6*gA,1.3);D.p(Gt,mix(acc,WHITE,.4),.95*gA,7);ring(V.mul(G,1.002),G,.026,fg,.45*gA,28);D.p(G,acc,(.08+.25*upA)*gA,-40);}
        setCone(beamUp,Gt,satP[gsat],.05,upA,acc);
        for(let j=0;j<10;j++){const f=(tau-T_UP-.25-j*.09)/.6;if(f>0&&f<1)D.p(V.lerp(Gt,satP[gsat],f),mix(acc,WHITE,.3),.9,7);}
        for(let h=0;h<path.length-1;h++){const A=satP[path[h]],B=satP[path[h+1]],t1=T_HOP+h*S.hop,ha=win(tau,t1-.1,S.tDn+1.4,.15,.6);if(ha<.01)continue;
          arc(A,B,mix(acc2,WHITE,.2),.85*ha,2.6);arc(A,B,acc2,.12*ha,7);for(let j=0;j<5;j++){const f=(tau-t1-j*.05)/S.hop;if(f>0&&f<1)D.p(onArc(A,B,f),mix(acc2,WHITE,.4),.95*(1-j*.15),10-j);}
          const fl=tau-t1-S.hop;if(fl>0&&fl<.6)D.p(B,acc2,.5*(1-fl/.6),-30);}
        for(const s of syms){if(tau<s.te||tau>=s.ta)continue;D.p(V.lerp(satP[serv],Ub,(tau-s.te)/TR),mix(acc,WHITE,.3),.9,7);}
        let ld=0;for(const s of syms){const d=tau-s.ta;if(d>=0&&d<.35)ld=Math.max(ld,1-d/.35);}if(ld>0)ring(Ub,V.norm(U),.03+.07*(1-ld),acc,.55*ld,36);
        // Istanbul lights up while its data arrives
        D.p(Ub,acc,.03+.4*glowC,-(narrow?70:96));
      }else{
        // 3 · each sends its signal down its beam to the clicked point
        for(let b=0;b<3;b++)for(let j=0;j<24;j++){const f=(J.u-1.35-b*.05-j*.085)/TR;if(f>0&&f<1)D.p(V.lerp(satP[RG[b]],Xb,f),mix(CC[b],WHITE,.3),.9*sk,7);}
      }
    }
    if(J){
      // the clicked point: the reticle rides along while the point turns to face you, a pulse when clicked, and a glow
      // that grows while the camera dives; rings run outward from it just before the ground opens
      const Xb=V.mul(P0,1.004),nX=V.norm(P0),u=J.u,cm=mix(fg,acc,.25);
      if(J.mode==='in'){const ra=1-sm((u-.9)/.4);if(ra>.01)reticle(Xb,nX,rr0,cm,.75*ra);const p=u/.55;if(p<1)ring(Xb,nX,rr0*(1+2*sm(p)),mix(fg,acc,.4),.6*(1-p),48);}
      const sg=J.mode==='in'?sm((u-1.3)/.8):1-sm((u-OZ0)/1.2);
      if(sg>.01){D.p(Xb,acc,.1+.3*sg,-(narrow?60:80));D.p(Xb,mix(acc,WHITE,.5),.9*sg,5);}
      if(J.mode==='in'){const dep=V.len(V.sub(cam.position.toArray(),P0));
        for(let i=0;i<3;i++){const p=(u-2.2-i*.3);if(p>0&&p<1)ring(Xb,nX,dep*.27*(.12+p),mix(acc,acc2,i/2),.5*(1-p)*sm(p/.15),72,1,1,1.6);}}
      // the three beams' bright cores: they stay while the camera dives (the satellites shrink away, the beams do not), and
      // near the ground each starts to wobble with the wave it carries (wz), more and more, until the three meet at the point.
      // The wobble comes from the journey (J.wave(k, d): pixels off the line at d pixels from the point), read from the
      // helices' three waves at the scale their camera has as the ground opens, so the waves look alike in both scenes
      const ia=J.mode==='in',al=ia?sm((u-1.25)/.5):1-sm((u-2.2)/.9),wz=ia?sm((u-2.05)/.6):1-sm((u-1.5)/.6),CC=CL();J.bs=[];
      if(al>.01){const Xg=V.mul(P0,1.012),e=cam.matrixWorld.elements,R=[e[0],e[1],e[2]],U=[e[4],e[5],e[6]],F=[-e[8],-e[9],-e[10]],C=[e[12],e[13],e[14]],z0=V.dot(V.sub(Xg,C),F),f=S.h/2/Math.tan(cam.fov*Math.PI/360);
        J.rg.forEach((si,k)=>{const b=V.sub(satP[si],Xg),bF=V.dot(b,F),bR=V.dot(b,R),bU=V.dot(b,U),bp=Math.hypot(bR,bU);if(bp<1e-6||z0<1e-4)return;
          const an=Math.atan2(bU,bR)-Math.PI/2,Nw=V.add(V.mul(R,Math.cos(an)),V.mul(U,Math.sin(an))),c=CC[k],a=.9*al;let pv=null,sg=0;J.bs.push(+(an*180/Math.PI+90).toFixed(1));
          for(let i=0;i<700;i++){const lam=Math.min(1,sg*z0/Math.max(1e-6,f*bp-sg*bF)),X=V.madd(Xg,b,lam),dep=z0+lam*bF,w=J.wave&&wz>.001?wz*J.wave(k,sg):0,v=V.madd(X,Nw,w*dep/f);
            if(pv){Rb.s(pv,v,c,a,2);Rb.s(pv,v,c,a*.1,8);}pv=v;if(lam>=1||dep<.02)break;sg+=sg<900?2.5:12;}});}
    }else if(hov.on&&!still){const h=pickW(hov.x,hov.y);if(h){const n=V.norm(h);reticle(V.mul(n,1.004),n,rr0*(1+.06*Math.sin(t*3)),mix(fg,acc,.25),.7);}}
    D.commit();Rb.commit();G3.draw(scene,cam,{spin,land:earthM.uniforms.uLand.value,clouds:1-sm(zk*1.6),t});}
  // land data already here (the scene is being built again): build it now; otherwise when it arrives, and draw a still frame again
  if(G3.land)buildLand(G3.land);else G3.loadLand().then(L=>{if(L&&!disposed){buildLand(L);dispatchEvent(new Event('sim-redraw'));}});
  return {still:7.4,resize,step,render,
    // drag to turn the globe: sideways turns it round, up and down tilts it a little; it keeps a little spin when let go
    drag(ph,dx,dy){const k=.0062;if(ph==='start'){dragging=true;vyV=0;lastMove=performance.now();}
      else if(ph==='move'){const now=performance.now(),dt=Math.max(.008,(now-lastMove)/1000);lastMove=now;vy+=dx*k;vp=Math.max(-.55,Math.min(.5,vp+dy*k*.7));vyV=Math.max(-1.4,Math.min(1.4,vyV*.5+dx*k/dt*.5));}
      else{dragging=false;hold=HOLD;}},
    hover(x,y,on){hov.x=x;hov.y=y;hov.on=on;},
    // is (x, y) over the Earth (where a click dives)?
    over:(x,y)=>!J&&!!pickW(x,y),
    pick,
    // start a dive to the earth-fixed point P: stop at once, pick the three rangers for it (they stand still during the
    // dive), ordered top of the screen first as they will be seen once the point faces you (so their
    // colours run amber, rose, ice from the top, as the helices' waves do), and the turn (qA) that brings it round to face the
    // camera. o.wave: the beams' wobble
    dive(P,o={}){if(J||eS===null||!P)return false;dragging=false;vyV=0;hold=0;wS=0;cyc=null;qX.identity();applyView();
      const pL=earthL(P,eS),Pw=V.norm(OW(pL));qA.setFromUnitVectors(new T.Vector3(...Pw),new T.Vector3(...CD));
      // of the satellites well above the horizon, the three whose beams will be best spread round the point on screen (good
      // ranging geometry too), not too close to straight overhead (that beam would be a stub), a little in favour of high ones
      // and of beams that come in from the left, as the helices' waves do
      const tS=tNow-tOff,cs=[...Array(NSAT).keys()].map(i=>({i,d:V.dot(V.norm(satL(i/NPS|0,i%NPS,tS)),pL)})).sort((a,b)=>b.d-a.d).slice(0,7);
      qX.copy(qA);applyView();const z=CD,x=V.norm(V.cross([0,1,0],z)),y=V.cross(z,x);
      for(const c of cs){const b=V.sub(OW(satL(c.i/NPS|0,c.i%NPS,tS)),CD),bx=V.dot(b,x),by=V.dot(b,y);c.a=Math.atan2(by,bx);c.p=Math.hypot(bx,by);c.y=by;}
      let rg=cs.slice(0,3),bs=-1e9;const okc=cs.filter((c,j)=>j<3||c.d>.84);
      for(let i=0;i<okc.length;i++)for(let j=i+1;j<okc.length;j++)for(let k=j+1;k<okc.length;k++){const t3=[okc[i],okc[j],okc[k]];
        let sep=9;for(let m=0;m<3;m++)for(let n=m+1;n<3;n++)sep=Math.min(sep,Math.abs(wrapA(t3[m].a-t3[n].a)));
        let sc=2*Math.min(sep,1.3)/1.3;for(const c of t3)sc+=-.12*Math.cos(c.a)-4*(1-c.d)-6*Math.max(0,.14-c.p);if(sc>bs){bs=sc;rg=t3;}}
      rg=[...rg].sort((a,b)=>b.y-a.y).map(c=>c.i);qX.identity();applyView();
      J={mode:'in',u:0,P,rg,wave:o.wave||null};return true;},
    undive(){if(J&&J.mode==='in'){J.mode='out';J.u=0;}},
    diveState:()=>J&&{mode:J.mode,u:J.u},
    // where the dived-to point is on the canvas now (CSS pixels)
    target:()=>J?scr(J.P):null,
    dbg:()=>({phi:phiOf(eS),eS,wS,cyc,path,gC,serv,gsat,detour:S.detour,nl:LK.length,nx:LK.filter(l=>l.s<1).length,ist:scr(IST),J:J&&{mode:J.mode,u:J.u,rg:J.rg,bs:J.bs,c:scr(J.P)},zk:zoomK(),terrain:G3.day?G3.day.shown():0}),
    dispose(){disposed=true;const m=earthM.uniforms.uLand.value;if(m)m.dispose();earthM.dispose();earthD.dispose();G3.dispose(scene);}};
}

/* ===================== The I/Q helices: lit tubes with Q shadows on a wall; the journey arrives where the waves meet ===================== */
// left   · three users each send a clean wave (own colour, own frequency); the three run together into one, and channel noise
//          drifts in and joins it: what the antenna gets is one noisy mixture, drawn plainly as a waveform on a glass screen.
//          In the globe journey the three waves are the three satellites' signals: the camera arrives close in front of the
//          point where they meet (intro), then swings out to the usual view.
// middle · the network drawn as a network: columns of nodes joined by weighted links. The input column reads the newest
//          samples of the waveform (a tapped delay line); every node's brightness is its activation from a real forward pass
//          through fixed random weights, the links light up with what flows through them, and pulses run left to right.
// right  · the complex plane: each output node starts its user's clean signal as an I/Q helix (a phasor turning as it moves
//          along time), drawn as a lit tube that is brighter where it turns toward you and dimmer behind, and ending in a glass
//          complex plane (a clock face: I to the right, Q up) where that phasor turns on its circle while two sliders ride the
//          axes. Behind the helices a glass wall catches each one's Q shadow.
// Everything is drawn with smooth lines; nothing blinks.
// A glass pane: rounded rectangle (a circle when r is half the size), a faint fill that dims what is behind it, a glowing edge, an optional grid
G3.pane=function(w,h,o={}){const T=THREE,E=1.08,m=new T.ShaderMaterial({uniforms:{uS:{value:new T.Vector2(w,h)},uC:{value:new T.Vector3(1,1,1)},uF:{value:new T.Vector3(.04,.06,.13)},
    uA:{value:1},uFA:{value:o.fa??.5},uR:{value:o.r??.07},uG:{value:o.grid||0},uE:{value:o.edge??1}},transparent:true,depthWrite:false,side:T.DoubleSide,
    blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneMinusSrcAlphaFactor,
    vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader:`uniform vec2 uS;uniform vec3 uC,uF;uniform float uA,uFA,uR,uG,uE;varying vec2 vUv;
      void main(){vec2 p=(vUv-.5)*uS*${E.toFixed(2)},q=abs(p)-uS*.5+uR;float sd=length(max(q,0.))+min(max(q.x,q.y),0.)-uR,px=fwidth(sd);
        float mg=min(uS.x,uS.y)*${((E-1)/2).toFixed(3)},inside=1.-smoothstep(-px,px,sd),edge=(exp(-abs(sd)/max(px,1e-5)*.9)*.75+exp(-abs(sd)*16.)*.1*(1.-smoothstep(0.,mg,sd)))*uE,g=0.;
        if(uG>0.){vec2 gg=abs(fract(p/uG+.5)-.5)*uG;float gp=fwidth(p.x)*1.2;g=(1.-smoothstep(0.,gp,min(gg.x,gg.y)))*.07*inside;}
        float a=inside*uFA*uA;gl_FragColor=vec4((uF*a+uC*(edge+g)*uA),a);}`});
  const me=new T.Mesh(new T.PlaneGeometry(w*E,h*E),m);me.frustumCulled=false;return me;};
G3.paneColor=(me,edge,fill)=>{const u=me.material.uniforms;u.uC.value.set(edge[0]/255,edge[1]/255,edge[2]/255);if(fill)u.uF.value.set(fill[0]/255,fill[1]/255,fill[2]/255);};
// a soft smooth noise: hashed values at whole steps of q, eased between them
G3.hsh=(a,b)=>{let h=Math.imul((a*374761393)^(b*668265263),1274126177);h^=h>>>13;h=Math.imul(h,1103515245);return((h^h>>>16)>>>0)/4294967296*2-1;};
G3.nzq=(i,q)=>{const n0=Math.floor(q),f=sm(q-n0);return G3.hsh(i,n0)*(1-f)+G3.hsh(i,n0+1)*f;};
// lit tubes along curves, rebuilt every frame: K curves of N samples, M sides each. They are solid (the near side of a turn
// hides the far side), lit from the upper left with a soft highlight and a little glow at the rim; each sample has its own
// brightness, so a tube can be dimmer behind and fade in where it starts
G3.tubes=function(scene,K,N,M){const T=THREE,nv=K*N*M,P=new Float32Array(nv*3),Nn=new Float32Array(nv*3),Cc=new Float32Array(nv*4),I=[];
  for(let k=0;k<K;k++)for(let j=0;j<N-1;j++)for(let m=0;m<M;m++){const a=(k*N+j)*M+m,b=(k*N+j)*M+(m+1)%M;I.push(a,a+M,b,b,a+M,b+M);}
  const g=new T.BufferGeometry(),A=(a,n)=>new T.BufferAttribute(a,n).setUsage(T.DynamicDrawUsage),aP=A(P,3),aN=A(Nn,3),aC=A(Cc,4);
  g.setAttribute('position',aP);g.setAttribute('normal',aN);g.setAttribute('col',aC);g.setIndex(I);
  const mat=new T.ShaderMaterial({uniforms:{uL:{value:new T.Vector3(-.45,.75,.5).normalize()}},
    vertexShader:'attribute vec4 col;varying vec3 vN;varying vec3 vW;varying vec4 vC;void main(){vec4 w=modelMatrix*vec4(position,1.);vW=w.xyz;vN=normalize(mat3(modelMatrix)*normal);vC=col;gl_Position=projectionMatrix*viewMatrix*w;}',
    fragmentShader:`uniform vec3 uL;varying vec3 vN;varying vec3 vW;varying vec4 vC;
      void main(){vec3 n=normalize(vN),v=normalize(cameraPosition-vW);float nv=max(dot(n,v),0.),df=max(dot(n,uL),0.),sp=pow(max(dot(reflect(-uL,n),v),0.),26.),rim=pow(1.-nv,2.4);
        vec3 c=(vC.rgb*(.18+.82*df)+vec3(sp*.55)+vC.rgb*rim*.5)*vC.a;gl_FragColor=vec4(c,1.);}`});
  const mesh=new T.Mesh(g,mat);mesh.frustumCulled=false;scene.add(mesh);
  const o={mesh,mat,
    // curve k: points p[j], radii r[j], colour c (0..255), brightness b[j]
    set(k,p,r,c,b){let nx=null;for(let j=0;j<N;j++){const jp=Math.min(N-1,j+1),jm=Math.max(0,j-1),t=V.norm(V.sub(p[jp],p[jm]));
        if(!nx){const a=Math.abs(t[1])<.9?[0,1,0]:[1,0,0];nx=V.norm(V.cross(a,t));}else nx=V.norm(V.madd(nx,t,-V.dot(nx,t)));
        const bx=V.cross(t,nx);for(let m=0;m<M;m++){const an=m/M*TAU,d=V.add(V.mul(nx,Math.cos(an)),V.mul(bx,Math.sin(an))),i=(k*N+j)*M+m;
          P.set(V.madd(p[j],d,r[j]),i*3);Nn.set(d,i*3);Cc[i*4]=c[0]/255;Cc[i*4+1]=c[1]/255;Cc[i*4+2]=c[2]/255;Cc[i*4+3]=b[j];}}},
    commit(){aP.needsUpdate=aN.needsUpdate=aC.needsUpdate=true;}};
  return o;};

function helixSim(){
  const T=THREE,K=3,R0=mulberry(7),gs=gauss(R0);
  // the story runs left to right along x: users' waves → the screen → the network → helices → complex planes
  const XT0=-3.3,XM=-2.62,XC0=-2.5,XC1=-1.55,XN=[-1.22,-.8,-.38,.04],NN=[6,7,7,3],XO=XN[3],XV=2.62,SPD=.34,SPI=.2;
  const OMG=[3.0,-4.2,5.6],PHI=[0,2.1,4.2],LY=[1.1,0,-1.1],TXY=[.72,0,-.72],RC=.31,RS=.52,AIN=[.27,.21,.16],WI=[2.7,4.05,5.94];
  // each complex plane: I points right on screen and Q up; the I axis leans back a little (BQ), so the plane turns to face the
  // viewer instead of showing its edge; the helices are drawn in the same tilted planes, so they end exactly on the clock
  const BQ=.62,ID=[Math.sin(BQ),0,-Math.cos(BQ)],pl=(c,i,q)=>[c[0]+i*ID[0],c[1]+q,c[2]+i*ID[2]];
  // the received signal at x (sent at time tau): the three users' waves added up, plus channel noise (weight nz)
  const tauI=(x,t)=>t-(x-XT0)/SPI;
  const recvB=(x,t,nz)=>{const tau=tauI(x,t);let s=0;for(let k=0;k<K;k++)s+=AIN[k]*Math.cos(WI[k]*tau+PHI[k]);return s+nz*(.08*G3.nzq(1,tau*8)+.045*G3.nzq(2,tau*23));};
  const recvIn=(x,t)=>recvB(x,t,1);
  // user k's wave at x before it reaches the screen: it starts at height TXY[k] and runs into the others at XM (m: how far it
  // has merged), so its wiggle shrinks a little as it goes
  const mg=x=>sm((x-XT0-.2)/(XM-XT0-.2)),wig=(k,x,t)=>.12*Math.cos(WI[k]*tauI(x,t)+PHI[k])*(1-.45*mg(x));
  // the point where the three waves meet: the journey arrives in front of it
  const MP=[XM,0,0];
  // after the network: user k's clean signal as a helix along x, growing out of its output node
  const th=(k,x,t)=>OMG[k]*(t-(x-XO)/SPD)+PHI[k];
  const hel=(k,x,t)=>{const r=RC*sm((x-XO)/.42),a=th(k,x,t);return pl([x,LY[k],0],r*Math.cos(a),r*Math.sin(a));};
  const cols=()=>{const {fg,acc,acc2}=PAL;return [acc,acc2,mix(fg,[110,190,255],.55)];};
  // the network: node positions and fixed random weights
  const NODE=NN.map((n,l)=>[...Array(n)].map((_,i)=>[XN[l],l===3?LY[i]:((n-1)/2-i)*.29,0]));
  const W=[0,1,2].map(l=>[...Array(NN[l+1])].map(()=>[...Array(NN[l])].map(()=>gs()*1.35/Math.sqrt(NN[l])))),act=NN.map(n=>new Array(n).fill(0));
  const PUL=[];for(let l=0;l<3;l++)for(let j=0;j<NN[l+1];j++)for(let i=0;i<NN[l];i++)if(Math.abs(W[l][j][i])>.75||l===2&&Math.abs(W[l][j][i])>.5)PUL.push({l,i,j,ph:R0()*.25});
  const TAP=[...Array(NN[0])].map((_,i)=>XC1-.04-i*.13);
  const NZ=[...Array(34)].map(()=>{const up=R0()<.5;return {a:(up?1:-1)*(Math.PI/2+(R0()-.5)*1.9),r:.35+.45*R0(),ph:R0(),sp:.45+.25*R0()};});

  const scene=new T.Scene(),cam=new T.PerspectiveCamera(30,1,.1,300),bgM=G3.background(scene),D=G3.dyn(scene,2000),Rb=G3.rib(scene,7000),Rh=G3.rib(scene,3200);Rh.mesh.renderOrder=2;
  const TN=240,TM=8,Tb=G3.tubes(scene,K,TN,TM);
  const stP=[],stA=[],stS=[],stT=[];for(let i=0;i<600;i++){stP.push(V.mul(V.norm([gs(),gs(),gs()]),60));stA.push(.15+.35*R0());stS.push(1.2+Math.pow(R0(),3)*2.2);stT.push([.1,R0()]);}
  const stars=G3.cloud(stP,stP.map(()=>[255,255,255]),stA,stS,stT,0);scene.add(stars);
  // glass: the screen showing the received signal, a backing for the network, the wall behind the helices and each user's complex plane
  const scr=G3.pane(XC1-XC0+.18,1.4,{fa:.32,r:.07,grid:.13,edge:.55});scr.position.set((XC0+XC1)/2,0,-.03);scr.renderOrder=1;scene.add(scr);
  const net=G3.pane(XN[3]-XN[0]+.46,2.85,{fa:.2,r:.1,edge:.35});net.position.set((XN[0]+XN[3])/2,0,-.06);net.renderOrder=1;scene.add(net);
  const ZW=-.66,WX0=XO+.34,WX1=XV+.16,wall=G3.pane(WX1-WX0,3.4,{fa:.16,r:.09,grid:.13,edge:.3});wall.position.set((WX0+WX1)/2,0,ZW);wall.renderOrder=1;scene.add(wall);
  const discs=LY.map(y=>{const me=G3.pane(2*RS,2*RS,{fa:.5,r:RS,edge:.8});me.rotation.y=Math.PI/2-BQ;me.position.set(XV,y,0);me.renderOrder=3;scene.add(me);return me;});
  // IA, IB: the journey's arrival. IA: the camera, close in front of the point where the waves meet, moves in toward it
  // (0 → 1); IB: it swings out to the usual view (0 → 1). Both 1 otherwise
  const YI=0,PI0=0,DA=.8,DBD=.5,ez=u=>{u=Math.max(0,Math.min(1,u));return u<.5?4*u*u*u:1-Math.pow(-2*u+2,3)/2;};
  const PV=new T.Vector3();
  let S={},mx=0,my=0,pxS=0,pyS=0,mOn=false,palSeen=null,fl=[0,0,0],IA=1,IB=1;
  function resize(w,h,L){G3.size(w,h);bgM.uniforms.uRes.value.set(w*G3.pr,h*G3.pr);const narrow=L.narrow;
    // on phones the round button has the scene's top right corner: where it would cover the first clock, everything is a little smaller
    for(let s=1;;s+=.03){const f=G3.frame(cam,w,h,L,narrow?[5.1*s,3.9*s]:[4.5,3.25]);
      S={w,h,L,narrow,TG:narrow?[.42,-.02,0]:[.36,-.02,0],yaw:narrow?.7:.68,d:f.d,k:f.k,ps:Math.max(.6,Math.min(1.15,f.k/150)),Zc:[(L.Z.x0+L.Z.x1)/2,(L.Z.y0+L.Z.y1)/2]};
      if(!narrow||s>1.25||gap()>=6)break;}
    D.mat.uniforms.uD.value=S.d;D.mat.uniforms.uPR.value=G3.pr*S.ps;stars.material.uniforms.uPR.value=G3.pr*(narrow?.75:1);Rb.size(w,h,G3.pr);Rh.size(w,h,G3.pr);}
  function look(TG,yaw,pit,dd){cam.position.set(TG[0]+dd*Math.sin(yaw)*Math.cos(pit),TG[1]+dd*Math.sin(pit),TG[2]+dd*Math.cos(yaw)*Math.cos(pit));cam.lookAt(TG[0],TG[1],TG[2]);cam.updateMatrixWorld();}
  // on phones: the pixels between the rim of the first clock, in the usual view, and the round button (44 px wide, 16 px from the edge; see place())
  function gap(){let m=1e9;look(S.TG,S.yaw,.16,S.d);for(let j=0;j<32;j++){const p=pl([XV,LY[0],0],RS*Math.cos(j/32*TAU),RS*Math.sin(j/32*TAU));PV.set(p[0],p[1],p[2]).project(cam);
      m=Math.min(m,Math.hypot((PV.x+1)/2*S.w-(S.w-38),(1-PV.y)/2*S.h-(S.L.Z.y0+24))-22);}return m;}
  // the camera's distance for the arrival (the usual S.d once it is over)
  const ddOf=()=>{if(IB>=1)return S.d;const d1=S.d*Math.exp(Math.log(DA)+(Math.log(DBD)-Math.log(DA))*ez(IA)),e=ez(IB);return Math.exp(Math.log(d1)*(1-e)+Math.log(S.d)*e);};
  function pose(t){let TG=S.TG,yaw=S.yaw+.04*Math.sin(t*.1)+pxS*.22,pit=.16+.02*Math.sin(t*.13)-pyS*.1;const dd=ddOf();
    if(IB<1){const e=ez(IB);TG=V.lerp(MP,TG,e);yaw=YI+(yaw-YI)*e;pit=PI0+(pit-PI0)*e;}
    look(TG,yaw,pit,dd);}
  // the forward pass: inputs are the newest samples on the screen, each layer a tanh of weighted sums
  function forward(t){for(let i=0;i<NN[0];i++)act[0][i]=Math.max(-1,Math.min(1,recvIn(TAP[i],t)/.5));
    for(let l=1;l<4;l++)for(let j=0;j<NN[l];j++){let s=0;for(let i=0;i<NN[l-1];i++)s+=W[l-1][j][i]*act[l-1][i];act[l][j]=Math.tanh(1.3*s);}
    for(let k=0;k<K;k++)act[3][k]=.35+.65*Math.abs(Math.cos(th(k,XO,t)));}
  function step(dt,t){pxS+=((mOn?mx:0)-pxS)*Math.min(1,dt*2);pyS+=((mOn?my:0)-pyS)*Math.min(1,dt*2);for(let k=0;k<K;k++)fl[k]=Math.max(0,fl[k]-dt*1.6);}
  // an arrow in a complex plane (the y-z plane at x): from a to b, with a small head
  const NQ=V.norm(V.cross(ID,[0,1,0]));
  const arrow=(a,b,c,al,w)=>{Rb.s(a,b,c,al,w);const d=V.sub(b,a),l=V.len(d);if(l<.02)return;const u=V.mul(d,1/l),p=V.cross(NQ,u),hl=Math.min(.08,l*.35);
    Rb.s(b,V.add(b,V.add(V.mul(u,-hl),V.mul(p,hl*.55))),c,al,w);Rb.s(b,V.add(b,V.add(V.mul(u,-hl),V.mul(p,-hl*.55))),c,al,w);};
  const circ=(c,r,col,al,w,n=64)=>{const P=[];for(let j=0;j<n;j++){const an=j/n*TAU;P.push(pl(c,r*Math.cos(an),r*Math.sin(an)));}Rb.loop(P,col,al,w);};
  const axes=(c,r,col,al,tc,ta)=>{Rb.s(pl(c,-r,0),pl(c,r,0),col,al,1.1);Rb.s(pl(c,0,-r),pl(c,0,r),col,al,1.1);
    Rb.s(pl(c,-RC,0),pl(c,RC,0),tc,ta,1.8);Rb.s(pl(c,0,-RC),pl(c,0,RC),tc,ta,1.8);
    for(const v of [-RC,RC]){Rb.s(pl(c,v,-.03),pl(c,v,.03),col,al*1.6,1.2);Rb.s(pl(c,-.03,v),pl(c,.03,v),col,al*1.6,1.2);}
    Rb.s(pl(c,r,0),pl(c,r-.05,.025),col,al*1.4,1.1);Rb.s(pl(c,r,0),pl(c,r-.05,-.025),col,al*1.4,1.1);Rb.s(pl(c,0,r),pl(c,.025,r-.05),col,al*1.4,1.1);Rb.s(pl(c,0,r),pl(c,-.025,r-.05),col,al*1.4,1.1);};
  function render(t){const {fg,acc}=PAL,cl=cols(),ec=mix(fg,[150,180,255],.35);
    if(palSeen!==PAL){palSeen=PAL;G3.paneColor(scr,ec,[10,16,36]);G3.paneColor(net,ec,[9,14,32]);G3.paneColor(wall,ec,[9,14,32]);}
    pose(t);
    const e=cam.matrixWorld.elements,CR=[e[0],e[1],e[2]],CU=[e[4],e[5],e[6]],CP=[e[12],e[13],e[14]];
    stars.material.uniforms.uT.value=t;stars.visible=!DAY();D.mat.uniforms.uT.value=t;D.clear();Rb.clear();Rh.clear();forward(t);
    const rcv=mix(fg,[175,200,255],.25),nzc=mix(fg,[150,170,220],.45),NX=XM+.04;
    {
      // ---- the users' clean waves, running together into one
      for(let k=0;k<K;k++){let pv=null,pa=0;for(let x=XT0;x<=XM+.06;x+=.012){const m=mg(x),v=[x,TXY[k]*(1-m)+wig(k,x,t),0],
          a=.9*sm((x-XT0)/.14)*(1-.55*m)*(1-sm((x-XM)/.06));if(pv)Rb.s(pv,v,cl[k],pa,1.9,cl[k],a);pv=v;pa=a;}}
    }
    // channel noise drifting in from above and below, joining the signal where it reaches the screen
    for(const q of NZ){const u=(t*q.sp+q.ph)%1,r=q.r*(1-u),p=[NX+Math.cos(q.a)*r*.6,Math.sin(q.a)*r,0];D.p(p,nzc,.5*Math.sin(Math.PI*u),2.6);}
    D.p([NX-.01,0,0],nzc,.1,-30);
    // ---- the received signal on the screen: one noisy waveform; the taps the network reads are marked on it
    {let pv=null,pa=0;for(let x=XM-.04;x<=XC1+.001;x+=.007){const v=[x,recvIn(x,t),0],a=.95*sm((x-XM+.04)/.12);if(pv)Rb.s(pv,v,rcv,pa,2.3,rcv,a);pv=v;pa=a;}}
    TAP.forEach((x,i)=>{const p=[x,recvIn(x,t),0];D.p(p,mix(rcv,WHITE,.4),.9,5);Rb.s(p,NODE[0][i],mix(fg,acc,.3),.18,1);});
    // ---- the network: links first (brighter where more flows through them), then pulses, then the nodes
    for(let l=0;l<3;l++)for(let j=0;j<NN[l+1];j++)for(let i=0;i<NN[l];i++){const w=W[l][j][i],s=Math.min(1,Math.abs(w)*(.3+.7*Math.abs(act[l][i])));
      const c=l===2?mix(fg,cl[j],.65):w>0?mix(fg,acc,.55):mix(fg,[125,170,255],.5);Rb.s(NODE[l][i],NODE[l+1][j],c,.08+.32*s,.8+1.0*s);}
    for(const P of PUL){const u=(t*.75-P.l*.3+P.ph)%1;if(u>.6)continue;const v=u/.6,A=NODE[P.l][P.i],B=NODE[P.l+1][P.j],c=P.l===2?mix(cl[P.j],WHITE,.35):mix(acc,WHITE,.4);
      D.p(V.lerp(A,B,v),c,.85*Math.sin(Math.PI*v)*(.35+.65*Math.abs(act[P.l][P.i])),5);}
    NODE.forEach((L,l)=>L.forEach((nd,i)=>{const a=Math.abs(act[l][i]),c=l===3?cl[i]:mix(fg,acc,.25+.6*a),r=l===3?.085:.06,P=[];
      for(let j=0;j<28;j++){const an=j/28*TAU;P.push(V.add(nd,V.add(V.mul(CR,Math.cos(an)*r),V.mul(CU,Math.sin(an)*r))));}
      Rb.loop(P,c,.45+.5*a,1.5);D.p(nd,c,.35+.6*a,(l===3?7:5)+4*a);D.p(nd,c,.05+.14*a,-24);}));
    // ---- after the network: each user's clean signal as an I/Q helix (a lit tube), ending in its own complex plane
    const tR=Math.max(.009,Math.min(.022,2.7/S.k)),n=TN-1;
    for(let k=0;k<K;k++){const P=[],Rr=[],B=[];
      for(let j=0;j<=n;j++){const x=XO+j/n*(XV-XO),v=hel(k,x,t),g=sm((x-XO-.04)/.36),ax=[x,LY[k],0],rv=V.sub(v,ax),rl=V.len(rv),
          fc=rl>1e-4?V.dot(V.mul(rv,1/rl),V.norm(V.sub(CP,v))):0,b=(.3+.7*g)*(.4+.6*(fc*.5+.5));
        P.push(v);Rr.push(tR*(.4+.6*g)*(j>n-4?.75:1));B.push(b);
        // a soft glow along it, brighter in front, and a spoke from the time axis now and then
        if(j)Rh.s(P[j-1],v,cl[k],.11*B[j-1],8,cl[k],.11*b);
        if(j%11===5&&g>.5)Rh.s(ax,v,cl[k],.13*g,1);}
      Tb.set(k,P,Rr,cl[k],B);
      Rh.s([XO+.1,LY[k],0],[XV,LY[k],0],cl[k],.16,1);
      // its shadow on the wall behind: Q along time, a plain sine (its zero line faintly marked)
      {const sc=mix(cl[k],fg,.25);let pq=null,pa=0;Rb.s([WX0+.06,LY[k],ZW+.01],[WX1-.06,LY[k],ZW+.01],sc,.07,1);
        for(let j=0;j<=n;j+=2){const x=XO+j/n*(XV-XO),a=th(k,x,t),r=RC*sm((x-XO)/.42),q=[x,LY[k]+r*Math.sin(a),ZW+.01],al=sm((x-WX0-.04)/.3)*(1-sm((x-XV+.12)/.14));
          if(pq)Rb.s(pq,q,sc,pa*.36,1.5,sc,al*.36);pq=q;pa=al;}}
      const c=[XV,LY[k],0],tp=hel(k,XV,t),an=th(k,XV,t);axes(c,RS*.92,fg,.22,mix(fg,cl[k],.5),.32);circ(c,RC,cl[k],.45+.4*fl[k],1.7,64);
      {let pq=null,qa=0;for(let j=0;j<=40;j++){const s=j/40*1.1,a=OMG[k]*(t-s)+PHI[k],q=pl(c,RC*Math.cos(a),RC*Math.sin(a)),al=.5*Math.pow(1-j/40,1.4);if(pq)Rb.s(pq,q,cl[k],qa,1.6,cl[k],al);pq=q;qa=al;}}
      const sI=pl(c,RC*Math.cos(an),0),sQ=pl(c,0,RC*Math.sin(an)),sc=mix(cl[k],WHITE,.3);
      Rb.s(tp,sI,sc,.5,1.2);Rb.s(tp,sQ,sc,.5,1.2);Rb.s(c,sI,sc,.9,3.4);Rb.s(c,sQ,sc,.9,3.4);
      Rb.s(pl(sI,0,-.035),pl(sI,0,.035),sc,.95,2.2);Rb.s(pl(sQ,-.035,0),pl(sQ,.035,0),sc,.95,2.2);
      D.p(sI,mix(sc,WHITE,.3),.95,8);D.p(sQ,mix(sc,WHITE,.3),.95,8);D.p(sI,cl[k],.16,-20);D.p(sQ,cl[k],.16,-20);
      arrow(c,tp,cl[k],.95,2.6);D.p(tp,mix(cl[k],WHITE,.45),.95,8);D.p(tp,cl[k],.16+.25*fl[k],-26);
      discs[k].material.uniforms.uE.value=.8+1.3*fl[k];G3.paneColor(discs[k],mix(ec,cl[k],.4+.45*fl[k]),[12,18,40]);
      // data riding the helix with the signal; the plane's rim lights up as it arrives
      for(let j=0;j<2;j++){const per=(XV-XO-.3)/SPD,u=((t+j*per/2+k*.9)/per)%1,x=XO+.3+u*(XV-XO-.3),p=hel(k,x,t);D.p(p,mix(cl[k],WHITE,.45),.95*sm(u/.06)*sm((1-u)/.03),8);if(u>.985)fl[k]=1;}}
    D.commit();Rb.commit();Rh.commit();Tb.commit();G3.draw(scene,cam);}
  return {resize,step,render,gap,
    // the journey's arrival (see IA, IB above)
    intro(a,b){IA=Math.max(0,Math.min(1,a));IB=Math.max(0,Math.min(1,b));},
    // for the globe's half of the hand-off: pixels per unit where the waves meet, for the camera of the moment, and user k's
    // wiggle (units) d units back up its wave from that point (it goes on, unmerged, past where the wave starts)
    ppu:()=>S.k*S.d/ddOf(),wv:(k,d,t)=>wig(k,XM-d,t),
    hover(x,y,on){if(!S.L)return;const Z=S.L.Z;mx=Math.max(-1,Math.min(1,(x-S.Zc[0])/((Z.x1-Z.x0)/2)));my=Math.max(-1,Math.min(1,(y-S.Zc[1])/((Z.y1-Z.y0)/2)));mOn=on;},
    dispose(){G3.dispose(scene);}};
}

/* ===================== The journey, globe → I/Q: three satellites, three signals, mixed at the receiver ===================== */
// One page, two scenes: the globe (globeSim) and the helices (helixSim). A click on the Earth starts the globe's dive: three
// satellites locate the point by ranging, in amber, rose and ice (the colours of the helices' three signals), then each sends
// its signal down its own beam, and the camera dives to the ground, where the three beams wobble with their waves and meet.
// The globe then dissolves from the clicked point outward behind a glowing amber-to-rose edge, and the helices show through
// the hole, their camera close in front of the point where the same three waves (same colours, same wiggles) run together
// and noise joins them. While the dissolve runs, both cameras keep moving in; then the helices' camera swings out to the usual
// view: the mixture on the screen, the network that separates it, and the three helices in the satellites' colours. Nothing is
// forced to line up exactly; the colours and the waves carry the story across. The round button (top right of the scene) or Esc
// goes back up: the helices' camera swings back in front of the meeting point, the globe comes back from the edges, and the
// camera rises back to its place while the Earth turns back and starts spinning again. On the globe the same button starts a dive.
// Stages: 'globe' → 'in' (the dive) → 'helix' → 'out' (back up) → 'globe'. The globe's clock stops while the helices show.
function journeySim(){
  const T=THREE,r=G3.renderer(),g=globeSim(),hx=helixSim(),still=matchMedia('(prefers-reduced-motion: reduce)').matches;
  // seconds on the dive's clock: the dissolve (D0–D1), while the helices' camera moves in toward the waves' meeting point, then it
  // swings out to the usual view (D1–I1); going back up, it swings back in (to OI1), then the dissolve runs backwards (OD0–OD1)
  // while it moves away from the corner again
  const D0=2.5,D1=3.8,I1=5,OI1=1,OD0=1,OD1=2.1;
  let stage='globe',gT=0,hT=0,W=0,H=0,L=null,pA=null,pB=null,ready=false,over=false,hv=[0,0,false],zf=1;
  // the globe's beams' wobble: pixels off beam k at sg pixels from the point, read from the helices' wave k at the scale the
  // helices' camera has now (the globe's image is drawn zf times larger in the dissolve, so it is scaled back here); it fades
  // out far up the beam, which stays straight there
  const wave=(k,sg)=>{const p=hx.ppu(),d=sg*zf/p;return p*hx.wv(k,d,hT)/zf*Math.exp(-Math.pow(d/1.6,2));};
  // the dissolve: both scenes are drawn on the canvas and copied, one after the other, then mixed on a full-screen quad. The edge follows the distance from
  // the clicked point, made ragged by smooth noise; it glows amber to rose (by day it is painted), and the globe's image keeps zooming in as it goes
  const qm=new T.ShaderMaterial({uniforms:{tA:{value:null},tB:{value:null},uC:{value:new T.Vector2(.5,.5)},uAs:{value:new T.Vector2(1,1)},uF:{value:0},uZ:{value:0},uG:{value:0},uW:{value:.035},uT:{value:0},uDay:{value:0},
      uE1:{value:new T.Vector3()},uE2:{value:new T.Vector3()}},depthTest:false,depthWrite:false,
    vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader:`uniform sampler2D tA,tB;uniform vec2 uC,uAs;uniform float uF,uZ,uG,uW,uT,uDay;uniform vec3 uE1,uE2;varying vec2 vUv;
      float hs(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
      float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hs(i),hs(i+vec2(1.,0.)),f.x),mix(hs(i+vec2(0.,1.)),hs(i+vec2(1.,1.)),f.x),f.y);}
      float fbm(vec2 p){float s=0.,a=.5;for(int i=0;i<5;i++){s+=a*vn(p);p=p*2.02+vec2(17.3,9.1);a*=.5;}return s/.97;}
      void main(){vec2 q=(vUv-uC)*uAs;float n=fbm(q*3.+vec2(uT*.05,-uT*.04)),f=length(q)+(n-.5)*.46,d=f-uF,px=max(fwidth(f),1e-4);
        float m=smoothstep(-px,px,d);
        vec3 A=texture2D(tA,uC+(vUv-uC)/(1.+uZ)).rgb,B=texture2D(tB,vUv).rgb,c=mix(B,A,m),ec=mix(uE1,uE2,smoothstep(.3,.7,n));
        float core=exp(-abs(d)/max(uW*.1,px*.8)),glow=exp(-abs(d)/uW),heat=m*exp(-max(d,0.)/(uW*2.5));
        float edge=core*.85+glow*.3+heat*.18;c=uDay>.5?mix(c,ec,clamp(uG*edge,0.,1.)):c+ec*uG*edge;gl_FragColor=vec4(c,1.);}`});
  const qs=new T.Scene(),qc=new T.OrthographicCamera(-1,1,1,-1,0,1),qq=new T.Mesh(new T.PlaneGeometry(2,2),qm);qq.frustumCulled=false;qs.add(qq);
  // the round glass button, top right of the scene. On the globe it starts a dive at the scene's centre, in the signal view it goes back
  // up; so the dive works by keyboard too, and on a phone something says that there is more to see. While a dive or a return plays it
  // is away: it cannot be seen, clicked or focused. If it had the focus, it gets it back, unless the visitor has moved on
  const icon=d=>`<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
  const BTN={globe:{label:'Follow the signals down',icon:icon('<path d="M7.2 3.4c1.4 1.9 3 2.8 4.8 2.8s3.4-.9 4.8-2.8M4.2 6.4c2.2 2.8 4.8 4.2 7.8 4.2s5.6-1.4 7.8-4.2M12 13.4v7M8.4 17l3.6 3.6 3.6-3.6"/>')},
    helix:{label:'Back to the globe',key:' (Esc)',icon:icon('<circle cx="12" cy="12" r="8.6"/><ellipse cx="12" cy="12" rx="3.7" ry="8.6"/><path d="M3.9 9.2h16.2M3.9 14.8h16.2"/>')}};
  const btn=document.createElement('button');btn.type='button';btn.className='jback';document.getElementById('intro').append(btn);
  let kept=false;
  // G3.busy: a bad moment to put the terrain on the graphics card, which takes a few frames' time. From the click until the signals are at rest, and on the way
  // back from the first frame that shows the Earth (composite) until it is in its place again
  const go=s=>{stage=s;G3.busy=s==='in';const b=BTN[s];if(!b)kept=document.activeElement===btn;
    btn.classList.toggle('on',!!b);btn.inert=!b;if(!b)return;
    btn.setAttribute('aria-label',b.label);btn.title=b.label+(b.key||'');btn.innerHTML=b.icon;
    if(kept&&(!document.activeElement||document.activeElement===document.body))btn.focus({preventScroll:true});kept=false;};
  go('globe');
  const redraw=()=>dispatchEvent(new Event('sim-redraw'));
  function click(x,y){if(stage!=='globe')return false;const P=g.pick(x,y);if(!P)return false;over=false;hT=6;
    // reduced motion: straight to the helices, no dive
    if(still){go('helix');hx.intro(1,1);redraw();return true;}
    if(!g.dive(P,{wave}))return false;go('in');
    // the first dissolve of a visit has to wait for its shaders, two to three frames: draw one now, at its very start, where it still shows the globe alone
    if(!ready){ready=true;composite(0);}
    return true;}
  function back(){if(stage!=='helix')return false;hx.hover(0,0,false);
    if(still){go('globe');redraw();return true;}
    g.undive();go('out');return true;}
  const onKey=e=>{if(e.key==='Escape'&&back())e.preventDefault();};addEventListener('keydown',onKey);
  btn.addEventListener('click',()=>{if(!back()&&L)click((L.Z.x0+L.Z.x1)/2,(L.Z.y0+L.Z.y1)/2);});
  function place(){if(L)btn.style.top=(L.Z.y0+(L.narrow?2:6))+'px';}
  // the two pictures of the dissolve, plain copies of the canvas: made when it starts, and let go when it is over
  function ensurePics(){const v=r.getDrawingBufferSize(new T.Vector2());if(pA&&pA.image.width===v.x&&pA.image.height===v.y)return;freePics();
    [pA,pB]=[0,1].map(()=>{const t=new T.FramebufferTexture(v.x,v.y);t.minFilter=t.magFilter=T.LinearFilter;return t;});}
  function freePics(){if(!pA)return;pA.dispose();pB.dispose();pA=pB=qm.uniforms.tA.value=qm.uniforms.tB.value=null;}
  // k: 0 all globe … 1 all helices
  function composite(k){G3.busy=true;ensurePics();g.render(gT);G3.copy(pA);hx.render(hT);G3.copy(pB);
    const c=g.target()||[W/2,H/2],u=qm.uniforms,cx=c[0]/W,cy=1-c[1]/H,as=W/H;let rm=0;for(const [x,y] of [[0,0],[1,0],[0,1],[1,1]])rm=Math.max(rm,Math.hypot((x-cx)*as,y-cy));
    u.tA.value=pA;u.tB.value=pB;u.uDay.value=DAY()?1:0;u.uC.value.set(cx,cy);u.uAs.value.set(as,1);u.uF.value=-.26+(rm+.52)*sm(k);u.uZ.value=zf-1;
    u.uG.value=sm(k/.12)*(1-sm((k-.86)/.14));u.uT.value=gT;const {acc,acc2}=PAL;u.uE1.value.set(acc[0]/255,acc[1]/255,acc[2]/255);u.uE2.value.set(acc2[0]/255,acc2[1]/255,acc2[2]/255);
    r.render(qs,qc);}
  function resize(w,h,lay){W=w;H=h;L=lay;g.resize(w,h,lay);hx.resize(w,h,lay);place();}
  function step(dt,t){
    if(stage==='globe'){gT+=dt;g.step(dt,gT);return;}
    if(stage==='helix'){hT+=dt;hx.step(dt,hT);return;}
    gT+=dt;g.step(dt,gT);hT+=dt;hx.step(dt,hT);const J=g.diveState();
    if(stage==='in'&&J&&J.u>=I1){go('helix');if(hv[2])hx.hover(hv[0],hv[1],true);}
    else if(stage==='out'&&!J)go('globe');}
  function render(t){
    if(stage==='globe'){freePics();g.render(gT);return;}
    if(stage==='helix'){freePics();hx.intro(1,1);hx.render(hT);return;}
    const J=g.diveState(),u=J?J.u:99;let k;
    if(stage==='in'){k=(u-D0)/(D1-D0);hx.intro((u-D0)/(D1-D0),(u-D1)/(I1-D1));}
    else{k=1-(u-OD0)/(OD1-OD0);hx.intro(1-(u-OD0)/(OD1-OD0),1-u/OI1);}
    zf=k>0&&k<1?1+.35*k*k:1;
    if(k<=0)g.render(gT);else if(k>=1)hx.render(hT);else composite(k);}
  return {gl:true,still:g.still,resize,step,render,click,back,
    drag(ph,dx,dy){if(stage==='globe'||ph==='end')g.drag(ph,dx,dy);},
    hover(x,y,on){hv=[x,y,on];if(stage==='globe'){g.hover(x,y,on);over=on&&g.over(x,y);}else if(stage==='helix')hx.hover(x,y,on);},
    // the cursor: a pointer over the Earth (a click dives there), grab elsewhere on the globe's scene, plain once diving
    cursor(st){return stage!=='globe'?'':st==='down'?'grabbing':over?'pointer':'grab';},
    dbg:()=>({stage,gT,hT,J:g.diveState(),g:g.dbg(),gap:hx.gap()}),
    dispose(){removeEventListener('keydown',onKey);btn.remove();g.dispose();hx.dispose();freePics();qq.geometry.dispose();qm.dispose();}};
}

(function(){
  const canvas=document.getElementById('hero'),ctx=canvas.getContext('2d'),glc=document.getElementById('gl'),still=matchMedia('(prefers-reduced-motion: reduce)').matches;
  // the scene on show: nothing until Three.js has loaded, then the globe's journey, or the flat scene when 3D is not available
  const NONE={resize(){},step(){},draw(){}};
  // Three.js needs WebGL 2 and writes errors to the console before it gives up, so ask first, on a canvas made for the question. The answer is
  // the widest picture the graphics card takes, 0 without WebGL 2
  const webgl2=()=>{try{const c=document.createElement('canvas').getContext('webgl2');if(!c)return 0;const n=c.getParameter(c.MAX_TEXTURE_SIZE),x=c.getExtension('WEBGL_lose_context');if(x)x.loseContext();return n;}catch(e){return 0;}};
  const widest=webgl2();
  let sim=NONE,flat=!widest,lay=null,w=0,h=0,visible=true,last=performance.now(),t=0,drag=null,clk=null;
  // the globe picks its own cursor (a pointer over the Earth, where a click dives, and a grab hand beside it); on touch screens
  // only one finger's sideways drags reach it, so the page still scrolls and zooms
  const cur=st=>sim.cursor?sim.cursor(st):'';
  const show=()=>{const g=!!sim.gl;canvas.style.visibility=g?'hidden':'visible';glc.style.visibility=g?'visible':'hidden';
    glc.style.cursor=cur('idle');glc.style.touchAction=sim.drag?'pan-y pinch-zoom':'';};
  const frame=()=>{if(sim.gl)sim.render(t);else{ctx.clearRect(0,0,w,h);sim.draw(ctx,w,h,t);}};
  const warm=()=>{const T=sim.still||4;while(t<T){t+=.05;sim.step(.05,t);}frame();};
  // things behind the text are dimmer: the 3D canvas gets the same treatment through a mask. By day behind the menu too: in a dive the Earth comes up there,
  // and it is as dark as the menu's words
  function mask(){if(!lay)return;const m=lay.narrow?`linear-gradient(180deg,#000 ${lay.it-44}px,rgba(0,0,0,.1) ${lay.it-2}px)`:`linear-gradient(90deg,rgba(0,0,0,.24) ${lay.tr-110}px,#000 ${lay.tr+40}px)`;
    const y=lay.Z.y0,menu=DAY()?`,linear-gradient(180deg,rgba(0,0,0,.1) ${y-20}px,#000 ${y+24}px)`:'';
    glc.style.webkitMaskImage=glc.style.maskImage=m+menu;glc.style.webkitMaskComposite=menu?'source-in':'';glc.style.maskComposite=menu?'intersect':'';}
  function build(){if(sim.dispose)sim.dispose();t=0;drag=null;clk=null;
    if(!flat&&window.THREE)try{G3.renderer();}catch(e){flat=true;}   // the browser has WebGL 2 but will not give it to this canvas
    if(!flat&&!window.THREE){sim=NONE;show();return;}
    sim=flat?skySim():journeySim();window.__sim=sim;show();if(w){sim.resize(w,h,lay);if(still)warm();}}
  function resize(){const r=canvas.getBoundingClientRect(),dpr=Math.min(devicePixelRatio||1,2);w=r.width;h=r.height;
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);lay=layout(canvas);G3.terrainW=lay.narrow||widest<4096?2048:4096;mask();sim.resize(w,h,lay);
    if(still)warm();else if(sim.gl&&visible)frame();}   // at once: a new size empties the canvas, and the loop has drawn already in this frame
  addEventListener('three-ready',()=>{if(!flat)build();});addEventListener('themechange',mask);
  // data that arrives later (the globe's coastlines): a still frame is drawn again
  addEventListener('sim-redraw',()=>{if(still&&w)frame();});
  // so is one that was lost with the graphics context, when that comes back (after Three.js has seen to it)
  glc.addEventListener('webglcontextrestored',()=>setTimeout(()=>dispatchEvent(new Event('sim-redraw'))));
  // no Three.js: the flat scene, at once when it cannot be loaded, or after 8 s without an answer
  const giveUp=()=>{if(window.THREE||flat)return;flat=true;build();};
  addEventListener('three-failed',giveUp);setTimeout(giveUp,8000);
  build();new ResizeObserver(resize).observe(canvas);document.fonts&&document.fonts.ready.then(resize);resize();
  // the light theme's terrain can load along with Three.js; after a switch of the theme, the first day frame asks for it, in the signal view too (G3.makeDay)
  if(DAY()&&!flat)EARTH.terrain(G3.terrainW);
  const hero=canvas.parentElement;
  hero.addEventListener('pointerdown',e=>{if(e.target.closest('button,a'))return;
    if(e.target===glc&&e.button===0)clk={id:e.pointerId,x:e.clientX,y:e.clientY,t:performance.now(),m:0};
    if(sim.drag&&e.target===glc&&e.button===0){drag={id:e.pointerId,x:e.clientX,y:e.clientY,touch:e.pointerType==='touch'};try{hero.setPointerCapture(e.pointerId);}catch(_){}sim.drag('start',0,0);glc.style.cursor=cur('down');}});
  hero.addEventListener('pointermove',e=>{if(clk&&e.pointerId===clk.id)clk.m=Math.max(clk.m,Math.hypot(e.clientX-clk.x,e.clientY-clk.y));
    if(drag&&e.pointerId===drag.id){const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.x=e.clientX;drag.y=e.clientY;sim.drag('move',dx,drag.touch?0:dy);if(still)frame();return;}
    const r=canvas.getBoundingClientRect();sim.hover&&sim.hover(e.clientX-r.left,e.clientY-r.top,e.pointerType==='mouse');if(sim.cursor)glc.style.cursor=cur('idle');});
  const end=e=>{if(!drag||e.pointerId!==drag.id)return;drag=null;sim.drag&&sim.drag('end',0,0);glc.style.cursor=cur('idle');};
  // a click (or tap): pressed and let go on the 3D canvas without moving; a scroll that the browser takes over is not one
  hero.addEventListener('pointerup',e=>{end(e);const c=clk;clk=null;if(!c||e.pointerId!==c.id||c.m>=6||performance.now()-c.t>600||!sim.click)return;
    const r=canvas.getBoundingClientRect();sim.click(c.x-r.left,c.y-r.top);glc.style.cursor=cur('idle');});
  hero.addEventListener('pointercancel',e=>{end(e);clk=null;});
  hero.addEventListener('pointerleave',()=>{if(!drag)sim.hover&&sim.hover(0,0,false);});
  // a sideways two-finger swipe (or shift + wheel) over the globe turns it like a drag; up and down still scroll the page
  let wheelEnd=0;
  glc.addEventListener('wheel',e=>{if(!sim.drag||drag)return;const f=e.deltaMode===1?16:e.deltaMode===2?400:1;
    const dx=Math.abs(e.deltaX)>Math.abs(e.deltaY)?e.deltaX:e.shiftKey?e.deltaY:0;if(!dx)return;e.preventDefault();
    if(!wheelEnd)sim.drag('start',0,0);clearTimeout(wheelEnd);sim.drag('move',-dx*f,0);if(still)frame();
    wheelEnd=setTimeout(()=>{wheelEnd=0;sim.drag&&sim.drag('end',0,0);},140);},{passive:false});
  // for checking frames offscreen: run the scene to time T and render it once, without the animation loop
  window.__shot=T=>{build();sim.resize(w,h,lay);while(t<T){t+=1/60;sim.step(1/60,t);}frame();return sim.gl?glc:canvas;};
  // for checking the globe's dive offscreen: run to T0, click at (x, y), run to T1; with T2, go back up at T1 and run to T2
  // (draw: render every step too, as the page does)
  window.__dive=(T0,x,y,T1,T2,draw)=>{build();sim.resize(w,h,lay);const run=T=>{while(t<T-1e-9){t+=1/60;sim.step(1/60,t);if(draw)frame();}};
    run(T0);frame();const ok=sim.click(x,y);run(T1);let ok2=null;if(T2!==undefined){ok2=sim.back();run(T2);}frame();return {cv:glc,ok,ok2,dbg:sim.dbg&&sim.dbg()};};
  if(still)return;
  new IntersectionObserver(es=>{visible=es[es.length-1].isIntersecting}).observe(canvas);
  (function loop(now){const dt=Math.max(0,Math.min(.05,(now-last)/1000));last=now;if(visible){t+=dt;sim.step(dt,t);frame();}requestAnimationFrame(loop);})(last);
})();
