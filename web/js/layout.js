// layout.js — Меню, иконки, нижняя панель на телефоне, пустые состояния, главные страницы.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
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
  homework: '📚', chat: '💬', motivation: '🔥', gifts: '🎁', favs: '⭐', settings: '⚙️', profile: '👤', students: '👥', calendar: '📅' };

// ---------- Нижняя панель на телефоне: 5 главных разделов ----------
const tabbar = document.createElement('div'); // не <nav>: иначе на неё подействуют стили бокового меню
tabbar.id = 'tabbar';
tabbar.setAttribute('role', 'navigation');
tabbar.setAttribute('aria-label', 'Главные разделы');
document.body.appendChild(tabbar);
function buildTabbar(role) {
  const tabs = role == 'parent' ? [['home', 'Ребёнок'], ['calendar', 'Календарь'], ['settings', 'Настройки'], ['profile', 'Профиль']]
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
  hello.innerHTML = 'Добрый день, ' + esc(u.name) + (u.emoji ? ` <span class="no-icons">${esc(u.emoji)}</span>` : '');
  hsub.textContent = parts.length ? parts.join(' · ').replace(/^./, c => c.toUpperCase()) + '.' : 'Все задания решены — можно потренироваться в «Практике».';

  const deadlines = r.deadlines.length
    ? r.deadlines.map(d => `<div class="list-row go" data-go="homework" data-deadline="${d.id}" role="button" tabindex="0"><span class="ni" aria-hidden="true">📚</span><div class="grow">${subjTag(d.subject)} <b>${esc(d.title)}</b>${d.extended ? ' <span class="tag" style="background:var(--sky)">продлено</span>' : ''}<div class="meta">${dueText(d)}${d.total ? (d.returned ? ` · вернули на доработку: ${d.returned}` : d.solved >= d.total ? ' · осталось нажать «Завершить»' : ` · ответов: ${d.solved} из ${d.total}`) : ''}</div>${d.total ? `<div class="bar" style="margin:6px 0 0"><i style="width:${Math.round(d.solved / d.total * 100)}%"></i></div>` : ''}</div></div>`).join('')
      + (r.deadlines_total > r.deadlines.length ? `<p style="margin-top:8px">И ещё ${r.deadlines_total - r.deadlines.length} — в разделе «Домашнее задание».</p>` : '')
    : `<div class="empty" style="padding:12px"><div class="ei" aria-hidden="true">🎉</div><h3>Все задания решены</h3><p>Новые задания появятся, когда учитель их выдаст.</p><button class="btn alt" data-go="practice">Потренироваться в «Практике»</button></div>`;
  const events = r.events.length
    ? r.events.map(e => e.kind == 'points'
      ? `<div class="list-row"><span class="ni" aria-hidden="true">${e.delta > 0 || e.bonus > 0 ? '⭐' : '🎁'}</span><div class="grow">${esc(e.text)}<div class="meta">${fmtTime(e.at)}</div></div>${sumHTML(e)}</div>`
      : `<div class="list-row go" data-teacher-open="${e.teacher_id}" data-name="${esc(e.from)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">💬</span><div class="grow"><b>${esc(e.from)}</b>${e.unread ? ' <span class="tag" style="background:var(--sage-d);color:var(--card)">новое</span>' : ''}<div style="white-space:pre-wrap">${esc(e.text)}</div><div class="meta">${fmtTime(e.at)}</div></div></div>`).join('')
    : '<p>Здесь появятся начисления баллов и ответы учителей.</p>';
  const pct = Math.min(100, Math.round(m.week_done / m.week_goal * 100));
  hgrid.className = '';
  hgrid.innerHTML = `<div class="dash-stack">
<div class="card"><h3>📅 Ближайшие дедлайны</h3>${deadlines}</div>
<div class="tiles">
<div class="card tile go" data-go="gifts"><h3>🎁 Бонусы</h3><div class="big">${r.bonus}</div><p>Потратить в «Подарочках»<br>⭐ Баллы для рейтинга: <b style="color:var(--ink)">${r.pts}</b></p></div>
<div class="card tile go" data-go="rating"><h3>🏆 Рейтинг</h3><div class="big">${r.place || '—'}</div><p>место из ${r.class_size} в ${esc(r.cls)}</p></div>
<div class="card tile go" data-go="motivation"><h3>🔥 Неделя</h3><div class="big">${Math.min(m.week_done, m.week_goal)}/${m.week_goal}</div><div class="bar" style="margin:6px 0"><i style="width:${pct}%"></i></div><p>${m.streak ? 'серия ' + daysWord(m.streak) : 'начни серию сегодня'}</p></div>
<div class="card tile go" data-go="review"><h3>🔁 Ошибки</h3><div class="big">${r.review}</div><p>${r.review ? 'на повтор' : 'исправлять нечего'}</p></div>
${r.unread ? `<div class="card tile go" data-go="chat"><h3>💬 Чат</h3><div class="big">${r.unread}</div><p>${plural(r.unread, 'новый ответ', 'новых ответа', 'новых ответов')} учителя</p></div>` : ''}
${r.lesson ? `<div class="card tile go" data-open-lesson="${r.lesson.id}" role="button" tabindex="0"><h3>📖 Урок дня</h3><p>${esc(r.lesson.title)}</p>${r.lesson.status && r.lesson.status.done ? `<span class="tag" style="background:var(--ok);color:#fff">пройден · ${ptsText(r.lesson.status.points)} из ${r.lesson.status.max}</span>` : ''}</div>` : `<div class="card tile go" data-go="lesson"><h3>📖 Уроки</h3><p>Новых уроков пока нет</p></div>`}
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
