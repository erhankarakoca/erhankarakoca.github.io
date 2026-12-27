/* Research: five scenes on canvas, each a function that returns a sim (resize, step, draw; some also drag, turned, hover).
   mount() runs a sim in its canvas. The PHY panel has four scenes, picked by the tabs. The start-up code is at the end.
   The theme switch comes from theme.js, the globe's Earth from earth.js; d3 and topojson-client are used for the coastlines only. */
/* ---------- theme: night (dark) and day (light) palettes for the scenes ----------
   fg: lines and text; acc/acc2: amber and rose; accInk/acc2Ink: amber and rose for text, darker by day so that small text stays
   readable (--acc-ink and --acc2-ink in site.css); bg: the scene panel (text outlines, fills that hide what is behind);
   wh: highlight cores (white at night, near-black ink by day). The scenes read these every frame, so a switch
   changes the colours without restarting anything. */
const THEMES={
  dark:{day:false,fg:[236,232,222],acc:[255,181,71],acc2:[255,96,146],accInk:[255,181,71],acc2Ink:[255,96,146],bg:[7,11,26],wh:[255,255,255],wing:[125,138,172],body:[208,204,195]},
  light:{day:true,fg:[28,36,66],acc:[224,138,0],acc2:[216,27,96],accInk:[163,96,12],acc2Ink:[194,24,91],bg:[234,240,247],wh:[18,24,47],wing:[58,79,134],body:[244,247,251],rim:[31,44,78]}
};
// on the Earth in the light theme, which is darker than its panel, the globe scene uses the night's light colours, over a faint shadow of themselves. The satellites
// (wing, body, rim) keep their colours, as on Home
const ON_EARTH={...THEMES.light,...THEMES.dark,day:true,wing:THEMES.light.wing,body:THEMES.light.body},SHADOW=Object.fromEntries(Object.entries(ON_EARTH).map(([k,v])=>[k,k==='day'?v:[8,18,40]]));
let PAL,BG,WH;
const usePalette=p=>{PAL=p;BG=p.bg;WH=p.wh;};
const applyTheme=()=>usePalette(THEMES[document.documentElement.dataset.theme==='light'?'light':'dark']);
applyTheme();addEventListener('themechange',()=>{applyTheme();redraw();});
/* With reduced motion there is no animation loop: each scene runs unseen to one moment (STILL_T seconds in) and shows that as a
   still picture. It is drawn again only when something it shows changes: its size, its PHY tab, a drag, or whatever sends
   'sim-redraw' (the theme, the coastlines or the fonts arriving). Moving scenes need no telling, they draw all the time. */
const STILL=matchMedia('(prefers-reduced-motion: reduce)').matches,STILL_T=2;
const redraw=()=>dispatchEvent(new Event('sim-redraw'));
// by day glows are drawn normally: adding light to a light panel would wash out
const LIGHTER=()=>PAL.day?'source-over':'lighter';
// day surfaces: a pale tint of the colour, darker where the face turns away from the light; at night, the colour itself over the panel
const surf=(base,sh,k0)=>PAL.day?mix([255,255,255],base,.5).map(v=>v*(.6+.4*sh)):mix(BG,base,k0+(1-k0)*sh);

const C=(c,a)=>`rgba(${c[0]|0},${c[1]|0},${c[2]|0},${a})`;
const mix=(a,b,f)=>a.map((v,i)=>v+(b[i]-v)*f);
const sm=u=>{u=Math.max(0,Math.min(1,u));return u*u*(3-2*u);};
function randn(){let u=0,v=0;while(!u)u=Math.random();while(!v)v=Math.random();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v);}
function mulberry(a){return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;}}
const FONT='600 11px Manrope, sans-serif';
const count=(n,one)=>`${n} ${one}${n===1?'':'s'}`;   // "1 user", "2 users"
function P(cam,x,y,z){const cy=Math.cos(cam.yaw),sy=Math.sin(cam.yaw),cp=Math.cos(cam.pitch),sp=Math.sin(cam.pitch);
  const X=x*cy+z*sy,Z0=-x*sy+z*cy,Y=y*cp+Z0*sp,Z=-y*sp+Z0*cp,k=cam.f/(cam.f+Z);return {x:cam.cx+X*k*cam.s,y:cam.cy-Y*k*cam.s,z:Z,k,X,Y};}

function mount(id,sim){
  const canvas=document.getElementById(id),frame=canvas.parentElement,ctx=canvas.getContext('2d');
  let w=0,h=0,visible=true,last=performance.now(),t=0,drag=false,lx=0,ly=0;
  const draw=()=>{ctx.clearRect(0,0,w,h);sim.draw(ctx,w,h,t);};
  const still=()=>{while(t<STILL_T){t+=1/60;sim.step(1/60,t);}draw();};
  const api={swap(s){sim=s;t=0;STEPS.delete(canvas);sim.resize(w,h);if(STILL)still();}};
  function resize(){const r=canvas.getBoundingClientRect(),dpr=Math.min(devicePixelRatio||1,2);w=r.width;h=r.height;
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);sim.resize(w,h);
    if(STILL)still();else if(t&&visible)draw();}   // at once: a new size empties the canvas, and the loop has drawn already in this frame
  frame.addEventListener('pointerdown',e=>{if(!sim.drag)return;drag=true;lx=e.clientX;ly=e.clientY;frame.style.cursor='grabbing';});
  for(const end of ['pointerup','pointercancel'])window.addEventListener(end,()=>{drag=false;frame.style.cursor='';});
  frame.addEventListener('pointermove',e=>{if(drag){sim.drag(e.clientX-lx,e.clientY-ly);if(STILL){sim.turned(t);draw();}}lx=e.clientX;ly=e.clientY;
    if(sim.hover&&!STILL){const r=frame.getBoundingClientRect();sim.hover((e.clientX-r.left)/r.width*2-1,(e.clientY-r.top)/r.height*2-1);}});
  frame.addEventListener('pointerleave',()=>{if(sim.hover)sim.hover(0,0);});
  new ResizeObserver(resize).observe(canvas);resize();
  // before printing: a scene that was never on the screen has drawn nothing yet, so run it to a still moment
  addEventListener('beforeprint',still);
  if(STILL){addEventListener('sim-redraw',draw);return api;}
  new IntersectionObserver(es=>{visible=es[es.length-1].isIntersecting}).observe(canvas);
  // a frame's time can lie before the moment its scene was mounted (slow start), so dt is kept from going below 0
  (function loop(now){const dt=Math.max(0,Math.min(.05,(now-last)/1000));last=now;if(visible){t+=dt;sim.step(dt,t);draw();}requestAnimationFrame(loop);})(last);
  return api;
}
// text with a thin outline in the background colour, so it stays readable over busy scenes; the outline follows the text's own opacity
function htext(ctx,s,x,y){const fs=ctx.fillStyle;let a=1;if(typeof fs==='string'&&fs.startsWith('rgba'))a=parseFloat(fs.slice(fs.lastIndexOf(',')+1));
  if(a>.02){ctx.save();ctx.lineJoin='round';ctx.lineWidth=3.2;ctx.strokeStyle=C(BG,.78*a);ctx.strokeText(s,x,y);ctx.restore();}ctx.fillText(s,x,y);}
function wrapText(ctx,s,x,y,maxW,lh){const words=s.split(' ');let line='';
  for(const wd of words){const test=line?line+' '+wd:wd;if(ctx.measureText(test).width>maxW&&line.trim()){htext(ctx,line.trim(),x,y);y+=lh;line=wd;}else line=test;}
  if(line.trim()){htext(ctx,line.trim(),x,y);y+=lh;}return y;}
// step row + explanation. A small bar under the active step slides to the next one, and the explanation fades in when the step changes.
// Readouts refresh a few times a second instead of every frame, so digits do not flicker. On narrow canvases only the active step is shown.
// A still scene (reduced motion) shows the step and the readouts of the moment at once.
const STEPS=new WeakMap();
function steps(ctx,labels,active,extra,w){
  const narrow=w<500,now=performance.now()/1000,key=labels.join('|');
  let S=STEPS.get(ctx.canvas);if(!S||S.key!==key){S={key,active,prev:active,t0:now-9,shown:null,tu:0};STEPS.set(ctx.canvas,S);}
  if(S.active!==active){S.prev=S.active;S.active=active;S.t0=now;S.shown=null;}
  const k=STILL?1:sm((now-S.t0)/.5),lines=Array.isArray(extra)?extra:[extra];
  if(STILL||!S.shown||S.shown.length!==lines.length||now-S.tu>.3){S.shown=lines.slice();S.tu=now;}
  ctx.font='700 11px Manrope, sans-serif';
  if(narrow){ctx.fillStyle=C(PAL.accInk,.4+.6*k);htext(ctx,`${active+1}/${labels.length}   ${labels[active]}`,20,28);}
  else{let x=20;const xs=[];labels.forEach((s,i)=>{const on=i===active,txt=`${i+1}  ${s}`,tw=ctx.measureText(txt).width;xs.push([x,tw]);
      ctx.fillStyle=on?C(PAL.accInk,.45+.55*k):C(PAL.fg,i<active?.55:.3);htext(ctx,txt,x,28);x+=tw+18;});
    const A=xs[Math.min(S.prev,xs.length-1)],B=xs[Math.min(active,xs.length-1)];ctx.fillStyle=C(PAL.acc,.85);ctx.fillRect(A[0]+(B[0]-A[0])*k,34,A[1]+(B[1]-A[1])*k,1.5);}
  let y=53;ctx.font='600 12px Manrope, sans-serif';const mw=narrow?w-40:Math.min(w-40,780);
  S.shown.forEach((L,i)=>{if(i===0){ctx.fillStyle=C(PAL.fg,.76*k);ctx.save();ctx.translate(0,(1-k)*5);y=wrapText(ctx,L,20,y,mw,17);ctx.restore();}
    else{ctx.fillStyle=C(PAL.fg,.58);y=wrapText(ctx,L,20,y,mw,17);}});
  return y+2;
}

/* ---------- the globe's Earth ----------
   The same Earth as on Home (earth.js), by day and at night. WebGL 2 draws it on a small canvas of its own, just large enough for the Earth and its halo, and the
   scene copies that into its picture; so it is in still pictures and on paper too. It starts when the globe is on the screen for the first time, and swaps its pictures
   with the theme. draw() gives the canvas and its place in the scene, or null: without WebGL 2, and while the graphics card is taken away; the scene then draws a flat
   globe itself. */
const realEarth=(()=>{
  const cv=document.createElement('canvas'),BLANK=new ImageData(1,1),SAMPLERS=['uLand','uGround','uLights','uBorder'],u={};
  let gl=null,off=false,seen=false,map=null,mapped=false,arriving=null,day=false,shown=0,tex=[];
  // uAt: where the Earth's centre is on this canvas, and its radius, in pixels; uF: how many radii away the eye is (the scene's camera, see P)
  const VS=`#version 300 es
    void main(){gl_Position=vec4(vec2(gl_VertexID&1,gl_VertexID>>1)*4.-1.,0.,1.);}`;
  const FS=`#version 300 es
    precision highp float;precision highp sampler2D;uniform vec3 uAt;uniform float uF;uniform mat3 uTurn;uniform bool uNight;out vec4 o;${EARTH.glsl}
    void main(){o=earthAlong(vec3(0.,0.,uF),normalize(vec3((gl_FragCoord.xy-uAt.xy)/uAt.z,-uF)),uTurn,uNight);}`;
  // a picture for a sampler; all but the map and the ground are grey, and take a quarter of the room
  const put=(name,picture)=>{const k=SAMPLERS.indexOf(name),grey=k>1;gl.deleteTexture(tex[k]);tex[k]=gl.createTexture();gl.activeTexture(gl.TEXTURE0+k);gl.bindTexture(gl.TEXTURE_2D,tex[k]);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,k===0);gl.texImage2D(gl.TEXTURE_2D,0,grey?gl.R8:gl.RGBA8,grey?gl.RED:gl.RGBA,gl.UNSIGNED_BYTE,picture);gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    const x=gl.getExtension('EXT_texture_filter_anisotropic');if(x)gl.texParameterf(gl.TEXTURE_2D,x.TEXTURE_MAX_ANISOTROPY_EXT,gl.getParameter(x.MAX_TEXTURE_MAX_ANISOTROPY_EXT));};
  const letGo=()=>{for(const name of SAMPLERS.slice(1))put(name,BLANK);arriving=null;shown=0;};
  // at the start, and again when a lost graphics card comes back
  function begin(){const p=gl.createProgram();
    for(const [type,src] of [[gl.VERTEX_SHADER,VS],[gl.FRAGMENT_SHADER,FS]]){const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);gl.attachShader(p,s);}
    gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))return false;gl.useProgram(p);
    for(const n of ['uAt','uF','uTurn','uNight','uHas','uTer','uT','uTr','uTr2'])u[n]=gl.getUniformLocation(p,n);SAMPLERS.forEach((n,k)=>gl.uniform1i(gl.getUniformLocation(p,n),k));
    gl.uniform3fv(u.uTr,ON_EARTH.acc.map(v=>v/255));gl.uniform3fv(u.uTr2,ON_EARTH.acc2.map(v=>v/255));tex=[];put('uLand',BLANK);mapped=false;letGo();return true;}
  function start(){gl=cv.getContext('webgl2',{antialias:false,depth:false});if(!gl||!begin()){off=true;return false;}
    cv.addEventListener('webglcontextlost',e=>{e.preventDefault();redraw();});cv.addEventListener('webglcontextrestored',()=>{off=!begin();redraw();});
    EARTH.map().then(m=>{map=m;redraw();});return true;}
  new IntersectionObserver((es,o)=>{if(!es.some(e=>e.isIntersecting))return;o.disconnect();seen=true;redraw();}).observe(document.getElementById('sN'));
  return {draw(cam,t,D){
    if(!seen||off||!gl&&!start()||gl.isContextLost())return null;
    if(map&&!mapped){put('uLand',map);mapped=true;}
    if(arriving&&day!==PAL.day)letGo();
    if(!arriving)arriving=EARTH.arrival(day=PAL.day,2048,STILL,put);
    // D: the scene's pixels per CSS pixel. The canvas lies on whole pixels of the scene's, so that nothing is blurred
    const R=cam.s*D,half=Math.ceil(R*1.17)+1,x=Math.round(cam.cx*D)-half,y=Math.round(cam.cy*D)-half,n=2*half;
    if(cv.width!==n){cv.width=cv.height=n;gl.viewport(0,0,n,n);}
    const cy=Math.cos(cam.yaw),sy=Math.sin(cam.yaw),cp=Math.cos(cam.pitch),sp=Math.sin(cam.pitch);
    gl.uniform3f(u.uAt,cam.cx*D-x,n-(cam.cy*D-y),R);gl.uniform1f(u.uF,cam.f);gl.uniformMatrix3fv(u.uTurn,false,[cy,0,-sy,-sp*sy,cp,-sp*cy,cp*sy,sp,cp*cy]);
    gl.uniform1i(u.uNight,day?0:1);gl.uniform1f(u.uHas,mapped?1:0);gl.uniform1f(u.uTer,shown=arriving(t));gl.uniform1f(u.uT,t);
    gl.drawArrays(gl.TRIANGLES,0,3);return {cv,x:x/D,y:y/D,size:n/D};},
    // for checking: whether it has started, whether the land is there, and how much of the pictures shows
    dbg:()=>({started:!!gl,land:mapped,pictures:shown})};
})();

