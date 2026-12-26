// gifts.js — Подарочки за бонусы (баллы не тратятся, см. wallet.py).
// Файлы подключаются в index.html по порядку (см. web/js/README.md); общие переменные и функции видны во всех файлах.
// ---------- Подарочки ----------
const giftsSection = document.getElementById('gifts');
async function renderGifts() {
  if (!cur) return;
  if (cur.r == 'teacher') return renderTeacherGifts();
  const r = await api('/api/gifts');
  if (!r.ok) { giftsSection.innerHTML = `<h1>Подарочки</h1><p>${esc(r.error)}</p>`; return }
  const card = i => {
    const short = r.bonus < i.price;
    let extra = '';
    if (i.code == 'smile' && !i.owned) extra = `<select class="fld" data-pick="emoji" aria-label="Смайлик" style="width:auto">${r.emojis.map(e => `<option>${e}</option>`).join('')}</select>`;
    if (i.code == 'extension') extra = r.extendable.length
      ? `<select class="fld" data-pick="hw" aria-label="Какое ДЗ продлить">${r.extendable.map(h => `<option value="${h.id}">${esc(h.title)} (до ${fmtD(h.due)})</option>`).join('')}</select>`
      : '<p>Сейчас нет заданий, которые можно продлить: продление покупается только до дедлайна и один раз.</p>';
    const desc = { photo: 'После покупки загрузите фото в «Профиле».', extension: `Срок сдачи сдвигается на ${r.extension_days} дня. Только до дедлайна.`, course: 'Учитель получит сообщение и пришлёт материалы в чат.' }[i.code] || (i.from_teacher ? 'Подарок от вашего учителя.' : '');
    const disabled = i.owned || short || (i.code == 'extension' && !r.extendable.length);
    return `<div class="card gift${short && !i.owned ? ' lock' : ''}" data-code="${i.code}" data-bonus="${i.bonus_id || ''}"><h3>${esc(i.title)}</h3><p>${bonusText(i.price)}${desc ? ' · ' + desc : ''}</p>${i.owned ? '' : extra}<br><button class="btn" data-buy ${disabled ? 'disabled style="opacity:.55;cursor:default"' : ''}>${i.owned ? 'Уже ваше' : short ? 'Ещё ' + bonusText(i.price - r.bonus) : (i.code == 'extension' && !r.extendable.length) ? 'Нечего продлить' : 'Купить'}</button><p class="giftmsg" style="margin-top:8px"></p></div>`;
  };
  const builtIn = r.items.filter(i => !i.from_teacher), fromTeacher = r.items.filter(i => i.from_teacher);
  giftsSection.innerHTML = `<h1>Подарочки</h1><p style="color:var(--mute)">Подарки покупают за бонусы. Сейчас у вас <b>${r.bonus}</b> ${plural(r.bonus, 'бонус', 'бонуса', 'бонусов')}. Баллы при покупке не тратятся, место в рейтинге не меняется.</p><p style="color:var(--mute)">Бонусы дают за каждое верное задание. Домашнее задание: вовремя — 3, опоздание до 24 часов — 2, позже — 0. Урок: с первого раза — 3, после одной-двух ошибок — 2, после трёх — 1. За развёрнутый ответ — сколько поставит учитель.</p><div class="grid">${builtIn.map(card).join('')}</div><h2 style="margin-top:24px">Подарки от учителя</h2>${fromTeacher.length ? `<div class="grid">${fromTeacher.map(card).join('')}</div>` : '<div class="card"><p>Учитель пока не добавил своих подарков. Когда добавит, они появятся здесь.</p></div>'}`;
}
giftsSection.addEventListener('click', async e => {
  const b = e.target.closest('[data-buy]');
  if (!b || !cur || cur.r != 'student') return;
  const c = b.closest('.gift'), msg = c.querySelector('.giftmsg');
  const body = { code: c.dataset.code };
  if (c.dataset.bonus) body.bonus_id = +c.dataset.bonus;
  const pick = c.querySelector('[data-pick]');
  if (pick) body[pick.dataset.pick == 'hw' ? 'hw_id' : 'emoji'] = pick.dataset.pick == 'hw' ? +pick.value : pick.value;
  const title = c.querySelector('h3').textContent;
  if (!confirm(`Купить «${title}»? Бонусы спишутся сразу.`)) return;
  b.disabled = true;
  const r = await api('/api/gifts/buy', 'POST', body);
  if (!r.ok) { msg.style.color = 'var(--bad)'; msg.textContent = r.error; b.disabled = false; return }
  await renderGifts();
  const again = giftsSection.querySelector(`.gift[data-code="${body.code}"]${body.bonus_id ? `[data-bonus="${body.bonus_id}"]` : ''} .giftmsg`);
  if (again) { again.style.color = 'var(--ok)'; again.textContent = r.message }
  studentView();
});

