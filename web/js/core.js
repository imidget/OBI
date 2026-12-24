// core.js — Основа: меню и переходы между разделами, «Практика», запрос к серверу api(), общие помощники, формулы и оформление конспекта.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
const pages=[["home","Главная"],["lesson","Урок"],["rating","Рейтинг"],["review","Работа над ошибками"],["theory","Теория"],["practice","Практика"],["courses","Дополнительные курсы"],["homework","Домашнее задание"],["calendar","Календарь"],["chat","Чат с преподавателем"],["motivation","Мотивация"],["gifts","Подарочки"],["favs","Избранное"],["sep"],["settings","Настройки"],["profile","Профиль"]];
const nav=document.getElementById('nav');
function buildNav(role){if(role=='parent'){const p=[['home','Мой ребёнок'],['calendar','Календарь'],['sep'],['settings','Настройки'],['profile','Профиль']];nav.innerHTML='<div class="navtop"><div class="logo">Вектор успеха</div><button class="navclose" data-act="navclose" aria-label="Свернуть меню" title="Свернуть меню">✕</button></div>'+p.map(x=>x[0]=="sep"?'<div class="sep"></div>':`<button data-go="${x[0]}"><span class="ni" aria-hidden="true">${x[0]=='home'?'👨‍👩‍👧':ICONS[x[0]]||''}</span><span class="nl">${x[1]}</span></button>`).join('')+'<div class="sep"></div><button data-act="out"><span class="ni" aria-hidden="true">🚪</span>Выйти</button>';buildTabbar(role);return}const p=pages.filter(x=>!(role=='teacher'&&(x[0]=='motivation'||x[0]=='favs'))).map(x=>x[0]=='chat'&&role=='teacher'?['chat','Чат с учениками']:x);if(role=='teacher'){p.splice(1,0,["students","Ученики"],["gradebook","Журнал"]);p.splice(p.findIndex(x=>x[0]=='homework')+1,0,["checking","Проверка"])}
nav.innerHTML='<div class="navtop"><div class="logo">Вектор успеха</div><button class="navclose" data-act="navclose" aria-label="Свернуть меню" title="Свернуть меню">✕</button></div>'+p.map(x=>x[0]=="sep"?'<div class="sep"></div>':`<button data-go="${x[0]}"><span class="ni" aria-hidden="true">${ICONS[x[0]]||''}</span><span class="nl">${x[1]}</span></button>`).join('')+'<div class="sep"></div><button data-act="out"><span class="ni" aria-hidden="true">🚪</span>Выйти</button>';buildTabbar(role)}
function go(id){setNav(false);syncTabs(id);document.querySelectorAll('section').forEach(s=>s.classList.toggle('on',s.id==id));nav.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.go==id));scrollTo(0,0);if(cur&&cur.r=='teacher'){if(id=='rating'){rsel.value=curCls;renderRating()}if(id=='homework'){hwsel.value=curCls}}if(id=='homework'){if(!hwKeep){hwSubj=null;hwOpenId=null}hwKeep=false;renderHW()}if(id=='students')renderStudents();if(id=='chat')openChat();if(id=='home'&&cur&&cur.r=='teacher')renderTeacherHome().then(updateUnread);if(id=='home'&&cur&&cur.r=='parent')renderParentHome();if(id=='profile'&&cur&&cur.r=='parent')renderParentProfile();if(id=='gifts')renderGifts();if(id=='lesson')renderLessons();if(id=='settings')renderSettings();if(id=='gradebook')renderGradebook();if(id=='calendar'){calMonth='';calDay='';renderCalendar()}if(id=='checking'){if(!chkKeep)chk={subj:null,cls:null,hw:null,student:null};chkKeep=false;renderChecking()}if(id=='theory'){topicOpen=null;topicPane='';stTheorySubj=null;renderTheory()}if(id=='review')renderReview();if(id=='motivation')renderMotivation();if(id=='favs')renderFavs();if(id=='profile'&&cur&&cur.r=='student')renderProfileExtras()}
document.addEventListener('click',e=>{const t=e.target.closest('[data-go]');if(t)go(t.dataset.go)});
// Уроки (раньше здесь были три вшитых вопроса) теперь создаёт учитель — см. раздел «Уроки» ниже
// Банк заданий загружается с сервера (bank.py) после входа:
// ученику приходят только условия, учителю — ещё ответы и решения для выдачи ДЗ.
let T=[];   // [{i: номер в банке, tag, q, a?, s?}]
async function loadBank(){const r=await api('/api/bank');T=r.ok?r.bank.map((t,i)=>({...t,i})):[];ti=0;showT();renderBank()}
let topic="Все",ti=0;
const list=()=>T.filter(t=>topic=="Все"||t.tag==topic);
function showT(){chips.innerHTML=["Все","Алгебра","Геометрия"].map(c=>`<button class="btn ${c==topic?"":"alt"}" data-t="${c}">${c}</button>`).join("");
const l=list(),t=l[ti];if(!t){ptitle.textContent="";pcount.textContent="";ptext.textContent="Задания загружаются…";return}
ptitle.textContent=t.tag;pcount.textContent=(ti+1)+" / "+l.length;ptext.textContent=t.q;pin.value="";pres.textContent="";
if(cur&&cur.r=='student'){const on=favSet.has('practice:0:'+t.i);ptitle.insertAdjacentHTML('beforeend',` <button class="fav" data-fav="practice:0:${t.i}" aria-pressed="${on}" aria-label="${on?'Убрать из избранного':'В избранное'}" title="Избранное">${on?'★':'☆'}</button>`)}}
chips.addEventListener("click",e=>{const b=e.target.closest("[data-t]");if(b){topic=b.dataset.t;ti=0;showT()}});
// Ответ в «Практике» проверяет сервер: так правильные ответы не лежат в браузере
pchk.onclick=async()=>{const t=list()[ti];if(!t)return;if(!pin.value.trim()){pres.textContent="Введите ответ.";return}
const r=await api('/api/practice/check','POST',{idx:t.i,answer:pin.value});
pres.textContent=!r.ok?r.error:r.correct?"Верно. "+r.solution:"Пока не то. Подсказка: "+r.hint+".";
if(r.ok&&cur&&cur.r=='student')studentView()};
pin.addEventListener("keydown",e=>{if(e.key=="Enter")pchk.click()});
pnext.onclick=()=>{if(!list().length)return;ti=(ti+1)%list().length;showT()};
pprev.onclick=()=>{if(!list().length)return;ti=(ti-1+list().length)%list().length;showT()};
// «Чат с преподавателем» теперь работает через сервер — см. раздел «Чат с преподавателем» ниже
dk.onchange=()=>{applyTheme(dk.checked?'dark':'light');if(cur)api('/api/settings','POST',{theme:dk.checked?'dark':'light'})}; // тема хранится на сервере


