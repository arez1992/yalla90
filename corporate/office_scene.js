/* Original procedural 3D geometry for YALLA90, no remote assets. */
(() => {
  function scene(project, vector, parent, rotation) {
    const face = (vertices, fill, stroke='none') => parent.append(vector('polygon', {
      points: vertices.map(p=>project(...p).join(',')).join(' '), fill, stroke, 'stroke-width': .48
    }));
    const horizontal = (x,y,w,d,z,fill,stroke) => face(
      [[x,y,z],[x+w,y,z],[x+w,y+d,z],[x,y+d,z]],fill,stroke);
    function solid(x,y,w,d,z,h,colors) {
      const edges=[[x,y],[x+w,y],[x+w,y+d],[x,y+d]];
      for(const side of [(5-rotation)%4,(6-rotation)%4]){
        const a=edges[side],b=edges[(side+1)%4];
        face([[...a,z],[...b,z],[...b,z+h],[...a,z+h]],colors[side%2+1]);
      }
      horizontal(x,y,w,d,z+h,colors[0]);
    }
    const wood=['#aa8053','#604738','#80553c'];
    const dark=['#324137','#172823','#24332c'];
    const metal=['#526456','#293932','#354c40'];
    const light=['#fff0bb','#d1a964','#ad814c'];
    const glass=['#385a4c','#254138','#304e43'];
    function plant(x,y,scale=1,z=0){
      solid(x,y,.13*scale,.13*scale,z,5*scale,metal);
      const [px,py]=project(x+.065*scale,y+.065*scale,z+10*scale);
      for(const [dx,dy,r,c] of [[0,-4,6,'#31552d'],[-4,0,4,'#4b7130'],[4,-1,4,'#638447'],[0,2,4,'#28462f']]){
        parent.append(vector('ellipse',{cx:px+dx*scale,cy:py+dy*scale,rx:r*scale,ry:r*.68*scale,fill:c}));
      }
    }
    function room(x,y,index,accent,phase,role){
      horizontal(x-.47,y-.44,.94,.88,0,'#473f32','#796951');
      for(let n=0;n<9;n++){
        const xx=x-.46+n*.102;
        horizontal(xx,y-.43,.098,.86,1,['#645341','#6f583f','#5f503f'][(n+index)%3]);
      }
      // The back two walls change with the camera so the room stays cut away.
      const walls=[
        [x-.47,y-.44,.94,.035],[x+.435,y-.44,.035,.88],
        [x-.47,y+.405,.94,.035],[x-.47,y-.44,.035,.88]
      ];
      for(const side of [(7-rotation)%4,(4-rotation)%4]){
        const [wx,wy,ww,wd]=walls[side];
        solid(wx,wy,ww,wd,0,25,glass);
        solid(wx,wy,ww,wd,25,2,metal);
        for(let n=1;n<=3;n++){
          const xx=ww>wd?wx+n*.22:wx;
          const yy=ww>wd?wy:wy+n*.20;
          solid(xx,yy,.026,.026,2,24,metal);
        }
      }
      horizontal(x-.38,y-.31,.7,.62,1,index%3===0?'#404b42':'#3c4538','#697556');
      solid(x-.37,y-.36,.19,.14,1,25,dark);
      for(let n=0;n<3;n++){
        solid(x-.355,y-.35,.16,.10,5+n*7,1,wood);
        solid(x-.345+n*.026,y-.337,.026,.045,6+n*7,4,[accent,'#4d524a','#686e54']);
      }
      plant(x+.29,y-.35,.88);
      const variant=index%4;
      if(variant===0){
        solid(x+.24,y+.27,.15,.11,1,4,wood);
        solid(x+.25,y+.28,.12,.08,5,3,['#728a62','#526049','#616a52']);
      }else if(variant===1){
        solid(x-.35,y+.07,.14,.19,1,8,metal);
        solid(x-.34,y+.08,.12,.17,8,2,['#a88f66','#6b6048','#847750']);
      }else if(variant===2){
        solid(x+.26,y+.19,.115,.16,1,12,wood);
        solid(x+.265,y+.195,.1,.14,13,1,['#d1c7a5','#867d61','#a3997d']);
      }else{
        solid(x-.36,y+.08,.105,.14,1,18,dark);
        solid(x-.34,y+.095,.070,.105,18,2,['#738b8d','#4e6a69','#5f7c78']);
      }
      const [sx,sy]=project(x+.21,y+.21,0);
      parent.append(vector('ellipse',{cx:sx,cy:sy,rx:37,ry:12,fill:'#1b231d',opacity:.48}));
      for(const dx of [-.29,.26]) for(const dy of [-.17,.025]) solid(x+dx,y+dy,.034,.034,0,14,metal);
      solid(x-.32,y-.2,.65,.28,13,3,wood);
      solid(x-.14,y-.16,.24,.04,16,12,dark);
      solid(x-.125,y-.112,.21,.012,18,8,['#6cdabb','#194738','#387971']);
      solid(x-.14,y-.077,.18,.061,16,.8,metal);
      solid(x+.21,y-.15,.025,.025,16,8,metal);
      solid(x+.165,y-.18,.11,.09,24,2,light);
      const [lx,ly]=project(x+.22,y-.125,15);
      parent.append(vector('ellipse',{cx:lx,cy:ly,rx:18,ry:8,fill:'#ffd98a',opacity:.16,'pointer-events':'none'}));
      solid(x-.30,y-.068,.085,.065,16,1,['#d5c39a','#756747','#a79570']);
      solid(x+.07,y+.19,.20,.20,2,5,dark);
      solid(x+.07,y+.34,.20,.04,7,12,metal);
      const [px,py]=project(x+.17,y+.27,17);
      const person=vector('g',{'data-executive':role,'data-phase':phase,transform:`translate(${px} ${py})`});
      const skin=['#d9986c','#a26749','#ebba92','#b28164'][index%4];
      person.append(vector('path',{d:'M-11 8l2-10 6-3h7l6 3 2 10-8 5h-8z',fill:'#28372f',stroke:'#627667','stroke-width':.7}),
        vector('path',{d:'M-4-3 0 5 4-3z',fill:'#eadcc4'}),vector('path',{d:'M0 0l2 3-1 5-2-2z',fill:accent}),
        vector('path',{d:'M-8 0-12 7l-2 2m22-9 4 5 3 1',class:'hq-gesture',stroke:skin,'stroke-width':2.4,fill:'none','stroke-linecap':'round'}),
        vector('ellipse',{cx:0,cy:-9,rx:5.2,ry:6.9,fill:skin}),
        vector('path',{d:index%3===1?'M-6-8q-1-10 6-10t6 10l-3-4-3 2-5-2z':'M-5-9q-2-7 5-8 7 0 5 8l-2-4-6 1z',fill:'#26231e'}),
        vector('path',{d:'M-3-9h1m4 0h1m-4 3h2',stroke:'#654737','stroke-width':.8}));
      parent.append(person);
      plant(x-.37,y+.25,.72);
      horizontal(x-.46,y+.393,.92,.028,1,accent);
    }
    function atrium() {
      solid(-2.08,-2.14,4.16,4.28,-18,18,['#454d43','#152421','#28362c']);
      for(let x=-2.04;x<2.00;x+=.25)for(let y=-2.10;y<2.10;y+=.25){
        const shade=(Math.round((x+2.04)*4)+Math.round((y+2.1)*4))%3;
        horizontal(x,y,.245,.244,0,['#66675b','#6d6c60','#747164'][shade]);
      }
      for(const x of [-.98,.98]) horizontal(x-.011,-1.95,.022,3.9,1,'#d5b781');
      for(const y of [-1.04,1.04]) horizontal(-1.88,y-.011,3.76,.022,1,'#d5b781');
      for(const [x,y] of [[-.93,-1.05],[.82,-1.05],[-.93,1.00],[.82,1.00]]) plant(x,y,1.42);
    }
    function brain(label){
      const ring=(radius,z)=>Array.from({length:12},(_,i)=>[Math.cos(i*Math.PI/6)*radius,Math.sin(i*Math.PI/6)*radius,z]);
      const layer=(r,z,h,palette)=>{
        const base=ring(r,z),top=ring(r,z+h);
        for(let i=0;i<12;i++) {
          const j=(i+1)%12;
          if(project(...base[i])[0]<project(...base[j])[0])
            face([base[i],base[j],top[j],top[i]],palette[i%2+1],'#457967');
        }
        face(top,palette[0],'#70ab92');
      };
      layer(.68,0,6,['#8a816b','#564e42','#655a4b']);
      layer(.58,6,9,['#34453c','#21372e','#263d33']);
      layer(.49,15,6,['#56ac88','#255e4b','#37765c']);
      layer(.43,21,24,['#275b48','#214338','#265449']);
      const [gx,gy]=project(0,0,49);
      parent.append(vector('ellipse',{cx:gx,cy:gy,rx:40,ry:22,fill:'#40e1a1',opacity:.13}),
        vector('path',{d:`M${gx-23} ${gy}q-11-12 1-19 4-10 17-8 7-10 20-4 14-2 17 9 13 8 2 22l-11 1-7 7-6-7-13 1z`,
          fill:'#257856',stroke:'#86f4bc','stroke-width':1.8}),
        vector('path',{d:`M${gx} ${gy-26}v24m-17-19 7 7-4 8m29-15-7 9 5 7m-20-14 7 4 8-4`,fill:'none',stroke:'#a1f4c8','stroke-width':1.25}));
      const [bx,by]=project(0,0,8);
      parent.append(vector('rect',{x:bx-58,y:by+9,width:116,height:21,rx:5,fill:'#0e231f',stroke:'#47745f'}),
        vector('text',{x:bx,y:by+24,class:'hq-brain-label'},label));
    }
    return {room,atrium,brain};
  }
  window.YallaOfficeScene={scene};
})();
