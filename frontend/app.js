const $ = id => document.getElementById(id);
const examples = {
  two: {name: 'Система 2 × 2', note: 'Пример из теории', color: '#008878', rows: [[4,1,6],[2,3,8]]},
  three: {name: 'Система 3 × 3', note: 'Несимметричная', color: '#526ccc', rows: [[4,-1,0,2],[2,5,-1,13],[0,1,3,-1]]},
  five: {name: 'Система 5 × 5', note: 'Три диагонали', color: '#a66a1e', rows: [
    [4,-1,0,0,0,2],[2,5,-1,0,0,13],[0,1,3,1,0,2],[0,0,-1,4,1,15],[0,0,0,-2,3,0]
  ]},
  grid: {name: '40 000 уравнений', note: 'Разреженная матрица', color: '#8261bb'}
};
const sub = i => String(i).split('').map(d => '₀₁₂₃₄₅₆₇₈₉'[d]).join('');
const fmt = x => Number(x.toPrecision(10)).toString().replace('-', '−');
const count = n => n.toLocaleString('ru-RU');
let mode = 'cells', size = 3, result, tab = 'curve', page = 0, request = 0;
const drafts = {text:'',sparse:''};
let format = 'text';

function scientific(value) {
  if (!value) return '0';
  if (Math.abs(value) >= .001 && Math.abs(value) < 1e4) return fmt(+value.toPrecision(5));
  const [m,e] = value.toExponential(2).split('e');
  return fmt(+m) + ' × 10<sup>' + fmt(+e) + '</sup>';
}

function presetIcon(example) {
  const n = example.rows?.length || 8;
  const step = 32/n;
  let icon = '<svg viewBox="0 0 48 48" stroke="none" style="stroke:none;fill:'+example.color+'"><rect width="48" height="48" rx="10" opacity=".09"/>';
  for (let i=0; i<n; i++) {
    for (let j=0; j<n; j++) {
      const active = example.rows ? example.rows[i][j] : [0,1,4].includes(Math.abs(i-j));
      const opacity = !active ? .13 : i===j ? 1 : .53;
      icon += '<rect x="'+(8+j*step+1)+'" y="'+(8+i*step+1)+'" width="'+step*.74+'" height="'+step*.74+'" rx="'+step*.17+'" opacity="'+opacity+'"/>';
    }
  }
  return icon + '</svg>';
}

function renderCells(rows) {
  size = rows.length;
  $('n').textContent = size + ' × ' + size;
  $('minus').disabled = size <= 1;
  $('plus').disabled = size >= 8;
  $('equation').style.setProperty('--n',size);
  $('equation').classList.toggle('compact',size>4);
  for (const id of ['A','vars','b']) $(id).replaceChildren();
  rows.forEach((row,i)=>{
    const variable = document.createElement('span');
    variable.textContent = 'x'+sub(i+1);
    $('vars').append(variable);
    row.forEach((value,j)=>{
      const input = document.createElement('input');
      input.value = value;
      input.inputMode = 'decimal';
      input.autocomplete = 'off';
      input.setAttribute('aria-label', j===size ? 'b '+(i+1) : 'A '+(i+1)+', '+(j+1));
      input.onfocus = () => input.select();
      $(j===size ? 'b' : 'A').append(input);
    });
  });
}

function readCells() {
  const A = $('A').children, b = $('b').children;
  return Array.from({length:size},(_,i)=>{
    const row = Array.from({length:size},(_,j)=>A[i*size+j].value);
    return [...row,b[i].value];
  });
}

function resize(n) {
  const rows = readCells();
  renderCells(Array.from({length:n},(_,i)=>{
    const row = Array.from({length:n},(_,j)=> i<size && j<size ? rows[i][j] : (i===j ? 1 : 0));
    return [...row,rows[i]?.[size] ?? 0];
  }));
  invalidate();
}

function matrixText() {
  return readCells().map((row,i)=>row.map((raw,j)=>{
    const value = raw.trim().replace(',','.').replace('−','-');
    if (!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(value)) {
      const input = j===size ? $('b').children[i] : $('A').children[i*size+j];
      input.focus();
      throw Error('Введите число в ячейку '+input.getAttribute('aria-label')+'.');
    }
    return value;
  }).join(' ')).join('\n');
}

function setMode(next) {
  if (next==='text' && !drafts.text) {
    drafts.text = readCells().map(row=>row.map(v=>v.replace(',','.')).join(' ')).join('\n');
  }
  mode = next;
  for (const button of document.querySelectorAll('[data-mode]')) {
    const active = button.dataset.mode===mode;
    button.setAttribute('aria-pressed',active);
    $(button.dataset.mode).hidden = !active;
    $(button.dataset.mode).querySelectorAll('input,textarea,select').forEach(field=>field.disabled=!active);
  }
  if (mode==='text') showFormat();
  if (mode==='grid') gridInfo();
  invalidate();
}

