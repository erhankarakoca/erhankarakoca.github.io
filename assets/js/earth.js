/* The Earth that the globes on Home and Research share. Loaded before home.js and research.js.
   EARTH.map(): the map of land, for both themes. The rest is the light theme's Earth: natural colours on raised, softly glazed land, a deep sea,
   light clouds, Türkiye in amber. EARTH.glsl draws it along a ray, so it needs no 3D library: Home runs it in Three.js, Research in
   plain WebGL 2. EARTH.terrain() loads the pictures it is painted from, EARTH.arrival() brings them on the graphics card. */
const EARTH={
  // GLSL ES 3.00, for a fragment shader with highp floats. Two sets of axes, both unit length and right-handed: the viewer's (x to the right, y up, z towards
  // the viewer) and the Earth's own (longitude 0 at +z, east at +x, north at +y).
  glsl:`
// uLand: the map of land (r) and Türkiye (g), its first row in the south. The terrain has its first row in the north: uGround, the colours of the land;
// uData, relief (r), clouds (g) and how shallow the sea is (b). uHas, uTer: whether they are there, 0 to 1. uCl: how much of the clouds shows, uT: seconds
uniform sampler2D uLand,uGround,uData;uniform float uHas,uTer,uCl,uT;uniform vec3 uTr,uTr2;
const vec3 SUN=normalize(vec3(-.52,.62,.72));                   // from the upper left, in front of the globe
const vec3 PLAIN=vec3(.553,.553,.363),FLAT=vec3(.5,0.,.206);    // without the terrain: its average colour, no relief, no clouds, an even sea
const vec3 HALO=vec3(134.,170.,208.)/255.;const float HALOWIDTH=1.15,HALOSTRENGTH=.5416;
// the look, mostly natural with a little porcelain: the land's own colours a little lifted (a power) and more vivid, under a breath of IVORY
const float LIFT=.8936,VIVID=1.0864,GLAZE=.0128;const vec3 IVORY=vec3(.985,.965,.925);
// the sea, from deep to shallow; the haze at the edge of the globe; and how strongly mountains, the shadow of the raised coasts, clouds, haze and Türkiye's amber show
const vec3 DEEP=vec3(.1108,.2785,.4616),SHALLOW=vec3(.3554,.6323,.7154),HAZE=vec3(.7644,.8708,.9728);const float RELIEF=.2868,COASTSHADOW=.3752,CLOUDS=.6,HAZY=.73,AMBER=.7704;
// the Earth at one place. ua: where that is on the maps, dx and dy: how that changes from pixel to pixel; n, v: the ground's normal and the way to the eye
vec3 dayEarth(vec2 ua,vec2 dx,vec2 dy,vec3 n,vec3 v){
  float s=smoothstep(-.55,1.,dot(n,SUN)),glint=max(dot(reflect(-SUN,n),v),0.);
  // land here; land near by; and land up to the left, which throws its shadow here
  vec2 here=uHas*textureGrad(uLand,ua,dx,dy).rg;float ld=smoothstep(.3,.7,here.r),near=uHas*textureGrad(uLand,ua,dx*7.,dy*7.).r,shade=uHas*textureGrad(uLand,ua+vec2(-.0036,.0042),dx*2.6,dy*2.6).r;
  vec3 ground=PLAIN,data=FLAT;float cloud=0.,below=0.;
  if(uTer>0.){vec2 ut=vec2(ua.x,1.-ua.y),tx=vec2(dx.x,-dx.y),ty=vec2(dy.x,-dy.y),drift=vec2(uT*.00045,0.);
    ground=mix(ground,textureGrad(uGround,ut,tx,ty).rgb,uTer);data=mix(data,textureGrad(uData,ut,tx,ty).rgb,uTer);
    cloud=uTer*uCl*textureGrad(uData,ut+drift,tx,ty).g;below=uTer*uCl*textureGrad(uData,ut+drift+vec2(.004,.005),tx,ty).g;}
  float relief=data.r*2.-1.;
  // the land: raised, with a dark foot and a light edge along the coast
  vec3 land=mix(vec3(dot(ground,vec3(.30,.59,.11))),pow(ground,vec3(LIFT)),VIVID);land=mix(land,IVORY,GLAZE);
  land*=mix(vec3(.62,.66,.78),vec3(1.10,1.07,1.02),s)*(1.+RELIEF*relief);land*=1.-.13*(1.-smoothstep(.55,.98,near));
  land+=vec3(1.,.98,.94)*.10*smoothstep(.5,.75,here.r)*(1.-smoothstep(.75,.99,near))*s;
  // the sea: deep, lighter over the shelves, with the raised land's shadow on it
  float shelf=clamp(.55*smoothstep(0.,.62,near)+1.5*data.b-.12,0.,1.);
  vec3 sea=mix(DEEP,SHALLOW,shelf)*mix(vec3(.66,.72,.86),vec3(1.10,1.08,1.05),s)*(1.-COASTSHADOW*shade*(1.-ld));
  // both glazed; clouds with their shadows; haze towards the edge
  vec3 c=mix(sea,land,ld)+(pow(glint,70.)*.34+pow(glint,8.)*.11)*(1.-.6*ld);
  c=mix(c*(1.-.16*below),vec3(mix(.78,1.02,s)),CLOUDS*cloud);c=mix(c,HAZE,HAZY*pow(1.-max(dot(n,v),0.),3.));
  // Türkiye: amber in the west to rose in the east, with a soft light drifting across it and a deeper border
  float tb=uHas*textureGrad(uLand,ua,dx*2.6,dy*2.6).g;
  if(max(here.g,tb)>.002){float lon=ua.x*360.-180.,band=(lon-mod(uT*2.6,46.)-12.)/3.2;vec3 tc=mix(uTr,uTr2,.6*clamp((lon-26.)/19.,0.,1.));
    c=mix(c,tc*(1.+.14*relief)*mix(.8,1.05,s),AMBER*here.g)+tc*exp(-band*band)*here.g*.16;c=mix(c,.72*tc,.85*pow(clamp(4.*tb*(1.-tb),0.,1.),1.15));}
  return c;}
// what a ray from the eye o along d (unit length) meets, in the viewer's axes: the Earth, a ball of radius 1 at 0, or the halo around it. The colour times how much
// it covers, and how much that is (a): 1 on the Earth, about a half next to it, 0 far away. turn: from the viewer's axes to the Earth's; ahead: where the eye looks
vec4 earthAlong(vec3 o,vec3 d,mat3 turn,vec3 ahead){
  vec3 m=o-dot(o,d)*d;float r2=dot(m,m),r=sqrt(r2),cover=clamp((1.-r)/max(fwidth(r),1e-5)+.5,0.,1.);   // m: the ray's closest point to the centre
  // the place met; beside the Earth, its nearest edge, so that the steps from pixel to pixel stay right up to there
  vec3 n=normalize(m-d*sqrt(max(1.-r2,0.))),p=turn*n;float lo=atan(p.x,p.z)/6.2831853,la=asin(clamp(p.y,-1.,1.))/3.1415927+.5;
  vec2 ua=vec2(lo+.5,la),ub=vec2(fract(lo+1.),la),dx=dFdx(ua),dy=dFdy(ua),dxb=dFdx(ub),dyb=dFdy(ub);if(abs(dxb.x)+abs(dyb.x)<abs(dx.x)+abs(dy.x)){dx=dxb;dy=dyb;}
  // the halo: the far side of a shell around the Earth, seen from inside
  float w2=HALOWIDTH*HALOWIDTH,h=r2<w2?HALOSTRENGTH*pow(clamp(2.*dot(m+d*sqrt(w2-r2),ahead)/HALOWIDTH,0.,1.),2.1):0.;vec4 c=vec4(HALO*h,h);
  if(cover>0.)c=mix(c,vec4(dayEarth(ua,dx,dy,n,-d),1.),cover);return c;}`,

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

  // The terrain: [colours of the land, data], painted once for this site, in files 4096 or 2048 pixels wide (w; the first call decides). pics holds both once
  // they are here and decoded. If one fails, the Earth stays plain; the next call tries again.
  pics:null,
  terrain(w){return this.picsP||(this.picsP=Promise.all(['land','data'].map(n=>{const i=new Image();i.src=`/assets/img/earth/${n}-${w}.webp`;return i.decode().then(()=>i);}))
    .then(p=>this.pics=p,()=>this.picsP=null));},
  // How the terrain gets on the graphics card and into view: gives a function to call before every frame, with the scene's time in seconds and whether this is a bad
  // moment (a dive). It returns how much of the terrain shows, 0 to 1. The first call asks for the files. If they are here already (often before Three.js is, and
  // when the light theme comes back), or in a still picture (still), the terrain shows at once. Otherwise the Earth is plain at first; the files are handed to put(i,picture)
  // one per frame, as each takes up to 45 ms, and then they fade in.
  arrival(w,still,put){let n=0,k=0,tl=0,asked=false;
    return (t,busy)=>{const now=still||!asked;
      if(!asked){asked=true;this.terrain(w).then(()=>dispatchEvent(new Event('sim-redraw')));}
      if(this.pics&&(now||!busy))for(const to=now?2:n+1;n<2&&n<to;n++)put(n,this.pics[n]);
      if(n===2)k=now?1:Math.min(1,k+Math.abs(t-tl)/.5);
      tl=t;return k;};}
};
