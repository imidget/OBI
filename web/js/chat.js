// chat.js — Чат ученика с учителем.
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
// ---------- Чат с преподавателем ----------
// У каждого ученика отдельная переписка с каждым учителем его класса.
// Учитель: класс → ученик → переписка. Ученик: учитель → переписка.
// Новые сообщения подгружаются каждые 8 секунд, пока открыт раздел чата.
let chatStudent = null;   // у учителя: с кем открыта переписка {id, who, cls}
let chatClass = '';       // у учителя: выбранный класс (второй шаг)
let chatTeacher = null;   // у ученика: с каким учителем открыта переписка {id, name}
let chatKeep = false;     // true — открыть чат сразу на нужной переписке (из «Учеников» или с главной)
let chatLastId = 0;       // последнее показанное сообщение — дальше спрашиваем только новые

const chatCard = msgs.closest('.card');
const chatPicker = document.createElement('div');   // выбор класса / ученика / учителя
chatCard.before(chatPicker);
const chatHead = document.createElement('div');     // «← назад» и с кем переписка
chatHead.className = 'row';
chatHead.style.cssText = 'justify-content:flex-start;gap:10px;margin-bottom:4px';
chatCard.prepend(chatHead);

const fmtTime = iso => { const d = mskDate(iso); return d.toLocaleDateString('ru-RU', { timeZone: 'Europe/Moscow', day: 'numeric', month: 'short' }) + ', ' + d.toLocaleTimeString('ru-RU', { timeZone: 'Europe/Moscow', hour: '2-digit', minute: '2-digit' }) };
const unreadTag = n => n ? `<span class="tag" style="background:var(--sage-d);color:var(--card)">${n} ${plural(n, 'новое', 'новых', 'новых')}</span>` : '';

function addChatMessages(list) {
  for (const m of list) {
    const div = document.createElement('div');
    div.className = 'msg' + (m.mine ? ' me' : '');
    const head = document.createElement('div');
    head.style.cssText = 'font-size:12px;opacity:.7;margin-bottom:2px';
    const student = chatStudent ? chatStudent.who.split(',')[0] : 'Ученик'; // у учителя — имя ученика
    head.textContent = (m.mine ? 'Вы' : (m.from || student)) + ' · ' + fmtTime(m.created);
    const body = document.createElement('div');
    body.style.whiteSpace = 'pre-wrap';
    // Пометка в начале сообщения от платформы (🎁 покупка, 🤖 вопрос от бота) — иконкой; сам текст экранирован, HTML не выполнится
    const mark = m.text.match(/^(🎁|🤖) /u);
    body.innerHTML = mark ? em(mark[1]) + ' ' + esc(m.text.slice(mark[0].length)) : esc(m.text);
    div.append(head, body);
    msgs.appendChild(div);
    chatLastId = Math.max(chatLastId, m.id);
  }
  if (list.length) msgs.scrollTop = msgs.scrollHeight;
}

const inThread = () => cur && (cur.r == 'teacher' ? !!chatStudent : !!chatTeacher);

async function openChat() {
  if (!cur) return;
  const teacher = cur.r == 'teacher';
  document.querySelector('#chat h1').textContent = teacher ? 'Чат с учениками' : 'Чат с преподавателем';
  if (!chatKeep) { chatStudent = null; chatTeacher = null; chatClass = '' } // из меню — с первого шага выбора
  chatKeep = false;
  if (inThread()) return openThread();
  chatCard.hidden = true;
  chatPicker.hidden = false;
  await renderChatPicker();
  updateUnread();
}

async function renderChatPicker() {
  if (!cur) return;
  if (cur.r == 'student') {
    const r = await api('/api/chat/teachers');
    const list = r.ok ? r.teachers : [];
    chatPicker.innerHTML = list.length
      ? `<p style="color:var(--mute);margin-top:0">Выберите преподавателя.</p><div class="card">${list.map(t => `<div class="list-row go" data-chatteacher="${t.id}" data-name="${esc(t.name)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">👩‍🏫</span><div class="grow"><b>${esc(t.full_name || t.name)}</b> ${unreadTag(t.unread)}${(t.subjects || []).length ? `<div class="meta">${t.subjects.map(esc).join(', ')}</div>` : ''}<div class="meta">${t.last_text ? (t.last_mine ? 'Вы: ' : '') + esc(t.last_text) : 'Переписки пока нет'}</div></div></div>`).join('')}</div>`
      : emptyState('👩‍🏫', 'Учитель для вашего класса пока не добавлен', 'Когда учитель добавит ваш класс на платформе, вы сможете написать ему здесь. А с вопросами о платформе поможет бот 💬 в правом нижнем углу.', '', '');
    return;
  }
  if (!chatClass) {  // шаг 1: класс
    const r = await api('/api/chat/classes');
    const list = r.ok ? r.classes : [];
    chatPicker.innerHTML = list.length
      ? `<p style="color:var(--mute);margin-top:0">Выберите класс.</p><div class="grid">${list.map(c => `<div class="card go" data-chatcls="${esc(c.cls)}" role="button" tabindex="0"><h3>${esc(c.cls)}</h3><p>${c.unread ? '' : 'Новых сообщений нет'}</p>${unreadTag(c.unread)}</div>`).join('')}</div>`
      : emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь появятся переписки с их учениками.', 'Добавить класс', 'students');
    return;
  }
  const r = await api('/api/chat/students?cls=' + encodeURIComponent(chatClass));  // шаг 2: ученик
  if (!r.ok) { chatClass = ''; return renderChatPicker() }
  const list = r.students;
  chatPicker.innerHTML = `<div class="row" style="justify-content:flex-start;gap:10px;margin-bottom:12px"><button class="btn alt" data-chatback="classes">← Классы</button><h2 style="margin:0">${esc(chatClass)}</h2></div>`
    + (list.length
      ? `<div class="card">${list.map(t => `<div class="list-row go" data-chatstudent="${t.student_id}" data-who="${esc(t.student + ', ' + t.cls)}" role="button" tabindex="0"><span class="ni" aria-hidden="true">🧑‍🎓</span><div class="grow"><b>${esc(t.student)}</b> ${unreadTag(t.unread)}<div class="meta">${t.last_text ? (t.last_from_student ? '' : 'Вы: ') + esc(t.last_text) : 'Переписки пока нет — можно написать первым'}</div></div></div>`).join('')}</div>`
      : emptyState('🧑‍🎓', `В классе ${esc(chatClass)} пока нет учеников`, 'Ученики появятся здесь, когда зарегистрируются и укажут этот класс.', '', ''));
}

