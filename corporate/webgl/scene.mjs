import {
  AmbientLight, BoxGeometry, CanvasTexture, Color, CylinderGeometry, DirectionalLight,
  Fog, Group, HemisphereLight, InstancedMesh, Mesh, MeshBasicMaterial, MeshStandardMaterial,
  OrthographicCamera, PCFShadowMap, PlaneGeometry, Raycaster, Scene, SphereGeometry, SRGBColorSpace, TorusGeometry,
  TubeGeometry, CatmullRomCurve3, Vector2, Vector3, WebGLRenderer, RepeatWrapping, ACESFilmicToneMapping
} from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const accents=['#59d2a0','#84a995','#cda779','#78adbd','#a3b681','#829db3',
  '#ab967c','#8aa498','#c99879','#afd0be','#8bb8a2','#94a8be'];
const positions=[
  [-7.5,-7.05],[-2.5,-7.05],[2.5,-7.05],[7.5,-7.05],
  [-7.5,-2.35],[7.5,-2.35],[-7.5,2.35],[7.5,2.35],
  [-7.5,7.05],[-2.5,7.05],[2.5,7.05],[7.5,7.05]
];
const vec=(x,y,z)=>new Vector3(x,y,z);
const boxGeometry=new BoxGeometry(1,1,1);
const sphereGeometry=new SphereGeometry(1,12,8);
const tubeGeometry=new CylinderGeometry(1,1,1,12);

function canvasTexture(width,height,draw){
  const canvas=document.createElement('canvas');
  canvas.width=width;canvas.height=height;
  draw(canvas.getContext('2d'),width,height);
  const texture=new CanvasTexture(canvas);
  texture.colorSpace=SRGBColorSpace;
  return texture;
}

function materials(){
  let seed=3721;
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223|0)>>>0)/4294967296;
  const wood=canvasTexture(256,128,(p,w,h)=>{
    const fade=p.createLinearGradient(0,0,0,h);
    fade.addColorStop(0,'#987353');fade.addColorStop(.5,'#c3a279');fade.addColorStop(1,'#806047');
    p.fillStyle=fade;p.fillRect(0,0,w,h);
    for(let i=0;i<180;i++){
      p.strokeStyle=i%2?'rgba(62,35,21,.26)':'rgba(246,215,171,.25)';
      const y=random()*h, bend=(random()-.5)*9;
      p.beginPath();p.moveTo(0,y);p.bezierCurveTo(70,y+bend,140,y-bend,w,y+1);p.stroke();
    }
  });
  const stone=canvasTexture(256,256,(p,w,h)=>{
    p.fillStyle='#aea99b';p.fillRect(0,0,w,h);
    for(let i=0;i<1800;i++){
      p.fillStyle=i%2?'rgba(255,255,255,.08)':'rgba(52,63,57,.08)';
      p.fillRect(random()*w,random()*h,random()*8+1,random()*4+1);
    }
    p.strokeStyle='#77796f';p.strokeRect(1,1,w-2,h-2);
  });
  stone.wrapS=stone.wrapT=RepeatWrapping;stone.repeat.set(12,11);
  const display=canvasTexture(128,72,(p,w,h)=>{
    p.fillStyle='#0c2626';p.fillRect(0,0,w,h);
    p.fillStyle='#376158';for(let j=13;j<h;j+=11)p.fillRect(8,j,w-16,1);
    p.strokeStyle='#7edebb';p.lineWidth=2;p.beginPath();p.moveTo(9,46);
    for(const [x,y] of [[25,39],[41,43],[55,30],[71,33],[90,22],[113,25]])p.lineTo(x,y);
    p.stroke();p.fillStyle='#cee0d9';p.fillRect(8,6,32,3);
  });
  const shadow=canvasTexture(64,64,(p,w,h)=>{
    const gradient=p.createRadialGradient(w/2,h/2,2,w/2,h/2,w/2);
    gradient.addColorStop(0,'rgba(11,19,15,.64)');gradient.addColorStop(.54,'rgba(11,19,15,.38)');
    gradient.addColorStop(1,'rgba(11,19,15,0)');p.fillStyle=gradient;p.fillRect(0,0,w,h);
  });
  const lit=(color,options={})=>new MeshStandardMaterial({color,roughness:.73,...options});
  return {
    oak:lit('#dfb990',{map:wood}), walnut:lit('#8b6552',{map:wood}),
    stone:lit('#adae9e',{map:stone,roughness:.48}), base:lit('#243b33'),
    fabric:lit('#54736a'), couch:lit('#34584c'), cream:lit('#d1c6ad'),
    metal:lit('#344441',{metalness:.62,roughness:.35}), brass:lit('#bc945f',{metalness:.57,roughness:.33}),
    ivory:lit('#e8ded0'), woodTrim:lit('#4a3c34'), foliage:lit('#456d3d'), young:lit('#6c8545'),
    glass:lit('#9dcfc5',{transparent:true,opacity:.22,depthWrite:false,roughness:.21}),
    screen:new MeshBasicMaterial({map:display}),
    gold:lit('#ffe3a9',{emissive:'#edae54',emissiveIntensity:1.05}),
    jade:lit('#429978',{metalness:.46,roughness:.24}),
    glow:lit('#6de7ba',{emissive:'#34c293',emissiveIntensity:1.45,roughness:.32}),
    brainGlass:lit('#56ccaa',{metalness:.55,roughness:.24,transparent:true,opacity:.27,depthWrite:false}),
    shadow:new MeshBasicMaterial({map:shadow,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2}),
    shirts:['#293e53','#31504c','#79554b','#53616c'].map(c=>lit(c)),
    skin:['#d9a178','#aa7658','#ecc3a0','#98694f'].map(c=>lit(c)),
    hair:['#312722','#1e2021','#47352a'].map(c=>lit(c)),
    accents:accents.map(c=>lit(c))
  };
}

