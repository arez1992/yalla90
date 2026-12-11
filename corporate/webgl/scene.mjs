import {
  AmbientLight, BoxGeometry, Float32BufferAttribute, CanvasTexture, Color, CylinderGeometry, DirectionalLight,
  Fog, Group, HemisphereLight, LatheGeometry, InstancedMesh, Matrix4, Mesh, MeshBasicMaterial, MeshStandardMaterial,
  OrthographicCamera, PCFShadowMap, PlaneGeometry, Raycaster, Scene, SphereGeometry, SRGBColorSpace, TorusGeometry,
  TubeGeometry, CatmullRomCurve3, Vector2, Vector3, WebGLRenderer, RepeatWrapping, ACESFilmicToneMapping
} from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const LEVEL_HEIGHT=4.12;
const roomsByFloor=[
  [['CTO',-1,-1,'technical','#719bbb'],['CDO',1,-1,'data','#60a79f'],
    ['CPO',-1,0,'planning','#9d8ab5'],['EDITOR',1,0,'editorial','#cba16a'],
    ['CMO',-1,1,'creative','#78b78e'],['BD',1,1,'visitors','#bb9b68']],
  [['CFO',-1,-1,'finance','#c7b277'],['CRO',1,-1,'monitoring','#ba8b7a'],
    ['COO',-1,0,'operations','#79aeb2'],['CCO',1,0,'records','#9ba58a'],
    ['CEO',-1,1,'executive','#65b391'],['QA',1,1,'review','#9baebe']]
];
const plans=roomsByFloor.flatMap((level,floor)=>level.map(([role,side,row,style,accent])=>
  ({role,floor,side,row,style,accent,x:side*10.05,z:row*7.02})));
