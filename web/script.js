const pages=[["home","Главная"],["lesson","Урок"],["rating","Рейтинг"],["review","Работа над ошибками"],["theory","Теория"],["practice","Практика"],["courses","Дополнительные курсы"],["homework","Домашнее задание"],["chat","Чат с преподавателем"],["motivation","Мотивация"],["gifts","Подарочки"],["favs","Избранное"],["sep"],["settings","Настройки"],["profile","Профиль"]];
const nav=document.getElementById('nav');
function buildNav(role){if(role=='parent'){const p=[['home','Мой ребёнок'],['sep'],['settings','Настройки'],['profile','Профиль']];nav.innerHTML='<div class="navtop"><div class="logo">Вектор успеха</div><button class="navclose" data-act="navclose" aria-label="Свернуть меню" title="Свернуть меню">✕</button></div>'+p.map(x=>x[0]=="sep"?'<div class="sep"></div>':`<button data-go="${x[0]}"><span class="ni" aria-hidden="true">${x[0]=='home'?'👨‍👩‍👧':ICONS[x[0]]||''}</span><span class="nl">${x[1]}</span></button>`).join('')+'<div class="sep"></div><button data-act="out"><span class="ni" aria-hidden="true">🚪</span>Выйти</button>';buildTabbar(role);return}const p=pages.filter(x=>!(role=='teacher'&&(x[0]=='motivation'||x[0]=='favs'))).map(x=>x[0]=='chat'&&role=='teacher'?['chat','Чат с учениками']:x);if(role=='teacher'){p.splice(1,0,["students","Ученики"],["gradebook","Журнал"]);p.splice(p.findIndex(x=>x[0]=='homework')+1,0,["checking","Проверка"])}
nav.innerHTML='<div class="navtop"><div class="logo">Вектор успеха</div><button class="navclose" data-act="navclose" aria-label="Свернуть меню" title="Свернуть меню">✕</button></div>'+p.map(x=>x[0]=="sep"?'<div class="sep"></div>':`<button data-go="${x[0]}"><span class="ni" aria-hidden="true">${ICONS[x[0]]||''}</span><span class="nl">${x[1]}</span></button>`).join('')+'<div class="sep"></div><button data-act="out"><span class="ni" aria-hidden="true">🚪</span>Выйти</button>';buildTabbar(role)}
function go(id){setNav(false);syncTabs(id);document.querySelectorAll('section').forEach(s=>s.classList.toggle('on',s.id==id));nav.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.go==id));scrollTo(0,0);if(cur&&cur.r=='teacher'){if(id=='rating'){rsel.value=curCls;renderRating()}if(id=='homework'){hwsel.value=curCls}}if(id=='homework'){if(!hwKeep){hwSubj=null;hwOpenId=null}hwKeep=false;renderHW()}if(id=='students')renderStudents();if(id=='chat')openChat();if(id=='home'&&cur&&cur.r=='teacher')renderTeacherHome().then(updateUnread);if(id=='home'&&cur&&cur.r=='parent')renderParentHome();if(id=='profile'&&cur&&cur.r=='parent')renderParentProfile();if(id=='gifts')renderGifts();if(id=='lesson')renderLessons();if(id=='settings')renderSettings();if(id=='gradebook')renderGradebook();if(id=='checking'){chk={subj:null,cls:null,hw:null,student:null};renderChecking()}if(id=='theory'){topicOpen=null;topicPane='';stTheorySubj=null;renderTheory()}if(id=='review')renderReview();if(id=='motivation')renderMotivation();if(id=='favs')renderFavs();if(id=='profile'&&cur&&cur.r=='student')renderProfileExtras()}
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
const fmtD = d => d ? d.split('-').reverse().join('.') : '';
// Склонение: plural(5, 'день', 'дня', 'дней') → «дней»
const plural = (n, a, b, c) => n % 10 == 1 && n % 100 != 11 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? b : c;

// ---------- Форма входа и регистрации ----------
let role = 'student', mode = 'login';
// Поля формы: [id, подпись, тип, необязательное?]
// ---------- Предметы учителя: подсказки при вводе ----------
// Подсказывает предметы из списка по началу слова; можно вписать и свой. Несколько — через запятую.
let SUBJECT_LIST = [];
async function loadSubjectList() {
  if (SUBJECT_LIST.length) return SUBJECT_LIST;
  const r = await api('/api/subjects');
  SUBJECT_LIST = r.ok ? r.subjects : [];
  return SUBJECT_LIST;
}
function attachSubjectHints(input) {
  if (!input || input.dataset.hintsOn) return;
  input.dataset.hintsOn = '1';
  loadSubjectList();
  const box = document.createElement('div');
  box.className = 'subj-hints';
  box.setAttribute('role', 'listbox');
  box.setAttribute('aria-label', 'Подсказки предметов');
  input.setAttribute('aria-autocomplete', 'list');
  input.closest('label') ? input.closest('label').after(box) : input.after(box);
  const parts = () => input.value.split(',');
  const show = () => {
    const ps = parts(), q = ps[ps.length - 1].trim().toLowerCase();
    const chosen = ps.slice(0, -1).map(x => x.trim().toLowerCase());
    const list = q ? SUBJECT_LIST.filter(x => !chosen.includes(x.toLowerCase()) && x.toLowerCase().split(/[\s(]+/).some(w => w.startsWith(q))
      || x.toLowerCase().startsWith(q)).filter(x => x.toLowerCase() != q).slice(0, 6) : [];
    box.innerHTML = list.map(x => `<button type="button" role="option" data-subj="${esc(x)}">${esc(x)}</button>`).join('')
      + (q && !SUBJECT_LIST.some(x => x.toLowerCase() == q) ? `<span class="meta">Нет в списке? Просто впишите название своего предмета.</span>` : '');
  };
  input.addEventListener('input', show);
  input.addEventListener('focus', show);
  input.addEventListener('blur', () => setTimeout(() => { box.innerHTML = '' }, 200));
  box.addEventListener('mousedown', e => e.preventDefault());
  box.addEventListener('click', e => {
    const b = e.target.closest('[data-subj]');
    if (!b) return;
    const ps = parts();
    ps[ps.length - 1] = (ps.length > 1 ? ' ' : '') + b.dataset.subj;
    input.value = ps.join(',') + ', ';
    input.focus();
    show();
  });
}
const subjTag = s => s ? `<span class="tag subj">${esc(s)}</span>` : '';

function fields() {
  if (role === 'student') return [['surname', 'Фамилия', 'text'], ['name', 'Имя', 'text'], ['cls', 'Класс (например, 9Б)', 'text'], ['pw', 'Пароль', 'password']];
  const f = [['surname', 'Фамилия', 'text'], ['name', 'Имя', 'text'], ['patronymic', 'Отчество (если есть)', 'text', true], ['pw', 'Пароль', 'password']];
  if (mode === 'reg' && role === 'teacher') f.splice(3, 0, ['subjects', 'Предмет, который вы ведёте (если несколько — через запятую)', 'text']);
  if (mode === 'reg') f.push(role === 'parent' ? ['code', 'Код от ребёнка (в его «Профиле» → «Код для родителя»)', 'text'] : ['code', 'Код приглашения для учителя', 'text']);
  return f;
}
// Подсказки браузеру для автозаполнения
const AUTO = { surname: 'family-name', name: 'given-name', patronymic: 'additional-name', cls: 'off', code: 'off', subjects: 'off' };
function drawForm() {
  afields.innerHTML = fields().map(f => `<label>${f[1]}<input id="f_${f[0]}" type="${f[2]}" autocomplete="${f[2] == 'password' ? (mode == 'reg' ? 'new-password' : 'current-password') : AUTO[f[0]]}"></label>`).join('');
  aerr.textContent = '';
  attachSubjectHints(document.getElementById('f_subjects'));
  asub.textContent = mode == 'login' ? 'Войти' : 'Создать аккаунт';
  arole.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.r == role));
  amode.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.m == mode));
}
arole.onclick = e => { const b = e.target.closest('[data-r]'); if (b) { role = b.dataset.r; drawForm() } };
amode.onclick = e => { const b = e.target.closest('[data-m]'); if (b) { mode = b.dataset.m; drawForm() } };
afields.addEventListener('keydown', e => { if (e.key === 'Enter') asub.click() });

asub.onclick = async () => {
  const d = { role };
  fields().forEach(f => d[f[0]] = document.getElementById('f_' + f[0]).value.trim());
  d.pw = document.getElementById('f_pw').value; // пароль не обрезаем: пробелы в нём тоже считаются
  if (fields().some(f => !f[3] && !d[f[0]])) { aerr.textContent = 'Заполните все обязательные поля.'; return }
  asub.disabled = true;
  const r = await api(mode == 'login' ? '/api/login' : '/api/register', 'POST', d);
  asub.disabled = false;
  if (!r.ok) { aerr.textContent = r.error || 'Не получилось. Попробуйте ещё раз.'; return }
  enter(r.user);
};

// ---------- Вход и выход ----------
let parentChild = null;         // у родителя: какой ребёнок выбран
let mySettings = null;          // настройки вошедшего: тема, уведомления, Telegram
let cur = null, curCls = '';   // cur = {r: роль, user: данные с сервера}

async function enter(user) {
  if (user.must_change) return showMustChange(user); // вошёл по временному паролю
  cur = { r: user.role, user };
  document.body.classList.remove('auth');
  loadSettings(); // тема и уведомления — с сервера, одинаковые на всех устройствах
  if (user.role != 'parent') loadBank(); // условия заданий (учителю — с ответами); родителю банк не нужен
  buildNav(user.role);
  if (user.role == 'parent') {
    hello.textContent = 'Добрый день, ' + [user.name, user.patronymic].filter(Boolean).join(' ');
    hsub.textContent = 'Успеваемость вашего ребёнка. Здесь можно только смотреть — ничего не изменится.';
    rsw.hidden = true; hwform.hidden = true;
    pcard.innerHTML = `<h3 style="margin:0">${esc([user.surname, user.name, user.patronymic].filter(Boolean).join(' '))}</h3><span style="color:var(--mute)">Родитель</span>`;
    go('home');
    setNav(true);
    return;
  }
  if (user.role == 'teacher') {
    // Учителя приветствуем по имени и отчеству: «Добрый день, Мария Петровна»
    hello.textContent = 'Добрый день, ' + [user.name, user.patronymic].filter(Boolean).join(' ');
    rsw.hidden = false; hwform.hidden = false;
    drawTeacherCard(user);
    fillSubjectSelect();
  } else {
    rsw.hidden = true; hwform.hidden = true;
    await loadFavs();
    await studentView();
  }
  go('home');
  updateUnread();
  setNav(true); // после входа меню открыто, чтобы было видно, куда идти
}

// Список учеников для учителя: загружаем при каждом открытии раздела, чтобы видеть новых
// Раздел «Ученики»: классы учителя (добавить / убрать) и список учеников выбранного класса
let studCls = '';   // какой класс открыт в «Учениках»

async function renderStudents() {
  const [c, st] = await Promise.all([api('/api/classes'), api('/api/students')]);
  myClasses = c.ok ? c.classes : [];
  fillClassSelects();
  const all = st.ok ? st.students : [];
  if (!myClasses.includes(studCls)) studCls = myClasses[0] || '';
  const count = cls => all.filter(x => x.cls == cls).length;
  const tiles = myClasses.map(cls => `<div class="card go" tabindex="0" role="button" data-studcls="${esc(cls)}" style="position:relative;${cls == studCls ? 'border-color:var(--sage-d);box-shadow:0 0 0 1px var(--sage-d)' : ''}"><h3>${esc(cls)}</h3><p>Учеников: ${count(cls)}</p><button type="button" data-rmcls="${esc(cls)}" aria-label="Убрать класс ${esc(cls)}" title="Убрать класс" style="position:absolute;top:10px;right:10px;border:0;background:none;color:var(--mute);font-size:18px;cursor:pointer;padding:2px 6px">✕</button></div>`).join('');
  const addCard = `<div class="card"><h3>Добавить класс</h3><div class="row" style="justify-content:flex-start;flex-wrap:wrap;gap:8px;margin-top:8px"><select id="addnum" class="fld" style="width:auto;margin:0" aria-label="Цифра класса">${Array.from({ length: 11 }, (_, i) => `<option${i + 1 == 10 ? ' selected' : ''}>${i + 1}</option>`).join('')}</select><select id="addlet" class="fld" style="width:auto;margin:0" aria-label="Буква класса">${LETTERS.map(l => `<option>${l}</option>`).join('')}</select><button class="btn" id="addcls" type="button">Добавить</button></div><p id="addclserr" style="color:var(--bad);min-height:1.2em"></p></div>`;
  const list = all.filter(x => x.cls == studCls);
  const table = !studCls
    ? '<p>Добавьте классы, которые вы ведёте, в карточке выше — тогда здесь появятся их ученики.</p>'
    : list.length
      ? '<table><tr><th>Фамилия</th><th>Имя</th><th></th></tr>' + list.map(x => `<tr><td>${esc(x.surname)}</td><td>${esc(x.name)}</td><td><div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end"><button class="btn alt" data-points="${x.id}" data-who="${esc(x.surname + ' ' + x.name + ', ' + x.cls)}" >Баллы</button><button class="btn alt" data-write="${x.id}" data-who="${esc(x.surname + ' ' + x.name + ', ' + x.cls)}" >Написать</button><button class="btn alt" data-reset="${x.id}" data-who="${esc(x.surname + ' ' + x.name + ', ' + x.cls)}">Сбросить пароль</button></div></td></tr>`).join('') + '</table>'
      : `<p>В классе ${esc(studCls)} пока нет зарегистрированных учеников. Они появятся здесь, когда зарегистрируются и укажут этот класс.</p>`;
  slist.className = '';   // раньше это была одна карточка-список
  slist.innerHTML = `<p style="color:var(--mute);margin-top:0">Ваши классы. Нажмите на класс, чтобы увидеть его учеников.</p><div class="grid">${tiles}${addCard}</div>`
    + (studCls ? `<h2 style="margin-top:24px">Ученики ${esc(studCls)}</h2>` : '')
    + `<div id="resetbox"></div><div class="card" style="overflow-x:auto;margin-top:12px">${table}</div>`;
}

// Классы в выпадающих списках рейтинга и ДЗ
function fillClassSelects() {
  if (!myClasses.includes(curCls)) curCls = myClasses[0] || '';
  [rsel, hwsel].forEach(el => el.innerHTML = myClasses.map(c => `<option>${esc(c)}</option>`).join(''));
}

// Клики в «Учениках»: выбрать класс, убрать класс, добавить класс
slist.addEventListener('click', async e => {
  const rm = e.target.closest('[data-rmcls]');
  if (rm) {
    const c = rm.dataset.rmcls;
    if (!confirm(`Убрать класс ${c} из ваших? Задания класса останутся, но вы перестанете видеть его учеников и сообщения.`)) return;
    await api('/api/classes', 'DELETE', { cls: c });
    if (studCls == c) studCls = '';
    renderStudents();
    return;
  }
  if (e.target.closest('#addcls')) {
    const r = await api('/api/classes', 'POST', { cls: addnum.value + addlet.value });
    if (!r.ok) { addclserr.textContent = r.error; return }
    studCls = r.cls;
    renderStudents();
    return;
  }
  const t = e.target.closest('[data-studcls]');
  if (t) { studCls = t.dataset.studcls; renderStudents() }
});
slist.addEventListener('keydown', e => {
  const t = e.target.closest && e.target.closest('[data-studcls]');
  if (t && (e.key == 'Enter' || e.key == ' ') && !e.target.closest('[data-rmcls]')) { e.preventDefault(); studCls = t.dataset.studcls; renderStudents() }
});

// Учитель сбрасывает пароль ученику: сервер выдаёт временный пароль, показываем его один раз
slist.addEventListener('click', async e => {
  const b = e.target.closest('[data-reset]');
  if (!b) return;
  const who = b.dataset.who;
  if (!confirm('Сбросить пароль ученику ' + who + '? Старый пароль перестанет работать.')) return;
  const r = await api('/api/students/' + b.dataset.reset + '/reset-password', 'POST', {});
  const box = document.getElementById('resetbox');
  box.innerHTML = r.ok
    ? `<div class="card" style="margin-bottom:14px;border-color:var(--sage)"><p style="color:var(--ink);margin:0">Временный пароль для <b>${esc(who)}</b>:</p><p style="font:600 22px/1.4 ui-monospace,Menlo,monospace;color:var(--ink);margin:8px 0;letter-spacing:.04em">${esc(r.temp_password)}</p><p style="margin:0">Сообщите его ученику лично (не в общем чате). При входе он придумает новый пароль. Больше этот пароль нигде не показывается.</p></div>`
    : `<p style="color:var(--bad)">${esc(r.error)}</p>`;
  box.scrollIntoView({ behavior: 'smooth', block: 'center' });
});

// Учитель меняет баллы ученику (например, исправляет ошибку проверки). Причина попадёт в историю баллов ученика.
slist.addEventListener('click', async e => {
  const b = e.target.closest('[data-points]');
  if (!b) return;
  const n = prompt(`Сколько баллов начислить ученику ${b.dataset.who}?\nЧтобы списать, укажите число с минусом, например -10.`);
  if (n === null) return;
  const delta = parseInt(n, 10);
  if (!delta) { alert('Нужно целое число, не ноль.'); return }
  const reason = prompt('Причина (ученик увидит её в истории баллов):');
  if (reason === null) return;
  const r = await api('/api/students/' + b.dataset.points + '/points', 'POST', { delta, reason });
  const box = document.getElementById('resetbox');
  box.innerHTML = `<div class="card" style="margin-bottom:14px"><p style="margin:0;color:${r.ok ? 'var(--ink)' : 'var(--bad)'}">${r.ok ? `Готово: ${delta > 0 ? '+' : ''}${delta} баллов, ${esc(b.dataset.who)}.` : esc(r.error)}</p></div>`;
});

// Учитель нажал «Написать» в списке учеников — открываем переписку с ним
slist.addEventListener('click', e => {
  const b = e.target.closest('[data-write]');
  if (b) { chatStudent = { id: +b.dataset.write, who: b.dataset.who, cls: studCls }; chatClass = studCls; chatKeep = true; go('chat') }
});

// ---------- Чат с преподавателем ----------
// У каждого ученика отдельная переписка с каждым учителем его класса.
// Учитель: класс → ученик → переписка. Ученик: учитель → переписка.
// Новые сообщения подгружаются каждые 8 секунд, пока открыт раздел чата.
let chatStudent = null;   // у учителя: с кем открыта переписка {id, who, cls}
let chatClass = '';       // у учителя: выбранный класс (второй шаг)
let chatTeacher = null;   // у ученика: с каким учителем открыта переписка {id, name}
let chatKeep = false;     // true — открыть чат сразу на нужной переписке (из «Учеников» или с главной)
let chatLastId = 0;       // последнее показанное сообщение — дальше спрашиваем только новые

const chatCard = msgs.closest('.card');
const chatPicker = document.createElement('div');   // выбор класса / ученика / учителя
chatCard.before(chatPicker);
const chatHead = document.createElement('div');     // «← назад» и с кем переписка
chatHead.className = 'row';
chatHead.style.cssText = 'justify-content:flex-start;gap:10px;margin-bottom:4px';
chatCard.prepend(chatHead);

