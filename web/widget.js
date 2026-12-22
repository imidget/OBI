// Виджет бота поддержки: открывает окно чата, отправляет сообщение на сервер и показывает ответ

// Находим элементы виджета на странице по их id
const chatToggle = document.getElementById("chat-toggle");
const chatPanel = document.getElementById("chat-panel");
const chatMessages = document.getElementById("chat-messages");
const chatInput = document.getElementById("chat-input");
const chatSend = document.getElementById("chat-send");

// ---------- Дополнительные стили виджета ----------
// Лежат здесь, чтобы не зависеть от версии widget.css: «печатает…», вид на телефоне, кнопка закрытия.
(function addExtraStyles() {
  if (document.getElementById("chat-extra-style")) return;
  const style = document.createElement("style");
  style.id = "chat-extra-style";
  style.textContent = `
    #chat-header { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    #chat-close { border: 0; background: none; color: inherit; font-size: 22px; line-height: 1;
                  padding: 0 4px; cursor: pointer; opacity: .85; }
    #chat-close:hover { opacity: 1; }
    .chat-msg.typing { display: flex; gap: 4px; align-items: center; padding: 12px 14px; }
    .chat-msg.typing span { width: 7px; height: 7px; border-radius: 50%; background: currentColor;
                            opacity: .35; animation: chat-dot 1.2s infinite ease-in-out; }
    .chat-msg.typing span:nth-child(2) { animation-delay: .15s; }
    .chat-msg.typing span:nth-child(3) { animation-delay: .3s; }
    @keyframes chat-dot { 0%, 80%, 100% { opacity: .25; transform: translateY(0); }
                          40% { opacity: .9; transform: translateY(-3px); } }
    @media (prefers-reduced-motion: reduce) { .chat-msg.typing span { animation: none; opacity: .6; } }
    #chat-send:disabled, #chat-input:disabled { opacity: .55; cursor: wait; }
    /* Телефон: чат на весь экран, поле ввода не меньше 16px (иначе iPhone увеличивает страницу) */
    @media (max-width: 600px) {
      #chat-panel { inset: 0; right: 0; bottom: 0; width: 100%; max-width: none;
                    height: 100%; max-height: none; border-radius: 0; border: 0; z-index: 30;
                    height: 100dvh; }
      #chat-input { font-size: 16px; }
      .chat-msg { max-width: 90%; }
      body.chat-open { overflow: hidden; }
    }
  `;
  document.head.appendChild(style);
})();

// Кнопка «✕» в заголовке чата: на телефоне чат закрывает весь экран, и круглой кнопки не видно
(function addCloseButton() {
  const header = document.getElementById("chat-header");
  if (!header || document.getElementById("chat-close")) return;
  const close = document.createElement("button");
  close.id = "chat-close";
  close.type = "button";
  close.textContent = "✕";
  close.setAttribute("aria-label", "Закрыть чат");
  close.addEventListener("click", () => setChatOpen(false));
  header.appendChild(close);
})();

// Предупреждение под полем ввода: не писать в чат пароли и личные данные
(function addPrivacyNote() {
  const form = document.getElementById("chat-form") || chatInput.parentElement;
  if (!form || document.getElementById("chat-note")) return;
  const note = document.createElement("p");
  note.id = "chat-note";
  note.textContent = "Не пишите сюда пароли, коды из СМС, номера карт и другие личные данные.";
  note.style.cssText = "margin:0;padding:6px 12px 10px;font-size:12px;line-height:1.35;opacity:.7";
  form.insertAdjacentElement("afterend", note);
})();

// Анонимный номер сессии чата: случайный, без имени и личных данных.
// Нужен серверу, чтобы заметить повторную брань в одном чате.
const SESSION_KEY = "vektor_session_id";
function getSessionId() {
  try {
    let id = localStorage.getItem(SESSION_KEY);
    if (!id) {
      id = (window.crypto && crypto.randomUUID)
        ? crypto.randomUUID()
        : Math.random().toString(36).slice(2) + Date.now().toString(36);
      localStorage.setItem(SESSION_KEY, id);
    }
    return id;
  } catch (e) {
    return "";  // если браузер запрещает хранилище — работаем без номера
  }
}

