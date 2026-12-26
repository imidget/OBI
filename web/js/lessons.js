// lessons.js — Уроки: у ученика и у учителя, урок в реальном времени.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
// ---------- Уроки ----------
// Учитель создаёт урок для класса: тема, дата, конспект, видео, вопросы.
// Ученик читает конспект, смотрит видео и решает; верно ли, проверяет сервер, ошибаться можно (правила — tries.py).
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
  if (st.done) return `<span class="tag" style="background:var(--ok);color:#fff">пройден${!st.max ? '' : ` · ${ptsText(st.points)} из ${st.max}${st.pending ? ' · на проверке' : ''}`}</span>`;
  if (st.answered) return `<span class="tag">в процессе · ${st.answered} из ${st.total}</span>`;
  return '<span class="tag" style="background:var(--sky)">не начат</span>';
}

// ---------- Предметы в «Уроке» и «Теории» ----------
// Ученик сначала выбирает предмет; учитель с несколькими предметами ведёт каждый отдельно.
let teachSubj = null;        // у учителя: какой предмет открыт в «Уроке» и «Теории»
let stLessonSubj = null, stTheorySubj = null;   // у ученика: выбранный предмет
const subjName = s => s || 'Без предмета';
function teacherSubjects(items) {
  const mine = (cur && cur.user.subjects) || [];
  const extra = [...new Set(items.map(x => x.subject || ''))].filter(x => x && !mine.includes(x));
  const list = [...mine, ...extra];
  if (!list.length || items.some(x => !x.subject)) list.push('');
  if (!list.includes(teachSubj)) teachSubj = list[0];
  return list;
}
const teacherSubjectSelect = (id, list) => list.length > 1
  ? `<label>Предмет <select class="fld" id="${id}" style="max-width:240px">${list.map(x => `<option value="${esc(x)}"${x == teachSubj ? ' selected' : ''}>${esc(subjName(x))}</option>`).join('')}</select></label>` : '';
// Островки предметов для ученика: название, сколько всего и сколько нового
function subjectTiles(groups, attr, note) {
  const names = Object.keys(groups).sort((a, b) => (a == '') - (b == '') || a.localeCompare(b, 'ru'));
  return `<p class="meta" style="margin-top:0">Выберите предмет.</p><div class="tiles">${names.map(n => `<div class="card tile go" ${attr}="${esc(n)}" role="button" tabindex="0"><h3>📘 ${esc(subjName(n))}</h3><p>${note(groups[n])}</p></div>`).join('')}</div>`;
}
const groupBySubject = list => list.reduce((g, x) => ((g[x.subject || ''] = g[x.subject || ''] || []).push(x), g), {});

async function renderLessons() {
  if (!cur) return;
  stopLive();
  if (!lessonKeep) { openLessonId = null; stLessonSubj = null }
  lessonKeep = false;
  if (openLessonId) return renderLesson(openLessonId);
  if (cur.r == 'teacher') return renderTeacherLessons();
  const r = await api('/api/lessons');
  const list = r.ok ? r.lessons : [];
  const groups = groupBySubject(list);
  if (stLessonSubj !== null && !groups[stLessonSubj]) stLessonSubj = null;
  if (!list.length) {
    lessonSection.innerHTML = '<h1>Урок</h1>' + emptyState('📖', 'Уроков пока нет', 'Когда учитель добавит урок для вашего класса, он появится здесь. А пока можно потренироваться.', 'Перейти в «Практику»', 'practice');
    return;
  }
  if (stLessonSubj === null) {  // шаг 1: предметы
    lessonSection.innerHTML = '<h1>Урок</h1>' + subjectTiles(groups, 'data-lsubj', g => {
      const left = g.filter(l => l.questions && !(l.status && l.status.done)).length;
      return `Уроков: <b style="color:var(--ink)">${g.length}</b>${left ? `<br>Не пройдено: ${left}` : '<br>Все пройдены ✓'}`;
    });
    return;
  }
  const items = groups[stLessonSubj];  // шаг 2: уроки предмета
  lessonSection.innerHTML = `<h1>Урок</h1><div class="row" style="justify-content:flex-start;margin-bottom:6px"><button class="btn alt" data-lsubjback>← Все предметы</button></div><h2 style="margin:10px 0">${esc(subjName(stLessonSubj))}</h2>
<div class="card">${items.map(l => `<div class="list-row go" data-open-lesson="${l.id}" role="button" tabindex="0"><span class="ni" aria-hidden="true">📖</span><div class="grow"><b>${esc(l.title)}</b> ${lessonStatusTag(l.status)}<div class="meta">${l.day ? fmtD(l.day) : 'без даты'}${l.video ? ' · есть видео' : ''}${l.questions ? ` · заданий: ${l.questions}` : ''}</div></div>${gradeBadge(l.grade, l.grade_manual)}</div>`).join('')}</div>`;
}

