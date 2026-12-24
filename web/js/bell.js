// bell.js — Колокольчик: уведомления на сайте.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
// ---------- Уведомления на сайте: колокольчик в правом верхнем углу ----------
// Число непрочитанных обновляется раз в 30 секунд. Нажатие на уведомление открывает нужное место:
// задание, урок, работу ученика в «Проверке» или переписку.
let chkKeep = false;
const bellBtn = document.createElement('button');
bellBtn.id = 'bellbtn'; bellBtn.type = 'button';
bellBtn.setAttribute('aria-label', 'Уведомления'); bellBtn.setAttribute('aria-expanded', 'false'); bellBtn.setAttribute('aria-controls', 'bellpanel');
bellBtn.innerHTML = '<span aria-hidden="true">🔔</span><span class="badge" hidden></span>';
const bellPanel = document.createElement('div');
bellPanel.id = 'bellpanel'; bellPanel.hidden = true; bellPanel.setAttribute('role', 'dialog'); bellPanel.setAttribute('aria-label', 'Уведомления');
bellPanel.innerHTML = '<div class="row bell-head"><b>Уведомления</b><button class="btn alt" type="button" id="bellall">Прочитать все</button></div><div id="belllist"></div>';
document.body.append(bellBtn, bellPanel);
const bellList = bellPanel.querySelector('#belllist');
let bellItems = [];

function bellBadge(n) {
  const b = bellBtn.querySelector('.badge');
  b.textContent = n > 99 ? '99+' : n; b.hidden = !n;
  bellBtn.setAttribute('aria-label', n ? `Уведомления: непрочитанных ${n}` : 'Уведомления');
}
async function bellRefresh() {
  if (!cur) return;
  const r = await api('/api/notifications/count');
  if (r.ok && cur) bellBadge(r.unread);
}
setInterval(() => { if (cur && !document.hidden) bellRefresh() }, 30000);

const bellAgo = iso => {
  const min = Math.round((Date.now() - mskDate(iso)) / 60000);
  if (min < 1) return 'только что';
  if (min < 60) return `${min} мин назад`;
  if (min < 24 * 60) return `${Math.floor(min / 60)} ч назад`;
  return fmtTime(iso);
};
function bellDraw() {
  bellPanel.querySelector('#bellall').hidden = !bellItems.some(x => !x.read);
  bellList.innerHTML = bellItems.length
    ? bellItems.map(x => `<div class="bell-item go${x.read ? '' : ' new'}" data-bell="${x.id}" role="button" tabindex="0"><span class="ni" aria-hidden="true">${esc(x.icon)}</span><div class="grow"><div>${esc(x.text)}</div><div class="meta">${bellAgo(x.at)}</div></div>${x.read ? '' : '<span class="dot" aria-label="новое"></span>'}</div>`).join('')
    : '<p class="meta" style="padding:18px 14px;margin:0;text-align:center">Уведомлений пока нет.<br>Здесь появятся новые задания, оценки, ответы учителя и сообщения.</p>';
}
async function bellOpen() {
  bellPanel.hidden = false; bellBtn.setAttribute('aria-expanded', 'true');
  bellList.innerHTML = '<p class="meta" style="padding:14px;margin:0">Загружаем…</p>';
  const r = await api('/api/notifications');
  if (!r.ok) { bellList.innerHTML = `<p class="meta" style="padding:14px;margin:0">${esc(r.error || 'Не получилось загрузить.')}</p>`; return }
  bellItems = r.items; bellBadge(r.unread); bellDraw();
}
function bellClose() { bellPanel.hidden = true; bellBtn.setAttribute('aria-expanded', 'false') }

// Куда ведёт уведомление
function bellGo(t) {
  if (!cur || !t) return;
  if (t.go == 'homework' && cur.r == 'student' && t.hw) { hwOpenId = +t.hw; hwKeep = true; return go('homework') }
  if (t.go == 'lesson' && t.lesson && cur.r != 'parent') { openLessonId = +t.lesson; lessonKeep = true; return go('lesson') }
  if (t.go == 'checking' && cur.r == 'teacher' && t.hw) {
    chk = { subj: t.subject || '', cls: t.cls, hw: +t.hw, student: t.student ? +t.student : null }; chkKeep = true; return go('checking');
  }
  if (t.go == 'chat' && cur.r == 'student' && t.teacher) { chatTeacher = { id: +t.teacher, name: t.name || 'Учитель' }; chatKeep = true; return go('chat') }
  if (t.go == 'chat' && cur.r == 'teacher' && t.student) { chatStudent = { id: +t.student, who: t.who || 'Ученик', cls: t.cls }; chatClass = t.cls; chatKeep = true; return go('chat') }
  if (document.getElementById(t.go)) go(t.go);
}

bellBtn.onclick = () => bellPanel.hidden ? bellOpen() : bellClose();
bellPanel.querySelector('#bellall').onclick = async () => {
  const r = await api('/api/notifications/read', 'POST', { all: true });
  if (!r.ok) return;
  bellItems.forEach(x => x.read = true); bellBadge(0); bellDraw();
};
bellList.addEventListener('click', async e => {
  const el = e.target.closest('[data-bell]');
  if (!el) return;
  const item = bellItems.find(x => x.id == el.dataset.bell);
  bellClose();
  if (item && !item.read) { item.read = true; api('/api/notifications/read', 'POST', { ids: [item.id] }).then(bellRefresh) }
  if (item) bellGo(item.target);
});
bellList.addEventListener('keydown', e => {
  const t = e.target.closest('[data-bell]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
});
document.addEventListener('click', e => {
  if (!bellPanel.hidden && !e.target.closest('#bellpanel') && !e.target.closest('#bellbtn')) bellClose();
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !bellPanel.hidden) { bellClose(); bellBtn.focus() } });