function place(parent,geometry,material,x,y,z,width,height,depth){
  const mesh=new Mesh(geometry,material);
  mesh.position.set(x,y,z);mesh.scale.set(width,height,depth);parent.add(mesh);
  return mesh;
}
const cube=(parent,m,x,y,z,w,h,d)=>place(parent,boxGeometry,m,x,y,z,w,h,d);
const bead=(parent,m,x,y,z,w,h,d)=>place(parent,sphereGeometry,m,x,y,z,w,h,d);
const post=(parent,m,x,y,z,w,h,d=w)=>place(parent,tubeGeometry,m,x,y,z,w,h,d);

function shadow(parent,m,x,z,w,d,y=.015){
  const plane=new Mesh(new PlaneGeometry(w,d),m.shadow);
  plane.rotation.x=-Math.PI/2;plane.position.set(x,y,z);parent.add(plane);
}

function plant(parent,m,x,z,size=1){
  const g=new Group();g.position.set(x,0,z);g.scale.setScalar(size);parent.add(g);
  shadow(g,m,0,0,.95,.8);
  post(g,m.cream,0,.21,0,.245,.42);
  post(g,m.woodTrim,0,.427,0,.221,.025);
  for(let i=0;i<7;i++){
    const angle=i*2.4;
    const a=Math.cos(angle),b=Math.sin(angle);
    const leaf=bead(g,i%3?m.foliage:m.young,a*.20,.65+(i%3)*.11,b*.20,.13,.31,.066);
    leaf.rotation.z=a*.74;leaf.rotation.x=-b*.66;
  }
}

