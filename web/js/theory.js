// theory.js — Теория: темы, конспекты и видео.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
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
  const all = (r.ok ? r.topics : []).filter(t => t.summary || t.video);
  if (topicOpen) {
    const t = all.find(x => x.id == topicOpen);
    if (t) { stTheorySubj = t.subject || ''; return renderStudentTopic(t) }
    topicOpen = null;
  }
  const groups = groupBySubject(all);
  if (stTheorySubj !== null && !groups[stTheorySubj]) stTheorySubj = null;
  if (!all.length) { theorySection.innerHTML = '<h1>Теория</h1>' + emptyState('📘', 'Конспектов пока нет', 'Когда учитель добавит конспект или видео по теме, они появятся здесь.', '', ''); return }
  if (stTheorySubj === null) {  // шаг 1: предметы
    theorySection.innerHTML = '<h1>Теория</h1>' + subjectTiles(groups, 'data-tsubj', g => `Тем: <b style="color:var(--ink)">${g.length}</b>${g.some(t => t.video) ? '<br>есть видеоуроки' : ''}`);
    return;
  }
  const list = groups[stTheorySubj];  // шаг 2: темы предмета по порядку программы
  theorySection.innerHTML = `<h1>Теория</h1><div class="row" style="justify-content:flex-start;margin-bottom:6px"><button class="btn alt" data-tsubjback>← Все предметы</button></div><h2 style="margin:10px 0 4px">${esc(subjName(stTheorySubj))}</h2><p style="color:var(--mute);margin-top:0">Выберите тему, чтобы открыть конспект или видеоурок.</p>
<div class="card">${list.map((t, i) => `<div class="list-row go" data-topic="${t.id}" role="button" tabindex="0" style="cursor:pointer"><span class="ni" aria-hidden="true">${i + 1}</span><div class="grow"><b>${esc(t.title)}</b><div class="meta">${[t.summary && '📘 конспект', t.video && '🎬 видеоурок'].filter(Boolean).join(' · ')}</div></div></div>`).join('')}</div>`;
}