/* ===================== 02 NTN: globe with real land + routed data ===================== */
function globeSim(){
  const cam={yaw:-.35,pitch:.42,f:7,cx:0,cy:0,s:1},onEarth=document.createElement('canvas');let extraYaw=0,pitchT=.42,hx=0,hy=0,hxT=0,hyT=0,stars=[];
  const LC=(()=>{const v=[-.55,.5,-.67],n=Math.hypot(...v);return v.map(x=>x/n);})();
  const toV=(la,lo)=>{la*=Math.PI/180;lo*=Math.PI/180;return [Math.cos(la)*Math.sin(lo),Math.sin(la),-Math.cos(la)*Math.cos(lo)];};
  const ND=9000,ga=Math.PI*(3-Math.sqrt(5)),all=[];
  for(let i=0;i<ND;i++){const y=1-2*(i+.5)/ND,r=Math.sqrt(1-y*y),th=ga*i;all.push([r*Math.cos(th),y,r*Math.sin(th)]);}
  let land=[],sea=all.filter((_,i)=>i%4===0),coast=null;
  (async()=>{try{
    const topo=await (await fetch('/assets/data/world-atlas-2.0.2/land-110m.json')).json();
    const feat=topojson.feature(topo,topo.objects.land),W=1440,H=720,c=document.createElement('canvas');c.width=W;c.height=H;const x=c.getContext('2d');
    const proj=d3.geoEquirectangular().fitSize([W,H],{type:'Sphere'});x.fillStyle='#fff';x.beginPath();d3.geoPath(proj,x)(feat);x.fill();
    const d=x.getImageData(0,0,W,H).data,L=[],S=[];
    all.forEach((p,i)=>{const lat=Math.asin(p[1])*180/Math.PI,lon=Math.atan2(p[0],-p[2])*180/Math.PI,[px,py]=proj([lon,lat]);
      const v=d[((Math.min(H-1,py|0))*W+Math.min(W-1,px|0))*4];if(v>100)L.push(p);else if(i%6===0)S.push(p);});
    land=L;sea=S;
    // for the smooth land by day: the outlines, and the same camera as P() as a d3 projection. d3 cuts the outlines at the
    // horizon (what a camera f radii from the centre can see) and closes each piece along it, so nothing is folded over the edge
    const view=d3.geoProjection((lo,la)=>{const c=Math.cos(la),k=cam.f/(cam.f-c*Math.cos(lo));return [k*c*Math.sin(lo),k*Math.sin(la)];})
      .clipAngle(Math.acos(1/cam.f)*180/Math.PI).precision(0);
    coast={land:feat,line:topojson.mesh(topo,topo.objects.land),view};redraw();
  }catch(e){console.warn('land mask unavailable',e);}})();
  const cities=[['Istanbul',41,29],['London',51.5,-.1],['New York',40.7,-74],['São Paulo',-23.5,-46.6],['Nairobi',-1.3,36.8],['Singapore',1.35,103.8],['Tokyo',35.7,139.7],['Sydney',-33.9,151.2],['Los Angeles',34,-118.2],['Cape Town',-33.9,18.4]].map(([n,a,b])=>({n,v:toV(a,b)}));
  const RS=1.2,NP=6,NS=11,INC=.93,NM=.16;
  const sats=[];for(let p=0;p<NP;p++)for(let k=0;k<NS;k++)sats.push({u0:k*2*Math.PI/NS+p*2*Math.PI/(NS*NP)*2,Om:p*2*Math.PI/NP});
  // inter-satellite links of the moment: the two neighbours in a satellite's own plane, and the nearest satellite in each
  // neighbouring plane while it is in range. A cross-plane link fades out as it stretches too far, or when another
  // satellite is about to take over as nearest, so links come and go as the satellites move.
  let links=[];const XMX=.95,dd=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]),ua=v=>{const l=Math.hypot(...v);return v.map(x=>x/l);},
    ag=(a,b)=>{const p=ua(a),q=ua(b);return Math.acos(Math.max(-1,Math.min(1,p[0]*q[0]+p[1]*q[1]+p[2]*q[2])));};
  function linkNow(){const L=[],X=new Map();
    for(let p=0;p<NP;p++)for(let k=0;k<NS;k++){const i=p*NS+k;L.push([i,p*NS+(k+1)%NS,1]);
      for(const q of [(p+NP-1)%NP,(p+1)%NP]){let d1=9,d2=9,j1=-1;for(let m=0;m<NS;m++){const j=q*NS+m,d=dd(sp[i],sp[j]);if(d<d1){d2=d1;d1=d;j1=j;}else if(d<d2)d2=d;}
        const s=sm((d2-d1)/.12)*(1-sm((d1-XMX)/.15)),key=Math.min(i,j1)*1000+Math.max(i,j1);if(s>.01&&s>(X.get(key)||0))X.set(key,s);}}
    for(const [key,s] of X)L.push([Math.floor(key/1000),key%1000,s]);return L;}
  // the shortest route over the links usable now: length through space, plus a little for every hop
  function shortest(sa,sb){const n=sats.length,adj=sats.map(()=>[]);for(const [a,b,s] of links)if(s>.5){adj[a].push(b);adj[b].push(a);}
    const dist=new Array(n).fill(1e9),prev=new Array(n).fill(-1),done=new Array(n).fill(false);dist[sa]=0;
    for(;;){let x=-1;for(let i=0;i<n;i++)if(!done[i]&&(x<0||dist[i]<dist[x]))x=i;if(x<0||x===sb||dist[x]>=1e9)break;done[x]=true;
      for(const y of adj[x]){const d=dist[x]+dd(sp[x],sp[y])+.12;if(d<dist[y]){dist[y]=d;prev[y]=x;}}}
    if(sa!==sb&&prev[sb]<0)return null;const path=[sb];while(path[0]!==sa)path.unshift(prev[path[0]]);return path;}
  const orbit=(u,Om)=>{const x=RS*Math.cos(u),z=RS*Math.sin(u),y1=-z*Math.sin(INC),z1=z*Math.cos(INC),c=Math.cos(Om),s=Math.sin(Om);return [x*c+z1*s,y1,-x*s+z1*c];};
  // behind the globe, as the camera sees it: beyond the horizon (at depth -1/f), and inside the disc, which is a little larger than R from f radii away
  const occl=q=>q.z>-1/cam.f&&Math.hypot(q.x-cam.cx,q.y-cam.cy)<cam.s*cam.f/Math.sqrt(cam.f*cam.f-1);
  let sp=[],route=null,routeT=-99;
  const TAU=Math.PI*2,LOCD=8.5,ER=6371;let loc=null,cut=false;const rNoise=new Map();
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],nrm=a=>{const l=Math.hypot(...a);return a.map(x=>x/l);};
  const dot3=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  // how well a place on the ground can be seen: 1 in view, 0 from the horizon on (it lies at depth -1/f, seen from f radii away).
  // On the last few degrees before it a route or a localisation fades out; pickRoute and pickLoc choose places that are in full view
  const EDGE=.2,sight=v=>sm((-P(cam,...v).z-1/cam.f)/(EDGE-1/cam.f));
  const routeSight=()=>Math.min(sight(route.a.v),sight(route.b.v));
  function visSats(v,minEl){const r=[];sp.forEach((o,i)=>{const d=[o[0]-v[0],o[1]-v[1],o[2]-v[2]],el=dot3(d,v)/Math.hypot(...d);if(el>minEl)r.push([el,i]);});return r.sort((a,b)=>b[0]-a[0]).map(e=>e[1]);}
  function pickLoc(t){const pool=land.length?land:all;
    for(let tr=0;tr<80;tr++){const v=pool[(Math.random()*pool.length)|0];if(P(cam,...v).z>-.62||Math.abs(v[1])>.85)continue;if(visSats(v,.25).length<4)continue;
      const e1=nrm(cross(v,[0,1,0])),e2=cross(v,e1),an=Math.random()*TAU;loc={v,t0:t,e1,e2,off:[Math.cos(an),Math.sin(an)]};rNoise.clear();return true;}
    return false;}
  const placeName=(ctx,s,x,y,a)=>{ctx.font='700 12px Manrope, sans-serif';ctx.fillStyle=C(PAL.fg,a);htext(ctx,s,x,y);};
  // small circle on the globe: centre c (unit vector), angular radius rho; only the front-facing part is drawn
  function sCirc(ctx,c,rho,n){const ax=Math.abs(c[1])<.9?[0,1,0]:[1,0,0],e1=nrm(cross(c,ax)),e2=cross(c,e1);let pen=false;ctx.beginPath();
    for(let k=0;k<=n;k++){const th=k/n*TAU,cr=Math.cos(rho),sr=Math.sin(rho),ct=Math.cos(th),st=Math.sin(th),p=[0,1,2].map(d=>cr*c[d]+sr*(ct*e1[d]+st*e2[d])),q=P(cam,...p);if(q.z<0){pen?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y);pen=true;}else pen=false;}}
  function pickRoute(t){
    const vis=cities.filter(c=>P(cam,...c.v).z<-EDGE);if(vis.length<2)return false;
    let best=null;for(let tries=0;tries<30;tries++){const a=vis[(Math.random()*vis.length)|0],b=vis[(Math.random()*vis.length)|0];if(a===b||dot3(a.v,b.v)>.6)continue;
      const bp=bestPath(a.v,b.v);if(!bp)continue;const dt=bp.dt;
      if(!best||dt<best.dt)best={a,b,path:bp.path,dt};if(dt<1.18)break;}
    if(!best||best.dt>=1.3)return false;
    route={a:best.a,b:best.b,path:best.path,old:null,oldT:-9,rt:t};routeT=t;return true;
  }
  // the best way between two places on the ground: try the few highest satellites above each end, take the shortest
  // route over the links of the moment, and measure it the whole way (up, across, down) against the direct arc
  function bestPath(va,vb){const A=visSats(va,.25).slice(0,3),B=visSats(vb,.25).slice(0,3);let best=null;
    for(const sa of A)for(const sb of B){const path=shortest(sa,sb);if(!path)continue;let len=ag(va,sp[sa])+ag(sp[sb],vb);
      for(let m=1;m<path.length;m++)len+=ag(sp[path[m-1]],sp[path[m]]);if(!best||len<best.len)best={path,len};}
    if(best)best.dt=best.len/Math.max(.05,ag(va,vb));return best;}
  // keep the route up to date as the satellites move; if even the best way has grown long, end this pair early
  function reroute(t){const bp=bestPath(route.a.v,route.b.v);if(!bp)return;
    if(bp.dt>1.6&&t-routeT<6){routeT=t-6;return;}
    if(bp.path.join()!==route.path.join()){route.old=route.path;route.oldT=t;route.path=bp.path;}}
  // what comes next: routes and localisations take turns, but if one finds nothing in view it is the other's turn again.
  // A still globe only shows routes
  function next(t){const wasRoute=route;route=loc=null;if(STILL)pickRoute(t);else if(wasRoute)pickLoc(t)||pickRoute(t);else pickRoute(t)||pickLoc(t);}
  // the camera: a slow turn, plus the drag and the mouse
  function turn(dt,t){hx+=(hxT-hx)*Math.min(1,dt*2.5);hy+=(hyT-hy)*Math.min(1,dt*2.5);cam.yaw=-.35+t*.05+extraYaw+hx*.22;cam.pitch+=(pitchT+hy*.1-cam.pitch)*Math.min(1,dt*5);}
  return {
    resize(w,h){const n=w<500;cam.cx=w*(n?.5:.6);cam.cy=h*(n?.5:.47);cam.s=Math.min(h*.36,w*(n?.34:.25));const r=mulberry(5);stars=Array.from({length:140},()=>[r()*w,r()*h,r()*.5+.1,r()*6]);},
    hover(x,y){hxT=x;hyT=y;},
    drag(dx,dy){extraYaw+=dx*.008;pitchT=Math.max(-.3,Math.min(1.1,pitchT+dy*.005));},
    // a still globe was dragged: point the camera there, and once an end of the route is out of sight show a route that is in view
    // (picked as of the start, so its data is on the way)
    turned(t){turn(1,t);if(!route||!routeSight())next(0);},
    step(dt,t){turn(dt,t);sp=sats.map(s=>orbit(s.u0+NM*t,s.Om));links=linkNow();if(route&&t-route.rt>.5){route.rt=t;reroute(t);}
      // a job goes on until its time is over, or until a place it needs is behind the globe (or there is none yet)
      const [seen,over]=route?[routeSight(),t-routeT>6.5]:loc?[sight(loc.v),t-loc.t0>LOCD]:[0,true];
      if(!seen)cut=true;
      if(!seen||over)next(t);},
    draw(ctx,w,h,t){
      if(cut){STEPS.delete(ctx.canvas);cut=false;}   // the caption must not go on telling about what was cut off
      const D=ctx.getTransform().a,E=realEarth.draw(cam,t,D);
      if(E&&!PAL.day){this.sky(ctx,t);ctx.drawImage(E.cv,E.x,E.y,E.size,E.size);this.over(ctx,w,t)();}
      else if(E){
        // What lies over the globe is drawn beside the Earth in the day's ink, and on it in light colours over a faint shadow, to the lower right as the coasts'
        // own, so that it is easy to see on sand and snow too. Not with clipping, which takes phones five times as long: the ink goes everywhere, is wiped off the
        // Earth's disc, and the Earth comes in behind it; the light goes on a canvas of its own, is cut to the disc and laid on top. The disc is a little larger
        // than R, as the Earth is seen from f radii away. Names belong to places on the Earth: they are whole, and in its colours
        const ink=PAL,disc=new Path2D(),names=[],x=onEarth.getContext('2d');disc.arc(cam.cx,cam.cy,cam.s*cam.f/Math.sqrt(cam.f*cam.f-1),0,TAU);
        const caption=this.over(ctx,w,t,[]);ctx.fillStyle='#000';ctx.globalCompositeOperation='destination-out';ctx.fill(disc);
        ctx.globalCompositeOperation='destination-over';ctx.drawImage(E.cv,E.x,E.y,E.size,E.size);ctx.globalCompositeOperation='source-over';
        if(onEarth.width!==E.cv.width)onEarth.width=onEarth.height=E.cv.width;
        x.setTransform(D,0,0,D,-E.x*D,-E.y*D);x.clearRect(E.x,E.y,E.size,E.size);
        x.save();x.translate(.8,.9);x.globalAlpha=.5;usePalette(SHADOW);this.over(x,w,t,[]);x.restore();usePalette(ON_EARTH);this.over(x,w,t,names);
        x.fillStyle='#000';x.globalCompositeOperation='destination-in';x.fill(disc);x.globalCompositeOperation='source-over';ctx.drawImage(onEarth,E.x,E.y,E.size,E.size);
        for(const n of names)placeName(ctx,...n);
        usePalette(ink);caption();
      }else{this.flat(ctx,t);this.over(ctx,w,t)();}
      // which of the two jobs is running
      const fg=PAL.fg;ctx.font='700 11px Manrope, sans-serif';ctx.textAlign='right';
      if(w<500){ctx.fillStyle=C(PAL.accInk,1);htext(ctx,loc?'localize':'communicate',w-20,28);}
      else{ctx.fillStyle=loc?C(PAL.accInk,1):C(fg,.3);htext(ctx,'localize',w-20,28);const wl=ctx.measureText('localize').width;ctx.fillStyle=loc?C(fg,.3):C(PAL.accInk,1);htext(ctx,'communicate',w-20-wl-16,28);}
      ctx.textAlign='left';
    },
    // the stars at night
    sky(ctx,t){for(const [sx,sy,sa,sp2] of stars){ctx.fillStyle=C(PAL.fg,sa*(.6+.4*Math.sin(t*.8+sp2)));ctx.fillRect(sx,sy,1.1,1.1);}},
    // the globe itself, flat, where realEarth does not draw
    flat(ctx,t){
      const fg=PAL.fg,acc=PAL.acc,acc2=PAL.acc2,R=cam.s;
      if(!PAL.day)this.sky(ctx,t);
      let g=ctx.createRadialGradient(cam.cx,cam.cy,R*.9,cam.cx,cam.cy,R*1.45);g.addColorStop(0,C(acc2,PAL.day?.11:.22));g.addColorStop(1,C(acc2,0));ctx.fillStyle=g;ctx.beginPath();ctx.arc(cam.cx,cam.cy,R*1.45,0,Math.PI*2);ctx.fill();
      g=ctx.createRadialGradient(cam.cx-R*.35,cam.cy-R*.4,R*.1,cam.cx,cam.cy,R);g.addColorStop(0,PAL.day?'#f1f7fc':'#16224a');g.addColorStop(1,PAL.day?'#b7cfe5':'#080d20');ctx.fillStyle=g;ctx.beginPath();ctx.arc(cam.cx,cam.cy,R,0,Math.PI*2);ctx.fill();
      const shade=q=>Math.max(0,q.X*LC[0]+q.Y*LC[1]+q.z*LC[2]);
      if(!PAL.day)for(const d of sea){const q=P(cam,...d);if(q.z<0){ctx.fillStyle=C(fg,.03+.11*shade(q));ctx.fillRect(q.x-.6,q.y-.6,1.2,1.2);}}
      // by day the land is filled smoothly: the real outlines, seen like everything else, lit from the same side as the globe and
      // kept inside its edge; the thin coastline follows the outlines only, not the cut at the horizon
      if(PAL.day){if(coast){const path=d3.geoPath(coast.view.rotate([-cam.yaw*180/Math.PI,-cam.pitch*180/Math.PI]).scale(R).translate([cam.cx,cam.cy]),ctx);
          const lg=ctx.createRadialGradient(cam.cx+LC[0]*R*.5,cam.cy-LC[1]*R*.5,R*.05,cam.cx,cam.cy,R*1.05);lg.addColorStop(0,'#efe3c6');lg.addColorStop(1,'#c2ab80');
          ctx.save();ctx.beginPath();ctx.arc(cam.cx,cam.cy,R,0,Math.PI*2);ctx.clip();
          ctx.beginPath();path(coast.land);ctx.fillStyle=lg;ctx.fill('evenodd');
          ctx.beginPath();path(coast.line);ctx.strokeStyle='rgba(112,92,60,.55)';ctx.lineWidth=.8;ctx.lineJoin='round';ctx.stroke();ctx.restore();}}
      else land.forEach((d,i)=>{const q=P(cam,...d);if(q.z>=0)return;const sh=shade(q),r=1.9*q.k;
        if(sh<.14&&i%11===0){ctx.fillStyle=C(acc,.9-sh*3);ctx.fillRect(q.x-r/2,q.y-r/2,r,r);return;}
        ctx.fillStyle=C(fg,.1+.85*sh);ctx.fillRect(q.x-r/2,q.y-r/2,r,r);});
      ctx.strokeStyle=C(acc2,.35);ctx.lineWidth=1;ctx.beginPath();ctx.arc(cam.cx,cam.cy,R,0,Math.PI*2);ctx.stroke();
    },
    // what lies over the globe, in the colours of the moment. The names of places go into the list, if there is one. Gives back the caption, to be drawn after it
    over(ctx,w,t,names){
      const fg=PAL.fg,acc=PAL.acc,acc2=PAL.acc2,name=(...n)=>names?names.push(n):placeName(ctx,...n);let caption=()=>{};
      // orbits
      for(let p=0;p<NP;p++){let pv=null;for(let i=0;i<=120;i++){const q=P(cam,...orbit(i/120*2*Math.PI,p*2*Math.PI/NP));if(pv&&!occl(q)&&!occl(pv)){ctx.strokeStyle=C(fg,q.z>0?.04:.08);ctx.beginPath();ctx.moveTo(pv.x,pv.y);ctx.lineTo(q.x,q.y);ctx.stroke();}pv=q;}}
      const sq=sp.map(o=>P(cam,...o));
      // faint mesh
      for(const [a,b,s] of links){const A=sq[a],B=sq[b];if(occl(A)||occl(B))continue;ctx.strokeStyle=C(acc,(PAL.day?.26:.14)*s);ctx.beginPath();ctx.moveTo(A.x,A.y);ctx.lineTo(B.x,B.y);ctx.stroke();}
      // satellites with short trails
      sats.forEach((s,i)=>{const q=sq[i];if(occl(q))return;const u=s.u0+NM*t;let pv=q;
        for(let j=1;j<=6;j++){const qq=P(cam,...orbit(u-j*.03,s.Om));if(occl(qq))break;ctx.strokeStyle=C(fg,.35*(1-j/7));ctx.beginPath();ctx.moveTo(pv.x,pv.y);ctx.lineTo(qq.x,qq.y);ctx.stroke();pv=qq;}
        const a=q.z>0?.55:1,k=Math.min(1,cam.s/150),bar=(c,w,h)=>{ctx.fillStyle=C(c,a);ctx.fillRect(q.x-w*k/2,q.y-h*k/2,w*k,h*k);};
        if(PAL.day){bar(PAL.rim,12.4,4);bar(PAL.rim,5,6);}bar(PAL.wing,11,2.6);bar(PAL.body,3.6,4.6);});   // two wings and a body, by day with a dark edge
      // cities
      for(const c of cities){if(!sight(c.v))continue;const q=P(cam,...c.v);ctx.fillStyle=C(fg,.75);ctx.beginPath();ctx.arc(q.x,q.y,1.8,0,Math.PI*2);ctx.fill();}
      // routed data
      if(route){
        const age=t-routeT,fade=STILL?1:Math.min(1,age*2,(6.5-age)*2,routeSight());
        const pts=[P(cam,...route.a.v),...route.path.map(i=>sq[i]),P(cam,...route.b.v)],oa=1-(t-route.oldT)/.9;
        if(route.old&&oa>0){const po=[pts[0],...route.old.map(i=>sq[i]),pts[pts.length-1]];ctx.lineWidth=1.6;ctx.beginPath();po.forEach((q,i)=>i?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y));ctx.strokeStyle=C(acc,.5*oa*fade);ctx.stroke();ctx.lineWidth=1;}
        for(const [lw,al] of [[5,.16],[1.6,.95]]){ctx.lineWidth=lw;ctx.beginPath();pts.forEach((q,i)=>i?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y));ctx.strokeStyle=C(acc,al*fade);ctx.stroke();}
        ctx.lineWidth=1;
        for(const [q,s] of [[pts[0],pts[1]],[pts[pts.length-1],pts[pts.length-2]]]){ctx.fillStyle=C(acc2,.16*fade);ctx.beginPath();ctx.moveTo(s.x,s.y);ctx.lineTo(q.x-8,q.y+3);ctx.lineTo(q.x+8,q.y+3);ctx.closePath();ctx.fill();}
        const seg=[];let tot=0;for(let i=1;i<pts.length;i++){const l=Math.hypot(pts[i].x-pts[i-1].x,pts[i].y-pts[i-1].y);seg.push(l);tot+=l;}
        const at=d0=>{let d=Math.max(0,Math.min(tot-.01,d0)),i=0;while(i<seg.length-1&&d>seg[i]){d-=seg[i];i++;}const f=seg[i]?d/seg[i]:0,A=pts[i],B=pts[i+1];return {x:A.x+(B.x-A.x)*f,y:A.y+(B.y-A.y)*f,i,f};};
        let lead=0;
        for(let m=0;m<3;m++){const d=((age*.28+m/3)%1)*tot,p=at(d);if(m===0)lead=p.i;
          for(let k=7;k>=1;k--){const pk=at(d-k*5);ctx.fillStyle=C(acc,fade*(1-k/8)*.6);ctx.beginPath();ctx.arc(pk.x,pk.y,2.4*(1-k/10),0,Math.PI*2);ctx.fill();}
          ctx.fillStyle=C(WH,fade);ctx.beginPath();ctx.arc(p.x,p.y,2.4,0,Math.PI*2);ctx.fill();
          const near=p.f>.5?pts[p.i+1]:pts[p.i],fl=Math.pow(Math.abs(p.f-.5)*2,6);if(fl>.05){ctx.strokeStyle=C(acc,fl*fade);ctx.beginPath();ctx.arc(near.x,near.y,6,0,Math.PI*2);ctx.stroke();}}
        for(const [c,q] of [[route.a,pts[0]],[route.b,pts[pts.length-1]]]){const pr=(t*.9)%1;ctx.strokeStyle=C(acc2,(1-pr)*fade);ctx.beginPath();ctx.arc(q.x,q.y,3+pr*12,0,Math.PI*2);ctx.stroke();
          ctx.fillStyle=C(acc2,fade);ctx.beginPath();ctx.arc(q.x,q.y,3,0,Math.PI*2);ctx.fill();name(c.n,q.x+8,q.y-8,.95*fade);}
        caption=()=>steps(ctx,['uplink','inter-satellite hops','downlink'],lead===0?0:lead>=seg.length-1?2:1,`${route.a.n} → ${route.b.n}   ·   ${count(route.path.length-1,'hop')} through the constellation`,w);
      }
      // localization: the user terminal cooperates, so each satellite measures its range to it (round-trip time); each range is a circle on the ground
      if(loc){const age=t-loc.t0,fade=Math.max(0,Math.min(1,age*2,(LOCD-age)*2,sight(loc.v))),v=loc.v,tq=P(cam,...v),st=age<1.4?0:age<4.4?1:2;
        const err=.06*Math.exp(-Math.max(0,age-1.4)/1.1)+.0005;ctx.lineWidth=1;
        for(let m=0;m<3;m++){const pr=(age*.7+m/3)%1;ctx.strokeStyle=C(acc2,(1-pr)*.7*fade);sCirc(ctx,v,.01+pr*.13,48);ctx.stroke();}
        const vis=visSats(v,.17).slice(0,4).filter(i=>!occl(sq[i]));let n=0;
        vis.forEach((i,j)=>{const q=sq[i],on=Math.min(1,age/1.4)*fade;if(!rNoise.has(i))rNoise.set(i,randn());
          ctx.strokeStyle=C(acc2,.4*on);ctx.beginPath();ctx.moveTo(tq.x,tq.y);ctx.lineTo(q.x,q.y);ctx.stroke();
          // ranging exchange: the request goes up, the reply comes back down
          const pr=(t*.8+j*.27)%1,up=pr<.5,f=up?pr*2:2-pr*2;ctx.fillStyle=C(up?acc2:acc,on);ctx.beginPath();ctx.arc(tq.x+(q.x-tq.x)*f,tq.y+(q.y-tq.y)*f,1.9,0,TAU);ctx.fill();
          ctx.strokeStyle=C(acc,.9*on);ctx.beginPath();ctx.arc(q.x,q.y,5,0,TAU);ctx.stroke();
          if(age>1.4){const c=nrm(sp[i]),rho=Math.acos(Math.max(-1,Math.min(1,dot3(c,v))))+rNoise.get(i)*err,grow=sm((age-1.4-j*.35)/.9);
            if(grow>0){n++;ctx.strokeStyle=C(acc,.75*fade);ctx.lineWidth=1.3;sCirc(ctx,c,Math.max(.001,rho*grow),120);ctx.stroke();ctx.lineWidth=1;
              const sc=P(cam,...c);if(sc.z<0){ctx.fillStyle=C(acc,.7*fade);ctx.fillRect(sc.x-1.5,sc.y-1.5,3,3);}}}});
        let km=null;
        if(age>1.6&&n>0){const o=loc.off,e=nrm([0,1,2].map(d=>v[d]+(loc.e1[d]*o[0]+loc.e2[d]*o[1])*err*1.3)),eq=P(cam,...e),fa=Math.min(1,(age-1.6)*2)*fade;
          km=Math.acos(Math.min(1,dot3(e,v)))*ER;
          sCirc(ctx,e,Math.max(.015,2.2*err),48);ctx.fillStyle=C(acc,.12*fa);ctx.fill();ctx.strokeStyle=C(acc,.85*fa);ctx.stroke();
          ctx.strokeStyle=C(WH,fa);ctx.beginPath();ctx.moveTo(eq.x-5,eq.y);ctx.lineTo(eq.x+5,eq.y);ctx.moveTo(eq.x,eq.y-5);ctx.lineTo(eq.x,eq.y+5);ctx.stroke();}
        ctx.fillStyle=C(acc2,fade);ctx.beginPath();ctx.arc(tq.x,tq.y,3,0,TAU);ctx.fill();
        name(st<2?'user terminal':'terminal located',tq.x+10,tq.y-10,.95*fade);
        caption=()=>steps(ctx,['terminal transmits','ranging from satellites','position fix'],st,km===null?'a user terminal on the ground sends a ranging signal   ·   the satellites overhead reply':`${count(n,'satellite')} ranging   ·   each range is a circle on the ground   ·   position error ${km<10?km.toFixed(1):Math.round(km)} km`,w);
      }
      return caption;
    }
  };
}