async function renderLesson(id) {
  const r = await api('/api/lessons/' + id);
  if (!r.ok) { openLessonId = null; return renderLessons() }
  const l = r.lesson, teacher = cur.r == 'teacher';
  openLessonId = id; quizLesson = null;   // урок открыт заново — с первого незаконченного задания
  if (!teacher) stLessonSubj = l.subject || '';  // «← Все уроки» вернёт к урокам этого предмета
  let quiz = '';
  if (l.questions.length) {
    if (teacher) {
      quiz = `<div class="card"><h3>✏️ Задания на урок</h3>${l.questions.map((q, i) => `<div style="border-top:1px solid var(--line);padding:10px 0;margin-top:8px"><p style="color:var(--ink);margin:0"><b>${i + 1}.</b> ${q.tag ? `<span class="tag">${esc(q.tag)}</span> ` : ''}<span style="white-space:pre-wrap">${mathText(q.q)}</span></p>${taskImg(q.img)}${
        q.type == 'choice' ? q.options.map((o, k) => `<div class="opt${k == q.correct ? ' ok' : ''}" style="cursor:default">${mathText(o)}</div>`).join('')
        : q.type == 'number' ? `<div class="meta" style="margin-top:6px">Ответ числом: <b>${esc(q.a)}</b></div>`
        : `<div class="meta" style="margin-top:6px">Развёрнутый ответ${q.pts ? `, до ${q.pts} ${plural(q.pts, 'балла', 'баллов', 'баллов')}` : ''} — ответы и баллы в «Кто прошёл»</div>`}</div>`).join('')}</div>`;
    } else {
      quiz = `<div class="card" id="lquiz"></div>`;
    }
  }
  lessonSection.innerHTML = `<div class="row" style="justify-content:flex-start;gap:10px;flex-wrap:wrap"><button class="btn alt" data-lessons-back>← Все уроки</button>${teacher ? `<span class="tag">${esc(l.cls)}</span>${l.questions.length ? `<button class="btn" data-live="${l.id}">▶ Урок в реальном времени</button>` : ''}` : ''}</div>
<h1 style="margin-top:14px">${esc(l.title)}</h1><p style="color:var(--mute)">${l.day ? fmtD(l.day) : ''}</p>
${l.summary ? `<div class="card" style="margin-bottom:14px"><h3>📘 Конспект</h3><div style="white-space:pre-wrap;color:var(--ink)">${esc(l.summary)}</div></div>` : ''}
${l.video ? `<div class="card" style="margin-bottom:14px"><h3>🎬 Видео</h3><p>Откроется в новой вкладке.</p><br><a class="btn" href="${esc(l.video)}" target="_blank" rel="noopener noreferrer">▶ Смотреть видео</a></div>` : ''}
${quiz}`;
  if (!teacher && l.questions.length) renderQuiz(l);
}

