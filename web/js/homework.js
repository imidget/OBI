// homework.js — Домашние задания: выдача (учитель), картинки, решение (ученик).
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
// ---------- Домашние задания ----------
let customT = [];
const bankItems = () => T.map(t => ({ tag: t.tag, q: t.q, a: t.a, s: t.s, type: 'number' })).concat(customT);
function renderBank() {
  const on = new Set([...hwbank.querySelectorAll('input:checked')].map(i => +i.dataset.b));
  hwbank.innerHTML = bankItems().map((t, i) => `<label style="display:flex;gap:10px;align-items:flex-start;margin:8px 0;color:var(--ink)"><input type="checkbox" data-b="${i}" ${on.has(i) || i >= T.length && i == T.length + customT.length - 1 && hwbank.dataset.new ? 'checked' : ''}><span><span class="tag" style="margin-right:6px">${esc(t.tag)}</span>${t.img ? '🖼 ' : ''}${mathText(t.q)}</span></label>`).join('');
  hwbank.dataset.new = '';
}
hwctext.onchange = () => { hwca.hidden = hwctext.checked }; // развёрнутому ответу число не нужно
hwcadd.onclick = () => {
  const q = hwcq.value.trim(), a = hwca.value.trim(), text = hwctext.checked;
  if (!q || (!a && !text)) { hwerr.textContent = 'Для своего задания нужны текст и ответ (или отметка «развёрнутый ответ»).'; return }
  hwerr.textContent = '';
  customT.push({ tag: text ? 'Развёрнутый ответ' : 'Своё', q, a: text ? '' : a, s: '', type: text ? 'text' : 'number', img: hwcImg });
  hwcImg = ''; drawHwcImg();
  hwcq.value = hwca.value = ''; hwctext.checked = false; hwca.hidden = false; hwbank.dataset.new = '1'; renderBank();
};
renderBank();

// ---------- Картинки: к заданию (учитель) и фото решения (ученик) ----------
// Перед отправкой большие фото с телефона уменьшаются прямо в браузере — так быстрее и экономнее.
async function shrinkImage(file) {
  if (!/^image\//.test(file.type)) return file;
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: 'from-image' });
    const k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
    if (k == 1 && file.size < 2.5e6) return file;
    const c = document.createElement('canvas');
    c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
    c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
    const png = file.type == 'image/png';
    return await new Promise(res => c.toBlob(b => res(b || file), png ? 'image/png' : 'image/jpeg', 0.85));
  } catch (e) { return file }
}
async function uploadImage(file) {
  const form = new FormData();
  form.append('image', await shrinkImage(file), file.name || 'image.jpg');
  try {
    const r = await fetch('/api/images', { method: 'POST', body: form, headers: { 'X-Vektor': '1' } });
    return await r.json();
  } catch (e) { return { ok: false, error: 'Не удалось загрузить картинку. Проверьте интернет.' } }
}
const imgUrl = n => '/api/images/' + encodeURIComponent(n);
const taskImg = n => n ? `<a href="${imgUrl(n)}" target="_blank" rel="noopener" class="task-img-link" title="Открыть крупно"><img class="task-img" src="${imgUrl(n)}" alt="Рисунок к заданию" loading="lazy"></a>` : '';
const photoThumbs = (list, rmKey) => (list || []).map((n, k) => `<span class="thumb"><a href="${imgUrl(n)}" target="_blank" rel="noopener" title="Открыть крупно"><img src="${imgUrl(n)}" alt="Фото решения ${k + 1}" loading="lazy"></a>${rmKey ? `<button type="button" class="thumb-rm" data-photo-rm="${rmKey}:${k}" aria-label="Убрать фото ${k + 1}">✕</button>` : ''}</span>`).join('');

