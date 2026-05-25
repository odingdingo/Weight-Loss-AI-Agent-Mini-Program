App({
  onLaunch() {
    this.loadAuthSession();
  },

  globalData: {
    // 后端服务域名占位。生产环境请替换为已配置到微信小程序后台的合法域名。
    apiBaseUrl: "",
    userId: null,
    accessToken: "",
    phoneNumber: "",
    userName: "",
    avatarUrl: ""
  },

  authStorageKey: "health_agent_auth_session",

  loadAuthSession() {
    try {
      const session = wx.getStorageSync(this.authStorageKey);
      if (session && session.user && session.access_token) {
        this.applyAuthSession(session);
      }
    } catch (error) {
      // 本地缓存不可用时保持未登录状态。
    }
  },

  loginWithWechatCode(loginCode) {
    const baseUrl = this.globalData.apiBaseUrl || "http://127.0.0.1:8000";

    return new Promise((resolve, reject) => {
      wx.request({
        url: `${baseUrl}/api/v1/auth/wechat/login`,
        method: "POST",
        header: {
          "content-type": "application/json"
        },
        data: {
          login_code: loginCode
        },
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300 && res.data) {
            this.applyAuthSession(res.data);
            try {
              wx.setStorageSync(this.authStorageKey, res.data);
            } catch (error) {
              // 缓存失败不影响当前会话。
            }
            resolve(res.data);
            return;
          }
          console.error("openid login API failed", res);
          reject(new Error((res.data && res.data.detail) || `Unexpected status code: ${res.statusCode}`));
        },
        fail: (error) => {
          console.error("openid login request failed", error);
          reject(error);
        }
      });
    });
  },

  loginWithPhoneCode(payload) {
    const baseUrl = this.globalData.apiBaseUrl || "http://127.0.0.1:8000";
    const body = {
      phone_code: payload.phoneCode || null,
      phone_number: payload.phoneNumber || null,
      nickname: payload.nickname || null,
      avatar_url: payload.avatarUrl || null,
      gender: payload.gender || null
    };

    return new Promise((resolve, reject) => {
      wx.request({
        url: `${baseUrl}/api/v1/auth/wechat/phone-login`,
        method: "POST",
        header: {
          "content-type": "application/json"
        },
        data: body,
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300 && res.data) {
            this.applyAuthSession(res.data);
            try {
              wx.setStorageSync(this.authStorageKey, res.data);
            } catch (error) {
              // 缓存失败不影响当前会话。
            }
            resolve(res.data);
            return;
          }
          reject(new Error((res.data && res.data.detail) || `Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  applyAuthSession(session) {
    const user = session.user || {};
    this.globalData.userId = user.id || null;
    this.globalData.accessToken = session.access_token || "";
    this.globalData.phoneNumber = user.phone_number || "";
    this.globalData.userName = user.name || "";
    this.globalData.avatarUrl = user.avatar_url || "";
  },

  updateAuthUser(user) {
    this.globalData.userName = user.name || this.globalData.userName;
    this.globalData.avatarUrl = user.avatar_url || this.globalData.avatarUrl;
    this.globalData.phoneNumber = user.phone_number || this.globalData.phoneNumber;
    try {
      const session = wx.getStorageSync(this.authStorageKey);
      if (session && session.user) {
        session.user = Object.assign({}, session.user, user);
        wx.setStorageSync(this.authStorageKey, session);
      }
    } catch (error) {
      // 缓存更新失败不影响当前会话。
    }
  },

  getAuthHeader() {
    if (!this.globalData.accessToken) {
      return {};
    }
    return {
      Authorization: `Bearer ${this.globalData.accessToken}`
    };
  },

  isLoggedIn() {
    return Boolean(this.globalData.userId && this.globalData.accessToken);
  },

  getCurrentUserId() {
    return this.globalData.userId || null;
  }
});
