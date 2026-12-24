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
  axe:['Правая рука','Топор с широким лезвием. Сильнее меча, но дольше замах и выше расход сил.','Урон','37 / 67'],
  shield:['Левая рука','Прикрывает от стрел и ударов спереди. Удерживайте ПКМ, чтобы закрыться. Для парирования нажмите F.','Блок','100 %'],
  flask:['Расходуемое','Настой тысячелистника в дорожной склянке. Пейте там, где враг не прервёт вас ударом. Запас пополняется у костра.','Лечение','+56'],
};
const stories=[
  ['crest','Северный тракт','Поручение','На единственной дороге к северным селениям встали разбойники. Вы — воин речной стражи. Разбейте их лагерь и верните дорогу купцам.','За красным указателем у реки стоит сундук с кожаным доспехом и щитом. Дальше на север — стая, охотничья телега и стан за частоколом. Побеждать зверей необязательно.'],
  ['wolf','Серый волк','Звери • 48 здоровья','Обитает в чаще к северу от брода. Волки атакуют по очереди, стараясь зайти сбоку. Перед прыжком зверь припадает к земле.','Отступайте так, чтобы видеть всю стаю. Быстрый взмах может задеть нескольких волков сразу.'],
  ['bear','Бурый медведь','Звери • 194 здоровья','Охраняет логово у брошенной телеги. Медведь держится особняком и не бросает атаку после лёгкого удара.','Сразу после замаха уходите перекатом вбок. Сильный удар заставит зверя отшатнуться. На телеге рядом с логовом охотник оставил сундук с топором.'],
  ['bandit','Разбойник','Люди • 83 здоровья','Вооружён мечом. В стане двое таких часовых. За быстрым выпадом может последовать мощный рубящий удар.','Парируйте на первых мгновениях удара, затем контратакуйте. Ошеломлённый противник получает двойной урон.'],
  ['bow','Лучник','Люди • 61 здоровье','Двое стрелков в красных повязках держат подход к лагерю под прицелом. Если подойдёте вплотную, они отступят.','Прикройтесь щитом или используйте дерево, чтобы укрыться от стрелы. Обходите частокол сбоку.'],
  ['campfire','Дозорные костры','Отдых и поражение','Отдых восстанавливает здоровье и три порции настоя. Костёр становится местом возвращения. Отдых возвращает врагов, но взятые вещи остаются с вами.','После гибели серебро остаётся в кошеле на месте боя. Вернитесь к нему и нажмите E. Если погибнете снова, старый кошель будет утерян.'],
  ['shield','Школа щита','Боевые приёмы','Зелёная полоса показывает запас выносливости. Отпускайте щит между ударами: так силы восстанавливаются быстрее. При полном истощении блок ломается.','Нажмите Q для захвата цели. Щит защищает только спереди. В середине переката удар и стрела не причинят вреда.'],
  ['steel','Трофеи стражи','Снаряжение','Кожаный комплект ждёт у брода, стальной — в глубине разбойничьего стана. Сундук с топором стоит восточнее тропы, у телеги в Медвежьем логу.','Найденные вещи надеваются сразу. Откройте снаряжение клавишей I и выберите предмет, чтобы сменить его или снять.']
];
const controls=[['W A S D','Движение'],['Мышь / ← →','Камера'],['Shift','Бег'],['Пробел','Перекат'],['ЛКМ / J','Лёгкий удар'],['Shift + ЛКМ / L','Сильный удар'],['ПКМ / K','Блок щитом'],['F','Парирование'],['Q / СКМ','Захват цели'],['R / 1','Выпить настой'],['E','Действие'],['I · B · M','Вещи · книга · карта'],['H / Esc','Помощь и пауза'],['Колесо','Дальность камеры']];
const directions=['С','СВ','В','ЮВ','Ю','ЮЗ','З','СЗ'];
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
  let selected=s.weapon,chapter=0,prev='',outfit='',oldNotice,wide=false,mapCenter=null,helpT=13;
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
    if(m==='heal'){g.mode='';g.tryAction('heal');}else{g.mode=m===g.mode?'':m;if(m==='inventory')selected=s.weapon;if(m==='map'){wide=false;mapCenter=null;}}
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
  function map(){
    let marks=[['Воин',g.p,'#f7dc99'],['Первый сундук',g.chests[0]],['Волчья чаща',{x:road(-60),z:-60}],['Медвежий лог',g.chests[2]],['Стан разбойников',{x:campX,z:campZ}],['Ларец стражи',g.chests[1]]];if(s.drop)marks.push(['Кошель',s.drop]);
    $('page').innerHTML=`<div class="map"><div class="list"><small>4 100 × 830 метров</small><h2>Карта тракта</h2><div class="locations">${marks.map(([n,o],i)=>`<button data-loc="${i}"><span>${i?i:'◆'} &nbsp; ${n}</span><b>${Math.round(dist(o,g.p))} м</b></button>`).join('')}</div><button class="primary" data-go="scale">${wide?'Ближняя карта':'Весь уровень'}</button><p>▲ Костёр &nbsp;&nbsp; ◇ Сундук</p></div><div class="mapArt"><canvas id="chart" width="900" height="800"></canvas></div></div>`;
    $('page').querySelectorAll('[data-loc]').forEach(b=>b.onclick=()=>{mapCenter=marks[+b.dataset.loc][1];wide=false;map();});
    const c=$('chart').getContext('2d'),r=random(19),center=wide?{x:0,z:-1750}:mapCenter||{x:g.p.x,z:g.p.z-62},k=wide?.182:2.92;
    const X=x=>450+(x-center.x)*k,Z=z=>400+(z-center.z)*k;
    c.fillStyle='#d3b983';c.fillRect(0,0,900,800);
    for(let i=0;i<38000;i++){c.fillStyle=r()>.5?'#51351214':'#fff8da2b';c.fillRect(r()*900,r()*800,1+r()*3,1+r()*3);}
    c.save();c.beginPath();c.rect(X(bounds.left),Z(bounds.top),830*k,4100*k);c.clip();
    c.fillStyle='#43552a66';for(let i=0;i<880;i++){let x=r()*900,z=r()*800,l=wide?5:9+r()*12;c.beginPath();c.moveTo(x,z-l);c.lineTo(x-l*.49,z);c.lineTo(x+l*.49,z);c.fill();}
    function trace(fn,col,size){c.beginPath();for(let j=-10;j<820;j+=2){let z=(j-400)/k+center.z;c.lineTo(X(fn(z)),j);}c.strokeStyle=col;c.lineWidth=size;c.stroke();}
    trace(river,'#517b7b',max(4,k*16));trace(river,'#85a79b',max(2,k*13));trace(road,'#765129',max(4,k*3.25));trace(road,'#ebd5a3',max(1,k*1.95));c.restore();
    c.strokeStyle='#584021';c.lineWidth=2;c.strokeRect(X(bounds.left),Z(bounds.top),830*k,4100*k);
    function mark(o,text,col,sz=16){let x=X(o.x),z=Z(o.z);c.beginPath();c.arc(x,z,sz,0,Math.PI*2);c.fillStyle=col;c.fill();c.fillStyle='#ffebbb';c.textAlign='center';c.font=`bold ${sz*1.4}px Georgia`;c.fillText(text,x,z+sz*.46);}
    for(let o of g.camps)mark(o,'▲','#8d4726',wide?9:16);for(let o of g.chests)if(!s.opened.includes(o.i))mark(o,'◇','#614224',wide?6:15);
    if(!wide)marks.slice(1).forEach(([,o],i)=>mark(o,i+1,'#7d2d20',16));mark(g.p,'◆','#183c42',20);
    c.fillStyle='#50341c';c.font='34px Spectral';c.fillText('С',815,72);c.beginPath();c.moveTo(815,85);c.lineTo(794,166);c.lineTo(815,142);c.lineTo(836,166);c.fill();
    c.textAlign='left';c.font='26px Spectral';c.fillText(wide?'500 м':'50 м',52,745);c.fillRect(52,760,k*(wide?500:50),4);
  }
  function click(e){let b=e.target.closest('button');if(!b||b.disabled)return;let d=b.dataset;
    if(d.item){selected=d.item;bag();return;}if(d.chapter){chapter=+d.chapter;book();return;}
    switch(d.go){case undefined:return;case 'respawn':g.respawn();renderMenu();break;case 'new':g.newRun();break;case 'close':mode('');break;
      case 'wear':if(selected==='flask')mode('heal');else {g.equip(selected);bag();}break;case 'scale':wide=!wide;map();break;
      case 'renderer':g.changeRenderer();break;
      case 'quality':g.quality(!g.fast);pause();break;default:mode(d.go);}
  }
  menu.addEventListener('click',click);app.addEventListener('click',click);
  return {draw,mode,renderMenu};
}
const {abs,max}=Math;