// Картинка к своему заданию в ДЗ
let hwcImg = '';
function drawHwcImg() { hwcimgview.innerHTML = hwcImg ? `<span class="thumb"><img src="${imgUrl(hwcImg)}" alt="Картинка к заданию"><button type="button" class="thumb-rm" id="hwcimgrm" aria-label="Убрать картинку">✕</button></span>` : '' }
attachMath(hwcq); attachMath(hwx);
hwcimg.onchange = async () => {
  const f = hwcimg.files[0]; hwcimg.value = '';
  if (!f) return;
  hwcimgview.textContent = 'Загружаю…';
  const r = await uploadImage(f);
  if (!r.ok) { hwcimgview.textContent = ''; hwerr.textContent = r.error; return }
  hwcImg = r.name; drawHwcImg();
};
hwcimgview.addEventListener('click', e => { if (e.target.id == 'hwcimgrm') { hwcImg = ''; drawHwcImg() } });

// Фото решения у развёрнутого ответа: ключ «дз:задание» → имена загруженных фото
const ansPhotos = {};

hwlist.addEventListener('change', async e => {
  const inp = e.target.closest('[data-photo-in]');
  if (!inp) return;
  const key = inp.dataset.photoIn, f = inp.files[0];
  inp.value = '';
  if (!f) return;
  const [hid, ti] = key.split(':'), msg = document.getElementById(`r_${hid}_${ti}`);
  const list = ansPhotos[key] = ansPhotos[key] || [];
  if (list.length >= 3) { msg.textContent = 'Можно прикрепить не больше трёх фото.'; return }
  msg.textContent = 'Загружаю фото…';
  const r = await uploadImage(f);
  if (!r.ok) { msg.textContent = r.error; return }
  msg.textContent = '';
  list.push(r.name);
  hwlist.querySelector(`[data-photos="${key}"]`).innerHTML = photoThumbs(list, key);
});

// Одно задание внутри ДЗ. t — смотрит учитель (без полей ответа)
function hwTaskHTML(h, k, i, t) {
  const num = `${i + 1}. ${mathText(k.q)}`;
  const fav = t ? '' : (() => { const key = 'hw:' + h.id + ':' + i, on = favSet.has(key); return ` <button class="fav" data-fav="${key}" aria-pressed="${on}" aria-label="${on ? 'Убрать из избранного' : 'В избранное'}" title="Избранное">${on ? '★' : '☆'}</button>` })();
  let body;
  if (t) {
    body = k.type == 'text'
      ? '<div style="color:var(--mute);font-size:14px;margin-top:4px">Развёрнутый ответ — проверяете вы</div>'
      : `<div style="color:var(--mute);font-size:14px;margin-top:4px">Ответ: ${esc(k.a)}</div>`;
  } else if (k.type == 'text') {
    const mine = k.photos && k.photos.length ? `<div class="thumbs">${photoThumbs(k.photos)}</div>` : '';
    if (k.status == 'accepted' || k.solved) body = `<p style="margin:6px 0 0"><span class="tag" style="background:var(--ok);color:#fff">Принято учителем</span></p>${k.answer ? `<div class="meta" style="white-space:pre-wrap;margin-top:4px">${esc(k.answer)}</div>` : ''}${mine}${k.comment ? `<p style="color:var(--ink);margin:6px 0 0">💬 Учитель: ${esc(k.comment)}</p>` : ''}`;
    else if (k.status == 'pending') body = `<p style="margin:6px 0 0"><span class="tag" style="background:var(--sky)">На проверке у учителя</span></p>${k.answer ? `<div class="meta" style="white-space:pre-wrap;margin-top:4px">${esc(k.answer)}</div>` : ''}${mine}`;
    else {
      const key = h.id + ':' + i;
      if (!(key in ansPhotos)) ansPhotos[key] = (k.photos || []).slice();
      body = `${k.status == 'returned' ? `<p style="margin:6px 0 0"><span class="tag" style="background:var(--rose)">Учитель вернул на доработку</span></p><p style="color:var(--ink);margin:4px 0">💬 ${esc(k.comment || '')}</p>` : ''}<textarea class="fld" rows="4" id="a_${h.id}_${i}" placeholder="Ваш развёрнутый ответ (или прикрепите фото решения из тетради)" aria-label="Ответ на задание ${i + 1}">${esc(k.answer || '')}</textarea>
<div class="thumbs" data-photos="${key}">${photoThumbs(ansPhotos[key], key)}</div>
<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap"><label class="btn alt">📷 Фото решения<input type="file" accept="image/*" data-photo-in="${key}" hidden></label><button class="btn" data-submit="${h.id}:${i}">Отправить на проверку</button></div><p class="meta" style="margin:4px 0 0">До трёх фото. Фото видите только вы и учитель.</p><p id="r_${h.id}_${i}" style="margin:6px 0 0"></p>`;
    }
  } else {
    body = k.solved ? '<p style="margin:6px 0 0"><span class="tag" style="background:var(--ok);color:#fff">Решено</span></p>'
      : `<div class="row" style="margin-top:8px"><input type="text" class="fld" style="margin:0" id="a_${h.id}_${i}" placeholder="Ваш ответ" aria-label="Ответ на задание ${i + 1}"><button class="btn" data-chk="${h.id}:${i}">Проверить</button></div><p id="r_${h.id}_${i}" style="margin:6px 0 0"></p>`;
  }
  return `<div style="border-top:1px solid var(--line);padding:10px 0"><div style="color:var(--ink)" id="t_${h.id}_${i}">${num}${fav}</div>${taskImg(k.img)}${body}</div>`;
}