// Нажали на круглую кнопку — открываем или закрываем окно чата
function setChatOpen(open) {
  chatPanel.hidden = !open;
  document.body.classList.toggle("chat-open", open); // на телефоне страница под чатом не прокручивается
  if (open) {
    chatInput.focus(); // сразу ставим курсор в поле ввода
    chatToggle.classList.remove("has-news"); // открыли чат — убираем значок нового ответа
    chatMessages.scrollTop = chatMessages.scrollHeight;
  } else {
    chatToggle.focus();
  }
}

chatToggle.addEventListener("click", () => setChatOpen(chatPanel.hidden));

// Клавиша Esc закрывает чат
document.addEventListener("keydown", function (event) {
  if (event.key === "Escape" && !chatPanel.hidden) {
    setChatOpen(false);
  }
});

// ---------- История переписки ----------
// Храним в sessionStorage: переписка переживает обновление страницы, но стирается,
// когда вкладку закрывают. Это важно для общих компьютеров в школе: следующий
// ученик не увидит чужие сообщения.
const HISTORY_KEY = "vektor_chat_history";
const HISTORY_LIMIT = 60; // сколько последних сообщений помним

function loadHistory() {
  try {
    return JSON.parse(sessionStorage.getItem(HISTORY_KEY)) || [];
  } catch (error) {
    return [];
  }
}

function saveToHistory(text, who) {
  try {
    const history = loadHistory();
    history.push({ text: text, who: who });
    sessionStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(-HISTORY_LIMIT)));
  } catch (error) {
    // хранилище недоступно — просто не помним историю
  }
}

// Добавляет одно сообщение в окно чата.
// who — "user" (пользователь), "bot" (бот) или "operator" (сотрудник)
function addMessage(text, who, remember = true) {
  const div = document.createElement("div");
  div.className = "chat-msg " + who;
  div.textContent = text; // textContent, а не innerHTML: так нельзя подсунуть вредный HTML-код
  chatMessages.appendChild(div);
  chatMessages.scrollTop = chatMessages.scrollHeight; // прокручиваем к последнему сообщению
  if (remember) {
    saveToHistory(text, who);
  }
}

// После обновления страницы показываем прошлую переписку
loadHistory().forEach((m) => addMessage(m.text, m.who, false));

// ---------- «Бот печатает…» ----------
let typingBubble = null;

function setBusy(busy) {
  chatSend.disabled = busy;   // пока ждём ответ, второй раз не отправить
  chatInput.disabled = busy;
  if (busy) {
    typingBubble = document.createElement("div");
    typingBubble.className = "chat-msg bot typing";
    typingBubble.setAttribute("aria-label", "Бот печатает");
    typingBubble.innerHTML = "<span></span><span></span><span></span>"; // только наши точки, без текста от сервера
    chatMessages.appendChild(typingBubble);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  } else {
    if (typingBubble) typingBubble.remove();
    typingBubble = null;
    chatInput.focus();
  }
}

// Кнопки «Полезно / Не помогло» под ответом бота
function addRating(caseId) {
  const box = document.createElement("div");
  box.className = "chat-rating";
  box.style.cssText = "display:flex;gap:6px;align-items:center;margin:-2px 0 8px;font-size:12px;opacity:.8";
  const label = document.createElement("span");
  label.textContent = "Ответ помог?";
  box.appendChild(label);

  [[1, "👍", "Полезно"], [-1, "👎", "Не помогло"]].forEach(function ([rating, icon, title]) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = icon;
    button.title = title;
    button.setAttribute("aria-label", title);
    button.style.cssText = "border:1px solid currentColor;border-radius:999px;background:none;padding:1px 8px;cursor:pointer;font-size:13px";
    button.addEventListener("click", async function () {
      box.textContent = rating === 1 ? "Спасибо за оценку!" : "Спасибо, учтём и улучшим ответ.";
      try {
        await fetch("/api/feedback", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ case_id: caseId, rating: rating }),
        });
      } catch (error) {
        // оценка не дошла — не страшно, переписку это не ломает
      }
    });
    box.appendChild(button);
  });

  chatMessages.appendChild(box);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Отправляет сообщение на сервер и показывает ответ
