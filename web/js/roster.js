// roster.js — Учитель, раздел «Ученики»: код класса, загрузка списка из Excel, листок с паролями для печати.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
let rosterCheck = null;   // что прочиталось из файла: {cls, rows, free}
let rosterDone = {};      // созданные аккаунты с паролями: {класс: [...]} — только в памяти страницы, до выхода

function rosterReset() { rosterCheck = null; rosterDone = {}; const old = document.getElementById('printcards'); if (old) old.remove() }

// Рисует блок под заголовком «Ученики 9А». Вызывается из renderStudents()
async function drawRoster() {
  const box = document.getElementById('rosterbox'), cls = studCls;
  if (!box || !cls) return;
  const r = await api('/api/class-code?cls=' + encodeURIComponent(cls));
  if (!box.isConnected || cls != studCls) return;   // пока ждали ответ, открыли другой класс
  const code = !r.ok ? `<p style="color:var(--bad)">${esc(r.error)}</p>` : r.code
    ? `<p>Ученики сами регистрируются с этим кодом. Без него в класс не попасть.</p>
<p class="classcode" id="classcode">${esc(r.code)}</p>
<div class="btnrow"><button class="btn alt" data-code="copy" type="button">Скопировать</button><button class="btn alt" data-code="new" type="button">Новый код</button><button class="btn alt" data-code="close" type="button">Закрыть регистрацию</button></div>`
    : `<p>Регистрация в класс закрыта: сам записаться никто не может. Добавить учеников можно списком из Excel.</p>
<div class="btnrow"><button class="btn" data-code="new" type="button">Открыть регистрацию</button></div>`;
  box.innerHTML = `<div class="grid" style="margin-top:12px"><div class="card"><h3>🔑 Код класса ${esc(cls)}</h3>${code}<p class="meta" id="codemsg" role="status"></p></div>
<div class="card"><h3>📄 Список из Excel</h3><p>Загрузите таблицу с фамилиями и именами — платформа создаст аккаунты и временные пароли.</p>
<div class="btnrow"><label class="btn">Выбрать файл<input type="file" id="rosterfile" accept=".xlsx" hidden></label><a class="btn alt" href="/api/students/template.xlsx" style="text-decoration:none">Скачать образец</a></div><p id="rostererr" role="alert" style="color:var(--bad);margin-bottom:0"></p></div></div>
<div id="rosterlist"></div>`;
  drawRosterList();
}

function drawRosterList() {
  const box = document.getElementById('rosterlist');
  if (!box) return;
  const done = rosterDone[studCls];
  if (rosterCheck && rosterCheck.cls == studCls) {
    const rows = rosterCheck.rows;
    const mark = { new: '', exists: 'var(--mute)', check: 'var(--ink)', bad: 'var(--bad)' };
    box.innerHTML = `<div class="card" style="margin-top:12px"><h3>Проверьте список для ${esc(studCls)}</h3>
<p>Прочитано строк: ${rows.length}. Свободных мест в классе: ${rosterCheck.free}. Снимите галочку с тех, кого добавлять не нужно.</p>
<div style="overflow-x:auto"><table><tr><th></th><th>Фамилия</th><th>Имя</th><th></th></tr>${rows.map((x, i) => {
      const can = x.status == 'new' || x.status == 'check';
      return `<tr><td><input type="checkbox" data-rrow="${i}" aria-label="Добавить: ${esc(x.surname + ' ' + x.name)}"${x.status == 'new' ? ' checked' : ''}${can ? '' : ' disabled'}></td><td>${esc(x.surname)}</td><td>${esc(x.name)}</td><td class="meta" style="color:${mark[x.status]}">${esc(x.note)}</td></tr>`;
    }).join('')}</table></div>
<div class="btnrow"><button class="btn" id="rostercreate" type="button"></button><button class="btn alt" id="rostercancel" type="button">Отмена</button></div><p id="rostercerr" role="alert" style="color:var(--bad);margin-bottom:0"></p></div>`;
    rosterCount();
  } else if (done) {
    box.innerHTML = `<div class="card" style="margin-top:12px;border-color:var(--sage-d)"><h3>✓ Создано аккаунтов: ${done.length}</h3>
<p style="color:var(--ink)"><b>Распечатайте листок сейчас.</b> Пароли видны, пока вы не обновили страницу и не вышли. Потом останется только «Сбросить пароль» у каждого ученика.</p>
<div style="overflow-x:auto"><table><tr><th>Фамилия</th><th>Имя</th><th>Временный пароль</th></tr>${done.map(x => `<tr><td>${esc(x.surname)}</td><td>${esc(x.name)}</td><td style="font-family:ui-monospace,Menlo,monospace">${esc(x.password)}</td></tr>`).join('')}</table></div>
<div class="btnrow"><button class="btn" id="rosterprint" type="button">🖨 Распечатать листок</button><button class="btn alt" id="rosterhide" type="button">Скрыть пароли</button></div></div>`;
  } else box.innerHTML = '';
}