// Карточка ДЗ целиком: заголовок с предметом, кому, материал, описание, задачи, срок
function hwCardHTML(h, t) {
  const head = `<div class="row"><h3 style="margin:0">${h.subject ? subjTag(h.subject) + ' ' : ''}${esc(h.title)}</h3>${!t && h.grade ? `<span class="meta">Оценка ${gradeBadge(h.grade, h.grade_manual, true)}</span>` : ''}</div>`;
  const who = !t && h.personal ? '<p><span class="tag" style="background:var(--sky)">👤 Задание лично для вас</span></p>' : '';
  const link = h.link ? `<p><a class="btn alt" href="${esc(h.link)}" target="_blank" rel="noopener noreferrer">📎 Материал к заданию</a></p>` : '';
  return `<div class="card" style="margin-bottom:12px" data-hwcard="${h.id}">${head}${!t && h.teacher ? `<p class="meta" style="margin:4px 0 0">${esc(h.teacher)}</p>` : ''}${who}${h.text ? `<p style="white-space:pre-wrap;color:var(--ink)">${mathText(h.text)}</p>` : ''}${link}${h.tasks.map((k, i) => hwTaskHTML(h, k, i, t)).join('')}<span class="tag">${h.due ? 'Сдать до ' + fmtD(h.due) : 'Без срока'}</span>${h.extended ? ` <span class="tag" style="background:var(--sky)">${h.extended == 'gift' ? 'срок продлён за баллы' : 'срок продлил учитель'}</span>` : ''}<div data-editbox></div></div>`;
}