// Ученик: тема → островки «Конспект» и «Видеоурок», открыт тот, что выбран
function renderStudentTopic(t) {
  const tile = (key, icon, name, has, hint) => has
    ? `<div class="card tile go${topicPane == key ? ' on' : ''}" data-tpane="${key}" role="button" tabindex="0" aria-pressed="${topicPane == key}"><h3>${icon} ${name}</h3><p>${hint}</p></div>`
    : `<div class="card tile" style="opacity:.6"><h3>${icon} ${name}</h3><p>Учитель ещё не добавил</p></div>`;
  const pane = topicPane == 'summary' && t.summary
    ? `<div class="card" style="margin-top:14px"><h3>📘 Конспект</h3><div class="note">${formatNote(t.summary)}</div></div>`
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
  const all = r.ok ? r.topics : [];
  if (topicOpen) {
    const t = all.find(x => x.id == topicOpen);
    if (t) return renderTopic(t);
    topicOpen = null;
  }
  const subjects = teacherSubjects(all);
  const list = all.filter(t => (t.subject || '') == teachSubj);
  const canCreate = teachSubj || !((cur.user.subjects || []).length);
  theorySection.innerHTML = `<h1>Теория</h1><p style="color:var(--mute)">Темы по программе: класс ${esc(lessonCls)}${teachSubj ? ', ' + esc(teachSubj) : ''}. Нажмите на тему, чтобы добавить конспект и видеоурок.</p>`
    + `<div class="row" style="justify-content:flex-start;flex-wrap:wrap;gap:12px">${myClasses.length > 1 ? `<label>Класс <select class="fld" id="theorysel" style="max-width:200px">${myClasses.map(c => `<option${c == lessonCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>` : ''}${teacherSubjectSelect('tsubjsel', subjects)}</div>`
    + (canCreate ? '' : '<p class="meta">Здесь темы, созданные до появления предметов. Новые темы добавляйте в разделе своего предмета.</p>')
    + `<div class="card" style="margin:12px 0"${canCreate || list.length ? '' : ' hidden'}><div class="row" style="gap:8px"${canCreate ? '' : ' hidden'}><input class="fld" id="tnew" style="margin:0" placeholder="Новая тема, например: Дроби и проценты" aria-label="Название новой темы"><button class="btn" id="tadd">Добавить тему</button></div><p id="terr" style="color:var(--bad);min-height:1.2em;margin:6px 0 0"></p>
${list.length && otherClasses(lessonCls).length ? `<details id="tcopy"><summary style="cursor:pointer;font-weight:600">📋 Скопировать темы в другой класс</summary>
<label style="display:block;margin-top:8px">В класс <select class="fld" id="tcopycls" style="max-width:200px">${otherClasses(lessonCls).map(c => `<option>${esc(c)}</option>`).join('')}</select></label>
<div class="meta" style="margin:6px 0">Отметьте темы${teachSubj ? ' по предмету «' + esc(teachSubj) + '»' : ''} — скопируются вместе с конспектом и видео. Темы с таким же названием в том классе пропускаются.</div>
<label style="display:block;margin:4px 0"><input type="checkbox" id="tcopyall" checked> <b>Все темы</b></label>
${list.map(t => `<label style="display:block;margin:4px 0 4px 18px"><input type="checkbox" data-tcopy="${t.id}" checked> ${esc(t.title)}</label>`).join('')}
<button class="btn" id="tcopygo" style="margin-top:8px">Скопировать</button> <span id="tcopymsg" class="meta" role="status"></span></details>` : ''}</div>`
    + (list.length
      ? `<div class="card">${list.map((t, i) => `<div class="list-row"><span class="ni" aria-hidden="true">${i + 1}</span><div class="grow go" data-topic="${t.id}" role="button" tabindex="0" style="cursor:pointer"><b>${esc(t.title)}</b><div class="meta">${t.summary ? '📘 конспект есть' : '📘 конспекта нет'} · ${t.video ? '🎬 видео есть' : '🎬 видео нет'}</div></div><div style="display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end"><button class="btn alt" data-tmove="up" data-id="${t.id}" aria-label="Выше" title="Выше" ${i == 0 ? 'disabled' : ''} style="padding:6px 12px">↑</button><button class="btn alt" data-tmove="down" data-id="${t.id}" aria-label="Ниже" title="Ниже" ${i == list.length - 1 ? 'disabled' : ''} style="padding:6px 12px">↓</button>${t.can_edit ? `<button class="btn alt" data-tdel="${t.id}">Удалить</button>` : ''}</div></div>`).join('')}</div>`
      : emptyState('📘', `Тем для ${esc(lessonCls)}${teachSubj ? ' по предмету «' + esc(teachSubj) + '»' : ''} пока нет`, 'Добавьте темы по программе в поле выше — потом к каждой можно прикрепить конспект и видеоурок.', '', ''));
}

function renderTopic(t) {
  // чужую тему можно только посмотреть
  const pane = !t.can_edit ? (topicPane == 'summary'
    ? `<div class="card" style="margin-top:14px">${t.summary ? `<div class="note">${formatNote(t.summary)}</div>` : '<p>Конспекта пока нет.</p>'}</div>`
    : topicPane == 'video' ? `<div class="card" style="margin-top:14px">${t.video ? videoPlayer(t) : '<p>Видео пока нет.</p>'}</div>` : '')
    : topicPane == 'summary'
    ? `<div class="card" style="margin-top:14px"><h3>📘 Конспект</h3><textarea class="fld" id="tsummary" rows="14" placeholder="Главное по теме: определения, правила, примеры. Оформляйте кнопками сверху: заголовки, списки, правило в рамке, формулы." aria-label="Конспект">${esc(t.summary)}</textarea><div class="row"><span id="tmsg" class="meta"></span><button class="btn" id="tsavesum">Сохранить конспект</button></div></div>`
    : topicPane == 'video'
    ? `<div class="card" style="margin-top:14px"><h3>🎬 Видеоурок</h3><p class="meta" style="margin:4px 0 8px">Вставьте ссылку на видео с YouTube, RuTube или VK Видео (или на файл .mp4) — оно появится на сайте плеером.</p><div class="row" style="gap:8px"><input class="fld" id="tvideo" style="margin:0" value="${esc(t.video || '')}" placeholder="https://rutube.ru/video/…" aria-label="Ссылка на видео"><button class="btn" id="tsavevid">Сохранить</button></div><p id="tmsg" class="meta" style="min-height:1.2em"></p>${t.video ? `${t.embed ? '' : '<p class="meta">Этот сайт нельзя показать плеером — ученики откроют видео по ссылке.</p>'}${videoPlayer(t)}<p style="margin-top:10px"><button class="btn alt" id="tdelvid">Убрать видео</button></p>` : ''}</div>`
    : '';
  theorySection.innerHTML = `<div class="row" style="justify-content:flex-start;gap:10px;flex-wrap:wrap"><button class="btn alt" data-topics-back>← Все темы</button><span class="tag">${esc(lessonCls)}</span>${t.subject ? subjTag(t.subject) : ''}</div>
<h1 style="margin-top:14px">${esc(t.title)}</h1>${t.can_edit ? '' : '<p class="meta">Эту тему создал другой учитель: её можно только смотреть или скопировать в другой класс.</p>'}
<div class="tiles">
<div class="card tile go${topicPane == 'summary' ? ' on' : ''}" data-tpane="summary" role="button" tabindex="0" aria-pressed="${topicPane == 'summary'}"><h3>📘 Конспект</h3><p>${t.summary ? (t.can_edit ? 'Добавлен — нажмите, чтобы изменить' : 'Нажмите, чтобы посмотреть') : 'Ещё не добавлен'}</p></div>
<div class="card tile go${topicPane == 'video' ? ' on' : ''}" data-tpane="video" role="button" tabindex="0" aria-pressed="${topicPane == 'video'}"><h3>🎬 Видеоурок</h3><p>${t.video ? 'Прикреплён — нажмите, чтобы посмотреть' : 'Ещё не прикреплён'}</p></div>
</div>${pane}`;
  const ts = document.getElementById('tsummary');
  attachFormat(ts);     // сверху — оформление, под ним — формулы
  attachMath(ts, true);
}

theorySection.addEventListener('change', e => {
  if (e.target.id == 'theorysel') { lessonCls = e.target.value; topicOpen = null; renderTheory() }
  if (e.target.id == 'tsubjsel') { teachSubj = e.target.value; topicOpen = null; renderTheory() }
  if (e.target.id == 'tcopyall') theorySection.querySelectorAll('[data-tcopy]').forEach(c => c.checked = e.target.checked);
  if (e.target.matches('[data-tcopy]')) { const all = theorySection.querySelectorAll('[data-tcopy]'); document.getElementById('tcopyall').checked = [...all].every(c => c.checked) }
});
theorySection.addEventListener('keydown', e => {
  const t = e.target.closest('[data-topic],[data-tpane],[data-tsubj]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
  if (e.target.id == 'tnew' && e.key == 'Enter') document.getElementById('tadd').click();
});
theorySection.addEventListener('click', async e => {
  if (!cur) return;
  if (cur.r != 'teacher') {  // ученик: выбор темы и островка, без редактирования
    if (e.target.closest('[data-topics-back]')) { topicOpen = null; topicPane = ''; return renderTheory() }
    const ts = e.target.closest('[data-tsubj]');
    if (ts) { stTheorySubj = ts.dataset.tsubj; return renderTheory() }
    if (e.target.closest('[data-tsubjback]')) { stTheorySubj = null; return renderTheory() }
    const op = e.target.closest('[data-topic]');
    if (op) { topicOpen = +op.dataset.topic; topicPane = ''; return renderTheory() }
    const pn = e.target.closest('[data-tpane]');
    if (pn) { topicPane = topicPane == pn.dataset.tpane ? '' : pn.dataset.tpane; return renderTheory() }
    return;
  }
  const msg = text => { const m = document.getElementById('tmsg'); if (m) m.textContent = text };
  if (e.target.closest('[data-topics-back]')) { topicOpen = null; topicPane = ''; return renderTeacherTheory() }
  if (e.target.closest('#tcopygo')) {
    const ids = [...theorySection.querySelectorAll('[data-tcopy]:checked')].map(c => +c.dataset.tcopy), msg = document.getElementById('tcopymsg');
    if (!ids.length) { msg.textContent = 'Отметьте хотя бы одну тему.'; return }
    const to = document.getElementById('tcopycls').value;
    const r = await api('/api/topics/copy', 'POST', { from_cls: lessonCls, to_cls: to, ids });
    msg.textContent = r.ok ? `✓ В ${to} скопировано: ${r.copied}${r.skipped ? `, пропущено (уже есть): ${r.skipped}` : ''}` : r.error;
    return;
  }
  if (e.target.closest('#tadd')) {
    const r = await api('/api/topics', 'POST', { cls: lessonCls, subject: teachSubj || '', title: document.getElementById('tnew').value });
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