// Учитель в «Подарочках»: подарки своего класса и что купили ученики
let giftCls = '';
async function renderTeacherGifts() {
  if (!myClasses.length) { const c = await api('/api/classes'); myClasses = c.ok ? c.classes : [] }
  if (!myClasses.includes(giftCls)) giftCls = curCls || myClasses[0] || '';
  if (!giftCls) { giftsSection.innerHTML = '<h1>Подарочки</h1>' + emptyState('👥', 'Сначала добавьте свои классы', 'Классы добавляются в разделе «Ученики». После этого здесь появятся данные ваших классов.', 'Добавить класс', 'students'); return }
  const r = await api('/api/bonuses?cls=' + encodeURIComponent(giftCls));
  const bon = r.ok ? r.bonuses : [], pur = r.ok ? r.purchases : [];
  giftsSection.innerHTML = `<h1>Подарочки</h1><p style="color:var(--mute)">Добавьте классу свои подарки за бонусы. Когда ученик покупает подарок, вам приходит сообщение в «Чат с учениками».</p><label>Класс <select class="fld" id="giftsel" style="max-width:200px">${myClasses.map(c => `<option${c == giftCls ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select></label>
<div class="card" style="margin-top:12px"><h3>Подарки класса ${esc(giftCls)}</h3>${bon.length ? bon.map(b => `<div class="rank"><span style="flex:1">${esc(b.title)}</span><span class="tag">${bonusText(b.price)}</span><button class="btn alt" data-delbonus="${b.id}">Удалить</button></div>`).join('') : '<p>Своих подарков пока нет.</p>'}
<div class="row" style="flex-wrap:wrap;margin-top:12px"><input type="text" class="fld" id="bontitle" placeholder="Например: +1 к оценке за четверть" aria-label="Название подарка" style="flex:2;margin:0;min-width:200px"><input type="number" class="fld" id="bonprice" placeholder="Цена" min="1" max="1000" aria-label="Цена в бонусах" style="width:110px;margin:0"><button class="btn" id="bonadd">Добавить подарок</button></div><p id="bonerr" style="color:var(--bad);min-height:1.2em"></p></div>
<div class="card" style="margin-top:14px;overflow-x:auto"><h3>Что купили ученики ${esc(giftCls)}</h3>${pur.length ? `<table><tr><th>Когда</th><th>Ученик</th><th>Что</th><th>Бонусы</th></tr>${pur.map(p => `<tr><td style="white-space:nowrap">${fmtTime(p.created)}</td><td>${esc(p.surname + ' ' + p.name)}</td><td>${esc(p.title)}</td><td>${p.price}</td></tr>`).join('')}</table>` : '<p>Покупок пока нет.</p>'}</div>`;
}
giftsSection.addEventListener('change', e => { if (e.target.id == 'giftsel') { giftCls = e.target.value; renderTeacherGifts() } });
giftsSection.addEventListener('click', async e => {
  if (!cur || cur.r != 'teacher') return;
  const d = e.target.closest('[data-delbonus]');
  if (d) { if (confirm('Удалить подарок? Ученики больше не смогут его купить.')) { await api('/api/bonuses/' + d.dataset.delbonus, 'DELETE', {}); renderTeacherGifts() } return }
  if (e.target.closest('#bonadd')) {
    const r = await api('/api/bonuses', 'POST', { cls: giftCls, title: bontitle.value.trim(), price: parseInt(bonprice.value, 10) });
    if (!r.ok) { bonerr.textContent = r.error; return }
    renderTeacherGifts();
  }
});

function rankHTML(list, meId) {
  return list.length
    ? list.map((x, i) => `<div class="rank"${i == list.length - 1 ? ' style="border:0"' : ''}><b>${i + 1}</b>${x.photo ? avatarHTML(x, 30) : ''}<span style="flex:1">${esc(x.surname + ' ' + x.name)} <span class="no-icons">${esc(x.emoji || '')}</span>${x.id == meId ? ' (вы)' : ''}</span><span class="tag">Баллы: ${x.pts || 0}</span></div>`).join('')
    : '<p>В этом классе пока нет учеников.</p>';
}