async function openThread() {
  const teacher = cur.r == 'teacher';
  chatPicker.hidden = true;
  chatCard.hidden = false;
  chatHead.innerHTML = teacher
    ? `<button class="btn alt" data-chatback="students">← ${esc(chatStudent.cls || 'Ученики')}</button><h3 style="margin:0">${esc(chatStudent.who)}</h3>`
    : `<button class="btn alt" data-chatback="teachers">← Учителя</button><h3 style="margin:0">${esc(chatTeacher.name)}</h3>`;
  msgs.innerHTML = ''; chatLastId = 0;
  cin.disabled = csend.disabled = false;
  await pollChat();
  if (!msgs.children.length) msgs.innerHTML = `<div class="msg" data-empty>${teacher ? 'Переписки пока нет. Напишите ученику первым.' : 'Здравствуйте! Напишите, где возникли сложности, — учитель ответит здесь.'}</div>`;
  updateUnread();
  cin.focus();
}

async function pollChat() {
  if (!inThread()) return;
  const q = '?after=' + chatLastId + (cur.r == 'teacher' ? '&student=' + chatStudent.id : '&teacher=' + chatTeacher.id);
  const r = await api('/api/messages' + q);
  if (!r.ok) return;
  if (r.messages.length) msgs.querySelectorAll('[data-empty]').forEach(x => x.remove());
  addChatMessages(r.messages);
}

// Выбор в списках и «← назад»
document.getElementById('chat').addEventListener('click', e => {
  const c = e.target.closest('[data-chatcls]');
  if (c) { chatClass = c.dataset.chatcls; renderChatPicker(); return }
  const st = e.target.closest('[data-chatstudent]');
  if (st) { chatStudent = { id: +st.dataset.chatstudent, who: st.dataset.who, cls: chatClass }; openThread(); return }
  const t = e.target.closest('[data-chatteacher]');
  if (t) { chatTeacher = { id: +t.dataset.chatteacher, name: t.dataset.name }; openThread(); return }
  const back = e.target.closest('[data-chatback]');
  if (!back) return;
  const to = back.dataset.chatback;
  if (to == 'classes') chatClass = '';
  if (to == 'students') { chatClass = chatStudent && chatStudent.cls || chatClass; chatStudent = null }
  if (to == 'teachers') chatTeacher = null;
  chatCard.hidden = true; chatPicker.hidden = false;
  renderChatPicker();
});
document.getElementById('chat').addEventListener('keydown', e => {
  const t = e.target.closest && e.target.closest('[data-chatcls], [data-chatstudent], [data-chatteacher]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
});

async function sendChat() {
  const text = cin.value.trim();
  if (!text || csend.disabled || !inThread()) return;
  csend.disabled = true;
  const body = cur.r == 'teacher' ? { text, student_id: chatStudent.id } : { text, teacher_id: chatTeacher.id };
  const r = await api('/api/messages', 'POST', body);
  csend.disabled = false;
  if (!r.ok) { alertChat(r.error); return }
  cin.value = '';
  msgs.querySelectorAll('[data-empty]').forEach(x => x.remove());
  await pollChat();
  cin.focus();
}
function alertChat(text) {
  const div = document.createElement('div');
  div.className = 'msg'; div.style.color = 'var(--bad)'; div.textContent = text;
  msgs.appendChild(div); msgs.scrollTop = msgs.scrollHeight;
}
csend.onclick = sendChat;
cin.onkeydown = e => { if (e.key == 'Enter') sendChat() };

// Счётчик непрочитанных рядом с пунктом меню «Чат с преподавателем»
async function updateUnread() {
  if (!cur || cur.r == 'parent') return;
  const r = await api('/api/messages/unread');
  if (!r.ok) return;
  const label = cur.r == 'teacher' ? 'Чат с учениками' : 'Чат с преподавателем';
  const b = nav.querySelector('[data-go=chat] .nl');
  if (b) b.textContent = label + (r.unread ? ` (${r.unread})` : '');
  const badge = document.querySelector('#tabbar [data-go=chat] .badge'); // нижняя панель на телефоне
  if (badge) { badge.textContent = r.unread > 99 ? '99+' : r.unread; badge.hidden = !r.unread }
}
setInterval(() => {
  if (!cur) return;
  if (document.getElementById('chat').classList.contains('on')) {
    if (inThread()) pollChat(); else renderChatPicker(); // в списке — обновляем счётчики новых
  }
  updateUnread();
}, 8000);