function showFormat() {
  format = $('format').value;
  $('raw').value = drafts[format];
  const sparse = format==='sparse';
  $('raw').placeholder = sparse ? '2\n1 1 4\n1 2 1\n1 3 6\n2 1 2\n2 2 3\n2 3 8' : '4 1 6\n2 3 8';
  $('formatHelp').textContent = sparse
    ? 'Первая строка — размер N до 40 000. Далее i j значение с нумерацией от 1. Столбец N + 1 задаёт b. Пропуски равны нулю, повторы суммируются. Десятичный знак — точка.'
    : 'В каждой строке запишите коэффициенты A, затем b. Разделитель — пробел, запятая или «;». Дробные числа пишите через точку. До 500 строк без заголовка.';
}

function gridInfo() {
  const n = Number($('side').value);
  $('gridStats').textContent = n>=2 && n<=200 && Number.isInteger(n) ?
    count(n*n)+' неизвестных, '+count(5*n*n-4*n)+' ненулевых элементов' : 'Укажите от 2 до 200 узлов по стороне.';
}

function state(label, kind, message) {
  $('status').className = kind;
  $('status').textContent = label;
  $('waiting').hidden = !message;
  $('waiting').textContent = message || '';
  $('answer').hidden = !!message;
}

function invalidate() {
  request++;
  result = null;
  $('solve').disabled = false;
  $('message').hidden = true;
  state('Данные изменены','','Нажмите «Решить систему», чтобы получить ответ для новых данных.');
}

function fail(message) {
  $('message').textContent = message;
  $('message').hidden = false;
  state('Нет результата','bad','Проверьте исходные данные и повторите расчёт.');
}

