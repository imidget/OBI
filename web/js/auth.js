// auth.js — Вход, регистрация, подсказки предметов учителя, выход.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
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
// Оценка 2–5 кружком; ✎ — поставил учитель (иначе — автоматически по проценту)
const gradeBadge = (g, manual, big) => g ? `<span class="grade g${g}${big ? ' big' : ''}" title="${manual ? 'Оценку поставил учитель' : 'Оценка по проценту выполнения'}" aria-label="Оценка ${g}${manual ? ', поставил учитель' : ''}">${g}${manual ? '<sup aria-hidden="true">✎</sup>' : ''}</span>` : '';
const fmtAvg = a => a == null ? '—' : String(a).replace('.', ',');

function fields() {
  if (role === 'student') return [['surname', 'Фамилия', 'text'], ['name', 'Имя', 'text'], ['cls', 'Класс (например, 9Б)', 'text'], ...(mode === 'reg' ? [['code', 'Код класса (его даёт учитель)', 'text']] : []), ['pw', 'Пароль', 'password']];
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
    bellRefresh();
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
  bellRefresh();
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
  const waiting = (c.pending || []).map(cls => `<div class="card" data-waitcls style="position:relative;border-style:dashed"><h3>${esc(cls)}</h3><p>⏳ Ждёт подтверждения администратора</p><button type="button" data-rmwait="${esc(cls)}" aria-label="Отменить заявку на ${esc(cls)}" title="Отменить заявку" style="position:absolute;top:10px;right:10px;border:0;background:none;color:var(--mute);font-size:18px;cursor:pointer;padding:2px 6px">✕</button></div>`).join('');
  const count = cls => all.filter(x => x.cls == cls).length;
  const tiles = myClasses.map(cls => `<div class="card go" tabindex="0" role="button" data-studcls="${esc(cls)}" style="position:relative;${cls == studCls ? 'border-color:var(--sage-d);box-shadow:0 0 0 1px var(--sage-d)' : ''}"><h3>${esc(cls)}</h3><p>Учеников: ${count(cls)}</p><button type="button" data-rmcls="${esc(cls)}" aria-label="Убрать класс ${esc(cls)}" title="Убрать класс" style="position:absolute;top:10px;right:10px;border:0;background:none;color:var(--mute);font-size:18px;cursor:pointer;padding:2px 6px">✕</button></div>`).join('');
  const addCard = `<div class="card"><h3>Добавить класс</h3><div class="row" style="justify-content:flex-start;flex-wrap:wrap;gap:8px;margin-top:8px"><select id="addnum" class="fld" style="width:auto;margin:0" aria-label="Цифра класса">${Array.from({ length: 11 }, (_, i) => `<option${i + 1 == 10 ? ' selected' : ''}>${i + 1}</option>`).join('')}</select><select id="addlet" class="fld" style="width:auto;margin:0" aria-label="Буква класса">${LETTERS.map(l => `<option>${l}</option>`).join('')}</select><button class="btn" id="addcls" type="button">Добавить</button></div><p id="addclserr" style="color:var(--bad);min-height:1.2em"></p></div>`;
  const list = all.filter(x => x.cls == studCls);
  const table = !studCls
    ? waiting ? '<p>Ученики появятся здесь, когда администратор подтвердит класс. Мы пришлём уведомление в колокольчик.</p>'
    : '<p>Добавьте классы, которые вы ведёте, в карточке выше. Когда администратор их подтвердит, здесь появятся ученики.</p>'
    : list.length
      ? '<table><tr><th>Фамилия</th><th>Имя</th><th></th></tr>' + list.map(x => `<tr><td>${esc(x.surname)}</td><td>${esc(x.name)}</td><td><div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end"><button class="btn alt" data-points="${x.id}" data-who="${esc(x.surname + ' ' + x.name + ', ' + x.cls)}" >Баллы</button><button class="btn alt" data-write="${x.id}" data-who="${esc(x.surname + ' ' + x.name + ', ' + x.cls)}" >Написать</button><button class="btn alt" data-reset="${x.id}" data-who="${esc(x.surname + ' ' + x.name + ', ' + x.cls)}">Сбросить пароль</button></div></td></tr>`).join('') + '</table>'
      : `<p>В классе ${esc(studCls)} пока нет зарегистрированных учеников. Сообщите им код класса или загрузите список из Excel.</p>`;
  slist.className = '';   // раньше это была одна карточка-список
  slist.innerHTML = `<p style="color:var(--mute);margin-top:0">Ваши классы. Нажмите на класс, чтобы увидеть его учеников.</p><div class="grid">${tiles}${waiting}${addCard}</div>`
    + (studCls ? `<h2 style="margin-top:24px">Ученики ${esc(studCls)}</h2>` : '')
    + (studCls ? '<div id="rosterbox"></div>' : '')
    + `<div id="resetbox"></div><div class="card" style="overflow-x:auto;margin-top:12px">${table}</div>`;
  await drawRoster();   // код класса и список из Excel — roster.js
}