/* ===================== 04 ISAC: city twin with volumetric beam + echoes ===================== */
function citySim(){
  const NB=6,PI_=1.5,SPAN=NB*PI_-.5,C30=.866,rnd=mulberry(21),blds=[];let s=1,cx=0,cy=0,hx=0,hy=0,hxT=0,hyT=0;
  for(let i=0;i<NB;i++)for(let j=0;j<NB;j++){const x0=i*PI_,y0=j*PI_,d=Math.hypot(i-2.5,j-2.5);
    for(let a=0;a<2;a++)for(let b=0;b<2;b++){if(rnd()<.2)continue;const h=Math.max(.2,.25+rnd()*(1.7-d*.28)),bd={x0:x0+a*.5+.05,y0:y0+b*.5+.05,x1:x0+a*.5+.45,y1:y0+b*.5+.45,h,win:[]};
      for(const face of [0,1])for(let c=0;c<2;c++)for(let r=0;r<Math.floor(h/.17);r++)if(rnd()<.28)bd.win.push([face,(c+.5)/2,(r+.55)*.17,rnd()]);blds.push(bd);}}
  let bs=blds[0],best=-9;for(const b of blds){const c=Math.hypot((b.x0+b.x1)/2-SPAN/2,(b.y0+b.y1)/2-SPAN/2),sc=b.h-.35*c;if(sc>best){best=sc;bs=b;}}bs.h+=.25;bs.win=[];
  const gx=(bs.x0+bs.x1)/2,gy=(bs.y0+bs.y1)/2,MZ=bs.h+.55;
  const lanes=[];for(let i=0;i<NB-1;i++)lanes.push(1.25+i*PI_);
  const cars=Array.from({length:12},(_,i)=>({ax:i%2,lane:lanes[(i*2+1)%lanes.length],p:rnd()*SPAN,v:(.45+rnd()*.6)*(rnd()<.5?-1:1),ue:i%4===0,inB:false,det:-9,rate:80+rnd()*120}));
  const echoes=[];
  // a drone flying a figure-eight above the rooftops
  const dr={det:-9,inB:false},DA=2.6,DW=.32;
  const droneAt=t=>{const th=t*DW,u=DA*Math.sin(th),v=DA*Math.sin(th)*Math.cos(th)*.8;return [SPAN/2+1+(u+v)/Math.SQRT2,SPAN/2+1+(v-u)/Math.SQRT2,2.55+.22*Math.sin(th*2+1)];};
  // height-dependent shear on hover: tall things lean, which reads as parallax
  const iso=(x,y,z)=>{const X=x-SPAN/2,Y=y-SPAN/2;return [cx+(X-Y)*C30*s+z*s*hx*.14,cy+(X+Y)*.5*s-z*s*(1-hy*.08)];};
  const carXY=c=>{const off=c.v>0?.1:-.1;return c.ax?[c.lane+off,c.p]:[c.p,c.lane-off];};
  const poly=(ctx,pts,fill,stroke)=>{ctx.beginPath();pts.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.closePath();if(fill){ctx.fillStyle=fill;ctx.fill();}if(stroke){ctx.strokeStyle=stroke;ctx.stroke();}};
  const wedge=(a0,BWk,R)=>{const p=[];for(let k=0;k<=16;k++){const a=a0-BWk/2+BWk*k/16;p.push([gx+R*Math.cos(a),gy+R*Math.sin(a)]);}return p;};
  let beam=0;const BW=.3,BR=5.2;
  // a leg is clear if no building (other than the reflecting one) blocks it
  const clear=(a,b,skip)=>{for(let k=1;k<12;k++){const f=k/12,x=a[0]+(b[0]-a[0])*f,y=a[1]+(b[1]-a[1])*f,z=a[2]+(b[2]-a[2])*f;
    for(const bb of blds){if(bb===skip||bb===bs)continue;if(x>bb.x0&&x<bb.x1&&y>bb.y0&&y<bb.y1&&z<bb.h)return false;}}return true;};
  // mirror the mast in each wall plane; where the line from the mirror image to the user crosses the wall is the bounce point
  function reflections(ux,uy){const m=[gx,gy,MZ],u=[ux,uy,.07],out=[];
    for(const b of blds){if(b===bs)continue;
      for(const [ax,pos,side,lo,hi] of [[0,b.x1,1,b.y0,b.y1],[0,b.x0,-1,b.y0,b.y1],[1,b.y1,1,b.x0,b.x1],[1,b.y0,-1,b.x0,b.x1]]){
        if((m[ax]-pos)*side<=0||(u[ax]-pos)*side<=0)continue;
        const mi=[...m];mi[ax]=2*pos-m[ax];const tt=(pos-mi[ax])/(u[ax]-mi[ax]);if(!(tt>0&&tt<1))continue;
        const o=1-ax,po=mi[o]+(u[o]-mi[o])*tt,pz=mi[2]+(u[2]-mi[2])*tt;if(po<lo||po>hi||pz<.02||pz>b.h)continue;
        const pt=[0,0,pz];pt[ax]=pos;pt[o]=po;out.push({p:pt,u,L:Math.hypot(pt[0]-m[0],pt[1]-m[1],pt[2]-m[2])+Math.hypot(u[0]-pt[0],u[1]-pt[1],u[2]-pt[2]),b});}}
    out.sort((a,b)=>a.L-b.L);const res=[];for(const r of out){if(res.length>=2)break;if(clear(m,r.p,r.b)&&clear(r.p,r.u,r.b))res.push(r);}return res;}
  function legend(ctx,acc,acc2,fg,w){
    ctx.font='700 11px Manrope, sans-serif';let x=20,y=28;
    const item=(sw,label)=>{const iw=18+ctx.measureText(label).width;if(x>20&&x+iw>w-20){x=20;y+=18;}ctx.save();sw(x+6,y-4);ctx.restore();x+=18;ctx.fillStyle=C(fg,.72);htext(ctx,label,x,y);x+=ctx.measureText(label).width+22;};
    item((a,b)=>{ctx.fillStyle=C(acc,.7);ctx.beginPath();ctx.moveTo(a-6,b+4);ctx.lineTo(a+6,b-2);ctx.lineTo(a+6,b+8);ctx.closePath();ctx.fill();},'sensing beam');
    item((a,b)=>{ctx.strokeStyle=C(acc,1);ctx.lineWidth=1.2;ctx.beginPath();ctx.ellipse(a,b+1,6,3,0,0,Math.PI*2);ctx.stroke();},'echo');
    item((a,b)=>{ctx.strokeStyle=C(acc,1);ctx.lineWidth=1.2;ctx.beginPath();ctx.moveTo(a-6,b+1);ctx.lineTo(a+5,b+1);ctx.stroke();ctx.beginPath();ctx.moveTo(a+2,b-2);ctx.lineTo(a+6,b+1);ctx.lineTo(a+2,b+4);ctx.stroke();},'predicted path');
    item((a,b)=>{ctx.fillStyle=C(acc2,1);ctx.beginPath();ctx.arc(a,b+1,3,0,Math.PI*2);ctx.fill();},'connected user');
    item((a,b)=>{ctx.strokeStyle=C(acc2,.85);ctx.lineWidth=1.2;ctx.beginPath();ctx.moveTo(a-6,b+5);ctx.lineTo(a,b-2);ctx.lineTo(a+6,b+5);ctx.stroke();ctx.fillStyle=C(acc2,1);ctx.beginPath();ctx.arc(a,b-2,2,0,Math.PI*2);ctx.fill();},'reflection');
    return y+20;
  }
  return {
    resize(w,h){const n=w<500;s=Math.min(h*.093,w*(n?.92:.8)/(2*SPAN*C30));cx=w*(n?.5:.56);cy=h*(n?.53:.475);},
    hover(x,y){hxT=x;hyT=y;},
    step(dt,t){beam=t*.7;hx+=(hxT-hx)*Math.min(1,dt*2.5);hy+=(hyT-hy)*Math.min(1,dt*2.5);
      for(let i=0;i<cars.length;i++){const c=cars[i];c.p+=c.v*dt;if(c.p>SPAN+.3)c.p=-.3;if(c.p<-.3)c.p=SPAN+.3;
        const [x,y]=carXY(c),ang=Math.atan2(y-gy,x-gx),d=Math.hypot(x-gx,y-gy),da=((ang-beam)%(2*Math.PI)+3*Math.PI)%(2*Math.PI)-Math.PI,inB=d<BR&&Math.abs(da)<BW/2;
        if(inB&&!c.inB){c.det=t;echoes.push({i,t0:t});}c.inB=inB;c.rate+=randn()*40*dt;c.rate=Math.max(40,Math.min(260,c.rate));if(!(t-(c.rt??-9)<.6)){c.rt=t;c.rs=Math.round(c.rate);}}
      {const [x,y]=droneAt(t),ang=Math.atan2(y-gy,x-gx),d=Math.hypot(x-gx,y-gy),da=((ang-beam)%(2*Math.PI)+3*Math.PI)%(2*Math.PI)-Math.PI,inB=d<BR+1&&Math.abs(da)<BW/2;
        if(inB&&!dr.inB){dr.det=t;echoes.push({i:-1,t0:t});}dr.inB=inB;}
      while(echoes.length&&t-echoes[0].t0>1.2)echoes.shift();},
    draw(ctx,w,h,t){
      const fg=PAL.fg,acc=PAL.acc,acc2=PAL.acc2;ctx.lineWidth=.7;
      poly(ctx,[iso(-.3,-.3,0),iso(SPAN+.3,-.3,0),iso(SPAN+.3,SPAN+.3,0),iso(-.3,SPAN+.3,0)],C(fg,.035),C(fg,.08));
      ctx.strokeStyle=C(fg,.1);for(const v of lanes){let a=iso(v,-.3,0),b=iso(v,SPAN+.3,0);ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();a=iso(-.3,v,0);b=iso(SPAN+.3,v,0);ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();}
      // range rings around the mast
      ctx.strokeStyle=C(acc,.08);for(const R of [1.7,3.4,BR]){ctx.beginPath();for(let k=0;k<=64;k++){const a=k/64*Math.PI*2,p=iso(gx+R*Math.cos(a),gy+R*Math.sin(a),0);k?ctx.lineTo(...p):ctx.moveTo(...p);}ctx.stroke();}
      // radar-style afterglow behind the sweep
      const g0=iso(gx,gy,0);
      for(let k=6;k>=1;k--){const pts=wedge(beam-k*BW*.9,BW*.9,BR);poly(ctx,[g0,...pts.map(p=>iso(p[0],p[1],0))],C(acc,.045*(1-k/7)),null);}
      const arc=wedge(beam,BW,BR),am=iso(gx+BR*Math.cos(beam),gy+BR*Math.sin(beam),0);
      let gr=ctx.createLinearGradient(g0[0],g0[1],am[0],am[1]);gr.addColorStop(0,C(acc,.32));gr.addColorStop(1,C(acc,.04));
      poly(ctx,[g0,...arc.map(p=>iso(p[0],p[1],0))],gr,null);
      const cTop=PAL.day?mix(BG,fg,.04):mix(BG,fg,.2),cX=PAL.day?mix(BG,fg,.14):mix(BG,fg,.11),cY=PAL.day?mix(BG,fg,.23):mix(BG,fg,.065),edge=C(fg,.16),win=PAL.day?[86,128,178]:mix(fg,acc,.45);
      const items=blds.map(b=>({k:(b.x0+b.x1+b.y0+b.y1)/2,b})).concat(cars.map(c=>{const [x,y]=carXY(c);return {k:x+y+.01,c};}));items.sort((a,b)=>a.k-b.k);
      for(const it of items){
        if(it.b){const {x0,y0,x1,y1,h}=it.b;
          poly(ctx,[iso(x1,y0,0),iso(x1,y1,0),iso(x1,y1,h),iso(x1,y0,h)],C(cX,1),edge);
          poly(ctx,[iso(x0,y1,0),iso(x1,y1,0),iso(x1,y1,h),iso(x0,y1,h)],C(cY,1),edge);
          poly(ctx,[iso(x0,y0,h),iso(x1,y0,h),iso(x1,y1,h),iso(x0,y1,h)],C(cTop,1),edge);
          for(const [f,u,z,ph] of it.b.win){const p=f===0?iso(x1,y0+(y1-y0)*u,z):iso(x0+(x1-x0)*u,y1,z),fl=.55+.35*Math.sin(t*.6+ph*40);ctx.fillStyle=C(win,fl);ctx.fillRect(p[0]-.9,p[1]-.9,1.8,1.8);}
        }else{const c=it.c,[x,y]=carXY(c),L=.15,Wd=.07,d=c.ax?[[-Wd,-L],[Wd,-L],[Wd,L],[-Wd,L]]:[[-L,-Wd],[L,-Wd],[L,Wd],[-L,Wd]];
          poly(ctx,d.map(([a,b])=>iso(x+a,y+b,.07)),C(c.ue?acc2:fg,.95),null);}
      }
      // beam volume drawn over buildings so it never hides
      const m0=iso(gx,gy,bs.h),m1=iso(gx,gy,MZ);
      gr=ctx.createLinearGradient(m1[0],m1[1],am[0],am[1]);gr.addColorStop(0,C(acc,.28));gr.addColorStop(1,C(acc,.04));
      poly(ctx,[m1,...arc.map(p=>iso(p[0],p[1],0))],gr,null);
      const e0=iso(...arc[0],0),e1=iso(...arc[arc.length-1],0);
      ctx.strokeStyle=C(acc,.35);ctx.beginPath();ctx.moveTo(...m1);ctx.lineTo(...e0);ctx.moveTo(...m1);ctx.lineTo(...e1);ctx.stroke();
      ctx.strokeStyle=C(fg,.9);ctx.lineWidth=1.4;ctx.beginPath();ctx.moveTo(...m0);ctx.lineTo(...m1);ctx.stroke();ctx.lineWidth=1;
      ctx.globalCompositeOperation=LIGHTER();const mg=ctx.createRadialGradient(m1[0],m1[1],0,m1[0],m1[1],14);mg.addColorStop(0,C(acc,.6));mg.addColorStop(1,C(acc,0));ctx.fillStyle=mg;ctx.beginPath();ctx.arc(m1[0],m1[1],14,0,Math.PI*2);ctx.fill();ctx.globalCompositeOperation='source-over';
      ctx.fillStyle=C(acc,1);ctx.beginPath();ctx.arc(m1[0],m1[1],3,0,Math.PI*2);ctx.fill();
      // multipath: mast → wall → connected user, with a bright bounce point
      const refl=[];for(const c of cars){if(!c.ue)continue;const [ux,uy]=carXY(c);for(const r of reflections(ux,uy))refl.push(r);}
      for(const r of refl){const b=iso(r.p[0],r.p[1],r.p[2]),uq=iso(r.u[0],r.u[1],.07),pl=.5+.5*Math.sin(t*5+r.p[0]*3);
        ctx.strokeStyle=C(acc2,.75);ctx.lineWidth=1.4;ctx.beginPath();ctx.moveTo(...m1);ctx.lineTo(...b);ctx.lineTo(...uq);ctx.stroke();ctx.lineWidth=1;
        const l1=Math.hypot(b[0]-m1[0],b[1]-m1[1]),l2=Math.hypot(uq[0]-b[0],uq[1]-b[1]),f=((t*.6+r.L*.37)%1)*(l1+l2),pk=f<l1?[m1[0]+(b[0]-m1[0])*f/l1,m1[1]+(b[1]-m1[1])*f/l1]:[b[0]+(uq[0]-b[0])*(f-l1)/l2,b[1]+(uq[1]-b[1])*(f-l1)/l2];
        ctx.fillStyle=C(acc2,.9);ctx.beginPath();ctx.arc(pk[0],pk[1],1.6,0,Math.PI*2);ctx.fill();
        ctx.globalCompositeOperation=LIGHTER();const rg=ctx.createRadialGradient(b[0],b[1],0,b[0],b[1],10);rg.addColorStop(0,C(acc2,.7));rg.addColorStop(1,C(acc2,0));ctx.fillStyle=rg;ctx.beginPath();ctx.arc(b[0],b[1],10,0,Math.PI*2);ctx.fill();ctx.globalCompositeOperation='source-over';
        ctx.fillStyle=C(mix(acc2,WH,.5),.95);ctx.beginPath();ctx.arc(b[0],b[1],2.4,0,Math.PI*2);ctx.fill();
        ctx.strokeStyle=C(acc2,.55*pl);ctx.beginPath();ctx.arc(b[0],b[1],4+3*pl,0,Math.PI*2);ctx.stroke();}
      // echoes: ring at car + pulse back to mast
      for(const e of echoes){const q=e.i<0?iso(...droneAt(t)):iso(...carXY(cars[e.i]),.07),u=(t-e.t0)/1.2;
        ctx.strokeStyle=C(acc,1-u);ctx.beginPath();ctx.ellipse(q[0],q[1],4+u*18,(4+u*18)*.5,0,0,Math.PI*2);ctx.stroke();
        const f=Math.min(1,u*1.6),px=q[0]+(m1[0]-q[0])*f,py=q[1]+(m1[1]-q[1])*f;
        ctx.globalCompositeOperation=LIGHTER();ctx.fillStyle=C(acc,.35*(1-u));ctx.beginPath();ctx.arc(px,py,5,0,Math.PI*2);ctx.fill();ctx.globalCompositeOperation='source-over';
        ctx.fillStyle=C(fg,1-u*.6);ctx.beginPath();ctx.arc(px,py,2,0,Math.PI*2);ctx.fill();}
      ctx.font=FONT;let nTrack=0,nUe=0,rateSum=0;const placed=[],labs=[];
      for(const c of cars){const [x,y]=carXY(c),q=iso(x,y,.07);
        if(c.ue){nUe++;rateSum+=c.rs??c.rate;const mx=(m1[0]+q[0])/2,my=Math.min(m1[1],q[1])-34;ctx.strokeStyle=C(acc2,.6);ctx.beginPath();ctx.moveTo(...m1);ctx.quadraticCurveTo(mx,my,q[0],q[1]);ctx.stroke();
          for(let j=0;j<2;j++){const f=(t*.8+j/2+c.lane*.2)%1,bx=(1-f)**2*m1[0]+2*(1-f)*f*mx+f*f*q[0],by=(1-f)**2*m1[1]+2*(1-f)*f*my+f*f*q[1];ctx.fillStyle=C(acc2,1);ctx.beginPath();ctx.arc(bx,by,2,0,Math.PI*2);ctx.fill();}}
        const age=t-c.det;if(age<2.6){nTrack++;const a=Math.min(1,(2.6-age)/.8),S=8;
          // predicted trajectory: arrow + ghost positions ahead of the car
          const sg=Math.sign(c.v),dir=c.ax?[0,sg]:[sg,0],LEN=1.5,pe=iso(x+dir[0]*LEN,y+dir[1]*LEN,.07),pb=iso(x+dir[0]*(LEN-.25),y+dir[1]*(LEN-.25),.07);
          ctx.strokeStyle=C(acc,.75*a);ctx.lineWidth=1.1;ctx.beginPath();ctx.moveTo(...iso(x+dir[0]*.25,y+dir[1]*.25,.07));ctx.lineTo(...pe);ctx.stroke();
          const ux=pe[0]-pb[0],uy=pe[1]-pb[1],un=Math.hypot(ux,uy)||1,nx=-uy/un,ny=ux/un;ctx.fillStyle=C(acc,.85*a);ctx.beginPath();ctx.moveTo(...pe);ctx.lineTo(pb[0]+nx*3.5,pb[1]+ny*3.5);ctx.lineTo(pb[0]-nx*3.5,pb[1]-ny*3.5);ctx.closePath();ctx.fill();
          for(let k=1;k<=3;k++){const gpt=iso(x+dir[0]*LEN*k/3.4,y+dir[1]*LEN*k/3.4,.07);ctx.strokeStyle=C(acc,a*(.6-k*.14));ctx.beginPath();ctx.arc(gpt[0],gpt[1],2.6,0,Math.PI*2);ctx.stroke();}
          ctx.lineWidth=1;ctx.strokeStyle=C(acc,a);ctx.beginPath();
          for(const [ox,oy] of [[-1,-1],[1,-1],[1,1],[-1,1]]){ctx.moveTo(q[0]+ox*S,q[1]+oy*S-oy*4);ctx.lineTo(q[0]+ox*S,q[1]+oy*S);ctx.lineTo(q[0]+ox*S-ox*4,q[1]+oy*S);}ctx.stroke();
          labs.push({o:c,txt:c.ue?`user · ${c.rs??Math.round(c.rate)} Mb/s`:`car · ${Math.round(Math.abs(c.v)*28)} km/h`,q,S,a:a*sm(age/.35),det:c.det});}}
      // the drone: ground shadow, altitude line, rotors; the beam tracks it like the cars
      {const [x,y,z]=droneAt(t),q=iso(x,y,z),g=iso(x,y,0),age=t-dr.det,TA=Math.PI*2,tr=age<2.6,a=tr?Math.min(1,(2.6-age)/.8):0,body=tr?mix(fg,acc,.5):fg;
        ctx.fillStyle=C(fg,.16);ctx.beginPath();ctx.ellipse(g[0],g[1],9,4.5,0,0,TA);ctx.fill();
        ctx.strokeStyle=C(fg,.32);ctx.beginPath();ctx.moveTo(...g);ctx.lineTo(...q);ctx.stroke();
        for(const [ox,oy] of [[.24,0],[-.24,0],[0,.24],[0,-.24]]){const r=iso(x+ox,y+oy,z);ctx.strokeStyle=C(body,.85);ctx.lineWidth=1.2;ctx.beginPath();ctx.moveTo(...q);ctx.lineTo(...r);ctx.stroke();ctx.lineWidth=1;
          ctx.fillStyle=C(fg,.14);ctx.beginPath();ctx.ellipse(r[0],r[1],6.5,3.2,0,0,TA);ctx.fill();ctx.strokeStyle=C(fg,.6);ctx.stroke();
          const sp=t*40+ox*9+oy*5;ctx.strokeStyle=C(fg,.85);ctx.beginPath();ctx.moveTo(r[0]-Math.cos(sp)*6.5,r[1]-Math.sin(sp)*3.2);ctx.lineTo(r[0]+Math.cos(sp)*6.5,r[1]+Math.sin(sp)*3.2);ctx.stroke();}
        ctx.fillStyle=C(body,1);ctx.fillRect(q[0]-3.5,q[1]-2.5,7,5);ctx.fillStyle=C(acc2,.6+.4*Math.sin(t*6));ctx.fillRect(q[0]-.8,q[1]+2,1.6,1.6);
        if(tr){nTrack++;
          // predicted path: where the drone will be over the next two seconds
          ctx.strokeStyle=C(acc,.75*a);ctx.lineWidth=1.1;ctx.beginPath();for(let k=1;k<=12;k++){const p=iso(...droneAt(t+k*.16));k>1?ctx.lineTo(...p):ctx.moveTo(...p);}ctx.stroke();ctx.lineWidth=1;
          for(let k=1;k<=3;k++){const p=iso(...droneAt(t+k*.6));ctx.strokeStyle=C(acc,a*(.6-k*.14));ctx.beginPath();ctx.arc(p[0],p[1],2.6,0,TA);ctx.stroke();}
          const S=10;ctx.strokeStyle=C(acc,a);ctx.beginPath();for(const [ox,oy] of [[-1,-1],[1,-1],[1,1],[-1,1]]){ctx.moveTo(q[0]+ox*S,q[1]+oy*S-oy*4);ctx.lineTo(q[0]+ox*S,q[1]+oy*S);ctx.lineTo(q[0]+ox*S-ox*4,q[1]+oy*S);}ctx.stroke();
          const p1=droneAt(t+.05);if(!(t-(dr.kt??-9)<.5)){dr.kt=t;dr.ks=Math.round(Math.hypot(p1[0]-x,p1[1]-y,p1[2]-z)/.05*28);dr.zs=Math.round(z*48);}
          labs.push({o:dr,txt:`drone · ${dr.ks} km/h · ${dr.zs} m`,q,S,a:a*sm(age/.35),det:dr.det});}}
      // labels: at most three, newest first; each tries a few spots around its target and keeps its spot while it stays free
      labs.sort((a,b)=>b.det-a.det);ctx.font=FONT;
      for(const L of labs.slice(0,3)){const lw=ctx.measureText(L.txt).width,S=L.S,cs=[[S+4,-S+2],[S+4,S+10],[-S-4-lw,-S+2],[-S-4-lw,S+10],[-lw/2,-S-7]];
        const free=([dx,dy])=>{const x=L.q[0]+dx,y=L.q[1]+dy;return x>4&&x+lw<w-4&&y>(w<500?112:66)&&y<h-8&&!placed.some(r=>x<r[0]+r[2]+3&&x+lw+3>r[0]&&y-10<r[1]+14&&y+4>r[1]);};
        let k=L.o.lc!=null&&free(cs[L.o.lc])?L.o.lc:cs.findIndex(free);if(k<0)k=0;L.o.lc=k;const x=L.q[0]+cs[k][0],y=L.q[1]+cs[k][1];placed.push([x,y-10,lw,14]);
        ctx.fillStyle=C(fg,.92*L.a);htext(ctx,L.txt,x,y);}
      const ly=legend(ctx,acc,acc2,fg,w);ctx.font='600 11px Manrope, sans-serif';ctx.fillStyle=C(fg,.6);
      wrapText(ctx,`one waveform · ${count(nTrack,'target')} tracked · ${count(nUe,'user')} served at ${Math.round(rateSum/Math.max(1,nUe))} Mb/s avg · ${count(refl.length,'reflected path')}`,20,ly,w-40,16);
    }
  };
}

