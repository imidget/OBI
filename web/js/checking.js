// checking.js — Раздел учителя «Проверка».
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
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
<div class="card" data-hwcard="${h.id}" style="margin-bottom:14px"><div class="row"><h3 style="margin:0">${h.subject ? subjTag(h.subject) + ' ' : ''}${esc(h.title)}</h3><div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">${h.can_edit ? '<button class="btn alt" data-cedit>Изменить</button>' : ''}${copyBtn('hw', h.id, h.cls)}${h.can_edit ? '<button class="btn alt" data-cdel>Удалить</button>' : ''}</div></div>
${h.text ? `<p style="white-space:pre-wrap;color:var(--ink)">${mathText(h.text)}</p>` : ''}<p class="meta">${h.due ? 'Срок: ' + fmtD(h.due) : 'Без срока'} · заданий: ${h.tasks}${h.personal ? ' · личное задание' : ''}${h.can_edit ? '' : ' · выдал: ' + esc(h.author) + ' (изменить или удалить может только автор)'}</p><div data-ceditbox></div></div>
<div class="chk-sum"><span>✓ сделали: <b>${counts('done') + counts('done_late')}</b></span><span>📝 ждут проверки: <b>${counts('pending')}</b></span><span>⏳ в процессе: <b>${counts('progress')}</b></span><span>✖ не сдали в срок: <b>${counts('missed')}</b></span><span>не начинали: <b>${counts('todo')}</b></span></div>
<div class="card">${r.students.length ? r.students.map(x => `<div class="list-row go" data-cstudent="${x.id}" data-name="${esc(x.student)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">🧑‍🎓</span><div class="grow"><b>${esc(x.student)}</b><div class="meta">${x.total ? (x.finished || !x.answered ? `верно ${x.done} из ${x.total} · ${ptsText(x.score)} из ${x.max}` : `не завершил · ответов: ${x.answered} из ${x.total}`) : 'без заданий'}${x.pending ? ` · на проверке: ${x.pending}` : ''}${x.extended ? ` · личный срок до ${fmtD(x.due)}` : ''}</div></div>${gradeBadge(x.grade, x.manual)} ${stateTag(x)}</div>`).join('') : '<p>В классе пока нет учеников.</p>'}</div>`;
}
async function chkStudent() {
  const r = await api(`/api/check/hw/${chk.hw}/student/${chk.student}`);
  if (!r.ok) { chk.student = null; return renderChecking() }
  chk.studentName = r.student.name; chk.hwTitle = r.hw.title;
  const task = t => {
    let body;
    if (t.type == 'text') {
      const s = t.submission;
      if (!s) body = `<p class="meta">${r.state.finished ? 'Ответа нет.' : 'Ответ придёт, когда ученик нажмёт «Завершить».'}</p>`;
      else {
        const st = { pending: ['ждёт проверки', 'var(--sage-d)', 'var(--card)'], accepted: ['проверено' + (s.pts == null ? '' : `: ${ptsText(s.pts)} из ${t.max}`), 'var(--ok)', '#fff'], returned: ['возвращено на доработку', 'var(--rose)', ''] }[s.status];
        body = `<p style="margin:6px 0"><span class="tag" style="background:${st[1]};${st[2] ? 'color:' + st[2] : ''}">${st[0]}</span> <span class="meta">отправлено ${fmtTime(s.submitted_at)}</span></p>
