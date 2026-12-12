const assistantToggle = document.getElementById("assistantToggle");
const assistantClose = document.getElementById("assistantClose");
const assistantPanel = document.getElementById("assistantPanel");
const assistantForm = document.getElementById("assistantForm");
const assistantQuestion = document.getElementById("assistantQuestion");
const assistantMessages = document.getElementById("assistantMessages");
const assistantSend = assistantForm.querySelector('button[type="submit"]');
const assistantNewChat = document.getElementById("assistantNewChat");
const assistantConversationList = document.getElementById("assistantConversationList");
const assistantCurrentTitle = document.getElementById("assistantCurrentTitle");

let activeConversationId = null;
let conversations = [];
let chatBusy = false;

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    credentials: "same-origin",
    cache: "no-store",
    ...options,
    headers: {
      Accept: "application/json",
      ...(options.headers || {}),
    },
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(result.detail || "Yêu cầu chưa thực hiện được.");
  }
  return result;
}

function scrollMessagesToBottom() {
  assistantMessages.scrollTop = assistantMessages.scrollHeight;
}

function addMessage(text, role) {
  const message = document.createElement("div");
  const kind = role === "user" ? "user" : "assistant";
  message.className = `assistant-message assistant-message--${kind}`;
  message.textContent = text;
  assistantMessages.appendChild(message);
  scrollMessagesToBottom();
  return message;
}

function showEmptyState() {
  assistantMessages.replaceChildren();
  const state = document.createElement("div");
  state.className = "assistant-empty-state";
  const title = document.createElement("strong");
  title.textContent = "Bạn muốn tìm hiểu điều gì?";
  const description = document.createElement("p");
  description.textContent = "Hỏi về doanh thu, tồn kho, giao dịch hoặc khách hàng.";
  state.append(title, description);
  assistantMessages.appendChild(state);
}

function renderMessages(messages) {
  assistantMessages.replaceChildren();
  if (!messages.length) {
    showEmptyState();
    return;
  }
  for (const item of messages) {
    addMessage(item.content, item.role);
  }
}

function renderConversationList() {
  assistantConversationList.replaceChildren();
  if (!conversations.length) {
    const empty = document.createElement("p");
    empty.className = "assistant-list-empty";
    empty.textContent = "Chưa có cuộc trò chuyện";
    assistantConversationList.appendChild(empty);
    return;
  }

  for (const conversation of conversations) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "assistant-conversation-item";
    button.textContent = conversation.title;
    button.setAttribute(
      "aria-current",
      String(conversation.id === activeConversationId),
    );
    button.disabled = chatBusy;
    button.addEventListener("click", () => selectConversation(conversation.id));
    assistantConversationList.appendChild(button);
  }
}

async function loadConversations(preferredId = activeConversationId) {
  const result = await requestJson("/dashboard/assistant/conversations");
  conversations = result.conversations || [];
  const selected = conversations.find((item) => item.id === preferredId)
    || conversations[0]
    || null;
  activeConversationId = selected ? selected.id : null;
  assistantCurrentTitle.textContent = selected
    ? selected.title
    : "Trợ lý phân tích dữ liệu";
  renderConversationList();

  if (selected) {
    await loadConversationHistory(selected.id);
  } else {
    showEmptyState();
  }
}

async function loadConversationHistory(conversationId) {
  assistantMessages.replaceChildren();
  const loading = document.createElement("div");
  loading.className = "assistant-empty-state assistant-loading";
  loading.textContent = "Đang tải cuộc trò chuyện...";
  assistantMessages.appendChild(loading);

  try {
    const query = new URLSearchParams({ conversation_id: String(conversationId) });
    const result = await requestJson(`/dashboard/assistant/history?${query}`);
    if (activeConversationId === conversationId) {
      renderMessages(result.messages || []);
    }
  } catch (error) {
    if (activeConversationId === conversationId) {
      assistantMessages.replaceChildren();
      addMessage(`Lỗi: ${error.message}`, "assistant");
    }
  }
}

async function createConversation() {
  const conversation = await requestJson("/dashboard/assistant/conversations", {
    method: "POST",
  });
  activeConversationId = conversation.id;
  conversations = [
    conversation,
    ...conversations.filter((item) => item.id !== conversation.id),
  ];
  assistantCurrentTitle.textContent = conversation.title;
  renderConversationList();
  showEmptyState();
  assistantQuestion.value = "";
  assistantQuestion.style.height = "auto";
  assistantQuestion.focus();
  return conversation;
}

async function selectConversation(conversationId) {
  if (chatBusy || conversationId === activeConversationId) return;
  activeConversationId = conversationId;
  const selected = conversations.find((item) => item.id === conversationId);
  assistantCurrentTitle.textContent = selected?.title || "Cuộc trò chuyện";
  renderConversationList();
  await loadConversationHistory(conversationId);
  assistantQuestion.focus();
}

function setAssistantOpen(isOpen) {
  assistantPanel.hidden = !isOpen;
  assistantToggle.hidden = isOpen;
  if (isOpen) assistantQuestion.focus();
}

assistantToggle.addEventListener("click", () => setAssistantOpen(true));
assistantClose.addEventListener("click", () => setAssistantOpen(false));
assistantNewChat.addEventListener("click", async () => {
  if (chatBusy) return;
  assistantNewChat.disabled = true;
  try {
    await createConversation();
  } catch (error) {
    addMessage(`Không tạo được chat mới: ${error.message}`, "assistant");
  } finally {
    assistantNewChat.disabled = false;
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !assistantPanel.hidden) {
    setAssistantOpen(false);
  }
  if (
    event.key === "Enter"
    && !event.shiftKey
    && !event.isComposing
    && document.activeElement === assistantQuestion
  ) {
    event.preventDefault();
    assistantForm.requestSubmit();
  }
});

assistantQuestion.addEventListener("input", () => {
  assistantQuestion.style.height = "auto";
  assistantQuestion.style.height = `${Math.min(assistantQuestion.scrollHeight, 144)}px`;
});

assistantForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (chatBusy) return;

  const question = assistantQuestion.value.trim();
  if (!question) return;

  const reportSelection = window.getDashboardReportSelection();
  if (reportSelection.error) {
    addMessage(reportSelection.error, "assistant");
    return;
  }

  chatBusy = true;
  assistantSend.disabled = true;
  assistantNewChat.disabled = true;
  renderConversationList();
  let waitingMessage = null;

  try {
    if (activeConversationId === null) {
      await createConversation();
      assistantQuestion.value = question;
    }

    addMessage(question, "user");
    assistantQuestion.value = "";
    assistantQuestion.style.height = "auto";
    waitingMessage = addMessage("Đang phân tích dữ liệu...", "assistant");

    const result = await requestJson("/dashboard/assistant/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        conversation_id: activeConversationId,
        ...reportSelection,
      }),
    });

    waitingMessage.textContent = result.answer;
    await loadConversations(activeConversationId);
  } catch (error) {
    if (waitingMessage) {
      waitingMessage.textContent = `Không nhận được câu trả lời: ${error.message}`;
    } else {
      addMessage(`Lỗi: ${error.message}`, "assistant");
    }
  } finally {
    chatBusy = false;
    assistantSend.disabled = false;
    assistantNewChat.disabled = false;
    renderConversationList();
    assistantQuestion.focus();
  }
});

loadConversations().catch((error) => {
  showEmptyState();
  addMessage(`Không tải được lịch sử chat: ${error.message}`, "assistant");
});