/* ===================== 01 AI/ML: shaded loss landscape ===================== */
function lossSim(){
  const cam={yaw:.6,pitch:.6,f:12,cx:0,cy:0,s:1};let extraYaw=0,pitchT=.6,hx=0,hy=0,hxT=0,hyT=0;
  const f=(x,y)=>.07*(x*x+y*y)-.95*Math.exp(-((x-1.2)**2+(y+.8)**2)/.8)-.6*Math.exp(-((x+1.4)**2+(y-1.1)**2)/.6)-.45*Math.exp(-((x+.3)**2+(y+1.9)**2)/.45)+.1*Math.sin(1.7*x)*Math.cos(1.3*y);
  const HS=.9,G=34,D=3,grad=(x,y)=>{const e=1e-3;return [(f(x+e,y)-f(x-e,y))/(2*e),(f(x,y+e)-f(x,y-e))/(2*e)];};
  const gx=[],hv=[];let fmin=9,fmax=-9;for(let i=0;i<=G;i++)gx.push(-D+2*D*i/G);
  for(let i=0;i<=G;i++){hv.push([]);for(let j=0;j<=G;j++){const v=f(gx[i],gx[j]);hv[i].push(v);fmin=Math.min(fmin,v);fmax=Math.max(fmax,v);}}
  {let px=1.2,py=-.8;for(let k=0;k<4000;k++){const [a,b]=grad(px,py);px-=.05*a;py-=.05*b;}fmin=Math.min(fmin,f(px,py));}
  const Ld=(()=>{const v=[-.5,1,-.35],n=Math.hypot(...v);return v.map(x=>x/n);})();
  const quads=[];for(let i=0;i<G;i++)for(let j=0;j<G;j++){const xc=(gx[i]+gx[i+1])/2,yc=(gx[j]+gx[j+1])/2,[a,b]=grad(xc,yc),n=[-a*HS,1,-b*HS],nn=Math.hypot(...n);
    quads.push({i,j,sh:Math.max(0,(n[0]*Ld[0]+n[1]*Ld[1]+n[2]*Ld[2])/nn),hh:((hv[i][j]+hv[i+1][j]+hv[i+1][j+1]+hv[i][j+1])/4-fmin)/(fmax-fmin)});}
  // contour lines on the surface (marching squares, computed once)
  const NLV=10,segs=Array.from({length:NLV},()=>[]);
  for(let l=0;l<NLV;l++){const L=fmin+(fmax-fmin)*Math.pow((l+.6)/NLV,1.4);
    for(let i=0;i<G;i++)for(let j=0;j<G;j++){const a=hv[i][j],b=hv[i+1][j],c=hv[i+1][j+1],d=hv[i][j+1],idx=(a>L?8:0)|(b>L?4:0)|(c>L?2:0)|(d>L?1:0);if(idx===0||idx===15)continue;
      const x0=gx[i],x1=gx[i+1],y0=gx[j],y1=gx[j+1],T=[x0+(x1-x0)*(L-a)/(b-a),y0],Rr=[x1,y0+(y1-y0)*(L-b)/(c-b)],B=[x0+(x1-x0)*(L-d)/(c-d),y1],Lf=[x0,y0+(y1-y0)*(L-a)/(d-a)],
        add=(p,q)=>segs[l].push([p[0],p[1],q[0],q[1],L]);
      switch(idx){case 1:case 14:add(Lf,B);break;case 2:case 13:add(B,Rr);break;case 3:case 12:add(Lf,Rr);break;case 4:case 11:add(T,Rr);break;
        case 5:add(Lf,T);add(B,Rr);break;case 6:case 9:add(T,B);break;case 7:case 8:add(Lf,T);break;case 10:add(T,Rr);add(Lf,B);break;}}}
  const opts=[{name:'SGD'},{name:'momentum'},{name:'Adam'}];let tStart=-99;
  function adv(o){const [a,b]=grad(o.x,o.y);
    if(o.name==='SGD'){o.x-=.05*a+(Math.random()-.5)*.012;o.y-=.05*b+(Math.random()-.5)*.012;}
    else if(o.name==='momentum'){o.vx=.93*o.vx-.01*a;o.vy=.93*o.vy-.01*b;o.x+=o.vx;o.y+=o.vy;}
    else{o.k++;const b1=.9,b2=.999,lr=.018;o.mx=b1*o.mx+(1-b1)*a;o.my=b1*o.my+(1-b1)*b;o.sx=b2*o.sx+(1-b2)*a*a;o.sy=b2*o.sy+(1-b2)*b*b;const c1=1-b1**o.k,c2=1-b2**o.k;
      o.x-=lr*(o.mx/c1)/(Math.sqrt(o.sx/c2)+1e-8);o.y-=lr*(o.my/c1)/(Math.sqrt(o.sy/c2)+1e-8);}
    o.x=Math.max(-D,Math.min(D,o.x));o.y=Math.max(-D,Math.min(D,o.y));}
  const fresh=(name,a)=>({name,x:2.7*Math.cos(a),y:2.7*Math.sin(a),vx:0,vy:0,mx:0,my:0,sx:0,sy:0,k:0,trail:[],ex:0,ey:0});
  // pick a start where the optimizers end in different valleys, so the comparison tells a story
  function reset(t){tStart=t;let pick=null;
    for(let tr=0;tr<40;tr++){const a0=Math.random()*Math.PI*2,sim=opts.map((o,i)=>fresh(o.name,a0+(i-1)*.55));for(let n=0;n<700;n++)sim.forEach(adv);
      let distinct=0;for(let i=0;i<3;i++)for(let j=i+1;j<3;j++)if(Math.hypot(sim[i].x-sim[j].x,sim[i].y-sim[j].y)>.6)distinct++;
      if(distinct>=2){pick=a0;break;}if(pick===null&&distinct>=1)pick=a0;}
    if(pick===null)pick=Math.random()*Math.PI*2;
    opts.forEach((o,i)=>Object.assign(o,fresh(o.name,pick+(i-1)*.55)));}
  // the camera: a slow turn, plus the drag and the mouse
  function turn(dt,t){hx+=(hxT-hx)*Math.min(1,dt*2.5);hy+=(hyT-hy)*Math.min(1,dt*2.5);cam.yaw=.6+t*.07+extraYaw+hx*.25;cam.pitch+=(pitchT+hy*.12-cam.pitch)*Math.min(1,dt*5);}
  return {
    resize(w,h){const n=w<500;cam.cx=w*(n?.5:.56);cam.cy=h*.5;cam.s=Math.min(w*(n?.11:.085),h*.17);},
    hover(x,y){hxT=x;hyT=y;},
    drag(dx,dy){extraYaw+=dx*.008;pitchT=Math.max(.2,Math.min(1.3,pitchT+dy*.005));},
    turned(t){turn(1,t);},   // a still landscape was dragged
    step(dt,t){if(t-tStart>11)reset(t);turn(dt,t);
      for(const o of opts){const px=o.x,py=o.y;adv(o);o.ex=.95*o.ex+.05*(o.x-px);o.ey=.95*o.ey+.05*(o.y-py);const L=o.trail[o.trail.length-1];if(!L||Math.hypot(o.x-L[0],o.y-L[1])>.012)o.trail.push([o.x,o.y]);if(o.trail.length>700)o.trail.shift();}},
    draw(ctx,w,h,t){
      const fg=PAL.fg,acc=PAL.acc,acc2=PAL.acc2,slate=[34,44,82],cols=[fg,acc,mix(acc2,fg,.3)],names=PAL.day?[fg,PAL.accInk,PAL.acc2Ink]:cols;
      const V=[];for(let i=0;i<=G;i++){V.push([]);for(let j=0;j<=G;j++)V[i].push(P(cam,gx[i],hv[i][j]*HS,gx[j]));}
      const order=quads.map(q=>({q,z:(V[q.i][q.j].z+V[q.i+1][q.j].z+V[q.i+1][q.j+1].z+V[q.i][q.j+1].z)/4})).sort((a,b)=>b.z-a.z);
      ctx.lineWidth=.5;
      for(const {q} of order){const hh=q.hh,base=hh<.3?mix(acc,acc2,hh/.3):mix(acc2,slate,Math.min(1,(hh-.3)/.45)),col=surf(base,q.sh,.25);
        const a=V[q.i][q.j],b=V[q.i+1][q.j],c=V[q.i+1][q.j+1],d=V[q.i][q.j+1];
        ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.lineTo(c.x,c.y);ctx.lineTo(d.x,d.y);ctx.closePath();ctx.fillStyle=C(col,1);ctx.fill();ctx.strokeStyle=C(fg,.05);ctx.stroke();}
      // topographic contours on the surface
      ctx.lineWidth=1;
      segs.forEach((S,l)=>{ctx.beginPath();for(const s of S){const p=P(cam,s[0],s[4]*HS+.006,s[1]),q=P(cam,s[2],s[4]*HS+.006,s[3]);ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);}
        ctx.strokeStyle=l<3?C(mix(acc,WH,.3),.55):C(fg,.16);ctx.stroke();});
      const pt=(x,y)=>P(cam,x,f(x,y)*HS+.04,y),age=t-tStart,fa=sm(age/.6)*(1-sm((age-10.3)/.6)),qs=opts.map(o=>pt(o.x,o.y));
      opts.forEach((o,i)=>{const n=o.trail?o.trail.length:0;if(n<2)return;const col=cols[i],CH=10;
        for(let c=0;c<CH;c++){const s0=Math.floor((n-1)*c/CH),s1=Math.floor((n-1)*(c+1)/CH),al=.35+.65*(c+1)/CH;
          for(const [lw,aa] of [[6,.14],[1.8,1]]){ctx.lineWidth=lw;ctx.strokeStyle=C(col,aa*al*fa);ctx.beginPath();for(let j=s0;j<=s1;j++){const q=pt(o.trail[j][0],o.trail[j][1]);j===s0?ctx.moveTo(q.x,q.y):ctx.lineTo(q.x,q.y);}ctx.stroke();}}
        const q=qs[i];
        ctx.globalCompositeOperation=LIGHTER();const g=ctx.createRadialGradient(q.x,q.y,0,q.x,q.y,18);g.addColorStop(0,C(col,.3*fa));g.addColorStop(1,C(col,0));ctx.fillStyle=g;ctx.beginPath();ctx.arc(q.x,q.y,18,0,Math.PI*2);ctx.fill();ctx.globalCompositeOperation='source-over';
        ctx.fillStyle=C(col,fa);ctx.beginPath();ctx.arc(q.x,q.y,4,0,Math.PI*2);ctx.fill();ctx.strokeStyle=C(BG,fa);ctx.lineWidth=1.2;ctx.stroke();});
      // names: each tries a few spots around its optimizer, keeps its spot while it stays free, and glides when it has to move
      ctx.font='700 11px Manrope, sans-serif';const placed=[],glide=STILL?1:.18;
      opts.forEach((o,i)=>{const q=qs[i],tw=ctx.measureText(o.name).width,cs=[[9,-8],[9,16],[-9-tw,-8],[-9-tw,16],[-tw/2,-14],[-tw/2,24]];
        const free=([dx,dy])=>{const x=q.x+dx,y=q.y+dy-10;return !placed.some(r=>x<r[0]+r[2]+4&&x+tw+4>r[0]&&y<r[1]+r[3]&&y+13>r[1])&&!qs.some((p,j)=>j!==i&&p.x>x-6&&p.x<x+tw+6&&p.y>y-6&&p.y<y+19);};
        let k=o.lc!=null&&free(cs[o.lc])?o.lc:cs.findIndex(free);if(k<0)k=o.lc??0;o.lc=k;if(o.lx==null){o.lx=cs[k][0];o.ly=cs[k][1];}
        o.lx+=(cs[k][0]-o.lx)*glide;o.ly+=(cs[k][1]-o.ly)*glide;placed.push([q.x+cs[k][0],q.y+cs[k][1]-10,tw,13]);ctx.fillStyle=C(names[i],fa);htext(ctx,o.name,q.x+o.lx,q.y+o.ly);});
      ctx.lineWidth=1;
      steps(ctx,['start','descend','converge'],age<.8?0:opts.every(o=>Math.hypot(o.ex,o.ey)<.002)?2:1,'loss above global minimum   '+opts.map(o=>`${o.name} ${Math.max(0,f(o.x,o.y)-fmin).toFixed(2)}`).join('   ·   '),w);
    }
  };
}