const fmtTime = iso => { const d = new Date(iso); return d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' }) + ', ' + d.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }) };
const unreadTag = n => n ? `<span class="tag" style="background:var(--sage-d);color:var(--card)">${n} ${plural(n, 'новое', 'новых', 'новых')}</span>` : '';

function addChatMessages(list) {
  for (const m of list) {
    const div = document.createElement('div');
    div.className = 'msg' + (m.mine ? ' me' : '');
    const head = document.createElement('div');
    head.style.cssText = 'font-size:12px;opacity:.7;margin-bottom:2px';
    const student = chatStudent ? chatStudent.who.split(',')[0] : 'Ученик'; // у учителя — имя ученика
    head.textContent = (m.mine ? 'Вы' : (m.from || student)) + ' · ' + fmtTime(m.created);
    const body = document.createElement('div');
    body.style.whiteSpace = 'pre-wrap';
    body.textContent = m.text; // textContent: HTML из сообщения не выполнится
    div.append(head, body);
    msgs.appendChild(div);
    chatLastId = Math.max(chatLastId, m.id);
  }
  if (list.length) msgs.scrollTop = msgs.scrollHeight;
}

const inThread = () => cur && (cur.r == 'teacher' ? !!chatStudent : !!chatTeacher);

async function openChat() {
  if (!cur) return;
  const teacher = cur.r == 'teacher';
  document.querySelector('#chat h1').textContent = teacher ? 'Чат с учениками' : 'Чат с преподавателем';
  if (!chatKeep) { chatStudent = null; chatTeacher = null; chatClass = '' } // из меню — с первого шага выбора
  chatKeep = false;
  if (inThread()) return openThread();
  chatCard.hidden = true;
  chatPicker.hidden = false;
  await renderChatPicker();
  updateUnread();
}

async function renderChatPicker() {
  if (!cur) return;
  if (cur.r == 'student') {
    const r = await api('/api/chat/teachers');
    const list = r.ok ? r.teachers : [];
    chatPicker.innerHTML = list.length
      ? `<p style="color:var(--mute);margin-top:0">Выберите преподавателя.</p><div class="card">${list.map(t => `<div class="list-row go" data-chatteacher="${t.id}" data-name="${esc(t.name)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">👩‍🏫</span><div class="grow"><b>${esc(t.full_name || t.name)}</b> ${unreadTag(t.unread)}${(t.subjects || []).length ? `<div class="meta">${t.subjects.map(esc).join(', ')}</div>` : ''}<div class="meta">${t.last_text ? (t.last_mine ? 'Вы: ' : '') + esc(t.last_text) : 'Переписки пока нет'}</div></div></div>`).join('')}</div>`
      : emptyState('👩‍🏫', 'Учитель для вашего класса пока не добавлен', 'Когда учитель добавит ваш класс на платформе, вы сможете написать ему здесь. А с вопросами о платформе поможет бот 💬 в правом нижнем углу.', '', '');
    return;
  }
  if (!chatClass) {  // шаг 1: класс
    const r = await api('/api/chat/classes');
    const list = r.ok ? r.classes : [];
    chatPicker.innerHTML = list.length
      ? `<p style="color:var(--mute);margin-top:0">Выберите класс.</p><div class="grid">${list.map(c => `<div class="card go" data-chatcls="${esc(c.cls)}" role="button" tabindex="0"><h3>${esc(c.cls)}</h3><p>${c.unread ? '' : 'Новых сообщений нет'}</p>${unreadTag(c.unread)}</div>`).join('')}</div>`
      : emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь появятся переписки с их учениками.', 'Добавить класс', 'students');
    return;
  }
  const r = await api('/api/chat/students?cls=' + encodeURIComponent(chatClass));  // шаг 2: ученик
  if (!r.ok) { chatClass = ''; return renderChatPicker() }
  const list = r.students;
  chatPicker.innerHTML = `<div class="row" style="justify-content:flex-start;gap:10px;margin-bottom:12px"><button class="btn alt" data-chatback="classes">← Классы</button><h2 style="margin:0">${esc(chatClass)}</h2></div>`
    + (list.length
      ? `<div class="card">${list.map(t => `<div class="list-row go" data-chatstudent="${t.student_id}" data-who="${esc(t.student + ', ' + t.cls)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">🧑‍🎓</span><div class="grow"><b>${esc(t.student)}</b> ${unreadTag(t.unread)}<div class="meta">${t.last_text ? (t.last_from_student ? '' : 'Вы: ') + esc(t.last_text) : 'Переписки пока нет — можно написать первым'}</div></div></div>`).join('')}</div>`
      : emptyState('🧑‍🎓', `В классе ${esc(chatClass)} пока нет учеников`, 'Ученики появятся здесь, когда зарегистрируются и укажут этот класс.', '', ''));
}

async function openThread() {
  const teacher = cur.r == 'teacher';
  chatPicker.hidden = true;
  chatCard.hidden = false;
  chatHead.innerHTML = teacher
    ? `<button class="btn alt" data-chatback="students">← ${esc(chatStudent.cls || 'Ученики')}</button><h3 style="margin:0">${esc(chatStudent.who)}</h3>`
    : `<button class="btn alt" data-chatback="teachers">← Учителя</button><h3 style="margin:0">${esc(chatTeacher.name)}</h3>`;
  msgs.innerHTML = ''; chatLastId = 0;
  cin.disabled = csend.disabled = false;
  await pollChat();
  if (!msgs.children.length) msgs.innerHTML = `<div class="msg" data-empty>${teacher ? 'Переписки пока нет. Напишите ученику первым.' : 'Здравствуйте! Напишите, где возникли сложности, — учитель ответит здесь.'}</div>`;
  updateUnread();
  cin.focus();
}

async function pollChat() {
  if (!inThread()) return;
  const q = '?after=' + chatLastId + (cur.r == 'teacher' ? '&student=' + chatStudent.id : '&teacher=' + chatTeacher.id);
  const r = await api('/api/messages' + q);
  if (!r.ok) return;
  if (r.messages.length) msgs.querySelectorAll('[data-empty]').forEach(x => x.remove());
  addChatMessages(r.messages);
}

// Выбор в списках и «← назад»
document.getElementById('chat').addEventListener('click', e => {
  const c = e.target.closest('[data-chatcls]');
  if (c) { chatClass = c.dataset.chatcls; renderChatPicker(); return }
  const st = e.target.closest('[data-chatstudent]');
  if (st) { chatStudent = { id: +st.dataset.chatstudent, who: st.dataset.who, cls: chatClass }; openThread(); return }
  const t = e.target.closest('[data-chatteacher]');
  if (t) { chatTeacher = { id: +t.dataset.chatteacher, name: t.dataset.name }; openThread(); return }
  const back = e.target.closest('[data-chatback]');
  if (!back) return;
  const to = back.dataset.chatback;
  if (to == 'classes') chatClass = '';
  if (to == 'students') { chatClass = chatStudent && chatStudent.cls || chatClass; chatStudent = null }
  if (to == 'teachers') chatTeacher = null;
  chatCard.hidden = true; chatPicker.hidden = false;
  renderChatPicker();
});
document.getElementById('chat').addEventListener('keydown', e => {
  const t = e.target.closest && e.target.closest('[data-chatcls], [data-chatstudent], [data-chatteacher]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
});

async function sendChat() {
  const text = cin.value.trim();
  if (!text || csend.disabled || !inThread()) return;
  csend.disabled = true;
  const body = cur.r == 'teacher' ? { text, student_id: chatStudent.id } : { text, teacher_id: chatTeacher.id };
  const r = await api('/api/messages', 'POST', body);
  csend.disabled = false;
  if (!r.ok) { alertChat(r.error); return }
  cin.value = '';
  msgs.querySelectorAll('[data-empty]').forEach(x => x.remove());
  await pollChat();
  cin.focus();
}
function alertChat(text) {
  const div = document.createElement('div');
  div.className = 'msg'; div.style.color = 'var(--bad)'; div.textContent = text;
  msgs.appendChild(div); msgs.scrollTop = msgs.scrollHeight;
}
csend.onclick = sendChat;
cin.onkeydown = e => { if (e.key == 'Enter') sendChat() };

// Счётчик непрочитанных рядом с пунктом меню «Чат с преподавателем»
async function updateUnread() {
  if (!cur || cur.r == 'parent') return;
  const r = await api('/api/messages/unread');
  if (!r.ok) return;
  const label = cur.r == 'teacher' ? 'Чат с учениками' : 'Чат с преподавателем';
  const b = nav.querySelector('[data-go=chat] .nl');
  if (b) b.textContent = label + (r.unread ? ` (${r.unread})` : '');
  const badge = document.querySelector('#tabbar [data-go=chat] .badge'); // нижняя панель на телефоне
  if (badge) { badge.textContent = r.unread > 99 ? '99+' : r.unread; badge.hidden = !r.unread }
}
setInterval(() => {
  if (!cur) return;
  if (document.getElementById('chat').classList.contains('on')) {
    if (inThread()) pollChat(); else renderChatPicker(); // в списке — обновляем счётчики новых
  }
  updateUnread();
}, 8000);

// ---------- Смена пароля ----------
// Форма: три поля (текущий, новый, ещё раз). При обязательной смене текущий не нужен.
function passwordForm(id, needOld) {
  return `<div id="${id}">${needOld ? `<label class="pwl">Текущий пароль<input class="fld" type="password" data-pw="old" autocomplete="current-password"></label>` : ''}<label class="pwl">Новый пароль<input class="fld" type="password" data-pw="new" autocomplete="new-password"></label><label class="pwl">Новый пароль ещё раз<input class="fld" type="password" data-pw="again" autocomplete="new-password"></label><p data-pw="err" style="color:var(--bad);min-height:1.4em;margin:6px 0"></p><button class="btn" data-pw="save" type="button">Сохранить пароль</button></div>`;
}
async function savePassword(root, needOld) {
  const get = k => root.querySelector(`[data-pw="${k}"]`);
  const err = get('err'), btn = get('save');
  const body = { new: get('new').value, old: needOld ? get('old').value : '' };
  if (!body.new || (needOld && !body.old)) { err.textContent = 'Заполните все поля.'; return null }
  if (body.new !== get('again').value) { err.textContent = 'Новые пароли не совпадают.'; return null }
  btn.disabled = true;
  const r = await api('/api/password', 'POST', body);
  btn.disabled = false;
  if (!r.ok) { err.textContent = r.error; return null }
  err.textContent = '';
  return r.user;
}

// Обязательная смена после временного пароля: поверх всего, пока не сменит
function showMustChange(user) {
  document.body.classList.add('auth');
  let box = document.getElementById('mustchange');
  if (!box) {
    box = document.createElement('div');
    box.id = 'mustchange';
    box.style.cssText = 'position:fixed;inset:0;z-index:15;background:var(--bg);display:grid;place-items:center;padding:16px;overflow:auto';
    document.body.appendChild(box);
  }
  box.style.display = 'grid'; // display, а не hidden: hidden не перебивает display:grid из style
  box.innerHTML = `<div class="card" style="width:100%;max-width:400px"><h2>Придумайте новый пароль</h2><p>Вы вошли по временному паролю. Чтобы продолжить, задайте свой — не короче ${user.role == 'teacher' ? 10 : 6} символов.</p>${passwordForm('mcform', false)}<p style="margin-top:14px"><a href="#" data-mc-out style="color:var(--sage-d)">Выйти</a></p></div>`;
  box.querySelectorAll('.pwl').forEach(l => l.style.cssText = 'display:block;font-size:14px;color:var(--mute);margin-top:10px');
  box.querySelector('[data-pw="save"]').onclick = async () => {
    const u = await savePassword(box, false);
    if (u) { box.style.display = 'none'; enter(u) }
  };
  box.querySelector('[data-mc-out]').onclick = async e => {
    e.preventDefault(); await api('/api/logout', 'POST', {}); box.style.display = 'none'; logoutView();
  };
  box.querySelector('[data-pw="new"]').focus();
}

// Смена пароля в «Профиле»
(function addProfilePasswordCard() {
  const card = document.createElement('div');
  card.className = 'card';
  card.style.marginTop = '14px';
  card.innerHTML = `<details><summary style="cursor:pointer;font-weight:600">Сменить пароль</summary>${passwordForm('pfform', true)}<p data-pw="ok" style="color:var(--ok);margin:8px 0 0"></p></details><p style="margin-top:10px">После смены пароля на других устройствах нужно будет войти заново.</p>`;
  document.getElementById('profile').appendChild(card);
  card.querySelectorAll('.pwl').forEach(l => l.style.cssText = 'display:block;font-size:14px;color:var(--mute);margin-top:10px');
  card.querySelector('[data-pw="save"]').onclick = async () => {
    const u = await savePassword(card, true);
    if (u) {
      card.querySelectorAll('input').forEach(i => i.value = '');
      card.querySelector('[data-pw="ok"]').textContent = 'Пароль изменён.';
    }
  };
})();

function logoutView() {
  cur = null;
  mySettings = null; applyTheme('light'); setbox.innerHTML = ''; parentChild = null; ['pkids', 'pparents'].forEach(id => { const el = document.getElementById(id); if (el) el.remove() });
  setNav(false);
  chatStudent = null; chatTeacher = null; chatClass = ''; chatLastId = 0; msgs.innerHTML = ''; chatPicker.innerHTML = ''; myClasses = []; curCls = ''; studCls = ''; giftCls = ''; document.getElementById('gradebook').innerHTML = '';
  giftsSection.innerHTML = ''; pcard.innerHTML = ''; reviewSection.innerHTML = ''; favsSection.innerHTML = ''; motivationSection.innerHTML = '';
  favSet = new Set(); reviewCls = ''; lessonCls = ''; teachSubj = null; stLessonSubj = null; stTheorySubj = null; openLessonId = null; topicOpen = null; topicPane = ''; lessonSection.innerHTML = ''; theorySection.innerHTML = ''; // данные прошлого пользователя не остаются на странице // чужая переписка не остаётся на экране
  T = []; showT(); // банк учителя с ответами не остаётся в памяти страницы
  document.body.classList.add('auth');
  drawForm();
}
document.addEventListener('click', async e => {
  if (e.target.closest('[data-act=out]')) { await api('/api/logout', 'POST', {}); logoutView() }
});

// ---------- Ученик: главная, профиль, рейтинг, подарочки ----------
async function studentView() {
  const me = await api('/api/me');
  if (!me.ok || !me.user) return logoutView();
  const u = me.user; cur.user = u;
  const [rt, hw] = await Promise.all([api('/api/rating'), api('/api/homework')]);
  const list = rt.ok ? rt.rating : [], place = list.findIndex(x => x.id == u.id) + 1, pts = u.pts || 0;
  const dash = renderStudentDash(u); // главная-сводка (загружается параллельно с остальным)
  const solved = hw.ok ? hw.homework.reduce((n, h) => n + h.tasks.filter(t => t.solved).length, 0) : 0;
  pcard.innerHTML = `<div class="row" style="justify-content:flex-start">${avatarHTML(u, 64)}<div><h3 style="margin:0">${esc(u.surname + ' ' + u.name)} ${esc(u.emoji || '')}</h3><span style="color:var(--mute)">Класс ${esc(u.cls)}</span></div></div><p>Верно решено заданий ДЗ: <b>${solved}</b><br>Баллы: <b>${pts}</b><br>Место в классе: <b>${place}</b></p><div id="pextras"></div>`;
  rtitle.textContent = 'Рейтинг класса ' + u.cls;
  rlist.innerHTML = rankHTML(list, u.id);
  if (document.getElementById('profile').classList.contains('on')) renderProfileExtras();
  await dash;
}

// Аватар: фото (если куплено), иначе первая буква имени
let photoVer = Date.now(); // меняется после загрузки нового фото, чтобы браузер не показал старое из кэша
function avatarHTML(u, size) {
  const box = `width:${size}px;height:${size}px;border-radius:50%;flex:none`;
  return u.photo
    ? `<img src="/api/photo/${u.id}?v=${photoVer}" alt="" style="${box};object-fit:cover">`
    : `<div style="${box};background:var(--sky);display:grid;place-items:center;font:600 ${Math.round(size * .38)}px Lora,serif;color:var(--ink)">${esc((u.name || '?')[0].toUpperCase())}</div>`;
}

// ---------- Профиль ученика: смайлик, фото, история баллов ----------
async function renderProfileExtras() {
  const box = document.getElementById('pextras');
  if (!box || !cur || cur.r != 'student') return;
  renderParentCodeCard();
  const [g, h] = await Promise.all([api('/api/gifts'), api('/api/points/history')]);
  const owned = code => g.ok && g.items.some(i => i.code == code && i.owned);
  let html = '';
  if (owned('smile')) {
    html += `<p style="margin-top:14px"><b>Смайлик у ника:</b></p><div class="row" style="justify-content:flex-start;flex-wrap:wrap;gap:4px">${g.emojis.map(e => `<button type="button" class="btn alt" data-emoji="${e}" style="padding:4px 10px;font-size:20px;${e == cur.user.emoji ? 'box-shadow:0 0 0 2px var(--sage-d)' : ''}" aria-label="Смайлик ${e}">${e}</button>`).join('')}</div>`;
  }
  if (owned('photo')) {
    html += `<p style="margin-top:14px"><b>Фото профиля</b> (JPEG или PNG, до 3 МБ; его видят одноклассники и учителя):</p><input type="file" id="photoin" accept="image/jpeg,image/png"><p id="photomsg" style="margin:6px 0 0"></p>`;
  }
  const list = h.ok ? h.history : [];
  html += `<h3 style="margin:18px 0 6px">История баллов</h3>` + (list.length
    ? `<table>${list.map(x => `<tr><td style="white-space:nowrap;color:var(--mute);font-size:14px">${fmtTime(x.created)}</td><td>${esc(x.reason)}</td><td style="text-align:right;white-space:nowrap;font-weight:700;color:${x.delta > 0 ? 'var(--ok)' : 'var(--bad)'}">${x.delta > 0 ? '+' : '−'}${Math.abs(x.delta)}</td></tr>`).join('')}</table>`
    : '<p>Пока пусто: баллы появятся, когда вы решите задания ДЗ.</p>');
  box.innerHTML = html;
}
pcard.addEventListener('click', async e => {
  const b = e.target.closest('[data-emoji]');
  if (!b) return;
  const r = await api('/api/profile/emoji', 'POST', { emoji: b.dataset.emoji });
  if (r.ok) studentView();
});
pcard.addEventListener('change', async e => {
  if (e.target.id != 'photoin' || !e.target.files[0]) return;
  const msg = document.getElementById('photomsg');
  const form = new FormData();
  form.append('photo', e.target.files[0]);
  msg.textContent = 'Загружаю…';
  try {
    const r = await (await fetch('/api/profile/photo', { method: 'POST', body: form, headers: { 'X-Vektor': '1' } })).json();
    if (!r.ok) { msg.textContent = r.error; return }
    photoVer = Date.now();
    studentView();
  } catch (err) { msg.textContent = 'Не удалось загрузить фото. Попробуйте ещё раз.' }
});

// ---------- Избранное (звёздочка у заданий) ----------
let favSet = new Set();  // 'practice:0:3', 'hw:12:0'
async function loadFavs() {
  const r = await api('/api/favorites');
  favSet = new Set(r.ok ? r.items.map(f => `${f.kind}:${f.hw_id}:${f.idx}`) : []);
  return r.ok ? r.items : [];
}
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-fav]');
  if (!b || !cur || cur.r != 'student') return;
  const [kind, hw_id, idx] = b.dataset.fav.split(':');
  const on = !favSet.has(b.dataset.fav);
  const r = await api('/api/favorites', 'POST', { kind, hw_id: +hw_id, idx: +idx, on });
  if (!r.ok) return;
  on ? favSet.add(b.dataset.fav) : favSet.delete(b.dataset.fav);
  document.querySelectorAll(`[data-fav="${b.dataset.fav}"]`).forEach(x => { x.textContent = on ? '★' : '☆'; x.setAttribute('aria-pressed', on); x.setAttribute('aria-label', on ? 'Убрать из избранного' : 'В избранное') });
  if (document.getElementById('favs').classList.contains('on')) renderFavs();
});

// Открыть задание: ДЗ — прокрутить к нему, практику — открыть нужную задачу
async function openTask(kind, hw_id, idx) {
  if (kind == 'practice') {
    topic = 'Все'; ti = Math.max(0, list().findIndex(t => t.i == idx)); go('practice'); showT();
    pin.focus();
  } else {
    hwlist.innerHTML = ''; // ждём свежий список заданий, а не старый
    go('homework');
    for (let k = 0; k < 20 && !document.getElementById(`t_${hw_id}_${idx}`); k++) await new Promise(r => setTimeout(r, 100));
    const el = document.getElementById(`t_${hw_id}_${idx}`);
    if (el) { el.scrollIntoView({ behavior: 'smooth', block: 'center' }); const inp = document.getElementById(`a_${hw_id}_${idx}`); if (inp) inp.focus() }
  }
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-open]');
  if (b) { const [kind, hw_id, idx] = b.dataset.open.split(':'); openTask(kind, +hw_id, +idx) }
});

const favsSection = document.getElementById('favs');
async function renderFavs() {
  const items = await loadFavs();
  favsSection.innerHTML = `<h1>Избранное</h1><p style="color:var(--mute)">Отмечайте задания звёздочкой ☆ в «Практике» и «Домашнем задании» — они соберутся здесь.</p>` + (items.length
    ? `<div class="card">${items.map((f, i) => `<div class="rank"${i == items.length - 1 ? ' style="border:0"' : ''}><span style="flex:1"><span class="tag" style="margin-right:6px">${esc(f.title)}</span>${mathText(f.q)}</span><button class="btn alt" data-open="${f.kind}:${f.hw_id}:${f.idx}">Открыть</button><button class="fav" data-fav="${f.kind}:${f.hw_id}:${f.idx}" aria-label="Убрать из избранного">★</button></div>`).join('')}</div>`
    : emptyState('⭐', 'В избранном пока пусто', 'Нажмите ☆ рядом с заданием в «Практике» или «Домашнем задании» — оно появится здесь.', 'Перейти в «Практику»', 'practice'));
}