// Задания урока по одному. Ошибаться можно сколько угодно: после 3 ошибок сервер присылает подсказку,
// после 5 — совет обратиться к учителю. Правильный ответ и решение в уроке не показываются.
let quizAt = -1;   // какое задание открыто: номер или -1 — выбрать само (первое незаконченное, иначе итог)
let quizLesson = null;
// Сколько дадут за задачу, если решить её сейчас
const worthNow = q => q.worth && !q.old && !q.solved ? ` За верный ответ — ${bothText(...q.worth)}.` : '';
// Развёрнутый ответ: ждёт учителя, проверен или (старый урок) без баллов
const textState = q => !q.max ? 'Развёрнутый ответ прочитает учитель' : q.pts == null ? `На проверке у учителя, до ${q.max} ${plural(q.max, 'балла', 'баллов', 'баллов')}` : `Проверено учителем: ${ptsText(q.pts)} из ${q.max}`;
const ASK_TEACHER = '🙋 Если задача вызвала трудности, обратитесь к учителю. Можно попробовать ещё раз или перейти дальше.';
function quizResultRow(q, i) {
  const mine = q.type == 'choice' ? mathText(q.options[q.choice] || '') : esc(q.answer);
  if (q.type == 'text') return `<div class="list-row"><span class="ni" aria-hidden="true">📝</span><div class="grow"><b>${i + 1}. ${mathText(q.q)}</b><div class="meta" style="white-space:pre-wrap">Ваш ответ: ${mine}</div><div class="meta">${textState(q)}</div></div></div>`;
  const right = q.old && !q.solved ? ' · верно: ' + (q.type == 'choice' ? mathText(q.right) : esc(q.right)) : '';
  return `<div class="list-row"><span class="ni" aria-hidden="true">${q.solved ? '✔️' : '❌'}</span><div class="grow"><b>${i + 1}. ${mathText(q.q)}</b><div class="meta">${q.solved ? 'Верно, ответ: ' : 'Последний ответ: '}${mine}${right}${!q.old && q.mistakes ? ` · ошибок: ${q.mistakes}` : ''}${q.solved && !q.old ? ` · +${bothText(...q.worth)}` : ''}</div></div>${q.solved || q.old ? '' : `<button class="btn alt" data-lgo="${i}">Попробовать ещё</button>`}</div>`;
}
function renderQuiz(l) {
  const box = document.getElementById('lquiz');
  if (quizLesson !== l.id) { quizLesson = l.id; quizAt = -1 }
  let at = quizAt;
  if (at < 0) at = l.questions.findIndex(q => !q.closed);
  if (at < 0) {  // всё закончено — итог
    const graded = l.questions.filter(q => q.type != 'text');
    const max = l.questions.reduce((n, q) => n + q.max, 0), waits = l.questions.filter(q => q.waits).length;
    const got = l.questions.reduce((n, q) => n + (q.type == 'text' ? q.pts || 0 : q.solved ? q.worth[0] : 0), 0);
    box.innerHTML = `<h3>✅ ${max ? `${waits ? 'Пока' : 'Результат'}: ${ptsText(got)} из ${max}${graded.length ? ` · верно ${graded.filter(q => q.solved).length} из ${graded.length}` : ''}` : 'Все ответы отправлены'}</h3>${waits ? `<p class="meta">📝 Ждут проверки учителя: ${waits}. Потом появятся окончательные баллы и оценка.</p>` : ''}` + l.questions.map(quizResultRow).join('');
    box.onclick = e => { const g = e.target.closest('[data-lgo]'); if (g) { quizAt = +g.dataset.lgo; renderQuiz(l) } };
    return;
  }
  const q = l.questions[at], locked = q.solved || q.old || (q.type == 'text' && q.closed);
  const input = q.type == 'choice' ? `<div>${q.options.map((o, k) => `<button class="opt${q.choice === k ? (q.solved ? ' ok' : ' bad') : ''}" data-lopt="${k}" ${locked ? 'disabled' : ''}>${mathText(o)}</button>`).join('')}</div>`
    : locked ? `<p class="meta" style="white-space:pre-wrap">Ваш ответ: ${esc(q.answer)}</p>`
    : q.type == 'number' ? `<div class="row" style="margin-top:8px"><input type="text" class="fld" style="margin:0" data-lans placeholder="Ответ числом" aria-label="Ответ числом"><button class="btn" data-lsend>Ответить</button></div>`
    : `<p class="meta" style="margin:8px 0 0">Ответ нужно написать самому: вставка скопированного текста отключена.</p><textarea class="fld" rows="5" data-nopaste data-lans placeholder="Ваш развёрнутый ответ" aria-label="Развёрнутый ответ"></textarea><button class="btn" data-lsend>Отправить ответ</button>`;
  const dots = l.questions.length < 2 ? '' : `<div style="display:flex;flex-wrap:wrap;gap:6px;margin:8px 0" role="group" aria-label="Задания урока">${l.questions.map((x, i) => `<button class="btn ${i == at ? '' : 'alt'}" data-lgo="${i}" style="padding:4px 12px" ${i == at ? 'aria-current="true"' : ''} aria-label="Задание ${i + 1}">${i + 1}${x.solved || (x.type == 'text' && x.closed) ? ' ✓' : ''}</button>`).join('')}</div>`;
  box.innerHTML = `<div class="row"><h3>❓ Задание</h3><span class="tag">${at + 1} / ${l.questions.length}</span></div>${dots}<p style="color:var(--ink);font-size:17px;white-space:pre-wrap">${mathText(q.q)}</p>${taskImg(q.img)}${input}<p data-lres role="status" style="color:var(--mute);margin:12px 0 0"></p><div data-lhelp></div><p data-lask style="color:var(--ink);margin:10px 0 0"></p><div class="row" style="justify-content:flex-end;margin-top:12px"><button class="btn" data-lnext hidden></button></div>`;
  const $ = k => box.querySelector(`[data-${k}]`);
  const show = () => {   // что известно о задании сейчас: верно или нет, подсказка, совет, «Дальше»
    $('lres').innerHTML = q.solved ? `<b style="color:var(--ok)">Верно!</b>${q.old ? '' : ` +${bothText(...q.worth)}`}`
      : q.type == 'text' ? (q.closed ? 'Ответ отправлен. ' + textState(q) + '.' : q.max ? `За это задание — до ${q.max} ${plural(q.max, 'балла', 'баллов', 'баллов')}, их поставит учитель.` : '')
      : q.mistakes ? `<b style="color:var(--bad)">Пока не то.</b> Ошибок: ${q.mistakes}.${q.hint ? '' : ' Подсказка откроется после третьей.'} Попробуйте ещё раз.${worthNow(q)}` : worthNow(q).trim();
    showHelp($('lhelp'), { hint: q.solved ? '' : q.hint });
    $('lask').textContent = q.ask_teacher ? ASK_TEACHER : '';
    const btn = $('lnext'), more = l.questions.some((x, i) => i != at && !x.closed);
    btn.hidden = !(q.closed || (q.mistakes && more));   // застрял — можно пока решать следующее
    btn.textContent = more ? (q.closed ? 'Дальше' : 'Пока пропустить') : 'Посмотреть результат';
  };
  show();
  const ansField = $('lans');
  if (ansField && q.type == 'number') ansField.addEventListener('keydown', e => { if (e.key == 'Enter') $('lsend').click() });
  const send = async body => {
    const res = await api(`/api/lessons/${l.id}/answer`, 'POST', { idx: at, ...body });
    if (!res.ok) { $('lres').textContent = res.error; return false }
    const { ok, correct, status, counted, ...state } = res;
    Object.assign(q, { hint: '', ask_teacher: false }, state, 'choice' in body ? { choice: body.choice } : { answer: body.answer });
    if (q.solved) studentView();   // обновить баллы, бонусы и место на главной и в профиле
    return true;
  };
  box.onclick = async e => {
    const g = e.target.closest('[data-lgo]');
    if (g) { quizAt = +g.dataset.lgo; return renderQuiz(l) }
    const b = e.target.closest('[data-lopt]');
    if (b && !q.solved) {
      const all = box.querySelectorAll('[data-lopt]');
      all.forEach(x => x.disabled = true);
      const done = await send({ choice: +b.dataset.lopt });
      all.forEach(x => { x.disabled = q.solved; if (done) x.classList.remove('bad') });
      if (!done) return;
      b.classList.add(q.solved ? 'ok' : 'bad');
      show();
      if (q.solved && !$('lnext').hidden) $('lnext').focus();
      return;
    }
    const sb = e.target.closest('[data-lsend]');
    if (sb) {
      const answer = ansField.value.trim();
      if (!answer) { $('lres').textContent = 'Сначала напишите ответ.'; return }
      sb.disabled = true;
      const done = await send({ answer });
      sb.disabled = false;
      if (!done) return;
      if (q.solved || q.type == 'text') { sb.disabled = ansField.disabled = true }
      show();
      if (!q.solved && q.type == 'number') { ansField.select() } else if (!$('lnext').hidden) $('lnext').focus();
      return;
    }
    if (e.target.closest('[data-lnext]')) {   // следующее незаконченное по порядку, потом с начала; всё закончено — итог
      const order = [...l.questions.keys()].map(k => (at + 1 + k) % l.questions.length).filter(k => k != at);
      const next = order.find(k => !l.questions[k].closed);
      quizAt = next ?? -1;
      if (next === undefined && !q.closed) quizAt = at;
      renderQuiz(l);
      if (quizAt < 0) studentView();
    }
  };
}