/* ===================== 03 PHY-A: OFDM channel estimation ===================== */
function ofdmSim(){
  const cam={yaw:.55,pitch:.6,f:10,cx:0,cy:0,s:1};let hx=0,hy=0,hxT=0,hyT=0;
  const NF=24,NT=14,FX=i=>-2.3+4.6*i/(NF-1),TZ=j=>-1.25+2.5*j/(NT-1),HS=1,D=.085;
  const PF=[0,4,8,12,16,20,23],PT=[2,11],isP=(i,j)=>PT.includes(j)&&PF.includes(i),CYC=10;
  const Ld=(()=>{const v=[-.45,1,-.3],n=Math.hypot(...v);return v.map(x=>x/n);})();
  let cyc=-1,H,I,L,meas,tv,qs,nI=0,nL=0,kmh=30;const SPD=[30,90,160];
  // Doppler: the faster the user moves, the faster the channel changes along the time axis (pilots sit on symbols 2 and 11 only)
  const trueH=(i,j,T)=>{const f=FX(i),z=TZ(j),k=.6+kmh/45;return .62+.3*Math.sin(1.25*f+.9+T)*Math.cos(.55*f-.4+T*.3)+.12*Math.sin(2.9*f+1.7+T*1.3)+(.06+kmh/1100)*Math.sin(2*k*z+1.1*f+T*2)+.04*Math.cos(1.4*z+T);};
  const grid=fn=>{const a=[];for(let i=0;i<NF;i++){a.push([]);for(let j=0;j<NT;j++)a[i].push(fn(i,j));}return a;};
  function build(T){
    H=grid((i,j)=>trueH(i,j,T));meas={};for(const i of PF)for(const j of PT)meas[i+','+j]=H[i][j]+randn()*.07;
    const row=j=>{const r=[];for(let i=0;i<NF;i++){let a=0;while(a<PF.length-1&&PF[a+1]<i)a++;const i0=PF[a],i1=PF[Math.min(a+1,PF.length-1)],u=i1===i0?0:Math.max(0,Math.min(1,(i-i0)/(i1-i0)));r.push(meas[i0+','+j]+(meas[i1+','+j]-meas[i0+','+j])*u);}return r;};
    const r0=row(PT[0]),r1=row(PT[1]);
    I=grid((i,j)=>{const u=Math.max(0,Math.min(1,(j-PT[0])/(PT[1]-PT[0])));return r0[i]+(r1[i]-r0[i])*u;});
    L=grid((i,j)=>H[i][j]+randn()*(.022+kmh/9000));tv=grid(()=>Math.random());qs=grid(()=>(Math.random()*4)|0);
    const nm=A=>{let e=0,p=0;for(let i=0;i<NF;i++)for(let j=0;j<NT;j++){e+=(A[i][j]-H[i][j])**2;p+=H[i][j]**2;}return 10*Math.log10(e/p);};nI=nm(I);nL=nm(L);
  }
  return {
    hover(x,y){hxT=x;hyT=y;},
    resize(w,h){const n=w<500;cam.cx=w*(n?.5:.54);cam.cy=h*(n?.5:.49);cam.s=Math.min(w*(n?.13:.105),h*.255);},
    step(dt,t){const c=Math.floor(t/CYC);if(c!==cyc){cyc=c;kmh=SPD[c%3];build(c*1.7);}hx+=(hxT-hx)*Math.min(1,dt*3);hy+=(hyT-hy)*Math.min(1,dt*3);
      cam.yaw=.55+.12*Math.sin(t*.18)+hx*.25;cam.pitch=.6+hy*.12;},
    draw(ctx,w,h,t){
      const fg=PAL.fg,acc=PAL.acc,acc2=PAL.acc2,tau=t%CYC;
      const txP=sm(tau/1.4),barP=sm((tau-1.5)/.9),intA=sm((tau-2.6)/.6),u=sm((tau-4.8)/1.8),out=1-sm((tau-9.4)/.6);
      const stage=tau<1.5?0:tau<2.6?1:tau<4.8?2:3;
      // data tiles take one of four rose tones by their 16-QAM quadrant (amber is kept for pilots); the OFDM symbol being sent glows, then data dims so the pilots stand out
      const qcol=[mix(fg,acc2,.12),mix(fg,acc2,.4),mix(fg,acc2,.68),acc2],lead=txP*NT,dimD=1-.5*sm((tau-1.6)/.8);
      for(let j=0;j<NT;j++){const vis=j<lead+.001,hot=stage===0?Math.max(0,1-Math.abs(j+.5-lead)/1.3):0;for(let i=0;i<NF;i++){const x=FX(i),z=TZ(j),p=isP(i,j);
        const c=[[x-D,0,z-D],[x+D,0,z-D],[x+D,0,z+D],[x-D,0,z+D]].map(v=>P(cam,...v));ctx.beginPath();c.forEach((q,k)=>k?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y));ctx.closePath();
        if(p)ctx.fillStyle=C(acc,vis?.12+.83*out:.12);else{const lit=vis?(.2+.14*tv[i][j])*dimD+.45*hot:0;ctx.fillStyle=C(mix(BG,qcol[qs[i][j]],.07+lit*out),1);}
        ctx.fill();}}
      if(barP>0){ctx.lineWidth=1.4;for(const i of PF)for(const j of PT){const v=meas[i+','+j]*HS*barP,a=P(cam,FX(i),0,TZ(j)),b=P(cam,FX(i),v,TZ(j));
        ctx.strokeStyle=C(acc,.9*out);ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();ctx.fillStyle=C(acc,out);ctx.beginPath();ctx.arc(b.x,b.y,2.6,0,Math.PI*2);ctx.fill();}ctx.lineWidth=1;}
      if(intA>0){
        const E=grid((i,j)=>I[i][j]+(L[i][j]-I[i][j])*u),V=grid((i,j)=>P(cam,FX(i),E[i][j]*HS,TZ(j)));
        if(u>0){const qs=[];for(let i=0;i<NF-1;i++)for(let j=0;j<NT-1;j++)qs.push({i,j,z:(V[i][j].z+V[i+1][j].z+V[i+1][j+1].z+V[i][j+1].z)/4});qs.sort((a,b)=>b.z-a.z);
          for(const {i,j} of qs){const dx=FX(i+1)-FX(i),dz=TZ(j+1)-TZ(j),df=(E[i+1][j]-E[i][j])*HS,dq=(E[i][j+1]-E[i][j])*HS,n=[-df*dz,dx*dz,-dx*dq],nn=Math.hypot(...n),
            sh=Math.max(0,(n[0]*Ld[0]+n[1]*Ld[1]+n[2]*Ld[2])/nn),hn=Math.max(0,Math.min(1,((E[i][j]+E[i+1][j+1])/2-.25)/.85)),col=surf(mix(acc2,acc,hn),sh,.35);
            ctx.beginPath();ctx.moveTo(V[i][j].x,V[i][j].y);ctx.lineTo(V[i+1][j].x,V[i+1][j].y);ctx.lineTo(V[i+1][j+1].x,V[i+1][j+1].y);ctx.lineTo(V[i][j+1].x,V[i][j+1].y);ctx.closePath();
            ctx.fillStyle=C(col,.9*u*out);ctx.fill();}}
        const wa=intA*(1-.75*u)*out;
        for(let j=0;j<NT;j++){ctx.beginPath();for(let i=0;i<NF;i++){const q=V[i][j];i?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y);}ctx.strokeStyle=C(fg,.38*wa);ctx.stroke();}
        for(let i=0;i<NF;i++){ctx.beginPath();for(let j=0;j<NT;j++){const q=V[i][j];j?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y);}ctx.strokeStyle=C(fg,.38*wa);ctx.stroke();}
        if(u<1)for(let i=0;i<NF;i++)for(let j=0;j<NT;j++){const e=Math.abs(E[i][j]-H[i][j]);if(e<.06)continue;const q=V[i][j];ctx.fillStyle=C(acc2,Math.min(1,e*5)*intA*(1-u)*out);ctx.beginPath();ctx.arc(q.x,q.y,2.3,0,Math.PI*2);ctx.fill();}
      }
      ctx.font=FONT;ctx.fillStyle=C(fg,.55);ctx.textAlign='center';let q=P(cam,0,0,TZ(0)-1);htext(ctx,'frequency · subcarriers',q.x,q.y);q=P(cam,FX(NF-1)+.55,0,0);htext(ctx,'time',q.x,q.y);ctx.textAlign='left';
      steps(ctx,['transmit','pilots','interpolate','learned estimate'],stage,stage<2?`user moving at ${kmh} km/h   ·   the channel changes across the 14 symbols`:`user at ${kmh} km/h   ·   channel error (NMSE)   interpolation ${nI.toFixed(1)} dB`+(stage===3?`   →   learned ${nL.toFixed(1)} dB`:''),w);
    }
  };
}

/* ===================== 03 PHY-D: constellation shaping under phase noise ===================== */
function shapeSim(){
  const cam={yaw:0,pitch:.95,f:10,cx:0,cy:0,s:1};let hx=0,hy=0,hxT=0,hyT=0;
  const M=16,NPP=30,SIG=.08,SPH=.25,CYC=12.5,RD=1.95,TAU=Math.PI*2,NR=40,NA=120,T0=1.8,T1=8;
  const wrap=a=>{a=(a+Math.PI)%TAU;if(a<0)a+=TAU;return a-Math.PI;};
  const QAM=[];for(const a of [-3,-1,1,3])for(const b of [-3,-1,1,3])QAM.push([a/Math.sqrt(10),b/Math.sqrt(10)]);
  let pts=[],pol=[],cloud=[],cyc=-1,iter=0,serNow=0,serQ=0,segs=[],labs=null,frame=0,frozen=false;
  function norm(){let e=0;for(const p of pts)e+=p[0]*p[0]+p[1]*p[1];const s=Math.sqrt(M/e);for(const p of pts){p[0]*=s;p[1]*=s;}}
  function updPol(){pol=pts.map(p=>{const r=Math.hypot(p[0],p[1]),v=SPH*SPH+SIG*SIG/Math.max(1e-3,r*r);return [r,Math.atan2(p[1],p[0]),v,.5*Math.log(v)];});}
  // phase-aware receiver: Gaussian in amplitude, wrapped Gaussian in phase (same decoder for 16-QAM and the learned points)
  function decide(r,th){let bi=0,bc=1e9;for(let j=0;j<M;j++){const q=pol[j],dr=r-q[0],dp=wrap(th-q[1]),c=dr*dr/(2*SIG*SIG)+dp*dp/(2*q[2])+q[3];if(c<bc){bc=c;bi=j;}}return bi;}
  const decXY=(x,y)=>decide(Math.hypot(x,y),Math.atan2(y,x));
  function rx(k,a,b,c){const s=pts[k],th=SPH*c,cs=Math.cos(th),sn=Math.sin(th);return [s[0]*cs-s[1]*sn+SIG*a,s[0]*sn+s[1]*cs+SIG*b];}
  // one fixed set of noise draws, reused for both constellations so the comparison is fair and steady
  const rng=mulberry(7),rn=()=>{let u=0,v=0;while(!u)u=rng();while(!v)v=rng();return Math.sqrt(-2*Math.log(u))*Math.cos(TAU*v);};
  const smp=[];for(let k=0;k<M;k++)for(let n=0;n<150;n++)smp.push([k,rn(),rn(),rn()]);
  function ser(){updPol();let e=0;for(const [k,a,b,c] of smp){const [x,y]=rx(k,a,b,c);if(decXY(x,y)!==k)e++;}return e/smp.length;}
  // training: pairwise error proxy measured in noise units (phase noise widens the tangential spread at large amplitude)
  function pairE(a,b){const ra=Math.hypot(a[0],a[1]),rb=Math.hypot(b[0],b[1]),dr=ra-rb,dp=wrap(Math.atan2(a[1],a[0])-Math.atan2(b[1],b[0])),rbar=(ra+rb)/2,v=SPH*SPH+SIG*SIG/Math.max(1e-3,rbar*rbar);return Math.exp(-(dr*dr/(SIG*SIG)+dp*dp/v)/8);}
  function train(){const g=pts.map(()=>[0,0]),eps=1e-4;
    for(let i=0;i<M;i++)for(let d=0;d<2;d++){const o=pts[i][d];let ep=0,em=0;pts[i][d]=o+eps;for(let j=0;j<M;j++)if(j!==i)ep+=pairE(pts[i],pts[j]);pts[i][d]=o-eps;for(let j=0;j<M;j++)if(j!==i)em+=pairE(pts[i],pts[j]);pts[i][d]=o;g[i][d]=(ep-em)/(2*eps);}
    for(let i=0;i<M;i++){pts[i][0]-=.011*g[i][0];pts[i][1]-=.011*g[i][1];}norm();iter++;}
  // decision regions on a polar grid; boundaries go through edge midpoints, so they come out smooth
  const pc=(i,j)=>{const r=i/NR*RD,a=j/NA*TAU;return [r*Math.cos(a),r*Math.sin(a)];};
  function regions(){updPol();labs=[];for(let i=0;i<=NR;i++){const row=[];for(let j=0;j<NA;j++)row.push(decide(i/NR*RD,j/NA*TAU));labs.push(row);}
    segs=[];const LL=[[0,1],[1,2],[3,2],[0,3]];
    for(let i=0;i<NR;i++)for(let j=0;j<NA;j++){const j1=(j+1)%NA,L=[labs[i][j],labs[i+1][j],labs[i+1][j1],labs[i][j1]];if(L[0]===L[1]&&L[1]===L[2]&&L[2]===L[3])continue;
      const E=[[i+.5,j],[i+1,j+.5],[i+.5,j+1],[i,j+.5]],mids=[];E.forEach((e,k)=>{if(L[LL[k][0]]!==L[LL[k][1]])mids.push(pc(e[0],e[1]));});
      if(mids.length===2)segs.push([...mids[0],...mids[1]]);else{const c=pc(i+.5,j+.5);for(const m of mids)segs.push([...m,...c]);}}}
  function init(){pts=QAM.map(p=>[...p]);serQ=ser();serNow=serQ;cloud=[];for(let k=0;k<M;k++)for(let n=0;n<NPP;n++)cloud.push({k,a:randn(),b:randn(),c:randn()});iter=0;frame=0;frozen=false;regions();}
  return {
    hover(x,y){hxT=x;hyT=y;},
    resize(w,h){const n=w<500;cam.cx=w*(n?.5:.61);cam.cy=h*(n?.52:.53);cam.s=Math.min(w*(n?.17:.13),h*.235);},
    step(dt,t){const c=Math.floor(t/CYC),tau=t%CYC;if(c!==cyc){cyc=c;init();}
      if(tau>T0&&tau<T1){if(iter===0)for(const p of pts){p[0]+=(Math.random()-.5)*.01;p[1]+=(Math.random()-.5)*.01;}
        train();updPol();frame++;if(frame%3===0)regions();if(frame%8===0)serNow=ser();}
      else if(tau>=T1&&!frozen){frozen=true;regions();serNow=ser();}
      for(const p of cloud){p.a+=randn()*.08;p.b+=randn()*.08;p.c+=randn()*.08;p.a*=.995;p.b*=.995;p.c*=.995;}
      hx+=(hxT-hx)*Math.min(1,dt*3);hy+=(hyT-hy)*Math.min(1,dt*3);cam.yaw=.2*Math.sin(t*.15)+hx*.3;cam.pitch=1.05+hy*.12;},
    draw(ctx,w,h,t){
      const fg=PAL.fg,acc=PAL.acc,acc2=PAL.acc2,tau=t%CYC,a=sm(tau/.6)*(1-sm((tau-(CYC-.6))/.6)),stage=tau<T0?0:tau<T1?1:2;
      const mid=mix(mix(acc,acc2,.5),fg,.25),cols=Array.from({length:M},(_,k)=>k<8?mix(acc,mid,k/8):mix(mid,acc2,(k-8)/7));
      const pp=(x,z,y=0)=>P(cam,x,y,z);ctx.lineWidth=1;
      // polar plane: amplitude rings and phase spokes (phase noise smears points along these circles)
      const circ=r=>{ctx.beginPath();for(let k=0;k<=96;k++){const q=pp(r*Math.cos(k/96*TAU),r*Math.sin(k/96*TAU));k?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y);}};
      circ(RD);ctx.fillStyle=C(fg,.025);ctx.fill();ctx.strokeStyle=C(fg,.2);ctx.stroke();
      ctx.strokeStyle=C(fg,.06);for(const r of [.5,1,1.5]){circ(r);ctx.stroke();}
      ctx.beginPath();for(let k=0;k<12;k++){const an=k/12*TAU,q1=pp(.1*Math.cos(an),.1*Math.sin(an)),q2=pp(RD*Math.cos(an),RD*Math.sin(an));ctx.moveTo(q1.x,q1.y);ctx.lineTo(q2.x,q2.y);}ctx.stroke();
      // region tint on coarse polar cells
      const G=[];for(let i=0;i<=NR;i+=2){const row=[];for(let j=0;j<=NA;j+=2){const p=pc(i,j);row.push(pp(p[0],p[1]));}G.push(row);}
      for(let i=0;i<NR/2;i++)for(let j=0;j<NA/2;j++){const k=labs[2*i+1][(2*j+1)%NA],q=[G[i][j],G[i+1][j],G[i+1][j+1],G[i][j+1]];
        ctx.beginPath();ctx.moveTo(q[0].x,q[0].y);ctx.lineTo(q[1].x,q[1].y);ctx.lineTo(q[2].x,q[2].y);ctx.lineTo(q[3].x,q[3].y);ctx.closePath();ctx.fillStyle=C(cols[k],.07*a);ctx.fill();}
      ctx.strokeStyle=C(fg,.32*a);ctx.beginPath();for(const s of segs){const q1=pp(s[0],s[1]),q2=pp(s[2],s[3]);ctx.moveTo(q1.x,q1.y);ctx.lineTo(q2.x,q2.y);}ctx.stroke();
      // where each point started (16-QAM) and how far it moved
      if(stage>0)QAM.forEach((g,k)=>{const q0=pp(g[0],g[1],.02),q1=pp(pts[k][0],pts[k][1],.02);ctx.strokeStyle=C(cols[k],.3*a);ctx.beginPath();ctx.moveTo(q0.x,q0.y);ctx.lineTo(q1.x,q1.y);ctx.stroke();
        ctx.strokeStyle=C(fg,.35*a);ctx.strokeRect(q0.x-2.5,q0.y-2.5,5,5);});
      for(const p of cloud){const [x,z]=rx(p.k,p.a,p.b,p.c),q=pp(x,z,.01),bad=decXY(x,z)!==p.k;
        if(bad){ctx.fillStyle=C(WH,.95*a);ctx.beginPath();ctx.arc(q.x,q.y,2.2,0,Math.PI*2);ctx.fill();}else{ctx.fillStyle=C(cols[p.k],.6*a);ctx.fillRect(q.x-1,q.y-1,2,2);}}
      ctx.globalCompositeOperation=LIGHTER();
      pts.forEach((p,k)=>{const q=pp(p[0],p[1],.06),g=ctx.createRadialGradient(q.x,q.y,0,q.x,q.y,14);g.addColorStop(0,C(cols[k],.5*a));g.addColorStop(1,C(cols[k],0));ctx.fillStyle=g;ctx.beginPath();ctx.arc(q.x,q.y,14,0,Math.PI*2);ctx.fill();});
      ctx.globalCompositeOperation='source-over';
      pts.forEach((p,k)=>{const q=pp(p[0],p[1],.06);ctx.fillStyle=C(mix(cols[k],WH,.4),a);ctx.beginPath();ctx.arc(q.x,q.y,3.4,0,Math.PI*2);ctx.fill();});
      ctx.font=FONT;ctx.fillStyle=C(fg,.45);let q=pp(RD+.22,0);htext(ctx,'I',q.x,q.y+4);q=pp(0,RD+.3);htext(ctx,'Q',q.x-3,q.y);
      const sy=steps(ctx,['16-QAM','end-to-end training','learned constellation'],stage,`channel: noise + phase noise   ·   symbol errors  16-QAM ${(serQ*100).toFixed(1)} %  →  now ${(serNow*100).toFixed(1)} %`,w);
      ctx.font='600 11px Manrope, sans-serif';ctx.fillStyle=C(fg,.4);wrapText(ctx,(PAL.day?'dark':'white')+' dots: symbols the receiver gets wrong   ·   squares: where 16-QAM put them',20,sy,w-40,16);
    }
  };
}

