// classes.js — Учитель: классы, рейтинг и страница класса.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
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
