/* A projected circular orbit. Split the ring at the nodes so the globe occludes its rear arc. */
(() => {
  const svg = document.querySelector('.orbital-svg');
  if (!svg) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const $ = id => svg.querySelector('#'+id);
  const create = (name, props, parent) => {
    const el = document.createElementNS(svg.namespaceURI, name);
    Object.entries(props).forEach(([k,v]) => el.setAttribute(k,v));
    parent.appendChild(el);
    return el;
  };
  const move = (el,v) => el.setAttribute('transform',v);
  const pi = Math.PI, tau=pi*2, sin=Math.sin, cos=Math.cos;
  let seed=817;
  const random=()=> (seed=seed*16807%2147483647)/2147483647;
  const layers=[0,1,2].map(()=>create('g',{},$('dust')));
  const stars=Array.from({length:94},(_,i)=>{
    const z=i%3, phase=random()*tau, x=20+random()*440,y=60+random()*330;
    const star=create('circle',{cx:x,cy:y,r:.45+z*.28+random()*.5,fill:['#a3cfff','#56ecd4','#f8f9ff'][z]},layers[z]);
    return {star,phase};
  });
  const ringHalves=[$('farRing'),$('nearRing')];
  for (const [i,g] of ringHalves.entries()){
    for(const [r,width,color,alpha] of [[175,17,'#36cbfa',.06],[182,.8,'#79e6ff',.7],[174,9,i?'url(#ringFront)':'url(#ringBack)',1],[166,1.2,'#c1fffb',.68],[158,2,'#4bacff',.35]]){
      const a='M '+(i?r:-r)+' 0 A '+r+' '+r+' 0 0 1 '+(i?-r:r)+' 0';
      create('path',{d:a,stroke:color,'stroke-width':width,opacity:alpha,'vector-effect':'non-scaling-stroke'},g);
    }
  }
  const point=$('moon'), glow=$('aurora');
  const tracers=Array.from({length:26},(_,i)=>create('circle',{r:2.7-i*.08,fill:'#cbfff6',opacity:.78*(1-i/26)},$('trail')));
  const orbits=[['amber',188,96,-28,.04,.23],['blue',156,128,24,3.3,-.31],['violet',156,128,24,.2,-.31]];
  let x=0,y=0,px=0,py=0,progress=0,target=0,visible=false,t=0,last=0,id=0;
  function render(){
    const a=-16+progress*68+sin(t*.48)*5+px*9;
    const flatten=.295+.125*sin(progress*5.2+t*.42)+py*.065;
    const rot='translate(240 225) rotate('+a+')';
    ringHalves.forEach(g=>move(g,rot+' scale(1 '+flatten+')'));
    move($('bands'),'rotate('+(a*.63)+' 240 225)');
    move($('starlight'),'translate('+(px*9+progress*12)+' '+(py*6-progress*20)+')');
    move(glow,'translate('+(px*17)+' '+(py*15)+')');
    layers.forEach((g,i)=>move(g,'translate('+((i+1)*(px*4-5*progress))+' '+((i+1)*(py*3+progress*14))+')'));
    stars.forEach(({star,phase})=>star.setAttribute('opacity',.42+.32*sin(t*1.4+phase+progress*(5+phase))));
    const angle=2.22+t*.54+progress*6.4+px*.18;
    const rad=a*pi/180;
    function orbit(el,theta){
      const dx=174*cos(theta),dy=174*flatten*sin(theta);
      move(el,'translate('+(240+dx*cos(rad)-dy*sin(rad))+' '+(225+dx*sin(rad)+dy*cos(rad))+')');
      el.style.visibility=sin(theta)<0&&Math.hypot(dx,dy)<76?'hidden':'visible';
    }
    orbit(point,angle);
    tracers.forEach((el,i)=>orbit(el,angle-.026*(i+1)));
    orbits.forEach(([key,rx,ry,tilt,initial,speed])=>{
      const theta=initial+speed*(t+progress*16);
      move($(key),'translate('+(rx*cos(theta))+' '+(ry*sin(theta))+')');
      move($(key).parentNode,'translate(240 225) rotate('+(tilt+speed*progress*110+px*6)+')');
    });
  }
  function frame(now){
    id=0;
    if (!visible||document.hidden||reduced.matches)return;
    const dt=Math.min(.05,(now-(last||now))/1000);
    last=now;t+=dt;
    const weight=1-Math.exp(-dt*9);
    px+=(x-px)*weight;py+=(y-py)*weight;progress+=(target-progress)*weight;
    render();id=requestAnimationFrame(frame);
  }
  function scroll(){
    const box=svg.getBoundingClientRect();
    const offset=box.top+scrollY;
    const start=Math.max(0,offset-innerHeight*.74);
    target=Math.min(1,Math.max(0,(scrollY-start)/(offset+box.height*.65-start)));
  }
  function refresh(){
    cancelAnimationFrame(id);last=0;scroll();
    if(reduced.matches){px=py=progress=t=0;render();return}
    if(visible&&!document.hidden){progress=target;id=requestAnimationFrame(frame)}
  }
  svg.addEventListener('pointermove',e=>{
    if(e.pointerType==='touch'||reduced.matches)return;
    const r=svg.getBoundingClientRect();
    x=(e.clientX-r.left)/r.width*2-1;y=(e.clientY-r.top)/r.height*2-1;
  });
  svg.addEventListener('pointerleave',()=>{x=y=0});
  addEventListener('scroll',scroll,{passive:true});
  addEventListener('resize',scroll);
  document.addEventListener('visibilitychange',refresh);
  reduced.addEventListener('change',refresh);
  new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;refresh()}).observe(svg);
  render();
})();
