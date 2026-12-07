// Виджет бота поддержки: открывает окно чата, отправляет сообщение на сервер и показывает ответ

// Находим элементы виджета на странице по их id
const chatToggle = document.getElementById("chat-toggle");
const chatPanel = document.getElementById("chat-panel");
const chatMessages = document.getElementById("chat-messages");
const chatInput = document.getElementById("chat-input");
const chatSend = document.getElementById("chat-send");

// Нажали на круглую кнопку — открываем или закрываем окно чата
chatToggle.addEventListener("click", function () {
  chatPanel.hidden = !chatPanel.hidden;
  if (!chatPanel.hidden) {
    chatInput.focus(); // сразу ставим курсор в поле ввода
    chatToggle.classList.remove("has-news"); // открыли чат — убираем значок нового ответа
  }
});

// Добавляет одно сообщение в окно чата.
// who — "user" (пользователь) или "bot" (бот)
function addMessage(text, who) {
  const div = document.createElement("div");
  div.className = "chat-msg " + who;
  div.textContent = text; // textContent, а не innerHTML: так нельзя подсунуть вредный HTML-код
  chatMessages.appendChild(div);
  chatMessages.scrollTop = chatMessages.scrollHeight; // прокручиваем к последнему сообщению
}

// Отправляет сообщение на сервер и показывает ответ
async function sendMessage() {
  const text = chatInput.value.trim(); // убираем пробелы по краям
  if (text === "") {
    return; // пустое сообщение не отправляем
  }

  addMessage(text, "user");
  chatInput.value = "";

  try {
    // Отправляем запрос на наш сервер по адресу /api/chat
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    const data = await response.json(); // ответ сервера, например {"reply": "..."}
    addMessage(data.reply, "bot");
    if (data.handed_off) {
      rememberCase(data.case_id); // обращение у человека — будем ждать ответ сотрудника
    }
  } catch (error) {
    // Сервер не запущен или пропал интернет
    addMessage("Не удалось связаться с сервером. Попробуйте позже.", "bot");
  }
}

// Отправка по кнопке и по клавише Enter
chatSend.addEventListener("click", sendMessage);
chatInput.addEventListener("keydown", function (event) {
  if (event.key === "Enter") {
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
