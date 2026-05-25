const app = getApp();

const CHAT_PATH = "/api/v1/chat";
const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
const SESSION_STORAGE_KEY = "health_agent_chat_session_id";

const INITIAL_MESSAGES = [
  {
    id: "message-agent-1",
    role: "agent",
    rowClass: "message-row-agent",
    avatarClass: "avatar-agent",
    bubbleClass: "bubble-agent",
    avatar: "A",
    content: "你好，我是健康 Agent。今天想先聊运动、饮食、睡眠，还是打卡安排？",
    time: "刚刚"
  }
];

Page({
  data: {
    messages: INITIAL_MESSAGES,
    draftText: "",
    canSend: false,
    sending: false,
    sessionId: "",
    scrollAnchor: "message-agent-1"
  },

  onLoad() {
    this.setData({
      sessionId: this.ensureSessionId()
    });
  },

  handleInput(event) {
    const draftText = event.detail.value;

    this.setData({
      draftText,
      canSend: draftText.trim().length > 0 && !this.data.sending
    });
  },

  handleSend() {
    const content = this.data.draftText.trim();

    if (!content) {
      return;
    }

    if (this.data.sending) {
      return;
    }

    const now = new Date();
    const message = {
      id: `message-user-${now.getTime()}`,
      role: "user",
      rowClass: "message-row-user",
      avatarClass: "avatar-user",
      bubbleClass: "bubble-user",
      avatar: "我",
      content,
      time: this.formatTime(now)
    };
    const pendingMessage = {
      id: `message-agent-${now.getTime()}`,
      role: "agent",
      rowClass: "message-row-agent",
      avatarClass: "avatar-agent",
      bubbleClass: "bubble-agent bubble-pending",
      avatar: "A",
      content: "正在思考...",
      time: this.formatTime(now)
    };

    this.setData({
      messages: this.data.messages.concat(message, pendingMessage),
      draftText: "",
      canSend: false,
      sending: true,
      scrollAnchor: pendingMessage.id
    });

    this.requestChat(content)
      .then((data) => {
        this.replaceMessage(pendingMessage.id, {
          content: data.answer || "后端没有返回回答。",
          bubbleClass: "bubble-agent",
          time: this.formatTime(new Date())
        });

        if (data.session_id) {
          this.saveSessionId(data.session_id);
          this.setData({
            sessionId: data.session_id
          });
        }
      })
      .catch(() => {
        this.replaceMessage(pendingMessage.id, {
          content: "后端暂时没有返回，确认 FastAPI 已启动后再试。",
          bubbleClass: "bubble-agent bubble-error",
          time: this.formatTime(new Date())
        });
      })
      .finally(() => {
        const draftText = this.data.draftText;
        this.setData({
          sending: false,
          canSend: draftText.trim().length > 0
        });
      });
  },

  requestChat(message) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    const sessionId = this.data.sessionId || this.ensureSessionId();

    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}${CHAT_PATH}`,
        method: "POST",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        data: {
          session_id: sessionId,
          message
        },
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300 && res.data) {
            resolve(res.data);
            return;
          }
          reject(new Error(`Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  replaceMessage(messageId, patch) {
    const messages = this.data.messages.map((message) => {
      if (message.id !== messageId) {
        return message;
      }
      return Object.assign({}, message, patch);
    });

    this.setData({
      messages,
      scrollAnchor: messageId
    });
  },

  handleCopy(event) {
    const content = event.currentTarget.dataset.content || "";

    if (!content) {
      return;
    }

    wx.setClipboardData({
      data: content,
      success: () => {
        wx.showToast({
          title: "已复制",
          icon: "success",
          duration: 1000
        });
      }
    });
  },

  ensureSessionId() {
    try {
      const storedSessionId = wx.getStorageSync(SESSION_STORAGE_KEY);
      if (storedSessionId) {
        return storedSessionId;
      }
    } catch (error) {
      // 本地缓存不可用时仍可使用当前页面会话。
    }

    const sessionId = `wx-chat-${Date.now()}`;
    this.saveSessionId(sessionId);
    return sessionId;
  },

  saveSessionId(sessionId) {
    try {
      wx.setStorageSync(SESSION_STORAGE_KEY, sessionId);
    } catch (error) {
      // 缓存失败不影响接口调用。
    }
  },

  formatTime(date) {
    const hours = this.padNumber(date.getHours());
    const minutes = this.padNumber(date.getMinutes());

    return `${hours}:${minutes}`;
  },

  padNumber(value) {
    return value < 10 ? `0${value}` : String(value);
  },

  handleBack() {
    const pages = getCurrentPages();

    if (pages.length > 1) {
      wx.navigateBack();
      return;
    }

    wx.reLaunch({
      url: "/pages/index/index"
    });
  }
});
