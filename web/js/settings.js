// settings.js — Настройки, профиль учителя, копирование в другой класс.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
// ---------- Настройки: тема и уведомления (хранятся на сервере) ----------
function applyTheme(t) {
  document.documentElement.dataset.theme = t; dk.checked = t == 'dark';
  // цвет строки состояния телефона — под выбранную тему, а не под тему системы
  document.querySelectorAll('meta[name="theme-color"]').forEach(m => m.content = t == 'dark' ? '#1f2623' : '#f3f5f1');
}
async function loadSettings() {
  const r = await api('/api/settings');
  if (!r.ok || !cur) return;
  mySettings = r.settings;
  applyTheme(mySettings.theme);
}

let tgWait = null;   // пока пользователь подключает Telegram — проверяем, получилось ли
async function renderSettings() {
  if (!cur) return;
  const r = await api('/api/settings');
  if (!r.ok) return;
  const st = mySettings = r.settings, tg = st.telegram, student = cur.r == 'student';
  applyTheme(st.theme);
  const flags = student
    ? [['remind_new_hw', 'Новое домашнее задание', 'Сообщим, как только учитель выдаст задание'],
       ['remind_deadline', 'Напоминание о сроке сдачи', 'В Telegram накануне срока после 16:00, если задание ещё не сделано']]
    : [['tg_messages', 'Новые сообщения учеников', 'Без текста сообщения — только кто написал и ссылка на сайт'],
       ['tg_submissions', 'Развёрнутые ответы на проверку', 'Когда ученик отправит ответ, который проверяете вы']];
  setbox.innerHTML = `<div class="card" style="margin-top:14px"><h3>🔔 Уведомления</h3>
${flags.map(([k, name, hint]) => `<div class="sw" style="display:block;margin:10px 0"><label><input type="checkbox" data-flag="${k}" ${st[k] ? 'checked' : ''}> ${name}</label><div style="margin:2px 0 0 26px;color:var(--mute);font-size:14px">${hint}</div></div>`).join('')}
</div>
<div class="card" style="margin-top:14px"><h3>✈️ Telegram</h3>${
    !tg.available ? '<p>Уведомления в Telegram пока не включены на сервере школы.</p>'
    : tg.linked ? `<p><span class="tag" style="background:var(--ok);color:#fff">Подключён</span> Уведомления приходят в Telegram.</p><button class="btn alt" id="tgoff">Отключить Telegram</button>`
    : `<p>Подключите Telegram, чтобы уведомления приходили на телефон. Откроется бот школы — нажмите в нём «Запустить».</p><button class="btn" id="tgon">Подключить Telegram</button><p id="tgmsg" class="meta" style="min-height:1.2em;margin-top:8px"></p>`}</div>`;
  renderScaleCard();
}
// Учитель: пороги автоматической оценки
async function renderScaleCard() {
  if (!cur || cur.r != 'teacher') return;
  const r = await api('/api/grades/scale');
  if (!r.ok) return;
  const sc = r.scale;
  const box = document.createElement('div');
  box.className = 'card'; box.style.marginTop = '14px'; box.id = 'scalecard';
  box.innerHTML = `<h3>🎓 Оценки по проценту выполнения</h3><p>Когда работа закончена, оценка ставится сама. В «Проверке» вы можете поставить свою — она заменит автоматическую.</p>
<div class="scale-row">${[['t5', 5], ['t4', 4], ['t3', 3]].map(([k, g]) => `<label><span class="grade g${g}">${g}</span> от <input type="number" class="fld" min="1" max="100" data-sc="${k}" value="${sc[k]}" aria-label="Оценка ${g} от скольки процентов"> %</label>`).join('')}<span><span class="grade g2">2</span> ниже</span></div>
<button class="btn" id="scsave">Сохранить</button> <button class="btn alt" id="screset">Как было: ${r.default.t5} / ${r.default.t4} / ${r.default.t3}</button> <span id="scmsg" class="meta" role="status"></span>`;
  const old = document.getElementById('scalecard');
  if (old) old.replaceWith(box); else setbox.appendChild(box);
}
setbox.addEventListener('click', async e => {
  const save = e.target.closest('#scsave'), reset = e.target.closest('#screset');
  if (!save && !reset) return;
  const v = k => +setbox.querySelector(`[data-sc="${k}"]`).value;
  const body = reset ? { t5: 85, t4: 65, t3: 45 } : { t5: v('t5'), t4: v('t4'), t3: v('t3') };
  const r = await api('/api/grades/scale', 'POST', body);
  const msg = document.getElementById('scmsg');
  if (!r.ok) { msg.style.color = 'var(--bad)'; msg.textContent = r.error; return }
  await renderScaleCard();
  document.getElementById('scmsg').textContent = 'Сохранено ✓';
});
setbox.addEventListener('change', async e => {
  const f = e.target.closest('[data-flag]');
  if (!f) return;
  const r = await api('/api/settings', 'POST', { [f.dataset.flag]: f.checked });
  if (r.ok) mySettings = r.settings; else f.checked = !f.checked;
});
setbox.addEventListener('click', async e => {
  if (e.target.closest('#tgon')) {
    const r = await api('/api/settings/telegram', 'POST', {});
    const msg = document.getElementById('tgmsg');
    if (!r.ok) { msg.textContent = r.error; return }
    window.open(r.url, '_blank', 'noopener');
    msg.innerHTML = `Если бот не открылся — <a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" style="color:var(--sage-d)">откройте ссылку</a>. Ждём подключения…`;
    clearInterval(tgWait);
    let tries = 0;
    tgWait = setInterval(async () => {  // 5 минут проверяем, нажал ли «Запустить»
      if (++tries > 100 || !cur || !document.getElementById('settings').classList.contains('on')) return clearInterval(tgWait);
      const s2 = await api('/api/settings');
      if (s2.ok && s2.settings.telegram.linked) { clearInterval(tgWait); renderSettings() }
    }, 3000);
  }
  if (e.target.closest('#tgoff')) {
    if (!confirm('Отключить уведомления в Telegram?')) return;
    await api('/api/settings/telegram', 'DELETE', {});
    renderSettings();
  }
});