function desk(parent,m){
  shadow(parent,m,.15,-.23,2.9,1.9,.03);
  for(const x of [-.86,1.23])for(const z of [-.85,-.03])cube(parent,m.metal,x,.40,z,.067,.79,.067);
  cube(parent,m.walnut,.18,.764,-.45,2.38,.21,.97);
  cube(parent,m.oak,.18,.895,-.45,2.48,.072,1.06);
  cube(parent,m.walnut,.62,.48,-.62,.58,.50,.49);
  for(const y of [.37,.55])cube(parent,m.brass,.62,y,-.367,.20,.019,.025);
  post(parent,m.metal,-.18,.936,-.70,.15,.022);
  cube(parent,m.metal,-.18,1.065,-.70,.035,.25,.035);
  cube(parent,m.metal,-.18,1.28,-.70,.79,.46,.044);
  const panel = new Mesh(new PlaneGeometry(.73,.405),m.screen);
  panel.position.set(-.18,1.286,-.675);parent.add(panel);
  cube(parent,m.metal,-.18,.946,-.21,.50,.026,.146);
  for(let i=0;i<4;i++)cube(parent,m.cream,-.18,.96,-.262+.022*i,.46,.005,.006);
  bead(parent,m.metal,.17,.953,-.21,.058,.028,.085);
  cube(parent,m.ivory,-.75,.949,-.24,.23,.035,.33);
  cube(parent,m.brass,-.69,.975,-.25,.018,.018,.235);
  post(parent,m.brass,1.05,.951,-.74,.14,.022);
  post(parent,m.brass,1.05,1.18,-.74,.024,.45);
  const lamp=post(parent,m.gold,.99,1.43,-.74,.142,.087);
  lamp.rotation.z=.17;
  post(parent,m.cream,.75,.99,-.23,.055,.10);
  const cup=bead(parent,m.woodTrim,.75,1.04,-.23,.049,.008,.049);cup.rotation.y=.2;
}

function executive(parent,m,index){
  const g=new Group();g.position.set(-.12,0,.45);parent.add(g);
  const chair=new Group();chair.position.set(-.07,0,.47);parent.add(chair);
  shadow(chair,m,0,.02,1.2,1.1,.035);
  post(chair,m.metal,0,.30,0,.048,.45);
  for(let i=0;i<5;i++){
    const arm=cube(chair,m.metal,0,.10,0,.071,.052,.68);
    arm.rotation.y=i*Math.PI*2/5;
    bead(chair,m.metal,.35*Math.sin(arm.rotation.y),.074,.35*Math.cos(arm.rotation.y),.046,.046,.046);
  }
  cube(chair,m.couch,0,.52,0,.56,.11,.49);
  cube(chair,m.couch,0,.79,.21,.56,.52,.10);
  for(const side of [-1,1]){
    cube(chair,m.metal,side*.33,.66,.01,.035,.25,.031);
    cube(chair,m.couch,side*.33,.78,.01,.07,.038,.24);
  }
  const cloth=m.shirts[index%4],skin=m.skin[index%4],hair=m.hair[index%3];
  for(const side of [-1,1]){
    bead(g,cloth,side*.126,.43,-.094,.100,.114,.23);
    bead(g,cloth,side*.126,.26,-.206,.087,.206,.088);
    bead(g,m.metal,side*.126,.076,-.267,.091,.066,.139);
  }
  bead(g,cloth,0,.76,.008,.226,.251,.129);
  bead(g,m.ivory,0,.897,-.098,.086,.116,.041);
  const tie=cube(g,m.accents[index],0,.865,-.137,.031,.135,.012);tie.rotation.z=.12;
  const head=new Group();head.position.set(0,1.12,-.035);g.add(head);
  post(head,skin,0,-.158,0,.058,.13);
  bead(head,skin,0,0,0,.118,.145,.103);
  for(const side of [-1,1]){
    bead(head,skin,side*.114,-.004,.002,.026,.042,.024);
    bead(head,m.metal,side*.043,-.013,-.097,.012,.009,.010);
  }
  bead(head,skin,0,-.034,-.100,.028,.032,.026);
  bead(head,hair,0,.083,.026,.129,.082,.109);
  if(index%3===0)bead(head,hair,0,-.01,.070,.124,.137,.050);
  const hands=[];
  for(const side of [-1,1]){
    const arm=new Group();arm.position.set(side*.187,.882,-.003);g.add(arm);hands.push(arm);
    const sleeve=bead(arm,cloth,side*.027,-.104,-.065,.071,.145,.073);sleeve.rotation.x=.47;
    const lower=bead(arm,cloth,side*.046,-.159,-.194,.051,.070,.139);lower.rotation.y=side*.23;
    bead(arm,m.ivory,side*.030,-.155,-.284,.048,.043,.036);
    bead(arm,skin,side*.015,-.151,-.315,.053,.037,.073);
  }
  return {head,hands,phase:'idle'};
}

