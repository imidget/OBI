// student.js — Смена пароля; ученик: профиль, рейтинг, избранное, работа над ошибками, мотивация.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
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
  rosterReset(); slist.innerHTML = '';   // пароли из загруженного списка не остаются на странице
  bellClose(); bellBadge(0); bellList.innerHTML = '';
  mySettings = null; applyTheme('light'); setbox.innerHTML = ''; parentChild = null; ['pkids', 'pparents'].forEach(id => { const el = document.getElementById(id); if (el) el.remove() });
  setNav(false);
  chatStudent = null; chatTeacher = null; chatClass = ''; chatLastId = 0; msgs.innerHTML = ''; chatPicker.innerHTML = ''; myClasses = []; curCls = ''; studCls = ''; giftCls = ''; document.getElementById('gradebook').innerHTML = '';
  giftsSection.innerHTML = ''; pcard.innerHTML = ''; reviewSection.innerHTML = ''; favsSection.innerHTML = ''; motivationSection.innerHTML = '';
  favSet = new Set(); calCls = ''; calChild = ''; calMonth = ''; calDay = ''; document.getElementById('calendar').innerHTML = ''; reviewCls = ''; lessonCls = ''; teachSubj = null; stLessonSubj = null; stTheorySubj = null; openLessonId = null; topicOpen = null; topicPane = ''; lessonSection.innerHTML = ''; theorySection.innerHTML = ''; // данные прошлого пользователя не остаются на странице // чужая переписка не остаётся на экране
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
  pcard.innerHTML = `<div class="row" style="justify-content:flex-start">${avatarHTML(u, 64)}<div><h3 style="margin:0">${esc(u.surname + ' ' + u.name)} <span class="no-icons">${esc(u.emoji || '')}</span></h3><span style="color:var(--mute)">Класс ${esc(u.cls)}</span></div></div><p>Верно решено заданий ДЗ: <b>${solved}</b><br>Баллы (рейтинг): <b>${pts}</b><br>Бонусы (для «Подарочков»): <b>${u.bonus || 0}</b><br>Место в классе: <b>${place}</b></p><div id="pextras"></div>`;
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
    : `<div style="${box};background:var(--sky);display:grid;place-items:center;font:600 ${Math.round(size * .38)}px var(--serif);color:var(--ink)">${esc((u.name || '?')[0].toUpperCase())}</div>`;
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
  html += `<h3 style="margin:18px 0 6px">История баллов и бонусов</h3>` + (list.length
    ? `<table>${list.map(x => `<tr><td>${esc(x.reason)}<div class="meta">${fmtTime(x.created)}</div></td><td style="text-align:right">${sumHTML(x)}</td></tr>`).join('')}</table>`
    : '<p>Пока пусто: баллы и бонусы появятся, когда вы решите задания урока или ДЗ.</p>');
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
  const inHW = f => `<div class="card"><div class="row"><h3 style="margin:0">${esc(f.title)}</h3><button class="fav" data-fav="hw:${f.hw_id}:${f.idx}" aria-label="Убрать из избранного" title="Избранное">★</button></div><p style="color:var(--ink);white-space:pre-wrap;margin:8px 0">${mathText(f.q)}</p>${taskImg(f.img)}<button class="btn alt" data-open="hw:${f.hw_id}:${f.idx}">Открыть в домашнем задании</button></div>`;
  favsSection.innerHTML = `<h1>Избранное</h1><p style="color:var(--mute)">Отмечайте задания звёздочкой ☆ в «Практике» и «Домашнем задании» — они соберутся здесь, и их можно решать сколько угодно раз. После трёх ошибок появится подсказка, после пяти — решение.</p>` + (items.length
    ? `<div class="grid">${items.map(f => 'mistakes' in f ? tryCardHTML(f) : inHW(f)).join('')}</div>`
    : emptyState('⭐', 'В избранном пока пусто', 'Нажмите ☆ рядом с заданием в «Практике» или «Домашнем задании» — оно появится здесь.', 'Перейти в «Практику»', 'practice'));
  fillTryHelp(favsSection, items.filter(f => 'mistakes' in f));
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
  reviewSection.innerHTML = `<h1>Работа над ошибками</h1><p style="color:var(--mute)">Задачи, где была хотя бы одна ошибка. Решать можно сколько угодно: после трёх ошибок появится подсказка, после пяти — решение. Когда решите верно, задача уйдёт из списка.</p>` + (items.length
    ? `<div class="grid">${items.map(tryCardHTML).join('')}</div>`
    : emptyState('✅', 'Исправлять нечего', 'Все задания, где были ошибки, уже решены верно. Так держать!', 'Потренироваться в «Практике»', 'practice'));
  fillTryHelp(reviewSection, items);
}
reviewSection.addEventListener('change', e => { if (e.target.id == 'reviewsel') { reviewCls = e.target.value; renderReview() } });

// ---------- Мотивация ----------
const motivationSection = document.getElementById('motivation');
async function renderMotivation() {
  const r = await api('/api/motivation');
  if (!r.ok) return;
  const pct = Math.min(100, Math.round(r.week_done / r.week_goal * 100));
  motivationSection.innerHTML = `<h1>Мотивация</h1><div class="grid">
<div class="card"><h3>Серия занятий</h3><p style="font:600 32px var(--serif);color:var(--ink);margin:6px 0">${r.streak}</p><p>${r.streak ? plural(r.streak, 'день', 'дня', 'дней') + ' подряд — ' + (r.today_done ? 'сегодня уже засчитано' : 'реши задание сегодня, чтобы не прервать серию') : 'Реши хотя бы одно задание, чтобы начать серию'}</p></div>
<div class="card"><h3>Цель недели</h3><p>Верно решить ${r.week_goal} заданий (ДЗ и практика). Сделано: ${Math.min(r.week_done, r.week_goal)} из ${r.week_goal}.</p><div class="bar"><i style="width:${pct}%"></i></div>${r.week_done >= r.week_goal ? '<span class="tag" style="background:var(--ok);color:#fff">Цель выполнена!</span>' : ''}</div>
<div class="card"><h3>Всего решено заданий ДЗ</h3><p style="font:600 32px var(--serif);color:var(--ink);margin:6px 0">${r.total_hw}</p></div>
<div class="card"><h3>Мысль дня</h3><p>${esc(r.thought)}</p></div></div>`;
}