// ======================================================================
// Аккаунты, домашние задания, баллы и рейтинг — на сервере (platform_api.py).
// Браузер только показывает данные. Пароли, ответы к заданиям и баллы
// хранятся и проверяются на сервере, поэтому их нельзя подсмотреть или подменить.
// ======================================================================

// Старые данные из версии, где всё хранилось в браузере, больше не нужны — стираем
['ts_users', 'ts_hw', 'ts_session'].forEach(k => { try { localStorage.removeItem(k) } catch (e) {} });

// Запрос к серверу. Возвращает ответ в виде объекта; при ошибке — {ok:false, error:"..."}
async function api(path, method = 'GET', body) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  try {
    const r = await fetch(path, opts);
    const data = await r.json();
    if (r.status === 401 && cur && path !== '/api/login') logoutView(); // сессия закончилась
    return data;
  } catch (e) {
    return { ok: false, error: 'Нет связи с сервером. Проверьте интернет и попробуйте ещё раз.' };
  }
}

// ---------- Формулы: $...$ в тексте задания или конспекта → красивая формула (MathML) ----------
// Поддерживается понятный набор: \frac{a}{b}, x^{2}, a_{1}, \sqrt{x}, \sqrt[3]{x}, \cdot, \le, \pi, ^\circ и т. п.
// Браузер рисует формулы сам (MathML), внешние библиотеки не нужны.
const MATH_SYMBOLS = { cdot: ['mo', '·'], times: ['mo', '×'], div: ['mo', '÷'], pm: ['mo', '±'], mp: ['mo', '∓'],
  le: ['mo', '≤'], leq: ['mo', '≤'], ge: ['mo', '≥'], geq: ['mo', '≥'], ne: ['mo', '≠'], neq: ['mo', '≠'], approx: ['mo', '≈'],
  infty: ['mi', '∞'], pi: ['mi', 'π'], alpha: ['mi', 'α'], beta: ['mi', 'β'], gamma: ['mi', 'γ'], delta: ['mi', 'δ'], Delta: ['mo', 'Δ'],
  varphi: ['mi', 'φ'], phi: ['mi', 'φ'], lambda: ['mi', 'λ'], mu: ['mi', 'μ'], omega: ['mi', 'ω'], sigma: ['mi', 'σ'],
  circ: ['mo', '°'], degree: ['mo', '°'], angle: ['mo', '∠'], triangle: ['mo', '△'], parallel: ['mo', '∥'], perp: ['mo', '⊥'],
  in: ['mo', '∈'], cup: ['mo', '∪'], cap: ['mo', '∩'], to: ['mo', '→'], Rightarrow: ['mo', '⇒'], Leftrightarrow: ['mo', '⇔'],
  sin: ['mi', 'sin'], cos: ['mi', 'cos'], tg: ['mi', 'tg'], ctg: ['mi', 'ctg'], log: ['mi', 'log'], lg: ['mi', 'lg'], ln: ['mi', 'ln'],
  '%': ['mo', '%'], ',': ['mspace', ''], ';': ['mspace', ''], ' ': ['mspace', ''], '{': ['mo', '{'], '}': ['mo', '}'] };
