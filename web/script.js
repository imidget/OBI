const pages=[["home","Главная"],["lesson","Урок"],["rating","Рейтинг"],["review","Работа над ошибками"],["theory","Теория"],["practice","Практика"],["courses","Дополнительные курсы"],["homework","Домашнее задание"],["chat","Чат с преподавателем"],["motivation","Мотивация"],["gifts","Подарочки"],["favs","Избранное"],["sep"],["settings","Настройки"],["profile","Профиль"]];
const nav=document.getElementById('nav');
function buildNav(role){const p=pages.filter(x=>!(role=='teacher'&&(x[0]=='motivation'||x[0]=='favs'))).map(x=>x[0]=='chat'&&role=='teacher'?['chat','Чат с учениками']:x);if(role=='teacher')p.splice(1,0,["students","Ученики"]);
nav.innerHTML='<div class="navtop"><div class="logo">Вектор успеха</div><button class="navclose" data-act="navclose" aria-label="Свернуть меню" title="Свернуть меню">✕</button></div>'+p.map(x=>x[0]=="sep"?'<div class="sep"></div>':`<button data-go="${x[0]}">${x[1]}</button>`).join('')+'<div class="sep"></div><button data-act="out">Выйти</button>'}
function go(id){setNav(false);document.querySelectorAll('section').forEach(s=>s.classList.toggle('on',s.id==id));nav.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.go==id));scrollTo(0,0);if(cur&&cur.r=='teacher'){if(id=='rating'){rsel.value=curCls;renderRating()}if(id=='homework'){hwsel.value=curCls}}if(id=='homework')renderHW();if(id=='students')renderStudents();if(id=='chat')openChat();if(id=='home'&&cur&&cur.r=='teacher')renderTeacherHome().then(updateUnread);if(id=='gifts')renderGifts();if(id=='review')renderReview();if(id=='motivation')renderMotivation();if(id=='favs')renderFavs();if(id=='profile'&&cur&&cur.r=='student')renderProfileExtras()}
document.addEventListener('click',e=>{const t=e.target.closest('[data-go]');if(t)go(t.dataset.go)});
const Q=[["Сколько будет 50% от 80?",["20","40","60"],1],["Как записать 0,3 в процентах?",["3%","30%","0,3%"],1],["Чему равна 1/4 от 100?",["25","40","75"],0]];
let qi=0,sc=0;
function showQ(){const q=Q[qi];qn.textContent=(qi+1)+' / '+Q.length;qt.textContent=q[0];qr.textContent='';qnext.hidden=true;
qo.innerHTML=q[1].map((o,i)=>`<button class="opt" data-i="${i}">${o}</button>`).join('')}
qo.addEventListener('click',e=>{const b=e.target.closest('.opt');if(!b||qnext.hidden==false)return;const i=+b.dataset.i,c=Q[qi][2];
b.classList.add(i==c?'ok':'bad');qo.children[c].classList.add('ok');if(i==c)sc++;qr.textContent=i==c?'Верно':'Не совсем. Верный ответ выделен.';qnext.hidden=false;qnext.textContent=qi==Q.length-1?'Завершить':'Дальше'});
qnext.onclick=()=>{if(qi<Q.length-1){qi++;showQ()}else{qo.innerHTML='';qt.textContent='Результат: '+sc+' из '+Q.length;qr.textContent='';qnext.textContent='Пройти заново';qnext.onclick=()=>{qi=0;sc=0;showQ();qnext.onclick=arguments.callee}}};
showQ();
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
dk.onchange=()=>document.documentElement.dataset.theme=dk.checked?'dark':'light';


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

function esc(t) { const p = document.createElement('p'); p.textContent = t ?? ''; return p.innerHTML }
const fmtD = d => d ? d.split('-').reverse().join('.') : '';
// Склонение: plural(5, 'день', 'дня', 'дней') → «дней»
const plural = (n, a, b, c) => n % 10 == 1 && n % 100 != 11 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? b : c;

