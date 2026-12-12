const assistantToggle = document.getElementById("assistantToggle");
const assistantClose = document.getElementById("assistantClose");
const assistantPanel = document.getElementById("assistantPanel");
const assistantForm = document.getElementById("assistantForm");
const assistantQuestion = document.getElementById("assistantQuestion");
const assistantMessages = document.getElementById("assistantMessages");
const assistantSend = assistantForm.querySelector('button[type="submit"]');
function addMessage(text, role) {
  const message = document.createElement("p");
  message.className = `assistant-message assistant-message--${role}`;
  message.textContent = text;
  assistantMessages.appendChild(message);
  assistantMessages.scrollTop = assistantMessages.scrollHeight;
  return message;
}

async function loadAssistantHistory() {
  try {
    const response = await fetch("/dashboard/assistant/history", {
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/json" },
    });

    if (!response.ok) {
      throw new Error("Không tải được lịch sử trò chuyện.");
    }

    const history = await response.json();

    if (history.messages.length > 0) {
      assistantMessages.replaceChildren();

      for (const item of history.messages) {
        const role = item.role === "user" ? "user" : "bot";
        addMessage(item.content, role);
      }
    }
  } catch (error) {
    addMessage(error.message, "bot");
  }
}

const assistantHistoryReady = loadAssistantHistory();

function setAssistantOpen(isOpen) {
  assistantPanel.hidden = !isOpen;
  assistantToggle.hidden = isOpen;

  if (isOpen) {
    assistantQuestion.focus();
  }
}

assistantToggle.addEventListener("click", () => {
  setAssistantOpen(true);
});

assistantClose.addEventListener("click", () => {
  setAssistantOpen(false);
});

assistantForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  await assistantHistoryReady;

  const question = assistantQuestion.value.trim();
  if (!question) return;
  const reportSelection = window.getDashboardReportSelection();
  if (reportSelection.error) {
    addMessage(reportSelection.error, "bot");
    return;
  }

  addMessage(question, "user");
  assistantQuestion.value = "";
  assistantSend.disabled = true;

  const waitingMessage = addMessage("Đang phân tích dữ liệu...", "bot");

  try {
    const response = await fetch("/dashboard/assistant/chat", {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({ question, ...reportSelection }),
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.detail || "Gửi câu hỏi thất bại.");
    }

    waitingMessage.textContent = result.answer;
  } catch (error) {
    waitingMessage.textContent = `Lỗi: ${error.message}`;
  } finally {
    assistantSend.disabled = false;
    assistantQuestion.focus();
  }
});
