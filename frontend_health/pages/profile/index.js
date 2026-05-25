const app = getApp();
const { overviewImages } = require("../../config/assets");

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
const PROFILE_STORAGE_KEY = "health_agent_profile_state";

const DEFAULT_GENDER = { label: "未设置", value: "unknown" };
const GENDER_ITEMS = [
  DEFAULT_GENDER,
  { label: "女", value: "female" },
  { label: "男", value: "male" },
  { label: "其他", value: "other" }
];

const DEFAULT_PROFILE = {
  name: "Lily",
  gender: "unknown",
  birth_date: "1995-01-01",
  height_cm: "170",
  weight_kg: "68",
  target_weight_kg: "60",
  medical_conditions_text: "高血压：自报，需低盐和中低强度运动\n膝关节不适：跑步后偶发不适",
  lifestyle: "久坐办公，想改善作息和体能",
  preferences: "喜欢快走和清淡饮食"
};

Page({
  data: {
    profile: DEFAULT_PROFILE,
    displayName: DEFAULT_PROFILE.name,
    avatarSrc: overviewImages.avatar,
    avatarText: "L",
    genderLabels: GENDER_ITEMS.map((item) => item.label),
    genderIndex: 0,
    selectedGenderLabel: DEFAULT_GENDER.label,
    loading: false,
    saving: false,
    loginBusy: false,
    statusText: "",
    authStatusText: "未登录",
    loginErrorText: ""
  },

  onLoad() {
    this.commitProfile(DEFAULT_PROFILE, {
      loading: false,
      statusText: "默认资料"
    });
    this.loadLocalProfile();
    this.refreshAuthState();
    this.fetchProfile();
  },

  loadLocalProfile() {
    try {
      const cached = wx.getStorageSync(PROFILE_STORAGE_KEY);
      if (cached && cached.profile) {
        this.commitProfile(cached.profile);
      }
    } catch (error) {
      // 本地缓存失败不影响页面加载。
    }
  },

  fetchProfile() {
    if (!app.globalData.userId) {
      this.setData({
        loading: false,
        statusText: "请先登录"
      });
      return;
    }

    this.setData({
      loading: true,
      statusText: "同步中"
    });

    this.requestProfile()
      .then((data) => {
        const profile = this.normalizeProfile(data);
        this.commitProfile(profile, {
          loading: false,
          statusText: "已同步"
        });
        this.saveLocalProfile(profile);
      })
      .catch(() => {
        this.setData({
          loading: false,
          statusText: "本地资料"
        });
      });
  },

  requestProfile() {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}/api/v1/profiles/me`,
        method: "GET",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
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

  handleFieldInput(event) {
    const field = event.currentTarget.dataset.field;
    if (field === "name") {
      return;
    }

    const profile = Object.assign({}, this.data.profile, {
      [field]: event.detail.value
    });

    this.commitProfile(profile);
  },

  handleGenderChange(event) {
    const genderIndex = this.normalizeGenderIndex(Number(event.detail && event.detail.value));
    const gender = this.getGenderItem(genderIndex).value;
    const profile = Object.assign({}, this.data.profile, {
      gender
    });

    this.commitProfile(profile, {
      genderIndex
    });
  },

  handleBirthDateChange(event) {
    const profile = Object.assign({}, this.data.profile, {
      birth_date: event.detail.value
    });

    this.commitProfile(profile);
  },

  handleSave() {
    const profile = this.normalizeProfile(this.data.profile);

    this.saveLocalProfile(profile);
    this.setData({
      saving: true,
      statusText: "保存中"
    });

    this.updateProfile(profile)
      .then((data) => {
        const syncedProfile = this.normalizeProfile(data);
        this.commitProfile(syncedProfile, {
          saving: false,
          statusText: "已保存"
        });
        this.saveLocalProfile(syncedProfile);
        wx.showToast({
          title: "已保存",
          icon: "success",
          duration: 1000
        });
      })
      .catch(() => {
        this.setData({
          saving: false,
          statusText: "已本地保存"
        });
        wx.showToast({
          title: "已本地保存",
          icon: "none",
          duration: 1200
        });
      });
  },

  updateProfile(profile) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}/api/v1/profiles/me`,
        method: "PUT",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        data: this.buildProfilePayload(profile),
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

  buildProfilePayload(profile) {
    return {
      name: "Lily",
      gender: profile.gender || "unknown",
      birth_date: profile.birth_date || null,
      height_cm: this.toNullableNumber(profile.height_cm),
      weight_kg: this.toNullableNumber(profile.weight_kg),
      target_weight_kg: this.toNullableNumber(profile.target_weight_kg),
      medical_conditions_text: profile.medical_conditions_text || "",
      lifestyle: profile.lifestyle || null,
      preferences: profile.preferences || null
    };
  },

  normalizeProfile(data) {
    const rawProfile = data || {};
    const source = Object.assign({}, DEFAULT_PROFILE, rawProfile);
    const medicalConditionsText =
      rawProfile.medical_conditions_text !== undefined && rawProfile.medical_conditions_text !== null
        ? rawProfile.medical_conditions_text
        : rawProfile.medical_conditions !== undefined
          ? this.formatMedicalConditionsText(rawProfile.medical_conditions)
          : DEFAULT_PROFILE.medical_conditions_text;

    return {
      name: "Lily",
      gender: source.gender || "unknown",
      birth_date: source.birth_date || "",
      height_cm: source.height_cm === null || source.height_cm === undefined ? "" : String(source.height_cm),
      weight_kg: source.weight_kg === null || source.weight_kg === undefined ? "" : String(source.weight_kg),
      target_weight_kg:
        source.target_weight_kg === null || source.target_weight_kg === undefined
          ? ""
          : String(source.target_weight_kg),
      medical_conditions_text: medicalConditionsText,
      lifestyle: source.lifestyle || "",
      preferences: source.preferences || ""
    };
  },

  formatMedicalConditionsText(conditions) {
    if (!Array.isArray(conditions) || !conditions.length) {
      return "";
    }

    return conditions
      .filter((item) => item && item.name)
      .map((item) => {
        const notes = item.notes ? `：${item.notes}` : "";
        return `${item.name}${notes}`;
      })
      .join("\n");
  },

  commitProfile(profile, extraData) {
    const normalizedProfile = Object.assign({}, profile, {
      name: "Lily"
    });
    const displayName = "Lily";
    const genderIndex = this.normalizeGenderIndex(
      GENDER_ITEMS.findIndex((item) => item.value === profile.gender)
    );
    const genderItem = this.getGenderItem(genderIndex);
    const data = Object.assign(
      {
        profile: normalizedProfile,
        displayName,
        avatarText: displayName.slice(0, 1).toUpperCase(),
        genderIndex,
        selectedGenderLabel: genderItem.label
      },
      extraData || {}
    );

    this.setData(data);
  },

  saveLocalProfile(profile) {
    try {
      wx.setStorageSync(PROFILE_STORAGE_KEY, {
        profile
      });
    } catch (error) {
      // 本地缓存失败不阻断保存流程。
    }
  },

  refreshAuthState() {
    this.setData({
      authStatusText: app.globalData.userId
        ? `已登录 ${app.globalData.userName || this.data.displayName}`
        : "未登录"
    });
  },

  normalizeGenderIndex(index) {
    if (!Number.isInteger(index) || index < 0 || index >= GENDER_ITEMS.length) {
      return 0;
    }
    return index;
  },

  getGenderItem(index) {
    return GENDER_ITEMS[this.normalizeGenderIndex(Number(index))] || DEFAULT_GENDER;
  },

  handleWechatLogin() {
    this.setData({
      loginBusy: true,
      statusText: "登录中",
      loginErrorText: ""
    });

    wx.login({
      success: (loginRes) => {
        if (!loginRes.code) {
          this.setData({
            loginBusy: false,
            statusText: "登录失败",
            loginErrorText: "微信登录凭证为空"
          });
          return;
        }
        app.loginWithWechatCode(loginRes.code)
          .then((session) => {
            this.refreshAuthState();
            this.setData({
              loginBusy: false,
              statusText: session.is_new_user ? "已注册并登录" : "已登录",
              loginErrorText: ""
            });
            this.fetchProfile();
            wx.showToast({
              title: session.is_new_user ? "注册成功" : "登录成功",
              icon: "success",
              duration: 1000
            });
          })
          .catch((error) => {
            this.setData({
              loginBusy: false,
              statusText: "登录失败",
              loginErrorText: error.message || "登录失败"
            });
            wx.showToast({
              title: error.message || "登录失败",
              icon: "none",
              duration: 1600
            });
          });
      },
      fail: (error) => {
        this.setData({
          loginBusy: false,
          statusText: "登录失败",
          loginErrorText: error.errMsg || "微信登录失败"
        });
      }
    });
  },

  toNullableNumber(value) {
    const numberValue = Number(value);
    if (value === "" || Number.isNaN(numberValue)) {
      return null;
    }
    return numberValue;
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