/* ===================== 03 PHY-B: symbols before and after carrier recovery ===================== */
function symRecSim(){
  const S10=Math.sqrt(10),TG=[];for(const a of [-3,-1,1,3])for(const b of [-3,-1,1,3])TG.push([a/S10,b/S10]);
  const RATE=60,NPIL=120,SIG=.05,PN=.006,K1=.05,K2=.00125,MU=.02,CYC=13,FLY=1,LIFE0=4,LIFE1=3.2,EVERY=3,FEAT=60,NH=240,TAU=Math.PI*2;
  const FLYF=2,IN0F=.32,IN1F=.68;   // the highlighted symbol (one per second) takes 0.72 s through the network, so its wave can be followed
  const IN0=.42,IN1=.58;   // part of each flight spent inside the network
  const wrap=a=>Math.atan2(Math.sin(a),Math.cos(a)),rot=(p,a)=>{const c=Math.cos(a),s=Math.sin(a);return [p[0]*c-p[1]*s,p[0]*s+p[1]*c];};
  const near=p=>{let bi=0,bd=1e9;for(let k=0;k<16;k++){const d=(p[0]-TG[k][0])**2+(p[1]-TG[k][1])**2;if(d<bd){bd=d;bi=k;}}return bi;};
  const pct=v=>{const s=(v/TAU*100).toFixed(2);return s[0]==='-'?'−'+s.slice(1):s;};
  // the recovery network: I/Q in plus its previous phase estimate, two recurrent hidden layers, three estimates out (fixed weights, drawn as trained)
  const LAY=[4,7,7,3],rr=mulberry(23),gs=()=>{let u=0;while(!u)u=rr();return Math.sqrt(-2*Math.log(u))*Math.cos(TAU*rr());};
  const W=[0,1,2].map(l=>Array.from({length:LAY[l+1]},()=>Array.from({length:LAY[l]},()=>gs()*1.3/Math.sqrt(LAY[l])))),Bv=[0,1].map(l=>Array.from({length:LAY[l+1]},()=>gs()*.2));
  const act=LAY.map(n=>new Array(n).fill(0));let h2m=new Array(7).fill(0);
  let L={},cyc=-1,cycT=0,emitT=-LIFE0,n=0,id=0,om=.02,ph=Math.random()*TAU,phE=0,nu=0,gE=1,lockAvg=1,lockT=-1,syms=[],eh=[],cnt={raw:0,all:0,err:0,trk:0,ev:0};
  function reset(t){om=(Math.random()<.5?-1:1)*(.017+Math.random()*.008);phE=0;nu=0;gE=1;n=0;lockAvg=1;lockT=-1;cycT=t;eh=[];h2m.fill(0);cnt={raw:0,all:0,err:0,trk:0,ev:0};}
  // one symbol: through the channel (frequency offset, phase noise, fading, noise), then through the recovery
  // (the network's estimates follow a second-order tracking loop: phase step plus an integrator for the frequency offset)
  function emit(t,warm){const k=(Math.random()*16)|0,s=TG[k];ph+=om+PN*randn();const g=.92+.12*Math.sin(t*1.1)+.05*Math.sin(t*2.9);
    const r=rot(s,ph),y=[g*r[0]+SIG*randn(),g*r[1]+SIG*randn()],o={y,k,t,id:id++,cyc};
    if(warm){syms.push(o);return;}
    const z0=rot(y,-phE),z=[z0[0]/gE,z0[1]/gE],pil=n<NPIL,ref=pil?s:TG[near(z)];
    const e=wrap(Math.atan2(z[1],z[0])-Math.atan2(ref[1],ref[0]));phE+=K1*e+nu;nu+=K2*e;
    const ar=Math.hypot(...ref);gE+=MU*(Math.hypot(...y)-gE*ar)*ar;
    lockAvg+=(Math.abs(e)-lockAvg)*.03;if(lockT<0&&n>=60&&lockAvg<.07)lockT=t;
    o.z=z;o.e=e;o.bad=near(z)!==k;o.fly=o.id%EVERY===0;o.feat=o.id%FEAT===0;n++;
    o.fd=o.feat?FLYF:FLY;o.i0=o.feat?IN0F:IN0;o.i1=o.feat?IN1F:IN1;if(o.feat)o.T=target(o);
    cnt.all++;if(near(y)!==k)cnt.raw++;if(lockT>=0){cnt.trk++;if(o.bad)cnt.err++;cnt.ev+=(z[0]-s[0])**2+(z[1]-s[1])**2;}
    eh.push(e);if(eh.length>NH)eh.shift();syms.push(o);}
  for(;emitT<0;emitT+=1/RATE)emit(emitT,true);
  // what the network's nodes show for a highlighted symbol; the second hidden layer also feeds back into itself (memory)
  const waveOf=(o,t)=>(t-o.t-o.i0*o.fd)/((o.i1-o.i0)*o.fd);   // 0..1 while a symbol is inside the network
  function target(o){const x=[o.y[0]/1.3,o.y[1]/1.3,Math.cos(phE),Math.sin(phE)];
    const h1=W[0].map((r,j)=>Math.tanh(r.reduce((s,w,i)=>s+w*x[i],Bv[0][j]))),h2=W[1].map((r,j)=>Math.tanh(r.reduce((s,w,i)=>s+w*h1[i],Bv[1][j]+.6*h2m[j])));h2m=h2;
    return [x,h1,h2,[Math.tanh(o.e*4),Math.tanh(nu/(TAU*.004)),Math.max(-1,Math.min(1,(gE-.92)*5))]];}
  const bez=(a,c,b,u)=>[(1-u)**2*a[0]+2*(1-u)*u*c[0]+u*u*b[0],(1-u)**2*a[1]+2*(1-u)*u*c[1]+u*u*b[1]];
  const ctrl=(a,b)=>[(a[0]+b[0])/2,Math.min(a[1],b[1])-Math.abs(b[0]-a[0])*.25];
  // flight: received position → input layer, through the network, out of its right edge → corrected position
  function flightPos(o,u){const A=[L.x0+o.y[0]*L.sc,L.y-o.y[1]*L.sc],I=[L.lx[0],L.yc],O=[L.xm+L.bw,L.yc],B=[L.x1+o.z[0]*L.sc,L.y-o.z[1]*L.sc];
    const i0=o.i0,i1=o.i1;return u<i0?bez(A,ctrl(A,I),I,sm(u/i0)):u<i1?[I[0]+(O[0]-I[0])*(u-i0)/(i1-i0),L.yc]:bez(O,ctrl(O,B),B,sm((u-i1)/(1-i1)));}
  const NY=(l,i)=>L.yc+(i-(LAY[l]-1)/2)*L.ng*(l===3?1.6:l===0?1.3:1);
  function panel(ctx,cx,title,fg,acc,grid){const {y,H,sc}=L;ctx.lineWidth=1;
    ctx.fillStyle=C(fg,.025);ctx.strokeStyle=C(fg,.16);ctx.beginPath();ctx.roundRect(cx-H,y-H,2*H,2*H,10);ctx.fill();ctx.stroke();
    ctx.strokeStyle=C(fg,.12);ctx.beginPath();ctx.moveTo(cx-H,y);ctx.lineTo(cx+H,y);ctx.moveTo(cx,y-H);ctx.lineTo(cx,y+H);ctx.stroke();
    if(grid){ctx.strokeStyle=C(acc,.22);ctx.beginPath();for(const v of [-2/S10,2/S10]){ctx.moveTo(cx+v*sc,y-H+6);ctx.lineTo(cx+v*sc,y+H-6);ctx.moveTo(cx-H+6,y-v*sc);ctx.lineTo(cx+H-6,y-v*sc);}ctx.stroke();}
    ctx.strokeStyle=C(fg,.22);for(const g of TG)ctx.strokeRect(cx+g[0]*sc-2.5,y-g[1]*sc-2.5,5,5);
    ctx.font='700 11px Manrope, sans-serif';ctx.fillStyle=C(fg,.78);htext(ctx,title,cx-H,y-H-10);}
  return {
    resize(w,h){const n=w<500;L=n?{n,x0:w*.21,x1:w*.79,xm:w*.5,y:h*.5,H:w*.17}:{n,x0:w*.27,x1:w*.73,xm:w*.5,y:h*.53,H:Math.min(h*.25,w*.12)};
      L.sc=L.H/1.6;const gap=(L.x1-L.x0)/2-L.H;L.bw=n?Math.max(20,gap-6):Math.min(118,gap-14);L.small=L.bw<90;
      L.bh=L.small?38:64;L.ng=L.small?8:12.5;L.yc=L.y+(L.small?4:5);L.nr=L.small?2.4:3.6;
      L.lx=(L.small?[-.78,-.26,.26,.78]:[-.8,-.36,.08,.5]).map(v=>L.xm+v*L.bw);},
    step(dt,t){for(;emitT<=t;emitT+=1/RATE){const c=Math.floor(Math.max(0,emitT)/CYC);if(c!==cyc){cyc=c;reset(emitT);}emit(emitT,false);}
      while(syms.length&&t-syms[0].t>Math.max(LIFE0+FLY,LIFE1+FLYF))syms.shift();
      // each layer's nodes change only when the highlighted symbol's wave reaches that layer
      for(const o of syms){if(!o.T)continue;const v=waveOf(o,t);if(v<0||v>1.5)continue;
        for(let l=0;l<4;l++)if(v>=l/3)for(let i=0;i<LAY[l];i++)act[l][i]+=(o.T[l][i]-act[l][i])*Math.min(1,dt*9);}},
    draw(ctx,w,h,t){
      const fg=PAL.fg,acc=PAL.acc,acc2=PAL.acc2,{x0,x1,xm,y,H,sc,bw,bh,lx,nr,yc,small,n:nar}=L,tau=t-cycT,locked=lockT>=0;
      const st=tau<1.2?0:!locked?1:2;
      const qc=[acc,mix(acc,fg,.55),acc2,mix(fg,acc2,.35)],col=k=>qc[(TG[k][0]>0?1:0)+(TG[k][1]>0?2:0)];
      panel(ctx,x0,nar?'before':'before recovery',fg,acc,false);panel(ctx,x1,nar?'after':'after recovery',fg,acc,true);
      // left: every received symbol, kept on screen for a few seconds like an analyzer's persistence
      for(const o of syms){const age=t-o.t;if(age<0||age>LIFE0)continue;const al=Math.pow(1-age/LIFE0,1.3)*.9;
        ctx.fillStyle=C(col(o.k),al);ctx.beginPath();ctx.arc(x0+o.y[0]*sc,y-o.y[1]*sc,1.5,0,TAU);ctx.fill();}
      // right: the same symbols after recovery; they arrive after their trip through the network
      for(const o of syms){if(!o.z)continue;const age=t-o.t-o.fd;if(age<0||age>LIFE1)continue;let al=Math.pow(1-age/LIFE1,1.2);
        if(o.cyc!==cyc)al*=Math.max(0,1-tau/.5);if(al<=0)continue;const px=x1+o.z[0]*sc,py=y-o.z[1]*sc;
        if(o.bad){ctx.strokeStyle=C(WH,al*.9);ctx.beginPath();ctx.arc(px,py,3.2,0,TAU);ctx.stroke();}
        ctx.fillStyle=C(col(o.k),al*.95);ctx.beginPath();ctx.arc(px,py,1.6,0,TAU);ctx.fill();}
      // faint guides into and out of the network
      ctx.strokeStyle=C(fg,.12);ctx.beginPath();{const A=[x0+H,y],I=[xm-bw,yc],O=[xm+bw,yc],B=[x1-H,y];
        ctx.moveTo(...A);ctx.quadraticCurveTo(...ctrl(A,I),...I);ctx.moveTo(...O);ctx.quadraticCurveTo(...ctrl(O,B),...B);}ctx.stroke();
      // the recovery network
      const inNet=[];let gA=0,mA=0;for(const o of syms)if(o.T){const v=waveOf(o,t);if(v>=0&&v<1){inNet.push(v);gA=Math.max(gA,Math.sin(Math.PI*v));}if(v>=.5&&v<1.2)mA=Math.max(mA,Math.sin(Math.PI*(v-.5)/.7));}
      ctx.globalCompositeOperation=LIGHTER();const gl=ctx.createRadialGradient(xm,yc,0,xm,yc,bw*1.25);gl.addColorStop(0,C(acc,.06+.09*gA));gl.addColorStop(1,C(acc,0));
      ctx.fillStyle=gl;ctx.fillRect(xm-bw*1.3,yc-bw*1.3,bw*2.6,bw*2.6);ctx.globalCompositeOperation='source-over';
      ctx.fillStyle=C(BG,.86);ctx.strokeStyle=C(acc,locked?.75:.38);ctx.lineWidth=1.3;ctx.beginPath();ctx.roundRect(xm-bw,y-bh,2*bw,2*bh,small?9:12);ctx.fill();ctx.stroke();ctx.lineWidth=1;
      for(let l=0;l<3;l++)for(let j=0;j<LAY[l+1];j++)for(let i=0;i<LAY[l];i++){const wv=W[l][j][i];ctx.strokeStyle=C(wv>0?acc:acc2,.05+.13*Math.min(1,Math.abs(wv)));ctx.lineWidth=.7;
        ctx.beginPath();ctx.moveTo(lx[l],NY(l,i));ctx.lineTo(lx[l+1],NY(l+1,j));ctx.stroke();}
      ctx.lineWidth=1;
      // the highlighted symbol inside the network: one wave of pulses travels layer by layer, lighting the connections it uses
      for(const v of inNet){const l=Math.min(2,Math.floor(v*3)),u=sm(v*3-l),e=Math.sin(Math.PI*u);
        for(let j=0;j<LAY[l+1];j++)for(let i=0;i<LAY[l];i++){const wv=W[l][j][i],m=Math.min(1,Math.abs(wv));if(m<.3)continue;const c=wv>0?acc:acc2;
          ctx.strokeStyle=C(c,(.06+.22*m)*e);ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(lx[l],NY(l,i));ctx.lineTo(lx[l+1],NY(l+1,j));ctx.stroke();
          const px=lx[l]+(lx[l+1]-lx[l])*u,py=NY(l,i)+(NY(l+1,j)-NY(l,i))*u;ctx.fillStyle=C(mix(c,WH,.35),(.35+.6*m)*(.4+.6*e));ctx.beginPath();ctx.arc(px,py,small?1:1.5,0,TAU);ctx.fill();}}
      // memory: the second hidden layer feeds back, so the network keeps track from one symbol to the next
      {const a0=[lx[2],NY(2,0)-nr-2],a1=[lx[1],NY(1,0)-nr-2],cp=[(a0[0]+a1[0])/2,a0[1]-(small?10:15)];ctx.strokeStyle=C(acc,.5+.45*mA);ctx.lineWidth=1.1+.6*mA;
        ctx.beginPath();ctx.moveTo(...a0);ctx.quadraticCurveTo(...cp,...a1);ctx.stroke();ctx.lineWidth=1;const dx=a1[0]-cp[0],dy=a1[1]-cp[1],dl=Math.hypot(dx,dy)||1,ux=dx/dl,uy=dy/dl;
        ctx.fillStyle=C(acc,.75);ctx.beginPath();ctx.moveTo(...a1);ctx.lineTo(a1[0]-ux*5-uy*3,a1[1]-uy*5+ux*3);ctx.lineTo(a1[0]-ux*5+uy*3,a1[1]-uy*5-ux*3);ctx.closePath();ctx.fill();
        if(!small){ctx.font='600 9.5px Manrope, sans-serif';ctx.textAlign='center';ctx.fillStyle=C(fg,.5);htext(ctx,'memory',cp[0],(a0[1]+cp[1])/2-4);ctx.textAlign='left';}}
      for(let l=0;l<4;l++)for(let i=0;i<LAY[l];i++){const v=act[l][i],x=lx[l],yy=NY(l,i);ctx.fillStyle=C(BG,1);ctx.beginPath();ctx.arc(x,yy,nr,0,TAU);ctx.fill();
        ctx.fillStyle=C(v>0?acc:acc2,.15+.8*Math.min(1,Math.abs(v)));ctx.fill();ctx.strokeStyle=C(fg,l===0||l===3?.45:.3);ctx.stroke();}
      if(!small){ctx.font='600 10px Manrope, sans-serif';ctx.fillStyle=C(fg,.62);['phase','offset','gain'].forEach((s,i)=>htext(ctx,s,lx[3]+nr+5,NY(3,i)+3.5));}
      ctx.font='700 11px Manrope, sans-serif';ctx.textAlign='center';ctx.fillStyle=C(PAL.accInk,.95);htext(ctx,small?'network':'neural recovery',xm,y-bh-10);
      ctx.fillStyle=locked?C(PAL.accInk,1):C(fg,.5+.3*Math.sin(t*6));htext(ctx,locked?'locked':'locking…',xm,y+bh+17);ctx.textAlign='left';
      // phase error of the recovery over the last few seconds
      if(!nar&&eh.length>1){const cw=Math.min(180,2*bw),cx0=xm-cw/2,cy0=y+bh+38,ch=10;
        ctx.strokeStyle=C(fg,.15);ctx.beginPath();ctx.moveTo(cx0,cy0);ctx.lineTo(cx0+cw,cy0);ctx.stroke();
        ctx.strokeStyle=C(acc,.85);ctx.beginPath();eh.forEach((e,i)=>{const px=cx0+cw*(i+NH-eh.length)/(NH-1),py=cy0-Math.max(-1,Math.min(1,e))*ch;i?ctx.lineTo(px,py):ctx.moveTo(px,py);});ctx.stroke();
        ctx.font='600 10px Manrope, sans-serif';ctx.fillStyle=C(fg,.45);ctx.textAlign='center';htext(ctx,'phase error',xm,cy0+ch+13);ctx.textAlign='left';}
      // symbols in flight: out of the left panel, into the network, out onto the right panel (hidden while inside the network)
      for(const o of syms){if(!o.fly||!o.z)continue;const u=(t-o.t)/o.fd;if(u<0||u>1||(u>=o.i0&&u<o.i1))continue;const c=col(o.k),r=o.feat?3.2:1.7;
        ctx.beginPath();let pen=false;for(let j=0;j<=6;j++){const uu=Math.max(0,u-.06/o.fd+.01/o.fd*j);if(uu>=o.i0&&uu<o.i1){pen=false;continue;}const p=flightPos(o,uu);pen?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]);pen=true;}
        ctx.strokeStyle=C(c,o.feat?.6:.35);ctx.lineWidth=o.feat?1.6:1.1;ctx.stroke();ctx.lineWidth=1;
        const p=flightPos(o,u);ctx.globalCompositeOperation=LIGHTER();ctx.fillStyle=C(c,.28);ctx.beginPath();ctx.arc(p[0],p[1],r*2.4,0,TAU);ctx.fill();ctx.globalCompositeOperation='source-over';
        ctx.fillStyle=C(mix(c,WH,o.feat?.55:.3),1);ctx.beginPath();ctx.arc(p[0],p[1],r,0,TAU);ctx.fill();}
      // one highlighted symbol at a time: where it was received, and where it lands
      for(const o of syms){if(!o.feat||!o.z)continue;const age=t-o.t;
        if(age>=0&&age<.7){const a=1-age/.7;ctx.strokeStyle=C(acc,a);ctx.lineWidth=1.3;ctx.beginPath();ctx.arc(x0+o.y[0]*sc,y-o.y[1]*sc,5+age*8,0,TAU);ctx.stroke();ctx.lineWidth=1;}
        const la=age-o.fd;if(la>=0&&la<.9){const a=1-la/.9;ctx.strokeStyle=C(acc,a);ctx.lineWidth=1.3;ctx.beginPath();ctx.arc(x1+o.z[0]*sc,y-o.z[1]*sc,5+la*6,0,TAU);ctx.stroke();ctx.lineWidth=1;}}
      const evm=cnt.trk?Math.sqrt(cnt.ev/cnt.trk)*100:0,ser=cnt.all?cnt.raw/cnt.all*100:0;
      const l1=nar?['a frequency offset spins the constellation; pilots start the network','the estimate settles and the spinning slows','locked: each symbol lands on its grid point'][st]
        :['a frequency offset spins the received constellation into rings; a neural network starts estimating it from known pilot symbols',"the network's estimate of the offset settles, and the spinning slows down until it stops",'locked: the network keeps tracking phase noise and fading symbol by symbol, and every symbol lands on its grid point'][st];
      const l2=st<2?(nar?`offset ${pct(om)} % · estimate ${pct(nu)} %`:`frequency offset ${pct(om)} % of the symbol rate   ·   network estimate ${pct(nu)} %`)
        :(nar?`EVM ${evm.toFixed(1)} % · errors ${cnt.err} of ${cnt.trk}`:`offset ${pct(om)} % · estimate ${pct(nu)} %   ·   EVM ${evm.toFixed(1)} %   ·   symbol errors ${Math.round(ser)} % without recovery → ${cnt.err} of ${cnt.trk} after`);
      const yy=steps(ctx,['acquire','lock in','track'],st,[l1,l2],w);
      if(!nar){ctx.font='600 11px Manrope, sans-serif';ctx.fillStyle=C(fg,.4);htext(ctx,st===2?(PAL.day?'dark':'white')+' rings: symbols decided wrong':'the network outputs the carrier phase, frequency offset and gain, which correct each symbol',20,yy);}
    }
  };
}