function room(scene,m,position,index){
  const [x,z]=position;
  const root=new Group();root.position.set(x,0,z);scene.add(root);
  const side=z>4?-1:1;
  // Front offices look toward the atrium.
  if(side<0)root.rotation.y=Math.PI;
  shadow(root,m,0,0,5.2,4.6,.006);
  cube(root,m.woodTrim,0,.005,0,4.56,.065,3.71);
  for(let i=0;i<6;i++)cube(root,m.oak,-1.9+i*.76,.046,0,.754,.015,3.66);
  cube(root,m.fabric,.05,.058,-.05,3.26,.013,2.35);
  cube(root,m.accents[index],0,.071,1.80,4.46,.026,.036);
  for(const flip of [-1,1]){
    const px=flip*2.25;
    cube(root,m.metal,px,.12,0,.08,.17,3.70);
    cube(root,m.glass,px,.72,-.54,.027,1.14,2.56);
    for(const zz of [-1.83,-.55,.75])cube(root,m.metal,px,.70,zz,.045,1.25,.052);
    cube(root,m.metal,px,1.35,-.54,.054,.052,2.58);
  }
  cube(root,m.walnut,0,.66,-1.82,4.53,1.20,.09);
  cube(root,m.brass,0,1.29,-1.81,4.57,.042,.14);
  cube(root,m.gold,0,1.16,-1.74,3.95,.018,.029);
  for(const x of [-1.63,1.64])cube(root,m.metal,x,.6,-1.74,.037,1.07,.028);
  cube(root,m.walnut,-1.66,.34,-1.31,.80,.58,.49);
  cube(root,m.oak,-1.66,.655,-1.31,.86,.047,.54);
  for(let i=0;i<5;i++){
    cube(root,i%2?m.accents[index]:m.cream,-1.95+i*.113,.78+(i%3)*.034,-1.35,.083,.24+(i%3)*.06,.194);
  }
  cube(root,m.metal,1.34,.89,-1.745,.69,.45,.025);
  cube(root,m.accents[index],1.34,.91,-1.728,.58,.35,.016);
  cube(root,m.brass,1.35,.94,-1.715,.34,.026,.011);
  desk(root,m);
  plant(root,m,1.75,-1.13,1.02);plant(root,m,-1.75,1.21,.68);
  if(index%2===0){
    cube(root,m.couch,1.65,.32,.89,.68,.43,.72);
    cube(root,m.couch,1.65,.63,1.19,.69,.42,.13);
    cube(root,m.cream,1.65,.562,.89,.59,.073,.53);
  }else{
    post(root,m.brass,1.68,.225,.89,.05,.45);
    post(root,m.oak,1.68,.46,.89,.32,.052);
    post(root,m.ivory,1.68,.56,.88,.069,.14);
  }
  const person=executive(root,m,index);
  return {root,person,anchor:vec(x,.86,z+.92*side),floor:vec(x,.06,z)};
}

function brain(scene,m){
  const g=new Group();scene.add(g);
  shadow(g,m,0,0,5.5,4.7,.023);
  for(const [r,y,h,mat] of [[3,.09,.16,m.woodTrim],[2.72,.22,.14,m.jade],[2.66,.306,.034,m.brass],
      [2.46,.37,.15,m.metal],[2.15,.47,.058,m.glow],[1.97,.55,.13,m.jade]]){
    post(g,mat,0,y,0,r,h);
  }
  for(let i=0;i<8;i++){
    const angle=i*Math.PI/4;
    post(g,m.brass,Math.cos(angle)*2.35,1.04,Math.sin(angle)*2.35,.043,1.20);
    bead(g,m.gold,Math.cos(angle)*2.35,1.67,Math.sin(angle)*2.35,.066,.054,.066);
  }
  post(g,m.brainGlass,0,1.12,0,2.27,1.06);
  const skeleton=new Group();skeleton.position.y=1.73;g.add(skeleton);
  for(const side of [-1,1]){
    bead(skeleton,m.jade,side*.54,.16,0,.69,.51,.70);
    for(let i=0;i<9;i++){
      const points=[];
      for(let j=0;j<=32;j++){
        const a=j*Math.PI/16;
        const radius=.61+.055*Math.sin(4*a+i);
        points.push(vec(side*.52+Math.cos(a)*radius,.12+Math.sin(a)*.46,
          (i-4)*.139+.072*Math.sin(3*a+i)));
      }
      skeleton.add(new Mesh(new TubeGeometry(new CatmullRomCurve3(points),32,.019,4,false),m.glow));
    }
  }
  const rim=new Mesh(new TorusGeometry(2.31,.027,6,56),m.glow);
  rim.rotation.x=-Math.PI/2;rim.position.y=1.64;g.add(rim);
  for(const x of [-3.35,3.35])for(const z of [-2.7,2.7])plant(g,m,x,z,1.35);
}