function texToMathML(src) {
  let i = 0, depth = 0;
  const peek = () => src[i];
  const tag = (t, body, attrs = '') => `<${t}${attrs}>${body}</${t}>`;
  function group() {           // {…} или один элемент
    while (peek() == ' ') i++;
    if (peek() == '{') {
      i++;
      const body = row('}');
      if (peek() == '}') i++;
      return tag('mrow', body);
    }
    return atom() || '<mrow></mrow>';
  }
  function command() {         // после «\»
    let name = '';
    if (/[a-zA-Z]/.test(peek() || '')) while (/[a-zA-Z]/.test(peek() || '')) name += src[i++];
    else name = src[i++] || '';
    if (name == 'frac' || name == 'dfrac') return tag('mfrac', group() + group());
    if (name == 'sqrt') {
      while (peek() == ' ') i++;
      if (peek() == '[') { i++; const n = row(']'); if (peek() == ']') i++; const b = group(); return tag('mroot', b + tag('mrow', n)) }
      return tag('msqrt', group());
    }
    if (name == 'text') { while (peek() == ' ') i++; if (peek() == '{') { i++; let t = ''; while (i < src.length && peek() != '}') t += src[i++]; i++; return tag('mtext', esc(t)) } }
    if (name == 'left' || name == 'right') return atom() || '';
    const sym = MATH_SYMBOLS[name];
    if (sym) return sym[0] == 'mspace' ? '<mspace width="0.25em"></mspace>' : tag(sym[0], esc(sym[1]));
    return tag('mtext', esc('\\' + name));
  }
  function atom() {
    if (i >= src.length) return '';
    const c = src[i];
    if (c == '\\') { i++; return command() }
    if (c == '{') return group();
    if (/[0-9]/.test(c)) { let n = ''; while (/[0-9]/.test(peek() || '') || (/[.,]/.test(peek() || '') && /[0-9]/.test(src[i + 1] || ''))) n += src[i++]; return tag('mn', esc(n)) }
    if (/[a-zA-Zа-яА-ЯёЁ]/.test(c)) { i++; return tag('mi', esc(c)) }
    i++;
    if (c == '-') return tag('mo', '−');
    if (c == '*') return tag('mo', '·');
    if (c == "'") return tag('mo', '′');
    return tag('mo', esc(c));
  }
  function row(stop) {
    if (++depth > 30) { i = src.length; return '' }
    let out = '';
    while (i < src.length && peek() != stop) {
      if (peek() == ' ') { i++; continue }
      if (peek() == '}' || peek() == ']') { i++; continue }  // лишняя скобка — пропускаем
      let base = atom();
      for (;;) {                  // степень и индекс: x^2, a_1, a_1^2
        while (peek() == ' ') i++;
        if (peek() == '^' || peek() == '_') {
          const first = src[i++], a = group();
          while (peek() == ' ') i++;
          if ((peek() == '^' || peek() == '_') && peek() != first) {
            i++; const b = group();
            base = first == '_' ? tag('msubsup', base + a + b) : tag('msubsup', base + b + a);
          } else base = tag(first == '^' ? 'msup' : 'msub', (base || '<mrow></mrow>') + a);
        } else break;
      }
      out += base;
    }
    depth--;
    return out;
  }
  return '<math>' + row(null) + '</math>';
}
// Текст с формулами: обычный текст экранируется, $…$ становится формулой
function mathText(t) {
  const s = String(t ?? '');
  if (!s.includes('$')) return esc(s);
  return s.split(/(\$[^$\n]{1,600}\$)/).map(part => part.length > 2 && part[0] == '$' && part.endsWith('$')
    ? `<span class="formula">${texToMathML(part.slice(1, -1))}</span>` : esc(part)).join('');
}