/* ===================== 03 PHY-C: inside the neural receiver ===================== */
function nnRxSim(){
  const S10=Math.sqrt(10),LV=[-3,-1,1,3].map(v=>v/S10),TG=[];for(const a of LV)for(const b of LV)TG.push([a,b]);
  const GRAY=[0,1,3,2],LAY=[6,8,8,4],RATE=22,LIFE=5,PER=5.2,SIG=.085,GAIN=.86,TAU=Math.PI*2;
  const BITS=TG.map((_,k)=>{const gi=GRAY[k>>2],gq=GRAY[k&3];return [gi>>1,gi&1,gq>>1,gq&1];});
  const near=p=>{let bi=0,bd=1e9;for(let k=0;k<16;k++){const d=(p[0]-TG[k][0])**2+(p[1]-TG[k][1])**2;if(d<bd){bd=d;bi=k;}}return bi;};
  // fixed random weights: the network is drawn as trained, it does not learn on screen
  const rr=mulberry(11),gs=()=>{let u=0;while(!u)u=rr();return Math.sqrt(-2*Math.log(u))*Math.cos(TAU*rr());};
  const W=[0,1,2].map(l=>Array.from({length:LAY[l+1]},()=>Array.from({length:LAY[l]},()=>gs()*1.3/Math.sqrt(LAY[l])))),Bv=[0,1].map(l=>Array.from({length:LAY[l+1]},()=>gs()*.2));
  const edges=[];for(let l=0;l<3;l++)for(let j=0;j<LAY[l+1];j++)for(let i=0;i<LAY[l];i++)edges.push({l,i,j,ph:rr(),sp:.25+rr()*.5,on:rr()<.28});
  const phi0=(Math.random()<.5?-1:1)*(.55+Math.random()*.25),chan=t=>{const a=phi0+.22*Math.sin(t*.17);return [GAIN*Math.cos(a),GAIN*Math.sin(a)];};
  let L={},syms=[],feat=null,fi=-1,ticker=[],cnt={raw:0,nn:0,all:0},emitT=-LIFE;
  function sample(t){const k=(Math.random()*16)|0,h=chan(t),s=TG[k],y=[h[0]*s[0]-h[1]*s[1]+SIG*randn(),h[0]*s[1]+h[1]*s[0]+SIG*randn()];
    const he=[h[0]*(1+.02*randn()),h[1]*(1+.02*randn())],den=he[0]**2+he[1]**2,z=[(y[0]*he[0]+y[1]*he[1])/den,(y[1]*he[0]-y[0]*he[1])/den],dec=near(z);
    return {k,y,z,he,dec,t,bad:dec!==k,raw:near(y)!==k};}
  function push(o){syms.push(o);cnt.all++;if(o.raw)cnt.raw++;if(o.bad)cnt.nn++;}
  // max-log soft bits: positive means bit 1, the size is how sure
  function llr(o){const s2=SIG*SIG/(o.he[0]**2+o.he[1]**2),out=[];for(let j=0;j<4;j++){let d0=1e9,d1=1e9;
    for(let k=0;k<16;k++){const d=(o.z[0]-TG[k][0])**2+(o.z[1]-TG[k][1])**2;if(BITS[k][j])d1=Math.min(d1,d);else d0=Math.min(d0,d);}out.push((d0-d1)/(2*s2));}return out;}
  function forward(o){const x=[o.y[0],o.y[1],o.he[0],o.he[1],o.y[0]*o.he[0]+o.y[1]*o.he[1],o.y[1]*o.he[0]-o.y[0]*o.he[1]];
    const a1=W[0].map((r,j)=>Math.tanh(r.reduce((s,w,i)=>s+w*x[i],Bv[0][j]))),a2=W[1].map((r,j)=>Math.tanh(r.reduce((s,w,i)=>s+w*a1[i],Bv[1][j])));
    const Lr=llr(o);return {x:x.map(v=>Math.max(-1,Math.min(1,v/1.1))),acts:[null,a1,a2],L:Lr,out:Lr.map(v=>Math.tanh(v/8)),bits:Lr.map(v=>v>0?1:0)};}
  function newFeat(t){fi++;let o=sample(t);
    // every other one is a noisier symbol, so a soft bit with low confidence shows up
    if(fi%2){let best=o,bm=1e9;for(let c=0;c<60;c++){const q=sample(t),m=Math.min(...llr(q).map(Math.abs));if(m<bm&&m>.6){bm=m;best=q;}}o=best;}
    o.feat=true;push(o);const f=forward(o);feat={o,t0:t,...f,acts:[f.x,f.acts[1],f.acts[2],f.out],landed:false};}
  for(;emitT<0;emitT+=1/RATE)push(sample(emitT));
  const nodeY=(l,i)=>L.ly+(i-(LAY[l]-1)/2)*L.gap*(l===3?1.55:l===0?1.15:1),node=(l,i)=>[L.lx[l],nodeY(l,i)];
  const cardP=(c,p)=>[c[0]+p[0]*c[2]/1.45,c[1]-p[1]*c[2]/1.45];
  const arcPt=(a,b,u,bend)=>{const dx=b[0]-a[0],dy=b[1]-a[1],c=[(a[0]+b[0])/2+dy*bend,(a[1]+b[1])/2-dx*bend];return [(1-u)**2*a[0]+2*(1-u)*u*c[0]+u*u*b[0],(1-u)**2*a[1]+2*(1-u)*u*c[1]+u*u*b[1]];};
  function card(ctx,c,title,fg,acc,grid){const [cx,cy,H]=c,sc=H/1.45;ctx.lineWidth=1;
    ctx.fillStyle=C(fg,.025);ctx.strokeStyle=C(fg,.16);ctx.beginPath();ctx.roundRect(cx-H,cy-H,2*H,2*H,10);ctx.fill();ctx.stroke();
    ctx.strokeStyle=C(fg,.12);ctx.beginPath();ctx.moveTo(cx-H,cy);ctx.lineTo(cx+H,cy);ctx.moveTo(cx,cy-H);ctx.lineTo(cx,cy+H);ctx.stroke();
    if(grid){ctx.strokeStyle=C(acc,.22);ctx.beginPath();for(const v of [-2/S10,2/S10]){ctx.moveTo(cx+v*sc,cy-H+6);ctx.lineTo(cx+v*sc,cy+H-6);ctx.moveTo(cx-H+6,cy-v*sc);ctx.lineTo(cx+H-6,cy-v*sc);}ctx.stroke();}
    ctx.strokeStyle=C(fg,.2);for(const g of TG){const q=cardP(c,g);ctx.strokeRect(q[0]-2.5,q[1]-2.5,5,5);}
    ctx.font='700 11px Manrope, sans-serif';ctx.fillStyle=C(fg,.78);htext(ctx,title,cx-H,cy-H-10);}
  // timeline of one highlighted symbol (seconds into its period)
  const T_FLY1=.7,T_IN=1.1,T_TR=.5,T_OUT=2.6,T_FLY2=3.9,T_LAND=4.4;
  return {
    resize(w,h){const n=w<500;
      if(!n){const H=Math.min(h*.19,w*.085),cy=h*.5;L={n,rc:[w*.15,cy,H],dc:[w*.86,cy,H],lx:[w*.34,w*.45,w*.56,w*.67],ly:cy,gap:Math.min(22,h*.052),r:5,bar:w*.045};}
      else{const H=Math.min(w*.16,h*.12),cy=h*.41;L={n,rc:[w*.22,cy,H],dc:[w*.78,cy,H],lx:[w*.14,w*.36,w*.58,w*.8],ly:h*.72,gap:12,r:3.6,bar:22};}},
    step(dt,t){for(;emitT<=t;emitT+=1/RATE)push(sample(emitT));
      if(!feat||t-feat.t0>=PER)newFeat(t);
      if(feat&&!feat.landed&&t-feat.t0>=T_LAND){feat.landed=true;ticker.push({b:feat.bits.join(''),t});if(ticker.length>6)ticker.shift();}
      while(syms.length&&t-syms[0].t>LIFE)syms.shift();},
    draw(ctx,w,h,t){
      const fg=PAL.fg,acc=PAL.acc,acc2=PAL.acc2,{rc,dc,lx,ly,r,bar,n:nar}=L,tau=feat?t-feat.t0:0;
      const st=tau<T_IN?0:tau<T_OUT?1:tau<T_FLY2?2:3,endFade=1-sm((tau-(PER-.55))/.5);
      const qc=[acc,mix(acc,fg,.55),acc2,mix(fg,acc2,.35)],col=k=>qc[(TG[k][0]>0?1:0)+(TG[k][1]>0?2:0)];
      card(ctx,rc,'received',fg,acc,false);card(ctx,dc,'decided',fg,acc,true);
      for(const o of syms){const age=t-o.t;if(age<0)continue;const al=Math.pow(1-age/LIFE,1.2);
        let q=cardP(rc,o.y);ctx.fillStyle=C(col(o.k),.9*al);ctx.beginPath();ctx.arc(q[0],q[1],1.6,0,TAU);ctx.fill();
        if(o.feat&&o===feat?.o&&tau<T_LAND)continue;
        q=cardP(dc,o.z);if(o.bad){ctx.strokeStyle=C(WH,.9*al);ctx.beginPath();ctx.arc(q[0],q[1],3.2,0,TAU);ctx.stroke();}
        ctx.fillStyle=C(col(o.k),.9*al);ctx.beginPath();ctx.arc(q[0],q[1],1.6,0,TAU);ctx.fill();}
      // when each layer of the highlighted symbol has its values
      const reveal=[T_IN,T_IN+T_TR,T_IN+2*T_TR,T_OUT],lit=l=>feat?sm((tau-reveal[l])/.15)*endFade:0;
      // connections, coloured by the sign of the weight; the active layer pair carries pulses
      for(const e of edges){const A=node(e.l,e.i),B=node(e.l+1,e.j),wv=e.l<2?W[e.l][e.j][e.i]:W[2][e.j][e.i];let al=.03+.1*Math.min(1,Math.abs(wv)/1.2),m=0,u=-1;
        if(feat){const t0=reveal[e.l]+e.i/LAY[e.l]*.18*T_TR,uu=(tau-t0)/(T_TR*.82);if(uu>=0&&uu<=1){const a=feat.acts[e.l][e.i];m=Math.min(1,Math.abs(a*wv)*1.6);al+=.45*m*Math.sin(Math.PI*uu);u=sm(uu);}}
        ctx.strokeStyle=C(wv>0?acc:acc2,PAL.day?Math.min(1,al*1.9):al);ctx.lineWidth=.8;ctx.beginPath();ctx.moveTo(...A);ctx.lineTo(...B);ctx.stroke();
        if(u>=0&&m>.05){const px=A[0]+(B[0]-A[0])*u,py=A[1]+(B[1]-A[1])*u;ctx.fillStyle=C(mix(wv>0?acc:acc2,WH,.3),.35+.65*m);ctx.beginPath();ctx.arc(px,py,1.1+1.9*m,0,TAU);ctx.fill();}
        else if(e.on){const f=(t*e.sp+e.ph)%1;ctx.fillStyle=C(fg,.16*Math.sin(Math.PI*f));ctx.beginPath();ctx.arc(A[0]+(B[0]-A[0])*f,A[1]+(B[1]-A[1])*f,1,0,TAU);ctx.fill();}}
      ctx.lineWidth=1;
      for(let l=0;l<4;l++)for(let i=0;i<LAY[l];i++){const [x,y]=node(l,i),v=feat?feat.acts[l][i]:0,on=lit(l);
        ctx.fillStyle=C(BG,1);ctx.beginPath();ctx.arc(x,y,r,0,TAU);ctx.fill();
        if(on>0){ctx.fillStyle=C(v>0?acc:acc2,(.15+.8*Math.abs(v))*on);ctx.fill();}
        ctx.strokeStyle=C(l===0||l===3?fg:acc,l===0||l===3?.45:.35);ctx.stroke();}
      // soft bits: one bar per bit, length = confidence, colour = bit value
      const bg=feat?sm((tau-T_OUT)/.5)*endFade:0;
      for(let i=0;i<4;i++){const [x,y]=node(3,i),x0=x+r+5;ctx.fillStyle=C(fg,.07);ctx.fillRect(x0,y-2,bar,4);
        if(bg>0){const Lv=feat.L[i],b=feat.bits[i],c=b?acc:acc2,len=bar*Math.min(1,Math.abs(Lv)/14)*bg;ctx.fillStyle=C(c,.9);ctx.fillRect(x0,y-2,len,4);
          ctx.font='700 11px Manrope, sans-serif';ctx.fillStyle=C(b?PAL.accInk:PAL.acc2Ink,bg);htext(ctx,String(b),x0+bar+5,y+4);}}
      // labels
      ctx.font=FONT;ctx.textAlign='center';const top=nodeY(1,0)-r,bot=nodeY(1,LAY[1]-1)+r;
      ctx.strokeStyle=C(acc,.6);ctx.beginPath();ctx.moveTo(lx[0]-12,top-8);ctx.lineTo(lx[0]-12,top-14);ctx.lineTo(lx[3]+12,top-14);ctx.lineTo(lx[3]+12,top-8);ctx.stroke();
      ctx.fillStyle=C(PAL.accInk,.95);htext(ctx,'neural receiver',(lx[0]+lx[3])/2,top-20);
      if(!nar){ctx.fillStyle=C(fg,.55);htext(ctx,'I/Q + pilots',lx[0],bot+20);htext(ctx,'hidden',(lx[1]+lx[2])/2,bot+20);htext(ctx,'soft bits (LLR)',lx[3]+bar/2,bot+20);}
      ctx.textAlign='left';
      // the highlighted symbol: picked out on the received card, into the network, out to the decided card
      if(feat){const o=feat.o,c=col(o.k),rp=cardP(rc,o.y),inP=[lx[0],ly],outP=[lx[3],ly],dp=cardP(dc,TG[o.dec]);let p=null;
        if(tau<T_IN){const pu=Math.min(1,tau/.5);ctx.strokeStyle=C(acc,1-pu*.5);ctx.lineWidth=1.3;ctx.beginPath();ctx.arc(rp[0],rp[1],4+6*Math.abs(Math.sin(tau*5)),0,TAU);ctx.stroke();ctx.lineWidth=1;
          p=tau<T_FLY1?rp:arcPt(rp,inP,sm((tau-T_FLY1)/(T_IN-T_FLY1)),nar?-.25:.25);}
        else if(tau>=T_FLY2&&tau<T_LAND)p=arcPt(outP,dp,sm((tau-T_FLY2)/(T_LAND-T_FLY2)),nar?-.3:.25);
        if(p){ctx.globalCompositeOperation=LIGHTER();ctx.fillStyle=C(c,.35);ctx.beginPath();ctx.arc(p[0],p[1],8,0,TAU);ctx.fill();ctx.globalCompositeOperation='source-over';
          ctx.fillStyle=C(mix(c,WH,.5),1);ctx.beginPath();ctx.arc(p[0],p[1],3.4,0,TAU);ctx.fill();}
        if(tau>=T_LAND){const a=endFade;ctx.strokeStyle=C(acc,a);ctx.lineWidth=1.3;ctx.beginPath();ctx.arc(dp[0],dp[1],4+Math.min(1,(tau-T_LAND)*2)*5,0,TAU);ctx.stroke();ctx.lineWidth=1;
          ctx.fillStyle=C(mix(c,WH,.5),a);ctx.beginPath();ctx.arc(dp[0],dp[1],3,0,TAU);ctx.fill();
          ctx.font='700 11px Manrope, sans-serif';ctx.fillStyle=C(fg,a);htext(ctx,feat.bits.join(''),dp[0]+9,dp[1]-7);}}
      // decided bits, newest on the right
      {ctx.font='700 12px ui-monospace, Menlo, monospace';const gw=ctx.measureText('0000').width+10,x0=dc[0]-dc[2],yb=dc[1]+dc[2]+20,last=ticker[ticker.length-1],sl=last?1-sm((t-last.t)/.4):0;
        const maxG=Math.max(1,Math.floor((2*dc[2]+(nar?0:30))/gw));ctx.save();ctx.beginPath();ctx.rect(x0-2,yb-14,maxG*gw,20);ctx.clip();
        const show=ticker.slice(-maxG);show.forEach((g,i)=>{const x=x0+(i+maxG-show.length)*gw+sl*gw;const isNew=i===show.length-1;ctx.fillStyle=isNew?C(PAL.accInk,1):C(fg,.45);htext(ctx,g.b,x,yb);});
        ctx.restore();}
      const fmt=v=>(v>=0?'+':'−')+Math.min(99,Math.abs(v)).toFixed(Math.abs(v)<10?1:0);
      const l1=!feat?'':nar?['the channel rotates and blurs each symbol','I/Q + pilots go through the layers',`soft bits ${feat.L.map(fmt).join(' ')}`,`decided ${feat.bits.join('')}`][st]
        :['the channel rotates, scales and blurs every symbol; one of them is picked out','its I/Q values and the pilots go into the network, and each layer mixes them',`soft bits (LLR) ${feat.L.map(fmt).join('   ')}   ·   the sign gives the bit, the size how sure the network is`,`decided bits ${feat.bits.join('')}   ·   the next symbol follows`][st];
      const raw=cnt.all?cnt.raw/cnt.all*100:0,nn=cnt.all?cnt.nn/cnt.all*100:0;
      const l2=nar?`errors ${Math.round(raw)} % → ${nn.toFixed(1)} %`:`symbol errors: ${Math.round(raw)} % decided as received → ${nn.toFixed(1)} % with the neural receiver`;
      steps(ctx,['received','neural network','soft bits','decided'],st,[l1,l2],w);
    }
  };
}