function batchStatic(scene, preserve,shadowMaterial){
  const sources=new Map();
  scene.updateMatrixWorld(true);
  scene.traverse(node=>{
    if(!node.isMesh||(node.material.transparent&&node.material!==shadowMaterial)||preserve.has(node))return;
    const list=sources.get(node.material)||[];
    list.push(node);sources.set(node.material,list);
  });
  for(const [material,nodes] of sources){
    if(nodes.length<2)continue;
    const geometries=nodes.map(node=>node.geometry.clone().applyMatrix4(node.matrixWorld));
    const geometry=mergeGeometries(geometries);
    geometries.forEach(item=>item.dispose());
    if(!geometry)continue;
    for(const node of nodes){
      node.removeFromParent();
      if(![boxGeometry,tubeGeometry,sphereGeometry].includes(node.geometry))node.geometry.dispose();
    }
    scene.add(new Mesh(geometry,material));
  }
}

function instancePoses(scene, animated) {
  const groups=new Map();
  for(const node of animated){
    if(!node.isMesh)continue;
    const key=node.geometry.id+':'+node.material.id;
    const group=groups.get(key)||[];
    group.push(node);groups.set(key,group);
    node.visible=false;
  }
  return [...groups.values()].map(nodes=>{
    const instances=new InstancedMesh(nodes[0].geometry,nodes[0].material,nodes.length);
    instances.frustumCulled=false;
    scene.add(instances);
    return {instances,nodes};
  });
}

