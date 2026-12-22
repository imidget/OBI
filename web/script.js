const pages=[["home","Главная"],["lesson","Урок"],["rating","Рейтинг"],["review","Работа над ошибками"],["theory","Теория"],["practice","Практика"],["courses","Дополнительные курсы"],["homework","Домашнее задание"],["chat","Чат с преподавателем"],["motivation","Мотивация"],["gifts","Подарочки"],["favs","Избранное"],["sep"],["settings","Настройки"],["profile","Профиль"]];
const nav=document.getElementById('nav');
function buildNav(role){const p=pages.map(x=>x[0]=='chat'&&role=='teacher'?['chat','Чат с учениками']:x);if(role=='teacher')p.splice(1,0,["students","Ученики"]);
nav.innerHTML='<div class="logo">Вектор успеха</div>'+p.map(x=>x[0]=="sep"?'<div class="sep"></div>':`<button data-go="${x[0]}">${x[1]}</button>`).join('')+'<div class="sep"></div><button data-act="out">Выйти</button>'}
function go(id){document.querySelectorAll('section').forEach(s=>s.classList.toggle('on',s.id==id));nav.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.go==id));scrollTo(0,0);if(cur&&cur.r=='teacher'){if(id=='rating'){rsel.value=curCls;renderRating()}if(id=='homework'){hwsel.value=curCls}}if(id=='homework')renderHW();if(id=='students')renderStudents();if(id=='chat')openChat();if(id=='home'&&cur&&cur.r=='teacher')renderTeacherHome().then(updateUnread)}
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
ptitle.textContent=t.tag;pcount.textContent=(ti+1)+" / "+l.length;ptext.textContent=t.q;pin.value="";pres.textContent=""}
chips.addEventListener("click",e=>{const b=e.target.closest("[data-t]");if(b){topic=b.dataset.t;ti=0;showT()}});
// Ответ в «Практике» проверяет сервер: так правильные ответы не лежат в браузере
pchk.onclick=async()=>{const t=list()[ti];if(!t)return;if(!pin.value.trim()){pres.textContent="Введите ответ.";return}
const r=await api('/api/practice/check','POST',{idx:t.i,answer:pin.value});
pres.textContent=!r.ok?r.error:r.correct?"Верно. "+r.solution:"Пока не то. Подсказка: "+r.hint+"."};
pin.addEventListener("keydown",e=>{if(e.key=="Enter")pchk.click()});
pnext.onclick=()=>{if(!list().length)return;ti=(ti+1)%list().length;showT()};
pprev.onclick=()=>{if(!list().length)return;ti=(ti-1+list().length)%list().length;showT()};
showT();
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
    await studentView();
  }
  go('home');
  updateUnread();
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
      ? '<table><tr><th>Фамилия</th><th>Имя</th><th></th></tr>' + list.map(x => `<tr><td>${esc(x.surname)}</td><td>${esc(x.name)}</td><td style="text-align:right;white-space:nowrap"><button class="btn alt" data-write="${x.id}" data-who="${esc(x.surname + ' ' + x.name + ', ' + x.cls)}" style="margin-right:6px">Написать</button><button class="btn alt" data-reset="${x.id}" data-who="${esc(x.surname + ' ' + x.name + ', ' + x.cls)}">Сбросить пароль</button></td></tr>`).join('') + '</table>'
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
  chatStudent = null; chatLastId = 0; msgs.innerHTML = ''; myClasses = []; curCls = ''; studCls = ''; // чужая переписка не остаётся на экране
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
  const hwCount = hw.ok ? hw.homework.length : 0;
  hello.textContent = 'Добрый день, ' + u.name;
  hsub.textContent = 'Спокойно и по шагам: сегодня один урок и немного практики.';
  hgrid.innerHTML = `<div class="card go" data-go="lesson"><h3>Урок дня</h3><p>Тема 13: Дроби и проценты</p><div class="bar"><i style="width:35%"></i></div><span class="tag">1 из 3 шагов</span></div><div class="card go" data-go="practice"><h3>Практика</h3><p>Задачи в формате ОГЭ</p></div><div class="card go" data-go="review"><h3>Работа над ошибками</h3><p>3 задания на повтор</p></div><div class="card go" data-go="homework"><h3>Домашнее задание</h3><p>${hwCount} в списке</p></div><div class="card go" data-go="rating"><h3>Рейтинг ${esc(u.cls)}</h3><p>Вы на ${place} месте из ${list.length}</p></div>`;
  const solved = hw.ok ? hw.homework.reduce((n, h) => n + h.tasks.filter(t => t.solved).length, 0) : 0;
  pcard.innerHTML = `<div class="row" style="justify-content:flex-start"><div style="width:64px;height:64px;border-radius:50%;background:var(--sky);display:grid;place-items:center;font:600 24px Lora,serif">${esc(u.name[0].toUpperCase())}</div><div><h3 style="margin:0">${esc(u.surname + ' ' + u.name)}</h3><span style="color:var(--mute)">Класс ${esc(u.cls)}</span></div></div><p>Верно решено заданий ДЗ: <b>${solved}</b><br>Баллы: <b>${pts}</b><br>Место в классе: <b>${place}</b></p>`;
  rtitle.textContent = 'Рейтинг класса ' + u.cls;
  rlist.innerHTML = rankHTML(list, u.id);
  gpts.textContent = pts;
  document.querySelectorAll('.gift').forEach(g => {
    const ok = pts >= +g.dataset.need;
    g.classList.toggle('lock', !ok);
    g.querySelector('.tag').textContent = ok ? 'Открыто' : 'Ещё ' + (g.dataset.need - pts);
  });
}