const vec=(x,y,z)=>new Vector3(x,y,z);
const boxGeometry=new BoxGeometry(1,1,1);
const sphereGeometry=new SphereGeometry(1,12,8);
const tubeGeometry=new CylinderGeometry(1,1,1,12);
const fittedJacket=new LatheGeometry([
  [.08,-.28],[.55,-.25],[.59,-.12],[.64,.01],[.87,.19],[.80,.30],[.45,.39],[.08,.41]
].map(([x,y])=>new Vector2(x,y)),12);
const headShape=new LatheGeometry([
  [.15,-.15],[.52,-.13],[.79,-.095],[.89,-.040],[1,.018],[.94,.079],[.70,.129],[.20,.155]
].map(([x,y])=>new Vector2(x,y)),14);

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
    p.fillStyle='#376158';
    for(let j=13;j<h;j+=12)for(let i=10;i<w;i+=16)p.fillRect(i,j,8+(i+j)%6,2);
    p.fillStyle='#8caf9f';p.fillRect(9,7,34,3);
  });
  const wordmark=canvasTexture(256,72,(p,w,h)=>{
    p.fillStyle='#253731';p.fillRect(0,0,w,h);
    p.font='bold 41px system-ui';p.fillStyle='#f2f5f3';p.fillText('YALLA',22,51);
    p.fillStyle='#60c69b';p.fillText('90',154,51);
  });
  const shadow=canvasTexture(64,64,(p,w,h)=>{
    const gradient=p.createRadialGradient(w/2,h/2,2,w/2,h/2,w/2);
    gradient.addColorStop(0,'rgba(11,19,15,.64)');gradient.addColorStop(.54,'rgba(11,19,15,.38)');
    gradient.addColorStop(1,'rgba(11,19,15,0)');p.fillStyle=gradient;p.fillRect(0,0,w,h);
  });
  const lit=(color,options={})=>new MeshStandardMaterial({color,roughness:.73,...options});
  return {
    oak:lit('#dfb990',{map:wood}), walnut:lit('#8b6552',{map:wood}),
    stone:lit('#d5d4cb',{map:stone,roughness:.48}), base:lit('#273437'),
    fabric:lit('#54736a'), couch:lit('#34584c'), cream:lit('#d1c6ad'),
    metal:lit('#344441',{metalness:.62,roughness:.35}), brass:lit('#bc945f',{metalness:.57,roughness:.33}),
    ivory:lit('#e8ded0'), woodTrim:lit('#4a3c34'), foliage:lit('#456d3d'), young:lit('#6c8545'),
    glass:lit('#9dcfc5',{transparent:true,opacity:.22,depthWrite:false,roughness:.21}),
    screen:new MeshBasicMaterial({map:display}),wordmark:new MeshBasicMaterial({map:wordmark}),
    gold:lit('#ffe3a9',{emissive:'#edae54',emissiveIntensity:1.05}),
    jade:lit('#429978',{metalness:.46,roughness:.24}),
    glow:lit('#6de7ba',{emissive:'#34c293',emissiveIntensity:1.45,roughness:.32}),
    brainGlass:lit('#56ccaa',{metalness:.55,roughness:.24,transparent:true,opacity:.27,depthWrite:false}),
    shadow:new MeshBasicMaterial({map:shadow,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2}),
    shirts:['#293e53','#31504c','#79554b','#53616c'].map(c=>lit(c)),
    skin:['#d9a178','#aa7658','#ecc3a0','#98694f'].map(c=>lit(c)),
    hair:['#312722','#1e2021','#47352a'].map(c=>lit(c)),
    accents:plans.map(({accent})=>lit(accent))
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
  place(g,fittedJacket,cloth,0,.748,.008,.254,1,.156);
  bead(g,m.ivory,0,.897,-.098,.086,.116,.041);
  const tie=cube(g,m.accents[index],0,.865,-.137,.031,.135,.012);tie.rotation.z=.12;
  const head=new Group();head.position.set(0,1.12,-.035);g.add(head);
  post(head,skin,0,-.158,0,.058,.13);
  place(head,headShape,skin,0,0,0,.118,1,.103);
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

function screen(parent,m,x,y,z,w=.94,h=.57,angle=0){
  const assembly=new Group();assembly.position.set(x,y,z);assembly.rotation.y=angle;parent.add(assembly);
  cube(assembly,m.metal,0,0,0,w,h,.046);
  const panel=new Mesh(new PlaneGeometry(w-.065,h-.058),m.screen);
  panel.position.z=.027;assembly.add(panel);
  post(assembly,m.metal,0,-h*.68,-.02,.031,.21);
  post(assembly,m.metal,0,-h*.88,-.02,.115,.024);
}

function visitor(parent,m,x,z,direction=0){
  const seat=new Group();seat.position.set(x,0,z);seat.rotation.y=direction;parent.add(seat);
  for(const dx of [-.22,.22])for(const dz of [-.21,.21])cube(seat,m.metal,dx,.25,dz,.038,.48,.038);
  cube(seat,m.couch,0,.49,0,.58,.11,.59);
  cube(seat,m.couch,0,.72,.25,.58,.42,.10);
  for(const side of [-1,1])cube(seat,m.brass,side*.30,.66,.015,.043,.06,.34);
}

function shelf(parent,m,x,z,material){
  cube(parent,m.walnut,x,1.10,z,1.53,2.16,.42);
  for(let row=0;row<4;row++){
    cube(parent,m.oak,x,.33+row*.45,z+.22,1.52,.064,.19);
    for(let book=0;book<6;book++){
      const h=.18+.04*((row+book)%4);
      cube(parent,book%2?material:m.ivory,x-.61+book*.204,.37+row*.45+h*.5,z+.26,.112,h,.083);
    }
  }
}

function planningBoard(parent,m,x,z,material,kind){
  cube(parent,m.metal,x,2.15,z,2.28,1.29,.069);
  cube(parent,m.ivory,x,2.15,z+.043,2.11,1.11,.022);
  for(let i=0;i<3;i++)for(let j=0;j<3;j++){
    const panelWidth=kind==='planning'?.41:.48+j*.06;
    cube(parent,i%2?material:m.fabric,x-.66+j*.67,2.49-i*.34,z+.059,panelWidth,.075+(kind==='creative'?.10:0),.013);
  }
}

function room(level,m,plan,index){
  const {x,z,side,row,style}=plan;
  const root=new Group();root.position.set(x,0,z);level.add(root);
  const accent=m.accents[index];
  // Each room meets the corridor through a break in the interior glass partition.
  cube(root,m.woodTrim,0,.025,0,9.26,.08,6.76);
  for(let i=0;i<10;i++)cube(root,m.oak,-4.18+i*.928,.076,0,.921,.02,6.67);
  cube(root,m.fabric,-.25,.093,-.12,5.54,.022,4.4);
  const inside=-side*4.61,outside=side*4.61;
  for(const [px,span,zz] of [[inside,2.43,-2.15],[inside,2.26,2.23],[outside,6.74,0]]){
    cube(root,m.glass,px,1.57,zz,.04,2.98,span);
    for(const y of [.15,3.11])cube(root,m.metal,px,y,zz,.09,.089,span);
    for(const end of [-1,1])cube(root,m.metal,px,1.62,zz+end*span*.5,.09,3.0,.08);
  }
  cube(root,m.walnut,0,1.64,-3.33,9.23,3.18,row===-1?.17:.105);
  cube(root,m.brass,0,3.28,-3.25,9.26,.047,.114);
  cube(root,m.gold,0,2.87,-3.20,8.74,.037,.032);
  cube(root,accent,inside,.15,.03,.099,.07,1.85);
  const workstation=new Group();workstation.position.set(-.25,.105,-.75);
  workstation.scale.setScalar(style==='executive'?1.74:1.48);
  root.add(workstation);
  desk(workstation,m);
  const person=executive(workstation,m,index);
  if(['technical','monitoring','data','review'].includes(style))
    screen(workstation,m,.56,1.24,-.69,.72,.43,-.14);
  if(['editorial','records','finance'].includes(style))shelf(root,m,-3.30,-3.04,accent);
  if(style==='finance'){
    cube(workstation,m.metal,.49,.955,-.255,.20,.024,.27);
    for(let r=0;r<4;r++)for(let col=0;col<3;col++)
      cube(workstation,m.ivory,.434+col*.050,.972,-.333+r*.050,.025,.007,.022);
  }
  if(['operations','planning','creative','review','data','monitoring'].includes(style))
    planningBoard(root,m,2.57,-3.22,accent,style);
  if(['executive','visitors'].includes(style)){
    visitor(root,m,-1.21,1.90,Math.PI);visitor(root,m,.73,1.90,Math.PI);
  }else{
    visitor(root,m,-2.93,1.50,Math.PI*.5);
    post(root,m.oak,-2.83,.50,.50,.40,.061);
    post(root,m.brass,-2.83,.25,.50,.054,.5);
  }
  if(style==='executive'){
    const logo=new Mesh(new PlaneGeometry(2.85,.80),m.wordmark);
    logo.position.set(2.11,2.45,-3.23);root.add(logo);
  }
  plant(root,m,3.52,-2.51,1.33);
  plant(root,m,3.5,2.6,.95);
  const floorY=plan.floor*LEVEL_HEIGHT;
  return {plan,root,person,anchor:vec(x+inside*.65,floorY+.45,z+.84),floor:vec(x,floorY+.06,z)};
}

function slab(group,m,x,z,w,d){
  cube(group,m.base,x,-.24,z,w,.48,d);
  const floor=new Mesh(new PlaneGeometry(w,d),m.stone);
  floor.rotation.x=-Math.PI/2;
  floor.position.set(x,.007,z);group.add(floor);
}

function architecture(scene,m,levels,roof){
  for(const x of [-10,10])slab(levels[0],m,x,0,10,22);
  slab(scene,m,0,0,10,22);
  for(const x of [-10.0,10.0])slab(levels[1],m,x,0,10,22);
  slab(levels[1],m,0,8.77,10,4.46);
  for(const x of [-3.17,3.17])slab(levels[1],m,x,-8.77,3.66,4.46);
  slab(levels[1],m,0,-10.68,2.68,.64);
  for(const x of [-4.96,4.96])slab(levels[1],m,x*.93,0,.72,13.15);
  for(const [x,z,w,d] of [[-4.25,0,.056,13.15],[4.25,0,.056,13.15],[0,6.59,8.5,.055]]){
    cube(levels[1],m.glass,x,.59,z,w,1.16,d);
    cube(levels[1],m.brass,x,1.19,z,w+.044,.079,d+.041);
    const width=w>d;
    for(let j=-2;j<=2;j++)cube(levels[1],m.metal,x+(width?j*1.68:0),.58,z+(width?0:j*2.55),.071,1.16,.071);
  }
  for(const layer of levels){
    for(const x of [-14.85,-4.89,4.89,14.85])for(const z of [-10.76,10.76])
      cube(layer,m.base,x,1.86,z,.26,3.92,.26);
    for(const x of [-14.89,14.89]){
      cube(layer,m.glass,x,1.76,0,.08,3.5,21.6);
      cube(layer,m.metal,x,3.54,0,.15,.09,21.66);
      for(const z of [-10.75,-7.02,-3.51,0,3.51,7.02,10.75])
        cube(layer,m.metal,x,1.78,z,.13,3.54,.115);
    }
    cube(layer,m.base,0,3.69,-10.79,29.88,.22,.24);
    cube(layer,m.glass,0,1.84,-10.83,29.80,3.48,.13);
    for(const x of [-14,-9.5,-5,0,5,9.5,14])cube(layer,m.metal,x,1.86,-10.71,.13,3.61,.145);
  }
  // The stair belongs to the shared atrium so it remains visible from either floor.
  const stairs=new Group();scene.add(stairs);
  const rise=LEVEL_HEIGHT/20;
  for(let i=0;i<20;i++){
    const height=(i+1)*rise;
    cube(stairs,m.base,0,height-.14,-4.52-i*.303,2.36,.27,.322);
    cube(stairs,m.oak,0,height+.017,-4.52-i*.303,2.33,.037,.315);
    if(i%3===0)for(const x of [-1.15,1.15])
      cube(stairs,m.brass,x,height+.42,-4.52-i*.303,.038,.84,.038);
  }
  const pitch=Math.atan2(LEVEL_HEIGHT,5.76);
  for(const x of [-1.15,1.15]){
    const rail=cube(stairs,m.brass,x,LEVEL_HEIGHT*.53+.80,-7.40,.068,.068,Math.hypot(LEVEL_HEIGHT,5.76));
    rail.rotation.x=pitch;
  }
  for(const x of [-3,3])for(const z of [-6,5.8])plant(levels[0],m,x,z,1.16);
  for(const x of [-3.4,3.4])plant(levels[1],m,x,8.55,.92);
  cube(roof,m.base,0,LEVEL_HEIGHT+3.91,0,30.35,.26,22.36);
  for(const x of [-10,0,10])cube(roof,m.metal,x,LEVEL_HEIGHT+4.06,0,9.74,.055,21.8);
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

function batchStatic(scene,preserve,shadowMaterial,palette,vertexMaterial){
  const sources=new Map();
  scene.updateWorldMatrix(true,true);
  const inverse=new Matrix4().copy(scene.matrixWorld).invert();
  scene.traverse(node=>{
    if(!node.isMesh||(node.material.transparent&&node.material!==shadowMaterial)||preserve.has(node))return;
    const material=palette.has(node.material)?vertexMaterial:node.material;
    const list=sources.get(material)||[];
    list.push(node);sources.set(material,list);
  });
  for(const [material,nodes] of sources){
    if(nodes.length<2)continue;
    const geometries=nodes.map(node=>{
      const geometry=node.geometry.clone().applyMatrix4(node.matrixWorld).applyMatrix4(inverse);
      if(material===vertexMaterial){
        const colors=new Float32Array(geometry.attributes.position.count*3);
        const {r,g,b}=node.material.color;
        for(let i=0;i<colors.length;i+=3){colors[i]=r;colors[i+1]=g;colors[i+2]=b;}
        geometry.setAttribute('color',new Float32BufferAttribute(colors,3));
      }
      return geometry;
    });
    const geometry=mergeGeometries(geometries);
    geometries.forEach(item=>item.dispose());
    if(!geometry)continue;
    for(const node of nodes){
      node.removeFromParent();
      if(![boxGeometry,tubeGeometry,sphereGeometry,fittedJacket,headShape].includes(node.geometry))node.geometry.dispose();
    }
    scene.add(new Mesh(geometry,material));
  }
}

function instancePoses(scene,animated,animatedFloor,palette,instanceMaterial) {
  const groups=new Map();
  for(const node of animated){
    if(!node.isMesh)continue;
    const material=palette.has(node.material)?instanceMaterial:node.material;
    const key=node.geometry.id+':'+material.id+':'+animatedFloor.get(node);
    const group=groups.get(key)||[];
    group.push(node);groups.set(key,group);
    node.visible=false;
  }
  return [...groups.values()].map(nodes=>{
    const first=nodes[0];
    const material=palette.has(first.material)?instanceMaterial:first.material;
    const instances=new InstancedMesh(first.geometry,material,nodes.length);
    if(material===instanceMaterial)nodes.forEach((node,index)=>instances.setColorAt(index,node.material.color));
    instances.frustumCulled=false;
    scene.add(instances);
    return {instances,nodes,floor:animatedFloor.get(nodes[0])};
  });
}

export function mount(surface,{select,moveEnd}){
  const renderer=new WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'});
  const mobile=matchMedia('(max-width:700px)');
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  const scene=new Scene(), camera=new OrthographicCamera(-12,12,8,-8,.1,110);
  const controls=new OrbitControls(camera,renderer.domElement);
  const canvas=renderer.domElement;
  const m=materials(),levels=[new Group(),new Group()],shared=new Group(),roof=new Group();
  levels[1].position.y=LEVEL_HEIGHT;roof.visible=false;
  scene.add(...levels,shared,roof);
  architecture(shared,m,levels,roof);
  const rooms=plans.map((plan,index)=>room(levels[plan.floor],m,plan,index));
  const roomsByRole=new Map(rooms.map(item=>[item.plan.role,item]));
  const transfers=[];
  const animated=new Set(),animatedFloor=new Map();
  for(const {person,plan} of rooms)for(const joint of [person.head,...person.hands])joint.traverse(node=>{
    animated.add(node);animatedFloor.set(node,plan.floor);
  });
  let frame=0,width=0,height=0,disposed=false,paused=false,lastFrame=0,onScreen=true,gestures=false;
  let pointer,view='both',roofVisible=false;
  const labelNodes=new Map();
  const label=surface.querySelector('.hq-brain-caption');

  scene.background=new Color('#10191b');
  scene.fog=new Fog('#10191b',80,108);
  renderer.outputColorSpace=SRGBColorSpace;
  renderer.toneMapping=ACESFilmicToneMapping;renderer.toneMappingExposure=1.43;
  scene.add(new AmbientLight('#dfc7a0',.40),new HemisphereLight('#dcecf2','#37473a',2.00));
  const sun=new DirectionalLight('#ffe4b6',2.3);sun.position.set(-12,20,-9);scene.add(sun);
  const fill=new DirectionalLight('#9dc9d3',.67);fill.position.set(8,6,12);scene.add(fill);
  brain(shared,m);
  // These opaque finishes differ only in color. Keep separate batches for textured,
  // translucent and metallic finishes and retain an independent batch per floor.
  const palette=new Set([m.fabric,m.couch,m.cream,m.ivory,m.woodTrim,m.foliage,m.young,
    ...m.shirts,...m.skin,...m.hair,...m.accents]);
  const vertexMaterial=new MeshStandardMaterial({roughness:.73,vertexColors:true});
  const instanceMaterial=new MeshStandardMaterial({roughness:.73});
  for(const layer of [...levels,shared,roof])batchStatic(layer,animated,m.shadow,palette,vertexMaterial);
  const poses=instancePoses(scene,animated,animatedFloor,palette,instanceMaterial);
  if(!mobile.matches){
    renderer.shadowMap.enabled=true;
    renderer.shadowMap.type=PCFShadowMap;
    renderer.shadowMap.autoUpdate=false;
    renderer.shadowMap.needsUpdate=true;
    sun.castShadow=true;
    sun.shadow.mapSize.set(1024,1024);
    Object.assign(sun.shadow.camera,{left:-21,right:21,top:20,bottom:-20,near:.5,far:50});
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

  const isVisible=floor=>view==='both'||view===String(floor+1);
  function reset(){
    const y=view==='2'?LEVEL_HEIGHT:view==='1'?0:LEVEL_HEIGHT*.48;
    controls.target.set(0,y,0);
    if(view==='both')camera.position.set(15,23,43);
    else camera.position.set(13,y+32,41);
    camera.zoom=1;camera.updateProjectionMatrix();controls.update();requestRender();
  }
  function setFloor(next){
    if(!['both','1','2'].includes(next))return;
    view=next;surface.dataset.level=view;
    levels.forEach((layer,index)=>{layer.visible=isVisible(index)});
    if(view!=='both')roofVisible=false;
    roof.visible=view==='both'&&roofVisible;
    surface.dataset.roof=String(roof.visible);
    poses.forEach(({instances,floor})=>{instances.visible=isVisible(floor)});
    renderer.shadowMap.needsUpdate=true;
    // Filter overlays immediately, including when the scene is outside the viewport.
    for(const item of rooms){
      const node=labelNodes.get(item.plan.role);
      if(node)node.hidden=!isVisible(item.plan.floor);
    }
    reset();
  }
  function resize(){
    const size=surface.getBoundingClientRect();
    if(!size.width||!size.height)return;
    width=size.width;height=size.height;
    renderer.setPixelRatio(Math.min(devicePixelRatio,mobile.matches?1.35:1.65));
    renderer.setSize(width,height,false);
    const aspect=width/height;
    const span=Math.max(mobile.matches?12.4:12.8,(mobile.matches?18.2:17.6)/aspect);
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
    const busy=rooms.filter(({person,plan})=>isVisible(plan.floor)&&['working','reviewing'].includes(person.phase));
    const activePeople=new Set(busy.map(room=>room.person));
    for(const {person} of rooms){
      const active=!motion.matches&&activePeople.has(person);
      person.head.rotation.x=active?(person.phase==='reviewing'?.19+Math.sin(now/980)*.04:Math.sin(now/760)*.10):0;
      for(const [index,hand] of person.hands.entries())hand.rotation.x=active&&person.phase==='working'?Math.sin(now/150+index*2)*.11:0;
    }
    for(let i=transfers.length-1;i>=0;i--){
      const entry=transfers[i], progress=(now-entry.start)/2200;
      if(progress>=1||motion.matches){
        scene.remove(entry.mesh);entry.mesh.material.dispose();transfers.splice(i,1);moveEnd(entry.id);
      }else{
        entry.mesh.position.copy(entry.path.getPointAt(progress));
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
    for(const item of rooms)if(isVisible(item.plan.floor))project(labelNodes.get(item.plan.role),item.anchor);
    project(label,vec(0,1.95,2.64));
    if(roof.visible){
      labelNodes.forEach(node=>{node.style.visibility='hidden'});
      if(label)label.style.visibility='hidden';
    }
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
    const hits=[];
    for(const item of rooms){
      if(!isVisible(item.plan.floor))continue;
      const distance=(item.floor.y-ray.ray.origin.y)/ray.ray.direction.y;
      if(distance<0)continue;
      const intersection=ray.ray.at(distance,new Vector3());
      if(Math.abs(item.plan.x-intersection.x)<4.63&&Math.abs(item.plan.z-intersection.z)<3.38)
        hits.push({role:item.plan.role,distance});
    }
    hits.sort((left,right)=>left.distance-right.distance);
    if(hits.length&&!roof.visible)select(hits[0].role);
    pointer=null;
  });
  setFloor('both');resize();
  return {
    setState(entries,labels){
      labelNodes.clear();
      labels.forEach((node,role)=>labelNodes.set(role,node));
      entries.forEach(entry=>{
        const room=roomsByRole.get(entry.role);
        if(!room)return;
        room.person.phase=entry.phase;
        const node=labelNodes.get(entry.role);
        if(node){node.hidden=!isVisible(room.plan.floor);node.dataset.floor=String(room.plan.floor+1)}
      });
      requestRender();
    },
    setFloor,
    toggleRoof(){
      roofVisible=!roofVisible;
      roof.visible=view==='both'&&roofVisible;
      surface.dataset.roof=String(roof.visible);
      renderer.shadowMap.needsUpdate=true;
      requestRender();
      return roof.visible;
    },
    focus(role){
      const room=roomsByRole.get(role);
      if(!room)return;
      if(!isVisible(room.plan.floor))setFloor(String(room.plan.floor+1));
      const target=room.floor.clone();target.y+=.35;
      const delta=target.sub(controls.target);
      controls.target.addScaledVector(delta,.28);camera.position.addScaledVector(delta,.28);
      controls.update();requestRender();
    },
    transfer(id,from,to){
      const source=roomsByRole.get(from),destination=roomsByRole.get(to);
      if(!source||!destination||motion.matches||paused)return false;
      if(!isVisible(source.plan.floor)&&!isVisible(destination.plan.floor))return false;
      const pulse=new Mesh(sphereGeometry,m.glow.clone());pulse.scale.setScalar(.145);scene.add(pulse);
      const start=source.floor.clone();start.y+=.34;
      const finish=destination.floor.clone();finish.y+=.34;
      const corridor=vec(0,start.y,start.z);
      const exit=vec(0,finish.y,finish.z);
      const route=[start,corridor];
      if(source.plan.floor!==destination.plan.floor){
        const bottom=vec(0,.42,-4.14),top=vec(0,LEVEL_HEIGHT+.43,-10.33);
        route.push(...(source.plan.floor===0?[bottom,top]:[top,bottom]));
      }
      route.push(exit,finish);
      const path=new CatmullRomCurve3(route,false,'catmullrom',.03);
      transfers.push({id,start:performance.now(),mesh:pulse,path});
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
      geometry.delete(boxGeometry);geometry.delete(tubeGeometry);geometry.delete(sphereGeometry);geometry.delete(fittedJacket);geometry.delete(headShape);
      geometry.forEach(x=>x.dispose());texture.forEach(x=>x.dispose());mat.forEach(x=>x.dispose());
      sun.shadow.dispose();renderer.dispose();renderer.forceContextLoss();canvas.remove();
    }
  };
}

window.YallaWebGL={mount};