/* ===================== 05 Spectrum: sensing, interference and jamming detection ===================== */
function specSim(){
  const NF=128,NT=44,RATE=12,CH=8,CW=NF/CH,XW=1.7,DZ=.058,HY=.5,D=NT*DZ,EP=7,JS=1.8;
  const cam={yaw:0,pitch:.55,f:7,cx:0,cy:0,s:1};let hx=0,hy=0,hxT=0,hyT=0;
  const KINDS=['tone','sweep','barrage','pulsed'],CONF={tone:98,sweep:96,barrage:93,pulsed:91};
  const users=[{name:'user A',ch:1,lvl:.58,on:true,next:0},{name:'user B',ch:4,lvl:.62,on:true,next:0}],IOT=6*CW+6;
  let rows=[],rowT=0,ep=-1,epT=0,jam=null,hops=[],reacted=false,conf=95;
  const fGHz=b=>(3.4+b/NF*.1).toFixed(3);
  // what the jammer adds to one bin at time t
  function jamAt(i,t){if(!jam||t<jam.t0)return 0;const u=t-jam.t0;
    switch(jam.kind){
      case 'tone':return 1.05*Math.exp(-((i-jam.bin)**2)/(2*.5));
      case 'sweep':{const c=(u/1.3%1)*(NF+10)-5;return .85*Math.exp(-((i-c)**2)/(2*1.6));}
      case 'barrage':return i>=jam.b0&&i<jam.b1?.3*(1+.35*Math.abs(randn())):0;
      case 'pulsed':return u%.5<.14&&i>=16&&i<112?.5*(1+.3*Math.abs(randn())):0;}
    return 0;}
  // detector state for jammer energy: not seen yet, seen but unknown, classified
  const jState=t=>!jam||t<jam.t0+.3?0:t<jam.t0+1.3?2:3;
  function makeRow(t){const p=new Float32Array(NF),lab=new Uint8Array(NF),js=jState(t);
    for(let i=0;i<NF;i++){let uc=0;
      for(const u of users)if(u.on){const b0=u.ch*CW+1.5,b1=(u.ch+1)*CW-2.5,e=Math.max(0,Math.min(1,(i-b0+1)/1.5,(b1-i+1)/1.5));uc+=u.lvl*e*(1+.07*randn());}
      uc+=.42*Math.exp(-((i-IOT)**2)/(2*.8));
      const jc=jamAt(i,t);p[i]=.035+.03*Math.abs(randn())+uc+jc;
      lab[i]=jc>.12&&jc>=uc*.6?js:uc>.12?1:0;}
    return {p,lab};}
  function startEpisode(t){ep++;epT=t;const kind=KINDS[ep%4],B=users[1];conf=CONF[kind]+Math.round(randn()*.8);hops=[];reacted=false;
    jam={kind,t0:t+JS,bin:B.ch*CW+5};
    if(kind==='barrage'){const c0=Math.max(0,Math.min(CH-3,B.ch-1));jam.b0=c0*CW;jam.b1=(c0+3)*CW;jam.ch=[c0,c0+1,c0+2];}
    if(kind==='tone')jam.ch=[B.ch];}
  // after classification, every user whose channel is jammed moves to a free one
  function react(t){if(reacted||!jam||!jam.ch)return;reacted=true;
    for(const u of users){if(!jam.ch.includes(u.ch))continue;const busy=new Set([...users.map(v=>v.ch),6,...jam.ch]),free=[];for(let c=0;c<CH;c++)if(!busy.has(c))free.push(c);if(!free.length)continue;
      const to=free[(Math.random()*free.length)|0];hops.push({from:u.ch,to,t,name:u.name});u.ch=to;}}
  for(let i=NT;i>0;i--){const t=-i/RATE;rows.unshift(makeRow(t));}
  const chState=c=>{const r=rows[0];if(!r)return 0;let s=0;for(let i=c*CW;i<(c+1)*CW;i++){const l=r.lab[i];if(l===3)return 3;if(l===2)s=Math.max(s,2);else if(l===1)s=Math.max(s,1);}return s;};
  return {
    hover(x,y){hxT=x;hyT=y;},
    resize(w,h){const n=w<500;cam.cx=w*(n?.5:.57);cam.cy=h*(n?.55:.45);cam.s=n?w*.215:Math.min(w*.17,h*.36);},
    step(dt,t){hx+=(hxT-hx)*Math.min(1,dt*3);hy+=(hyT-hy)*Math.min(1,dt*3);cam.yaw=.05*Math.sin(t*.12)+hx*.12;cam.pitch=.55+hy*.06;
      if(ep<0||t-epT>=EP)startEpisode(t);
      if(jam&&t>=jam.t0+2.3)react(t);
      for(const u of users)if(t>=u.next){u.on=!u.on||Math.random()<.15;u.next=t+(u.on?.8+Math.random()*1.4:.15+Math.random()*.35);}
      while(t-rowT>=1/RATE){rowT+=1/RATE;rows.unshift(makeRow(rowT));if(rows.length>NT+1)rows.pop();}},
    draw(ctx,w,h,t){
      const fg=PAL.fg,acc=PAL.acc,acc2=PAL.acc2,nar=w<500,frac=Math.min(1,(t-rowT)*RATE);
      const js=jam?jState(t):0,st=!jam||t<jam.t0+.3?0:t<jam.t0+1.3?1:t<jam.t0+2.3?2:3;
      const X=j=>-XW+2*XW*j/(NF-1),Zr=i=>(i+frac)*DZ-D/2,colOf=[null,acc2,WH,acc];
      // waterfall of spectra, oldest at the back; each row hides the ones behind it
      for(let i=rows.length-1;i>=0;i--){const r=rows[i],z=Zr(i),age=(i+frac)/NT,a=(1-sm((age-.8)/.2))*Math.min(1,(i+frac)*2+.2),df=.35+.65*(1-age);if(a<=0)continue;
        const pts=[];for(let j=0;j<NF;j++)pts.push(P(cam,X(j),Math.min(1.5,r.p[j])*HY,z));
        const b0=P(cam,-XW,0,z),b1=P(cam,XW,0,z);ctx.beginPath();ctx.moveTo(b0.x,b0.y);for(const q of pts)ctx.lineTo(q.x,q.y);ctx.lineTo(b1.x,b1.y);ctx.closePath();
        ctx.fillStyle=C(BG,.93);ctx.fill();
        ctx.lineWidth=i<2?1.6:1;let j0=0;
        for(let j=1;j<=NF;j++){if(j<NF&&r.lab[j]===r.lab[j0])continue;const lb=r.lab[j0],c=lb?colOf[lb]:fg,al=(lb?(lb===1?.8:.95):.3)*a*df;
          ctx.strokeStyle=C(c,al);ctx.beginPath();for(let k=Math.max(0,j0-1);k<j;k++){const q=pts[k];k>Math.max(0,j0-1)?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y);}ctx.stroke();j0=j;}}
      ctx.lineWidth=1;
      // detector output per channel, under the newest spectrum
      const zf=-D/2-.13,chipC=[C(fg,.1),C(acc2,.75),C(WH,.75),C(acc,.75+.25*Math.sin(t*8))];
      for(let c=0;c<CH;c++){const s=chState(c),q0=P(cam,X(c*CW)+.025,0,zf),q1=P(cam,X((c+1)*CW-1)-.025,0,zf);
        ctx.fillStyle=chipC[s];ctx.fillRect(q0.x,q0.y-3,q1.x-q0.x,6);if(s===0){ctx.strokeStyle=C(fg,.25);ctx.strokeRect(q0.x,q0.y-3,q1.x-q0.x,6);}}
      ctx.font='600 10px Manrope, sans-serif';ctx.fillStyle=C(fg,.45);
      {const qa=P(cam,-XW,0,zf),qb=P(cam,XW,0,zf);if(nar){htext(ctx,'3.40 GHz',qa.x,qa.y+18);ctx.textAlign='right';htext(ctx,'3.50 GHz',qb.x,qb.y+18);ctx.textAlign='left';}else{ctx.textAlign='right';htext(ctx,'3.40 GHz',qa.x-8,qa.y+4);ctx.textAlign='left';htext(ctx,'3.50 GHz',qb.x+8,qb.y+4);}
        if(!nar){const qn=P(cam,XW,0,-D/2),qo=P(cam,XW,0,D/2-.3);htext(ctx,'now',qn.x+8,qn.y-6);htext(ctx,`${(NT/RATE).toFixed(1)} s ago`,qo.x+8,qo.y);}}
      // labels on the newest spectrum
      ctx.font='700 11px Manrope, sans-serif';ctx.textAlign='center';const zl=Zr(0);
      for(const u of users){if(!u.on)continue;const q=P(cam,X(u.ch*CW+CW/2-.5),u.lvl*HY+.09,zl);ctx.fillStyle=C(PAL.acc2Ink,1);htext(ctx,u.name,q.x,q.y);}
      {const q=P(cam,X(IOT),.42*HY+.09,zl);ctx.fillStyle=C(PAL.acc2Ink,.85);htext(ctx,'IoT',q.x,q.y);}
      if(jam&&js>0){const u=t-jam.t0;let xb=64,yl=.6;
        if(jam.kind==='tone'){xb=jam.bin;yl=1.6;}else if(jam.kind==='sweep'){xb=Math.max(8,Math.min(NF-8,(u/1.3%1)*(NF+10)-5));yl=1.05;}else if(jam.kind==='barrage'){xb=(jam.b0+jam.b1)/2;yl=.95;}else yl=.95;
        const q=P(cam,X(xb),yl*HY+.1,zl),txt=js===2?'unknown signal ?':`${jam.kind} jammer · ${conf} %`;ctx.fillStyle=js===2?C(WH,.95):C(PAL.accInk,1);htext(ctx,txt,q.x,q.y);}
      ctx.textAlign='left';
      // a user moving out of a jammed channel
      for(const hop of hops){if(t-hop.t>=1.8)continue;const a=Math.min(1,(1.8-(t-hop.t))*2),xa=X(hop.from*CW+CW/2),xb=X(hop.to*CW+CW/2),pa=P(cam,xa,.15,zf-.02),pb=P(cam,xb,.15,zf-.02),mx=(pa.x+pb.x)/2,my=Math.max(pa.y,pb.y)+26;
        ctx.strokeStyle=C(acc2,a);ctx.lineWidth=1.4;ctx.beginPath();ctx.moveTo(pa.x,pa.y+6);ctx.quadraticCurveTo(mx,my,pb.x,pb.y+6);ctx.stroke();ctx.lineWidth=1;
        const dx=pb.x-mx,dy=pb.y+6-my,dl=Math.hypot(dx,dy)||1,ux=dx/dl,uy=dy/dl;ctx.fillStyle=C(acc2,a);ctx.beginPath();ctx.moveTo(pb.x,pb.y+6);ctx.lineTo(pb.x-ux*7-uy*4,pb.y+6-uy*7+ux*4);ctx.lineTo(pb.x-ux*7+uy*4,pb.y+6-uy*7-ux*4);ctx.closePath();ctx.fill();
        ctx.font='600 11px Manrope, sans-serif';ctx.textAlign='center';ctx.fillStyle=C(PAL.acc2Ink,a);htext(ctx,`${hop.name} moves to a free channel`,mx,my+14);ctx.textAlign='left';}
      let nFree=0;for(let c=0;c<CH;c++)if(chState(c)===0)nFree++;
      const k=jam?jam.kind:'',band=!jam?'':k==='tone'?`${fGHz(jam.bin)} GHz`:k==='barrage'?`${fGHz(jam.b0)}–${fGHz(jam.b1)} GHz`:k==='sweep'?'sweeping 3.40–3.50 GHz':'3.413–3.488 GHz, every 0.5 s';
      const REACT={tone:'the tone sits on user B, so user B moves to a free channel',barrage:'users inside the jammed block move out of it',sweep:'a sweep crosses every channel, so links switch to robust coding instead of moving',pulsed:'transmissions are timed into the gaps between the pulses'};
      const l1=nar?['a learned detector labels every signal in the band','something new is on the air',`classified: ${k} jammer`,REACT[k]||''][st]
        :['a receiver listens to 100 MHz of spectrum; a learned detector labels every signal it sees','energy where nothing is scheduled: something new is on the air',`classified as a ${k} jammer from its shape in time and frequency`,REACT[k]||''][st];
      const l2=st<2?`${count(users.filter(u=>u.on).length,'user')} + 1 IoT carrier   ·   ${count(nFree,'free channel')}`:`${k} jammer · ${conf} % · ${band}`;
      const yy=steps(ctx,['listen','detect','classify','react'],st,[l1,l2],w);
      if(!nar){ctx.font='600 11px Manrope, sans-serif';const items=[[acc2,'users'],[WH,'unknown'],[acc,'jammer'],[fg,'free']];let x=20;
        for(const [c,s] of items){ctx.fillStyle=C(c,c===fg?.25:.85);ctx.fillRect(x,yy-8,12,5);x+=17;ctx.fillStyle=C(fg,.55);htext(ctx,s,x,yy-3);x+=ctx.measureText(s).width+16;}}
    }
  };
}

const PHY=[ofdmSim,symRecSim,nnRxSim,shapeSim];   // in the order of the tabs
mount('sL',lossSim());
mount('sN',globeSim());
const phyM=mount('sP',ofdmSim());
mount('sI',citySim());
mount('sS',specSim());
// text drawn before its font has loaded: draw the still pictures again when it has
if(STILL&&document.fonts)document.fonts.addEventListener('loadingdone',redraw);
// switching PHY scenes: fade out, swap, fade back in (at once with reduced motion)
document.getElementById('phyTabs').addEventListener('click',e=>{const b=e.target.closest('button');if(!b||b.classList.contains('on'))return;
  const sim=PHY[+b.dataset.i],cv=document.getElementById('sP');
  document.querySelectorAll('#phyTabs button').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',x===b);});
  if(STILL){phyM.swap(sim());return;}
  cv.style.opacity=0;setTimeout(()=>{phyM.swap(sim());cv.style.opacity=1;},230);});
// sections ease in as they scroll into view (research.css; not with reduced motion)
{document.documentElement.classList.add('js');
  const secs=document.querySelectorAll('section.area'),show=el=>el.classList.add('in');
  const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){show(e.target);io.unobserve(e.target);}}),{threshold:.08});secs.forEach(el=>io.observe(el));}