async function solve(firstTab='curve') {
  invalidate();
  const id = request;
  if (location.protocol==='file:') {
    fail('Запустите python calculator.py из папки проекта и откройте http://127.0.0.1:8770/ в браузере.');
    return;
  }
  $('solve').disabled = true;
  state('Расчёт','','Решаем систему методом BiCG…');
  try {
    const params = {tol:$('tol').value,limit:$('limit').value};
    if (mode==='grid') {
      Object.assign(params,{mode,side:$('side').value,vx:$('vx').value,vy:$('vy').value});
    } else {
      params.mode = mode==='text' ? format : 'text';
      params.text = mode==='cells' ? matrixText() : $('raw').value;
    }
    const response = await fetch('/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(params)});
    if (response.status===413) throw Error('Размер запроса превышает 8 МиБ.');
    if (!response.headers.get('Content-Type')?.includes('application/json')) throw Error('Для расчёта запустите python calculator.py.');
    const data = await response.json();
    if (id!==request) return;
    if (!response.ok) throw Error(data.error);
    result = data;
    render(firstTab);
  } catch (error) {
    if (id===request) fail(error instanceof TypeError ? 'Нет ответа от сервера. Проверьте, запущен ли calculator.py.' : error.message);
  } finally {
    if (id===request) $('solve').disabled=false;
  }
}

function render(firstTab) {
  const {status,x,n,history,normB,error} = result;
  const ok = status==='converged';
  const reasons = {
    breakdown_rho:'Скалярное произведение невязок слишком мало для продолжения.',
    breakdown_denominator:'Знаменатель в формуле α близок к нулю. Срыв BiCG возможен и у системы с единственным решением.',
    maxiter:'Достигнут лимит итераций. Увеличьте его или ослабьте требование к точности.',
    nonfinite:'Переполнение при вычислениях. Проверьте масштаб коэффициентов.'
  };
  state(ok?'Метод сошёлся':status==='maxiter'?'Лимит итераций':'Срыв метода',ok?'good':'bad');
  $('reason').hidden = ok;
  $('reason').textContent = reasons[status] || '';
  $('vectorTitle').textContent = ok?'Вектор решения':'Последнее приближение';
  $('vector').classList.toggle('dense',n>3 || x.slice(0,4).some(v=>fmt(v).length>6));
  $('vector').innerHTML = x.slice(0,n>6?3:n).map((value,i)=>
    '<span title="'+value+'"><em>x'+sub(i+1)+'</em> = '+fmt(value)+'</span>').join('');
  if (n>6) {
    const all = document.createElement('button');
    all.textContent = 'Все '+count(n)+' →';
    all.onclick = ()=>selectTab('checkRows');
    $('vector').append(all);
  }
  $('steps').textContent = count(history.length-1);
  $('absolute').innerHTML = scientific(history.at(-1));
  $('relative').innerHTML = normB ? scientific(history.at(-1)/normB) : '—';
  $('gridError').hidden = mode==='cells';
  const details = [count(n)+' × '+count(n), count(result.nnz)+' ненулевых',
    'CSR '+(result.bytes < 1024 ? result.bytes+' Б' : (result.bytes/1024**2).toFixed(3)+' МиБ')];
  if (error!==undefined) details.push('Отн. ошибка '+scientific(error));
  $('gridError').innerHTML = details.map(item=>'<span>'+item+'</span>').join('');
  $('log').checked = history.length>10;
  $('log').disabled = !normB;
  selectTab(firstTab);
}

function selectTab(name) {
  tab = name;
  page = 0;
  document.querySelectorAll('[data-tab]').forEach(button=>button.setAttribute('aria-pressed',button.dataset.tab===name));
  $('curve').hidden = tab!=='curve';
  $('table').hidden = tab==='curve';
  if (tab==='curve') chart();
  else renderRows();
}

function renderRows() {
  const {history,normB,x,ax,b} = result;
  const check = tab==='checkRows';
  const cols = check ? ['i','xᵢ','(Ax)ᵢ','bᵢ','bᵢ − (Ax)ᵢ'] : ['Шаг','‖b − Ax‖₂','Отн. невязка'];
  const total = check ? x.length : history.length;
  const first = page*50, end = Math.min(first+50,total);
  document.querySelector('thead').innerHTML = '<tr>'+cols.map(c=>'<th>'+c+'</th>').join('')+'</tr>';
  const rows = [];
  for(let i=first;i<end;i++) {
    const cells = check ? [i+1,x[i],ax[i],b[i],b[i]-ax[i]] : [i,history[i],normB ? history[i]/normB : null];
    rows.push('<tr>'+cells.map(v=>v===null?'<td>—</td>':'<td title="'+v+'">'+fmt(v)+'</td>').join('')+'</tr>');
  }
  document.querySelector('tbody').innerHTML = rows.join('');
  document.querySelector('.scroll').scrollTop = 0;
  $('pages').textContent = (first+1)+'–'+end+' из '+count(total);
  $('back').disabled = first===0;
  $('more').disabled = end===total;
}

function chart() {
  if (!result || tab!=='curve') return;
  const h = result.history, log = $('log').checked;
  const svg = $('graph'), w = svg.clientWidth, height = svg.clientHeight;
  const left = w<390?53:61, bottom = height-24, right = w-13, top = 14;
  const peak = Math.max(...h) || 1;
  const floor = Math.floor(Math.log10(Math.min(...h.filter(v=>v>0),peak))) - (h.includes(0)?1:0);
  const ceiling = Math.max(Math.ceil(Math.log10(peak)),floor+1);
  const max = log ? ceiling : peak;
  const min = log ? floor : 0;
  const x = i=>left+(right-left)*i/Math.max(h.length-1,1);
  const y = v=>bottom-(bottom-top)*(v-min)/(max-min);
  const ys = h.map(v=>y(log ? v===0 ? floor : Math.log10(v) : v));
  const coords = ys.map((v,i)=>x(i)+','+v).join(' ');
  let grid = '';
  for(let i=0;i<=4;i++) {
    const v = min+(max-min)*i/4;
    const value = log ? 10**v : v;
    let label = fmt(+value.toPrecision(3));
    if (value>0 && (value<.001 || value>=1e4)) label = value.toExponential(1).replace('.0e','e').replace('e+','e');
    if (log && i===0 && h.includes(0)) label='0*';
    grid+='<path d="M'+left+' '+y(v)+' H'+right+'" stroke="#dbe5e7" stroke-dasharray="4 4"/>'+
      '<text x="'+(left-9)+'" y="'+(y(v)+4)+'" text-anchor="end">'+label+'</text>';
  }
  const ticks = Math.min(h.length-1, w<390?4:6);
  for (let j=0;j<=ticks;j++) {
    const i = Math.round(j*(h.length-1)/Math.max(ticks,1));
    grid+='<text x="'+x(i)+'" y="'+(bottom+19)+'" text-anchor="middle">'+i+'</text>';
  }
  svg.innerHTML = '<defs><linearGradient id="wash" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#10a58c" stop-opacity=".24"/><stop offset="1" stop-color="#10a58c" stop-opacity=".02"/></linearGradient></defs>'+
    '<g fill="#647584" font-size="11.5">'+grid+'</g>'+
    '<polygon points="'+left+','+bottom+' '+coords+' '+x(h.length-1)+','+bottom+'" fill="url(#wash)"/>'+
    '<polyline points="'+coords+'" stroke="#008878" stroke-width="2.6"/>'+
    ys.map((v,i)=>h.length>14 && i && i!==h.length-1?'':'<circle cx="'+x(i)+'" cy="'+v+'" r="4.3" stroke="#008878" stroke-width="2.5" fill="white"/>').join('')+
    '<circle id="focusPoint" r="5" fill="#007b6b" visibility="hidden"/>';
  document.querySelector('.axis').textContent = log && h.includes(0) ? 'Номер итерации · 0* обозначает нулевую невязку' : 'Номер итерации';
  $('tip').hidden = true;
  svg.onpointermove = event=>{
    const f = (event.clientX-svg.getBoundingClientRect().left-left)/(right-left);
    const i = Math.round(Math.max(0,Math.min(1,f))*(h.length-1));
    $('focusPoint').setAttribute('cx',x(i));
    $('focusPoint').setAttribute('cy',ys[i]);
    $('focusPoint').setAttribute('visibility','visible');
    $('tip').textContent = 'Шаг '+i+' · '+fmt(+h[i].toPrecision(6));
    $('tip').hidden = false;
    $('tip').style.left = Math.max(0,Math.min(w-$('tip').offsetWidth,x(i)-60))+'px';
  };
  svg.onpointerleave = ()=>{
    $('tip').hidden = true;
    $('focusPoint').setAttribute('visibility','hidden');
  };
}

function loadExample(id, firstTab='curve') {
  const example = examples[id];
  $('system').reset();
  format = 'text';
  drafts.text = drafts.sparse = '';
  renderCells(example.rows || examples.three.rows);
  $('side').value = id==='grid'?200:80;
  setMode(example.rows?'cells':'grid');
  solve(firstTab);
}

for (const [id,example] of Object.entries(examples)) {
  const button = document.createElement('button');
  button.innerHTML = presetIcon(example)+'<div>'+example.name+'<span>'+example.note+'</span></div><svg><use href="#arrow"/></svg>';
  button.onclick = ()=>{
    loadExample(id);
    $('calculator').scrollIntoView({behavior:'smooth'});
  };
  $('presets').append(button);
}
$('system').onsubmit = event=>{
  event.preventDefault();
  solve();
  if (innerWidth<=880) $('result').scrollIntoView({behavior:'smooth'});
};
$('system').oninput = ()=>{
  if(mode==='grid') gridInfo();
  invalidate();
};
$('raw').oninput = ()=>{drafts[format]=$('raw').value;};
$('format').onchange = showFormat;
$('plus').onclick = ()=>resize(size+1);
$('minus').onclick = ()=>resize(size-1);
$('upload').onclick = ()=>$('file').click();
$('file').onchange = async ()=>{
  const file = $('file').files[0];
  if (!file) return;
  $('file').value = '';
  if (file.size>7*1024**2) return fail('Выберите файл размером до 7 МиБ.');
  try {
    $('raw').value = drafts[format] = await file.text();
    invalidate();
  } catch {fail('Не удалось прочитать файл. Выберите текст в кодировке UTF-8.');}
};
$('resetForm').onclick = ()=>loadExample('three');
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{if(mode!==b.dataset.mode)setMode(b.dataset.mode);});
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>selectTab(b.dataset.tab));
$('back').onclick = ()=>{page--;renderRows();};
$('more').onclick = ()=>{page++;renderRows();};
$('log').onchange = chart;
window.addEventListener('resize',chart);
$('help').onclick = ()=>$('guide').showModal();
$('closeGuide').onclick = ()=>$('guide').close();
$('copy').onclick = async ()=>{
  try {
    await navigator.clipboard.writeText(result.x.join('\n'));
    $('toast').textContent = 'Вектор скопирован';
  } catch {$('toast').textContent='Буфер недоступен. Скачайте CSV.';}
  $('toast').hidden = false;
  setTimeout(()=>$('toast').hidden=true,2400);
};
$('export').onclick = ()=>{
  const {x,b,ax,status} = result;
  const rows = x.map((v,i)=>[i+1,v,ax[i],b[i],b[i]-ax[i],status].join(','));
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob(['i,x,Ax,b,residual,status\r\n',rows.join('\r\n')],{type:'text/csv'}));
  link.download = 'bicg-'+status+'-'+x.length+'.csv';
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
const params = new URLSearchParams(location.search);
const example = params.get('example');
const firstTab = params.get('view')==='check' ? 'checkRows' : 'curve';
loadExample(Object.hasOwn(examples,example)?example:'three',firstTab);
