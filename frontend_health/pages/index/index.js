const app = getApp();
const { overviewImages } = require("../../config/assets");

const EXERCISE_PLAN_PATH = "/api/v1/exercise/plan";
const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
const CALORIE_LIMIT_STORAGE_KEY = "health_agent_diet_daily_calorie_limit";
const EXERCISE_PAGE_STORAGE_KEY = "exercise_page_state";
const DEFAULT_DAILY_CALORIE_LIMIT_KCAL = 1600;
const DEFAULT_SETUP_GENDER = { label: "未设置", value: "unknown" };
const SETUP_GENDER_ITEMS = [
  DEFAULT_SETUP_GENDER,
  { label: "女", value: "female" },
  { label: "男", value: "male" },
  { label: "其他", value: "other" }
];

// 首页默认数据：避免接口返回前页面出现空字段。
const DEFAULT_SUMMARY = {
  steps: 0,
  exercise_completion: "0%",
  sleep_hours: 0,
  diet_completion: "72%",
  diet_consumed_kcal: 0,
  diet_limit_kcal: DEFAULT_DAILY_CALORIE_LIMIT_KCAL,
  agent_advice: "暂无建议"
};

const DEFAULT_DASHBOARD_METRICS = [
  { label: "体重", value: 83, iconSrc: overviewImages.done, fillClass: "fill-check" },
  { label: "运动", value: 0, detail: "0/0 项", iconSrc: overviewImages.run, fillClass: "fill-run" },
  {
    label: "饮食",
    value: 0,
    fillValue: 0,
    detail: `0/${DEFAULT_DAILY_CALORIE_LIMIT_KCAL} kcal`,
    overLimit: false,
    iconSrc: overviewImages.eat,
    fillClass: "fill-food"
  }
];

