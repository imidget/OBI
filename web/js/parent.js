// parent.js — Страница родителя.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
// ---------- Родитель: только просмотр успеваемости ребёнка ----------
const HW_STATUS = { done: ['Сделано ✓', 'var(--ok)', '#fff'], done_late: ['Сделано с опозданием', '#d69e2e', '#fff'],
  missed: ['Не сдано в срок', 'var(--bad)', '#fff'], progress: ['В процессе', 'var(--sky)', ''], todo: ['Не начато', 'var(--rose)', ''],
  read: ['Без заданий', 'var(--line)', ''] };
const parentAddForm = () => `<div class="card" style="margin-top:14px"><h3>➕ Добавить ребёнка</h3><p>Попросите ребёнка открыть на платформе «Профиль» → «Код для родителя» и продиктовать код.</p>
<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap"><input class="fld" id="pcodein" style="margin:0;max-width:200px" placeholder="Например, ABCD-2345" aria-label="Код от ребёнка" autocomplete="off"><button class="btn" id="pcodeadd">Добавить</button></div><p id="pcodemsg" style="min-height:1.2em;margin:6px 0 0"></p></div>`;
async function renderParentHome() {
  if (!cur || cur.r != 'parent') return;
  hgrid.className = '';
  const c = await api('/api/parent/children');
  const kids = c.ok ? c.children : [];
  if (!kids.length) { hgrid.innerHTML = emptyState('👨‍👩‍👧', 'Ребёнок ещё не добавлен', 'Добавьте ребёнка по коду из его профиля.', '', '') + parentAddForm(); return }
  if (!kids.some(k => k.id == parentChild)) parentChild = kids[0].id;
  const r = await api('/api/parent/child/' + parentChild);
  if (!r.ok) { hgrid.innerHTML = `<div class="card"><p>${esc(r.error)}</p></div>`; return }
  const pick = kids.length > 1 ? `<div class="sw" role="group" aria-label="Ребёнок" style="margin-bottom:12px">${kids.map(k => `<button class="btn ${k.id == parentChild ? '' : 'alt'}" data-pchild="${k.id}" aria-pressed="${k.id == parentChild}">${esc(k.name)}, ${esc(k.cls)}</button>`).join('')}</div>` : '';
  const ch = r.child;
  const hw = r.homework.length ? r.homework.map(h => { const [label, bg, fg] = HW_STATUS[h.status];
    return `<div class="list-row"><span class="ni" aria-hidden="true">📚</span><div class="grow">${subjTag(h.subject)} <b>${esc(h.title)}</b>${h.personal ? ' <span class="tag" style="background:var(--sky)">личное</span>' : ''}<div class="meta">${h.due ? 'Срок: ' + fmtD(h.due) : 'Без срока'}${h.extended ? ' (продлён)' : ''}${h.total ? ` · ${h.finished ? `${ptsText(h.score)} из ${h.max}, верно ${h.done} из ${h.total}` : `заданий: ${h.total}, ещё не завершено`}` : ''}${h.pending ? ` · на проверке у учителя: ${h.pending}` : ''}</div></div>${gradeBadge(h.grade)} <span class="tag" style="background:${bg};${fg ? 'color:' + fg : ''}">${label}</span></div>` }).join('')
    : '<p>Домашних заданий пока нет.</p>';
  const ls = r.lessons.length ? r.lessons.map(l => `<div class="list-row"><span class="ni" aria-hidden="true">📖</span><div class="grow"><b>${esc(l.title)}</b><div class="meta">${l.day ? fmtD(l.day) : ''}</div></div>${gradeBadge(l.grade)} <span class="tag">${!l.answered ? 'не отвечал' : l.max ? `баллы: ${l.points} из ${l.max}${l.pending ? ' · на проверке' : l.graded ? ` · верно ${l.score} из ${l.graded}` : ''}` : 'ответил'}</span></div>`).join('')
    : '<p>Уроков пока не было.</p>';
  const hist = r.history.length ? r.history.map(e => `<div class="list-row"><div class="grow">${esc(e.reason)}<div class="meta">${fmtTime(e.at)}</div></div>${sumHTML(e)}</div>`).join('') : '<p>Начислений пока нет.</p>';
  hgrid.innerHTML = `${pick}<div class="dash-stack">
<div class="tiles">
<div class="card tile"><h3>👤 ${esc(ch.surname)} ${esc(ch.name)}</h3><p>Класс ${esc(ch.cls)}</p></div>
<div class="card tile"><h3>⭐ Баллы</h3><div class="big">${r.pts}</div><p>за уроки и ДЗ<br>🎁 Бонусы для подарков: <b style="color:var(--ink)">${r.bonus}</b></p></div>
<div class="card tile"><h3>🏆 Рейтинг</h3><div class="big">${r.place || '—'}</div><p>место из ${r.class_size} в классе</p></div>
<div class="card tile"><h3>📈 За 30 дней</h3><div class="big">${r.month_pct ?? '—'}${r.month_pct == null ? '' : '%'}</div><p>выполнено из заданий со сроком в эти дни${r.month_grade != null ? `<br>Средняя оценка: <b style="color:var(--ink)">${fmtAvg(r.month_grade)}</b>` : ''}</p></div>
</div>
<div class="card"><h3>📚 Домашние задания</h3>${hw}</div>
<div class="card"><h3>📖 Уроки</h3>${ls}</div>
<div class="card"><h3>⭐ История баллов и бонусов</h3>${hist}</div>
<div class="card"><h3>👩‍🏫 Учителя класса</h3><p>${r.teachers.length ? r.teachers.map(esc).join('<br>') : 'Учителя ещё не закреплены за классом.'}</p></div>
</div>`;
}
async function renderParentProfile() {
  if (!cur || cur.r != 'parent') return;
  let box = document.getElementById('pkids');
  if (!box) { box = document.createElement('div'); box.id = 'pkids'; pcard.after(box) }
  const c = await api('/api/parent/children');
  const kids = c.ok ? c.children : [];
  box.innerHTML = `<div class="card" style="margin-top:14px"><h3>👨‍👩‍👧 Мои дети</h3>${kids.length ? kids.map(k => `<p>${esc(k.surname)} ${esc(k.name)}, ${esc(k.cls)}</p>`).join('') : '<p>Пока никого.</p>'}<p class="meta">Ребёнок может отвязать вас в своём профиле — тогда его успеваемость перестанет быть видна.</p></div>${parentAddForm()}`;
}
document.addEventListener('click', async e => {
  if (!cur || cur.r != 'parent') return;
  const k = e.target.closest('[data-pchild]');
  if (k) { parentChild = +k.dataset.pchild; return renderParentHome() }
  if (e.target.closest('#pcodeadd')) {
    const msg = document.getElementById('pcodemsg');
    const r = await api('/api/parent/link', 'POST', { code: document.getElementById('pcodein').value });
    if (!r.ok) { msg.style.color = 'var(--bad)'; msg.textContent = r.error; return }
    msg.style.color = 'var(--ok)'; msg.textContent = 'Готово ✓';
    if (document.getElementById('profile').classList.contains('on')) renderParentProfile(); else renderParentHome();
  }
});