async function sendMessage() {
  const text = chatInput.value.trim(); // убираем пробелы по краям
  if (text === "") {
    return; // пустое сообщение не отправляем
  }

  if (chatSend.disabled) {
    return; // предыдущий ответ ещё не пришёл
  }

  addMessage(text, "user");
  chatInput.value = "";
  setBusy(true);

  // Если сервер молчит дольше 25 секунд, перестаём ждать
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 25000);

  try {
    // Отправляем запрос на наш сервер по адресу /api/chat
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, session_id: getSessionId() }),
      signal: controller.signal,
    });
    const data = await response.json(); // ответ сервера, например {"reply": "..."}
    setBusy(false);
    addMessage(data.reply, "bot");
    if (data.can_rate) {
      addRating(data.case_id); // кнопки 👍/👎 под ответом
    }
    if (data.handed_off) {
      rememberCase(data.case_id); // обращение у человека — будем ждать ответ сотрудника
    }
  } catch (error) {
    setBusy(false);
    if (error.name === "AbortError") {
      addMessage("Ответ занял слишком много времени. Попробуйте отправить вопрос ещё раз.", "bot");
    } else {
      // Сервер не запущен или пропал интернет
      addMessage("Не удалось связаться с сервером. Проверьте интернет и попробуйте позже.", "bot");
    }
  } finally {
    clearTimeout(timer);
  }
}

// Отправка по кнопке и по клавише Enter
chatSend.addEventListener("click", sendMessage);
chatInput.addEventListener("keydown", function (event) {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault(); // если поле внутри <form>, страница не перезагрузится
    sendMessage();
  }
});

// ---------- Ответы сотрудника ----------
// Номера обращений, переданных человеку, храним в памяти браузера (localStorage),
// чтобы ответ не потерялся, даже если ученик обновит страницу.
const PENDING_KEY = "vektor_pending_cases";

function loadPending() {
  try {
    return JSON.parse(localStorage.getItem(PENDING_KEY)) || [];
  } catch (error) {
    return []; // память браузера недоступна — работаем без неё
  }
}

function savePending(list) {
  try {
    localStorage.setItem(PENDING_KEY, JSON.stringify(list));
  } catch (error) {
    // память браузера недоступна — ничего страшного
  }
}

function rememberCase(caseId) {
  const pending = loadPending();
  if (!pending.includes(caseId)) {
    pending.push(caseId);
    savePending(pending);
  }
}

// Спрашиваем сервер, ответил ли сотрудник на наши обращения
async function checkReplies() {
  const pending = loadPending();
  if (pending.length === 0) {
    return; // ждать нечего
  }
  try {
    const response = await fetch("/api/replies?ids=" + pending.join(","));
    const data = await response.json(); // {"replies": {"номер": "текст ответа"}}
    const answered = Object.keys(data.replies);
    for (const caseId of answered) {
      addMessage("Ответ сотрудника по обращению " + caseId + ":\n" + data.replies[caseId], "operator");
    }
    if (answered.length > 0) {
      savePending(pending.filter((caseId) => !answered.includes(caseId))); // больше не ждём
      if (chatPanel.hidden) {
        chatToggle.classList.add("has-news"); // чат закрыт — показываем значок на кнопке
      }
    }
  } catch (error) {
    // сервер недоступен — попробуем в следующий раз
  }
}

checkReplies();                     // сразу при загрузке страницы
setInterval(checkReplies, 10000);   // и потом каждые 10 секунд (опрос, polling)