Page({
  data: {
    loading: true,
    errorMsg: "",
    userName: "Lily",
    isLoggedIn: false,
    authSheetVisible: false,
    profileSetupVisible: false,
    loginAttempted: false,
    authBusy: false,
    profileSetupBusy: false,
    authErrorText: "",
    setupAvatarUrl: "",
    setupNickname: "",
    setupNicknameFocus: false,
    setupGenderLabels: SETUP_GENDER_ITEMS.map((item) => item.label),
    setupGenderIndex: 0,
    setupSelectedGenderLabel: DEFAULT_SETUP_GENDER.label,
    setupBirthDate: "",
    setupHeightCm: "",
    setupWeightKg: "",
    setupTargetWeightKg: "",
    setupMedicalConditionsText: "",
    setupLifestyle: "",
    setupPreferences: "",
    pendingAvatarFilePath: "",
    todayText: "",
    overviewImages,
    summary: DEFAULT_SUMMARY,
    stepProgress: 0,
    exerciseProgress: 0,
    sleepProgress: 0,
    dietProgress: 0,
    todoLines: [1, 2, 3],
    weekGoals: [],
    dashboardMetrics: DEFAULT_DASHBOARD_METRICS
  },

  onLoad() {
    this.setData({
      todayText: this.formatToday(),
      weekGoals: this.buildWeekGoals(),
      setupAvatarUrl: overviewImages.avatar,
      setupNickname: ""
    });
  },

  onShow() {
    const isLoggedIn = app.isLoggedIn ? app.isLoggedIn() : Boolean(app.globalData.userId);
    this.setData({
      isLoggedIn,
      userName: app.globalData.userName || "Lily",
      authSheetVisible: !isLoggedIn
    });
    if (!isLoggedIn && !this.data.loginAttempted) {
      this.ensureWechatLogin();
    }
    this.fetchHomeSummary();
  },

  onPullDownRefresh() {
    // 下拉刷新复用首页 API 请求逻辑。
    this.fetchHomeSummary().then(() => {
      wx.stopPullDownRefresh();
    });
  },

  // 调用后端接口并绑定页面数据。
  fetchHomeSummary() {
    if (!app.globalData.userId) {
      const summary = DEFAULT_SUMMARY;
      const dietStats = this.calculateDietProgress([]);
      const exerciseStats = this.calculateExerciseProgress(this.loadCachedExercisePlan());

      this.setData({
        loading: false,
        errorMsg: "",
        summary,
        stepProgress: 0,
        exerciseProgress: exerciseStats.progress,
        sleepProgress: 0,
        dietProgress: dietStats.progress,
        dashboardMetrics: this.buildDashboardMetrics(summary, dietStats, exerciseStats)
      });
      return Promise.resolve();
    }

    this.setData({
      loading: true,
      errorMsg: ""
    });

    return Promise.resolve(DEFAULT_SUMMARY)
      .then((summary) => {
        return Promise.all([this.fetchDietProgress(), this.fetchExerciseProgress()]).then(
          ([dietStats, exerciseStats]) => ({
            summary,
            dietStats,
            exerciseStats
          })
        );
      })
      .then(({ summary, dietStats, exerciseStats }) => {
        const mergedSummary = Object.assign({}, summary, {
          exercise_completion: `${exerciseStats.progress}%`,
          diet_completion: `${dietStats.progress}%`,
          diet_consumed_kcal: dietStats.consumedCaloriesKcal,
          diet_limit_kcal: dietStats.dailyLimitKcal
        });

        this.setData({
          loading: false,
          summary: mergedSummary,
          stepProgress: this.clamp((mergedSummary.steps / 10000) * 100),
          exerciseProgress: exerciseStats.progress,
          sleepProgress: this.clamp((mergedSummary.sleep_hours / 8) * 100),
          dietProgress: dietStats.progress,
          dashboardMetrics: this.buildDashboardMetrics(mergedSummary, dietStats, exerciseStats)
        });
      })
      .catch(() => {
        const summary = DEFAULT_SUMMARY;
        const dietStats = this.calculateDietProgress([]);
        const exerciseStats = this.calculateExerciseProgress(this.loadCachedExercisePlan());

        this.setData({
          loading: false,
          summary,
          stepProgress: 0,
          exerciseProgress: exerciseStats.progress,
          sleepProgress: 0,
          dietProgress: dietStats.progress,
          dashboardMetrics: this.buildDashboardMetrics(summary, dietStats, exerciseStats)
        });
      });
  },

  navigateToProfile() {
    wx.navigateTo({
      url: "/pages/profile/index"
    });
  },

  navigateToLogin() {
    this.ensureWechatLogin();
    this.setData({
      authSheetVisible: true,
      authErrorText: ""
    });
  },

  ensureWechatLogin() {
    if (this.data.authBusy || (app.isLoggedIn && app.isLoggedIn())) {
      return;
    }

    this.setData({
      authBusy: true,
      loginAttempted: true,
      authSheetVisible: true,
      authErrorText: ""
    });

    wx.login({
      success: (loginRes) => {
        if (!loginRes.code) {
          this.setData({
            authBusy: false,
            authErrorText: "微信登录凭证为空"
          });
          return;
        }

        app.loginWithWechatCode(loginRes.code)
      .then((session) => {
        const user = session.user || {};
        this.setData({
          authBusy: false,
          isLoggedIn: true,
          userName: user.name || "Lily",
          authSheetVisible: false,
          setupNickname: user.name && user.name !== "微信用户" ? user.name : "",
          setupAvatarUrl: user.avatar_url || overviewImages.avatar,
          pendingAvatarFilePath: ""
        });

        if (session.is_new_user) {
          this.prepareProfileSetup(user);
          this.setData({
            profileSetupVisible: true
          });
        } else {
          this.fetchHomeSummary();
        }
      })
      .catch((error) => {
        const errorText = this.formatLoginError(error);
        console.error("openid login failed", error);
        this.setData({
          authBusy: false,
          authErrorText: errorText
        });
        wx.showToast({
          title: "登录失败",
          icon: "none",
          duration: 1600
        });
      });
      },
      fail: (error) => {
        const errorText = this.formatLoginError(error);
        console.error("wx.login failed", error);
        this.setData({
          authBusy: false,
          authErrorText: errorText
        });
      }
    });
  },

  formatLoginError(error) {
    const message = (error && (error.message || error.errMsg)) || "登录失败";
    if (message.indexOf("request:fail") !== -1 || message.indexOf("timeout") !== -1) {
      return "无法连接后端，请确认手机能访问 apiBaseUrl";
    }
    return message;
  },

  handleSetupNicknameInput(event) {
    this.setData({
      setupNickname: event.detail.value,
      setupNicknameFocus: false
    });
  },

  handleChooseSetupAvatar(event) {
    const avatarUrl = event.detail && event.detail.avatarUrl;
    if (!avatarUrl) {
      return;
    }
    this.setData({
      setupAvatarUrl: avatarUrl,
      pendingAvatarFilePath: avatarUrl
    });
  },

  handleUseDefaultNickname() {
    this.setData({
      setupNicknameFocus: true
    });
  },

  handleSetupGenderChange(event) {
    const rawIndex = Number(event.detail && event.detail.value);
    const setupGenderIndex = this.normalizeSetupGenderIndex(rawIndex);
    const genderItem = this.getSetupGenderItem(setupGenderIndex);
    this.setData({
      setupGenderIndex,
      setupSelectedGenderLabel: genderItem.label
    });
  },

  handleSetupBirthDateChange(event) {
    this.setData({
      setupBirthDate: event.detail.value
    });
  },

  handleSetupFieldInput(event) {
    const field = event.currentTarget.dataset.field;
    if (!field) {
      return;
    }
    this.setData({
      [field]: event.detail.value
    });
  },

  handleSkipProfileSetup() {
    this.setData({
      profileSetupVisible: false
    });
    this.fetchHomeSummary();
  },

  handleSaveProfileSetup() {
    const name = String(this.data.setupNickname || "").trim();
    if (!name) {
      wx.showToast({
        title: "请输入用户名",
        icon: "none"
      });
      return;
    }

    this.setData({
      profileSetupBusy: true
    });

    this.uploadSetupAvatarIfNeeded()
      .then((avatarUrl) => this.updateCurrentProfile({
        name,
        avatar_url: avatarUrl || this.data.setupAvatarUrl || null,
        gender: this.getSetupGenderItem(this.data.setupGenderIndex).value,
        birth_date: this.data.setupBirthDate || null,
        height_cm: this.toNullableNumber(this.data.setupHeightCm),
        weight_kg: this.toNullableNumber(this.data.setupWeightKg),
        target_weight_kg: this.toNullableNumber(this.data.setupTargetWeightKg),
        medical_conditions_text: this.data.setupMedicalConditionsText || "",
        lifestyle: this.data.setupLifestyle || null,
        preferences: this.data.setupPreferences || null
      }))
      .then((user) => {
        if (app.updateAuthUser) {
          app.updateAuthUser(user);
        } else {
          app.globalData.userName = user.name || name;
          app.globalData.avatarUrl = user.avatar_url || this.data.setupAvatarUrl;
        }
        this.setData({
          profileSetupBusy: false,
          profileSetupVisible: false,
          userName: app.globalData.userName || "Lily"
        });
        this.fetchHomeSummary();
      })
      .catch((error) => {
        this.setData({
          profileSetupBusy: false
        });
        wx.showToast({
          title: error.message || "保存失败",
          icon: "none",
          duration: 1600
        });
      });
  },

  prepareProfileSetup(user) {
    const genderIndex = this.normalizeSetupGenderIndex(
      SETUP_GENDER_ITEMS.findIndex((item) => item.value === (user.gender || "unknown"))
    );
    const genderItem = this.getSetupGenderItem(genderIndex);
    this.setData({
      setupNickname: user.name && user.name !== "微信用户" ? user.name : "",
      setupAvatarUrl: user.avatar_url || overviewImages.avatar,
      setupGenderIndex: genderIndex,
      setupSelectedGenderLabel: genderItem.label,
      setupBirthDate: user.birth_date || "",
      setupHeightCm: user.height_cm === null || user.height_cm === undefined ? "" : String(user.height_cm),
      setupWeightKg: user.weight_kg === null || user.weight_kg === undefined ? "" : String(user.weight_kg),
      setupTargetWeightKg:
        user.target_weight_kg === null || user.target_weight_kg === undefined
          ? ""
          : String(user.target_weight_kg),
      setupMedicalConditionsText: "",
      setupLifestyle: user.lifestyle || "",
      setupPreferences: user.preferences || ""
    });
  },

  normalizeSetupGenderIndex(index) {
    if (!Number.isInteger(index) || index < 0 || index >= SETUP_GENDER_ITEMS.length) {
      return 0;
    }
    return index;
  },

  getSetupGenderItem(index) {
    return SETUP_GENDER_ITEMS[this.normalizeSetupGenderIndex(Number(index))] || DEFAULT_SETUP_GENDER;
  },

  handleGoalTap(event) {
    const index = Number(event.currentTarget.dataset.index);
    const weekGoals = this.data.weekGoals.map((item, itemIndex) => {
      if (itemIndex !== index) {
        return item;
      }

      return {
        ...item,
        done: !item.done
      };
    });

    this.setData({ weekGoals });
  },

  navigateToPage(event) {
    const url = event.currentTarget.dataset.url;

    if (!url) {
      return;
    }

    if (!app.globalData.userId) {
      this.setData({
        authSheetVisible: true,
        authErrorText: ""
      });
      return;
    }

    wx.navigateTo({ url });
  },

  updateCurrentProfile(payload) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      wx.request({
        url: `${baseUrl}/api/v1/profiles/me`,
        method: "PUT",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        data: payload,
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300 && res.data) {
            resolve(res.data);
            return;
          }
          reject(new Error((res.data && res.data.detail) || `Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  uploadSetupAvatarIfNeeded() {
    const filePath = this.data.pendingAvatarFilePath;
    if (!filePath) {
      return Promise.resolve(this.data.setupAvatarUrl || "");
    }

    return this.requestAvatarUploadPolicy(filePath)
      .then((policy) =>
        this.uploadFileToOss(filePath, policy).then(() => policy.avatar_url)
      )
      .catch(() => Promise.resolve(filePath));
  },

  requestAvatarUploadPolicy(filePath) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      wx.request({
        url: `${baseUrl}/api/v1/profiles/me/avatar-upload-policy`,
        method: "POST",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        data: {
          filename: this.extractFilename(filePath),
          content_type: this.resolveImageContentType(filePath)
        },
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300 && res.data) {
            resolve(res.data);
            return;
          }
          reject(new Error((res.data && res.data.detail) || `Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  uploadFileToOss(filePath, policy) {
    return new Promise((resolve, reject) => {
      wx.uploadFile({
        url: policy.upload_url,
        filePath,
        name: "file",
        formData: policy.form_data,
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(res);
            return;
          }
          reject(new Error(`Unexpected OSS status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  toNullableNumber(value) {
    const numberValue = Number(value);
    if (value === "" || Number.isNaN(numberValue)) {
      return null;
    }
    return numberValue;
  },

  fetchDietProgress() {
    return this.requestTodayDietLogs()
      .then((logs) => this.calculateDietProgress(logs))
      .catch(() => this.calculateDietProgress([]));
  },

  fetchExerciseProgress() {
    return this.requestTodayExercisePlan()
      .then((planItems) => this.calculateExerciseProgress(planItems))
      .catch(() => this.calculateExerciseProgress(this.loadCachedExercisePlan()));
  },

  requestTodayDietLogs() {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    const mealDate = this.formatDateForApi(new Date());

    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}/api/v1/diet/me/logs`,
        method: "GET",
        data: {
          meal_date: mealDate
        },
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300 && Array.isArray(res.data)) {
            resolve(res.data);
            return;
          }
          reject(new Error(`Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  requestTodayExercisePlan() {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}${EXERCISE_PLAN_PATH}`,
        method: "GET",
        data: {
          plan_date: this.formatDateForApi(new Date())
        },
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300 && res.data) {
            resolve(this.normalizeExercisePlan(res.data));
            return;
          }
          reject(new Error(`Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  calculateDietProgress(logs) {
    const dailyLimitKcal = this.getDailyCalorieLimit();
    const consumedCaloriesKcal = Math.round(
      (Array.isArray(logs) ? logs : []).reduce(
        (sum, log) => sum + (Number(log.total_calories_kcal) || 0),
        0
      )
    );
    return {
      consumedCaloriesKcal,
      dailyLimitKcal,
      progress: this.toPercent((consumedCaloriesKcal / dailyLimitKcal) * 100),
      fillProgress: this.clamp((consumedCaloriesKcal / dailyLimitKcal) * 100),
      overLimit: consumedCaloriesKcal > dailyLimitKcal
    };
  },

  calculateExerciseProgress(planItems) {
    const items = Array.isArray(planItems) ? planItems : [];
    const totalCount = items.length;
    const completedCount = items.filter((item) => item && item.completed).length;

    return {
      completedCount,
      totalCount,
      progress: totalCount ? this.toPercent((completedCount / totalCount) * 100) : 0
    };
  },

  buildDashboardMetrics(summary, dietStats, exerciseStats) {
    return [
      { label: "体重", value: 83, iconSrc: overviewImages.done, fillClass: "fill-check" },
      {
        label: "运动",
        value: exerciseStats.progress,
        detail: `${exerciseStats.completedCount}/${exerciseStats.totalCount} 项`,
        iconSrc: overviewImages.run,
        fillClass: "fill-run"
      },
      {
        label: "饮食",
        value: dietStats.progress,
        fillValue: dietStats.fillProgress,
        detail: `${dietStats.consumedCaloriesKcal}/${dietStats.dailyLimitKcal} kcal`,
        overLimit: dietStats.overLimit,
        iconSrc: overviewImages.eat,
        fillClass: "fill-food"
      }
    ];
  },

  normalizeExercisePlan(data) {
    const source = Array.isArray(data) ? data : data && (data.plan || data.items);

    if (!Array.isArray(source)) {
      return [];
    }

    return source.map((item) => ({
      id: String(item.id || ""),
      completed: Boolean(item.completed)
    }));
  },

  loadCachedExercisePlan() {
    try {
      const cachedState = wx.getStorageSync(EXERCISE_PAGE_STORAGE_KEY) || {};
      return this.normalizeExercisePlan(cachedState.planItems || []);
    } catch (error) {
      return [];
    }
  },

  getDailyCalorieLimit() {
    try {
      const storedLimit = Number(wx.getStorageSync(CALORIE_LIMIT_STORAGE_KEY));
      if (storedLimit > 0) {
        return storedLimit;
      }
    } catch (error) {
      // 本地缓存不可用时使用默认上限。
    }
    return DEFAULT_DAILY_CALORIE_LIMIT_KCAL;
  },

  // 统一清洗接口数据，降低后端字段缺失或类型不一致导致的渲染风险。
  normalizeSummary(data) {
    return {
      steps: Number(data.steps) || 0,
      exercise_completion: data.exercise_completion || "0%",
      sleep_hours: Number(data.sleep_hours) || 0,
      diet_completion: data.diet_completion || "0%",
      diet_consumed_kcal: Number(data.diet_consumed_kcal) || 0,
      diet_limit_kcal: Number(data.diet_limit_kcal) || DEFAULT_DAILY_CALORIE_LIMIT_KCAL,
      agent_advice: data.agent_advice || "暂无建议"
    };
  },

  // 解析 "80%" 这类百分比字符串，用于进度条宽度。
  parsePercent(value) {
    const percent = Number(String(value).replace("%", ""));
    return this.clamp(percent);
  },

  // 将进度限制在 0-100，避免异常数据撑破进度条。
  clamp(value) {
    if (Number.isNaN(value)) {
      return 0;
    }
    return Math.max(0, Math.min(100, Math.round(value)));
  },

  toPercent(value) {
    if (Number.isNaN(value)) {
      return 0;
    }
    return Math.max(0, Math.round(value));
  },

  // 格式化当天日期，用作首页标题。
  formatToday() {
    const date = new Date();
    const month = date.getMonth() + 1;
    const day = date.getDate();
    const weekMap = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
    return `${month}月${day}日 ${weekMap[date.getDay()]}`;
  },

  formatDateForApi(date) {
    const year = date.getFullYear();
    const month = this.padNumber(date.getMonth() + 1);
    const day = this.padNumber(date.getDate());
    return `${year}-${month}-${day}`;
  },

  extractFilename(filePath) {
    const cleanedPath = String(filePath || "").split("?")[0];
    const parts = cleanedPath.split(/[\\/]/);
    return parts[parts.length - 1] || `avatar-${Date.now()}.jpg`;
  },

  resolveImageContentType(filePath) {
    const filename = this.extractFilename(filePath).toLowerCase();
    if (filename.endsWith(".png")) {
      return "image/png";
    }
    if (filename.endsWith(".webp")) {
      return "image/webp";
    }
    return "image/jpeg";
  },

  padNumber(value) {
    return value < 10 ? `0${value}` : String(value);
  },

  buildWeekGoals() {
    const labels = ["Mon", "Tue", "Wed", "Thr", "Fri", "Sat", "Sun"];
    const todayIndex = (new Date().getDay() + 6) % 7;

    return labels.map((label, index) => ({
      label,
      done: index < todayIndex,
      today: index === todayIndex
    }));
  }
});
