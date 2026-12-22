// Casa Niebla: menú de pantalla completa, raya del enlace activo y transición entre páginas
(()=>{
const PAGINAS=[
  ['La casa','index.html','assets/exterior.webp'],
  ['Interiores','interiores.html','assets/sala.webp'],
  ['Plano','plano.html','assets/plano3d/plano.webp'],
  ['Ubicación','ubicacion.html','assets/anochecer.webp'],
];
const aqui=(location.pathname.split('/').pop()||'index.html');
const nav=document.querySelector('nav.main');
const raiz=document.documentElement;

// raya dorada bajo el enlace activo (viaja de un enlace a otro al cambiar de página)
nav.querySelector('.links a.on')?.insertAdjacentHTML('beforeend','<i class="raya"></i>');

// botón y menú
let burger=nav.querySelector('.burger');
if(!burger){burger=document.createElement('button');burger.className='burger';burger.innerHTML='<i></i><i></i><i></i>';nav.appendChild(burger)}
burger.setAttribute('aria-label','Menú');burger.setAttribute('aria-expanded','false');
const menu=document.createElement('div');menu.id='menu';menu.setAttribute('aria-hidden','true');
menu.innerHTML=`<ol>${PAGINAS.map(([n,h],i)=>`<li><a href="${h}" data-i="${i}"${h===aqui?' class="on"':''}><small>0${i+1}</small>${n}</a></li>`).join('')}</ol>
  <div class="vista">${PAGINAS.map(([,h,img])=>`<img alt="" loading="lazy" src="${img}"${h===aqui?' class="on"':''}>`).join('')}</div>
  <div class="pie"><a href="ubicacion.html#visita">AGENDAR VISITA</a><a href="plano.html">VER EL PLANO 3D</a></div>`;
document.body.appendChild(menu);
const fotos=menu.querySelectorAll('.vista img');
menu.querySelectorAll('li a').forEach(a=>a.addEventListener('pointerenter',()=>fotos.forEach((f,i)=>f.classList.toggle('on',i==a.dataset.i))));
const abrir=si=>{raiz.classList.toggle('menu-on',si);burger.setAttribute('aria-expanded',si);menu.setAttribute('aria-hidden',!si)};
burger.addEventListener('click',()=>abrir(!raiz.classList.contains('menu-on')));
addEventListener('keydown',e=>{if(e.key==='Escape')abrir(false)});

// sin transición nativa entre documentos (Firefox): fundido hecho a mano al salir
if(!('CSSViewTransitionRule' in window)){
  raiz.classList.add('sin-vt');
  addEventListener('click',e=>{
    const a=e.target.closest('a[href]');
    if(!a||e.metaKey||e.ctrlKey||a.target||a.origin!==location.origin||a.pathname===location.pathname)return;
    e.preventDefault();raiz.classList.add('saliendo');setTimeout(()=>location.href=a.href,420);
  });
  addEventListener('pageshow',e=>{if(e.persisted)raiz.classList.remove('saliendo')});
}
addEventListener('pageshow',e=>{if(e.persisted)abrir(false)});  // volver con "atrás" no deja el menú abierto

// la página siguiente se descarga al pasar el mouse por el enlace: el cambio se siente instantáneo
if(HTMLScriptElement.supports?.('speculationrules')){
  const s=document.createElement('script');s.type='speculationrules';
  s.textContent=JSON.stringify({prefetch:[{where:{href_matches:'/*.html'},eagerness:'moderate'}]});
  document.head.appendChild(s);
}
})();