// ---------- Оформление конспекта: заголовки, жирный, списки, «правило» в рамке ----------
// Простая разметка, которую удобно набирать кнопками:
//   # Заголовок   ## Подзаголовок   **жирный**   *курсив*   ==выделение==
//   - пункт списка   1. пункт по порядку   > правило в рамке   --- разделитель   $формула$
function inlineFmt(s) {
  return String(s).split(/(\$[^$\n]{1,600}\$)/).map(part => part.length > 2 && part[0] == '$' && part.endsWith('$')
    ? `<span class="formula">${texToMathML(part.slice(1, -1))}</span>`
    : esc(part).replace(/\*\*([^*\n]+?)\*\*/g, '<b>$1</b>')
               .replace(/(^|[^*])\*([^*\s][^*\n]*?)\*(?!\*)/g, '$1<i>$2</i>')
               .replace(/==([^=\n]+?)==/g, '<mark>$1</mark>')).join('');
}
function formatNote(text) {
  const out = [];
  let list = null, quote = null, para = [];
  const flushPara = () => { if (para.length) { out.push(`<p>${para.map(inlineFmt).join('<br>')}</p>`); para = [] } };
  const flushList = () => { if (list) { out.push(`<${list.tag}>${list.items.map(x => `<li>${inlineFmt(x)}</li>`).join('')}</${list.tag}>`); list = null } };
  const flushQuote = () => { if (quote) { out.push(`<div class="note-rule">${quote.map(inlineFmt).join('<br>')}</div>`); quote = null } };
  const flushAll = () => { flushPara(); flushList(); flushQuote() };
  for (const raw of String(text ?? '').split('\n')) {
    const line = raw.replace(/\s+$/, '');
    let m;
    if (!line.trim()) { flushAll(); continue }
    if ((m = line.match(/^(#{1,2})\s+(.+)/))) { flushAll(); out.push(m[1].length == 1 ? `<h3 class="note-h">${inlineFmt(m[2])}</h3>` : `<h4 class="note-h2">${inlineFmt(m[2])}</h4>`); continue }
    if (/^\s*-{3,}\s*$/.test(line)) { flushAll(); out.push('<hr class="note-hr">'); continue }
    if ((m = line.match(/^>\s?(.*)/))) { flushPara(); flushList(); (quote = quote || []).push(m[1]); continue }
    if ((m = line.match(/^\s*[-•*]\s+(.+)/))) { flushPara(); flushQuote(); if (!list || list.tag != 'ul') { flushList(); list = { tag: 'ul', items: [] } } list.items.push(m[1]); continue }
    if ((m = line.match(/^\s*\d{1,3}[.)]\s+(.+)/))) { flushPara(); flushQuote(); if (!list || list.tag != 'ol') { flushList(); list = { tag: 'ol', items: [] } } list.items.push(m[1]); continue }
    flushList(); flushQuote(); para.push(line);
  }
  flushAll();
  return out.join('');
}
// Кнопки оформления над конспектом: оборачивают выделенное или ставят метку в начало строк
const FMT_BTNS = [['Заголовок', 'Заголовок', 'line', '# '], ['Подзаголовок', 'Подзаголовок', 'line', '## '], ['<b>Ж</b>', 'Жирный', 'wrap', '**'],
  ['<i>К</i>', 'Курсив', 'wrap', '*'], ['<mark>Выделить</mark>', 'Выделить маркером', 'wrap', '=='], ['• Список', 'Список', 'line', '- '],
  ['1. Список', 'Нумерованный список', 'num', ''], ['📌 Правило', 'Правило в рамке', 'line', '> '], ['—', 'Разделитель', 'insert', '\n---\n']];
function attachFormat(el, onChange) {
  if (!el || el.dataset.fmtOn) return;
  el.dataset.fmtOn = '1';
  const bar = document.createElement('div');
  bar.className = 'mathbar fmtbar';
  bar.setAttribute('role', 'toolbar');
  bar.setAttribute('aria-label', 'Оформление текста');
  bar.innerHTML = FMT_BTNS.map(([label, title], k) => `<button type="button" data-fb="${k}" title="${title}" aria-label="${title}">${label}</button>`).join('');
  el.before(bar);
  bar.addEventListener('mousedown', e => e.preventDefault());
  bar.addEventListener('click', e => {
    const b = e.target.closest('[data-fb]');
    if (!b) return;
    const [, , kind, mark] = FMT_BTNS[+b.dataset.fb];
    const v = el.value, a = el.selectionStart ?? v.length, z = el.selectionEnd ?? a;
    let start = a, end = z, insert;
    if (kind == 'wrap') {
      const sel = v.slice(a, z) || 'текст';
      insert = mark + sel + mark;
      el.value = v.slice(0, a) + insert + v.slice(z);
      el.setSelectionRange(a + mark.length, a + mark.length + sel.length);
    } else if (kind == 'insert') {
      el.value = v.slice(0, a) + mark + v.slice(z);
      el.setSelectionRange(a + mark.length, a + mark.length);
    } else {  // метка в начало каждой выделенной строки
      start = v.lastIndexOf('\n', a - 1) + 1;
      end = v.indexOf('\n', z); if (end < 0) end = v.length;
      let n = 0;
      const lines = v.slice(start, end).split('\n').map(l => {
        const clean = l.replace(/^(#{1,2}\s+|[-•*]\s+|\d{1,3}[.)]\s+|>\s?)/, '');
        return (kind == 'num' ? `${++n}. ` : mark) + clean;
      }).join('\n');
      el.value = v.slice(0, start) + lines + v.slice(end);
      el.setSelectionRange(start + lines.length, start + lines.length);
    }
    el.focus();
    el.dispatchEvent(new Event('input'));
    if (onChange) onChange();
  });
}

// Панель формул над полем учителя и предпросмотр «как увидят ученики»
const MATH_BTNS = [['a/b', 'Дробь', '\\frac{□}{□}'], ['x²', 'Степень', '^{□}'], ['x₁', 'Нижний индекс', '_{□}'],
  ['√', 'Квадратный корень', '\\sqrt{□}'], ['ⁿ√', 'Корень n-й степени', '\\sqrt[□]{□}'], ['·', 'Умножить', '\\cdot '],
  ['÷', 'Разделить', '\\div '], ['≤', 'Меньше или равно', '\\le '], ['≥', 'Больше или равно', '\\ge '], ['≠', 'Не равно', '\\ne '],
  ['±', 'Плюс-минус', '\\pm '], ['π', 'Число пи', '\\pi '], ['°', 'Градусы', '^\\circ '], ['∠', 'Угол', '\\angle '], ['△', 'Треугольник', '\\triangle ']];
function attachMath(el, rich) {
  if (!el || el.dataset.mathOn) return;
  el.dataset.mathOn = '1';
  const bar = document.createElement('div');
  bar.className = 'mathbar';
  bar.setAttribute('role', 'toolbar');
  bar.setAttribute('aria-label', 'Вставить формулу');
  bar.innerHTML = MATH_BTNS.map(([label, title], k) => `<button type="button" data-mb="${k}" title="${title}" aria-label="${title}">${label}</button>`).join('')
    + '<span class="mathhint">формулы — между знаками $…$</span>';
  const prev = document.createElement('div');
  prev.className = 'mathprev';
  el.before(bar);
  el.after(prev);
  const update = rich
    ? () => { prev.innerHTML = el.value.trim() ? '<div class="meta" style="margin-bottom:4px">Как увидят ученики:</div><div class="note">' + formatNote(el.value) + '</div>' : ''; prev.classList.add('rich') }
    : () => { prev.innerHTML = el.value.includes('$') ? '<span class="meta">Как увидят ученики:</span> ' + mathText(el.value) : '' };
  el.addEventListener('input', update);
  update();
  bar.addEventListener('mousedown', e => e.preventDefault());  // не забирать курсор из поля
  bar.addEventListener('click', e => {
    const b = e.target.closest('[data-mb]');
    if (!b) return;
    const tpl = MATH_BTNS[+b.dataset.mb][2];
    const v = el.value, a = el.selectionStart ?? v.length, z = el.selectionEnd ?? a, sel = v.slice(a, z);
    const inside = (v.slice(0, a).match(/\$/g) || []).length % 2 == 1;   // курсор уже внутри $…$
    let snip = tpl.replace('□', sel ? sel : '\u0000').replace(/□/g, '');
    if (!inside) snip = '$' + snip + '$';
    let caret = snip.indexOf('\u0000');
    snip = snip.replace('\u0000', '');
    if (caret < 0) caret = inside ? snip.length : snip.length - 1;
    el.value = v.slice(0, a) + snip + v.slice(z);
    el.focus();
    el.setSelectionRange(a + caret, a + caret);
    update();
  });
}

// Экранирует текст для вставки в HTML — и в текст, и в значения атрибутов (кавычки тоже)
function esc(t) { return String(t ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;') }
// Сроки и время на платформе — московские, даже если у ученика другой часовой пояс
const todayMsk = () => new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Moscow' });
// Время с сервера: без пометки пояса — значит, московское
const mskDate = iso => new Date(/(Z|[+-]\d\d:\d\d)$/.test(iso) ? iso : iso + '+03:00');
const fmtD = d => d ? d.split('-').reverse().join('.') : '';
// Склонение: plural(5, 'день', 'дня', 'дней') → «дней»
const plural = (n, a, b, c) => n % 10 == 1 && n % 100 != 11 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? b : c;