export function mount(surface,{select,moveEnd}){
  const renderer=new WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'});
  const mobile=matchMedia('(max-width:700px)');
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  const scene=new Scene(), camera=new OrthographicCamera(-12,12,8,-8,.1,110);
  const controls=new OrbitControls(camera,renderer.domElement);
  const canvas=renderer.domElement;
  const m=materials(), rooms=positions.map((position,index)=>room(scene,m,position,index));
  const transfers=[];
  const animated=new Set();
  for(const {person} of rooms)for(const joint of [person.head,...person.hands])joint.traverse(node=>animated.add(node));
  let frame=0,width=0,height=0,disposed=false,paused=false,lastFrame=0,onScreen=true,gestures=false;
  let pointer,roles=[];
  const labelNodes=new Map();
  const label=surface.querySelector('.hq-brain-caption');

  scene.background=new Color('#101b19');
  scene.fog=new Fog('#101b19',59,100);
  renderer.outputColorSpace=SRGBColorSpace;
  renderer.toneMapping=ACESFilmicToneMapping;renderer.toneMappingExposure=1.43;
  scene.add(new AmbientLight('#dfc7a0',.40),new HemisphereLight('#dcecf2','#37473a',2.00));
  const sun=new DirectionalLight('#ffe4b6',2.3);sun.position.set(-12,20,-9);scene.add(sun);
  const fill=new DirectionalLight('#9dc9d3',.67);fill.position.set(8,6,12);scene.add(fill);
  cube(scene,m.base,0,-.34,0,20.25,.66,19.18);
  const plaza=new Mesh(new PlaneGeometry(20,18.99),m.stone);plaza.rotation.x=-Math.PI/2;plaza.position.y=.001;scene.add(plaza);
  for(const x of [-4.87,4.87])cube(scene,m.brass,x,.008,0,.025,.012,18.9);
  for(const z of [-4.62,4.62])cube(scene,m.brass,0,.008,z,19.9,.012,.025);
  for(const z of [-4.52,4.52])for(const x of [-3.8,3.8])plant(scene,m,x,z,1.15);
  brain(scene,m);
  batchStatic(scene,animated,m.shadow);
  const poses=instancePoses(scene,animated);
  if(!mobile.matches){
    renderer.shadowMap.enabled=true;
    renderer.shadowMap.type=PCFShadowMap;
    renderer.shadowMap.autoUpdate=false;
    renderer.shadowMap.needsUpdate=true;
    sun.castShadow=true;
    sun.shadow.mapSize.set(1024,1024);
    Object.assign(sun.shadow.camera,{left:-16,right:16,top:16,bottom:-16,near:.5,far:50});
    sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.normalBias=.035;
    scene.traverse(node=>{
      if(!node.isMesh||node.material.transparent||animated.has(node))return;
      node.receiveShadow=true;
      node.castShadow=node.material!==m.stone&&node.material!==m.base;
    });
  }

  canvas.className='hq-webgl';
  canvas.setAttribute('aria-hidden','true');
  surface.prepend(canvas);
  controls.minZoom=.73;controls.maxZoom=3.15;controls.enableDamping=!motion.matches;
  controls.minPolarAngle=.30;controls.maxPolarAngle=1.20;
  controls.panSpeed=.72;controls.rotateSpeed=.48;controls.zoomSpeed=.78;
  controls.enablePan=true;
  controls.addEventListener('change',requestRender);
  controls.addEventListener('start',()=>{gestures=true;requestRender()});
  controls.addEventListener('end',()=>{gestures=false;requestRender()});

  function reset(){
    controls.target.set(0,.1,0);camera.position.set(7.8,27,33);
    camera.zoom=1;camera.updateProjectionMatrix();controls.update();requestRender();
  }
  function resize(){
    const size=surface.getBoundingClientRect();
    if(!size.width||!size.height)return;
    width=size.width;height=size.height;
    renderer.setPixelRatio(Math.min(devicePixelRatio,mobile.matches?1.35:1.65));
    renderer.setSize(width,height,false);
    const aspect=width/height;
    const span=mobile.matches?Math.max(12,11.7/aspect):Math.max(9.65,12.65/aspect);
    camera.left=-span*aspect;camera.right=span*aspect;camera.top=span;camera.bottom=-span;
    camera.updateProjectionMatrix();requestRender();
  }
  function project(node, point){
    if(!node)return;
    const screen=point.clone().project(camera);
    node.style.left=((screen.x+1)*50)+'%';node.style.top=((1-screen.y)*50)+'%';
    node.style.visibility=Math.abs(screen.x)<1&&Math.abs(screen.y)<1?'visible':'hidden';
  }
  function requestRender(){
    if(!disposed&&!paused&&onScreen&&!frame&&!document.hidden)frame=requestAnimationFrame(render);
  }
  function render(now){
    frame=0;
    if(disposed||paused||!onScreen||document.hidden)return;
    if(mobile.matches&&!gestures&&now-lastFrame<30){requestRender();return}
    lastFrame=now;
    controls.update();
    const busy=rooms.filter(({person})=>['working','reviewing'].includes(person.phase));
    const activePeople=new Set(busy.map(room=>room.person));
    for(const {person} of rooms){
      const active=!motion.matches&&activePeople.has(person);
      person.head.rotation.x=active?Math.sin(now/760)*.10:0;
      for(const [index,hand] of person.hands.entries())hand.rotation.x=active?Math.sin(now/150+index*2)*.11:0;
    }
    for(let i=transfers.length-1;i>=0;i--){
      const entry=transfers[i], progress=(now-entry.start)/2200;
      if(progress>=1||motion.matches){
        scene.remove(entry.mesh);entry.mesh.material.dispose();transfers.splice(i,1);moveEnd(entry.id);
      }else{
        const center=vec(0,2.2,0);
        entry.mesh.position.copy(progress<.5?entry.startPoint.clone().lerp(center,progress*2):center.lerp(entry.endPoint,(progress-.5)*2));
      }
    }
    scene.updateMatrixWorld(true);
    for(const {instances,nodes} of poses){
      nodes.forEach((node,index)=>instances.setMatrixAt(index,node.matrixWorld));
      instances.instanceMatrix.needsUpdate=true;
    }
    renderer.render(scene,camera);
    surface.dataset.rendered='true';
    surface.dataset.drawCalls=renderer.info.render.calls;
    surface.dataset.triangles=renderer.info.render.triangles;
    for(let i=0;i<roles.length;i++)project(labelNodes.get(roles[i]),rooms[i].anchor);
    project(label,vec(0,1.04,2.64));
    if((!motion.matches&&busy.length)||transfers.length)requestRender();
  }

  const observer=new ResizeObserver(resize);observer.observe(surface);
  const intersection=new IntersectionObserver(([entry])=>{onScreen=entry.isIntersecting;requestRender()});
  intersection.observe(surface);
  const onVisibility=()=>requestRender();
  document.addEventListener('visibilitychange',onVisibility);
  motion.addEventListener('change',onVisibility);
  canvas.addEventListener('pointerdown',event=>{pointer={x:event.clientX,y:event.clientY}});
  canvas.addEventListener('pointercancel',()=>{pointer=null});
  canvas.addEventListener('pointerup',event=>{
    if(!pointer||Math.hypot(event.clientX-pointer.x,event.clientY-pointer.y)>6)return;
    const r=surface.getBoundingClientRect();
    const p=new Vector2((event.clientX-r.left)/width*2-1,-(event.clientY-r.top)/height*2+1);
    const ray=new Raycaster();ray.setFromCamera(p,camera);
    if(Math.abs(ray.ray.direction.y)<.001)return;
    const floor=ray.ray.at(-ray.ray.origin.y/ray.ray.direction.y,new Vector3());
    const index=positions.findIndex(([x,z])=>Math.abs(x-floor.x)<2.27&&Math.abs(z-floor.z)<1.86);
    if(index>=0&&roles[index])select(roles[index]);
    pointer=null;
  });
  reset();resize();
  return {
    setState(entries,labels){
      roles=entries.map(x=>x.role);labelNodes.clear();
      labels.forEach((node,role)=>labelNodes.set(role,node));
      entries.forEach((entry,i)=>{rooms[i].person.phase=entry.phase});requestRender();
    },
    transfer(id,from,to){
      const a=roles.indexOf(from),b=roles.indexOf(to);
      if(a<0||b<0||motion.matches||paused)return false;
      const pulse=new Mesh(sphereGeometry,m.glow.clone());pulse.scale.setScalar(.12);scene.add(pulse);
      const startPoint=rooms[a].floor.clone();startPoint.y=1.45;
      const endPoint=rooms[b].floor.clone();endPoint.y=1.45;
      transfers.push({id,start:performance.now(),mesh:pulse,startPoint,endPoint});
      requestRender();return true;
    },
    reset,
    zoom(factor){camera.zoom=Math.max(controls.minZoom,Math.min(controls.maxZoom,camera.zoom*factor));camera.updateProjectionMatrix();requestRender()},
    translate(dx,dy){const delta=vec(dx,0,dy);controls.target.add(delta);camera.position.add(delta);controls.update();requestRender()},
    rotate(){
      camera.position.sub(controls.target).applyAxisAngle(vec(0,1,0),Math.PI/4).add(controls.target);
      controls.update();requestRender();
    },
    suspend(value){paused=value;if(!value){resize();requestRender()}},
    dispose(){
      if(disposed)return;
      disposed=true;cancelAnimationFrame(frame);observer.disconnect();intersection.disconnect();controls.dispose();
      document.removeEventListener('visibilitychange',onVisibility);motion.removeEventListener('change',onVisibility);
      const geometry=new Set(),texture=new Set(),mat=new Set();
      scene.traverse(node=>{
        if(node.geometry)geometry.add(node.geometry);
        if(node.material){mat.add(node.material);if(node.material.map)texture.add(node.material.map)}
      });
      geometry.delete(boxGeometry);geometry.delete(tubeGeometry);geometry.delete(sphereGeometry);
      geometry.forEach(x=>x.dispose());texture.forEach(x=>x.dispose());mat.forEach(x=>x.dispose());
      sun.shadow.dispose();renderer.dispose();renderer.forceContextLoss();canvas.remove();
    }
  };
}

window.YallaWebGL={mount};
