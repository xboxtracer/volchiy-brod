import * as THREE from 'three';
import {art} from './art.js';
import {names,angle,dist,wrap} from './game.js';
import {road,river,width,campX,campZ,bounds,random} from './world.js';
const $=id=>document.getElementById(id),clamp=THREE.MathUtils.clamp;
const icon=(id,style='')=>`<i class="ico ${style}">${art(id)}</i>`;
const key=text=>`<kbd>${text}</kbd>`;
const rule='<div class="rule"><i></i></div>';
const tabs={inventory:['I','Снаряжение','bag'],book:['B','Энциклопедия','book'],map:['M','Карта','map'],pause:['Esc','Меню','crest']};
const inventory={
  none:['Одежда','Лён и шерсть. Не сковывает движений, но не защищает от клинка.','Защита','0 %'],
  leather:['Лёгкий комплект','Дублёная кожа, наплечники и наручи лесного дозора. Позволяет быстро перекатываться.','Защита','24 %'],
  steel:['Тяжёлый комплект','Стальные пластины и шлем гарнизона. Снижает скорость на 10 %, перекат расходует 32 ед. сил вместо 23.','Защита','46 %'],
  sword:['Правая рука','Прямой клинок путника. Быстрый взмах, обратный рез и колющий выпад. Хорош против стаи.','Урон','27 / 49'],
  axe:['Правая рука','Топор с широким лезвием. Сильнее меча, но дольше замах и выше расход сил. Без щита его держат двумя руками, с щитом — одной. Рубит с размаху и сверху, без колющего выпада.','Урон','37 / 67'],
  shield:['Левая рука','Прикрывает от стрел и ударов спереди. Удерживайте ПКМ, чтобы закрыться. Из блока тоже можно ударить: щит на время удара опускается в боевую стойку, а если ПКМ не отпущена — снова поднимается. Для парирования нажмите F.','Блок','100 %'],
  flask:['Расходуемое','Настой тысячелистника в дорожной склянке. Пейте там, где враг не прервёт вас ударом. Запас пополняется у костра.','Лечение','+56'],
};
const stories=[
  ['crest','Северный тракт','Поручение','На единственной дороге к северным селениям встали разбойники. Вы — воин речной стражи. Разбейте их лагерь и верните дорогу купцам.','За красным указателем у реки стоит сундук с кожаным доспехом и щитом. Дальше на север — стая, охотничья телега и стан за частоколом. Побеждать зверей необязательно.'],
  ['wolf','Серый волк','Звери • 48 здоровья','Обитает в чаще к северу от брода. Волки атакуют по очереди, стараясь зайти сбоку. Перед прыжком зверь припадает к земле.','Отступайте так, чтобы видеть всю стаю. Быстрый взмах может задеть нескольких волков сразу.'],
  ['bear','Бурый медведь','Звери • 194 здоровья','Охраняет логово у брошенной телеги. Медведь держится особняком и не бросает атаку после лёгкого удара.','Сразу после замаха уходите перекатом вбок. Сильный удар заставит зверя отшатнуться. На телеге рядом с логовом охотник оставил сундук с топором.'],
  ['bandit','Разбойник','Люди • 83 здоровья','Вооружён мечом. В стане двое таких часовых. За быстрым выпадом может последовать мощный рубящий удар.','Парируйте на первых мгновениях удара, затем контратакуйте. Ошеломлённый противник получает двойной урон.'],
  ['bow','Лучник','Люди • 61 здоровье','Двое стрелков в красных повязках держат подход к лагерю под прицелом. Если подойдёте вплотную, они отступят.','Прикройтесь щитом или используйте дерево, чтобы укрыться от стрелы. Обходите частокол сбоку.'],
  ['campfire','Дозорные костры','Отдых и поражение','Отдых восстанавливает здоровье и три порции настоя. Костёр становится местом возвращения. Отдых возвращает врагов, но взятые вещи остаются с вами.','После гибели серебро остаётся в кошеле на месте боя. Вернитесь к нему и нажмите E. Если погибнете снова, старый кошель будет утерян.'],
  ['shield','Школа щита','Боевые приёмы','Зелёная полоса показывает запас выносливости. Отпускайте щит между ударами: так силы восстанавливаются быстрее. При полном истощении блок ломается.','Нажмите Q для захвата цели. Щит защищает только спереди. Из блока можно бить — щит на миг опустится в стойку. Ударьте на бегу или сразу после переката, чтобы выполнить выпад мечом или рубящий рывок топором. С топором без щита воин держит оружие двумя руками. В середине переката удар и стрела не причинят вреда.'],
  ['steel','Трофеи стражи','Снаряжение','Кожаный комплект ждёт у брода, стальной — в глубине разбойничьего стана. Сундук с топором стоит восточнее тропы, у телеги в Медвежьем логу.','Найденные вещи надеваются сразу. Откройте снаряжение клавишей I и выберите предмет, чтобы сменить его или снять.']
];
const controls=[['W A S D','Движение'],['Мышь / ← →','Камера'],['Shift','Бег'],['Пробел','Перекат'],['ЛКМ / J','Лёгкий удар'],['Shift + ЛКМ / L','Сильный удар'],['Удар на бегу / после переката','Выпад / рубящий рывок'],['ПКМ / K','Блок щитом'],['F','Парирование'],['Q / СКМ','Захват цели'],['R / 1','Выпить настой'],['E','Действие'],['I · B · M','Вещи · книга · карта'],['H / Esc','Помощь и пауза'],['Колесо','Дальность камеры']];
const directions=['С','СВ','В','ЮВ','Ю','ЮЗ','З','СЗ'];
// Масштаб карты: пикселей на метр. MAP_ZOOM — ближний вид, Kmin — вся карта целиком.
const MAP_ZOOM=2.92,MAP_MAX=7;
function gauge(id){return `<div class="gauge ${id}"><em></em><i id="${id}"></i><b></b></div>`;}
function equipment(s){return `<button class="tile ${s.shield?'':'empty'}" data-go="inventory" title="Щит · ПКМ">${icon('shield')}<small>ПКМ</small></button><button class="tile selected" data-go="inventory" title="Сменить оружие">${icon(s.weapon)}<small>ЛКМ</small></button><button class="tile" data-go="heal" title="Выпить травяной настой">${icon('flask')}<small>R</small><strong id="count">${s.flasks}</strong></button>`;}
export function createUI(g,camera){
  const app=$('app'),menu=$('menu'),s=g.s;
  app.innerHTML=`<div class="shade"></div><div id="wound"></div>
  <div class="health"><button class="medallion" data-go="inventory" title="Воин · Снаряжение">${art('crest')}</button><div class="vitals"><div class="label">Воин <span id="hpCount">100 / 100</span></div>${gauge('hp')}${gauge('sp')}</div></div>
  <div class="compass"><div id="dial">${Array.from({length:40},(_,i)=>`<i>${i%5?'':directions[i/5]}</i>`).join('')}</div><b></b><em id="bearing"></em></div>
  <div class="place"><div id="location"></div>${rule}<button id="objective" data-go="map"></button></div>
  <div id="enemyLayers"></div><div class="quick"><div id="loadout"></div><div id="weaponName"></div></div>
  <div class="shortcuts"><div class="purse">${icon('coin')}<span id="coins">0</span></div><div class="nav">${[['I','Инвентарь','inventory'],['B','Энциклопедия','book'],['M','Карта','map'],['Esc','Меню','pause']].map(([k,n,id])=>`<button data-go="${id}">${key(k)}${n}</button>`).join('')}</div></div>
  <div id="prompt"></div><div id="toast"></div><div id="guide">${key('W A S D')} Движение <span>·</span> ${key('H')} Управление</div>`;
  let selected=s.weapon,chapter=0,prev='',outfit='',oldNotice,mapCenter=null,mapZoom=MAP_ZOOM,helpT=13;
  const enemyUI=g.enemies.map(e=>{const el=document.createElement('div');el.className='foe';el.hidden=true;el.innerHTML=`<span>${names[e.kind]}</span><i><b></b></i><strong></strong><em></em>`;$('enemyLayers').appendChild(el);return el;});
  const pos=new THREE.Vector3(),dial=[...$('dial').children],prompt=$('prompt');let lastYaw=Infinity;
  const set=(id,str)=>{let e=$(id);if(e.textContent!==String(str))e.textContent=str;};
  function draw(){
    if(g.mode!==prev)renderMenu();if(g.mode)return;
    let gear=[s.weapon,s.shield,s.armor].join();if(gear!==outfit){outfit=gear;$('loadout').innerHTML=equipment(s);set('weaponName',names[s.weapon]);}
    set('location',g.region);set('coins',s.coins);set('count',s.flasks);set('hpCount',s.hp+' / 100');$('hp').style.transform=`scaleX(${s.hp/100})`;$('sp').style.transform=`scaleX(${g.stamina/100})`;
    $('wound').style.opacity=g.flash*1.6;
    let [goal,label]=g.objective();if(s.drop&&dist(s.drop,g.p)<80){goal=s.drop;label='Потерянный кошель';}
    set('objective',label+(goal?'   ·   '+Math.ceil(dist(g.p,goal))+' м':''));
    if(abs(g.yaw-lastYaw)>.001){lastYaw=g.yaw;for(let i=0;i<dial.length;i++){const a=wrap(g.yaw+i*Math.PI/20);dial[i].hidden=abs(a)>1.18;if(!dial[i].hidden)dial[i].style.left=(50+a*42)+'%';}}
    $('bearing').hidden=!goal;if(goal)$('bearing').style.left=(50+clamp(wrap(g.yaw-angle(g.p,goal)),-1.04,1.04)*42)+'%';
    let use=g.interact,cmd=use?({chest:'Открыть сундук',fire:'Отдохнуть у костра',drop:'Забрать серебро'}[use.kind]):'';
    if(cmd!==prompt.dataset.cmd){prompt.dataset.cmd=cmd;prompt.innerHTML=cmd?`${key('E')} ${cmd}`:'';}prompt.hidden=!cmd;
    $('guide').hidden=g.time>helpT||!!cmd||!!g.notice||g.aggro;
    if(g.notice?.end<g.time)g.notice=null;
    if(g.notice!==oldNotice){oldNotice=g.notice;$('toast').innerHTML=g.notice?icon(g.notice.icon)+`<span>${g.notice.text}</span>`:'';$('toast').hidden=!g.notice;}
    for(let e of g.enemies){let el=enemyUI[e.id],d=dist(g.p,e.pos);if(!e.hp||d>24||(!e.aggro&&d>11)){el.hidden=true;continue;}
      pos.copy(e.pos);pos.y+=e.kind==='wolf'?1.39:2.17;pos.project(camera);el.hidden=pos.z>1||pos.z<0||abs(pos.x)>1||abs(pos.y)>1;if(el.hidden)continue;
      el.style.left=(50+pos.x*50)+'%';el.style.top=(50-pos.y*50)+'%';el.classList.toggle('locked',e===g.lock);el.classList.toggle('danger',['light','heavy','shoot'].includes(e.action)&&e.progress<.5);
      el.children[1].firstElementChild.style.width=e.hp/e.maxHp*100+'%';el.children[2].textContent=e.hurt>0?e.damage:'';
    }
  }
  function mode(m){if(g.mode==='death'&&m!=='death')return;if(!s.hp)return;
    if(m==='heal'){g.mode='';g.tryAction('heal');}else{g.mode=m===g.mode?'':m;if(m==='inventory')selected=s.weapon;if(m==='map'){mapZoom=MAP_ZOOM;mapCenter=null;}}
    renderMenu();
  }
  function renderMenu(){
    prev=g.mode;menu.hidden=!prev;app.hidden=!!prev;g.clear();
    if(!prev){menu.innerHTML='';return;}if(document.pointerLockElement)document.exitPointerLock();
    if(['death','victory','restart'].includes(prev)){
      let dead=prev==='death',win=prev==='victory';menu.innerHTML=`<section class="result ${dead?'lost':''}">${icon(dead?'sword':'crest')}${rule}<h1>${dead?'Вы пали':win?'Тракт свободен':'Новый поход?'}</h1><p>${dead?s.drop?'Кошель с серебром остался на месте гибели.':'Снаряжение осталось при вас.':win?'Разбойники разбиты. Путь к северным селениям открыт.':'Все находки и прогресс этого похода будут потеряны.'}</p><button class="primary" data-go="${dead?'respawn':win?'close':'new'}">${dead?'Вернуться к привалу':win?'Продолжить исследование':'Начать заново'}</button>${!win&&!dead?'<button class="plain" data-go="pause">Отмена</button>':''}</section>`;return;
    }
    menu.innerHTML=`<section class="panel"><header><div class="brand">${icon('crest')}<span>Волчий брод<small>Северный тракт</small></span></div><nav>${Object.entries(tabs).map(([id,[k,n]])=>`<button class="${prev===id?'current':''}" data-go="${id}">${key(k)}${n}</button>`).join('')}</nav><button class="close" data-go="close" title="Закрыть">×</button></header><div class="body" id="page"></div><footer><span>Воин &nbsp; · &nbsp; ${g.region}</span><span>${icon('coin')}${s.coins}</span></footer></section>`;
    if(prev==='inventory')bag();if(prev==='book')book();if(prev==='map')map();if(prev==='pause')pause();
  }
  const worn=id=>s.armor===id||s.weapon===id||id==='shield'&&s.shield;
  function bag(){
    const d=inventory[selected];let itemIds=['sword','axe','shield','none','leather','steel','flask'];
    $('page').innerHTML=`<div class="bag"><div class="list"><h2>Инвентарь</h2><small>Предметы &nbsp; ${s.owned.length} / 7</small><div class="grid">${itemIds.map(id=>{let on=s.owned.includes(id);return `<button ${on?`data-item="${id}" title="${names[id]}"`:'disabled title="Ещё не найдено"'} class="slot ${selected===id?'active':''} ${worn(id)?'worn':''}">${icon(id)}${id==='flask'?`<b>×${s.flasks}</b>`:''}</button>`;}).join('')}</div><small>Характеристики</small><div class="stats"><div>Здоровье <b>${s.hp} / 100</b></div><div>Защита <b>${inventory[s.armor][3]}</b></div><div>Оружие <b>${names[s.weapon]}</b></div><div>Щит <b>${s.shield?'Надет':'Нет'}</b></div></div></div>
      <article>${icon(selected,'large')}<small>${d[0]} ${worn(selected)?' · Надето':''}</small><h2>${names[selected]}</h2>${rule}<p>${d[1]}</p><div class="value">${d[2]} <b>${d[3]}</b></div><button class="primary" data-go="wear" ${g.action!=='idle'||worn(selected)&&[s.weapon,'none'].includes(selected)?'disabled':''}>${g.action!=='idle'?'Завершите действие':selected==='flask'?'Выпить':worn(selected)?[s.weapon,'none'].includes(selected)?'Используется':'Снять':'Надеть'}</button></article></div>`;
  }
  function book(){let [id,title,kind,text,tip]=stories[chapter];$('page').innerHTML=`<div class="journal"><div class="list"><h2>Энциклопедия</h2><div class="chapters">${stories.map(([ic,n],i)=>`<button data-chapter="${i}" class="${chapter===i?'active':''}">${icon(ic)}${n}</button>`).join('')}</div></div><article>${icon(id,'large')}<small>${kind}</small><h2>${title}</h2>${rule}<p>${text}</p><p class="tip">${tip}</p></article></div>`;}
  function pause(){$('page').innerHTML=`<div class="pause"><div class="list"><small>Игра приостановлена</small><h2>Привал</h2><p>${g.software?'Программная 3D-графика (CPU). Игра работает без WebGL.':'Аппаратный режим WebGL.'} Смена режима перезапустит игру с сохранением.</p><button class="primary" data-go="close">Продолжить</button><button class="plain" data-go="quality">Графика: ${g.fast?'быстрая':'детальная'}</button><button class="plain" data-go="renderer">${g.software?'Попробовать WebGL':'Запустить без WebGL'}</button><button class="plain" data-go="restart">Начать заново</button></div><article><h2>Управление</h2><div class="bindings">${controls.map(([k,t])=>`<div><span>${t}</span>${key(k)}</div>`).join('')}</div></article></div>`;}
  // Зерно пергамента и лес хранятся в мировых координатах: при перетаскивании
  // и масштабировании они движутся вместе с дорогой, рекой и метками.
  let grain=null,forest=null;
  function grainTile(){
    if(grain)return grain;
    const tile=document.createElement('canvas');tile.width=tile.height=160;
    const c=tile.getContext('2d'),r=random(29);
    for(let i=0;i<560;i++){c.fillStyle=r()>.5?'rgba(81,53,18,.09)':'rgba(255,248,218,.17)';const s=.7+r()*2.4;c.fillRect(r()*160,r()*160,s,s);}
    return grain=tile;
  }
  function treeField(){
    if(forest)return forest;
    const r=random(19),out=[];
        for(let i=0;i<60000;i++){const k=r(),x=bounds.left+r()*(bounds.right-bounds.left),z=bounds.top+r()*(bounds.bottom-bounds.top),l=2.6+r()*3.8;if(k>.94)continue;out.push(x,z,l);}
    return forest=out;
  }
  function map(){
    let marks=[['Воин',g.p,'#f7dc99'],['Первый сундук',g.chests[0]],['Волчья чаща',{x:road(-60),z:-60}],['Медвежий лог',g.chests[2]],['Стан разбойников',{x:campX,z:campZ}],['Ларец стражи',g.chests[1]]];if(s.drop)marks.push(['Кошель',s.drop]);
    const width=bounds.right-bounds.left,height=bounds.bottom-bounds.top,spaced=n=>String(n).replace(/\B(?=(\d{3})+(?!\d))/g,' ');
    $('page').innerHTML=`<div class="map"><div class="list"><small>${spaced(height)} × ${spaced(width)} метров</small><h2>Карта тракта</h2><div class="locations">${marks.map(([n,o],i)=>`<button data-loc="${i}"><span>${i?i:'◆'} &nbsp; ${n}</span><b>${Math.round(dist(o,g.p))} м</b></button>`).join('')}</div><p>▲ Костёр &nbsp;&nbsp; ◇ Сундук</p><p>ЛКМ — перемещать &nbsp;·&nbsp; колесо мыши — масштаб</p></div><div class="mapArt"><canvas id="chart" width="900" height="800"></canvas></div></div>`;
    $('page').querySelectorAll('[data-loc]').forEach(b=>b.onclick=()=>{mapCenter=marks[+b.dataset.loc][1];if(mapZoom<1.6)mapZoom=MAP_ZOOM;map();});
    const canvas=$('chart'),Kmin=Math.min(860/width,760/height);
    let K=clamp(mapZoom,Kmin,MAP_MAX);
    function centerNow(){
      const hw=450/K,hh=400/K,c=mapCenter||{x:g.p.x,z:g.p.z-62};
      return {x:hw*2>=width?(bounds.left+bounds.right)/2:clamp(c.x,bounds.left+hw,bounds.right-hw),z:hh*2>=height?(bounds.top+bounds.bottom)/2:clamp(c.z,bounds.top+hh,bounds.bottom-hh)};
    }
    function drawMap(){
      if(!canvas.isConnected)return;
      const c=canvas.getContext('2d'),center=centerNow();
      const X=x=>450+(x-center.x)*K,Z=z=>400+(z-center.z)*K;
      const sx=X(bounds.left),sz=Z(bounds.top),sw=width*K,sh=height*K;
      c.fillStyle='#221a12';c.fillRect(0,0,900,800);
      c.save();c.beginPath();c.rect(sx,sz,sw,sh);c.clip();
      c.fillStyle='#d3b983';c.fillRect(sx,sz,sw,sh);
      c.save();c.translate(X(0),Z(0));c.fillStyle=c.createPattern(grainTile(),'repeat');c.fillRect(sx-X(0),sz-Z(0),sw,sh);c.restore();
      const x0=max(bounds.left,center.x-450/K),x1=Math.min(bounds.right,center.x+450/K),z0=max(bounds.top,center.z-400/K),z1=Math.min(bounds.bottom,center.z+400/K);
      const trees=treeField(),n=trees.length/3,stride=max(1,Math.ceil(n*max(0,x1-x0)*max(0,z1-z0)/(width*height)/2400));
      c.fillStyle='#43552a66';
      for(let i=0;i<n;i+=stride){
        const x=trees[i*3],z=trees[i*3+1];if(x<x0||x>x1||z<z0||z>z1)continue;
        const h=clamp(trees[i*3+2]*K,3.4,44),px=X(x),pz=Z(z);
        c.beginPath();c.moveTo(px,pz-h);c.lineTo(px-h*.49,pz);c.lineTo(px+h*.49,pz);c.fill();
      }
      function trace(fn,col,size){c.beginPath();for(let j=-10;j<820;j+=2){let z=(j-400)/K+center.z;c.lineTo(X(fn(z)),j);}c.strokeStyle=col;c.lineWidth=size;c.stroke();}
      trace(river,'#517b7b',max(4,K*16));trace(river,'#85a79b',max(2,K*13));trace(road,'#765129',max(4,K*3.25));trace(road,'#ebd5a3',max(1,K*1.95));
      c.restore();
      c.strokeStyle='#584021';c.lineWidth=2;c.strokeRect(sx,sz,sw,sh);
      const near=K>1.3,ms=near?clamp(K/MAP_ZOOM,.8,1.15):1;
      function mark(o,text,col,sz=16*ms){let x=X(o.x),z=Z(o.z);c.beginPath();c.arc(x,z,sz,0,Math.PI*2);c.fillStyle=col;c.fill();c.fillStyle='#ffebbb';c.textAlign='center';c.font=`bold ${Math.round(sz*1.4)}px Georgia`;c.fillText(text,x,z+sz*.46);}
      for(let o of g.camps)mark(o,'▲','#8d4726',near?16*ms:9);
      for(let o of g.chests)if(!s.opened.includes(o.i))mark(o,'◇','#614224',near?15*ms:6);
      if(near)marks.slice(1).forEach(([,o],i)=>mark(o,i+1,'#7d2d20',16*ms));
      mark(g.p,'◆','#183c42',near?20*ms:17);
      // Компас и масштабная линейка — поверх карты, на светлой подложке из пергамента.
      c.save();
      c.fillStyle='rgba(214,189,138,.88)';c.strokeStyle='rgba(80,52,28,.45)';c.lineWidth=1.5;
      c.beginPath();c.arc(815,106,48,0,Math.PI*2);c.fill();c.stroke();
      c.fillStyle='#50341c';c.textAlign='center';c.font='30px Spectral';c.fillText('С',815,82);
      c.beginPath();c.moveTo(815,92);c.lineTo(796,146);c.lineTo(815,128);c.lineTo(834,146);c.closePath();c.fill();
      const bars=[10,20,50,100,200,500,1000];let bar=bars[0];for(const d of bars)if(d*K<=150)bar=d;
      const bw=bar*K;
      c.fillStyle='rgba(214,189,138,.88)';c.fillRect(36,718,bw+34,58);c.strokeStyle='rgba(80,52,28,.45)';c.strokeRect(36,718,bw+34,58);
      c.fillStyle='#50341c';c.textAlign='left';c.font='26px Spectral';c.fillText(bar+' м',52,745);c.fillRect(52,760,bw,4);
      c.restore();
    }
    let drag=null,pending=0;
    const paint=()=>{if(!pending)pending=requestAnimationFrame(()=>{pending=0;drawMap();});};
    canvas.addEventListener('pointerdown',e=>{
      if(e.button!==0)return;e.preventDefault();
      mapCenter=centerNow();drag={id:e.pointerId,x:e.clientX,y:e.clientY};
      try{canvas.setPointerCapture(e.pointerId);}catch{}canvas.classList.add('dragging');
    });
    canvas.addEventListener('pointermove',e=>{
      if(!drag||e.pointerId!==drag.id)return;
      const rect=canvas.getBoundingClientRect();if(!rect.width||!rect.height)return;
      const dx=(e.clientX-drag.x)*900/rect.width,dz=(e.clientY-drag.y)*800/rect.height;
      drag.x=e.clientX;drag.y=e.clientY;
      mapCenter=centerNow();mapCenter={x:mapCenter.x-dx/K,z:mapCenter.z-dz/K};mapCenter=centerNow();
      paint();
    });
    const release=e=>{if(!drag||e.pointerId!==drag.id)return;drag=null;canvas.classList.remove('dragging');};
    canvas.addEventListener('pointerup',release);canvas.addEventListener('pointercancel',release);
    // Колесо мыши меняет масштаб вокруг точки под курсором; режим «весь уровень» не нужен.
    canvas.addEventListener('wheel',e=>{
      e.preventDefault();
      const rect=canvas.getBoundingClientRect();if(!rect.width||!rect.height)return;
      const px=(e.clientX-rect.left)*900/rect.width,pz=(e.clientY-rect.top)*800/rect.height,center=centerNow();
      const wx=center.x+(px-450)/K,wz=center.z+(pz-400)/K;
      const dy=e.deltaMode===1?e.deltaY*33:e.deltaMode===2?e.deltaY*800:e.deltaY;
      const next=clamp(K*Math.exp(-dy*.0015),Kmin,MAP_MAX);if(Math.abs(next-K)<1e-4)return;
      K=next;mapZoom=K;mapCenter={x:wx-(px-450)/K,z:wz-(pz-400)/K};mapCenter=centerNow();
      paint();
    },{passive:false});
    drawMap();
  }
  function click(e){let b=e.target.closest('button');if(!b||b.disabled)return;let d=b.dataset;
    if(d.item){selected=d.item;bag();return;}if(d.chapter){chapter=+d.chapter;book();return;}
    switch(d.go){case undefined:return;case 'respawn':g.respawn();renderMenu();break;case 'new':g.newRun();break;case 'close':mode('');break;
      case 'wear':if(selected==='flask')mode('heal');else {g.equip(selected);bag();}break;
      case 'renderer':g.changeRenderer();break;
      case 'quality':g.quality(!g.fast);pause();break;default:mode(d.go);}
  }
  menu.addEventListener('click',click);app.addEventListener('click',click);
  return {draw,mode,renderMenu};
}
const {abs,max}=Math;