// Учитель: уроки класса — задания, которые ученики решают на уроке
async function renderTeacherLessons() {
  await ensureClasses();
  if (!lessonCls) { lessonSection.innerHTML = '<h1>Урок</h1>' + emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь можно будет создавать для них уроки.', 'Добавить класс', 'students'); return }
  const r = await api('/api/lessons?cls=' + encodeURIComponent(lessonCls));
  const all = r.ok ? r.lessons : [];
  const subjects = teacherSubjects(all);
  const list = all.filter(l => (l.subject || '') == teachSubj);
  const canCreate = teachSubj || !((cur.user.subjects || []).length);  // в «Без предмета» новые уроки не создаём
  lessonSection.innerHTML = `<h1>Урок</h1><p style="color:var(--mute)">Задания, которые ученики решают на уроке в школе. Конспекты и видео — в разделе «Теория».</p><div class="row" style="justify-content:flex-start;flex-wrap:wrap;gap:12px"><label>Класс <select class="fld" id="lessonsel" style="max-width:200px">${myClasses.map(c => `<option${c == lessonCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>${teacherSubjectSelect('lsubjsel', subjects)}</div>
${!canCreate ? '<p class="meta">Здесь уроки, созданные до появления предметов. Новый урок создайте в разделе своего предмета.</p>' : ''}<details class="card" id="lnew" style="margin:12px 0"${list.length ? '' : ' open'}${canCreate ? '' : ' hidden'}><summary style="cursor:pointer;font-weight:700">➕ Новый урок${teachSubj ? ' по предмету «' + esc(teachSubj) + '»' : ''} для ${esc(lessonCls)}</summary>
<input class="fld" id="ltitle" placeholder="Тема урока, например: Дроби и проценты" aria-label="Тема урока">
<label>Дата урока <input class="fld" type="date" id="lday" value="${todayMsk()}" style="max-width:200px"></label>
<h3 style="margin:16px 0 4px">Задания на урок</h3>
<details class="card" style="background:var(--bg);margin:8px 0" id="lbankbox"><summary style="cursor:pointer;font-weight:600">📚 Из банка заданий (формат ФИПИ) · выбрано: <span id="lbankn">0</span></summary>
<p class="meta" style="margin:8px 0">Отметьте задания — ученики ответят числом, ответ проверится сам. Ещё задания — в открытом банке <a href="https://fipi.ru" target="_blank" rel="noopener" style="color:var(--sage-d)">fipi.ru</a>: скопируйте условие в «Своё задание».</p>
<div id="lbank" style="max-height:340px;overflow:auto">${T.length ? T.map((t, i) => `<label style="display:flex;gap:10px;align-items:flex-start;margin:8px 0;color:var(--ink)"><input type="checkbox" data-lb="${i}"><span><span class="tag" style="margin-right:6px">${esc(t.tag)}</span>${esc(t.q)}</span></label>`).join('') : '<p>Банк заданий пока пуст.</p>'}</div></details>
<div id="lqs"></div><button class="btn alt" type="button" id="laddq">+ Своё задание</button>
<p id="lerr" style="color:var(--bad);min-height:1.4em;margin:10px 0 4px"></p><button class="btn" id="lsave">Сохранить урок</button></details>
${list.length ? `<div class="card">${list.map(l => `<div class="list-row"><span class="ni" aria-hidden="true">📖</span><div class="grow"><b class="go" data-open-lesson="${l.id}" role="button" tabindex="0" style="cursor:pointer;text-decoration:underline">${esc(l.title)}</b><div class="meta">${l.day ? fmtD(l.day) : 'без даты'}${l.questions ? ` · заданий: ${l.questions} · прошли ${l.done} из ${l.students}` : ''}${l.pending ? ` · <b style="color:var(--ink)">📝 ждут проверки: ${l.pending}</b>` : ''}</div><div data-lprog="${l.id}"></div></div><div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">${l.questions ? `<button class="btn alt" data-lwho="${l.id}">Кто прошёл</button>` : ''}${copyBtn('lesson', l.id, lessonCls)}${l.can_edit ? `<button class="btn alt" data-ldel="${l.id}">Удалить</button>` : ''}</div></div>`).join('')}</div>`
    : emptyState('📖', `Уроков для ${esc(lessonCls)}${teachSubj ? ' по предмету «' + esc(teachSubj) + '»' : ''} пока нет`, 'Создайте первый урок в форме выше — он станет «уроком дня» для класса.', '', '')}`;
}

// ---------- Урок в реальном времени: кто ответил и сколько верно, обновляется сам ----------
let liveId = null, liveTimer = null, liveData = null, liveProjector = false, liveShowRight = false;
function stopLive() { clearInterval(liveTimer); liveTimer = null; liveId = null; liveData = null; liveProjector = false; liveShowRight = false }
async function pollLive() {
  if (!liveId || !cur || cur.r != 'teacher' || !document.getElementById('lesson').classList.contains('on')) return stopLive();
  const r = await api(`/api/lessons/${liveId}/live`);
  if (!liveId) return;
  if (!r.ok) { stopLive(); return renderLessons() }
  liveData = r;
  drawLive();
}
function startLive(id) {
  stopLive();
  liveId = id;
  lessonSection.innerHTML = '<p>Загружаю…</p>';
  pollLive();
  liveTimer = setInterval(pollLive, 5000);
}
const pctOf = (a, b) => b ? Math.round(a / b * 100) : 0;
let liveTextsOpen = false;  // раскрытый список развёрнутых ответов не сворачивается при обновлении
function drawLive() {
  const d = liveData;
  if (!d) return;
  const det = lessonSection.querySelector('[data-live-texts]');
  if (det) liveTextsOpen = det.open;
  const proj = liveProjector, showRight = !proj || liveShowRight;
  const answeredAll = d.rows.filter(r => r.answered >= d.tasks.length).length;
  const card = t => {
    const quality = t.correct == null ? '' : `<div class="live-ok ${pctOf(t.correct, t.answered) >= 70 ? 'good' : pctOf(t.correct, t.answered) >= 40 ? 'mid' : 'bad'}">Верно: <b>${t.answered ? pctOf(t.correct, t.answered) + '%' : '—'}</b>${proj ? '' : ` (${t.correct} из ${t.answered})`}</div>`;
    const opts = t.type == 'choice' ? `<div class="live-opts">${t.options.map((o, k) => `<div class="live-opt${showRight && k == t.right ? ' right' : ''}"><span class="lo-text">${showRight && k == t.right ? '<span class="lo-mark">✓</span> ' : ''}${mathText(o)}</span><span class="lo-bar"><i style="width:${pctOf(t.counts[k], t.answered)}%"></i></span><b>${t.counts[k]}</b></div>`).join('')}</div>`
      : t.type == 'number' ? (showRight ? `<div class="meta">Правильный ответ: <b>${esc(t.right)}</b></div>` : '')
      : `<div class="meta">${proj ? 'Развёрнутый ответ' : 'Развёрнутый ответ — тексты ниже, под таблицей учеников'}</div>`;
    return `<div class="card live-task"><div class="row"><b>Задание ${t.idx + 1}</b><span class="tag">ответили ${t.answered} из ${d.students}</span></div><p class="live-q">${mathText(t.q)}</p><div class="bar"><i style="width:${pctOf(t.answered, d.students)}%"></i></div>${quality}${opts}</div>`;
  };
  const mark = (m, i) => !m ? '<td class="lm-none" title="Ещё не ответил">·</td>'
    : m.state == 'text' ? `<td class="lm-text" title="${esc(m.answer)}">📝</td>`
    : `<td class="lm-${m.state}" title="Ответ: ${esc(m.answer)}${m.mistakes ? ` · ошибок: ${m.mistakes}` : ''}">${m.state == 'ok' ? '✔' : '✖'}${m.mistakes ? `<sup>${m.mistakes}</sup>` : ''}</td>`;
  const table = proj ? '' : `<h3 style="margin:18px 0 8px">Ученики</h3><div class="gb-wrap"><table class="gb live-table"><thead><tr><th class="gb-name">Ученик</th>${d.tasks.map(t => `<th>${t.idx + 1}</th>`).join('')}<th>Готово</th></tr></thead><tbody>${d.rows.map(r => `<tr><th class="gb-name">${esc(r.student)}</th>${r.marks.map(mark).join('')}<td>${r.answered}/${d.tasks.length}</td></tr>`).join('')}</tbody></table></div>
${d.rows.some(r => r.marks.some(m => m && m.state == 'text')) ? `<details class="card" style="margin-top:12px" data-live-texts${liveTextsOpen ? ' open' : ''}><summary style="cursor:pointer;font-weight:600">📝 Развёрнутые ответы</summary>${d.tasks.filter(t => t.type == 'text').map(t => `<p style="margin-top:10px"><b>Задание ${t.idx + 1}.</b> ${mathText(t.q)}</p>${d.rows.filter(r => r.marks[t.idx]).map(r => `<div style="background:var(--bg);border-radius:10px;padding:8px 10px;margin:4px 0"><div class="meta">${esc(r.student)}</div><div style="white-space:pre-wrap;color:var(--ink)">${esc(r.marks[t.idx].answer)}</div></div>`).join('') || '<p class="meta">Пока никто не ответил.</p>'}`).join('')}</details>` : ''}
<p class="meta" style="margin-top:8px">✔ верно · ✖ неверно · 📝 развёрнутый ответ · «·» ещё не ответил. Наведите на значок, чтобы увидеть ответ.</p>`;
  lessonSection.innerHTML = `<div class="${proj ? 'live projector' : 'live'}">
<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap"><button class="btn alt" data-live-exit>← К уроку</button><button class="btn alt" data-live-proj aria-pressed="${proj}">${proj ? '✕ Выйти из режима проектора' : '🖥 На проектор'}</button>${proj ? `<button class="btn alt" data-live-right aria-pressed="${liveShowRight}">${liveShowRight ? 'Скрыть ответы' : 'Показать правильные ответы'}</button>` : ''}</div>
<h1 style="margin-top:14px">${esc(d.title)} <span class="tag">${esc(d.cls)}</span></h1>
<p class="meta"><span class="live-dot" aria-hidden="true"></span> Обновляется само каждые 5 секунд · ответили на всё: <b>${answeredAll} из ${d.students}</b>${proj ? ' · имена учеников на проекторе скрыты' : ''}</p>
<div class="live-grid">${d.tasks.map(card).join('')}</div>${table}</div>`;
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
<div class="imgpick"><label class="btn alt">🖼 Картинка к заданию<input type="file" accept="image/*" data-qimg-in hidden></label><span data-qimg-view class="meta"></span></div>
<label>Как ученик отвечает <select class="fld" data-qtype style="max-width:260px"><option value="number">Числом (проверится сам)</option><option value="text">Развёрнутый ответ</option><option value="choice">Выбор из вариантов</option></select></label>
<div data-show="number"><input class="fld" data-qa placeholder="Правильный ответ, например 16 или 0,25" aria-label="Правильный ответ"></div>
<div data-hintbox><input class="fld" data-qh placeholder="Подсказка — появится у ученика после 3 ошибок (можно не писать)" aria-label="Подсказка"></div>
<div data-show="text" hidden><p class="meta" style="margin:6px 0">Ученик напишет ответ своими словами, а вы поставите баллы в «Кто прошёл».</p><label>Сколько баллов за это задание (от 1 до 100) <input type="number" class="fld" data-qpts min="1" max="100" step="1" value="3" style="width:110px;margin:4px 0"></label></div>
<div data-show="choice" hidden><p class="meta" style="margin:6px 0">Отметьте кружком правильный вариант.</p><div data-opts></div><button class="btn alt" type="button" data-laddopt style="padding:4px 12px">+ вариант</button></div>`;
  document.getElementById('lqs').appendChild(div);
  attachMath(div.querySelector('[data-qtext]'));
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
  if (e.target.id == 'lsubjsel') { teachSubj = e.target.value; renderTeacherLessons() }
  if (e.target.matches('[data-qtype]')) {
    const block = e.target.closest('[data-q]');
    block.querySelectorAll('[data-show]').forEach(x => x.hidden = x.dataset.show != e.target.value);
    block.querySelector('[data-hintbox]').hidden = e.target.value == 'text';   // развёрнутый ответ проверяет учитель
  }
  if (e.target.matches('[data-lb]')) document.getElementById('lbankn').textContent = lessonSection.querySelectorAll('[data-lb]:checked').length;
  if (e.target.matches('[data-qimg-in]')) {  // картинка к своему заданию урока
    const block = e.target.closest('[data-q]'), view = block.querySelector('[data-qimg-view]'), f = e.target.files[0];
    e.target.value = '';
    if (!f) return;
    view.textContent = 'Загружаю…';
    uploadImage(f).then(r => {
      if (!r.ok) { view.textContent = r.error; return }
      block.dataset.img = r.name;
      view.innerHTML = `<span class="thumb"><img src="${imgUrl(r.name)}" alt="Картинка к заданию"><button type="button" class="thumb-rm" data-qimg-rm aria-label="Убрать картинку">✕</button></span>`;
    });
  }
});
lessonSection.addEventListener('click', async e => {
  if (e.target.closest('[data-lessons-back]')) { stopLive(); openLessonId = null; lessonKeep = true; return renderLessons() }
  const ls = e.target.closest('[data-lsubj]');
  if (ls) { stLessonSubj = ls.dataset.lsubj; lessonKeep = true; return renderLessons() }
  if (e.target.closest('[data-lsubjback]')) { stLessonSubj = null; lessonKeep = true; return renderLessons() }
  const lv = e.target.closest('[data-live]');
  if (lv) return startLive(+lv.dataset.live);
  if (e.target.closest('[data-live-exit]')) { const id = liveId; stopLive(); if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); return renderLesson(id) }
  if (e.target.closest('[data-live-proj]')) { liveProjector = !liveProjector; liveShowRight = false; drawLive(); if (liveProjector && lessonSection.requestFullscreen) lessonSection.requestFullscreen().catch(() => {}); else if (!liveProjector && document.fullscreenElement) document.exitFullscreen().catch(() => {}); return }
  if (e.target.closest('[data-live-right]')) { liveShowRight = !liveShowRight; return drawLive() }
  if (!cur || cur.r != 'teacher') return;
  if (e.target.closest('#laddq')) return addQuestionBlock();
  const addOpt = e.target.closest('[data-laddopt]');
  if (addOpt) return addOption(addOpt.closest('[data-q]'));
  const rmq = e.target.closest('[data-lrmq]');
  if (rmq) return rmq.closest('[data-q]').remove();
  const qir = e.target.closest('[data-qimg-rm]');
  if (qir) { const b = qir.closest('[data-q]'); delete b.dataset.img; b.querySelector('[data-qimg-view]').innerHTML = ''; return }
  const del = e.target.closest('[data-ldel]');
  if (del) {
    if (!confirm('Удалить урок? Ответы учеников на его задания тоже удалятся.')) return;
    await api('/api/lessons/' + del.dataset.ldel, 'DELETE', {});
    return renderTeacherLessons();
  }
  const rv = e.target.closest('[data-lrgo]');   // баллы за развёрнутый ответ
  if (rv) {
    const row = rv.closest('[data-lrev]'), [lid, sid, idx] = row.dataset.lrev.split(':'), inp = row.querySelector('[data-lrpts]'), msg = row.querySelector('[data-lrmsg]');
    const points = +inp.value;
    if (!inp.value.trim() || !Number.isInteger(points) || points < 0 || points > +inp.max) { msg.textContent = `Целое число от 0 до ${inp.max}.`; return }
    rv.disabled = true;
    const r = await api(`/api/lessons/${lid}/review`, 'POST', { student_id: +sid, idx: +idx, points });
    rv.disabled = false;
    msg.textContent = r.ok ? 'Сохранено ✓' : r.error;
    if (r.ok) rv.textContent = 'Исправить';
    return;
  }
  const who = e.target.closest('[data-lwho]');
  if (who) {
    const box = lessonSection.querySelector(`[data-lprog="${who.dataset.lwho}"]`);
    if (box.innerHTML) { box.innerHTML = ''; return }
    const r = await api(`/api/lessons/${who.dataset.lwho}/progress`);
    const rows = r.ok ? r.students : [];
    const score = x => x.max ? `${ptsText(x.points)} из ${x.max}${x.graded ? ` · верно ${x.score} из ${x.graded}` : ''}${x.pending ? ` · 📝 проверить: ${x.pending}` : ''}` : 'ответил';
    box.innerHTML = rows.length
      ? `<table style="margin-top:8px">${rows.map(x => `<tr><td>${esc(x.student)}</td><td>${x.done ? `<span class="tag" style="background:var(--ok);color:#fff">${score(x)}</span>` : x.answered ? `<span class="tag">закончено ${x.answered} из ${x.total}</span>` : x.mistakes.length ? '<span class="tag">решает</span>' : '<span class="tag" style="background:var(--rose)">не начал</span>'}${x.mistakes.length ? `<div class="meta">ошибок: ${x.mistakes.map(m => `№ ${m.idx + 1} — ${m.mistakes}${m.solved ? '' : ' (не решено)'}`).join(', ')}</div>` : ''}</td></tr>${x.texts && x.texts.length ? `<tr><td colspan="2">${x.texts.map(t => `<div style="background:var(--bg);border-radius:10px;padding:8px 10px;margin:4px 0"><div class="meta">Задание ${t.idx + 1}: ${mathText(t.q)}</div><div style="white-space:pre-wrap;color:var(--ink)">${esc(t.answer)}</div>${t.max ? `<div class="row" data-lrev="${who.dataset.lwho}:${x.id}:${t.idx}" style="justify-content:flex-start;gap:8px;flex-wrap:wrap;margin-top:6px"><label>Баллы <input type="number" class="fld" data-lrpts min="0" max="${t.max}" step="1" value="${t.pts ?? ''}" style="width:90px;margin:0" aria-label="Баллы за ответ"> из ${t.max}</label><button class="btn alt" data-lrgo>${t.pts == null ? 'Поставить' : 'Исправить'}</button><span class="meta" data-lrmsg role="status">${t.pts == null ? '' : 'проверено ✓'}</span></div>` : ''}</div>`).join('')}</td></tr>` : ''}`).join('')}</table>`
      : '<p>В классе пока нет учеников.</p>';
    return;
  }
  if (e.target.closest('#lsave')) {
    const fromBank = [...lessonSection.querySelectorAll('[data-lb]:checked')].map(i => { const t = T[+i.dataset.lb]; return { type: 'number', q: t.q, a: t.a, s: t.s || '', h: t.h || '', tag: t.tag } });
    const own = [...document.querySelectorAll('#lqs [data-q]')].map(b => {
      const type = b.querySelector('[data-qtype]').value, q = b.querySelector('[data-qtext]').value, img = b.dataset.img || '';
      if (type == 'number') return { type, q, a: b.querySelector('[data-qa]').value, h: b.querySelector('[data-qh]').value, img };
      if (type == 'text') return { type, q, img, pts: b.querySelector('[data-qpts]').value.trim() };
      // Варианты считаются по порядку без пустых — поправим номер правильного ответа
      const options = [...b.querySelectorAll('[data-opt]')].map(i => i.value);
      const marked = +((b.querySelector('input[type=radio]:checked') || {}).value || 0);
      const kept = options.map((o, i) => [o.trim(), i]).filter(x => x[0]);
      return { type, q, options: kept.map(x => x[0]), correct: Math.max(0, kept.findIndex(x => x[1] == marked)), h: b.querySelector('[data-qh]').value, img };
    });
    const body = { cls: lessonCls, subject: teachSubj || '', title: ltitle.value, day: lday.value, questions: [...fromBank, ...own] };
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
  const t = e.target.closest && e.target.closest('[data-open-lesson],[data-lsubj]');
  if (t && (e.key == 'Enter' || e.key == ' ') && t.tagName != 'BUTTON') { e.preventDefault(); t.click() }
});