function rankHTML(list, meId) {
  return list.length
    ? list.map((x, i) => `<div class="rank"${i == list.length - 1 ? ' style="border:0"' : ''}><b>${i + 1}</b><span style="flex:1">${esc(x.surname + ' ' + x.name)}${x.id == meId ? ' (вы)' : ''}</span><span class="tag">Баллы: ${x.pts || 0}</span></div>`).join('')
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
  hwlist.innerHTML = l.length ? l.map(h => `<div class="card" style="margin-bottom:12px"><div class="row"><h3 style="margin:0">${esc(h.title)}</h3>${t ? `<button class="btn alt" data-del="${h.id}" aria-label="Удалить задание">Удалить</button>` : ''}</div>${h.text ? `<p style="white-space:pre-wrap;color:var(--ink)">${esc(h.text)}</p>` : ''}${h.tasks.map((k, i) => `<div style="border-top:1px solid var(--line);padding:10px 0"><div style="color:var(--ink)">${i + 1}. ${esc(k.q)}</div>${t ? `<div style="color:var(--mute);font-size:14px;margin-top:4px">Ответ: ${esc(k.a)}</div>` : (k.solved ? `<p style="margin:6px 0 0"><span class="tag" style="background:var(--ok);color:#fff">Решено</span></p>` : `<div class="row" style="margin-top:8px"><input type="text" class="fld" style="margin:0" id="a_${h.id}_${i}" placeholder="Ваш ответ" aria-label="Ответ на задание ${i + 1}"><button class="btn" data-chk="${h.id}:${i}">Проверить</button></div><p id="r_${h.id}_${i}" style="margin:6px 0 0"></p>`)}</div>`).join('')}<span class="tag">${h.due ? 'Сдать до ' + fmtD(h.due) : 'Без срока'}</span></div>`).join('')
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
}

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
  if (!r.correct) { out.textContent = r.hint ? 'Пока не то. Подсказка: ' + r.hint + '.' : 'Пока не то. Проверьте вычисления.'; return }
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

// ---------- Запуск: если пользователь уже вошёл, сразу открываем платформу ----------
drawForm();
api('/api/me').then(r => { if (r.ok && r.user) enter(r.user) });