// ---------- Форма входа и регистрации ----------
let role = 'student', mode = 'login';
// Поля формы: [id, подпись, тип, необязательное?]
function fields() {
  if (role === 'student') return [['surname', 'Фамилия', 'text'], ['name', 'Имя', 'text'], ['cls', 'Класс (например, 9Б)', 'text'], ['pw', 'Пароль', 'password']];
  const f = [['surname', 'Фамилия', 'text'], ['name', 'Имя', 'text'], ['patronymic', 'Отчество (если есть)', 'text', true], ['pw', 'Пароль', 'password']];
  if (mode === 'reg') f.push(['code', 'Код приглашения для учителя', 'text']);
  return f;
}
// Подсказки браузеру для автозаполнения
const AUTO = { surname: 'family-name', name: 'given-name', patronymic: 'additional-name', cls: 'off', code: 'off' };
function drawForm() {
  afields.innerHTML = fields().map(f => `<label>${f[1]}<input id="f_${f[0]}" type="${f[2]}" autocomplete="${f[2] == 'password' ? (mode == 'reg' ? 'new-password' : 'current-password') : AUTO[f[0]]}"></label>`).join('');
  aerr.textContent = '';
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
let cur = null, curCls = '';   // cur = {r: роль, user: данные с сервера}

async function enter(user) {
  if (user.must_change) return showMustChange(user); // вошёл по временному паролю
  cur = { r: user.role, user };
  document.body.classList.remove('auth');
  loadBank(); // условия заданий (учителю — с ответами)
  buildNav(user.role);
  if (user.role == 'teacher') {
    // Учителя приветствуем по имени и отчеству: «Добрый день, Мария Петровна»
    hello.textContent = 'Добрый день, ' + [user.name, user.patronymic].filter(Boolean).join(' ');
    rsw.hidden = false; hwform.hidden = false;
    pcard.innerHTML = `<h3 style="margin:0">${esc([user.surname, user.name, user.patronymic].filter(Boolean).join(' '))}</h3><span style="color:var(--mute)">Учитель</span>`;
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
    ? '<p>Добавьте классы, которые вы ведёте: тогда здесь появятся их ученики.</p>'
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
  if (b) { chatStudent = { id: +b.dataset.write, who: b.dataset.who }; go('chat') }
});

// ---------- Чат с преподавателем ----------
// Ученик пишет учителям; учитель видит список переписок и отвечает.
// Новые сообщения подгружаются каждые 8 секунд, пока открыт раздел чата.
let chatStudent = null;   // у учителя: с кем открыта переписка {id, who}
let chatLastId = 0;       // последнее показанное сообщение — дальше спрашиваем только новые

const chatCard = msgs.closest('.card');
const tlist = document.createElement('div');     // список переписок (только у учителя)
tlist.className = 'card'; tlist.style.marginBottom = '14px'; tlist.hidden = true;
chatCard.before(tlist);
const chatWho = document.createElement('h3');   // с кем переписка
chatWho.style.margin = '0'; chatCard.prepend(chatWho);

const fmtTime = iso => { const d = new Date(iso); return d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' }) + ', ' + d.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }) };

function addChatMessages(list) {
  for (const m of list) {
    const div = document.createElement('div');
    div.className = 'msg' + (m.mine ? ' me' : '');
    const head = document.createElement('div');
    head.style.cssText = 'font-size:12px;opacity:.7;margin-bottom:2px';
    head.textContent = (m.mine ? 'Вы' : (m.from || 'Ученик')) + ' · ' + fmtTime(m.created);
    const body = document.createElement('div');
    body.style.whiteSpace = 'pre-wrap';
    body.textContent = m.text; // textContent: HTML из сообщения не выполнится
    div.append(head, body);
    msgs.appendChild(div);
    chatLastId = Math.max(chatLastId, m.id);
  }
  if (list.length) msgs.scrollTop = msgs.scrollHeight;
}

async function openChat() {
  if (!cur) return;
  const teacher = cur.r == 'teacher';
  document.querySelector('#chat h1').textContent = teacher ? 'Чат с учениками' : 'Чат с преподавателем';
  tlist.hidden = !teacher;
  if (teacher) await renderThreads();
  msgs.innerHTML = ''; chatLastId = 0;
  const canWrite = !teacher || chatStudent;
  cin.disabled = csend.disabled = !canWrite;
  if (teacher && !chatStudent) {
    chatWho.textContent = 'Выберите переписку';
    msgs.innerHTML = `<div class="msg">${myClasses.length ? 'Выберите ученика в списке выше или нажмите «Написать» в разделе «Ученики».' : 'Добавьте свои классы в разделе «Ученики» — здесь появятся сообщения их учеников.'}</div>`;
    return;
  }
  if (teacher) chatWho.textContent = chatStudent.who;
  else {
    const tr = await api('/api/my-teachers');
    const names = tr.ok ? tr.teachers : [];
    chatWho.textContent = names.length ? 'Ваши учителя: ' + names.join(', ') : 'Учитель для вашего класса пока не добавлен';
  }
  await pollChat();
  if (!msgs.children.length) msgs.innerHTML = `<div class="msg" data-empty>${teacher ? 'Переписки пока нет. Напишите ученику первым.' : 'Здравствуйте! Напишите, где возникли сложности, — вам ответит учитель вашего класса.'}</div>`;
  updateUnread();
}

async function pollChat() {
  if (!cur || (cur.r == 'teacher' && !chatStudent)) return;
  const q = '?after=' + chatLastId + (cur.r == 'teacher' ? '&student=' + chatStudent.id : '');
  const r = await api('/api/messages' + q);
  if (!r.ok) return;
  if (r.messages.length) msgs.querySelectorAll('[data-empty]').forEach(x => x.remove());
  addChatMessages(r.messages);
}

async function renderThreads() {
  const r = await api('/api/threads');
  const list = r.ok ? r.threads : [];
  tlist.innerHTML = '<h3 style="margin-top:0">Переписки с учениками</h3>' + (list.length
    ? list.map(t => `<div class="rank" data-thread="${t.student_id}" data-who="${esc(t.student + ', ' + t.cls)}" style="cursor:pointer${chatStudent && chatStudent.id == t.student_id ? ';background:var(--bg);border-radius:10px;padding-left:8px' : ''}"><span style="flex:1"><b style="all:unset;font-weight:600">${esc(t.student)}, ${esc(t.cls)}</b><br><span style="color:var(--mute);font-size:14px">${t.last_from_student ? '' : 'Вы: '}${esc(t.last_text)}</span></span>${t.unread ? `<span class="tag" style="background:var(--sage-d);color:#fff">${t.unread}</span>` : ''}</div>`).join('')
    : '<p>Ученики ваших классов пока не писали. Начать переписку можно в разделе «Ученики» → «Написать».</p>');
}
tlist.addEventListener('click', e => {
  const t = e.target.closest('[data-thread]');
  if (t) { chatStudent = { id: +t.dataset.thread, who: t.dataset.who }; openChat() }
});

async function sendChat() {
  const text = cin.value.trim();
  if (!text || csend.disabled) return;
  csend.disabled = true;
  const r = await api('/api/messages', 'POST', { text, student_id: chatStudent ? chatStudent.id : undefined });
  csend.disabled = false;
  if (!r.ok) { alertChat(r.error); return }
  cin.value = '';
  msgs.querySelectorAll('[data-empty]').forEach(x => x.remove());
  await pollChat();
  if (cur.r == 'teacher') renderThreads();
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
  if (!cur) return;
  const r = await api('/api/messages/unread');
  const b = nav.querySelector('[data-go=chat]');
  const label = cur.r == 'teacher' ? 'Чат с учениками' : 'Чат с преподавателем';
  if (b && r.ok) b.textContent = label + (r.unread ? ` (${r.unread})` : '');
  const hu = document.getElementById('homeunread'); // карточка «Чат с учениками» на главной учителя
  if (hu && r.ok) hu.textContent = r.unread ? `Непрочитанных: ${r.unread}` : 'Новых сообщений нет';
}
setInterval(() => {
  if (!cur) return;
  if (document.getElementById('chat').classList.contains('on')) {
    pollChat();
    if (cur.r == 'teacher') renderThreads();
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
  setNav(false);
  chatStudent = null; chatLastId = 0; msgs.innerHTML = ''; myClasses = []; curCls = ''; studCls = ''; giftCls = '';
  giftsSection.innerHTML = ''; pcard.innerHTML = ''; reviewSection.innerHTML = ''; favsSection.innerHTML = ''; motivationSection.innerHTML = '';
  favSet = new Set(); reviewCls = ''; // данные прошлого пользователя не остаются на странице // чужая переписка не остаётся на экране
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
  const [rt, hw, rv, mo] = await Promise.all([api('/api/rating'), api('/api/homework'), api('/api/review'), api('/api/motivation')]);
  const list = rt.ok ? rt.rating : [], place = list.findIndex(x => x.id == u.id) + 1, pts = u.pts || 0;
  const hwCount = hw.ok ? hw.homework.length : 0;
  hello.textContent = 'Добрый день, ' + u.name;
  hsub.textContent = 'Спокойно и по шагам: сегодня один урок и немного практики.';
  const left = hw.ok ? hw.homework.reduce((n, h) => n + h.tasks.filter(t => !t.solved).length, 0) : 0;
  const mistakes = rv.ok ? rv.items.length : 0;
  const streak = mo.ok ? mo.streak : 0;
  hgrid.innerHTML = `<div class="card go" data-go="homework"><h3>Домашнее задание</h3><p>${hwCount ? (left ? `Осталось решить: ${left} ${plural(left, 'задание', 'задания', 'заданий')}` : 'Всё решено — отлично!') : 'Заданий пока нет'}</p></div>`
    + `<div class="card go" data-go="review"><h3>Работа над ошибками</h3><p>${mistakes ? `${mistakes} ${plural(mistakes, 'задание', 'задания', 'заданий')} на повтор` : 'Ошибок, которые нужно исправить, нет'}</p></div>`
    + `<div class="card go" data-go="practice"><h3>Практика</h3><p>Задачи в формате ОГЭ</p></div>`
    + `<div class="card go" data-go="motivation"><h3>Мотивация</h3><p>${streak ? `Серия: ${streak} ${plural(streak, 'день', 'дня', 'дней')} подряд` : 'Реши задание сегодня — начни серию'}</p>${mo.ok ? `<div class="bar"><i style="width:${Math.min(100, Math.round(mo.week_done / mo.week_goal * 100))}%"></i></div><span class="tag">Цель недели: ${Math.min(mo.week_done, mo.week_goal)} из ${mo.week_goal}</span>` : ''}</div>`
    + `<div class="card go" data-go="rating"><h3>Рейтинг ${esc(u.cls)}</h3><p>Вы на ${place} месте из ${list.length}</p></div>`
    + `<div class="card go" data-go="lesson"><h3>Урок дня</h3><p>Тема 13: Дроби и проценты</p></div>`;
  const solved = hw.ok ? hw.homework.reduce((n, h) => n + h.tasks.filter(t => t.solved).length, 0) : 0;
  pcard.innerHTML = `<div class="row" style="justify-content:flex-start">${avatarHTML(u, 64)}<div><h3 style="margin:0">${esc(u.surname + ' ' + u.name)} ${esc(u.emoji || '')}</h3><span style="color:var(--mute)">Класс ${esc(u.cls)}</span></div></div><p>Верно решено заданий ДЗ: <b>${solved}</b><br>Баллы: <b>${pts}</b><br>Место в классе: <b>${place}</b></p><div id="pextras"></div>`;
  rtitle.textContent = 'Рейтинг класса ' + u.cls;
  rlist.innerHTML = rankHTML(list, u.id);
  if (document.getElementById('profile').classList.contains('on')) renderProfileExtras();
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
    ? `<div class="card">${items.map((f, i) => `<div class="rank"${i == items.length - 1 ? ' style="border:0"' : ''}><span style="flex:1"><span class="tag" style="margin-right:6px">${esc(f.title)}</span>${esc(f.q)}</span><button class="btn alt" data-open="${f.kind}:${f.hw_id}:${f.idx}">Открыть</button><button class="fav" data-fav="${f.kind}:${f.hw_id}:${f.idx}" aria-label="Убрать из избранного">★</button></div>`).join('')}</div>`
    : '<div class="card"><p>Пока пусто.</p></div>');
}

// ---------- Работа над ошибками ----------
const reviewSection = document.getElementById('review');
let reviewCls = '';
async function renderReview() {
  if (!cur) return;
  if (cur.r == 'teacher') {
    if (!myClasses.length) { const c = await api('/api/classes'); myClasses = c.ok ? c.classes : [] }
    if (!myClasses.includes(reviewCls)) reviewCls = curCls || myClasses[0] || '';
    if (!reviewCls) { reviewSection.innerHTML = '<h1>Работа над ошибками</h1><div class="card"><p>Сначала добавьте свои классы в разделе «Ученики».</p></div>'; return }
    const r = await api('/api/mistakes?cls=' + encodeURIComponent(reviewCls));
    const items = r.ok ? r.items : [];
    reviewSection.innerHTML = `<h1>Работа над ошибками</h1><p style="color:var(--mute)">Задания ДЗ, на которых класс ошибается чаще всего, — подсказка, что стоит разобрать на уроке.</p><label>Класс <select class="fld" id="reviewsel" style="max-width:200px">${myClasses.map(c => `<option${c == reviewCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>` + (items.length
      ? `<div class="card" style="margin-top:12px;overflow-x:auto"><table><tr><th>Задание</th><th>Ошиблись учеников</th><th>Неверных ответов</th></tr>${items.map(m => `<tr><td><span class="tag" style="margin-right:6px">${esc(m.title)}, №${m.idx + 1}</span>${esc(m.q)}<div style="color:var(--mute);font-size:14px">Ответ: ${esc(m.a)}</div></td><td>${m.students}</td><td>${m.wrong}</td></tr>`).join('')}</table></div>`
      : '<div class="card" style="margin-top:12px"><p>Ошибок в ДЗ этого класса пока нет.</p></div>');
    return;
  }
  const r = await api('/api/review');
  const items = r.ok ? r.items : [];
  reviewSection.innerHTML = `<h1>Работа над ошибками</h1><p style="color:var(--mute)">Задания, где был неверный ответ. Когда решите верно, задание пропадёт из списка.</p>` + (items.length
    ? `<div class="grid">${items.map(m => `<div class="card"><h3>${esc(m.title)}${m.kind == 'hw' ? `, задание ${m.idx + 1}` : ''}</h3><p style="color:var(--ink)">${esc(m.q)}</p><p>Ваш последний ответ: «${esc(m.last_answer)}»${m.tries > 1 ? ` · попыток: ${m.tries}` : ''}</p><br><button class="btn alt" data-open="${m.kind}:${m.hw_id || 0}:${m.idx}">Решить ещё раз</button></div>`).join('')}</div>`
    : '<div class="card"><p>Ошибок, которые нужно исправить, нет. Так держать!</p></div>');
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
  if (!giftCls) { giftsSection.innerHTML = '<h1>Подарочки</h1><div class="card"><p>Сначала добавьте свои классы в разделе «Ученики».</p></div>'; return }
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
  hsub.textContent = myClasses.length
    ? 'Ваши классы. Нажмите на класс, чтобы перейти к его уроку.'
    : 'Пока у вас нет классов. Добавьте их в разделе «Ученики» — тогда вы увидите их учеников, задания и сообщения.';
  const classTiles = myClasses.map(c => `<div class="card go" tabindex="0" role="button" data-cls="${esc(c)}"><h3>${esc(c)}</h3><p>Перейти к уроку</p></div>`).join('');
  const shortcuts = `<div class="card go" data-go="lesson"><h3>Урок</h3><p>Тема 13: Дроби и проценты</p></div>`
    + `<div class="card go" data-go="homework"><h3>Домашнее задание</h3><p>Выдать задание и посмотреть, кто решил</p></div>`
    + `<div class="card go" data-go="chat"><h3>Чат с учениками</h3><p id="homeunread">Сообщения учеников ваших классов</p></div>`
    + (myClasses.length ? '' : `<div class="card go" data-go="students"><h3>Добавить классы</h3><p>Раздел «Ученики»</p></div>`);
  hgrid.innerHTML = (classTiles ? `<h2 style="grid-column:1/-1;margin:6px 0 0">Классы</h2>${classTiles}` : '')
    + `<h2 style="grid-column:1/-1;margin:14px 0 0">Работа</h2>${shortcuts}`;
}

// ---------- Учитель: рейтинг и страница класса ----------
async function renderRating() {
  if (!curCls) { rtitle.textContent = 'Рейтинг класса'; rlist.innerHTML = '<p>Сначала добавьте свои классы в разделе «Ученики».</p>'; return }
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
}
document.addEventListener('click', e => { if (e.target.closest('[data-rmcls]')) return; const c = e.target.closest('[data-cls]'); if (c) openClass(c.dataset.cls) });
document.addEventListener('keydown', e => { const c = e.target.closest && e.target.closest('[data-cls]'); if (c && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); openClass(c.dataset.cls) } });

// ---------- Домашние задания ----------
let customT = [];
const bankItems = () => T.map(t => ({ tag: t.tag, q: t.q, a: t.a, s: t.s })).concat(customT);
function renderBank() {
  const on = new Set([...hwbank.querySelectorAll('input:checked')].map(i => +i.dataset.b));
  hwbank.innerHTML = bankItems().map((t, i) => `<label style="display:flex;gap:10px;align-items:flex-start;margin:8px 0;color:var(--ink)"><input type="checkbox" data-b="${i}" ${on.has(i) || i >= T.length && i == T.length + customT.length - 1 && hwbank.dataset.new ? 'checked' : ''}><span><span class="tag" style="margin-right:6px">${esc(t.tag)}</span>${esc(t.q)}</span></label>`).join('');
  hwbank.dataset.new = '';
}
hwcadd.onclick = () => {
  const q = hwcq.value.trim(), a = hwca.value.trim();
  if (!q || !a) { hwerr.textContent = 'Для своего задания нужны текст и ответ.'; return }
  hwerr.textContent = '';
  customT.push({ tag: 'ФИПИ', q, a, s: '' }); hwcq.value = hwca.value = ''; hwbank.dataset.new = '1'; renderBank();
};
renderBank();

async function renderHW() {
  if (!cur) return;
  const t = cur.r == 'teacher';
  if (t && !curCls) { hwlist.innerHTML = '<div class="card"><p>Сначала добавьте свои классы в разделе «Ученики».</p></div>'; hwprog.innerHTML = ''; return }
  const r = await api('/api/homework' + (t ? '?cls=' + encodeURIComponent(curCls) : ''));
  if (!r.ok) { hwlist.innerHTML = `<div class="card"><p>${esc(r.error)}</p></div>`; return }
  const l = r.homework;
  hwlist.innerHTML = l.length ? l.map(h => `<div class="card" style="margin-bottom:12px"><div class="row"><h3 style="margin:0">${esc(h.title)}</h3>${t ? `<button class="btn alt" data-del="${h.id}" aria-label="Удалить задание">Удалить</button>` : ''}</div>${h.text ? `<p style="white-space:pre-wrap;color:var(--ink)">${esc(h.text)}</p>` : ''}${h.tasks.map((k, i) => `<div style="border-top:1px solid var(--line);padding:10px 0"><div style="color:var(--ink)" id="t_${h.id}_${i}">${i + 1}. ${esc(k.q)}${t ? '' : (() => { const key = 'hw:' + h.id + ':' + i, on = favSet.has(key); return ` <button class="fav" data-fav="${key}" aria-pressed="${on}" aria-label="${on ? 'Убрать из избранного' : 'В избранное'}" title="Избранное">${on ? '★' : '☆'}</button>` })()}</div>${t ? `<div style="color:var(--mute);font-size:14px;margin-top:4px">Ответ: ${esc(k.a)}</div>` : (k.solved ? `<p style="margin:6px 0 0"><span class="tag" style="background:var(--ok);color:#fff">Решено</span></p>` : `<div class="row" style="margin-top:8px"><input type="text" class="fld" style="margin:0" id="a_${h.id}_${i}" placeholder="Ваш ответ" aria-label="Ответ на задание ${i + 1}"><button class="btn" data-chk="${h.id}:${i}">Проверить</button></div><p id="r_${h.id}_${i}" style="margin:6px 0 0"></p>`)}</div>`).join('')}<span class="tag">${h.due ? 'Сдать до ' + fmtD(h.due) : 'Без срока'}</span>${h.extended ? ` <span class="tag" style="background:var(--sky)">${h.extended == 'gift' ? 'срок продлён за баллы' : 'срок продлил учитель'}</span>` : ''}</div>`).join('')
    : `<div class="card"><p>${t ? 'Для класса ' + esc(curCls) + ' заданий пока нет.' : 'Домашних заданий для вашего класса пока нет.'}</p></div>`;
  if (t) renderProgress(l);
}

async function renderProgress(hl) {
  hl = hl.filter(h => h.tasks.length);
  if (!hl.length) { hwprog.innerHTML = ''; return }
  const r = await api('/api/progress?cls=' + encodeURIComponent(curCls));
  const sl = r.ok ? r.students : [];
  hwprog.innerHTML = `<h2 style="margin-top:24px">Выполнение, ${esc(curCls)}</h2><p style="color:var(--mute);margin-top:0">Решено заданий из выданных каждым учеником.</p><div class="card" style="overflow-x:auto">` + (sl.length ? `<table><tr><th>Ученик</th>${hl.map(h => `<th>${esc(h.title)}</th>`).join('')}<th>Всего</th></tr>` + sl.map(u => {
    let d = 0, n = 0;
    const cells = hl.map(h => {
      const k = h.tasks.filter((_, i) => u.done.includes(h.id + '_' + i)).length; d += k; n += h.tasks.length;
      return `<td><span class="tag" style="background:${k == h.tasks.length ? 'var(--ok);color:#fff' : k ? 'var(--sand)' : 'var(--rose)'}">${k}/${h.tasks.length}</span></td>`;
    }).join('');
    return `<tr><td>${esc(u.surname + ' ' + u.name)}</td>${cells}<td><b>${Math.round(d / n * 100)}%</b></td></tr>`;
  }).join('') + '</table>' : '<p>В этом классе пока нет учеников.</p>') + '</div>';
  if (!sl.length) return;
  // Продление срока отдельному ученику (исключение — например, по справке о болезни)
  const [st, ex] = await Promise.all([api('/api/students'), api('/api/extensions?cls=' + encodeURIComponent(curCls))]);
  const studs = (st.ok ? st.students : []).filter(x => x.cls == curCls);
  const exts = ex.ok ? ex.extensions : [];
  const nameOf = id => { const x = studs.find(s => s.id == id); return x ? x.surname + ' ' + x.name : '?' };
  const hwOf = id => { const h = hl.find(h => h.id == id); return h ? h.title : '?' };
  hwprog.insertAdjacentHTML('beforeend', `<div class="card" style="margin-top:14px"><h3>Продлить срок ученику</h3><p>Как исключение, например по справке о болезни. Баллы за задания будут считаться по новому сроку.</p><div class="row" style="flex-wrap:wrap;justify-content:flex-start;margin-top:8px"><select class="fld" id="exstud" style="width:auto;margin:0" aria-label="Ученик">${studs.map(x => `<option value="${x.id}">${esc(x.surname + ' ' + x.name)}</option>`).join('')}</select><select class="fld" id="exhw" style="width:auto;margin:0" aria-label="Задание">${hl.map(h => `<option value="${h.id}">${esc(h.title)}</option>`).join('')}</select><input type="date" class="fld" id="exdue" style="width:auto;margin:0" aria-label="Новый срок"><button class="btn" id="exbtn">Продлить</button></div><p id="exmsg" style="min-height:1.2em"></p>${exts.length ? `<p style="margin-top:8px"><b>Личные сроки:</b><br>${exts.map(x => `${esc(nameOf(x.user_id))} — «${esc(hwOf(x.hw_id))}» до ${fmtD(x.due)} (${x.source == 'gift' ? 'куплено за баллы' : 'продлил учитель'})`).join('<br>')}</p>` : ''}</div>`);
}
hwprog.addEventListener('click', async e => {
  if (!e.target.closest('#exbtn')) return;
  if (!exdue.value) { exmsg.textContent = 'Выберите новую дату.'; return }
  const r = await api('/api/homework/' + exhw.value + '/extend', 'POST', { student_id: +exstud.value, due: exdue.value });
  if (!r.ok) { exmsg.style.color = 'var(--bad)'; exmsg.textContent = r.error; return }
  renderHW();
});

hwadd.onclick = async () => {
  const items = bankItems();
  const tasks = [...hwbank.querySelectorAll('input:checked')].map(i => { const k = items[+i.dataset.b]; return { q: k.q, a: k.a, s: k.s } });
  hwadd.disabled = true;
  const r = await api('/api/homework', 'POST', { cls: hwsel.value, title: hwt.value.trim(), text: hwx.value.trim(), due: hwd.value, tasks });
  hwadd.disabled = false;
  if (!r.ok) { hwerr.textContent = r.error; return }
  hwerr.textContent = '';
  hwt.value = hwx.value = hwd.value = '';
  hwbank.querySelectorAll('input').forEach(i => i.checked = false);
  curCls = hwsel.value;
  renderHW();
};

hwlist.addEventListener('click', async e => {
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

function setNav(open) {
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

// ---------- Запуск: если пользователь уже вошёл, сразу открываем платформу ----------
drawForm();
showT();
api('/api/me').then(r => { if (r.ok && r.user) enter(r.user) });