let hwCache = [];
async function renderHW() {
  if (!cur) return;
  const t = cur.r == 'teacher';
  if (t && !curCls) { hwlist.innerHTML = emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь появятся данные ваших классов.', 'Добавить класс', 'students'); hwprog.innerHTML = ''; return }
  if (t && !myClasses.length) { const c = await api('/api/classes'); myClasses = c.ok ? c.classes : [] }  // для «Копировать»
  const r = await api('/api/homework' + (t ? '?cls=' + encodeURIComponent(curCls) : ''));
  if (!r.ok) { hwlist.innerHTML = `<div class="card"><p>${esc(r.error)}</p></div>`; return }
  const l = hwCache = r.homework;
  if (!t) return renderStudentHW(l);
  // Учитель: здесь только выдать ДЗ и продлить срок. Выданные задания и их проверка — в разделе «Проверка».
  hwlist.innerHTML = '';
  await renderExtendCard(l);
  fillWhoSelect();
}

// ---------- Ученик: предмет → задание → задачи ----------
let hwSubj = null, hwOpenId = null, hwKeep = false;   // что открыто; hwKeep — не сбрасывать при переходе
const NO_SUBJ = 'Без предмета';
const hwDone = h => h.tasks.length > 0 && h.tasks.every(x => x.solved);
const hwOverdue = h => h.due && h.due < todayMsk() && !hwDone(h);
function hwStatusTag(h) {
  const n = h.tasks.length, d = h.tasks.filter(x => x.solved).length, wait = h.tasks.filter(x => x.status == 'pending').length;
  if (!n) return '<span class="tag">прочитать</span>';
  if (d == n) return '<span class="tag" style="background:var(--ok);color:#fff">сделано ✓</span>';
  if (hwOverdue(h)) return '<span class="tag" style="background:var(--bad);color:#fff">срок прошёл</span>';
  if (wait) return `<span class="tag" style="background:var(--sky)">на проверке: ${wait}</span>`;
  return `<span class="tag">${d} из ${n}</span>`;
}
function renderStudentHW(list) {
  hwprog.innerHTML = '';
  if (!list.length) { hwlist.innerHTML = emptyState('📭', 'Домашних заданий пока нет', 'Когда учитель выдаст задание, оно появится здесь. А пока можно потренироваться.', 'Перейти в «Практику»', 'practice'); return }
  const subjOf = h => h.subject || NO_SUBJ;
  // шаг 3: само задание
  const open = hwOpenId && list.find(h => h.id == hwOpenId);
  if (open) {
    hwSubj = subjOf(open);
    hwlist.innerHTML = `<div class="row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap;margin-bottom:12px"><button class="btn alt" data-hwback="list">← ${esc(hwSubj)}</button><button class="btn alt" data-hwback="subjects">Все предметы</button></div>${hwCardHTML(open, false)}`;
    return;
  }
  hwOpenId = null;
  const groups = {};
  list.forEach(h => (groups[subjOf(h)] = groups[subjOf(h)] || []).push(h));
  const names = Object.keys(groups).sort((a, b) => (a == NO_SUBJ) - (b == NO_SUBJ) || a.localeCompare(b, 'ru'));
  // шаг 2: задания выбранного предмета
  if (hwSubj && groups[hwSubj]) {
    const items = groups[hwSubj].slice().sort((a, b) => hwDone(a) - hwDone(b) || (a.due || '9999').localeCompare(b.due || '9999'));
    const teachers = [...new Set(items.map(h => h.teacher).filter(Boolean))];
    hwlist.innerHTML = `<div class="row" style="justify-content:flex-start;gap:8px;margin-bottom:6px"><button class="btn alt" data-hwback="subjects">← Все предметы</button></div>
<h2 style="margin:10px 0 2px">${esc(hwSubj)}</h2>${teachers.length ? `<p class="meta" style="margin:0 0 10px">${teachers.map(esc).join(', ')}</p>` : ''}
<div class="card">${items.map(h => `<div class="list-row go" data-hwopen="${h.id}" role="button" tabindex="0"><span class="ni" aria-hidden="true">${hwDone(h) ? '✅' : hwOverdue(h) ? '⏰' : '📚'}</span><div class="grow"><b>${esc(h.title)}</b>${h.personal ? ' <span class="tag" style="background:var(--sky)">лично вам</span>' : ''}<div class="meta">${h.due ? 'Сдать до ' + fmtD(h.due) : 'Без срока'}${h.extended ? ' · срок продлён' : ''}${h.tasks.length ? ` · заданий: ${h.tasks.length}` : ''}</div>${h.tasks.length ? `<div class="bar" style="margin:6px 0 0"><i style="width:${Math.round(h.tasks.filter(x => x.solved).length / h.tasks.length * 100)}%"></i></div>` : ''}</div>${gradeBadge(h.grade, h.grade_manual)} ${hwStatusTag(h)}</div>`).join('')}</div>`;
    return;
  }
  // шаг 1: предметы
  hwSubj = null;
  hwlist.innerHTML = `<p class="meta" style="margin-top:0">Выберите предмет.</p><div class="tiles hw-subjects">${names.map(n => {
    const g = groups[n], left = g.filter(h => !hwDone(h) && h.tasks.length), late = g.filter(hwOverdue).length;
    const next = g.filter(h => !hwDone(h) && h.due).map(h => h.due).sort()[0];
    const teachers = [...new Set(g.map(h => h.teacher).filter(Boolean))];
    return `<div class="card tile go" data-hwsubj="${esc(n)}" role="button" tabindex="0"><h3>📘 ${esc(n)}</h3>${teachers.length ? `<p class="meta" style="margin:0 0 6px">${teachers.map(esc).join(', ')}</p>` : ''}<p>${left.length ? `Не сделано: <b style="color:var(--ink)">${left.length}</b>` : 'Всё сделано ✓'}${next ? `<br>Ближайший срок: ${fmtD(next)}` : ''}</p>${late ? `<span class="tag" style="background:var(--bad);color:#fff">срок прошёл: ${late}</span>` : ''}</div>`;
  }).join('')}</div>`;
}
hwlist.addEventListener('click', e => {
  if (!cur || cur.r != 'student') return;
  const sj = e.target.closest('[data-hwsubj]');
  if (sj) { hwSubj = sj.dataset.hwsubj; hwOpenId = null; renderStudentHW(hwCache); scrollTo(0, 0); return }
  const op = e.target.closest('[data-hwopen]');
  if (op) { hwOpenId = +op.dataset.hwopen; renderStudentHW(hwCache); scrollTo(0, 0); return }
  const bk = e.target.closest('[data-hwback]');
  if (bk) { hwOpenId = null; if (bk.dataset.hwback == 'subjects') hwSubj = null; renderStudentHW(hwCache); scrollTo(0, 0) }
});
hwlist.addEventListener('keydown', e => {
  const t = e.target.closest('[data-hwsubj],[data-hwopen]');
  if (t && (e.key == 'Enter' || e.key == ' ')) { e.preventDefault(); t.click() }
});
// С главной («Ближайшие дедлайны») — сразу в нужное задание
document.addEventListener('click', e => {
  const d = e.target.closest('[data-deadline]');
  if (!d || !cur || cur.r != 'student') return;
  hwOpenId = +d.dataset.deadline; hwKeep = true;
}, true);

// «Кому»: всему классу или одному ученику
async function fillWhoSelect() {
  const st = await api('/api/students');
  const studs = (st.ok ? st.students : []).filter(x => x.cls == hwsel.value);
  const keep = hwwho.value;
  hwwho.innerHTML = '<option value="">Всему классу</option>' + studs.map(x => `<option value="${x.id}">${esc(x.surname + ' ' + x.name)}</option>`).join('');
  if ([...hwwho.options].some(o => o.value == keep)) hwwho.value = keep;
}

// Продлить срок: всему классу (меняется общий срок) или одному ученику (личный срок, например по справке)
async function renderExtendCard(hl) {
  const today = todayMsk();
  const active = hl.filter(h => h.due).sort((a, b) => b.due.localeCompare(a.due));
  const [st, ex] = await Promise.all([api('/api/students'), api('/api/extensions?cls=' + encodeURIComponent(curCls))]);
  const studs = (st.ok ? st.students : []).filter(x => x.cls == curCls);
  const exts = ex.ok ? ex.extensions : [];
  const nameOf = id => { const x = studs.find(s => s.id == id); return x ? x.surname + ' ' + x.name : '?' };
  const hwOf = id => { const h = hl.find(h => h.id == id); return h ? h.title : '?' };
  hwprog.innerHTML = `<div class="card" style="margin-top:14px"><h3>⏰ Продлить срок</h3>${active.length ? `<p>Всему классу — меняется общий срок. Одному ученику — личный срок (например, по справке о болезни), баллы ему считаются по новому сроку.</p>
<div class="row" style="flex-wrap:wrap;justify-content:flex-start;gap:8px;margin-top:8px">
<label>Задание <select class="fld" id="exhw" style="width:auto;margin:0">${active.map(h => `<option value="${h.id}" data-due="${h.due}">${h.subject ? esc(h.subject) + ' · ' : ''}${esc(h.title)} (до ${fmtD(h.due)})${h.due < today ? ' — срок прошёл' : ''}</option>`).join('')}</select></label>
<label>Кому <select class="fld" id="exstud" style="width:auto;margin:0"><option value="">Всему классу</option>${studs.map(x => `<option value="${x.id}">${esc(x.surname + ' ' + x.name)}</option>`).join('')}</select></label>
<label>Новый срок <input type="date" class="fld" id="exdue" style="width:auto;margin:0"></label><button class="btn" id="exbtn">Продлить</button></div><p id="exmsg" style="min-height:1.2em"></p>`
    : '<p>Пока нет заданий со сроком сдачи в этом классе.</p>'}
${exts.length ? `<p style="margin-top:8px"><b>Личные сроки:</b><br>${exts.map(x => `${esc(nameOf(x.user_id))} — «${esc(hwOf(x.hw_id))}» до ${fmtD(x.due)} (${x.source == 'gift' ? 'куплено за баллы' : 'продлил учитель'})`).join('<br>')}</p>` : ''}
<p class="meta" style="margin-top:8px">Выданные задания, их изменение и проверка — в разделе <a href="#" data-go="checking" style="color:var(--sage-d)">«Проверка»</a>.</p></div>`;
}
hwprog.addEventListener('click', async e => {
  if (!e.target.closest('#exbtn')) return;
  if (!exdue.value) { exmsg.style.color = 'var(--bad)'; exmsg.textContent = 'Выберите новую дату.'; return }
  const r = exstud.value
    ? await api('/api/homework/' + exhw.value + '/extend', 'POST', { student_id: +exstud.value, due: exdue.value })
    : await api('/api/homework/' + exhw.value + '/edit', 'POST', { due: exdue.value });
  if (!r.ok) { exmsg.style.color = 'var(--bad)'; exmsg.textContent = r.error; return }
  await renderHW();
  const m = document.getElementById('exmsg');
  if (m) { m.style.color = 'var(--ok)'; m.textContent = 'Срок продлён ✓' }
});

hwadd.onclick = async () => {
  const items = bankItems();
  const tasks = [...hwbank.querySelectorAll('input:checked')].map(i => { const k = items[+i.dataset.b]; return { q: k.q, a: k.a, s: k.s, type: k.type, img: k.img || '' } });
  hwadd.disabled = true;
  const subjSel = document.getElementById('hwsubj');
  const r = await api('/api/homework', 'POST', { subject: subjSel ? subjSel.value : '', cls: hwsel.value, title: hwt.value.trim(), text: hwx.value.trim(), due: hwd.value, student_id: hwwho.value ? +hwwho.value : null, tasks });
  hwadd.disabled = false;
  if (!r.ok) { hwerr.textContent = r.error; return }
  hwerr.textContent = '';
  hwt.value = hwx.value = hwd.value = ''; hwwho.value = '';
  hwbank.querySelectorAll('input').forEach(i => i.checked = false);
  curCls = hwsel.value;
  renderHW();
};

hwlist.addEventListener('click', async e => {
  // Учитель: «Изменить» — название, описание, срок, ссылка
  const ed = e.target.closest('[data-edit]');
  if (ed) {
    const h = hwCache.find(x => x.id == ed.dataset.edit), box = ed.closest('[data-hwcard]').querySelector('[data-editbox]');
    if (box.innerHTML) { box.innerHTML = ''; return }
    box.innerHTML = `<div class="card" style="margin-top:12px;background:var(--bg)"><b>Изменить задание</b><input class="fld" data-e="title" value="${esc(h.title)}" aria-label="Название"><textarea class="fld" data-e="text" rows="3" aria-label="Описание">${esc(h.text || '')}</textarea><label>Срок сдачи <input class="fld" type="date" data-e="due" value="${h.due || ''}" style="max-width:200px"></label><p data-e="err" style="color:var(--bad);min-height:1.2em;margin:4px 0"></p><div style="display:flex;gap:6px"><button class="btn" data-esave="${h.id}">Сохранить</button><button class="btn alt" data-ecancel>Отмена</button></div><p class="meta" style="margin-top:8px">Сами задания не меняются, чтобы не испортить уже проверенные ответы.</p></div>`;
    return;
  }
  if (e.target.closest('[data-ecancel]')) { e.target.closest('[data-editbox]').innerHTML = ''; return }
  const es = e.target.closest('[data-esave]');
  if (es) {
    const box = es.closest('[data-editbox]'), v = k => box.querySelector(`[data-e="${k}"]`).value;
    const r = await api(`/api/homework/${es.dataset.esave}/edit`, 'POST', { title: v('title'), text: v('text'), due: v('due') });
    if (!r.ok) { box.querySelector('[data-e="err"]').textContent = r.error; return }
    return renderHW();
  }
  // Ученик: развёрнутый ответ — на проверку учителю
  const sb = e.target.closest('[data-submit]');
  if (sb && cur && cur.r == 'student') {
    const [id, i] = sb.dataset.submit.split(':');
    const answer = document.getElementById(`a_${id}_${i}`).value;
    sb.disabled = true;
    const r = await api('/api/homework/submit', 'POST', { hw_id: +id, idx: +i, answer, photos: ansPhotos[id + ':' + i] || [] });
    sb.disabled = false;
    if (!r.ok) { document.getElementById(`r_${id}_${i}`).textContent = r.error; return }
    delete ansPhotos[id + ':' + i];
    return renderHW();
  }
  const prm = e.target.closest('[data-photo-rm]');
  if (prm) {
    const [hid, ti, k] = prm.dataset.photoRm.split(':'), key = hid + ':' + ti;
    ansPhotos[key].splice(+k, 1);
    hwlist.querySelector(`[data-photos="${key}"]`).innerHTML = photoThumbs(ansPhotos[key], key);
    return;
  }
  const d = e.target.closest('[data-del]');
  if (d) {
    if (!confirm('Удалить задание? Отметки учеников о решении тоже удалятся.')) return;
    await api('/api/homework/' + d.dataset.del, 'DELETE', {});
    renderHW();
    return;
  }
  const b = e.target.closest('[data-chk]');
  if (!b || !cur || cur.r != 'student') return;
  const [id, i] = b.dataset.chk.split(':');
  const input = document.getElementById('a_' + id + '_' + i), out = document.getElementById('r_' + id + '_' + i);
  if (!input.value.trim()) { out.textContent = 'Введите ответ.'; return }
  b.disabled = true;
  const r = await api('/api/homework/check', 'POST', { hw_id: +id, idx: +i, answer: input.value });
  b.disabled = false;
  if (!r.ok) { out.textContent = r.error; return }
  if (!r.correct) { out.textContent = r.hint ? 'Пока не то. Подсказка: ' + r.hint + '.' : 'Пока не то. Проверьте вычисления.'; studentView(); return }
  out.textContent = 'Верно.' + (r.solution ? ' ' + r.solution : '') +
    (r.already ? '' : (r.awarded ? ' +' + r.awarded + ' баллов' : ' Срок сдачи прошёл больше 24 часов назад, баллы не начислены.'));
  input.disabled = true; b.hidden = true;
  studentView(); // обновляем баллы, место в рейтинге и подарочки
});

// Кнопка «Оплатить курс»: в макете оплата не подключена, просто показываем сообщение под карточкой
document.addEventListener('click', e => {
  const b = e.target.closest('[data-pay]');
  if (!b) return;
  b.parentElement.querySelector('.paymsg').textContent = 'Здесь откроется страница оплаты картой. В макете оплата не подключена.';
});
