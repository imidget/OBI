const pages=[["home","Главная"],["lesson","Урок"],["rating","Рейтинг"],["review","Работа над ошибками"],["theory","Теория"],["practice","Практика"],["courses","Дополнительные курсы"],["homework","Домашнее задание"],["chat","Чат с преподавателем"],["motivation","Мотивация"],["gifts","Подарочки"],["favs","Избранное"],["sep"],["settings","Настройки"],["profile","Профиль"]];
const nav=document.getElementById('nav');
function buildNav(role){const p=pages.filter(x=>!(role=='teacher'&&(x[0]=='motivation'||x[0]=='favs'))).map(x=>x[0]=='chat'&&role=='teacher'?['chat','Чат с учениками']:x);if(role=='teacher')p.splice(1,0,["students","Ученики"]);
nav.innerHTML='<div class="navtop"><div class="logo">Вектор успеха</div><button class="navclose" data-act="navclose" aria-label="Свернуть меню" title="Свернуть меню">✕</button></div>'+p.map(x=>x[0]=="sep"?'<div class="sep"></div>':`<button data-go="${x[0]}"><span class="ni" aria-hidden="true">${ICONS[x[0]]||''}</span><span class="nl">${x[1]}</span></button>`).join('')+'<div class="sep"></div><button data-act="out"><span class="ni" aria-hidden="true">🚪</span>Выйти</button>';buildTabbar(role)}
function go(id){setNav(false);syncTabs(id);document.querySelectorAll('section').forEach(s=>s.classList.toggle('on',s.id==id));nav.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.go==id));scrollTo(0,0);if(cur&&cur.r=='teacher'){if(id=='rating'){rsel.value=curCls;renderRating()}if(id=='homework'){hwsel.value=curCls}}if(id=='homework')renderHW();if(id=='students')renderStudents();if(id=='chat')openChat();if(id=='home'&&cur&&cur.r=='teacher')renderTeacherHome().then(updateUnread);if(id=='gifts')renderGifts();if(id=='lesson')renderLessons();if(id=='theory'){topicOpen=null;topicPane='';renderTheory()}if(id=='review')renderReview();if(id=='motivation')renderMotivation();if(id=='favs')renderFavs();if(id=='profile'&&cur&&cur.r=='student')renderProfileExtras()}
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
      ? `<p style="color:var(--mute);margin-top:0">Выберите преподавателя.</p><div class="card">${list.map(t => `<div class="list-row go" data-chatteacher="${t.id}" data-name="${esc(t.name)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">👩‍🏫</span><div class="grow"><b>${esc(t.full_name || t.name)}</b> ${unreadTag(t.unread)}<div class="meta">${t.last_text ? (t.last_mine ? 'Вы: ' : '') + esc(t.last_text) : 'Переписки пока нет'}</div></div></div>`).join('')}</div>`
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
  if (!cur) return;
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
  setNav(false);
  chatStudent = null; chatTeacher = null; chatClass = ''; chatLastId = 0; msgs.innerHTML = ''; chatPicker.innerHTML = ''; myClasses = []; curCls = ''; studCls = ''; giftCls = '';
  giftsSection.innerHTML = ''; pcard.innerHTML = ''; reviewSection.innerHTML = ''; favsSection.innerHTML = ''; motivationSection.innerHTML = '';
  favSet = new Set(); reviewCls = ''; lessonCls = ''; openLessonId = null; topicOpen = null; topicPane = ''; lessonSection.innerHTML = ''; theorySection.innerHTML = ''; // данные прошлого пользователя не остаются на странице // чужая переписка не остаётся на экране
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
      ? `<div class="card" style="margin-top:12px;overflow-x:auto"><table><tr><th>Задание</th><th>Ошиблись учеников</th><th>Неверных ответов</th></tr>${items.map(m => `<tr><td><span class="tag" style="margin-right:6px">${esc(m.title)}, №${m.idx + 1}</span>${esc(m.q)}<div style="color:var(--mute);font-size:14px">Ответ: ${esc(m.a)}</div></td><td>${m.students}</td><td>${m.wrong}</td></tr>`).join('')}</table></div>`
      : '<div style="margin-top:12px">' + emptyState('✅', 'Ошибок пока нет', 'Когда ученики класса ответят на задания ДЗ неверно, здесь появятся задания, которые стоит разобрать.', 'Выдать ДЗ', 'homework') + '</div>');
    return;
  }
  const r = await api('/api/review');
  const items = r.ok ? r.items : [];
  reviewSection.innerHTML = `<h1>Работа над ошибками</h1><p style="color:var(--mute)">Задания, где был неверный ответ. Когда решите верно, задание пропадёт из списка.</p>` + (items.length
    ? `<div class="grid">${items.map(m => `<div class="card"><h3>${esc(m.title)}${m.kind == 'hw' ? `, задание ${m.idx + 1}` : ''}</h3><p style="color:var(--ink)">${esc(m.q)}</p><p>Ваш последний ответ: «${esc(m.last_answer)}»${m.tries > 1 ? ` · попыток: ${m.tries}` : ''}</p><br><button class="btn alt" data-open="${m.kind}:${m.hw_id || 0}:${m.idx}">Решить ещё раз</button></div>`).join('')}</div>`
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

async function renderLessons() {
  if (!cur) return;
  if (!lessonKeep) openLessonId = null;
  lessonKeep = false;
  if (openLessonId) return renderLesson(openLessonId);
  if (cur.r == 'teacher') return renderTeacherLessons();
  const r = await api('/api/lessons');
  const list = r.ok ? r.lessons : [];
  lessonSection.innerHTML = '<h1>Урок</h1><p style="color:var(--mute)">Уроки вашего класса: конспект, видео и проверочные вопросы.</p>' + (list.length
    ? `<div class="card">${list.map(l => `<div class="list-row go" data-open-lesson="${l.id}" role="button" tabindex="0"><span class="ni" aria-hidden="true">📖</span><div class="grow"><b>${esc(l.title)}</b> ${lessonStatusTag(l.status)}<div class="meta">${l.day ? fmtD(l.day) : 'без даты'}${l.video ? ' · есть видео' : ''}${l.questions ? ` · вопросов: ${l.questions}` : ''}</div></div></div>`).join('')}</div>`
    : emptyState('📖', 'Уроков пока нет', 'Когда учитель добавит урок для вашего класса, он появится здесь. А пока можно потренироваться.', 'Перейти в «Практику»', 'practice'));
}

async function renderLesson(id) {
  const r = await api('/api/lessons/' + id);
  if (!r.ok) { openLessonId = null; return renderLessons() }
  const l = r.lesson, teacher = cur.r == 'teacher';
  openLessonId = id;
  let quiz = '';
  if (l.questions.length) {
    if (teacher) {
      quiz = `<div class="card"><h3>✏️ Задания на урок</h3>${l.questions.map((q, i) => `<div style="border-top:1px solid var(--line);padding:10px 0;margin-top:8px"><p style="color:var(--ink);margin:0"><b>${i + 1}.</b> ${q.tag ? `<span class="tag">${esc(q.tag)}</span> ` : ''}<span style="white-space:pre-wrap">${esc(q.q)}</span></p>${
        q.type == 'choice' ? q.options.map((o, k) => `<div class="opt${k == q.correct ? ' ok' : ''}" style="cursor:default">${esc(o)}</div>`).join('')
        : q.type == 'number' ? `<div class="meta" style="margin-top:6px">Ответ числом: <b>${esc(q.a)}</b></div>`
        : '<div class="meta" style="margin-top:6px">Развёрнутый ответ — ответы видны в «Кто прошёл»</div>'}</div>`).join('')}</div>`;
    } else {
      quiz = `<div class="card" id="lquiz"></div>`;
    }
  }
  lessonSection.innerHTML = `<div class="row" style="justify-content:flex-start;gap:10px;flex-wrap:wrap"><button class="btn alt" data-lessons-back>← Все уроки</button>${teacher ? `<span class="tag">${esc(l.cls)}</span>` : ''}</div>
<h1 style="margin-top:14px">${esc(l.title)}</h1><p style="color:var(--mute)">${l.day ? fmtD(l.day) : ''}</p>
${l.summary ? `<div class="card" style="margin-bottom:14px"><h3>📘 Конспект</h3><div style="white-space:pre-wrap;color:var(--ink)">${esc(l.summary)}</div></div>` : ''}
${l.video ? `<div class="card" style="margin-bottom:14px"><h3>🎬 Видео</h3><p>Откроется в новой вкладке.</p><br><a class="btn" href="${esc(l.video)}" target="_blank" rel="noopener noreferrer">▶ Смотреть видео</a></div>` : ''}
${quiz}`;
  if (!teacher && l.questions.length) renderQuiz(l);
}

// Задания урока по одному. После ответа сервер говорит, верно ли.
const answeredQ = q => q.choice !== undefined || q.answer !== undefined;
function quizResultRow(q, i) {
  if (q.type == 'text') return `<div class="list-row"><span class="ni" aria-hidden="true">📝</span><div class="grow"><b>${i + 1}. ${esc(q.q)}</b><div class="meta" style="white-space:pre-wrap">Ваш ответ: ${esc(q.answer)}</div><div class="meta">Развёрнутый ответ прочитает учитель</div></div></div>`;
  const ok = q.type == 'number' ? q.is_correct : q.choice == q.correct;
  const mine = q.type == 'number' ? q.answer : q.options[q.choice];
  const right = q.type == 'number' ? q.right : q.options[q.correct];
  return `<div class="list-row"><span class="ni" aria-hidden="true">${ok ? '✔️' : '❌'}</span><div class="grow"><b>${i + 1}. ${esc(q.q)}</b><div class="meta">Ваш ответ: ${esc(mine)}${ok ? '' : ' · верно: ' + esc(right)}</div></div></div>`;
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
  const input = q.type == 'choice' ? `<div>${q.options.map((o, k) => `<button class="opt" data-lopt="${k}">${esc(o)}</button>`).join('')}</div>`
    : q.type == 'number' ? `<div class="row" style="margin-top:8px"><input type="text" inputmode="decimal" class="fld" style="margin:0" data-lans placeholder="Ответ числом" aria-label="Ответ числом"><button class="btn" data-lsend>Ответить</button></div>`
    : `<textarea class="fld" rows="5" data-lans placeholder="Ваш развёрнутый ответ" aria-label="Развёрнутый ответ"></textarea><button class="btn" data-lsend>Отправить ответ</button>`;
  box.innerHTML = `<div class="row"><h3>❓ Задание</h3><span class="tag">${next + 1} / ${l.questions.length}</span></div><p style="color:var(--ink);font-size:17px;white-space:pre-wrap">${esc(q.q)}</p>${input}<div class="row" style="margin-top:12px"><span data-lres style="color:var(--mute)"></span><button class="btn" data-lnext hidden>Дальше</button></div>`;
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
  const list = r.ok ? r.lessons : [];
  lessonSection.innerHTML = `<h1>Урок</h1><p style="color:var(--mute)">Задания, которые ученики решают на уроке в школе. Конспекты и видео — в разделе «Теория».</p><label>Класс <select class="fld" id="lessonsel" style="max-width:200px">${myClasses.map(c => `<option${c == lessonCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>
<details class="card" id="lnew" style="margin:12px 0"${list.length ? '' : ' open'}><summary style="cursor:pointer;font-weight:700">➕ Новый урок для ${esc(lessonCls)}</summary>
<input class="fld" id="ltitle" placeholder="Тема урока, например: Дроби и проценты" aria-label="Тема урока">
<label>Дата урока <input class="fld" type="date" id="lday" value="${new Date().toLocaleDateString('sv-SE')}" style="max-width:200px"></label>
<h3 style="margin:16px 0 4px">Задания на урок</h3>
<details class="card" style="background:var(--bg);margin:8px 0" id="lbankbox"><summary style="cursor:pointer;font-weight:600">📚 Из банка заданий (формат ФИПИ) · выбрано: <span id="lbankn">0</span></summary>
<p class="meta" style="margin:8px 0">Отметьте задания — ученики ответят числом, ответ проверится сам. Ещё задания — в открытом банке <a href="https://fipi.ru" target="_blank" rel="noopener" style="color:var(--sage-d)">fipi.ru</a>: скопируйте условие в «Своё задание».</p>
<div id="lbank" style="max-height:340px;overflow:auto">${T.length ? T.map((t, i) => `<label style="display:flex;gap:10px;align-items:flex-start;margin:8px 0;color:var(--ink)"><input type="checkbox" data-lb="${i}"><span><span class="tag" style="margin-right:6px">${esc(t.tag)}</span>${esc(t.q)}</span></label>`).join('') : '<p>Банк заданий пока пуст.</p>'}</div></details>
<div id="lqs"></div><button class="btn alt" type="button" id="laddq">+ Своё задание</button>
<p id="lerr" style="color:var(--bad);min-height:1.4em;margin:10px 0 4px"></p><button class="btn" id="lsave">Сохранить урок</button></details>
${list.length ? `<div class="card">${list.map(l => `<div class="list-row"><span class="ni" aria-hidden="true">📖</span><div class="grow"><b class="go" data-open-lesson="${l.id}" role="button" tabindex="0" style="cursor:pointer;text-decoration:underline">${esc(l.title)}</b><div class="meta">${l.day ? fmtD(l.day) : 'без даты'}${l.questions ? ` · заданий: ${l.questions} · прошли ${l.done} из ${l.students}` : ''}</div><div data-lprog="${l.id}"></div></div><div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">${l.questions ? `<button class="btn alt" data-lwho="${l.id}">Кто прошёл</button>` : ''}<button class="btn alt" data-ldel="${l.id}">Удалить</button></div></div>`).join('')}</div>`
    : emptyState('📖', `Уроков для ${esc(lessonCls)} пока нет`, 'Создайте первый урок в форме выше — он станет «уроком дня» для класса.', '', '')}`;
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
<label>Как ученик отвечает <select class="fld" data-qtype style="max-width:260px"><option value="number">Числом (проверится сам)</option><option value="text">Развёрнутый ответ</option><option value="choice">Выбор из вариантов</option></select></label>
<div data-show="number"><input class="fld" data-qa placeholder="Правильный ответ, например 16 или 0,25" aria-label="Правильный ответ"></div>
<div data-show="text" hidden><p class="meta" style="margin:6px 0">Ученик напишет ответ своими словами, вы увидите его в «Кто прошёл».</p></div>
<div data-show="choice" hidden><p class="meta" style="margin:6px 0">Отметьте кружком правильный вариант.</p><div data-opts></div><button class="btn alt" type="button" data-laddopt style="padding:4px 12px">+ вариант</button></div>`;
  document.getElementById('lqs').appendChild(div);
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
  if (e.target.matches('[data-qtype]')) {
    const block = e.target.closest('[data-q]');
    block.querySelectorAll('[data-show]').forEach(x => x.hidden = x.dataset.show != e.target.value);
  }
  if (e.target.matches('[data-lb]')) document.getElementById('lbankn').textContent = lessonSection.querySelectorAll('[data-lb]:checked').length;
});
lessonSection.addEventListener('click', async e => {
  if (e.target.closest('[data-lessons-back]')) { openLessonId = null; return renderLessons() }
  if (!cur || cur.r != 'teacher') return;
  if (e.target.closest('#laddq')) return addQuestionBlock();
  const addOpt = e.target.closest('[data-laddopt]');
  if (addOpt) return addOption(addOpt.closest('[data-q]'));
  const rmq = e.target.closest('[data-lrmq]');
  if (rmq) return rmq.closest('[data-q]').remove();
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
      ? `<table style="margin-top:8px">${rows.map(x => `<tr><td>${esc(x.student)}</td><td>${x.done ? `<span class="tag" style="background:var(--ok);color:#fff">${score(x)}</span>` : x.answered ? `<span class="tag">отвечено ${x.answered} из ${x.total}</span>` : '<span class="tag" style="background:var(--rose)">не начал</span>'}</td></tr>${x.texts && x.texts.length ? `<tr><td colspan="2">${x.texts.map(t => `<div style="background:var(--bg);border-radius:10px;padding:8px 10px;margin:4px 0"><div class="meta">Задание ${t.idx + 1}: ${esc(t.q)}</div><div style="white-space:pre-wrap;color:var(--ink)">${esc(t.answer)}</div></div>`).join('')}</td></tr>` : ''}`).join('')}</table>`
      : '<p>В классе пока нет учеников.</p>';
    return;
  }
  if (e.target.closest('#lsave')) {
    const fromBank = [...lessonSection.querySelectorAll('[data-lb]:checked')].map(i => { const t = T[+i.dataset.lb]; return { type: 'number', q: t.q, a: t.a, s: t.s || '', tag: t.tag } });
    const own = [...document.querySelectorAll('#lqs [data-q]')].map(b => {
      const type = b.querySelector('[data-qtype]').value, q = b.querySelector('[data-qtext]').value;
      if (type == 'number') return { type, q, a: b.querySelector('[data-qa]').value };
      if (type == 'text') return { type, q };
      // Варианты считаются по порядку без пустых — поправим номер правильного ответа
      const options = [...b.querySelectorAll('[data-opt]')].map(i => i.value);
      const marked = +((b.querySelector('input[type=radio]:checked') || {}).value || 0);
      const kept = options.map((o, i) => [o.trim(), i]).filter(x => x[0]);
      return { type, q, options: kept.map(x => x[0]), correct: Math.max(0, kept.findIndex(x => x[1] == marked)) };
    });
    const body = { cls: lessonCls, title: ltitle.value, day: lday.value, questions: [...fromBank, ...own] };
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
  const t = e.target.closest && e.target.closest('[data-open-lesson]');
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
  const list = (r.ok ? r.topics : []).filter(t => t.summary || t.video);
  if (topicOpen) {
    const t = list.find(x => x.id == topicOpen);
    if (t) return renderStudentTopic(t);
    topicOpen = null;
  }
  theorySection.innerHTML = `<h1>Теория</h1><p style="color:var(--mute)">Темы вашего класса. Выберите тему, чтобы открыть конспект или видеоурок.</p>`
    + (list.length
      ? `<div class="card">${list.map((t, i) => `<div class="list-row go" data-topic="${t.id}" role="button" tabindex="0" style="cursor:pointer"><span class="ni" aria-hidden="true">${i + 1}</span><div class="grow"><b>${esc(t.title)}</b><div class="meta">${[t.summary && '📘 конспект', t.video && '🎬 видеоурок'].filter(Boolean).join(' · ')}</div></div></div>`).join('')}</div>`
      : emptyState('📘', 'Конспектов пока нет', 'Когда учитель добавит конспект или видео по теме, они появятся здесь.', '', ''));
}

// Ученик: тема → островки «Конспект» и «Видеоурок», открыт тот, что выбран
function renderStudentTopic(t) {
  const tile = (key, icon, name, has, hint) => has
    ? `<div class="card tile go${topicPane == key ? ' on' : ''}" data-tpane="${key}" role="button" tabindex="0" aria-pressed="${topicPane == key}"><h3>${icon} ${name}</h3><p>${hint}</p></div>`
    : `<div class="card tile" style="opacity:.6"><h3>${icon} ${name}</h3><p>Учитель ещё не добавил</p></div>`;
  const pane = topicPane == 'summary' && t.summary
    ? `<div class="card" style="margin-top:14px"><h3>📘 Конспект</h3><div style="white-space:pre-wrap;color:var(--ink)">${esc(t.summary)}</div></div>`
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
  const list = r.ok ? r.topics : [];
  if (topicOpen) {
    const t = list.find(x => x.id == topicOpen);
    if (t) return renderTopic(t);
    topicOpen = null;
  }
  theorySection.innerHTML = `<h1>Теория</h1><p style="color:var(--mute)">Темы по программе класса ${esc(lessonCls)}. Нажмите на тему, чтобы добавить конспект и видеоурок.</p>`
    + (myClasses.length > 1 ? `<label>Класс <select class="fld" id="theorysel" style="max-width:200px">${myClasses.map(c => `<option${c == lessonCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>` : '')
    + `<div class="card" style="margin:12px 0"><div class="row" style="gap:8px"><input class="fld" id="tnew" style="margin:0" placeholder="Новая тема, например: Дроби и проценты" aria-label="Название новой темы"><button class="btn" id="tadd">Добавить тему</button></div><p id="terr" style="color:var(--bad);min-height:1.2em;margin:6px 0 0"></p></div>`
    + (list.length
      ? `<div class="card">${list.map((t, i) => `<div class="list-row"><span class="ni" aria-hidden="true">${i + 1}</span><div class="grow go" data-topic="${t.id}" role="button" tabindex="0" style="cursor:pointer"><b>${esc(t.title)}</b><div class="meta">${t.summary ? '📘 конспект есть' : '📘 конспекта нет'} · ${t.video ? '🎬 видео есть' : '🎬 видео нет'}</div></div><div style="display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end"><button class="btn alt" data-tmove="up" data-id="${t.id}" aria-label="Выше" title="Выше" ${i == 0 ? 'disabled' : ''} style="padding:6px 12px">↑</button><button class="btn alt" data-tmove="down" data-id="${t.id}" aria-label="Ниже" title="Ниже" ${i == list.length - 1 ? 'disabled' : ''} style="padding:6px 12px">↓</button><button class="btn alt" data-tdel="${t.id}">Удалить</button></div></div>`).join('')}</div>`
      : emptyState('📘', `Тем для ${esc(lessonCls)} пока нет`, 'Добавьте темы по программе в поле выше — потом к каждой можно прикрепить конспект и видеоурок.', '', ''));
}

function renderTopic(t) {
  const pane = topicPane == 'summary'
    ? `<div class="card" style="margin-top:14px"><h3>📘 Конспект</h3><textarea class="fld" id="tsummary" rows="14" placeholder="Главное по теме: определения, правила, примеры. Ученики увидят конспект в разделе «Теория»." aria-label="Конспект">${esc(t.summary)}</textarea><div class="row"><span id="tmsg" class="meta"></span><button class="btn" id="tsavesum">Сохранить конспект</button></div></div>`
    : topicPane == 'video'
    ? `<div class="card" style="margin-top:14px"><h3>🎬 Видеоурок</h3><p class="meta" style="margin:4px 0 8px">Вставьте ссылку на видео с YouTube, RuTube или VK Видео (или на файл .mp4) — оно появится на сайте плеером.</p><div class="row" style="gap:8px"><input class="fld" id="tvideo" style="margin:0" value="${esc(t.video || '')}" placeholder="https://rutube.ru/video/…" aria-label="Ссылка на видео"><button class="btn" id="tsavevid">Сохранить</button></div><p id="tmsg" class="meta" style="min-height:1.2em"></p>${t.video ? `${t.embed ? '' : '<p class="meta">Этот сайт нельзя показать плеером — ученики откроют видео по ссылке.</p>'}${videoPlayer(t)}<p style="margin-top:10px"><button class="btn alt" id="tdelvid">Убрать видео</button></p>` : ''}</div>`
    : '';
  theorySection.innerHTML = `<div class="row" style="justify-content:flex-start;gap:10px;flex-wrap:wrap"><button class="btn alt" data-topics-back>← Все темы</button><span class="tag">${esc(lessonCls)}</span></div>
<h1 style="margin-top:14px">${esc(t.title)}</h1>
<div class="tiles">
<div class="card tile go${topicPane == 'summary' ? ' on' : ''}" data-tpane="summary" role="button" tabindex="0" aria-pressed="${topicPane == 'summary'}"><h3>📘 Конспект</h3><p>${t.summary ? 'Добавлен — нажмите, чтобы изменить' : 'Ещё не добавлен'}</p></div>
<div class="card tile go${topicPane == 'video' ? ' on' : ''}" data-tpane="video" role="button" tabindex="0" aria-pressed="${topicPane == 'video'}"><h3>🎬 Видеоурок</h3><p>${t.video ? 'Прикреплён — нажмите, чтобы посмотреть' : 'Ещё не прикреплён'}</p></div>
</div>${pane}`;
}

theorySection.addEventListener('change', e => { if (e.target.id == 'theorysel') { lessonCls = e.target.value; topicOpen = null; renderTheory() } });
theorySection.addEventListener('keydown', e => {
  const t = e.target.closest('[data-topic],[data-tpane]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
  if (e.target.id == 'tnew' && e.key == 'Enter') document.getElementById('tadd').click();
});
theorySection.addEventListener('click', async e => {
  if (!cur) return;
  if (cur.r != 'teacher') {  // ученик: выбор темы и островка, без редактирования
    if (e.target.closest('[data-topics-back]')) { topicOpen = null; topicPane = ''; return renderTheory() }
    const op = e.target.closest('[data-topic]');
    if (op) { topicOpen = +op.dataset.topic; topicPane = ''; return renderTheory() }
    const pn = e.target.closest('[data-tpane]');
    if (pn) { topicPane = topicPane == pn.dataset.tpane ? '' : pn.dataset.tpane; return renderTheory() }
    return;
  }
  const msg = text => { const m = document.getElementById('tmsg'); if (m) m.textContent = text };
  if (e.target.closest('[data-topics-back]')) { topicOpen = null; topicPane = ''; return renderTeacherTheory() }
  if (e.target.closest('#tadd')) {
    const r = await api('/api/topics', 'POST', { cls: lessonCls, title: document.getElementById('tnew').value });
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
  hwbank.innerHTML = bankItems().map((t, i) => `<label style="display:flex;gap:10px;align-items:flex-start;margin:8px 0;color:var(--ink)"><input type="checkbox" data-b="${i}" ${on.has(i) || i >= T.length && i == T.length + customT.length - 1 && hwbank.dataset.new ? 'checked' : ''}><span><span class="tag" style="margin-right:6px">${esc(t.tag)}</span>${esc(t.q)}</span></label>`).join('');
  hwbank.dataset.new = '';
}
hwctext.onchange = () => { hwca.hidden = hwctext.checked }; // развёрнутому ответу число не нужно
hwcadd.onclick = () => {
  const q = hwcq.value.trim(), a = hwca.value.trim(), text = hwctext.checked;
  if (!q || (!a && !text)) { hwerr.textContent = 'Для своего задания нужны текст и ответ (или отметка «развёрнутый ответ»).'; return }
  hwerr.textContent = '';
  customT.push({ tag: text ? 'Развёрнутый ответ' : 'Своё', q, a: text ? '' : a, s: '', type: text ? 'text' : 'number' });
  hwcq.value = hwca.value = ''; hwctext.checked = false; hwca.hidden = false; hwbank.dataset.new = '1'; renderBank();
};
renderBank();

// Блок «На проверке» у учителя — над списком заданий
const hwreview = document.createElement('div'); hwreview.id = 'hwreview';
hwlist.before(hwreview);

function hwTaskHTML(h, k, i, t) {
  const num = `${i + 1}. ${esc(k.q)}`;
  const fav = t ? '' : (() => { const key = 'hw:' + h.id + ':' + i, on = favSet.has(key); return ` <button class="fav" data-fav="${key}" aria-pressed="${on}" aria-label="${on ? 'Убрать из избранного' : 'В избранное'}" title="Избранное">${on ? '★' : '☆'}</button>` })();
  let body;
  if (t) {
    body = k.type == 'text'
      ? '<div style="color:var(--mute);font-size:14px;margin-top:4px">Развёрнутый ответ — проверяете вы</div>'
      : `<div style="color:var(--mute);font-size:14px;margin-top:4px">Ответ: ${esc(k.a)}</div>`;
  } else if (k.type == 'text') {
    if (k.status == 'accepted' || k.solved) body = `<p style="margin:6px 0 0"><span class="tag" style="background:var(--ok);color:#fff">Принято учителем</span></p>${k.answer ? `<div class="meta" style="white-space:pre-wrap;margin-top:4px">${esc(k.answer)}</div>` : ''}`;
    else if (k.status == 'pending') body = `<p style="margin:6px 0 0"><span class="tag" style="background:var(--sky)">На проверке у учителя</span></p><div class="meta" style="white-space:pre-wrap;margin-top:4px">${esc(k.answer)}</div>`;
    else body = `${k.status == 'returned' ? `<p style="margin:6px 0 0"><span class="tag" style="background:var(--rose)">Учитель вернул на доработку</span></p><p style="color:var(--ink);margin:4px 0">💬 ${esc(k.comment || '')}</p>` : ''}<textarea class="fld" rows="4" id="a_${h.id}_${i}" placeholder="Ваш развёрнутый ответ" aria-label="Ответ на задание ${i + 1}">${esc(k.answer || '')}</textarea><button class="btn" data-submit="${h.id}:${i}">Отправить на проверку</button><p id="r_${h.id}_${i}" style="margin:6px 0 0"></p>`;
  } else {
    body = k.solved ? '<p style="margin:6px 0 0"><span class="tag" style="background:var(--ok);color:#fff">Решено</span></p>'
      : `<div class="row" style="margin-top:8px"><input type="text" class="fld" style="margin:0" id="a_${h.id}_${i}" placeholder="Ваш ответ" aria-label="Ответ на задание ${i + 1}"><button class="btn" data-chk="${h.id}:${i}">Проверить</button></div><p id="r_${h.id}_${i}" style="margin:6px 0 0"></p>`;
  }
  return `<div style="border-top:1px solid var(--line);padding:10px 0"><div style="color:var(--ink)" id="t_${h.id}_${i}">${num}${fav}</div>${body}</div>`;
}

function hwCardHTML(h, t) {
  const head = `<div class="row"><h3 style="margin:0">${esc(h.title)}</h3>${t ? `<div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end"><button class="btn alt" data-edit="${h.id}">Изменить</button><button class="btn alt" data-del="${h.id}" aria-label="Удалить задание">Удалить</button></div>` : ''}</div>`;
  const who = t && h.for_student ? `<p><span class="tag" style="background:var(--sky)">👤 Только для: ${esc(h.for_student.name)}</span></p>` : (!t && h.personal ? '<p><span class="tag" style="background:var(--sky)">👤 Задание лично для вас</span></p>' : '');
  const link = h.link ? `<p><a class="btn alt" href="${esc(h.link)}" target="_blank" rel="noopener noreferrer">📎 Материал к заданию</a></p>` : '';
  return `<div class="card" style="margin-bottom:12px" data-hwcard="${h.id}">${head}${who}${h.text ? `<p style="white-space:pre-wrap;color:var(--ink)">${esc(h.text)}</p>` : ''}${link}${h.tasks.map((k, i) => hwTaskHTML(h, k, i, t)).join('')}<span class="tag">${h.due ? 'Сдать до ' + fmtD(h.due) : 'Без срока'}</span>${h.extended ? ` <span class="tag" style="background:var(--sky)">${h.extended == 'gift' ? 'срок продлён за баллы' : 'срок продлил учитель'}</span>` : ''}<div data-editbox></div></div>`;
}

let hwCache = [];
async function renderHW() {
  if (!cur) return;
  const t = cur.r == 'teacher';
  if (t && !curCls) { hwreview.innerHTML = ''; hwlist.innerHTML = emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь появятся данные ваших классов.', 'Добавить класс', 'students'); hwprog.innerHTML = ''; return }
  const r = await api('/api/homework' + (t ? '?cls=' + encodeURIComponent(curCls) : ''));
  if (!r.ok) { hwlist.innerHTML = `<div class="card"><p>${esc(r.error)}</p></div>`; return }
  const l = hwCache = r.homework;
  hwlist.innerHTML = l.length ? l.map(h => hwCardHTML(h, t)).join('')
    : (t ? emptyState('📚', 'Для класса ' + esc(curCls) + ' заданий пока нет', 'Выдайте первое задание в форме выше: из банка заданий или своё.', '', '')
         : emptyState('📭', 'Домашних заданий пока нет', 'Когда учитель выдаст задание, оно появится здесь. А пока можно потренироваться.', 'Перейти в «Практику»', 'practice'));
  if (t) { renderProgress(l); renderReviewQueue(); fillWhoSelect() }
}

// «Кому»: всему классу или одному ученику
async function fillWhoSelect() {
  const st = await api('/api/students');
  const studs = (st.ok ? st.students : []).filter(x => x.cls == hwsel.value);
  const keep = hwwho.value;
  hwwho.innerHTML = '<option value="">Всему классу</option>' + studs.map(x => `<option value="${x.id}">${esc(x.surname + ' ' + x.name)}</option>`).join('');
  if ([...hwwho.options].some(o => o.value == keep)) hwwho.value = keep;
}

// Ответы на проверку
async function renderReviewQueue() {
  const r = await api('/api/submissions?cls=' + encodeURIComponent(curCls));
  const items = r.ok ? r.items : [];
  hwreview.innerHTML = items.length
    ? `<div class="card" style="margin-bottom:14px;border-color:var(--sage)"><h3>📝 На проверке: ${items.length}</h3>${items.map(x => `<div class="list-row" data-sub="${x.student_id}:${x.hw_id}:${x.idx}"><span class="ni" aria-hidden="true">🧑‍🎓</span><div class="grow"><b>${esc(x.student)}</b> · «${esc(x.title)}», задание ${x.idx + 1}<div class="meta">${esc(x.q)}</div><div style="white-space:pre-wrap;color:var(--ink);background:var(--bg);border-radius:10px;padding:8px 10px;margin:6px 0">${esc(x.answer)}</div><div class="meta">Отправлено ${fmtTime(x.submitted_at)}</div><div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px"><button class="btn" data-accept>Принять</button><button class="btn alt" data-return>Вернуть на доработку</button></div></div></div>`).join('')}</div>`
    : '';
}
hwreview.addEventListener('click', async e => {
  const row = e.target.closest('[data-sub]');
  if (!row) return;
  const [student_id, hw_id, idx] = row.dataset.sub.split(':').map(Number);
  let body;
  if (e.target.closest('[data-accept]')) body = { student_id, hw_id, idx, accept: true };
  else if (e.target.closest('[data-return]')) {
    const comment = prompt('Что нужно исправить? Ученик увидит этот комментарий.');
    if (!comment) return;
    body = { student_id, hw_id, idx, accept: false, comment };
  } else return;
  const r = await api('/api/submissions/review', 'POST', body);
  if (!r.ok) { alert(r.error); return }
  renderHW();
});

async function renderProgress(hl) {
  hl = hl.filter(h => h.tasks.length);
  if (!hl.length) { hwprog.innerHTML = ''; return }
  const r = await api('/api/progress?cls=' + encodeURIComponent(curCls));
  const sl = r.ok ? r.students : [];
  hwprog.innerHTML = `<h2 style="margin-top:24px">Выполнение, ${esc(curCls)}</h2><p style="color:var(--mute);margin-top:0">Решено заданий из выданных каждым учеником.</p><div class="card" style="overflow-x:auto">` + (sl.length ? `<table><tr><th>Ученик</th>${hl.map(h => `<th>${esc(h.title)}</th>`).join('')}<th>Всего</th></tr>` + sl.map(u => {
    let d = 0, n = 0;
    const cells = hl.map(h => {
      if (h.for_student && h.for_student.name != u.surname + ' ' + u.name) return '<td style="color:var(--mute)">—</td>'; // личное ДЗ другого ученика
      const k = h.tasks.filter((_, i) => u.done.includes(h.id + '_' + i)).length; d += k; n += h.tasks.length;
      return `<td><span class="tag" style="background:${k == h.tasks.length ? 'var(--ok);color:#fff' : k ? 'var(--sand)' : 'var(--rose)'}">${k}/${h.tasks.length}</span></td>`;
    }).join('');
    return `<tr><td>${esc(u.surname + ' ' + u.name)}</td>${cells}<td><b>${n ? Math.round(d / n * 100) + '%' : '—'}</b></td></tr>`;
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
  const tasks = [...hwbank.querySelectorAll('input:checked')].map(i => { const k = items[+i.dataset.b]; return { q: k.q, a: k.a, s: k.s, type: k.type } });
  hwadd.disabled = true;
  const r = await api('/api/homework', 'POST', { cls: hwsel.value, title: hwt.value.trim(), text: hwx.value.trim(), due: hwd.value, student_id: hwwho.value ? +hwwho.value : null, tasks });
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
    const r = await api('/api/homework/submit', 'POST', { hw_id: +id, idx: +i, answer });
    sb.disabled = false;
    if (!r.ok) { document.getElementById(`r_${id}_${i}`).textContent = r.error; return }
    return renderHW();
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
const ICONS = { home: '🏠', lesson: '📖', rating: '🏆', review: '🔁', theory: '📘', practice: '🎯', courses: '🎓',
  homework: '📚', chat: '💬', motivation: '🔥', gifts: '🎁', favs: '⭐', settings: '⚙️', profile: '👤', students: '👥' };

// ---------- Нижняя панель на телефоне: 5 главных разделов ----------
const tabbar = document.createElement('div'); // не <nav>: иначе на неё подействуют стили бокового меню
tabbar.id = 'tabbar';
tabbar.setAttribute('role', 'navigation');
tabbar.setAttribute('aria-label', 'Главные разделы');
document.body.appendChild(tabbar);
function buildTabbar(role) {
  const tabs = role == 'teacher'
    ? [['home', 'Главная'], ['students', 'Ученики'], ['homework', 'ДЗ'], ['chat', 'Чат'], ['profile', 'Профиль']]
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
    ? r.deadlines.map(d => `<div class="list-row go" data-go="homework" role="button" tabindex="0"><span class="ni" aria-hidden="true">📚</span><div class="grow"><b>${esc(d.title)}</b>${d.extended ? ' <span class="tag" style="background:var(--sky)">продлено</span>' : ''}<div class="meta">${dueText(d)}${d.total ? ` · решено ${d.solved} из ${d.total}` : ''}</div>${d.total ? `<div class="bar" style="margin:6px 0 0"><i style="width:${Math.round(d.solved / d.total * 100)}%"></i></div>` : ''}</div></div>`).join('')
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
<div class="card go" data-go="homework"><h3>📚 Домашнее задание</h3><p>${r.pending ? 'Ответов на проверке: ' + r.pending : 'Выдать задание и посмотреть, кто решил'}</p>${r.pending ? `<span class="tag" style="background:var(--sage-d);color:var(--card)">📝 ${r.pending}</span>` : ''}</div>
<div class="card go" data-go="chat"><h3>💬 Чат с учениками</h3><p>${r.unread ? 'Непрочитанных сообщений: ' + r.unread : 'Новых сообщений нет'}</p>${r.unread ? unreadTag(r.unread) : ''}</div>
<div class="card go" data-go="review"><h3>🔁 Ошибки класса</h3><p>Что разобрать на уроке</p></div>
<div class="card go" data-go="lesson"><h3>📖 Уроки</h3><p>Создать урок и посмотреть, кто прошёл</p></div>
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
