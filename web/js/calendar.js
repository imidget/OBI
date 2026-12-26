// calendar.js — Календарь: сроки ДЗ и уроки на месяц.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
// ---------- Календарь: сроки ДЗ и уроки на месяц ----------
// Ученик и родитель видят сроки ДЗ (с продлением) и уроки; учитель — ДЗ и уроки своих классов.
// Нажатие на день показывает список под календарём, нажатие на задание открывает его.
let calMonth = '', calDay = '', calCls = '', calChild = '', calData = null;
const MONTHS = ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'];
const MONTHS_GEN = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
const WEEKDAYS = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
const WEEKDAYS_FULL = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'];

function calShift(month, n) {
  const [y, m] = month.split('-').map(Number);
  const d = new Date(y, m - 1 + n, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}
// Состояние задания: цвет метки и короткий текст
function calState(e) {
  if (e.kind == 'lesson') return { cls: 'lesson', text: 'урок' };
  if (cur.r == 'teacher') {
    const all = e.students && e.done == e.students;
    return { cls: all ? 'done' : e.day < calData.today ? 'late' : 'hw',
      text: `сделали ${e.done} из ${e.students}${e.pending ? ` · 📝 ждут проверки: ${e.pending}` : ''}` };
  }
  if (e.status == 'done' || e.status == 'done_late') return { cls: 'done', text: e.status == 'done_late' ? 'сделано с опозданием' : 'сделано' };
  if (e.status == 'missed') return { cls: 'late', text: `просрочено · не завершено, ответов: ${e.answered} из ${e.total}` };
  if (e.status == 'pending') return { cls: 'hw', text: 'ответ на проверке' };
  if (!e.total) return { cls: 'hw', text: e.day < calData.today ? 'срок прошёл' : 'без заданий на сайте' };
  if (e.finished) return { cls: 'hw', text: 'вернули на доработку' };
  return { cls: 'hw', text: `ответов: ${e.answered} из ${e.total}` };
}
function calEventRow(e) {
  const st = calState(e);
  const icon = e.kind == 'lesson' ? '📖' : '📚';
  const clsTag = e.cls ? `<span class="tag">${esc(e.cls)}</span> ` : '';
  const who = e.for_student ? ` · лично: ${esc(e.for_student)}` : e.personal ? ' · лично вам' : '';
  const ext = e.extended ? ' · <span class="tag" style="background:var(--sky)">продлено</span>' : '';
  const grade = e.grade ? ' ' + gradeBadge(e.grade) : '';
  const open = cur.r == 'parent' ? '' : e.kind == 'lesson'
    ? ` data-open-lesson="${e.id}"${e.cls ? ` data-lesson-cls="${esc(e.cls)}"` : ''} role="button" tabindex="0"`
    : ` data-calhw="${e.id}" data-calcls="${esc(e.cls || '')}" data-calsubj="${esc(e.subject || '')}" role="button" tabindex="0"`;
  return `<div class="list-row${open ? ' go' : ''}"${open}><span class="ni" aria-hidden="true">${icon}</span><div class="grow">${clsTag}${subjTag(e.subject)} <b>${esc(e.title)}</b>${grade}<div class="meta"><span class="cal-dot ${st.cls}" aria-hidden="true"></span>${e.kind == 'lesson' ? 'урок' : 'срок сдачи'} · ${st.text}${who}${ext}</div></div></div>`;
}
function calDayTitle(day) {
  const d = new Date(day + 'T12:00');
  const rel = day == calData.today ? 'Сегодня, ' : '';
  return `${rel}${d.getDate()} ${MONTHS_GEN[d.getMonth()]}, ${WEEKDAYS_FULL[(d.getDay() + 6) % 7]}`;
}
async function renderCalendar() {
  const sec = document.getElementById('calendar');
  if (!cur) return;
  if (!calData) sec.innerHTML = '<h1>Календарь</h1><p class="meta">Загружаем…</p>';
  const q = new URLSearchParams();
  if (calMonth) q.set('month', calMonth);
  if (calCls) q.set('cls', calCls);
  if (calChild) q.set('child', calChild);
  const r = await api('/api/calendar?' + q);
  if (!r.ok) {
    sec.innerHTML = '<h1>Календарь</h1>' + (cur.r == 'parent'
      ? emptyState('👨‍👩‍👧', 'Ребёнок ещё не привязан', esc(r.error || ''), 'На страницу ребёнка', 'home')
      : `<div class="card"><p>${esc(r.error || 'Не получилось загрузить календарь.')}</p></div>`);
    return;
  }
  calData = r; calMonth = r.month;
  if (!calDay || calDay.slice(0, 7) != r.month) {
    calDay = r.today.slice(0, 7) == r.month ? r.today : (Object.keys(r.days).sort()[0] || r.month + '-01');
  }
  const [y, m] = r.month.split('-').map(Number);
  const first = new Date(y, m - 1, 1), daysIn = new Date(y, m, 0).getDate();
  const lead = (first.getDay() + 6) % 7;
  let cells = '';
  for (let i = 0; i < lead; i++) cells += '<div class="cal-cell empty" aria-hidden="true"></div>';
  for (let d = 1; d <= daysIn; d++) {
    const day = `${r.month}-${String(d).padStart(2, '0')}`;
    const evs = r.days[day] || [];
    const chips = evs.slice(0, 3).map(e => `<span class="cal-ev ${calState(e).cls}">${e.kind == 'lesson' ? '📖 ' : ''}${e.cls ? esc(e.cls) + ' · ' : ''}${esc(e.title)}</span>`).join('')
      + (evs.length > 3 ? `<span class="cal-more">ещё ${evs.length - 3}</span>` : '');
    const dots = evs.slice(0, 4).map(e => `<span class="cal-dot ${calState(e).cls}"></span>`).join('');
    const label = `${d} ${MONTHS_GEN[m - 1]}${evs.length ? ': ' + evs.map(e => (e.kind == 'lesson' ? 'урок ' : 'срок ДЗ ') + e.title).join(', ') : ''}`;
    const wd = (lead + d - 1) % 7;
    cells += `<button type="button" class="cal-cell${day == r.today ? ' today' : ''}${day == calDay ? ' sel' : ''}${wd >= 5 ? ' wknd' : ''}${day < r.today ? ' past' : ''}" data-calday="${day}" aria-label="${esc(label)}" aria-pressed="${day == calDay}"><span class="cal-num">${d}</span><span class="cal-chips">${chips}</span><span class="cal-dots">${dots}</span></button>`;
  }
  const evs = r.days[calDay] || [];
  const total = Object.values(r.days).flat().filter(e => e.kind == 'hw').length;
  const icsQ = new URLSearchParams(); if (calCls) icsQ.set('cls', calCls); if (calChild) icsQ.set('child', calChild);
  const kids = r.children && r.children.length > 1
    ? `<label>Ребёнок <select class="fld" id="calchild" style="max-width:220px">${r.children.map(c => `<option value="${c.id}"${c.id == r.child ? ' selected' : ''}>${esc(c.surname + ' ' + c.name)}, ${esc(c.cls)}</option>`).join('')}</select></label>` : '';
  const classes = r.classes ? `<label>Класс <select class="fld" id="calcls" style="max-width:180px"><option value="">Все классы</option>${r.classes.map(c => `<option${c == r.cls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>` : '';
  sec.innerHTML = `<h1>Календарь</h1>
<p style="color:var(--mute)">${cur.r == 'teacher' ? 'Сроки ДЗ и уроки ваших классов. Нажмите на день, чтобы увидеть, кто сделал задание.' : cur.r == 'parent' ? 'Сроки домашних заданий и уроки ребёнка.' : 'Когда сдавать домашние задания и когда были уроки. Нажмите на день, чтобы увидеть задания.'}</p>
${kids || classes ? `<div class="row" style="justify-content:flex-start;flex-wrap:wrap;gap:12px;margin-bottom:12px">${kids}${classes}</div>` : ''}
<div class="card cal">
  <div class="cal-head"><button type="button" class="btn alt" data-calnav="-1" aria-label="Предыдущий месяц">‹</button><h2 aria-live="polite">${MONTHS[m - 1]} ${y}</h2><button type="button" class="btn alt" data-calnav="1" aria-label="Следующий месяц">›</button>${r.month != r.today.slice(0, 7) ? '<button type="button" class="btn alt" data-calnav="0">Сегодня</button>' : ''}</div>
  <div class="cal-grid" role="group" aria-label="Дни месяца">${WEEKDAYS.map((w, i) => `<div class="cal-wd${i >= 5 ? ' wknd' : ''}" aria-hidden="true">${w}</div>`).join('')}${cells}</div>
  <div class="cal-legend meta"><span><span class="cal-dot hw"></span>${cur.r == 'teacher' ? 'идёт' : 'нужно сделать'}</span><span><span class="cal-dot done"></span>${cur.r == 'teacher' ? 'сделали все' : 'сделано'}</span><span><span class="cal-dot late"></span>${cur.r == 'teacher' ? 'срок прошёл, сделали не все' : 'просрочено'}</span><span><span class="cal-dot lesson"></span>урок</span></div>
</div>
<div class="card" id="calday"><h3 style="margin-top:0">${calDayTitle(calDay)}</h3>${evs.length ? evs.map(calEventRow).join('') : `<p class="meta" style="margin:0">${cur.r == 'teacher' ? 'В этот день сроков ДЗ и уроков нет.' : 'В этот день ничего сдавать не нужно.'}</p>`}</div>
<p class="meta">${total ? `В этом месяце сроков ДЗ: ${total}. ` : ''}<a href="/api/calendar.ics?${icsQ}" download style="color:var(--sage-d)">📲 Добавить сроки в календарь телефона</a> — скачается файл со сроками ДЗ на два месяца вперёд${cur.r == 'teacher' ? '' : ' (кроме уже сделанных)'}, его можно открыть в Календаре на iPhone, Google Календаре или Outlook. Напоминание придёт накануне в 9:00. После новых заданий файл можно скачать заново.</p>`;
}
document.getElementById('calendar').addEventListener('click', e => {
  const nav = e.target.closest('[data-calnav]');
  if (nav) { calMonth = nav.dataset.calnav == '0' ? '' : calShift(calMonth, +nav.dataset.calnav); calDay = ''; return renderCalendar() }
  const day = e.target.closest('[data-calday]');
  if (day) {
    calDay = day.dataset.calday; renderCalendar().then(() => {
      if (matchMedia('(max-width:640px)').matches) document.getElementById('calday').scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    return;
  }
  const hw = e.target.closest('[data-calhw]');
  if (hw && cur.r == 'student') { hwOpenId = +hw.dataset.calhw; hwKeep = true; return go('homework') }
  if (hw && cur.r == 'teacher') { chk = { subj: hw.dataset.calsubj, cls: hw.dataset.calcls, hw: +hw.dataset.calhw, student: null }; chkKeep = true; return go('checking') }
});
document.getElementById('calendar').addEventListener('keydown', e => {
  const t = e.target.closest('[data-calhw]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
});
document.getElementById('calendar').addEventListener('change', e => {
  if (e.target.id == 'calcls') { calCls = e.target.value; renderCalendar() }
  if (e.target.id == 'calchild') { calChild = e.target.value; renderCalendar() }
});
