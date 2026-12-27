/* The Earth that the globes on Home and Research share, from NASA's satellite pictures (assets/img/earth/SOURCES.txt). Loaded before home.js and research.js.
   By day the ground in sunlight; at night the same ground in moonlight, with the lights of the cities. Türkiye is in amber.
   EARTH.glsl draws both, so it needs no 3D library: Home runs it in Three.js, Research in plain WebGL 2. EARTH.pictures() loads what a theme needs, EARTH.arrival()
   brings that on the graphics card. Until then, or if a picture cannot be had, the Earth is plain: land and sea from EARTH.map(), each in one colour. */
const EARTH={
  // GLSL ES 3.00, for a fragment shader with highp floats. Two sets of axes, both unit length and right-handed: the viewer's (x to the right, y up, z towards
  // the viewer) and the Earth's own (longitude 0 at +z, east at +x, north at +y).
  glsl:`
// uLand: the map of land (r) and Türkiye (g), its first row in the south. The pictures have theirs in the north: uGround, the colours of the ground; uLights, the
// lights of the cities (night only), as value^0.7; uBorder, the distance to the border of Türkiye, see turkiye(). uHas, uTer: whether the map and the pictures are
// there, 0 to 1. uT: seconds. uTr, uTr2: amber and rose
uniform sampler2D uLand,uGround,uLights,uBorder;uniform float uHas,uTer,uT;uniform vec3 uTr,uTr2;
const vec3 SUN=normalize(vec3(-.50,.58,.78)),BEHIND=normalize(vec3(.9,.35,-1.));   // by day from the upper left, in front of the globe; at night it is behind it
const vec3 PLAINLAND=vec3(.43,.45,.27),PLAINSEA=vec3(.10,.30,.51),LUMA=vec3(.30,.59,.11);
const vec3 DAYHALO=vec3(118.,168.,222.)/255.,NIGHTSKY=vec3(.6525,.7522,.9482);const float DAYHALOWIDTH=1.075,NIGHTHALOWIDTH=1.10;
// where the point p of the Earth (its own axes) is on the maps: longitude and latitude as 0 to 1, and how that changes from pixel to pixel, without a seam
void onMaps(vec3 p,out vec2 ua,out vec2 dx,out vec2 dy){float lo=atan(p.x,p.z)/6.2831853,la=asin(clamp(p.y,-1.,1.))/3.1415927+.5;ua=vec2(lo+.5,la);dx=dFdx(ua);dy=dFdy(ua);
  vec2 ub=vec2(fract(lo+1.),la),dxb=dFdx(ub),dyb=dFdy(ub);if(abs(dxb.x)+abs(dyb.x)<abs(dx.x)+abs(dy.x)){dx=dxb;dy=dyb;}}
// a picture there; blur: over how many pixels
vec3 seen(sampler2D s,vec2 ua,vec2 dx,vec2 dy,float blur){return textureGrad(s,vec2(ua.x,1.-ua.y),vec2(dx.x,-dx.y)*blur,vec2(dy.x,-dy.y)*blur).rgb;}
float lights(vec2 ua,vec2 dx,vec2 dy,float blur){return pow(seen(uLights,ua,dx,dy,blur).r,1.43);}
// the colour of the ground, and how much of it is water (a)
vec4 ground(vec2 ua,vec2 dx,vec2 dy,float land){vec4 g=vec4(mix(PLAINSEA,PLAINLAND,land),1.-land);
  if(uTer>0.){vec3 r=seen(uGround,ua,dx,dy,1.);g=mix(g,vec4(r,smoothstep(1.12,1.5,(r.b+.02)/(r.r+.03))),uTer);}return g;}
// Türkiye. x: inside; y: its border, one or two pixels wide (px: a pixel in degrees; towards the edge of the globe it covers more than uBorder has distances for); z: a glow around it; w: a soft light that drifts across it from west to east.
// uBorder covers longitudes 23.5 to 47.5 and latitudes 34 to 44: .5 on the border, one step of 1/255 is .0059 degrees, brighter inside
vec4 turkiye(vec2 ua,vec2 dx,vec2 dy,float plain){float band=(ua.x*360.-180.-mod(uT*2.6,46.)-12.)/3.2,drift=exp(-band*band);vec4 t=vec4(plain,0.,0.,drift*plain);
  vec2 at=vec2((ua.x*360.-203.5)/24.,(134.-ua.y*180.)/10.);if(uTer==0.||any(lessThan(at,vec2(0.)))||any(greaterThan(at,vec2(1.))))return t;
  float px=min(.45,180.*max(length(vec2(dx.x*1.55,dx.y)),length(vec2(dy.x*1.55,dy.y)))),d=(textureGrad(uBorder,at,vec2(dx.x*15.,-dx.y*18.),vec2(dy.x*15.,-dy.y*18.)).r-.5)*1.5,in1=smoothstep(-px*.7,px*.7,d);
  return mix(t,vec4(in1,1.-smoothstep(px*.35,px*1.5,abs(d)),(1.-in1)*smoothstep(-.7,0.,d),drift*in1),uTer);}
vec3 amber(vec2 ua){return mix(uTr,uTr2,.55*clamp((ua.x*360.-206.)/19.,0.,1.));}   // to rose in the east
// the Earth at one place. ua, dx, dy: see onMaps; n, v: the ground's normal and the way to the eye, in the viewer's axes
vec3 dayEarth(vec2 ua,vec2 dx,vec2 dy,vec3 n,vec3 v){
  vec2 here=uHas*textureGrad(uLand,ua,dx,dy).rg;vec4 g=ground(ua,dx,dy,smoothstep(.3,.7,here.r)),t=turkiye(ua,dx,dy,here.g);vec3 a=amber(ua);
  float lit=smoothstep(-.45,.95,dot(n,SUN)),glint=max(dot(reflect(-SUN,n),v),0.);
  vec3 c=g.rgb*mix(vec3(.50,.56,.72),vec3(1.18,1.15,1.10),lit)+g.a*vec3(1.,.97,.9)*(pow(glint,26.)*.20+pow(glint,5.)*.07);
  c=mix(c,a*(.42+dot(c,LUMA)),t.x*.54)+a*t.w*.14;c=mix(c,vec3(1.,.97,.90),t.y*.92);
  return mix(c,mix(vec3(.50,.72,.95),vec3(.74,.87,.98),lit),.80*pow(1.-clamp(dot(n,v),0.,1.),2.6));}   // haze towards the edge
vec3 nightEarth(vec2 ua,vec2 dx,vec2 dy,vec3 n,vec3 v){
  vec2 here=uHas*textureGrad(uLand,ua,dx,dy).rg;vec4 g=ground(ua,dx,dy,smoothstep(.3,.7,here.r)),t=turkiye(ua,dx,dy,here.g);vec3 a=amber(ua);
  float nv=clamp(dot(n,v),0.,1.),back=dot(n,BEHIND),l=dot(g.rgb,LUMA);
  // the ground in moonlight, nearly without colour, and the sea, darker
  vec3 land=mix(vec3(l),g.rgb,.30)*vec3(.383,.476,.719)*(.42+.85*l)+vec3(.028,.043,.084),sea=vec3(.022,.054,.124)+vec3(.026,.072,.136)*smoothstep(.18,.55,l);
  vec3 c=mix(land,sea,g.a)*(.72+.45*smoothstep(-.4,.8,back));c=mix(c,c*.7+a*.115,t.x*.9)+a*(t.w*.07+t.z*.07);
  // the lights: amber where they are faint, warm white in the middle of cities, with a glow around the big ones; fainter towards the edge
  if(uTer>0.){float s=lights(ua,dx,dy,.62);vec3 warm=mix(vec3(1.,.56,.22),mix(vec3(1.,.80,.48),vec3(1.,.96,.88),smoothstep(.22,.70,s)),smoothstep(.02,.24,s));
    c+=uTer*mix(.35,1.,smoothstep(0.,.55,nv))*(warm*(1.-exp(-s*3.9))*1.05+vec3(1.,.56,.22)*(lights(ua,dx,dy,3.2)*.75+lights(ua,dx,dy,11.)*.6));}
  return c+a*t.y*.62+NIGHTSKY*pow(1.-nv,3.2)*(.10+.42*smoothstep(-.3,.7,back));}
// what a ray from the eye o along d (unit length) meets, in the viewer's axes: the Earth, a ball of radius 1 at 0, or the halo around it. The colour times how much
// it covers, and how much that is (a): 1 on the Earth, less than a half next to it, 0 far away. turn: from the viewer's axes to the Earth's
vec4 earthAlong(vec3 o,vec3 d,mat3 turn,bool night){
  vec3 m=o-dot(o,d)*d;float r2=dot(m,m),r=sqrt(r2),cover=clamp((1.-r)/max(fwidth(r),1e-5)+.5,0.,1.);   // m: the ray's closest point to the centre
  // the place met; beside the Earth, its nearest edge, so that the steps from pixel to pixel stay right up to there
  vec3 n=normalize(m-d*sqrt(max(1.-r2,0.)));vec2 ua,dx,dy;onMaps(turn*n,ua,dx,dy);
  float e=1.-clamp((r-1.)/((night?NIGHTHALOWIDTH:DAYHALOWIDTH)-1.),0.,1.),h=night?.34*pow(e,2.2)*(.4+.8*smoothstep(-.5,.8,dot(n,BEHIND))):.40*pow(e,2.4);vec4 c=vec4((night?NIGHTSKY:DAYHALO)*h,h);
  if(cover>0.)c=mix(c,vec4(night?nightEarth(ua,dx,dy,n,-d):dayEarth(ua,dx,dy,n,-d),1.),cover);return c;}`,

  // The real coastlines: Natural Earth land (1:110m) from the world-atlas package, decoded from TopoJSON once per page and drawn into an
  // equirectangular map: red = land, green = Türkiye (from the same package's countries, 1:110m). If the countries file does not arrive, the
  // land is drawn alone and nothing is highlighted. The promise gives the canvas, or null without the coastlines.
  map(){if(this.mapP)return this.mapP;
    const DATA='/assets/data/world-atlas-2.0.2/';
    const decode=topo=>{const tr=topo.transform;const arcs=topo.arcs.map(a=>{let x=0,y=0;return a.map(p=>{x+=p[0];y+=p[1];return [x*tr.scale[0]+tr.translate[0],y*tr.scale[1]+tr.translate[1]];});});
      const arc=i=>i<0?arcs[~i].slice().reverse():arcs[i],ring=r=>{const out=[];r.forEach((i,j)=>{const a=arc(i);for(let m=j?1:0;m<a.length;m++)out.push(a[m]);});return out;};
      return gs=>{const polys=[];for(const g of gs){if(g.type==='Polygon')polys.push(g.arcs.map(ring));else if(g.type==='MultiPolygon')for(const p of g.arcs)polys.push(p.map(ring));}return polys;};};
    this.mapP=Promise.all([fetch(DATA+'land-110m.json').then(r=>r.json()),fetch(DATA+'countries-110m.json').then(r=>r.json()).catch(()=>null)]).then(([topo,ctop])=>{
      const o=topo.objects.land,polys=decode(topo)(o.type==='GeometryCollection'?o.geometries:[o]);
      let tr=[];if(ctop){const g=ctop.objects.countries.geometries.filter(g=>g.id==='792'||g.id===792||(g.properties&&/^(Turkey|Türkiye|Turkiye)$/.test(g.properties.name)));tr=decode(ctop)(g);}
      const W=2048,H=1024,cv=document.createElement('canvas');cv.width=W;cv.height=H;const x=cv.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,W,H);
      const X=l=>(l+180)/360*W,Y=l=>(90-l)/180*H;
      const draw=(ps,col)=>{x.fillStyle=col;for(const p of ps){x.beginPath();
        for(const r of p){const u=[];let off=0;   // unwrap longitudes, so a ring never jumps across the date line
          for(let m=0;m<r.length;m++){let lo=r[m][0]+off;if(m){const d=lo-u[m-1][0];if(d>180){off-=360;lo-=360;}else if(d<-180){off+=360;lo+=360;}}u.push([lo,r[m][1]]);}
          if(Math.abs(u[u.length-1][0]-u[0][0])>300){const pl=u[0][1]<0?-90:90;u.push([u[u.length-1][0],pl],[u[0][0],pl]);}   // a ring around a pole: close it over the pole
          for(const sh of [-360,0,360]){u.forEach(([lo,la],m)=>m?x.lineTo(X(lo+sh),Y(la)):x.moveTo(X(lo+sh),Y(la)));x.closePath();}}
        x.fill('evenodd');}};
      draw(polys,'#f00');if(tr.length)draw(tr,'#ff0');
      // at 1:110m the Bosphorus is a sliver of sea that Istanbul's coordinate falls into: close it there, so the city sits on land
      x.fillStyle=tr.length?'#ff0':'#f00';x.beginPath();x.arc(X(29.0),Y(41.03),W/360*.3,0,Math.PI*2);x.fill();
      return cv;}).catch(e=>{console.warn('land data did not load',e);return null;});
    return this.mapP;},

  // The pictures that a theme needs, by the names of their samplers. By day the ground is 4096 or 2048 pixels wide (w; the first call decides); at night it is dark, so
  // the small one will do, and the lights are the wide one. pics holds them once all are here and decoded. If one fails, the Earth stays plain; the next call tries again.
  sets:{},files:{},width:0,
  file(n){return this.files[n]||(this.files[n]=(()=>{const i=new Image();i.src=`/assets/img/earth/${n}.webp`;return i.decode().then(()=>i,e=>{delete this.files[n];throw e;});})());},
  pictures(day,w){w=this.width=this.width||w;const S=this.sets[day?'day':'night']||(this.sets[day?'day':'night']={pics:null,p:null,
      names:day?{uGround:`ground-${w}`,uBorder:'border'}:{uGround:'ground-2048',uLights:`lights-${w}`,uBorder:'border'}});
    S.p=S.p||Promise.all(Object.values(S.names).map(n=>this.file(n))).then(p=>{S.pics=p;},()=>{S.p=null;});return S;},
  // How a theme's pictures get on the graphics card and into view: gives a function to call before every frame, with the scene's time in seconds and whether this is a bad
  // moment (a dive). It returns how much of them shows, 0 to 1. The first call asks for the files. If they are here already (often before Three.js is, and
  // when the theme comes back), or in a still picture (still), they show at once, even in a dive: better one slow frame than a plain Earth.
  // Otherwise the Earth is plain at first; the files are handed to put(sampler,picture)
  // one per frame, as each takes up to 45 ms, and then they fade in.
  arrival(day,w,still,put){let n=0,k=0,tl=0,S=null;
    return (t,busy)=>{const now=still||!S;
      if(!S){S=this.pictures(day,w);S.p.then(()=>dispatchEvent(new Event('sim-redraw')));}
      const all=Object.keys(S.names);
      if(S.pics&&(now||!busy))for(const to=now?all.length:n+1;n<all.length&&n<to;n++)put(all[n],S.pics[n]);
      if(n===all.length)k=now?1:Math.min(1,k+Math.abs(t-tl)/.5);
      tl=t;return k;};}
};