// Ученик: код для родителя и список привязанных родителей (в «Профиле»)
async function renderParentCodeCard() {
  let box = document.getElementById('pparents');
  if (!box) { box = document.createElement('div'); box.id = 'pparents'; box.className = 'card'; box.style.marginTop = '14px'; pcard.after(box) }
  const r = await api('/api/parents');
  const list = r.ok ? r.parents : [];
  box.innerHTML = `<h3>👨‍👩‍👧 Для родителей</h3><p>Родитель сможет только смотреть твои баллы и бонусы, домашние задания и результаты уроков. Переписку с учителями и тексты ответов он не увидит.</p>
<button class="btn" id="pcodeget">Код для родителя</button><div id="pcodebox" role="status"></div>
${list.length ? `<p style="margin-top:12px"><b>Видят твою успеваемость:</b></p>${list.map(p => `<div class="row" style="justify-content:flex-start;gap:10px"><span>${esc(p.name)}</span><button class="btn alt" data-punlink="${p.id}" style="padding:4px 12px">Отвязать</button></div>`).join('')}` : ''}`;
}
document.addEventListener('click', async e => {
  if (!cur || cur.r != 'student') return;
  if (e.target.closest('#pcodeget')) {
    const r = await api('/api/parent-code', 'POST', {});
    const box = document.getElementById('pcodebox');
    box.innerHTML = r.ok ? `<p style="margin-top:10px">Код: <b class="pcode">${esc(r.code)}</b></p><p class="meta">Действует до ${fmtD(r.expires)}, один раз. Родитель выбирает «Родитель» → «Регистрация» и вводит его. Новый код отменяет старый.</p>` : `<p style="color:var(--bad)">${esc(r.error)}</p>`;
  }
  const u = e.target.closest('[data-punlink]');
  if (u) {
    if (!confirm('Отвязать родителя? Он перестанет видеть твою успеваемость.')) return;
    await api('/api/parents/' + u.dataset.punlink, 'DELETE', {});
    renderParentCodeCard();
  }
});