const rosterPicked = () => [...document.querySelectorAll('#rosterlist [data-rrow]:checked')].map(x => rosterCheck.rows[+x.dataset.rrow]);
function rosterCount() {
  const n = rosterPicked().length, b = document.getElementById('rostercreate');
  b.textContent = `Создать аккаунты (${n})`; b.disabled = !n;
}

// Листок: карточки, которые можно разрезать и раздать. На печать уходит только он.
function printRoster(cls, list) {
  const old = document.getElementById('printcards');
  if (old) old.remove();
  const el = document.createElement('div');
  el.id = 'printcards';
  el.innerHTML = `<h1>${esc(cls)}: вход на платформу «Вектор успеха»</h1><div class="pcards">${list.map(x => `<div class="pcard"><b>${esc(x.surname)} ${esc(x.name)}</b>
<div>Сайт: ${esc(location.host)}</div><div>Фамилия: ${esc(x.surname)}</div><div>Имя: ${esc(x.name)}</div><div>Класс: ${esc(cls)}</div>
<div>Временный пароль: <span class="ppw">${esc(x.password)}</span></div><small>Выбери «Ученик» → «Вход». При первом входе придумай свой пароль и никому его не говори.</small></div>`).join('')}</div>`;
  document.body.append(el);
  document.body.classList.add('printing');
  window.print();
}
window.addEventListener('afterprint', () => { document.body.classList.remove('printing'); const el = document.getElementById('printcards'); if (el) el.remove() });

slist.addEventListener('change', async e => {
  if (e.target.matches('[data-rrow]')) return rosterCount();
  if (e.target.id != 'rosterfile') return;
  const f = e.target.files[0], err = document.getElementById('rostererr'), cls = studCls;
  e.target.value = '';
  if (!f) return;
  err.style.color = 'var(--mute)'; err.textContent = 'Читаю файл…';
  const form = new FormData();
  form.append('cls', cls); form.append('file', f, f.name);
  let r;
  try {
    r = await (await fetch('/api/students/import/check', { method: 'POST', body: form, headers: { 'X-Vektor': '1' } })).json();
  } catch (e2) { r = { ok: false, error: 'Не удалось загрузить файл. Проверьте интернет.' } }
  err.style.color = 'var(--bad)'; err.textContent = r.ok ? '' : r.error;
  if (!r.ok) return;
  rosterCheck = r;
  drawRosterList();
  document.getElementById('rosterlist').scrollIntoView({ behavior: 'smooth', block: 'start' });
});

slist.addEventListener('click', async e => {
  const c = e.target.closest('[data-code]');
  if (c) {
    const cls = studCls, act = c.dataset.code, msg = document.getElementById('codemsg');
    if (act == 'copy') {
      try { await navigator.clipboard.writeText(document.getElementById('classcode').textContent); msg.textContent = '✓ Код скопирован' }
      catch (e2) { msg.textContent = 'Не получилось скопировать — выделите код и скопируйте вручную.' }
      return;
    }
    if (act == 'close' && !confirm(`Закрыть регистрацию в ${cls}? Код перестанет работать. Уже записанные ученики останутся.`)) return;
    if (act == 'new' && document.getElementById('classcode') && !confirm(`Сделать новый код для ${cls}? Старый перестанет работать. Уже записанные ученики останутся.`)) return;
    const r = await api('/api/class-code', 'POST', { cls, action: act });
    if (!r.ok) { msg.textContent = r.error; return }
    return drawRoster();
  }
  if (e.target.closest('#rostercancel')) { rosterCheck = null; return drawRosterList() }
  if (e.target.closest('#rosterhide')) { if (confirm('Скрыть пароли? Больше их посмотреть нельзя.')) { delete rosterDone[studCls]; drawRosterList() } return }
  if (e.target.closest('#rosterprint')) return printRoster(studCls, rosterDone[studCls]);
  const b = e.target.closest('#rostercreate');
  if (!b) return;
  const cls = studCls, rows = rosterPicked().map(x => ({ surname: x.surname, name: x.name }));
  b.disabled = true; b.textContent = 'Создаю…';
  const r = await api('/api/students/import', 'POST', { cls, rows });
  if (!r.ok) { rosterCount(); document.getElementById('rostercerr').textContent = r.error; return }
  rosterCheck = null;
  rosterDone[cls] = [...(rosterDone[cls] || []), ...r.students];
  await renderStudents();
});