// ---------- Профиль учителя: ФИО и предметы (можно поменять) ----------
function drawTeacherCard(user) {
  const subs = user.subjects || [];
  pcard.innerHTML = `<h3 style="margin:0">${esc([user.surname, user.name, user.patronymic].filter(Boolean).join(' '))}</h3><span style="color:var(--mute)">Учитель${subs.length ? ' · ' + subs.map(esc).join(', ') : ''}</span>
<details style="margin-top:12px"${subs.length ? '' : ' open'}><summary style="cursor:pointer;font-weight:600">${subs.length ? 'Изменить предметы' : '⚠️ Укажите предмет, который вы ведёте'}</summary>
<label style="display:block;margin-top:8px">Предметы (если несколько — через запятую)<input class="fld" id="psubj" value="${esc(subs.join(', '))}" autocomplete="off"></label>
<button class="btn" id="psubjsave">Сохранить</button> <span id="psubjmsg" class="meta" role="status"></span></details>`;
  attachSubjectHints(document.getElementById('psubj'));
}
pcard.addEventListener('click', async e => {
  if (!e.target.closest('#psubjsave') || !cur || cur.r != 'teacher') return;
  const r = await api('/api/profile/subjects', 'POST', { subjects: document.getElementById('psubj').value });
  const msg = document.getElementById('psubjmsg');
  if (!r.ok) { msg.style.color = 'var(--bad)'; msg.textContent = r.error; return }
  cur.user.subjects = r.subjects;
  drawTeacherCard(cur.user);
  fillSubjectSelect();
  document.getElementById('psubjmsg').textContent = 'Сохранено ✓';
});
// Предмет в форме ДЗ: один — пишем текстом, несколько — выбор, ни одного — просим указать в профиле
function fillSubjectSelect() {
  const subs = (cur && cur.user.subjects) || [];
  const box = document.getElementById('hwsubjbox');
  if (!box) return;
  box.innerHTML = subs.length > 1
    ? `<label>Предмет <select id="hwsubj" class="fld" style="max-width:240px">${subs.map(x => `<option>${esc(x)}</option>`).join('')}</select></label>`
    : subs.length ? `<span class="meta">Предмет: <b style="color:var(--ink)">${esc(subs[0])}</b></span>`
    : `<span class="meta">⚠️ Предмет не указан — <a href="#" data-go="profile" style="color:var(--sage-d)">укажите его в «Профиле»</a>, чтобы ученики видели, по какому он предмету.</span>`;
}

// ---------- Копирование в другой класс: ДЗ, урок, темы теории ----------
const otherClasses = from => myClasses.filter(c => c != from);
const copyBtn = (kind, id, from) => otherClasses(from).length ? `<button class="btn alt" data-copy="${kind}:${id}:${esc(from)}" title="Скопировать в другой свой класс">Копировать</button>` : '';
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-copy]');
  if (b && cur && cur.r == 'teacher') {
    const [kind, id, from] = b.dataset.copy.split(':');
    const host = b.closest('[data-hwcard], .list-row');
    const old = host.nextElementSibling && host.nextElementSibling.matches('.copybox') ? host.nextElementSibling : host.querySelector(':scope > .copybox');
    if (old) { old.remove(); return }
    const box = document.createElement('div');
    box.className = 'copybox';
    box.dataset.copyTarget = `${kind}:${id}`;
    box.innerHTML = `<label>Скопировать в класс <select class="fld">${otherClasses(from).map(c => `<option>${esc(c)}</option>`).join('')}</select></label><button class="btn" data-copy-go>Скопировать</button><span class="meta" data-copy-msg role="status"></span>
<p class="meta" style="margin:6px 0 0">${kind == 'hw' ? 'Ученики того класса получат задание (и уведомление, если включили его). Решения учеников не копируются.' : 'Скопируются задания урока. Ответы учеников не копируются.'}</p>`;
    if (host.matches('[data-hwcard]')) host.appendChild(box); else host.after(box);
    return;
  }
  const go = e.target.closest('[data-copy-go]');
  if (go && cur && cur.r == 'teacher') {
    const box = go.closest('.copybox'), [kind, id] = box.dataset.copyTarget.split(':'), cls = box.querySelector('select').value;
    const msg = box.querySelector('[data-copy-msg]');
    go.disabled = true;
    const r = await api(kind == 'hw' ? `/api/homework/${id}/copy` : `/api/lessons/${id}/copy`, 'POST', { cls });
    go.disabled = false;
    msg.textContent = r.ok ? `✓ Скопировано в ${cls}` : r.error;
  }
});