// Классы в выпадающих списках рейтинга и ДЗ
function fillClassSelects() {
  if (!myClasses.includes(curCls)) curCls = myClasses[0] || '';
  [rsel, hwsel].forEach(el => el.innerHTML = myClasses.map(c => `<option>${esc(c)}</option>`).join(''));
}

// Клики в «Учениках»: выбрать класс, убрать класс, добавить класс
slist.addEventListener('click', async e => {
  const rw = e.target.closest('[data-rmwait]');
  if (rw) { await api('/api/classes', 'DELETE', { cls: rw.dataset.rmwait }); return renderStudents() }
  const rm = e.target.closest('[data-rmcls]');
  if (rm) {
    const c = rm.dataset.rmcls;
    if (!confirm(`Убрать класс ${c} из ваших? Задания класса останутся, но вы перестанете видеть его учеников и сообщения. Чтобы вернуть класс, снова понадобится подтверждение администратора.`)) return;
    await api('/api/classes', 'DELETE', { cls: c });
    if (studCls == c) studCls = '';
    renderStudents();
    return;
  }
  if (e.target.closest('#addcls')) {
    const r = await api('/api/classes', 'POST', { cls: addnum.value + addlet.value });
    if (!r.ok) { addclserr.textContent = r.error; return }
    if (r.classes.includes(r.cls)) studCls = r.cls;   // иначе класс ждёт подтверждения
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

// Учитель меняет баллы и бонусы ученику (например, исправляет ошибку проверки). Причина попадёт в историю ученика.
slist.addEventListener('click', async e => {
  const b = e.target.closest('[data-points]');
  if (!b) return;
  const n = prompt(`Сколько БАЛЛОВ (рейтинг) начислить ученику ${b.dataset.who}?\nЧтобы списать, укажите число с минусом, например -10. Если баллы не меняются — 0.`, '0');
  if (n === null) return;
  const m = prompt('Сколько БОНУСОВ (для «Подарочков») начислить?\nЕсли бонусы не меняются — 0.', n);
  if (m === null) return;
  const whole = /^\s*[-−+]?\d+\s*$/, num = x => parseInt(x.replace('−', '-'), 10);
  if (!whole.test(n) || !whole.test(m) || (!num(n) && !num(m))) { alert('Нужны целые числа, и хотя бы одно — не ноль.'); return }
  const delta = num(n), bonus = num(m);
  const reason = prompt('Причина (ученик увидит её в истории):');
  if (reason === null) return;
  const r = await api('/api/students/' + b.dataset.points + '/points', 'POST', { delta, bonus, reason });
  const box = document.getElementById('resetbox');
  box.innerHTML = `<div class="card" style="margin-bottom:14px"><p style="margin:0;color:${r.ok ? 'var(--ink)' : 'var(--bad)'}">${r.ok ? `Готово: ${[delta && (delta > 0 ? '+' : '') + ptsText(delta), bonus && (bonus > 0 ? '+' : '') + bonusText(bonus)].filter(Boolean).join(', ')} — ${esc(b.dataset.who)}.` : esc(r.error)}</p></div>`;
});

// Учитель нажал «Написать» в списке учеников — открываем переписку с ним
slist.addEventListener('click', e => {
  const b = e.target.closest('[data-write]');
  if (b) { chatStudent = { id: +b.dataset.write, who: b.dataset.who, cls: studCls }; chatClass = studCls; chatKeep = true; go('chat') }
});