// ---------- Работа над ошибками ----------
const reviewSection = document.getElementById('review');
let reviewCls = '';
async function renderReview() {
  if (!cur) return;
  if (cur.r == 'teacher') {
    if (!myClasses.length) { const c = await api('/api/classes'); myClasses = c.ok ? c.classes : [] }
    if (!myClasses.includes(reviewCls)) reviewCls = curCls || myClasses[0] || '';
    if (!reviewCls) { reviewSection.innerHTML = '<h1>Работа над ошибками</h1>' + emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь появятся данные ваших классов.', 'Добавить класс', 'students'); return }
    const r = await api('/api/mistakes?cls=' + encodeURIComponent(reviewCls));
    const items = r.ok ? r.items : [];
    reviewSection.innerHTML = `<h1>Работа над ошибками</h1><p style="color:var(--mute)">Задания ДЗ, на которых класс ошибается чаще всего, — подсказка, что стоит разобрать на уроке.</p><label>Класс <select class="fld" id="reviewsel" style="max-width:200px">${myClasses.map(c => `<option${c == reviewCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>` + (items.length
      ? `<div class="card" style="margin-top:12px;overflow-x:auto"><table><tr><th>Задание</th><th>Ошиблись учеников</th><th>Неверных ответов</th></tr>${items.map(m => `<tr><td><span class="tag" style="margin-right:6px">${esc(m.title)}, №${m.idx + 1}</span>${mathText(m.q)}<div style="color:var(--mute);font-size:14px">Ответ: ${esc(m.a)}</div></td><td>${m.students}</td><td>${m.wrong}</td></tr>`).join('')}</table></div>`
      : '<div style="margin-top:12px">' + emptyState('✅', 'Ошибок пока нет', 'Когда ученики класса ответят на задания ДЗ неверно, здесь появятся задания, которые стоит разобрать.', 'Выдать ДЗ', 'homework') + '</div>');
    return;
  }
  const r = await api('/api/review');
  const items = r.ok ? r.items : [];
  reviewSection.innerHTML = `<h1>Работа над ошибками</h1><p style="color:var(--mute)">Задания, где был неверный ответ. Когда решите верно, задание пропадёт из списка.</p>` + (items.length
    ? `<div class="grid">${items.map(m => `<div class="card"><h3>${esc(m.title)}${m.kind == 'hw' ? `, задание ${m.idx + 1}` : ''}</h3><p style="color:var(--ink)">${mathText(m.q)}</p><p>Ваш последний ответ: «${esc(m.last_answer)}»${m.tries > 1 ? ` · попыток: ${m.tries}` : ''}</p><br><button class="btn alt" data-open="${m.kind}:${m.hw_id || 0}:${m.idx}">Решить ещё раз</button></div>`).join('')}</div>`
    : emptyState('✅', 'Исправлять нечего', 'Все задания, где были ошибки, уже решены верно. Так держать!', 'Потренироваться в «Практике»', 'practice'));
}
reviewSection.addEventListener('change', e => { if (e.target.id == 'reviewsel') { reviewCls = e.target.value; renderReview() } });

// ---------- Мотивация ----------
const motivationSection = document.getElementById('motivation');
async function renderMotivation() {
  const r = await api('/api/motivation');
  if (!r.ok) return;
  const pct = Math.min(100, Math.round(r.week_done / r.week_goal * 100));
  motivationSection.innerHTML = `<h1>Мотивация</h1><div class="grid">
<div class="card"><h3>Серия занятий</h3><p style="font:600 32px Lora,serif;color:var(--ink);margin:6px 0">${r.streak}</p><p>${r.streak ? plural(r.streak, 'день', 'дня', 'дней') + ' подряд — ' + (r.today_done ? 'сегодня уже засчитано' : 'реши задание сегодня, чтобы не прервать серию') : 'Реши хотя бы одно задание, чтобы начать серию'}</p></div>
<div class="card"><h3>Цель недели</h3><p>Верно решить ${r.week_goal} заданий (ДЗ и практика). Сделано: ${Math.min(r.week_done, r.week_goal)} из ${r.week_goal}.</p><div class="bar"><i style="width:${pct}%"></i></div>${r.week_done >= r.week_goal ? '<span class="tag" style="background:var(--ok);color:#fff">Цель выполнена!</span>' : ''}</div>
<div class="card"><h3>Всего решено заданий ДЗ</h3><p style="font:600 32px Lora,serif;color:var(--ink);margin:6px 0">${r.total_hw}</p></div>
<div class="card"><h3>Мысль дня</h3><p>${esc(r.thought)}</p></div></div>`;
}

// ---------- Уроки ----------
// Учитель создаёт урок для класса: тема, дата, конспект, видео, вопросы.
// Ученик читает конспект, смотрит видео и отвечает; правильный ответ показывает сервер после ответа.
const lessonSection = document.getElementById('lesson');
const theorySection = document.getElementById('theory');
let lessonCls = '';        // у учителя: выбранный класс
let openLessonId = null;   // открытый урок
let lessonKeep = false;    // открыть сразу нужный урок (с главной, со страницы класса)

async function ensureClasses() {
  if (!myClasses.length) { const c = await api('/api/classes'); myClasses = c.ok ? c.classes : [] }
  if (!myClasses.includes(lessonCls)) lessonCls = curCls && myClasses.includes(curCls) ? curCls : (myClasses[0] || '');
}

function lessonStatusTag(st) {
  if (!st || !st.total) return '';
  if (st.done) return `<span class="tag" style="background:var(--ok);color:#fff">пройден${st.graded === 0 ? '' : ` · ${st.score} из ${st.graded ?? st.total}`}</span>`;
  if (st.answered) return `<span class="tag">в процессе · ${st.answered} из ${st.total}</span>`;
  return '<span class="tag" style="background:var(--sky)">не начат</span>';
}

// ---------- Предметы в «Уроке» и «Теории» ----------
// Ученик сначала выбирает предмет; учитель с несколькими предметами ведёт каждый отдельно.
let teachSubj = null;        // у учителя: какой предмет открыт в «Уроке» и «Теории»
let stLessonSubj = null, stTheorySubj = null;   // у ученика: выбранный предмет
const subjName = s => s || 'Без предмета';
function teacherSubjects(items) {
  const mine = (cur && cur.user.subjects) || [];
  const extra = [...new Set(items.map(x => x.subject || ''))].filter(x => x && !mine.includes(x));
  const list = [...mine, ...extra];
  if (!list.length || items.some(x => !x.subject)) list.push('');
  if (!list.includes(teachSubj)) teachSubj = list[0];
  return list;
}
const teacherSubjectSelect = (id, list) => list.length > 1
  ? `<label>Предмет <select class="fld" id="${id}" style="max-width:240px">${list.map(x => `<option value="${esc(x)}"${x == teachSubj ? ' selected' : ''}>${esc(subjName(x))}</option>`).join('')}</select></label>` : '';
// Островки предметов для ученика: название, сколько всего и сколько нового
function subjectTiles(groups, attr, note) {
  const names = Object.keys(groups).sort((a, b) => (a == '') - (b == '') || a.localeCompare(b, 'ru'));
  return `<p class="meta" style="margin-top:0">Выберите предмет.</p><div class="tiles">${names.map(n => `<div class="card tile go" ${attr}="${esc(n)}" role="button" tabindex="0"><h3>📘 ${esc(subjName(n))}</h3><p>${note(groups[n])}</p></div>`).join('')}</div>`;
}
const groupBySubject = list => list.reduce((g, x) => ((g[x.subject || ''] = g[x.subject || ''] || []).push(x), g), {});

async function renderLessons() {
  if (!cur) return;
  stopLive();
  if (!lessonKeep) { openLessonId = null; stLessonSubj = null }
  lessonKeep = false;
  if (openLessonId) return renderLesson(openLessonId);
  if (cur.r == 'teacher') return renderTeacherLessons();
  const r = await api('/api/lessons');
  const list = r.ok ? r.lessons : [];
  const groups = groupBySubject(list);
  if (stLessonSubj !== null && !groups[stLessonSubj]) stLessonSubj = null;
  if (!list.length) {
    lessonSection.innerHTML = '<h1>Урок</h1>' + emptyState('📖', 'Уроков пока нет', 'Когда учитель добавит урок для вашего класса, он появится здесь. А пока можно потренироваться.', 'Перейти в «Практику»', 'practice');
    return;
  }
  if (stLessonSubj === null) {  // шаг 1: предметы
    lessonSection.innerHTML = '<h1>Урок</h1>' + subjectTiles(groups, 'data-lsubj', g => {
      const left = g.filter(l => l.questions && !(l.status && l.status.done)).length;
      return `Уроков: <b style="color:var(--ink)">${g.length}</b>${left ? `<br>Не пройдено: ${left}` : '<br>Все пройдены ✓'}`;
    });
    return;
  }
  const items = groups[stLessonSubj];  // шаг 2: уроки предмета
  lessonSection.innerHTML = `<h1>Урок</h1><div class="row" style="justify-content:flex-start;margin-bottom:6px"><button class="btn alt" data-lsubjback>← Все предметы</button></div><h2 style="margin:10px 0">${esc(subjName(stLessonSubj))}</h2>
<div class="card">${items.map(l => `<div class="list-row go" data-open-lesson="${l.id}" role="button" tabindex="0"><span class="ni" aria-hidden="true">📖</span><div class="grow"><b>${esc(l.title)}</b> ${lessonStatusTag(l.status)}<div class="meta">${l.day ? fmtD(l.day) : 'без даты'}${l.video ? ' · есть видео' : ''}${l.questions ? ` · заданий: ${l.questions}` : ''}</div></div></div>`).join('')}</div>`;
}

async function renderLesson(id) {
  const r = await api('/api/lessons/' + id);
  if (!r.ok) { openLessonId = null; return renderLessons() }
  const l = r.lesson, teacher = cur.r == 'teacher';
  openLessonId = id;
  if (!teacher) stLessonSubj = l.subject || '';  // «← Все уроки» вернёт к урокам этого предмета
  let quiz = '';
  if (l.questions.length) {
    if (teacher) {
      quiz = `<div class="card"><h3>✏️ Задания на урок</h3>${l.questions.map((q, i) => `<div style="border-top:1px solid var(--line);padding:10px 0;margin-top:8px"><p style="color:var(--ink);margin:0"><b>${i + 1}.</b> ${q.tag ? `<span class="tag">${esc(q.tag)}</span> ` : ''}<span style="white-space:pre-wrap">${mathText(q.q)}</span></p>${taskImg(q.img)}${
        q.type == 'choice' ? q.options.map((o, k) => `<div class="opt${k == q.correct ? ' ok' : ''}" style="cursor:default">${mathText(o)}</div>`).join('')
        : q.type == 'number' ? `<div class="meta" style="margin-top:6px">Ответ числом: <b>${esc(q.a)}</b></div>`
        : '<div class="meta" style="margin-top:6px">Развёрнутый ответ — ответы видны в «Кто прошёл»</div>'}</div>`).join('')}</div>`;
    } else {
      quiz = `<div class="card" id="lquiz"></div>`;
    }
  }
  lessonSection.innerHTML = `<div class="row" style="justify-content:flex-start;gap:10px;flex-wrap:wrap"><button class="btn alt" data-lessons-back>← Все уроки</button>${teacher ? `<span class="tag">${esc(l.cls)}</span>${l.questions.length ? `<button class="btn" data-live="${l.id}">▶ Урок в реальном времени</button>` : ''}` : ''}</div>
<h1 style="margin-top:14px">${esc(l.title)}</h1><p style="color:var(--mute)">${l.day ? fmtD(l.day) : ''}</p>
${l.summary ? `<div class="card" style="margin-bottom:14px"><h3>📘 Конспект</h3><div style="white-space:pre-wrap;color:var(--ink)">${esc(l.summary)}</div></div>` : ''}
${l.video ? `<div class="card" style="margin-bottom:14px"><h3>🎬 Видео</h3><p>Откроется в новой вкладке.</p><br><a class="btn" href="${esc(l.video)}" target="_blank" rel="noopener noreferrer">▶ Смотреть видео</a></div>` : ''}
${quiz}`;
  if (!teacher && l.questions.length) renderQuiz(l);
}

// Задания урока по одному. После ответа сервер говорит, верно ли.
const answeredQ = q => q.choice !== undefined || q.answer !== undefined;
function quizResultRow(q, i) {
  if (q.type == 'text') return `<div class="list-row"><span class="ni" aria-hidden="true">📝</span><div class="grow"><b>${i + 1}. ${mathText(q.q)}</b><div class="meta" style="white-space:pre-wrap">Ваш ответ: ${esc(q.answer)}</div><div class="meta">Развёрнутый ответ прочитает учитель</div></div></div>`;
  const ok = q.type == 'number' ? q.is_correct : q.choice == q.correct;
  const mine = q.type == 'number' ? q.answer : q.options[q.choice];
  const right = q.type == 'number' ? q.right : q.options[q.correct];
  return `<div class="list-row"><span class="ni" aria-hidden="true">${ok ? '✔️' : '❌'}</span><div class="grow"><b>${i + 1}. ${mathText(q.q)}</b><div class="meta">Ваш ответ: ${q.type == 'choice' ? mathText(mine) : esc(mine)}${ok ? '' : ' · верно: ' + (q.type == 'choice' ? mathText(right) : esc(right))}</div></div></div>`;
}
function renderQuiz(l) {
  const box = document.getElementById('lquiz');
  const next = l.questions.findIndex(q => !answeredQ(q));
  if (next == -1) {  // всё отвечено — итог
    const graded = l.questions.filter(q => q.type != 'text');
    const score = graded.filter(q => q.type == 'number' ? q.is_correct : q.choice == q.correct).length;
    box.innerHTML = `<h3>✅ ${graded.length ? `Результат: ${score} из ${graded.length}` : 'Все ответы отправлены'}</h3>` + l.questions.map(quizResultRow).join('');
    return;
  }
  const q = l.questions[next];
  const input = q.type == 'choice' ? `<div>${q.options.map((o, k) => `<button class="opt" data-lopt="${k}">${mathText(o)}</button>`).join('')}</div>`
    : q.type == 'number' ? `<div class="row" style="margin-top:8px"><input type="text" inputmode="decimal" class="fld" style="margin:0" data-lans placeholder="Ответ числом" aria-label="Ответ числом"><button class="btn" data-lsend>Ответить</button></div>`
    : `<textarea class="fld" rows="5" data-lans placeholder="Ваш развёрнутый ответ" aria-label="Развёрнутый ответ"></textarea><button class="btn" data-lsend>Отправить ответ</button>`;
  box.innerHTML = `<div class="row"><h3>❓ Задание</h3><span class="tag">${next + 1} / ${l.questions.length}</span></div><p style="color:var(--ink);font-size:17px;white-space:pre-wrap">${mathText(q.q)}</p>${taskImg(q.img)}${input}<div class="row" style="margin-top:12px"><span data-lres style="color:var(--mute)"></span><button class="btn" data-lnext hidden>Дальше</button></div>`;
  const done = () => {
    const btn = box.querySelector('[data-lnext]');
    btn.hidden = false;
    btn.textContent = l.questions.some(x => !answeredQ(x)) ? 'Дальше' : 'Посмотреть результат';
    btn.focus();
  };
  const ansField = box.querySelector('[data-lans]');
  if (ansField && q.type == 'number') ansField.addEventListener('keydown', e => { if (e.key == 'Enter') box.querySelector('[data-lsend]').click() });
  box.onclick = async e => {
    const res_ = box.querySelector('[data-lres]');
    const b = e.target.closest('[data-lopt]');
    if (b && box.querySelector('[data-lnext]').hidden) {
      box.querySelectorAll('[data-lopt]').forEach(x => x.disabled = true);
      const choice = +b.dataset.lopt;
      const res = await api(`/api/lessons/${l.id}/answer`, 'POST', { idx: next, choice });
      if (!res.ok) { res_.textContent = res.error; box.querySelectorAll('[data-lopt]').forEach(x => x.disabled = false); return }
      b.classList.add(res.correct ? 'ok' : 'bad');
      box.querySelector(`[data-lopt="${res.correct_choice}"]`).classList.add('ok');
      res_.textContent = res.correct ? 'Верно!' : 'Не совсем. Верный ответ выделен.';
      q.choice = choice; q.correct = res.correct_choice;
      return done();
    }
    const send = e.target.closest('[data-lsend]');
    if (send && box.querySelector('[data-lnext]').hidden) {
      const answer = ansField.value.trim();
      if (!answer) { res_.textContent = 'Сначала напишите ответ.'; return }
      send.disabled = true;
      const res = await api(`/api/lessons/${l.id}/answer`, 'POST', { idx: next, answer });
      if (!res.ok) { res_.textContent = res.error; send.disabled = false; return }
      ansField.disabled = true;
      q.answer = answer;
      if (q.type == 'number') {
        q.is_correct = res.correct; q.right = res.right;
        res_.innerHTML = res.correct ? '<b style="color:var(--ok)">Верно!</b>' : `Не совсем. Правильный ответ: <b>${esc(res.right)}</b>`;
      } else res_.textContent = 'Ответ отправлен — учитель его прочитает.';
      return done();
    }
    if (e.target.closest('[data-lnext]')) { renderQuiz(l); if (!l.questions.some(x => !answeredQ(x))) studentView() }
  };
}

// Учитель: уроки класса — задания, которые ученики решают на уроке
async function renderTeacherLessons() {
  await ensureClasses();
  if (!lessonCls) { lessonSection.innerHTML = '<h1>Урок</h1>' + emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь можно будет создавать для них уроки.', 'Добавить класс', 'students'); return }
  const r = await api('/api/lessons?cls=' + encodeURIComponent(lessonCls));
  const all = r.ok ? r.lessons : [];
  const subjects = teacherSubjects(all);
  const list = all.filter(l => (l.subject || '') == teachSubj);
  const canCreate = teachSubj || !((cur.user.subjects || []).length);  // в «Без предмета» новые уроки не создаём
  lessonSection.innerHTML = `<h1>Урок</h1><p style="color:var(--mute)">Задания, которые ученики решают на уроке в школе. Конспекты и видео — в разделе «Теория».</p><div class="row" style="justify-content:flex-start;flex-wrap:wrap;gap:12px"><label>Класс <select class="fld" id="lessonsel" style="max-width:200px">${myClasses.map(c => `<option${c == lessonCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>${teacherSubjectSelect('lsubjsel', subjects)}</div>
${!canCreate ? '<p class="meta">Здесь уроки, созданные до появления предметов. Новый урок создайте в разделе своего предмета.</p>' : ''}<details class="card" id="lnew" style="margin:12px 0"${list.length ? '' : ' open'}${canCreate ? '' : ' hidden'}><summary style="cursor:pointer;font-weight:700">➕ Новый урок${teachSubj ? ' по предмету «' + esc(teachSubj) + '»' : ''} для ${esc(lessonCls)}</summary>
<input class="fld" id="ltitle" placeholder="Тема урока, например: Дроби и проценты" aria-label="Тема урока">
<label>Дата урока <input class="fld" type="date" id="lday" value="${new Date().toLocaleDateString('sv-SE')}" style="max-width:200px"></label>
<h3 style="margin:16px 0 4px">Задания на урок</h3>
<details class="card" style="background:var(--bg);margin:8px 0" id="lbankbox"><summary style="cursor:pointer;font-weight:600">📚 Из банка заданий (формат ФИПИ) · выбрано: <span id="lbankn">0</span></summary>
<p class="meta" style="margin:8px 0">Отметьте задания — ученики ответят числом, ответ проверится сам. Ещё задания — в открытом банке <a href="https://fipi.ru" target="_blank" rel="noopener" style="color:var(--sage-d)">fipi.ru</a>: скопируйте условие в «Своё задание».</p>
<div id="lbank" style="max-height:340px;overflow:auto">${T.length ? T.map((t, i) => `<label style="display:flex;gap:10px;align-items:flex-start;margin:8px 0;color:var(--ink)"><input type="checkbox" data-lb="${i}"><span><span class="tag" style="margin-right:6px">${esc(t.tag)}</span>${esc(t.q)}</span></label>`).join('') : '<p>Банк заданий пока пуст.</p>'}</div></details>
<div id="lqs"></div><button class="btn alt" type="button" id="laddq">+ Своё задание</button>
<p id="lerr" style="color:var(--bad);min-height:1.4em;margin:10px 0 4px"></p><button class="btn" id="lsave">Сохранить урок</button></details>
${list.length ? `<div class="card">${list.map(l => `<div class="list-row"><span class="ni" aria-hidden="true">📖</span><div class="grow"><b class="go" data-open-lesson="${l.id}" role="button" tabindex="0" style="cursor:pointer;text-decoration:underline">${esc(l.title)}</b><div class="meta">${l.day ? fmtD(l.day) : 'без даты'}${l.questions ? ` · заданий: ${l.questions} · прошли ${l.done} из ${l.students}` : ''}</div><div data-lprog="${l.id}"></div></div><div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">${l.questions ? `<button class="btn alt" data-lwho="${l.id}">Кто прошёл</button>` : ''}${copyBtn('lesson', l.id, lessonCls)}<button class="btn alt" data-ldel="${l.id}">Удалить</button></div></div>`).join('')}</div>`
    : emptyState('📖', `Уроков для ${esc(lessonCls)}${teachSubj ? ' по предмету «' + esc(teachSubj) + '»' : ''} пока нет`, 'Создайте первый урок в форме выше — он станет «уроком дня» для класса.', '', '')}`;
}

// ---------- Урок в реальном времени: кто ответил и сколько верно, обновляется сам ----------
let liveId = null, liveTimer = null, liveData = null, liveProjector = false, liveShowRight = false;
function stopLive() { clearInterval(liveTimer); liveTimer = null; liveId = null; liveData = null; liveProjector = false; liveShowRight = false }
async function pollLive() {
  if (!liveId || !cur || cur.r != 'teacher' || !document.getElementById('lesson').classList.contains('on')) return stopLive();
  const r = await api(`/api/lessons/${liveId}/live`);
  if (!liveId) return;
  if (!r.ok) { stopLive(); return renderLessons() }
  liveData = r;
  drawLive();
}
function startLive(id) {
  stopLive();
  liveId = id;
  lessonSection.innerHTML = '<p>Загружаю…</p>';
  pollLive();
  liveTimer = setInterval(pollLive, 5000);
}
const pctOf = (a, b) => b ? Math.round(a / b * 100) : 0;
let liveTextsOpen = false;  // раскрытый список развёрнутых ответов не сворачивается при обновлении
function drawLive() {
  const d = liveData;
  if (!d) return;
  const det = lessonSection.querySelector('[data-live-texts]');
  if (det) liveTextsOpen = det.open;
  const proj = liveProjector, showRight = !proj || liveShowRight;
  const answeredAll = d.rows.filter(r => r.answered >= d.tasks.length).length;
  const card = t => {
    const quality = t.correct == null ? '' : `<div class="live-ok ${pctOf(t.correct, t.answered) >= 70 ? 'good' : pctOf(t.correct, t.answered) >= 40 ? 'mid' : 'bad'}">Верно: <b>${t.answered ? pctOf(t.correct, t.answered) + '%' : '—'}</b>${proj ? '' : ` (${t.correct} из ${t.answered})`}</div>`;
    const opts = t.type == 'choice' ? `<div class="live-opts">${t.options.map((o, k) => `<div class="live-opt${showRight && k == t.right ? ' right' : ''}"><span class="lo-text">${showRight && k == t.right ? '✓ ' : ''}${mathText(o)}</span><span class="lo-bar"><i style="width:${pctOf(t.counts[k], t.answered)}%"></i></span><b>${t.counts[k]}</b></div>`).join('')}</div>`
      : t.type == 'number' ? (showRight ? `<div class="meta">Правильный ответ: <b>${esc(t.right)}</b></div>` : '')
      : `<div class="meta">${proj ? 'Развёрнутый ответ' : 'Развёрнутый ответ — тексты ниже, под таблицей учеников'}</div>`;
    return `<div class="card live-task"><div class="row"><b>Задание ${t.idx + 1}</b><span class="tag">ответили ${t.answered} из ${d.students}</span></div><p class="live-q">${mathText(t.q)}</p><div class="bar"><i style="width:${pctOf(t.answered, d.students)}%"></i></div>${quality}${opts}</div>`;
  };
  const mark = (m, i) => !m ? '<td class="lm-none" title="Ещё не ответил">·</td>'
    : m.state == 'text' ? `<td class="lm-text" title="${esc(m.answer)}">📝</td>`
    : `<td class="lm-${m.state}" title="Ответ: ${esc(m.answer)}">${m.state == 'ok' ? '✔' : '✖'}</td>`;
  const table = proj ? '' : `<h3 style="margin:18px 0 8px">Ученики</h3><div class="gb-wrap"><table class="gb live-table"><thead><tr><th class="gb-name">Ученик</th>${d.tasks.map(t => `<th>${t.idx + 1}</th>`).join('')}<th>Готово</th></tr></thead><tbody>${d.rows.map(r => `<tr><th class="gb-name">${esc(r.student)}</th>${r.marks.map(mark).join('')}<td>${r.answered}/${d.tasks.length}</td></tr>`).join('')}</tbody></table></div>
${d.rows.some(r => r.marks.some(m => m && m.state == 'text')) ? `<details class="card" style="margin-top:12px" data-live-texts${liveTextsOpen ? ' open' : ''}><summary style="cursor:pointer;font-weight:600">📝 Развёрнутые ответы</summary>${d.tasks.filter(t => t.type == 'text').map(t => `<p style="margin-top:10px"><b>Задание ${t.idx + 1}.</b> ${mathText(t.q)}</p>${d.rows.filter(r => r.marks[t.idx]).map(r => `<div style="background:var(--bg);border-radius:10px;padding:8px 10px;margin:4px 0"><div class="meta">${esc(r.student)}</div><div style="white-space:pre-wrap;color:var(--ink)">${esc(r.marks[t.idx].answer)}</div></div>`).join('') || '<p class="meta">Пока никто не ответил.</p>'}`).join('')}</details>` : ''}
<p class="meta" style="margin-top:8px">✔ верно · ✖ неверно · 📝 развёрнутый ответ · «·» ещё не ответил. Наведите на значок, чтобы увидеть ответ.</p>`;
  lessonSection.innerHTML = `<div class="${proj ? 'live projector' : 'live'}">
<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap"><button class="btn alt" data-live-exit>← К уроку</button><button class="btn alt" data-live-proj aria-pressed="${proj}">${proj ? '✕ Выйти из режима проектора' : '🖥 На проектор'}</button>${proj ? `<button class="btn alt" data-live-right aria-pressed="${liveShowRight}">${liveShowRight ? 'Скрыть ответы' : 'Показать правильные ответы'}</button>` : ''}</div>
<h1 style="margin-top:14px">${esc(d.title)} <span class="tag">${esc(d.cls)}</span></h1>
<p class="meta"><span class="live-dot" aria-hidden="true"></span> Обновляется само каждые 5 секунд · ответили на всё: <b>${answeredAll} из ${d.students}</b>${proj ? ' · имена учеников на проекторе скрыты' : ''}</p>
<div class="live-grid">${d.tasks.map(card).join('')}</div>${table}</div>`;
}

// Своё задание: текст и способ ответа — числом, развёрнуто или вариантами
let qCounter = 0;
function addQuestionBlock() {
  const n = ++qCounter;
  const div = document.createElement('div');
  div.className = 'card';
  div.dataset.q = n;
  div.style.cssText = 'margin:8px 0;padding:12px;background:var(--bg)';
  div.innerHTML = `<div class="row"><b>Своё задание</b><button class="btn alt" type="button" data-lrmq style="padding:4px 12px">Удалить</button></div>
<textarea class="fld" data-qtext rows="3" placeholder="Условие задачи" aria-label="Условие задачи"></textarea>
<div class="imgpick"><label class="btn alt">🖼 Картинка к заданию<input type="file" accept="image/*" data-qimg-in hidden></label><span data-qimg-view class="meta"></span></div>
<label>Как ученик отвечает <select class="fld" data-qtype style="max-width:260px"><option value="number">Числом (проверится сам)</option><option value="text">Развёрнутый ответ</option><option value="choice">Выбор из вариантов</option></select></label>
<div data-show="number"><input class="fld" data-qa placeholder="Правильный ответ, например 16 или 0,25" aria-label="Правильный ответ"></div>
<div data-show="text" hidden><p class="meta" style="margin:6px 0">Ученик напишет ответ своими словами, вы увидите его в «Кто прошёл».</p></div>
<div data-show="choice" hidden><p class="meta" style="margin:6px 0">Отметьте кружком правильный вариант.</p><div data-opts></div><button class="btn alt" type="button" data-laddopt style="padding:4px 12px">+ вариант</button></div>`;
  document.getElementById('lqs').appendChild(div);
  attachMath(div.querySelector('[data-qtext]'));
  for (let i = 0; i < 3; i++) addOption(div);
  div.querySelector('[data-qtext]').focus();
}
function addOption(block) {
  const opts = block.querySelector('[data-opts]');
  if (opts.children.length >= 6) return;
  const k = opts.children.length;
  opts.insertAdjacentHTML('beforeend', `<label style="display:flex;gap:8px;align-items:center;margin:4px 0"><input type="radio" name="corr_${block.dataset.q}" value="${k}" ${k == 0 ? 'checked' : ''} aria-label="Правильный ответ"><input class="fld" data-opt style="margin:0" placeholder="Вариант ${k + 1}" aria-label="Вариант ${k + 1}"></label>`);
}

lessonSection.addEventListener('change', e => {
  if (e.target.id == 'lessonsel') { lessonCls = e.target.value; renderTeacherLessons() }
  if (e.target.id == 'lsubjsel') { teachSubj = e.target.value; renderTeacherLessons() }
  if (e.target.matches('[data-qtype]')) {
    const block = e.target.closest('[data-q]');
    block.querySelectorAll('[data-show]').forEach(x => x.hidden = x.dataset.show != e.target.value);
  }
  if (e.target.matches('[data-lb]')) document.getElementById('lbankn').textContent = lessonSection.querySelectorAll('[data-lb]:checked').length;
  if (e.target.matches('[data-qimg-in]')) {  // картинка к своему заданию урока
    const block = e.target.closest('[data-q]'), view = block.querySelector('[data-qimg-view]'), f = e.target.files[0];
    e.target.value = '';
    if (!f) return;
    view.textContent = 'Загружаю…';
    uploadImage(f).then(r => {
      if (!r.ok) { view.textContent = r.error; return }
      block.dataset.img = r.name;
      view.innerHTML = `<span class="thumb"><img src="${imgUrl(r.name)}" alt="Картинка к заданию"><button type="button" class="thumb-rm" data-qimg-rm aria-label="Убрать картинку">✕</button></span>`;
    });
  }
});
lessonSection.addEventListener('click', async e => {
  if (e.target.closest('[data-lessons-back]')) { stopLive(); openLessonId = null; lessonKeep = true; return renderLessons() }
  const ls = e.target.closest('[data-lsubj]');
  if (ls) { stLessonSubj = ls.dataset.lsubj; lessonKeep = true; return renderLessons() }
  if (e.target.closest('[data-lsubjback]')) { stLessonSubj = null; lessonKeep = true; return renderLessons() }
  const lv = e.target.closest('[data-live]');
  if (lv) return startLive(+lv.dataset.live);
  if (e.target.closest('[data-live-exit]')) { const id = liveId; stopLive(); if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); return renderLesson(id) }
  if (e.target.closest('[data-live-proj]')) { liveProjector = !liveProjector; liveShowRight = false; drawLive(); if (liveProjector && lessonSection.requestFullscreen) lessonSection.requestFullscreen().catch(() => {}); else if (!liveProjector && document.fullscreenElement) document.exitFullscreen().catch(() => {}); return }
  if (e.target.closest('[data-live-right]')) { liveShowRight = !liveShowRight; return drawLive() }
  if (!cur || cur.r != 'teacher') return;
  if (e.target.closest('#laddq')) return addQuestionBlock();
  const addOpt = e.target.closest('[data-laddopt]');
  if (addOpt) return addOption(addOpt.closest('[data-q]'));
  const rmq = e.target.closest('[data-lrmq]');
  if (rmq) return rmq.closest('[data-q]').remove();
  const qir = e.target.closest('[data-qimg-rm]');
  if (qir) { const b = qir.closest('[data-q]'); delete b.dataset.img; b.querySelector('[data-qimg-view]').innerHTML = ''; return }
  const del = e.target.closest('[data-ldel]');
  if (del) {
    if (!confirm('Удалить урок? Ответы учеников на его задания тоже удалятся.')) return;
    await api('/api/lessons/' + del.dataset.ldel, 'DELETE', {});
    return renderTeacherLessons();
  }
  const who = e.target.closest('[data-lwho]');
  if (who) {
    const box = lessonSection.querySelector(`[data-lprog="${who.dataset.lwho}"]`);
    if (box.innerHTML) { box.innerHTML = ''; return }
    const r = await api(`/api/lessons/${who.dataset.lwho}/progress`);
    const rows = r.ok ? r.students : [];
    const score = x => x.graded ? `${x.score} из ${x.graded}` : 'ответил';
    box.innerHTML = rows.length
      ? `<table style="margin-top:8px">${rows.map(x => `<tr><td>${esc(x.student)}</td><td>${x.done ? `<span class="tag" style="background:var(--ok);color:#fff">${score(x)}</span>` : x.answered ? `<span class="tag">отвечено ${x.answered} из ${x.total}</span>` : '<span class="tag" style="background:var(--rose)">не начал</span>'}</td></tr>${x.texts && x.texts.length ? `<tr><td colspan="2">${x.texts.map(t => `<div style="background:var(--bg);border-radius:10px;padding:8px 10px;margin:4px 0"><div class="meta">Задание ${t.idx + 1}: ${mathText(t.q)}</div><div style="white-space:pre-wrap;color:var(--ink)">${esc(t.answer)}</div></div>`).join('')}</td></tr>` : ''}`).join('')}</table>`
      : '<p>В классе пока нет учеников.</p>';
    return;
  }
  if (e.target.closest('#lsave')) {
    const fromBank = [...lessonSection.querySelectorAll('[data-lb]:checked')].map(i => { const t = T[+i.dataset.lb]; return { type: 'number', q: t.q, a: t.a, s: t.s || '', tag: t.tag } });
    const own = [...document.querySelectorAll('#lqs [data-q]')].map(b => {
      const type = b.querySelector('[data-qtype]').value, q = b.querySelector('[data-qtext]').value, img = b.dataset.img || '';
      if (type == 'number') return { type, q, a: b.querySelector('[data-qa]').value, img };
      if (type == 'text') return { type, q, img };
      // Варианты считаются по порядку без пустых — поправим номер правильного ответа
      const options = [...b.querySelectorAll('[data-opt]')].map(i => i.value);
      const marked = +((b.querySelector('input[type=radio]:checked') || {}).value || 0);
      const kept = options.map((o, i) => [o.trim(), i]).filter(x => x[0]);
      return { type, q, options: kept.map(x => x[0]), correct: Math.max(0, kept.findIndex(x => x[1] == marked)), img };
    });
    const body = { cls: lessonCls, subject: teachSubj || '', title: ltitle.value, day: lday.value, questions: [...fromBank, ...own] };
    lsave.disabled = true;
    const r = await api('/api/lessons', 'POST', body);
    lsave.disabled = false;
    if (!r.ok) { lerr.textContent = r.error; return }
    renderTeacherLessons();
  }
});

// Открыть урок: из списка, с главной, со страницы класса
document.addEventListener('click', e => {
  const t = e.target.closest('[data-open-lesson]');
  if (!t) return;
  if (t.dataset.lessonCls) lessonCls = t.dataset.lessonCls;
  openLessonId = t.dataset.openLesson ? +t.dataset.openLesson : null;
  lessonKeep = true;
  if (document.getElementById('lesson').classList.contains('on')) renderLessons(); else go('lesson');
});
document.addEventListener('keydown', e => {
  const t = e.target.closest && e.target.closest('[data-open-lesson],[data-lsubj]');
  if (t && (e.key == 'Enter' || e.key == ' ') && t.tagName != 'BUTTON') { e.preventDefault(); t.click() }
});

// ---------- Теория: темы по программе, у каждой конспект и видеоурок ----------
let topicOpen = null;   // у учителя: открытая тема
let topicPane = '';     // 'summary' | 'video' — какой островок открыт

// Видео прямо на странице: плеер YouTube/RuTube/VK или файл; остальное — ссылкой
function videoPlayer(t) {
  if (!t.video) return '';
  const e = t.embed;
  if (e && e.kind == 'iframe') return `<div class="video16"><iframe src="${esc(e.src)}" title="Видеоурок: ${esc(t.title)}" loading="lazy" allow="autoplay; encrypted-media; fullscreen; picture-in-picture; screen-wake-lock" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>`;
  if (e && e.kind == 'file') return `<video class="video-file" src="${esc(e.src)}" controls preload="metadata"></video>`;
  return `<a class="btn alt" href="${esc(t.video)}" target="_blank" rel="noopener noreferrer">▶ Видео</a>`;
}

async function renderTheory() {
  if (!cur) return;
  if (cur.r == 'teacher') return renderTeacherTheory();
  const r = await api('/api/topics');
  const all = (r.ok ? r.topics : []).filter(t => t.summary || t.video);
  if (topicOpen) {
    const t = all.find(x => x.id == topicOpen);
    if (t) { stTheorySubj = t.subject || ''; return renderStudentTopic(t) }
    topicOpen = null;
  }
  const groups = groupBySubject(all);
  if (stTheorySubj !== null && !groups[stTheorySubj]) stTheorySubj = null;
  if (!all.length) { theorySection.innerHTML = '<h1>Теория</h1>' + emptyState('📘', 'Конспектов пока нет', 'Когда учитель добавит конспект или видео по теме, они появятся здесь.', '', ''); return }
  if (stTheorySubj === null) {  // шаг 1: предметы
    theorySection.innerHTML = '<h1>Теория</h1>' + subjectTiles(groups, 'data-tsubj', g => `Тем: <b style="color:var(--ink)">${g.length}</b>${g.some(t => t.video) ? '<br>есть видеоуроки' : ''}`);
    return;
  }
  const list = groups[stTheorySubj];  // шаг 2: темы предмета по порядку программы
  theorySection.innerHTML = `<h1>Теория</h1><div class="row" style="justify-content:flex-start;margin-bottom:6px"><button class="btn alt" data-tsubjback>← Все предметы</button></div><h2 style="margin:10px 0 4px">${esc(subjName(stTheorySubj))}</h2><p style="color:var(--mute);margin-top:0">Выберите тему, чтобы открыть конспект или видеоурок.</p>
<div class="card">${list.map((t, i) => `<div class="list-row go" data-topic="${t.id}" role="button" tabindex="0" style="cursor:pointer"><span class="ni" aria-hidden="true">${i + 1}</span><div class="grow"><b>${esc(t.title)}</b><div class="meta">${[t.summary && '📘 конспект', t.video && '🎬 видеоурок'].filter(Boolean).join(' · ')}</div></div></div>`).join('')}</div>`;
}

// Ученик: тема → островки «Конспект» и «Видеоурок», открыт тот, что выбран
function renderStudentTopic(t) {
  const tile = (key, icon, name, has, hint) => has
    ? `<div class="card tile go${topicPane == key ? ' on' : ''}" data-tpane="${key}" role="button" tabindex="0" aria-pressed="${topicPane == key}"><h3>${icon} ${name}</h3><p>${hint}</p></div>`
    : `<div class="card tile" style="opacity:.6"><h3>${icon} ${name}</h3><p>Учитель ещё не добавил</p></div>`;
  const pane = topicPane == 'summary' && t.summary
    ? `<div class="card" style="margin-top:14px"><h3>📘 Конспект</h3><div class="note">${formatNote(t.summary)}</div></div>`
    : topicPane == 'video' && t.video
    ? `<div class="card" style="margin-top:14px"><h3>🎬 Видеоурок</h3>${videoPlayer(t)}</div>`
    : '';
  theorySection.innerHTML = `<div class="row" style="justify-content:flex-start;gap:10px"><button class="btn alt" data-topics-back>← Все темы</button></div>
<h1 style="margin-top:14px">${esc(t.title)}</h1>
<div class="tiles">${tile('summary', '📘', 'Конспект', t.summary, 'Прочитать главное по теме')}${tile('video', '🎬', 'Видеоурок', t.video, 'Посмотреть объяснение')}</div>${pane}`;
}

async function renderTeacherTheory() {
  await ensureClasses();
  if (!lessonCls) { theorySection.innerHTML = '<h1>Теория</h1>' + emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь можно будет вести темы по программе.', 'Добавить класс', 'students'); return }
  const r = await api('/api/topics?cls=' + encodeURIComponent(lessonCls));
  const all = r.ok ? r.topics : [];
  if (topicOpen) {
    const t = all.find(x => x.id == topicOpen);
    if (t) return renderTopic(t);
    topicOpen = null;
  }
  const subjects = teacherSubjects(all);
  const list = all.filter(t => (t.subject || '') == teachSubj);
  const canCreate = teachSubj || !((cur.user.subjects || []).length);
  theorySection.innerHTML = `<h1>Теория</h1><p style="color:var(--mute)">Темы по программе: класс ${esc(lessonCls)}${teachSubj ? ', ' + esc(teachSubj) : ''}. Нажмите на тему, чтобы добавить конспект и видеоурок.</p>`
    + `<div class="row" style="justify-content:flex-start;flex-wrap:wrap;gap:12px">${myClasses.length > 1 ? `<label>Класс <select class="fld" id="theorysel" style="max-width:200px">${myClasses.map(c => `<option${c == lessonCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>` : ''}${teacherSubjectSelect('tsubjsel', subjects)}</div>`
    + (canCreate ? '' : '<p class="meta">Здесь темы, созданные до появления предметов. Новые темы добавляйте в разделе своего предмета.</p>')
    + `<div class="card" style="margin:12px 0"${canCreate || list.length ? '' : ' hidden'}><div class="row" style="gap:8px"${canCreate ? '' : ' hidden'}><input class="fld" id="tnew" style="margin:0" placeholder="Новая тема, например: Дроби и проценты" aria-label="Название новой темы"><button class="btn" id="tadd">Добавить тему</button></div><p id="terr" style="color:var(--bad);min-height:1.2em;margin:6px 0 0"></p>
${list.length && otherClasses(lessonCls).length ? `<details id="tcopy"><summary style="cursor:pointer;font-weight:600">📋 Скопировать темы в другой класс</summary>
<label style="display:block;margin-top:8px">В класс <select class="fld" id="tcopycls" style="max-width:200px">${otherClasses(lessonCls).map(c => `<option>${esc(c)}</option>`).join('')}</select></label>
<div class="meta" style="margin:6px 0">Отметьте темы${teachSubj ? ' по предмету «' + esc(teachSubj) + '»' : ''} — скопируются вместе с конспектом и видео. Темы с таким же названием в том классе пропускаются.</div>
<label style="display:block;margin:4px 0"><input type="checkbox" id="tcopyall" checked> <b>Все темы</b></label>
${list.map(t => `<label style="display:block;margin:4px 0 4px 18px"><input type="checkbox" data-tcopy="${t.id}" checked> ${esc(t.title)}</label>`).join('')}
<button class="btn" id="tcopygo" style="margin-top:8px">Скопировать</button> <span id="tcopymsg" class="meta" role="status"></span></details>` : ''}</div>`
    + (list.length
      ? `<div class="card">${list.map((t, i) => `<div class="list-row"><span class="ni" aria-hidden="true">${i + 1}</span><div class="grow go" data-topic="${t.id}" role="button" tabindex="0" style="cursor:pointer"><b>${esc(t.title)}</b><div class="meta">${t.summary ? '📘 конспект есть' : '📘 конспекта нет'} · ${t.video ? '🎬 видео есть' : '🎬 видео нет'}</div></div><div style="display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end"><button class="btn alt" data-tmove="up" data-id="${t.id}" aria-label="Выше" title="Выше" ${i == 0 ? 'disabled' : ''} style="padding:6px 12px">↑</button><button class="btn alt" data-tmove="down" data-id="${t.id}" aria-label="Ниже" title="Ниже" ${i == list.length - 1 ? 'disabled' : ''} style="padding:6px 12px">↓</button><button class="btn alt" data-tdel="${t.id}">Удалить</button></div></div>`).join('')}</div>`
      : emptyState('📘', `Тем для ${esc(lessonCls)}${teachSubj ? ' по предмету «' + esc(teachSubj) + '»' : ''} пока нет`, 'Добавьте темы по программе в поле выше — потом к каждой можно прикрепить конспект и видеоурок.', '', ''));
}

function renderTopic(t) {
  const pane = topicPane == 'summary'
    ? `<div class="card" style="margin-top:14px"><h3>📘 Конспект</h3><textarea class="fld" id="tsummary" rows="14" placeholder="Главное по теме: определения, правила, примеры. Оформляйте кнопками сверху: заголовки, списки, правило в рамке, формулы." aria-label="Конспект">${esc(t.summary)}</textarea><div class="row"><span id="tmsg" class="meta"></span><button class="btn" id="tsavesum">Сохранить конспект</button></div></div>`
    : topicPane == 'video'
    ? `<div class="card" style="margin-top:14px"><h3>🎬 Видеоурок</h3><p class="meta" style="margin:4px 0 8px">Вставьте ссылку на видео с YouTube, RuTube или VK Видео (или на файл .mp4) — оно появится на сайте плеером.</p><div class="row" style="gap:8px"><input class="fld" id="tvideo" style="margin:0" value="${esc(t.video || '')}" placeholder="https://rutube.ru/video/…" aria-label="Ссылка на видео"><button class="btn" id="tsavevid">Сохранить</button></div><p id="tmsg" class="meta" style="min-height:1.2em"></p>${t.video ? `${t.embed ? '' : '<p class="meta">Этот сайт нельзя показать плеером — ученики откроют видео по ссылке.</p>'}${videoPlayer(t)}<p style="margin-top:10px"><button class="btn alt" id="tdelvid">Убрать видео</button></p>` : ''}</div>`
    : '';
  theorySection.innerHTML = `<div class="row" style="justify-content:flex-start;gap:10px;flex-wrap:wrap"><button class="btn alt" data-topics-back>← Все темы</button><span class="tag">${esc(lessonCls)}</span>${t.subject ? subjTag(t.subject) : ''}</div>
<h1 style="margin-top:14px">${esc(t.title)}</h1>
<div class="tiles">
<div class="card tile go${topicPane == 'summary' ? ' on' : ''}" data-tpane="summary" role="button" tabindex="0" aria-pressed="${topicPane == 'summary'}"><h3>📘 Конспект</h3><p>${t.summary ? 'Добавлен — нажмите, чтобы изменить' : 'Ещё не добавлен'}</p></div>
<div class="card tile go${topicPane == 'video' ? ' on' : ''}" data-tpane="video" role="button" tabindex="0" aria-pressed="${topicPane == 'video'}"><h3>🎬 Видеоурок</h3><p>${t.video ? 'Прикреплён — нажмите, чтобы посмотреть' : 'Ещё не прикреплён'}</p></div>
</div>${pane}`;
  const ts = document.getElementById('tsummary');
  attachFormat(ts);     // сверху — оформление, под ним — формулы
  attachMath(ts, true);
}

theorySection.addEventListener('change', e => {
  if (e.target.id == 'theorysel') { lessonCls = e.target.value; topicOpen = null; renderTheory() }
  if (e.target.id == 'tsubjsel') { teachSubj = e.target.value; topicOpen = null; renderTheory() }
  if (e.target.id == 'tcopyall') theorySection.querySelectorAll('[data-tcopy]').forEach(c => c.checked = e.target.checked);
  if (e.target.matches('[data-tcopy]')) { const all = theorySection.querySelectorAll('[data-tcopy]'); document.getElementById('tcopyall').checked = [...all].every(c => c.checked) }
});
theorySection.addEventListener('keydown', e => {
  const t = e.target.closest('[data-topic],[data-tpane],[data-tsubj]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
  if (e.target.id == 'tnew' && e.key == 'Enter') document.getElementById('tadd').click();
});
theorySection.addEventListener('click', async e => {
  if (!cur) return;
  if (cur.r != 'teacher') {  // ученик: выбор темы и островка, без редактирования
    if (e.target.closest('[data-topics-back]')) { topicOpen = null; topicPane = ''; return renderTheory() }
    const ts = e.target.closest('[data-tsubj]');
    if (ts) { stTheorySubj = ts.dataset.tsubj; return renderTheory() }
    if (e.target.closest('[data-tsubjback]')) { stTheorySubj = null; return renderTheory() }
    const op = e.target.closest('[data-topic]');
    if (op) { topicOpen = +op.dataset.topic; topicPane = ''; return renderTheory() }
    const pn = e.target.closest('[data-tpane]');
    if (pn) { topicPane = topicPane == pn.dataset.tpane ? '' : pn.dataset.tpane; return renderTheory() }
    return;
  }
  const msg = text => { const m = document.getElementById('tmsg'); if (m) m.textContent = text };
  if (e.target.closest('[data-topics-back]')) { topicOpen = null; topicPane = ''; return renderTeacherTheory() }
  if (e.target.closest('#tcopygo')) {
    const ids = [...theorySection.querySelectorAll('[data-tcopy]:checked')].map(c => +c.dataset.tcopy), msg = document.getElementById('tcopymsg');
    if (!ids.length) { msg.textContent = 'Отметьте хотя бы одну тему.'; return }
    const to = document.getElementById('tcopycls').value;
    const r = await api('/api/topics/copy', 'POST', { from_cls: lessonCls, to_cls: to, ids });
    msg.textContent = r.ok ? `✓ В ${to} скопировано: ${r.copied}${r.skipped ? `, пропущено (уже есть): ${r.skipped}` : ''}` : r.error;
    return;
  }
  if (e.target.closest('#tadd')) {
    const r = await api('/api/topics', 'POST', { cls: lessonCls, subject: teachSubj || '', title: document.getElementById('tnew').value });
    if (!r.ok) { document.getElementById('terr').textContent = r.error; return }
    return renderTeacherTheory();
  }
  const open = e.target.closest('[data-topic]');
  if (open) { topicOpen = +open.dataset.topic; topicPane = ''; return renderTeacherTheory() }
  const mv = e.target.closest('[data-tmove]');
  if (mv) { await api(`/api/topics/${mv.dataset.id}/move`, 'POST', { dir: mv.dataset.tmove }); return renderTeacherTheory() }
  const del = e.target.closest('[data-tdel]');
  if (del) {
    if (!confirm('Удалить тему вместе с конспектом и видео?')) return;
    await api('/api/topics/' + del.dataset.tdel, 'DELETE', {});
    return renderTeacherTheory();
  }
  const pane = e.target.closest('[data-tpane]');
  if (pane) { topicPane = topicPane == pane.dataset.tpane ? '' : pane.dataset.tpane; await renderTeacherTheory(); const f = document.getElementById(topicPane == 'summary' ? 'tsummary' : 'tvideo'); if (f) f.focus(); return }
  const save = async (data, ok) => {
    const r = await api('/api/topics/' + topicOpen, 'POST', data);
    if (!r.ok) { msg(r.error); return }
    await renderTeacherTheory(); msg(ok);
  };
  if (e.target.closest('#tsavesum')) return save({ summary: document.getElementById('tsummary').value }, 'Сохранено ✓');
  if (e.target.closest('#tsavevid')) return save({ video: document.getElementById('tvideo').value.trim() }, 'Сохранено ✓');
  if (e.target.closest('#tdelvid')) return save({ video: '' }, 'Видео убрано');
});

// ---------- Настройки: тема и уведомления (хранятся на сервере) ----------
function applyTheme(t) { document.documentElement.dataset.theme = t; dk.checked = t == 'dark' }
async function loadSettings() {
  const r = await api('/api/settings');
  if (!r.ok || !cur) return;
  mySettings = r.settings;
  applyTheme(mySettings.theme);
}

let tgWait = null;   // пока пользователь подключает Telegram — проверяем, получилось ли
async function renderSettings() {
  if (!cur) return;
  const r = await api('/api/settings');
  if (!r.ok) return;
  const st = mySettings = r.settings, tg = st.telegram, student = cur.r == 'student';
  applyTheme(st.theme);
  const flags = student
    ? [['remind_new_hw', 'Новое домашнее задание', 'Сообщим, как только учитель выдаст задание'],
       ['remind_deadline', 'Напоминание о сроке сдачи', 'В Telegram накануне срока после 16:00, если задание ещё не сделано']]
    : [['tg_messages', 'Новые сообщения учеников', 'Без текста сообщения — только кто написал и ссылка на сайт'],
       ['tg_submissions', 'Развёрнутые ответы на проверку', 'Когда ученик отправит ответ, который проверяете вы']];
  setbox.innerHTML = `<div class="card" style="margin-top:14px"><h3>🔔 Уведомления</h3>
${flags.map(([k, name, hint]) => `<div class="sw" style="display:block;margin:10px 0"><label><input type="checkbox" data-flag="${k}" ${st[k] ? 'checked' : ''}> ${name}</label><div style="margin:2px 0 0 26px;color:var(--mute);font-size:14px">${hint}</div></div>`).join('')}
</div>
<div class="card" style="margin-top:14px"><h3>✈️ Telegram</h3>${
    !tg.available ? '<p>Уведомления в Telegram пока не включены на сервере школы.</p>'
    : tg.linked ? `<p><span class="tag" style="background:var(--ok);color:#fff">Подключён</span> Уведомления приходят в Telegram.</p><button class="btn alt" id="tgoff">Отключить Telegram</button>`
    : `<p>Подключите Telegram, чтобы уведомления приходили на телефон. Откроется бот школы — нажмите в нём «Запустить».</p><button class="btn" id="tgon">Подключить Telegram</button><p id="tgmsg" class="meta" style="min-height:1.2em;margin-top:8px"></p>`}</div>`;
}
setbox.addEventListener('change', async e => {
  const f = e.target.closest('[data-flag]');
  if (!f) return;
  const r = await api('/api/settings', 'POST', { [f.dataset.flag]: f.checked });
  if (r.ok) mySettings = r.settings; else f.checked = !f.checked;
});
setbox.addEventListener('click', async e => {
  if (e.target.closest('#tgon')) {
    const r = await api('/api/settings/telegram', 'POST', {});
    const msg = document.getElementById('tgmsg');
    if (!r.ok) { msg.textContent = r.error; return }
    window.open(r.url, '_blank', 'noopener');
    msg.innerHTML = `Если бот не открылся — <a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" style="color:var(--sage-d)">откройте ссылку</a>. Ждём подключения…`;
    clearInterval(tgWait);
    let tries = 0;
    tgWait = setInterval(async () => {  // 5 минут проверяем, нажал ли «Запустить»
      if (++tries > 100 || !cur || !document.getElementById('settings').classList.contains('on')) return clearInterval(tgWait);
      const s2 = await api('/api/settings');
      if (s2.ok && s2.settings.telegram.linked) { clearInterval(tgWait); renderSettings() }
    }, 3000);
  }
  if (e.target.closest('#tgoff')) {
    if (!confirm('Отключить уведомления в Telegram?')) return;
    await api('/api/settings/telegram', 'DELETE', {});
    renderSettings();
  }
});

// ---------- Профиль учителя: ФИО и предметы (можно поменять) ----------
function drawTeacherCard(user) {
  const subs = user.subjects || [];
  pcard.innerHTML = `<h3 style="margin:0">${esc([user.surname, user.name, user.patronymic].filter(Boolean).join(' '))}</h3><span style="color:var(--mute)">Учитель${subs.length ? ' · ' + subs.map(esc).join(', ') : ''}</span>
<details style="margin-top:12px"${subs.length ? '' : ' open'}><summary style="cursor:pointer;font-weight:600">${subs.length ? 'Изменить предметы' : '⚠️ Укажите предмет, который вы ведёте'}</summary>
<label style="display:block;margin-top:8px">Предметы (если несколько — через запятую)<input class="fld" id="psubj" value="${esc(subs.join(', '))}" autocomplete="off"></label>
<button class="btn" id="psubjsave">Сохранить</button> <span id="psubjmsg" class="meta" role="status"></span></details>`;
  attachSubjectHints(document.getElementById('psubj'));
}
pcard.addEventListener('click', async e => {
  if (!e.target.closest('#psubjsave') || !cur || cur.r != 'teacher') return;
  const r = await api('/api/profile/subjects', 'POST', { subjects: document.getElementById('psubj').value });
  const msg = document.getElementById('psubjmsg');
  if (!r.ok) { msg.style.color = 'var(--bad)'; msg.textContent = r.error; return }
  cur.user.subjects = r.subjects;
  drawTeacherCard(cur.user);
  fillSubjectSelect();
  document.getElementById('psubjmsg').textContent = 'Сохранено ✓';
});
// Предмет в форме ДЗ: один — пишем текстом, несколько — выбор, ни одного — просим указать в профиле
function fillSubjectSelect() {
  const subs = (cur && cur.user.subjects) || [];
  const box = document.getElementById('hwsubjbox');
  if (!box) return;
  box.innerHTML = subs.length > 1
    ? `<label>Предмет <select id="hwsubj" class="fld" style="max-width:240px">${subs.map(x => `<option>${esc(x)}</option>`).join('')}</select></label>`
    : subs.length ? `<span class="meta">Предмет: <b style="color:var(--ink)">${esc(subs[0])}</b></span>`
    : `<span class="meta">⚠️ Предмет не указан — <a href="#" data-go="profile" style="color:var(--sage-d)">укажите его в «Профиле»</a>, чтобы ученики видели, по какому он предмету.</span>`;
}

// ---------- Копирование в другой класс: ДЗ, урок, темы теории ----------
const otherClasses = from => myClasses.filter(c => c != from);
const copyBtn = (kind, id, from) => otherClasses(from).length ? `<button class="btn alt" data-copy="${kind}:${id}:${esc(from)}" title="Скопировать в другой свой класс">Копировать</button>` : '';
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-copy]');
  if (b && cur && cur.r == 'teacher') {
    const [kind, id, from] = b.dataset.copy.split(':');
    const host = b.closest('[data-hwcard], .list-row');
    const old = host.nextElementSibling && host.nextElementSibling.matches('.copybox') ? host.nextElementSibling : host.querySelector(':scope > .copybox');
    if (old) { old.remove(); return }
    const box = document.createElement('div');
    box.className = 'copybox';
    box.dataset.copyTarget = `${kind}:${id}`;
    box.innerHTML = `<label>Скопировать в класс <select class="fld">${otherClasses(from).map(c => `<option>${esc(c)}</option>`).join('')}</select></label><button class="btn" data-copy-go>Скопировать</button><span class="meta" data-copy-msg role="status"></span>
<p class="meta" style="margin:6px 0 0">${kind == 'hw' ? 'Ученики того класса получат задание (и уведомление, если включили его). Решения учеников не копируются.' : 'Скопируются задания урока. Ответы учеников не копируются.'}</p>`;
    if (host.matches('[data-hwcard]')) host.appendChild(box); else host.after(box);
    return;
  }
  const go = e.target.closest('[data-copy-go]');
  if (go && cur && cur.r == 'teacher') {
    const box = go.closest('.copybox'), [kind, id] = box.dataset.copyTarget.split(':'), cls = box.querySelector('select').value;
    const msg = box.querySelector('[data-copy-msg]');
    go.disabled = true;
    const r = await api(kind == 'hw' ? `/api/homework/${id}/copy` : `/api/lessons/${id}/copy`, 'POST', { cls });
    go.disabled = false;
    msg.textContent = r.ok ? `✓ Скопировано в ${cls}` : r.error;
  }
});

// ---------- Родитель: только просмотр успеваемости ребёнка ----------
const HW_STATUS = { done: ['Сделано ✓', 'var(--ok)', '#fff'], done_late: ['Сделано с опозданием', '#d69e2e', '#fff'],
  missed: ['Не сдано в срок', 'var(--bad)', '#fff'], progress: ['В процессе', 'var(--sky)', ''], todo: ['Не начато', 'var(--rose)', ''],
  read: ['Без заданий', 'var(--line)', ''] };
const parentAddForm = () => `<div class="card" style="margin-top:14px"><h3>➕ Добавить ребёнка</h3><p>Попросите ребёнка открыть на платформе «Профиль» → «Код для родителя» и продиктовать код.</p>
<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap"><input class="fld" id="pcodein" style="margin:0;max-width:200px" placeholder="Например, ABCD-2345" aria-label="Код от ребёнка" autocomplete="off"><button class="btn" id="pcodeadd">Добавить</button></div><p id="pcodemsg" style="min-height:1.2em;margin:6px 0 0"></p></div>`;
async function renderParentHome() {
  if (!cur || cur.r != 'parent') return;
  hgrid.className = '';
  const c = await api('/api/parent/children');
  const kids = c.ok ? c.children : [];
  if (!kids.length) { hgrid.innerHTML = emptyState('👨‍👩‍👧', 'Ребёнок ещё не добавлен', 'Добавьте ребёнка по коду из его профиля.', '', '') + parentAddForm(); return }
  if (!kids.some(k => k.id == parentChild)) parentChild = kids[0].id;
  const r = await api('/api/parent/child/' + parentChild);
  if (!r.ok) { hgrid.innerHTML = `<div class="card"><p>${esc(r.error)}</p></div>`; return }
  const pick = kids.length > 1 ? `<div class="sw" role="group" aria-label="Ребёнок" style="margin-bottom:12px">${kids.map(k => `<button class="btn ${k.id == parentChild ? '' : 'alt'}" data-pchild="${k.id}" aria-pressed="${k.id == parentChild}">${esc(k.name)}, ${esc(k.cls)}</button>`).join('')}</div>` : '';
  const ch = r.child;
  const hw = r.homework.length ? r.homework.map(h => { const [label, bg, fg] = HW_STATUS[h.status];
    return `<div class="list-row"><span class="ni" aria-hidden="true">📚</span><div class="grow">${subjTag(h.subject)} <b>${esc(h.title)}</b>${h.personal ? ' <span class="tag" style="background:var(--sky)">личное</span>' : ''}<div class="meta">${h.due ? 'Срок: ' + fmtD(h.due) : 'Без срока'}${h.extended ? ' (продлён)' : ''}${h.total ? ` · сделано ${h.done} из ${h.total}` : ''}${h.pending ? ` · на проверке у учителя: ${h.pending}` : ''}</div></div><span class="tag" style="background:${bg};${fg ? 'color:' + fg : ''}">${label}</span></div>` }).join('')
    : '<p>Домашних заданий пока нет.</p>';
  const ls = r.lessons.length ? r.lessons.map(l => `<div class="list-row"><span class="ni" aria-hidden="true">📖</span><div class="grow"><b>${esc(l.title)}</b><div class="meta">${l.day ? fmtD(l.day) : ''}</div></div><span class="tag">${!l.answered ? 'не отвечал' : l.graded ? `верно ${l.score} из ${l.graded}` : 'ответил'}</span></div>`).join('')
    : '<p>Уроков пока не было.</p>';
  const hist = r.history.length ? r.history.map(e => `<div class="list-row"><div class="grow">${esc(e.reason)}<div class="meta">${fmtTime(e.at)}</div></div><b style="color:${e.delta > 0 ? 'var(--ok)' : 'var(--bad)'}">${e.delta > 0 ? '+' : '−'}${Math.abs(e.delta)}</b></div>`).join('') : '<p>Начислений пока нет.</p>';
  hgrid.innerHTML = `${pick}<div class="dash-stack">
<div class="tiles">
<div class="card tile"><h3>👤 ${esc(ch.surname)} ${esc(ch.name)}</h3><p>Класс ${esc(ch.cls)}</p></div>
<div class="card tile"><h3>⭐ Баллы</h3><div class="big">${r.pts}</div><p>за задания</p></div>
<div class="card tile"><h3>🏆 Рейтинг</h3><div class="big">${r.place || '—'}</div><p>место из ${r.class_size} в классе</p></div>
<div class="card tile"><h3>📈 За 30 дней</h3><div class="big">${r.month_pct ?? '—'}${r.month_pct == null ? '' : '%'}</div><p>выполнено из заданий со сроком в эти дни</p></div>
</div>
<div class="card"><h3>📚 Домашние задания</h3>${hw}</div>
<div class="card"><h3>📖 Уроки</h3>${ls}</div>
<div class="card"><h3>⭐ История баллов</h3>${hist}</div>
<div class="card"><h3>👩‍🏫 Учителя класса</h3><p>${r.teachers.length ? r.teachers.map(esc).join('<br>') : 'Учителя ещё не закреплены за классом.'}</p></div>
</div>`;
}
async function renderParentProfile() {
  if (!cur || cur.r != 'parent') return;
  let box = document.getElementById('pkids');
  if (!box) { box = document.createElement('div'); box.id = 'pkids'; pcard.after(box) }
  const c = await api('/api/parent/children');
  const kids = c.ok ? c.children : [];
  box.innerHTML = `<div class="card" style="margin-top:14px"><h3>👨‍👩‍👧 Мои дети</h3>${kids.length ? kids.map(k => `<p>${esc(k.surname)} ${esc(k.name)}, ${esc(k.cls)}</p>`).join('') : '<p>Пока никого.</p>'}<p class="meta">Ребёнок может отвязать вас в своём профиле — тогда его успеваемость перестанет быть видна.</p></div>${parentAddForm()}`;
}
document.addEventListener('click', async e => {
  if (!cur || cur.r != 'parent') return;
  const k = e.target.closest('[data-pchild]');
  if (k) { parentChild = +k.dataset.pchild; return renderParentHome() }
  if (e.target.closest('#pcodeadd')) {
    const msg = document.getElementById('pcodemsg');
    const r = await api('/api/parent/link', 'POST', { code: document.getElementById('pcodein').value });
    if (!r.ok) { msg.style.color = 'var(--bad)'; msg.textContent = r.error; return }
    msg.style.color = 'var(--ok)'; msg.textContent = 'Готово ✓';
    if (document.getElementById('profile').classList.contains('on')) renderParentProfile(); else renderParentHome();
  }
});

// Ученик: код для родителя и список привязанных родителей (в «Профиле»)
async function renderParentCodeCard() {
  let box = document.getElementById('pparents');
  if (!box) { box = document.createElement('div'); box.id = 'pparents'; box.className = 'card'; box.style.marginTop = '14px'; pcard.after(box) }
  const r = await api('/api/parents');
  const list = r.ok ? r.parents : [];
  box.innerHTML = `<h3>👨‍👩‍👧 Для родителей</h3><p>Родитель сможет только смотреть твои баллы, домашние задания и результаты уроков. Переписку с учителями и тексты ответов он не увидит.</p>
<button class="btn" id="pcodeget">Код для родителя</button><div id="pcodebox" role="status"></div>
${list.length ? `<p style="margin-top:12px"><b>Видят твою успеваемость:</b></p>${list.map(p => `<div class="row" style="justify-content:flex-start;gap:10px"><span>${esc(p.name)}</span><button class="btn alt" data-punlink="${p.id}" style="padding:4px 12px">Отвязать</button></div>`).join('')}` : ''}`;
}
document.addEventListener('click', async e => {
  if (!cur || cur.r != 'student') return;
  if (e.target.closest('#pcodeget')) {
    const r = await api('/api/parent-code', 'POST', {});
    const box = document.getElementById('pcodebox');
    box.innerHTML = r.ok ? `<p style="margin-top:10px">Код: <b class="pcode">${esc(r.code)}</b></p><p class="meta">Действует до ${fmtD(r.expires)}, один раз. Родитель выбирает «Родитель» → «Регистрация» и вводит его. Новый код отменяет старый.</p>` : `<p style="color:var(--bad)">${esc(r.error)}</p>`;
  }
  const u = e.target.closest('[data-punlink]');
  if (u) {
    if (!confirm('Отвязать родителя? Он перестанет видеть твою успеваемость.')) return;
    await api('/api/parents/' + u.dataset.punlink, 'DELETE', {});
    renderParentCodeCard();
  }
});

// ---------- «Проверка» (учитель): предмет → класс → ДЗ → ученик → его работа ----------
const chkSection = document.getElementById('checking');
let chk = { subj: null, cls: null, hw: null, student: null }, chkOverview = null;
const NO_SUBJ_LABEL = 'Без предмета';
const subjLabel = s => s || NO_SUBJ_LABEL;
const STATE_TAG = { done: ['сделано ✓', 'var(--ok)', '#fff'], done_late: ['сделано с опозданием', '#d69e2e', '#fff'],
  pending: ['ждёт проверки', 'var(--sage-d)', 'var(--card)'], missed: ['не сдано в срок', 'var(--bad)', '#fff'],
  progress: ['в процессе', 'var(--sky)', ''], todo: ['не начинал', 'var(--rose)', ''], read: ['без заданий', 'var(--line)', ''] };
const stateTag = x => { const [t, bg, fg] = STATE_TAG[x.status]; return `<span class="tag" style="background:${bg};${fg ? 'color:' + fg : ''}">${t}</span>` };
function chkCrumbs() {
  const parts = [['root', 'Проверка']];
  if (chk.subj !== null && (chkOverview && chkOverview.subjects.length > 1)) parts.push(['subj', subjLabel(chk.subj)]);
  if (chk.cls) parts.push(['cls', chk.cls]);
  if (chk.hw) parts.push(['hw', chk.hwTitle || 'Задание']);
  if (chk.student) parts.push(['student', chk.studentName || 'Ученик']);
  // не <nav>: этот тег уже занят боковым меню и получил бы его стили
  return `<div class="crumbs" role="navigation" aria-label="Где вы">${parts.map(([k, t], i) => i == parts.length - 1 ? `<span aria-current="page">${esc(t)}</span>` : `<button type="button" data-crumb="${k}">${esc(t)}</button>`).join('<span aria-hidden="true">›</span>')}</div>`;
}
async function renderChecking() {
  if (!cur || cur.r != 'teacher') return;
  const o = await api('/api/check/overview');
  if (!o.ok) { chkSection.innerHTML = `<h1>Проверка</h1><div class="card"><p>${esc(o.error)}</p></div>`; return }
  chkOverview = o;
  if (!o.classes.length) { chkSection.innerHTML = '<h1>Проверка</h1>' + emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики».', 'Добавить класс', 'students'); return }
  if (chk.subj === null && o.subjects.length <= 1) chk.subj = o.subjects[0] ?? '';
  if (chk.student) return chkStudent();
  if (chk.hw) return chkHomework();
  if (chk.cls) return chkClassHW();
  if (chk.subj !== null) return chkClasses();
  // шаг 1: предметы (+ всё, что ждёт проверки)
  const bySubj = s => o.pending.filter(p => p.subject == s).length;
  chkSection.innerHTML = `<h1>Проверка</h1>${chkPendingCard(o.pending)}<p class="meta">Выберите предмет.</p>
<div class="tiles">${o.subjects.map(sj => `<div class="card tile go" data-csubj="${esc(sj)}" role="button" tabindex="0"><h3>📘 ${esc(subjLabel(sj))}</h3><p>${bySubj(sj) ? `Ждут проверки: <b style="color:var(--ink)">${bySubj(sj)}</b>` : 'Новых ответов нет'}</p></div>`).join('')}</div>`;
}
function chkPendingCard(list) {
  if (!list.length) return '';
  return `<details class="card" style="margin-bottom:14px;border-color:var(--sage)" open><summary style="cursor:pointer;font-weight:700">📝 Ждут проверки: ${list.length}</summary>
${list.slice(0, 30).map(p => `<div class="list-row go" data-cjump="${p.hw_id}:${p.student_id}:${esc(p.cls)}:${esc(p.subject)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">🧑‍🎓</span><div class="grow"><b>${esc(p.student)}</b>, ${esc(p.cls)}<div class="meta">${p.subject ? esc(p.subject) + ' · ' : ''}«${esc(p.title)}», задание ${p.idx + 1} · ${fmtTime(p.submitted_at)}</div></div><span class="tag">открыть</span></div>`).join('')}</details>`;
}
function chkClasses() {
  const o = chkOverview;
  const pend = c => o.pending.filter(p => p.cls == c && p.subject == chk.subj).length;
  chkSection.innerHTML = `<h1>Проверка</h1>${chkCrumbs()}${o.subjects.length > 1 ? '' : chkPendingCard(o.pending)}<p class="meta">${o.subjects.length > 1 ? esc(subjLabel(chk.subj)) + ' · ' : ''}Выберите класс.</p>
<div class="tiles">${o.classes.map(c => `<div class="card tile go" data-ccls="${esc(c)}" role="button" tabindex="0"><h3>👥 ${esc(c)}</h3><p>${pend(c) ? `Ждут проверки: <b style="color:var(--ink)">${pend(c)}</b>` : 'Новых ответов нет'}</p></div>`).join('')}</div>`;
}
async function chkClassHW() {
  const r = await api(`/api/check/homework?cls=${encodeURIComponent(chk.cls)}&subject=${encodeURIComponent(chk.subj || '')}`);
  const list = r.ok ? r.homework : [];
  chkSection.innerHTML = `<h1>Проверка</h1>${chkCrumbs()}${!r.ok ? `<div class="card"><p>${esc(r.error)}</p></div>`
    : list.length ? `<p class="meta">Выберите домашнее задание.</p><div class="card">${list.map(h => `<div class="list-row go" data-chw="${h.id}" data-title="${esc(h.title)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">📚</span><div class="grow"><b>${esc(h.title)}</b>${h.for_student ? ` <span class="tag" style="background:var(--sky)">👤 ${esc(h.for_student)}</span>` : ''}<div class="meta">${h.due ? 'Срок: ' + fmtD(h.due) : 'Без срока'} · выдано ${fmtD(h.created.slice(0, 10))}${h.tasks ? ` · сделали ${h.done} из ${h.students}` : ' · без заданий'}</div>${h.tasks && h.students ? `<div class="bar" style="margin:6px 0 0"><i style="width:${Math.round(h.done / h.students * 100)}%"></i></div>` : ''}</div>${h.pending ? `<span class="tag" style="background:var(--sage-d);color:var(--card)">📝 ${h.pending}</span>` : ''}</div>`).join('')}</div>`
    : emptyState('📚', 'Заданий пока нет', `По предмету «${esc(subjLabel(chk.subj))}» для ${esc(chk.cls)} ещё ничего не выдано.`, 'Выдать задание', 'homework')}`;
}
async function chkHomework() {
  const r = await api('/api/check/hw/' + chk.hw);
  if (!r.ok) { chk.hw = null; return renderChecking() }
  const h = r.hw;
  chk.hwTitle = h.title;
  const counts = s => r.students.filter(x => x.status == s).length;
  chkSection.innerHTML = `<h1>Проверка</h1>${chkCrumbs()}
<div class="card" data-hwcard="${h.id}" style="margin-bottom:14px"><div class="row"><h3 style="margin:0">${h.subject ? subjTag(h.subject) + ' ' : ''}${esc(h.title)}</h3><div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end"><button class="btn alt" data-cedit>Изменить</button>${copyBtn('hw', h.id, h.cls)}<button class="btn alt" data-cdel>Удалить</button></div></div>
${h.text ? `<p style="white-space:pre-wrap;color:var(--ink)">${mathText(h.text)}</p>` : ''}<p class="meta">${h.due ? 'Срок: ' + fmtD(h.due) : 'Без срока'} · заданий: ${h.tasks}${h.personal ? ' · личное задание' : ''}</p><div data-ceditbox></div></div>
<div class="chk-sum"><span>✓ сделали: <b>${counts('done') + counts('done_late')}</b></span><span>📝 ждут проверки: <b>${counts('pending')}</b></span><span>⏳ в процессе: <b>${counts('progress')}</b></span><span>✖ не сдали в срок: <b>${counts('missed')}</b></span><span>не начинали: <b>${counts('todo')}</b></span></div>
<div class="card">${r.students.length ? r.students.map(x => `<div class="list-row go" data-cstudent="${x.id}" data-name="${esc(x.student)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">🧑‍🎓</span><div class="grow"><b>${esc(x.student)}</b><div class="meta">${x.total ? `решено ${x.done} из ${x.total}` : 'без заданий'}${x.pending ? ` · на проверке: ${x.pending}` : ''}${x.extended ? ` · личный срок до ${fmtD(x.due)}` : ''}</div></div>${stateTag(x)}</div>`).join('') : '<p>В классе пока нет учеников.</p>'}</div>`;
}
async function chkStudent() {
  const r = await api(`/api/check/hw/${chk.hw}/student/${chk.student}`);
  if (!r.ok) { chk.student = null; return renderChecking() }
  chk.studentName = r.student.name; chk.hwTitle = r.hw.title;
  const task = t => {
    let body;
    if (t.type == 'text') {
      const s = t.submission;
      if (!s) body = '<p class="meta">Ответа пока нет.</p>';
      else {
        const st = { pending: ['ждёт проверки', 'var(--sage-d)', 'var(--card)'], accepted: ['принято', 'var(--ok)', '#fff'], returned: ['возвращено на доработку', 'var(--rose)', ''] }[s.status];
        body = `<p style="margin:6px 0"><span class="tag" style="background:${st[1]};${st[2] ? 'color:' + st[2] : ''}">${st[0]}</span> <span class="meta">отправлено ${fmtTime(s.submitted_at)}</span></p>
${s.answer ? `<div class="chk-answer">${esc(s.answer)}</div>` : ''}${s.photos.length ? `<div class="thumbs">${photoThumbs(s.photos)}</div>` : ''}
${s.comment ? `<p style="color:var(--ink);margin:6px 0">💬 Ваш комментарий: ${esc(s.comment)}</p>` : ''}
${s.status == 'pending' ? `<div class="chk-review" data-review="${t.idx}"><label class="meta" style="display:block;margin-top:8px">Комментарий ученику (при возврате — обязательно)<textarea class="fld" rows="3" data-rcomment placeholder="Например: верно, но добавь пример с числами"></textarea></label>
<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap"><button class="btn" data-raccept>Принять</button><button class="btn alt" data-rreturn>Вернуть на доработку</button><span class="meta" data-rmsg role="status"></span></div></div>` : ''}`;
      }
    } else {
      body = `<p class="meta" style="margin:6px 0">Верный ответ: <b style="color:var(--ink)">${esc(t.a)}</b></p>` + (t.solved
        ? `<p style="margin:0"><span class="tag" style="background:var(--ok);color:#fff">решено</span> <span class="meta">${fmtTime(t.at)} · +${t.pts} ${t.pts < 10 ? '(с опозданием)' : ''}</span></p>`
        : '<p style="margin:0"><span class="tag" style="background:var(--rose)">не решено</span></p>');
    }
    return `<div class="card" style="margin-bottom:12px"><p style="color:var(--ink);margin:0"><b>Задание ${t.idx + 1}.</b> <span style="white-space:pre-wrap">${mathText(t.q)}</span></p>${taskImg(t.img)}${body}</div>`;
  };
  chkSection.innerHTML = `<h1>Проверка</h1>${chkCrumbs()}
<div class="row" style="flex-wrap:wrap;gap:8px;margin-bottom:12px"><div><h2 style="margin:0">${esc(r.student.name)}</h2><p class="meta" style="margin:2px 0 0">«${esc(r.hw.title)}» · решено ${r.state.done} из ${r.state.total}${r.state.due ? ' · срок ' + fmtD(r.state.due) : ''}${r.state.extended ? ' (личный)' : ''}</p></div>${stateTag(r.state)}</div>
${r.tasks.length ? r.tasks.map(task).join('') : '<div class="card"><p>В этом задании нет задач — только описание.</p></div>'}
<div class="row" style="gap:8px;flex-wrap:wrap"><button class="btn alt" data-cnav="${r.prev ?? ''}" ${r.prev ? '' : 'disabled'}>← Предыдущий ученик</button><button class="btn alt" data-crumb="hw">Весь класс</button><button class="btn alt" data-cnav="${r.next ?? ''}" ${r.next ? '' : 'disabled'}>Следующий ученик →</button></div>`;
}
chkSection.addEventListener('keydown', e => {
  const t = e.target.closest('[role=button]');
  if (t && (e.key == 'Enter' || e.key == ' ') && t.tagName != 'BUTTON') { e.preventDefault(); t.click() }
});
chkSection.addEventListener('click', async e => {
  if (!cur || cur.r != 'teacher') return;
  const go_ = fn => { scrollTo(0, 0); return fn() };
  const cr = e.target.closest('[data-crumb]');
  if (cr) {
    const k = cr.dataset.crumb;
    if (k == 'root') chk = { subj: null, cls: null, hw: null, student: null };
    if (k == 'subj') Object.assign(chk, { cls: null, hw: null, student: null });
    if (k == 'cls') Object.assign(chk, { hw: null, student: null });
    if (k == 'hw') chk.student = null;
    return go_(renderChecking);
  }
  const sj = e.target.closest('[data-csubj]');
  if (sj) { chk.subj = sj.dataset.csubj; return go_(renderChecking) }
  const cl = e.target.closest('[data-ccls]');
  if (cl) { chk.cls = cl.dataset.ccls; return go_(renderChecking) }
  const hw = e.target.closest('[data-chw]');
  if (hw) { chk.hw = +hw.dataset.chw; chk.hwTitle = hw.dataset.title; return go_(renderChecking) }
  const sd = e.target.closest('[data-cstudent]');
  if (sd) { chk.student = +sd.dataset.cstudent; chk.studentName = sd.dataset.name; return go_(renderChecking) }
  const nv = e.target.closest('[data-cnav]');
  if (nv && nv.dataset.cnav) { chk.student = +nv.dataset.cnav; return go_(renderChecking) }
  const jp = e.target.closest('[data-cjump]');
  if (jp) {
    const [hwId, sid, cls, subj] = jp.dataset.cjump.split(':');
    chk = { subj, cls, hw: +hwId, student: +sid };
    return go_(renderChecking);
  }
  // Проверка развёрнутого ответа: принять или вернуть, с комментарием
  const rv = e.target.closest('[data-review]');
  if (rv && (e.target.closest('[data-raccept]') || e.target.closest('[data-rreturn]'))) {
    const accept = !!e.target.closest('[data-raccept]'), comment = rv.querySelector('[data-rcomment]').value.trim();
    const msg = rv.querySelector('[data-rmsg]');
    if (!accept && !comment) { msg.style.color = 'var(--bad)'; msg.textContent = 'Напишите, что нужно исправить.'; return }
    const r = await api('/api/submissions/review', 'POST', { student_id: chk.student, hw_id: chk.hw, idx: +rv.dataset.review, accept, comment });
    if (!r.ok) { msg.style.color = 'var(--bad)'; msg.textContent = r.error; return }
    return chkStudent();
  }
  // Изменить / удалить ДЗ (перенесено сюда из раздела «Домашнее задание»)
  if (e.target.closest('[data-cedit]')) {
    const box = chkSection.querySelector('[data-ceditbox]');
    if (box.innerHTML) { box.innerHTML = ''; return }
    const r = await api('/api/check/hw/' + chk.hw), h = r.hw;
    box.innerHTML = `<div class="card" style="margin-top:12px;background:var(--bg)"><b>Изменить задание</b><input class="fld" data-e="title" value="${esc(h.title)}" aria-label="Название"><textarea class="fld" data-e="text" rows="3" aria-label="Описание">${esc(h.text || '')}</textarea><label>Срок сдачи <input class="fld" type="date" data-e="due" value="${h.due || ''}" style="max-width:200px"></label><p data-e="err" style="color:var(--bad);min-height:1.2em;margin:4px 0"></p><div style="display:flex;gap:6px"><button class="btn" data-csave>Сохранить</button><button class="btn alt" data-cedit>Отмена</button></div><p class="meta" style="margin-top:8px">Сами задачи не меняются, чтобы не испортить уже проверенные ответы.</p></div>`;
    return;
  }
  if (e.target.closest('[data-csave]')) {
    const box = chkSection.querySelector('[data-ceditbox]'), v = k => box.querySelector(`[data-e="${k}"]`).value;
    const r = await api(`/api/homework/${chk.hw}/edit`, 'POST', { title: v('title'), text: v('text'), due: v('due') });
    if (!r.ok) { box.querySelector('[data-e="err"]').textContent = r.error; return }
    return chkHomework();
  }
  if (e.target.closest('[data-cdel]')) {
    if (!confirm('Удалить задание? Решения и ответы учеников по нему тоже удалятся.')) return;
    await api('/api/homework/' + chk.hw, 'DELETE', {});
    Object.assign(chk, { hw: null, student: null });
    return go_(renderChecking);
  }
});

// ---------- Журнал успеваемости (учитель) ----------
const gbSection = document.getElementById('gradebook');
let gbCls = '', gbPreset = 'month', gbFrom = '', gbTo = '', gbSubj = '';   // gbSubj: '' — все предметы, '__none__' — без предмета
const isoDay = d => d.toLocaleDateString('sv-SE');
function gbRange() {
  if (gbPreset == 'custom' && gbFrom && gbTo) return [gbFrom, gbTo];
  const to = new Date(), from = new Date();
  from.setDate(to.getDate() - ({ week: 7, month: 30, quarter: 90 }[gbPreset] || 30));
  return [isoDay(from), isoDay(to)];
}
const gbClass = p => p == null ? 'g-none' : p >= 80 ? 'g-good' : p >= 50 ? 'g-mid' : 'g-bad';
function gbCell(c, col) {
  if (!c) return '<td class="g-none" title="Не для этого ученика">—</td>';
  const marks = [], tips = [`${c.done} из ${c.total}`];
  if (col.kind == 'hw') {
    if (c.missed) { marks.push('<span class="g-mark" aria-hidden="true">✖</span>'); tips.push('не сдано в срок') }
    if (c.late) { marks.push('<span class="g-mark" aria-hidden="true">⏰</span>'); tips.push('с опозданием') }
    if (c.pending) { marks.push('<span class="g-mark" aria-hidden="true">📝</span>'); tips.push('на проверке: ' + c.pending) }
  } else if (c.absent) { marks.push('<span class="g-mark" aria-hidden="true">∅</span>'); tips.push('не отвечал') }
  const tip = tips.join(', ');
  return `<td class="${gbClass(c.pct)}" title="${esc(tip)}"><b>${c.pct}%</b>${marks.join('')}<span class="sr-only"> (${esc(tip)})</span></td>`;
}
async function renderGradebook() {
  if (!cur || cur.r != 'teacher') return;
  if (!myClasses.length) { const c = await api('/api/classes'); myClasses = c.ok ? c.classes : [] }
  if (!myClasses.includes(gbCls)) gbCls = curCls && myClasses.includes(curCls) ? curCls : (myClasses[0] || '');
  if (!gbCls) { gbSection.innerHTML = '<h1>Журнал</h1>' + emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики».', 'Добавить класс', 'students'); return }
  const [from, to] = gbRange();
  const q = `cls=${encodeURIComponent(gbCls)}&from=${from}&to=${to}${gbSubj ? '&subject=' + encodeURIComponent(gbSubj) : ''}`;
  const r = await api('/api/gradebook?' + q);
  const presets = [['week', 'Неделя'], ['month', 'Месяц'], ['quarter', 'Четверть'], ['custom', 'Свой период']];
  let body;
  if (!r.ok) body = `<div class="card"><p style="color:var(--bad)">${esc(r.error)}</p></div>`;
  else if (!r.rows.length) body = emptyState('👥', 'В классе пока нет учеников', 'Журнал заполнится, когда ученики зарегистрируются.', '', '');
  else if (!r.columns.length) body = emptyState('📒', 'За этот период заданий нет', 'Выберите период побольше или выдайте домашнее задание.', '', '');
  else body = `<p style="color:var(--mute)">Средний результат класса${gbSubj ? (gbSubj == '__none__' ? ' (без предмета)' : ' по предмету «' + esc(gbSubj) + '»') : ''}: <b style="color:var(--ink)">${r.class_pct ?? '—'}${r.class_pct == null ? '' : '%'}</b> · заданий и уроков: ${r.columns.length}</p>
<div class="gb-wrap" tabindex="0" aria-label="Таблица журнала, прокручивается вбок"><table class="gb">
<thead><tr><th scope="col" class="gb-name">Ученик</th>${r.columns.map(c => `<th scope="col"><span class="gb-kind">${c.kind == 'hw' ? '📚 ДЗ' : '📖 Урок'}${!gbSubj && c.subject ? ' · ' + esc(c.subject) : ''}${c.personal ? ' · личное' : ''}</span><span class="gb-title">${esc(c.title)}</span><span class="gb-date">${fmtD(c.day)}</span></th>`).join('')}<th scope="col">Итого</th></tr></thead>
<tbody>${r.rows.map(row => `<tr><th scope="row" class="gb-name">${esc(row.student)}</th>${row.cells.map((c, i) => gbCell(c, r.columns[i])).join('')}<td class="${gbClass(row.total_pct)} gb-total"><b>${row.total_pct ?? '—'}${row.total_pct == null ? '' : '%'}</b></td></tr>`).join('')}</tbody>
<tfoot><tr><th scope="row" class="gb-name">Среднее</th>${r.averages.map(a => `<td><b>${a ?? '—'}${a == null ? '' : '%'}</b></td>`).join('')}<td><b>${r.class_pct ?? '—'}${r.class_pct == null ? '' : '%'}</b></td></tr></tfoot>
</table></div>
<div class="gb-legend"><span><i class="g-good"></i>80–100%</span><span><i class="g-mid"></i>50–79%</span><span><i class="g-bad"></i>меньше 50%</span><span>✖ не сдано в срок</span><span>⏰ с опозданием</span><span>📝 ответ на проверке</span><span>∅ не отвечал на уроке</span><span>— не для этого ученика</span></div>
<p class="meta">ДЗ — процент решённых заданий (развёрнутый ответ считается, когда вы его приняли). Урок — процент верных ответов. Итого — всё сделанное за период из всех заданий. Наведите на ячейку, чтобы увидеть подробности.</p>`;
  gbSection.innerHTML = `<h1>Журнал</h1>
<div class="card" style="margin-bottom:14px"><div class="gb-controls">
<label>Класс <select class="fld" id="gbcls">${myClasses.map(c => `<option${c == gbCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>
${r.ok && (r.subjects.length > 1 || gbSubj) ? `<label>Предмет <select class="fld" id="gbsubj"><option value="">Все предметы</option>${r.subjects.map(x => `<option value="${esc(x)}"${x == gbSubj ? ' selected' : ''}>${x == '__none__' ? 'Без предмета' : esc(x)}</option>`).join('')}</select></label>` : ''}
<div class="sw" role="group" aria-label="Период">${presets.map(([k, n]) => `<button class="btn ${gbPreset == k ? '' : 'alt'}" data-gbp="${k}" aria-pressed="${gbPreset == k}">${n}</button>`).join('')}</div>
${gbPreset == 'custom' ? `<div class="gb-dates"><label>С <input type="date" class="fld" id="gbfrom" value="${from}"></label><label>по <input type="date" class="fld" id="gbto" value="${to}"></label></div>` : `<span class="meta">${fmtD(from)} — ${fmtD(to)}</span>`}
${r.ok && r.columns.length && r.rows.length ? `<a class="btn" href="/api/gradebook.xlsx?${q}" download>⬇ Скачать в Excel</a>` : ''}
</div></div>${body}`;
}
gbSection.addEventListener('click', e => {
  const p = e.target.closest('[data-gbp]');
  if (!p) return;
  if (p.dataset.gbp == 'custom' && gbPreset != 'custom') [gbFrom, gbTo] = gbRange();
  gbPreset = p.dataset.gbp;
  renderGradebook();
});
gbSection.addEventListener('change', e => {
  if (e.target.id == 'gbcls') { gbCls = e.target.value; gbSubj = ''; renderGradebook() }
  if (e.target.id == 'gbsubj') { gbSubj = e.target.value; renderGradebook() }
  if (e.target.id == 'gbfrom' || e.target.id == 'gbto') {
    gbFrom = document.getElementById('gbfrom').value; gbTo = document.getElementById('gbto').value;
    if (gbFrom && gbTo) renderGradebook();
  }
});

// ---------- Подарочки ----------
const giftsSection = document.getElementById('gifts');
async function renderGifts() {
  if (!cur) return;
  if (cur.r == 'teacher') return renderTeacherGifts();
  const r = await api('/api/gifts');
  if (!r.ok) { giftsSection.innerHTML = `<h1>Подарочки</h1><p>${esc(r.error)}</p>`; return }
  const card = i => {
    const short = r.pts < i.price;
    let extra = '';
    if (i.code == 'smile' && !i.owned) extra = `<select class="fld" data-pick="emoji" aria-label="Смайлик" style="width:auto">${r.emojis.map(e => `<option>${e}</option>`).join('')}</select>`;
    if (i.code == 'extension') extra = r.extendable.length
      ? `<select class="fld" data-pick="hw" aria-label="Какое ДЗ продлить">${r.extendable.map(h => `<option value="${h.id}">${esc(h.title)} (до ${fmtD(h.due)})</option>`).join('')}</select>`
      : '<p>Сейчас нет заданий, которые можно продлить: продление покупается только до дедлайна и один раз.</p>';
    const desc = { photo: 'После покупки загрузите фото в «Профиле».', extension: `Срок сдачи сдвигается на ${r.extension_days} дня. Только до дедлайна.`, course: 'Учитель получит сообщение и пришлёт материалы в чат.' }[i.code] || (i.from_teacher ? 'Бонус от вашего учителя.' : '');
    const disabled = i.owned || short || (i.code == 'extension' && !r.extendable.length);
    return `<div class="card gift${short && !i.owned ? ' lock' : ''}" data-code="${i.code}" data-bonus="${i.bonus_id || ''}"><h3>${esc(i.title)}</h3><p>${i.price} баллов${desc ? ' · ' + desc : ''}</p>${i.owned ? '' : extra}<br><button class="btn" data-buy ${disabled ? 'disabled style="opacity:.55;cursor:default"' : ''}>${i.owned ? 'Уже ваше' : short ? 'Ещё ' + (i.price - r.pts) + ' баллов' : (i.code == 'extension' && !r.extendable.length) ? 'Нечего продлить' : 'Купить'}</button><p class="giftmsg" style="margin-top:8px"></p></div>`;
  };
  const builtIn = r.items.filter(i => !i.from_teacher), fromTeacher = r.items.filter(i => i.from_teacher);
  giftsSection.innerHTML = `<h1>Подарочки</h1><p style="color:var(--mute)">Баллы можно обменять на бонусы. Сейчас у вас <b>${r.pts}</b> баллов.</p><p style="color:var(--mute)">Баллы дают за домашние задания: сдано вовремя — 10 баллов за задание, опоздание до 24 часов — 5, больше 24 часов — 0.</p><div class="grid">${builtIn.map(card).join('')}</div><h2 style="margin-top:24px">Бонусы от учителя</h2>${fromTeacher.length ? `<div class="grid">${fromTeacher.map(card).join('')}</div>` : '<div class="card"><p>Учитель пока не добавил своих бонусов. Когда добавит, они появятся здесь.</p></div>'}`;
}
giftsSection.addEventListener('click', async e => {
  const b = e.target.closest('[data-buy]');
  if (!b || !cur || cur.r != 'student') return;
  const c = b.closest('.gift'), msg = c.querySelector('.giftmsg');
  const body = { code: c.dataset.code };
  if (c.dataset.bonus) body.bonus_id = +c.dataset.bonus;
  const pick = c.querySelector('[data-pick]');
  if (pick) body[pick.dataset.pick == 'hw' ? 'hw_id' : 'emoji'] = pick.dataset.pick == 'hw' ? +pick.value : pick.value;
  const title = c.querySelector('h3').textContent;
  if (!confirm(`Купить «${title}»? Баллы спишутся сразу.`)) return;
  b.disabled = true;
  const r = await api('/api/gifts/buy', 'POST', body);
  if (!r.ok) { msg.style.color = 'var(--bad)'; msg.textContent = r.error; b.disabled = false; return }
  await renderGifts();
  const again = giftsSection.querySelector(`.gift[data-code="${body.code}"]${body.bonus_id ? `[data-bonus="${body.bonus_id}"]` : ''} .giftmsg`);
  if (again) { again.style.color = 'var(--ok)'; again.textContent = r.message }
  studentView();
});

// Учитель в «Подарочках»: бонусы своего класса и что купили ученики
let giftCls = '';
async function renderTeacherGifts() {
  if (!myClasses.length) { const c = await api('/api/classes'); myClasses = c.ok ? c.classes : [] }
  if (!myClasses.includes(giftCls)) giftCls = curCls || myClasses[0] || '';
  if (!giftCls) { giftsSection.innerHTML = '<h1>Подарочки</h1>' + emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь появятся данные ваших классов.', 'Добавить класс', 'students'); return }
  const r = await api('/api/bonuses?cls=' + encodeURIComponent(giftCls));
  const bon = r.ok ? r.bonuses : [], pur = r.ok ? r.purchases : [];
  giftsSection.innerHTML = `<h1>Подарочки</h1><p style="color:var(--mute)">Добавьте классу свои бонусы за баллы. Когда ученик покупает бонус, вам приходит сообщение в «Чат с учениками».</p><label>Класс <select class="fld" id="giftsel" style="max-width:200px">${myClasses.map(c => `<option${c == giftCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>
<div class="card" style="margin-top:12px"><h3>Бонусы класса ${esc(giftCls)}</h3>${bon.length ? bon.map(b => `<div class="rank"><span style="flex:1">${esc(b.title)}</span><span class="tag">${b.price} баллов</span><button class="btn alt" data-delbonus="${b.id}">Удалить</button></div>`).join('') : '<p>Своих бонусов пока нет.</p>'}
<div class="row" style="flex-wrap:wrap;margin-top:12px"><input type="text" class="fld" id="bontitle" placeholder="Например: +1 к оценке за четверть" aria-label="Название бонуса" style="flex:2;margin:0;min-width:200px"><input type="number" class="fld" id="bonprice" placeholder="Цена" min="1" max="1000" aria-label="Цена в баллах" style="width:110px;margin:0"><button class="btn" id="bonadd">Добавить бонус</button></div><p id="bonerr" style="color:var(--bad);min-height:1.2em"></p></div>
<div class="card" style="margin-top:14px;overflow-x:auto"><h3>Что купили ученики ${esc(giftCls)}</h3>${pur.length ? `<table><tr><th>Когда</th><th>Ученик</th><th>Что</th><th>Баллы</th></tr>${pur.map(p => `<tr><td style="white-space:nowrap">${fmtTime(p.created)}</td><td>${esc(p.surname + ' ' + p.name)}</td><td>${esc(p.title)}</td><td>${p.price}</td></tr>`).join('')}</table>` : '<p>Покупок пока нет.</p>'}</div>`;
}
giftsSection.addEventListener('change', e => { if (e.target.id == 'giftsel') { giftCls = e.target.value; renderTeacherGifts() } });
giftsSection.addEventListener('click', async e => {
  if (!cur || cur.r != 'teacher') return;
  const d = e.target.closest('[data-delbonus]');
  if (d) { if (confirm('Удалить бонус? Ученики больше не смогут его купить.')) { await api('/api/bonuses/' + d.dataset.delbonus, 'DELETE', {}); renderTeacherGifts() } return }
  if (e.target.closest('#bonadd')) {
    const r = await api('/api/bonuses', 'POST', { cls: giftCls, title: bontitle.value.trim(), price: parseInt(bonprice.value, 10) });
    if (!r.ok) { bonerr.textContent = r.error; return }
    renderTeacherGifts();
  }
});

function rankHTML(list, meId) {
  return list.length
    ? list.map((x, i) => `<div class="rank"${i == list.length - 1 ? ' style="border:0"' : ''}><b>${i + 1}</b>${x.photo ? avatarHTML(x, 30) : ''}<span style="flex:1">${esc(x.surname + ' ' + x.name)} ${esc(x.emoji || '')}${x.id == meId ? ' (вы)' : ''}</span><span class="tag">Баллы: ${x.pts || 0}</span></div>`).join('')
    : '<p>В этом классе пока нет учеников.</p>';
}

// ---------- Учитель: главная (классы и быстрые переходы) ----------
// Учитель сам добавляет классы, которые ведёт. От этого зависит, каких учеников,
// какие ДЗ, рейтинги и переписки он видит: ученики «распределяются» по классу.
let myClasses = [];
const LETTERS = 'АБВГДЕЖЗИКЛМНОПРСТУФХЦЧШЭЮЯ'.split('');

async function renderTeacherHome() {
  const r = await api('/api/classes');
  myClasses = r.ok ? r.classes : [];
  fillClassSelects();
  await renderTeacherDash();
}

// ---------- Учитель: рейтинг и страница класса ----------
async function renderRating() {
  if (!curCls) { rtitle.textContent = 'Рейтинг класса'; rlist.innerHTML = emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь появятся данные ваших классов.', 'Добавить класс', 'students').replace('class="card empty"', 'class="empty"'); return }
  rtitle.textContent = 'Рейтинг класса ' + curCls;
  const r = await api('/api/rating?cls=' + encodeURIComponent(curCls));
  rlist.innerHTML = r.ok ? rankHTML(r.rating, null) : `<p>${esc(r.error)}</p>`;
}
rsel.onchange = () => { curCls = rsel.value; renderRating() };
hwsel.onchange = () => { curCls = hwsel.value; renderHW() };

async function openClass(c) {
  cptitle.textContent = 'Урок: ' + c; curCls = c;
  go('classpage');
  const [hw, rt] = await Promise.all([api('/api/homework?cls=' + encodeURIComponent(c)), api('/api/rating?cls=' + encodeURIComponent(c))]);
  cphw.textContent = (hw.ok ? hw.homework.length : 0) + ' заданий выдано';
  cplist.innerHTML = rt.ok ? rankHTML(rt.rating, null) : '';
  // «Урок дня» класса — настоящий урок, созданный учителем
  const lod = await api('/api/lesson-of-day?cls=' + encodeURIComponent(c));
  const card = document.querySelector('#classpage .grid .card');
  const l = lod.ok && lod.lesson;
  card.innerHTML = l
    ? `<h3>📖 Урок дня</h3><p>${esc(l.title)}${l.day ? ' · ' + fmtD(l.day) : ''}</p><br><button class="btn" data-open-lesson="${l.id}" data-lesson-cls="${esc(c)}">Открыть урок</button>`
    : `<h3>📖 Урок дня</h3><p>Уроков для ${esc(c)} пока нет.</p><br><button class="btn" data-open-lesson="" data-lesson-cls="${esc(c)}">Создать урок</button>`;
}
document.addEventListener('click', e => { if (e.target.closest('[data-rmcls]')) return; const c = e.target.closest('[data-cls]'); if (c) openClass(c.dataset.cls) });
document.addEventListener('keydown', e => { const c = e.target.closest && e.target.closest('[data-cls]'); if (c && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); openClass(c.dataset.cls) } });

// ---------- Домашние задания ----------
let customT = [];
const bankItems = () => T.map(t => ({ tag: t.tag, q: t.q, a: t.a, s: t.s, type: 'number' })).concat(customT);
function renderBank() {
  const on = new Set([...hwbank.querySelectorAll('input:checked')].map(i => +i.dataset.b));
  hwbank.innerHTML = bankItems().map((t, i) => `<label style="display:flex;gap:10px;align-items:flex-start;margin:8px 0;color:var(--ink)"><input type="checkbox" data-b="${i}" ${on.has(i) || i >= T.length && i == T.length + customT.length - 1 && hwbank.dataset.new ? 'checked' : ''}><span><span class="tag" style="margin-right:6px">${esc(t.tag)}</span>${t.img ? '🖼 ' : ''}${mathText(t.q)}</span></label>`).join('');
  hwbank.dataset.new = '';
}
hwctext.onchange = () => { hwca.hidden = hwctext.checked }; // развёрнутому ответу число не нужно
hwcadd.onclick = () => {
  const q = hwcq.value.trim(), a = hwca.value.trim(), text = hwctext.checked;
  if (!q || (!a && !text)) { hwerr.textContent = 'Для своего задания нужны текст и ответ (или отметка «развёрнутый ответ»).'; return }
  hwerr.textContent = '';
  customT.push({ tag: text ? 'Развёрнутый ответ' : 'Своё', q, a: text ? '' : a, s: '', type: text ? 'text' : 'number', img: hwcImg });
  hwcImg = ''; drawHwcImg();
  hwcq.value = hwca.value = ''; hwctext.checked = false; hwca.hidden = false; hwbank.dataset.new = '1'; renderBank();
};
renderBank();

// ---------- Картинки: к заданию (учитель) и фото решения (ученик) ----------
// Перед отправкой большие фото с телефона уменьшаются прямо в браузере — так быстрее и экономнее.
async function shrinkImage(file) {
  if (!/^image\//.test(file.type)) return file;
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: 'from-image' });
    const k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
    if (k == 1 && file.size < 2.5e6) return file;
    const c = document.createElement('canvas');
    c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
    c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
    const png = file.type == 'image/png';
    return await new Promise(res => c.toBlob(b => res(b || file), png ? 'image/png' : 'image/jpeg', 0.85));
  } catch (e) { return file }
}
async function uploadImage(file) {
  const form = new FormData();
  form.append('image', await shrinkImage(file), file.name || 'image.jpg');
  try {
    const r = await fetch('/api/images', { method: 'POST', body: form, headers: { 'X-Vektor': '1' } });
    return await r.json();
  } catch (e) { return { ok: false, error: 'Не удалось загрузить картинку. Проверьте интернет.' } }
}
const imgUrl = n => '/api/images/' + encodeURIComponent(n);
const taskImg = n => n ? `<a href="${imgUrl(n)}" target="_blank" rel="noopener" class="task-img-link" title="Открыть крупно"><img class="task-img" src="${imgUrl(n)}" alt="Рисунок к заданию" loading="lazy"></a>` : '';
const photoThumbs = (list, rmKey) => (list || []).map((n, k) => `<span class="thumb"><a href="${imgUrl(n)}" target="_blank" rel="noopener" title="Открыть крупно"><img src="${imgUrl(n)}" alt="Фото решения ${k + 1}" loading="lazy"></a>${rmKey ? `<button type="button" class="thumb-rm" data-photo-rm="${rmKey}:${k}" aria-label="Убрать фото ${k + 1}">✕</button>` : ''}</span>`).join('');

// Картинка к своему заданию в ДЗ
let hwcImg = '';
function drawHwcImg() { hwcimgview.innerHTML = hwcImg ? `<span class="thumb"><img src="${imgUrl(hwcImg)}" alt="Картинка к заданию"><button type="button" class="thumb-rm" id="hwcimgrm" aria-label="Убрать картинку">✕</button></span>` : '' }
attachMath(hwcq); attachMath(hwx);
hwcimg.onchange = async () => {
  const f = hwcimg.files[0]; hwcimg.value = '';
  if (!f) return;
  hwcimgview.textContent = 'Загружаю…';
  const r = await uploadImage(f);
  if (!r.ok) { hwcimgview.textContent = ''; hwerr.textContent = r.error; return }
  hwcImg = r.name; drawHwcImg();
};
hwcimgview.addEventListener('click', e => { if (e.target.id == 'hwcimgrm') { hwcImg = ''; drawHwcImg() } });

// Фото решения у развёрнутого ответа: ключ «дз:задание» → имена загруженных фото
const ansPhotos = {};

hwlist.addEventListener('change', async e => {
  const inp = e.target.closest('[data-photo-in]');
  if (!inp) return;
  const key = inp.dataset.photoIn, f = inp.files[0];
  inp.value = '';
  if (!f) return;
  const [hid, ti] = key.split(':'), msg = document.getElementById(`r_${hid}_${ti}`);
  const list = ansPhotos[key] = ansPhotos[key] || [];
  if (list.length >= 3) { msg.textContent = 'Можно прикрепить не больше трёх фото.'; return }
  msg.textContent = 'Загружаю фото…';
  const r = await uploadImage(f);
  if (!r.ok) { msg.textContent = r.error; return }
  msg.textContent = '';
  list.push(r.name);
  hwlist.querySelector(`[data-photos="${key}"]`).innerHTML = photoThumbs(list, key);
});

// Одно задание внутри ДЗ. t — смотрит учитель (без полей ответа)
function hwTaskHTML(h, k, i, t) {
  const num = `${i + 1}. ${mathText(k.q)}`;
  const fav = t ? '' : (() => { const key = 'hw:' + h.id + ':' + i, on = favSet.has(key); return ` <button class="fav" data-fav="${key}" aria-pressed="${on}" aria-label="${on ? 'Убрать из избранного' : 'В избранное'}" title="Избранное">${on ? '★' : '☆'}</button>` })();
  let body;
  if (t) {
    body = k.type == 'text'
      ? '<div style="color:var(--mute);font-size:14px;margin-top:4px">Развёрнутый ответ — проверяете вы</div>'
      : `<div style="color:var(--mute);font-size:14px;margin-top:4px">Ответ: ${esc(k.a)}</div>`;
  } else if (k.type == 'text') {
    const mine = k.photos && k.photos.length ? `<div class="thumbs">${photoThumbs(k.photos)}</div>` : '';
    if (k.status == 'accepted' || k.solved) body = `<p style="margin:6px 0 0"><span class="tag" style="background:var(--ok);color:#fff">Принято учителем</span></p>${k.answer ? `<div class="meta" style="white-space:pre-wrap;margin-top:4px">${esc(k.answer)}</div>` : ''}${mine}${k.comment ? `<p style="color:var(--ink);margin:6px 0 0">💬 Учитель: ${esc(k.comment)}</p>` : ''}`;
    else if (k.status == 'pending') body = `<p style="margin:6px 0 0"><span class="tag" style="background:var(--sky)">На проверке у учителя</span></p>${k.answer ? `<div class="meta" style="white-space:pre-wrap;margin-top:4px">${esc(k.answer)}</div>` : ''}${mine}`;
    else {
      const key = h.id + ':' + i;
      if (!(key in ansPhotos)) ansPhotos[key] = (k.photos || []).slice();
      body = `${k.status == 'returned' ? `<p style="margin:6px 0 0"><span class="tag" style="background:var(--rose)">Учитель вернул на доработку</span></p><p style="color:var(--ink);margin:4px 0">💬 ${esc(k.comment || '')}</p>` : ''}<textarea class="fld" rows="4" id="a_${h.id}_${i}" placeholder="Ваш развёрнутый ответ (или прикрепите фото решения из тетради)" aria-label="Ответ на задание ${i + 1}">${esc(k.answer || '')}</textarea>
<div class="thumbs" data-photos="${key}">${photoThumbs(ansPhotos[key], key)}</div>
<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap"><label class="btn alt">📷 Фото решения<input type="file" accept="image/*" data-photo-in="${key}" hidden></label><button class="btn" data-submit="${h.id}:${i}">Отправить на проверку</button></div><p class="meta" style="margin:4px 0 0">До трёх фото. Фото видите только вы и учитель.</p><p id="r_${h.id}_${i}" style="margin:6px 0 0"></p>`;
    }
  } else {
    body = k.solved ? '<p style="margin:6px 0 0"><span class="tag" style="background:var(--ok);color:#fff">Решено</span></p>'
      : `<div class="row" style="margin-top:8px"><input type="text" class="fld" style="margin:0" id="a_${h.id}_${i}" placeholder="Ваш ответ" aria-label="Ответ на задание ${i + 1}"><button class="btn" data-chk="${h.id}:${i}">Проверить</button></div><p id="r_${h.id}_${i}" style="margin:6px 0 0"></p>`;
  }
  return `<div style="border-top:1px solid var(--line);padding:10px 0"><div style="color:var(--ink)" id="t_${h.id}_${i}">${num}${fav}</div>${taskImg(k.img)}${body}</div>`;
}

// Карточка ДЗ целиком: заголовок с предметом, кому, материал, описание, задачи, срок
function hwCardHTML(h, t) {
  const head = `<div class="row"><h3 style="margin:0">${h.subject ? subjTag(h.subject) + ' ' : ''}${esc(h.title)}</h3></div>`;
  const who = !t && h.personal ? '<p><span class="tag" style="background:var(--sky)">👤 Задание лично для вас</span></p>' : '';
  const link = h.link ? `<p><a class="btn alt" href="${esc(h.link)}" target="_blank" rel="noopener noreferrer">📎 Материал к заданию</a></p>` : '';
  return `<div class="card" style="margin-bottom:12px" data-hwcard="${h.id}">${head}${!t && h.teacher ? `<p class="meta" style="margin:4px 0 0">${esc(h.teacher)}</p>` : ''}${who}${h.text ? `<p style="white-space:pre-wrap;color:var(--ink)">${mathText(h.text)}</p>` : ''}${link}${h.tasks.map((k, i) => hwTaskHTML(h, k, i, t)).join('')}<span class="tag">${h.due ? 'Сдать до ' + fmtD(h.due) : 'Без срока'}</span>${h.extended ? ` <span class="tag" style="background:var(--sky)">${h.extended == 'gift' ? 'срок продлён за баллы' : 'срок продлил учитель'}</span>` : ''}<div data-editbox></div></div>`;
}

let hwCache = [];
async function renderHW() {
  if (!cur) return;
  const t = cur.r == 'teacher';
  if (t && !curCls) { hwlist.innerHTML = emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь появятся данные ваших классов.', 'Добавить класс', 'students'); hwprog.innerHTML = ''; return }
  if (t && !myClasses.length) { const c = await api('/api/classes'); myClasses = c.ok ? c.classes : [] }  // для «Копировать»
  const r = await api('/api/homework' + (t ? '?cls=' + encodeURIComponent(curCls) : ''));
  if (!r.ok) { hwlist.innerHTML = `<div class="card"><p>${esc(r.error)}</p></div>`; return }
  const l = hwCache = r.homework;
  if (!t) return renderStudentHW(l);
  // Учитель: здесь только выдать ДЗ и продлить срок. Выданные задания и их проверка — в разделе «Проверка».
  hwlist.innerHTML = '';
  await renderExtendCard(l);
  fillWhoSelect();
}

// ---------- Ученик: предмет → задание → задачи ----------
let hwSubj = null, hwOpenId = null, hwKeep = false;   // что открыто; hwKeep — не сбрасывать при переходе
const NO_SUBJ = 'Без предмета';
const hwDone = h => h.tasks.length > 0 && h.tasks.every(x => x.solved);
const hwOverdue = h => h.due && h.due < new Date().toLocaleDateString('sv-SE') && !hwDone(h);
function hwStatusTag(h) {
  const n = h.tasks.length, d = h.tasks.filter(x => x.solved).length, wait = h.tasks.filter(x => x.status == 'pending').length;
  if (!n) return '<span class="tag">прочитать</span>';
  if (d == n) return '<span class="tag" style="background:var(--ok);color:#fff">сделано ✓</span>';
  if (hwOverdue(h)) return '<span class="tag" style="background:var(--bad);color:#fff">срок прошёл</span>';
  if (wait) return `<span class="tag" style="background:var(--sky)">на проверке: ${wait}</span>`;
  return `<span class="tag">${d} из ${n}</span>`;
}
function renderStudentHW(list) {
  hwprog.innerHTML = '';
  if (!list.length) { hwlist.innerHTML = emptyState('📭', 'Домашних заданий пока нет', 'Когда учитель выдаст задание, оно появится здесь. А пока можно потренироваться.', 'Перейти в «Практику»', 'practice'); return }
  const subjOf = h => h.subject || NO_SUBJ;
  // шаг 3: само задание
  const open = hwOpenId && list.find(h => h.id == hwOpenId);
  if (open) {
    hwSubj = subjOf(open);
    hwlist.innerHTML = `<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap;margin-bottom:12px"><button class="btn alt" data-hwback="list">← ${esc(hwSubj)}</button><button class="btn alt" data-hwback="subjects">Все предметы</button></div>${hwCardHTML(open, false)}`;
    return;
  }
  hwOpenId = null;
  const groups = {};
  list.forEach(h => (groups[subjOf(h)] = groups[subjOf(h)] || []).push(h));
  const names = Object.keys(groups).sort((a, b) => (a == NO_SUBJ) - (b == NO_SUBJ) || a.localeCompare(b, 'ru'));
  // шаг 2: задания выбранного предмета
  if (hwSubj && groups[hwSubj]) {
    const items = groups[hwSubj].slice().sort((a, b) => hwDone(a) - hwDone(b) || (a.due || '9999').localeCompare(b.due || '9999'));
    const teachers = [...new Set(items.map(h => h.teacher).filter(Boolean))];
    hwlist.innerHTML = `<div class="row" style="justify-content:flex-start;gap:8px;margin-bottom:6px"><button class="btn alt" data-hwback="subjects">← Все предметы</button></div>
<h2 style="margin:10px 0 2px">${esc(hwSubj)}</h2>${teachers.length ? `<p class="meta" style="margin:0 0 10px">${teachers.map(esc).join(', ')}</p>` : ''}
<div class="card">${items.map(h => `<div class="list-row go" data-hwopen="${h.id}" role="button" tabindex="0"><span class="ni" aria-hidden="true">${hwDone(h) ? '✅' : hwOverdue(h) ? '⏰' : '📚'}</span><div class="grow"><b>${esc(h.title)}</b>${h.personal ? ' <span class="tag" style="background:var(--sky)">лично вам</span>' : ''}<div class="meta">${h.due ? 'Сдать до ' + fmtD(h.due) : 'Без срока'}${h.extended ? ' · срок продлён' : ''}${h.tasks.length ? ` · заданий: ${h.tasks.length}` : ''}</div>${h.tasks.length ? `<div class="bar" style="margin:6px 0 0"><i style="width:${Math.round(h.tasks.filter(x => x.solved).length / h.tasks.length * 100)}%"></i></div>` : ''}</div>${hwStatusTag(h)}</div>`).join('')}</div>`;
    return;
  }
  // шаг 1: предметы
  hwSubj = null;
  hwlist.innerHTML = `<p class="meta" style="margin-top:0">Выберите предмет.</p><div class="tiles hw-subjects">${names.map(n => {
    const g = groups[n], left = g.filter(h => !hwDone(h) && h.tasks.length), late = g.filter(hwOverdue).length;
    const next = g.filter(h => !hwDone(h) && h.due).map(h => h.due).sort()[0];
    const teachers = [...new Set(g.map(h => h.teacher).filter(Boolean))];
    return `<div class="card tile go" data-hwsubj="${esc(n)}" role="button" tabindex="0"><h3>📘 ${esc(n)}</h3>${teachers.length ? `<p class="meta" style="margin:0 0 6px">${teachers.map(esc).join(', ')}</p>` : ''}<p>${left.length ? `Не сделано: <b style="color:var(--ink)">${left.length}</b>` : 'Всё сделано ✓'}${next ? `<br>Ближайший срок: ${fmtD(next)}` : ''}</p>${late ? `<span class="tag" style="background:var(--bad);color:#fff">срок прошёл: ${late}</span>` : ''}</div>`;
  }).join('')}</div>`;
}
hwlist.addEventListener('click', e => {
  if (!cur || cur.r != 'student') return;
  const sj = e.target.closest('[data-hwsubj]');
  if (sj) { hwSubj = sj.dataset.hwsubj; hwOpenId = null; renderStudentHW(hwCache); scrollTo(0, 0); return }
  const op = e.target.closest('[data-hwopen]');
  if (op) { hwOpenId = +op.dataset.hwopen; renderStudentHW(hwCache); scrollTo(0, 0); return }
  const bk = e.target.closest('[data-hwback]');
  if (bk) { hwOpenId = null; if (bk.dataset.hwback == 'subjects') hwSubj = null; renderStudentHW(hwCache); scrollTo(0, 0) }
});
hwlist.addEventListener('keydown', e => {
  const t = e.target.closest('[data-hwsubj],[data-hwopen]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
});
// С главной («Ближайшие дедлайны») — сразу в нужное задание
document.addEventListener('click', e => {
  const d = e.target.closest('[data-deadline]');
  if (!d || !cur || cur.r != 'student') return;
  hwOpenId = +d.dataset.deadline; hwKeep = true;
}, true);

// «Кому»: всему классу или одному ученику
async function fillWhoSelect() {
  const st = await api('/api/students');
  const studs = (st.ok ? st.students : []).filter(x => x.cls == hwsel.value);
  const keep = hwwho.value;
  hwwho.innerHTML = '<option value="">Всему классу</option>' + studs.map(x => `<option value="${x.id}">${esc(x.surname + ' ' + x.name)}</option>`).join('');
  if ([...hwwho.options].some(o => o.value == keep)) hwwho.value = keep;
}

// Продлить срок: всему классу (меняется общий срок) или одному ученику (личный срок, например по справке)
async function renderExtendCard(hl) {
  const today = new Date().toLocaleDateString('sv-SE');
  const active = hl.filter(h => h.due).sort((a, b) => b.due.localeCompare(a.due));
  const [st, ex] = await Promise.all([api('/api/students'), api('/api/extensions?cls=' + encodeURIComponent(curCls))]);
  const studs = (st.ok ? st.students : []).filter(x => x.cls == curCls);
  const exts = ex.ok ? ex.extensions : [];
  const nameOf = id => { const x = studs.find(s => s.id == id); return x ? x.surname + ' ' + x.name : '?' };
  const hwOf = id => { const h = hl.find(h => h.id == id); return h ? h.title : '?' };
  hwprog.innerHTML = `<div class="card" style="margin-top:14px"><h3>⏰ Продлить срок</h3>${active.length ? `<p>Всему классу — меняется общий срок. Одному ученику — личный срок (например, по справке о болезни), баллы ему считаются по новому сроку.</p>
<div class="row" style="flex-wrap:wrap;justify-content:flex-start;gap:8px;margin-top:8px">
<label>Задание <select class="fld" id="exhw" style="width:auto;margin:0">${active.map(h => `<option value="${h.id}" data-due="${h.due}">${h.subject ? esc(h.subject) + ' · ' : ''}${esc(h.title)} (до ${fmtD(h.due)})${h.due < today ? ' — срок прошёл' : ''}</option>`).join('')}</select></label>
<label>Кому <select class="fld" id="exstud" style="width:auto;margin:0"><option value="">Всему классу</option>${studs.map(x => `<option value="${x.id}">${esc(x.surname + ' ' + x.name)}</option>`).join('')}</select></label>
<label>Новый срок <input type="date" class="fld" id="exdue" style="width:auto;margin:0"></label><button class="btn" id="exbtn">Продлить</button></div><p id="exmsg" style="min-height:1.2em"></p>`
    : '<p>Пока нет заданий со сроком сдачи в этом классе.</p>'}
${exts.length ? `<p style="margin-top:8px"><b>Личные сроки:</b><br>${exts.map(x => `${esc(nameOf(x.user_id))} — «${esc(hwOf(x.hw_id))}» до ${fmtD(x.due)} (${x.source == 'gift' ? 'куплено за баллы' : 'продлил учитель'})`).join('<br>')}</p>` : ''}
<p class="meta" style="margin-top:8px">Выданные задания, их изменение и проверка — в разделе <a href="#" data-go="checking" style="color:var(--sage-d)">«Проверка»</a>.</p></div>`;
}
hwprog.addEventListener('click', async e => {
  if (!e.target.closest('#exbtn')) return;
  if (!exdue.value) { exmsg.style.color = 'var(--bad)'; exmsg.textContent = 'Выберите новую дату.'; return }
  const r = exstud.value
    ? await api('/api/homework/' + exhw.value + '/extend', 'POST', { student_id: +exstud.value, due: exdue.value })
    : await api('/api/homework/' + exhw.value + '/edit', 'POST', { due: exdue.value });
  if (!r.ok) { exmsg.style.color = 'var(--bad)'; exmsg.textContent = r.error; return }
  await renderHW();
  const m = document.getElementById('exmsg');
  if (m) { m.style.color = 'var(--ok)'; m.textContent = 'Срок продлён ✓' }
});

hwadd.onclick = async () => {
  const items = bankItems();
  const tasks = [...hwbank.querySelectorAll('input:checked')].map(i => { const k = items[+i.dataset.b]; return { q: k.q, a: k.a, s: k.s, type: k.type, img: k.img || '' } });
  hwadd.disabled = true;
  const subjSel = document.getElementById('hwsubj');
  const r = await api('/api/homework', 'POST', { subject: subjSel ? subjSel.value : '', cls: hwsel.value, title: hwt.value.trim(), text: hwx.value.trim(), due: hwd.value, student_id: hwwho.value ? +hwwho.value : null, tasks });
  hwadd.disabled = false;
  if (!r.ok) { hwerr.textContent = r.error; return }
  hwerr.textContent = '';
  hwt.value = hwx.value = hwd.value = ''; hwwho.value = '';
  hwbank.querySelectorAll('input').forEach(i => i.checked = false);
  curCls = hwsel.value;
  renderHW();
};

hwlist.addEventListener('click', async e => {
  // Учитель: «Изменить» — название, описание, срок, ссылка
  const ed = e.target.closest('[data-edit]');
  if (ed) {
    const h = hwCache.find(x => x.id == ed.dataset.edit), box = ed.closest('[data-hwcard]').querySelector('[data-editbox]');
    if (box.innerHTML) { box.innerHTML = ''; return }
    box.innerHTML = `<div class="card" style="margin-top:12px;background:var(--bg)"><b>Изменить задание</b><input class="fld" data-e="title" value="${esc(h.title)}" aria-label="Название"><textarea class="fld" data-e="text" rows="3" aria-label="Описание">${esc(h.text || '')}</textarea><label>Срок сдачи <input class="fld" type="date" data-e="due" value="${h.due || ''}" style="max-width:200px"></label><p data-e="err" style="color:var(--bad);min-height:1.2em;margin:4px 0"></p><div style="display:flex;gap:6px"><button class="btn" data-esave="${h.id}">Сохранить</button><button class="btn alt" data-ecancel>Отмена</button></div><p class="meta" style="margin-top:8px">Сами задания не меняются, чтобы не испортить уже проверенные ответы.</p></div>`;
    return;
  }
  if (e.target.closest('[data-ecancel]')) { e.target.closest('[data-editbox]').innerHTML = ''; return }
  const es = e.target.closest('[data-esave]');
  if (es) {
    const box = es.closest('[data-editbox]'), v = k => box.querySelector(`[data-e="${k}"]`).value;
    const r = await api(`/api/homework/${es.dataset.esave}/edit`, 'POST', { title: v('title'), text: v('text'), due: v('due') });
    if (!r.ok) { box.querySelector('[data-e="err"]').textContent = r.error; return }
    return renderHW();
  }
  // Ученик: развёрнутый ответ — на проверку учителю
  const sb = e.target.closest('[data-submit]');
  if (sb && cur && cur.r == 'student') {
    const [id, i] = sb.dataset.submit.split(':');
    const answer = document.getElementById(`a_${id}_${i}`).value;
    sb.disabled = true;
    const r = await api('/api/homework/submit', 'POST', { hw_id: +id, idx: +i, answer, photos: ansPhotos[id + ':' + i] || [] });
    sb.disabled = false;
    if (!r.ok) { document.getElementById(`r_${id}_${i}`).textContent = r.error; return }
    delete ansPhotos[id + ':' + i];
    return renderHW();
  }
  const prm = e.target.closest('[data-photo-rm]');
  if (prm) {
    const [hid, ti, k] = prm.dataset.photoRm.split(':'), key = hid + ':' + ti;
    ansPhotos[key].splice(+k, 1);
    hwlist.querySelector(`[data-photos="${key}"]`).innerHTML = photoThumbs(ansPhotos[key], key);
    return;
  }
  const d = e.target.closest('[data-del]');
  if (d) {
    if (!confirm('Удалить задание? Отметки учеников о решении тоже удалятся.')) return;
    await api('/api/homework/' + d.dataset.del, 'DELETE', {});
    renderHW();
    return;
  }
  const b = e.target.closest('[data-chk]');
  if (!b || !cur || cur.r != 'student') return;
  const [id, i] = b.dataset.chk.split(':');
  const input = document.getElementById('a_' + id + '_' + i), out = document.getElementById('r_' + id + '_' + i);
  if (!input.value.trim()) { out.textContent = 'Введите ответ.'; return }
  b.disabled = true;
  const r = await api('/api/homework/check', 'POST', { hw_id: +id, idx: +i, answer: input.value });
  b.disabled = false;
  if (!r.ok) { out.textContent = r.error; return }
  if (!r.correct) { out.textContent = r.hint ? 'Пока не то. Подсказка: ' + r.hint + '.' : 'Пока не то. Проверьте вычисления.'; studentView(); return }
  out.textContent = 'Верно.' + (r.solution ? ' ' + r.solution : '') +
    (r.already ? '' : (r.awarded ? ' +' + r.awarded + ' баллов' : ' Срок сдачи прошёл больше 24 часов назад, баллы не начислены.'));
  input.disabled = true; b.hidden = true;
  studentView(); // обновляем баллы, место в рейтинге и подарочки
});

// Кнопка «Оплатить курс»: в макете оплата не подключена, просто показываем сообщение под карточкой
document.addEventListener('click', e => {
  const b = e.target.closest('[data-pay]');
  if (!b) return;
  b.parentElement.querySelector('.paymsg').textContent = 'Здесь откроется страница оплаты картой. В макете оплата не подключена.';
});

// ---------- Меню слева ----------
// Кнопка ☰ в левом верхнем углу открывает меню на половину экрана; при переходе на вкладку
// меню само сворачивается. Закрыть: ✕, Esc или нажатие по странице.
nav.setAttribute('aria-label', 'Разделы платформы');
const menuBtn = document.createElement('button');
menuBtn.id = 'menubtn';
menuBtn.type = 'button';
menuBtn.setAttribute('aria-label', 'Открыть меню');
menuBtn.setAttribute('aria-controls', 'nav');
menuBtn.setAttribute('aria-expanded', 'false');
menuBtn.innerHTML = '<span></span>';
const navShade = document.createElement('div');
navShade.id = 'navshade';
document.body.append(menuBtn, navShade);

const isPhone = () => window.matchMedia('(max-width: 640px)').matches;
function setNav(open) {
  if (!isPhone()) open = false; // на компьютере панель всегда открыта слева, выдвигать нечего
  const was = document.body.classList.contains('nav-open');
  document.body.classList.toggle('nav-open', open);
  menuBtn.setAttribute('aria-expanded', String(open));
  if (open && !was) {
    const first = nav.querySelector('button.on') || nav.querySelector('[data-go]');
    if (first) setTimeout(() => first.focus(), 50); // клавиатурой можно сразу выбирать раздел
  } else if (!open && was && nav.contains(document.activeElement)) {
    menuBtn.focus();
  }
}
menuBtn.addEventListener('click', () => setNav(true));
navShade.addEventListener('click', () => setNav(false));
nav.addEventListener('click', e => { if (e.target.closest('[data-act=navclose]')) setNav(false) });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('nav-open')) setNav(false) });

// ---------- Иконки разделов ----------
const ICONS = { checking: '✅', gradebook: '📒', home: '🏠', lesson: '📖', rating: '🏆', review: '🔁', theory: '📘', practice: '🎯', courses: '🎓',
  homework: '📚', chat: '💬', motivation: '🔥', gifts: '🎁', favs: '⭐', settings: '⚙️', profile: '👤', students: '👥' };

// ---------- Нижняя панель на телефоне: 5 главных разделов ----------
const tabbar = document.createElement('div'); // не <nav>: иначе на неё подействуют стили бокового меню
tabbar.id = 'tabbar';
tabbar.setAttribute('role', 'navigation');
tabbar.setAttribute('aria-label', 'Главные разделы');
document.body.appendChild(tabbar);
function buildTabbar(role) {
  const tabs = role == 'parent' ? [['home', 'Ребёнок'], ['settings', 'Настройки'], ['profile', 'Профиль']]
    : role == 'teacher'
    ? [['home', 'Главная'], ['homework', 'ДЗ'], ['checking', 'Проверка'], ['chat', 'Чат'], ['profile', 'Профиль']]
    : [['home', 'Главная'], ['homework', 'ДЗ'], ['practice', 'Практика'], ['chat', 'Чат'], ['profile', 'Профиль']];
  tabbar.innerHTML = tabs.map(([id, label]) => `<button data-go="${id}"><span class="ni" aria-hidden="true">${ICONS[id]}</span>${label}${id == 'chat' ? '<span class="badge" hidden></span>' : ''}</button>`).join('');
}
function syncTabs(id) {
  tabbar.querySelectorAll('[data-go]').forEach(b => { b.classList.toggle('on', b.dataset.go == id); b.setAttribute('aria-current', b.dataset.go == id ? 'page' : 'false') });
}

// ---------- Пустое состояние: иконка, пояснение и кнопка-действие ----------
function emptyState(icon, title, text, button, goId) {
  return `<div class="card empty"><div class="ei" aria-hidden="true">${icon}</div><h3>${title}</h3>${text ? `<p>${text}</p>` : ''}${button ? `<button class="btn" data-go="${goId}">${button}</button>` : ''}</div>`;
}

// ---------- Главная ученика: сводка ----------
const daysWord = n => n + ' ' + plural(n, 'день', 'дня', 'дней');
function dueText(d) {
  if (!d.due) return 'без срока';
  if (d.days_left < 0) return `срок прошёл ${fmtD(d.due)}`;
  if (d.days_left == 0) return '<span class="soon">сегодня до 23:59</span>';
  if (d.days_left == 1) return '<span class="soon">завтра</span>';
  return `до ${fmtD(d.due)} · осталось ${daysWord(d.days_left)}`;
}
async function renderStudentDash(u) {
  const r = await api('/api/dashboard');
  if (!r.ok) return;
  const m = r.motivation;
  const parts = [];
  if (r.left_tasks) parts.push(`осталось решить ${r.left_tasks} ${plural(r.left_tasks, 'задание', 'задания', 'заданий')}`);
  const next = r.deadlines.find(d => d.due && d.days_left >= 0);
  if (next) parts.push(`ближайший срок — ${next.days_left == 0 ? 'сегодня' : next.days_left == 1 ? 'завтра' : fmtD(next.due)}`);
  if (m.streak) parts.push(`серия ${daysWord(m.streak)} 🔥`);
  hello.textContent = 'Добрый день, ' + u.name + (u.emoji ? ' ' + u.emoji : '');
  hsub.textContent = parts.length ? parts.join(' · ').replace(/^./, c => c.toUpperCase()) + '.' : 'Все задания решены — можно потренироваться в «Практике».';

  const deadlines = r.deadlines.length
    ? r.deadlines.map(d => `<div class="list-row go" data-go="homework" data-deadline="${d.id}" role="button" tabindex="0"><span class="ni" aria-hidden="true">📚</span><div class="grow">${subjTag(d.subject)} <b>${esc(d.title)}</b>${d.extended ? ' <span class="tag" style="background:var(--sky)">продлено</span>' : ''}<div class="meta">${dueText(d)}${d.total ? ` · решено ${d.solved} из ${d.total}` : ''}</div>${d.total ? `<div class="bar" style="margin:6px 0 0"><i style="width:${Math.round(d.solved / d.total * 100)}%"></i></div>` : ''}</div></div>`).join('')
      + (r.deadlines_total > r.deadlines.length ? `<p style="margin-top:8px">И ещё ${r.deadlines_total - r.deadlines.length} — в разделе «Домашнее задание».</p>` : '')
    : `<div class="empty" style="padding:12px"><div class="ei" aria-hidden="true">🎉</div><h3>Все задания решены</h3><p>Новые задания появятся, когда учитель их выдаст.</p><button class="btn alt" data-go="practice">Потренироваться в «Практике»</button></div>`;
  const events = r.events.length
    ? r.events.map(e => e.kind == 'points'
      ? `<div class="list-row"><span class="ni" aria-hidden="true">${e.delta > 0 ? '⭐' : '🎁'}</span><div class="grow">${esc(e.text)}<div class="meta">${fmtTime(e.at)}</div></div><b style="color:${e.delta > 0 ? 'var(--ok)' : 'var(--bad)'}">${e.delta > 0 ? '+' : '−'}${Math.abs(e.delta)}</b></div>`
      : `<div class="list-row go" data-teacher-open="${e.teacher_id}" data-name="${esc(e.from)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">💬</span><div class="grow"><b>${esc(e.from)}</b>${e.unread ? ' <span class="tag" style="background:var(--sage-d);color:var(--card)">новое</span>' : ''}<div style="white-space:pre-wrap">${esc(e.text)}</div><div class="meta">${fmtTime(e.at)}</div></div></div>`).join('')
    : '<p>Здесь появятся начисления баллов и ответы учителей.</p>';
  const pct = Math.min(100, Math.round(m.week_done / m.week_goal * 100));
  hgrid.className = '';
  hgrid.innerHTML = `<div class="dash-stack">
<div class="card"><h3>📅 Ближайшие дедлайны</h3>${deadlines}</div>
<div class="tiles">
<div class="card tile go" data-go="gifts"><h3>⭐ Баллы</h3><div class="big">${r.pts}</div><p>Потратить в «Подарочках»</p></div>
<div class="card tile go" data-go="rating"><h3>🏆 Рейтинг</h3><div class="big">${r.place || '—'}</div><p>место из ${r.class_size} в ${esc(r.cls)}</p></div>
<div class="card tile go" data-go="motivation"><h3>🔥 Неделя</h3><div class="big">${Math.min(m.week_done, m.week_goal)}/${m.week_goal}</div><div class="bar" style="margin:6px 0"><i style="width:${pct}%"></i></div><p>${m.streak ? 'серия ' + daysWord(m.streak) : 'начни серию сегодня'}</p></div>
<div class="card tile go" data-go="review"><h3>🔁 Ошибки</h3><div class="big">${r.review}</div><p>${r.review ? 'на повтор' : 'исправлять нечего'}</p></div>
${r.unread ? `<div class="card tile go" data-go="chat"><h3>💬 Чат</h3><div class="big">${r.unread}</div><p>${plural(r.unread, 'новый ответ', 'новых ответа', 'новых ответов')} учителя</p></div>` : ''}
${r.lesson ? `<div class="card tile go" data-open-lesson="${r.lesson.id}" role="button" tabindex="0"><h3>📖 Урок дня</h3><p>${esc(r.lesson.title)}</p>${r.lesson.status && r.lesson.status.done ? `<span class="tag" style="background:var(--ok);color:#fff">пройден ${r.lesson.status.score}/${r.lesson.status.total}</span>` : ''}</div>` : `<div class="card tile go" data-go="lesson"><h3>📖 Уроки</h3><p>Новых уроков пока нет</p></div>`}
</div>
<div class="card"><h3>🕑 Последние события</h3>${events}</div></div>`; // события — внизу страницы
}

// ---------- Главная учителя: классы и быстрые переходы ----------
async function renderTeacherDash() {
  const r = await api('/api/dashboard');
  if (!r.ok) return;
  hsub.textContent = r.classes.length
    ? `${r.classes.length} ${plural(r.classes.length, 'класс', 'класса', 'классов')} · ${r.unread ? `новых сообщений: ${r.unread}` : 'новых сообщений нет'}. Нажмите на класс, чтобы перейти к его уроку.`
    : 'Добавьте классы, которые вы ведёте, — тогда здесь появятся их плитки.';
  hgrid.className = '';
  const classes = r.classes.length
    ? `<div class="grid">${r.classes.map(c => `<div class="card go" tabindex="0" role="button" data-cls="${esc(c.cls)}"><h3>🏫 ${esc(c.cls)}</h3><p>${c.students} ${plural(c.students, 'ученик', 'ученика', 'учеников')} · перейти к уроку</p></div>`).join('')}</div>`
    : emptyState('👥', 'Пока нет классов', 'Добавьте классы в разделе «Ученики»: ученики распределятся к вам сами, когда зарегистрируются со своим классом.', 'Добавить класс', 'students');
  hgrid.innerHTML = `<h2 style="margin:18px 0 10px">Классы</h2>${classes}
<h2 style="margin:24px 0 10px">Работа</h2><div class="grid">
<div class="card go" data-go="homework"><h3>📚 Домашнее задание</h3><p>Выдать задание классу или ученику, продлить срок</p></div>
<div class="card go" data-go="checking"><h3>✅ Проверка</h3><p>${r.pending ? 'Ответов ждут проверки: ' + r.pending : 'Как ученики выполнили ДЗ'}</p>${r.pending ? `<span class="tag" style="background:var(--sage-d);color:var(--card)">📝 ${r.pending}</span>` : ''}</div>
<div class="card go" data-go="chat"><h3>💬 Чат с учениками</h3><p>${r.unread ? 'Непрочитанных сообщений: ' + r.unread : 'Новых сообщений нет'}</p>${r.unread ? unreadTag(r.unread) : ''}</div>
<div class="card go" data-go="review"><h3>🔁 Ошибки класса</h3><p>Что разобрать на уроке</p></div>
<div class="card go" data-go="lesson"><h3>📖 Уроки</h3><p>Создать урок и посмотреть, кто прошёл</p></div>
<div class="card go" data-go="gradebook"><h3>📒 Журнал</h3><p>Успеваемость класса за период, выгрузка в Excel</p></div>
</div>`;
}
// Строки-ссылки открываются и с клавиатуры (Enter / пробел)
document.addEventListener('keydown', e => {
  const t = e.target.closest && e.target.closest('.list-row.go[data-go], .list-row.go[data-teacher-open]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
});
// Ответ учителя на главной ученика → сразу открыть переписку с этим учителем
hgrid.addEventListener('click', e => {
  const t = e.target.closest('[data-teacher-open]');
  if (t) { chatTeacher = { id: +t.dataset.teacherOpen, name: t.dataset.name }; chatKeep = true; go('chat') }
});

// ---------- Запуск: если пользователь уже вошёл, сразу открываем платформу ----------
drawForm();
showT();
api('/api/me').then(r => { if (r.ok && r.user) enter(r.user) });
