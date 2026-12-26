// gradebook.js — Журнал успеваемости.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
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
  if (c.pct == null) return `<td class="g-none" title="Оценка учителя">${gradeBadge(c.grade, c.manual)}</td>`;
  const marks = [], tips = [`${c.done} из ${c.total}`];
  if (c.max) tips.push(`баллы: ${c.points} из ${c.max}`);
  if (c.grade) tips.unshift(`оценка ${c.grade}${c.manual ? ' (поставил учитель)' : ''}`);
  if (col.kind == 'hw') {
    if (c.missed) { marks.push('<span class="g-mark" aria-hidden="true">✖</span>'); tips.push('не сдано в срок') }
    if (c.late) { marks.push('<span class="g-mark" aria-hidden="true">⏰</span>'); tips.push('с опозданием') }
    if (c.pending) { marks.push('<span class="g-mark" aria-hidden="true">📝</span>'); tips.push('на проверке: ' + c.pending) }
  } else if (c.pending) { marks.push('<span class="g-mark" aria-hidden="true">📝</span>'); tips.push('на проверке: ' + c.pending)
  } else if (c.absent) { marks.push('<span class="g-mark" aria-hidden="true">∅</span>'); tips.push('не отвечал') }
  const tip = tips.join(', ');
  return `<td class="${gbClass(c.pct)}" title="${esc(tip)}"><b>${c.pct}%</b>${marks.join('')}${c.grade ? ' ' + gradeBadge(c.grade, c.manual) : ''}<span class="sr-only"> (${esc(tip)})</span></td>`;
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
<thead><tr><th scope="col" class="gb-name">Ученик</th>${r.columns.map(c => `<th scope="col"><span class="gb-kind">${c.kind == 'hw' ? '📚 ДЗ' : '📖 Урок'}${!gbSubj && c.subject ? ' · ' + esc(c.subject) : ''}${c.personal ? ' · личное' : ''}</span><span class="gb-title">${esc(c.title)}</span><span class="gb-date">${fmtD(c.day)}</span></th>`).join('')}<th scope="col">Итого</th><th scope="col">Ср. оценка</th></tr></thead>
<tbody>${r.rows.map(row => `<tr><th scope="row" class="gb-name">${esc(row.student)}</th>${row.cells.map((c, i) => gbCell(c, r.columns[i])).join('')}<td class="${gbClass(row.total_pct)} gb-total"><b>${row.total_pct ?? '—'}${row.total_pct == null ? '' : '%'}</b></td><td class="gb-total"><b>${fmtAvg(row.avg_grade)}</b></td></tr>`).join('')}</tbody>
<tfoot><tr><th scope="row" class="gb-name">Среднее</th>${r.averages.map(a => `<td><b>${a ?? '—'}${a == null ? '' : '%'}</b></td>`).join('')}<td><b>${r.class_pct ?? '—'}${r.class_pct == null ? '' : '%'}</b></td><td><b>${fmtAvg(r.class_grade)}</b></td></tr></tfoot>
</table></div>
<div class="gb-legend"><span><i class="g-good"></i>80–100%</span><span><i class="g-mid"></i>50–79%</span><span><i class="g-bad"></i>меньше 50%</span><span>✖ не сдано в срок</span><span>⏰ с опозданием</span><span>📝 ответ на проверке</span><span>∅ не отвечал на уроке</span><span>— не для этого ученика</span><span><span class="grade g4">4</span> оценка по проценту</span><span><span class="grade g4">4<sup>✎</sup></span> поставил учитель</span></div>
<p class="meta">ДЗ и урок — сколько процентов баллов набрано от возможных (развёрнутый ответ считается, когда вы его проверили). Итого — все набранные за период баллы от возможных. Оценка ставится сама по этому проценту (пороги — в «Настройках»), когда работа закончена, или её ставите вы в «Проверке». Наведите на ячейку, чтобы увидеть подробности.</p>`;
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