${s.answer ? `<div class="chk-answer">${esc(s.answer)}</div>` : ''}${s.photos.length ? `<div class="thumbs">${photoThumbs(s.photos)}</div>` : ''}
${s.comment ? `<p style="color:var(--ink);margin:6px 0">💬 Ваш комментарий: ${esc(s.comment)}</p>` : ''}
${s.status == 'pending' ? `<div class="chk-review" data-review="${t.idx}"><label class="meta" style="display:block;margin-top:8px">Комментарий ученику (при возврате — обязательно)<textarea class="fld" rows="3" data-rcomment placeholder="Например: верно, но добавь пример с числами"></textarea></label>
${r.state.late ? '<p class="meta" style="margin:4px 0">⏰ ДЗ сдано с опозданием. Если это важно, учтите в баллах сами.</p>' : ''}<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap"><label>Баллы <input type="number" class="fld" data-rpts min="0" max="${t.max}" step="1" value="${t.max}" style="width:90px;margin:0" aria-label="Баллы за ответ"> из ${t.max}</label><button class="btn" data-raccept>Поставить баллы</button><button class="btn alt" data-rreturn>Вернуть на доработку</button><span class="meta" data-rmsg role="status"></span></div></div>` : ''}`;
      }
    } else {
      body = `<p class="meta" style="margin:6px 0">Верный ответ: <b style="color:var(--ink)">${esc(t.a)}</b></p>` + (t.solved
        ? `<p style="margin:0"><span class="tag" style="background:var(--ok);color:#fff">решено</span> <span class="meta">${fmtTime(t.at)} · ${ptsText(t.pts)}${t.pts > t.max ? '' : ` из ${t.max}`}</span></p>`
        : !r.state.finished ? '<p class="meta" style="margin:0">Ученик ещё не завершил задание.</p>'
        : `<p style="margin:0"><span class="tag" style="background:var(--rose)">неверно</span>${t.given ? ` <span class="meta">ответ ученика: <b style="color:var(--ink)">${esc(t.given)}</b></span>` : ''}</p>`);
    }
    return `<div class="card" style="margin-bottom:12px"><p style="color:var(--ink);margin:0"><b>Задание ${t.idx + 1}.</b> <span style="white-space:pre-wrap">${mathText(t.q)}</span></p>${taskImg(t.img)}${body}</div>`;
  };
  chkSection.innerHTML = `<h1>Проверка</h1>${chkCrumbs()}
<div class="row" style="flex-wrap:wrap;gap:8px;margin-bottom:12px"><div><h2 style="margin:0">${esc(r.student.name)}</h2><p class="meta" style="margin:2px 0 0">«${esc(r.hw.title)}» · ${r.state.finished || !r.state.answered ? `верно ${r.state.done} из ${r.state.total} · ${ptsText(r.state.score)} из ${r.state.max}` : `ещё не завершил, ответов: ${r.state.answered} из ${r.state.total}`}${r.state.due ? ' · срок ' + fmtD(r.state.due) : ''}${r.state.extended ? ' (личный)' : ''}</p></div>${stateTag(r.state)}</div>
<div class="card chk-grade" style="margin-bottom:12px"><div class="row" style="flex-wrap:wrap;gap:10px"><div><b>Оценка:</b> ${r.state.grade ? gradeBadge(r.state.grade, r.state.manual, true) : '<span class="meta">пока нет</span>'}
<div class="meta" style="margin-top:4px">${r.auto_grade ? `По набранным баллам — ${r.auto_grade}` : 'Ставится сама, когда ученик завершил задание и вы проверили ответы (или прошёл срок)'} (5 — от ${r.scale.t5}%, 4 — от ${r.scale.t4}%, 3 — от ${r.scale.t3}%)</div></div>
<div class="grade-pick" role="group" aria-label="Поставить оценку">${[2, 3, 4, 5].map(g => `<button class="btn ${r.state.manual && r.state.grade == g ? '' : 'alt'}" data-cgrade="${g}" aria-pressed="${r.state.manual && r.state.grade == g}">${g}</button>`).join('')}${r.state.manual ? '<button class="btn alt" data-cgrade="" title="Убрать вашу оценку — снова будет по баллам">Авто</button>' : ''}</div></div></div>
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
    const pin = rv.querySelector('[data-rpts]'), points = +pin.value;
    if (accept && !(pin.value.trim() && Number.isInteger(points) && points >= 0 && points <= +pin.max)) { msg.style.color = 'var(--bad)'; msg.textContent = `Поставьте баллы — целое число от 0 до ${pin.max}.`; return }
    const r = await api('/api/submissions/review', 'POST', { student_id: chk.student, hw_id: chk.hw, idx: +rv.dataset.review, accept, comment, points });
    if (!r.ok) { msg.style.color = 'var(--bad)'; msg.textContent = r.error; return }
    return chkStudent();
  }
  // Оценка ученику за это ДЗ
  const cg = e.target.closest('[data-cgrade]');
  if (cg) {
    const r = await api('/api/grades', 'POST', { kind: 'hw', item_id: chk.hw, student_id: chk.student, grade: cg.dataset.cgrade ? +cg.dataset.cgrade : null });
    if (!r.ok) { alert(r.error); return }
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
