const app = getApp();

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
const CHAT_PATH = "/api/v1/chat";
const EXERCISE_PLAN_PATH = "/api/v1/exercise/plan";
const EXERCISE_PLAN_UPDATE_PATH = "/api/v1/exercise/plan/completion";
const EXERCISE_RECORD_UPLOAD_PATH = "/api/v1/exercise/records";
const STORAGE_KEY = "exercise_page_state";
const ADVICE_SESSION_STORAGE_KEY = "health_agent_exercise_advice_session_id";

const DEFAULT_PLAN = [
  {
    id: "warmup",
    title: "动态热身",
    detail: "肩颈、髋部和踝关节活动",
    duration: "8 分钟",
    completed: false
  },
  {
    id: "cardio",
    title: "有氧训练",
    detail: "快走、慢跑或椭圆机",
    duration: "25 分钟",
    completed: false
  },
  {
    id: "strength",
    title: "力量训练",
    detail: "深蹲、俯卧撑和核心支撑",
    duration: "18 分钟",
    completed: false
  },
  {
    id: "stretch",
    title: "拉伸放松",
    detail: "腿后侧、肩背和腰腹放松",
    duration: "10 分钟",
    completed: false
  }
];

Page({
  data: {
    loading: true,
    todayText: "",
    planItems: [],
    uploadedRecords: [],
    completedCount: 0,
    completionRate: 0,
    planFormVisible: false,
    savingPlan: false,
    swipedPlanId: "",
    advising: false,
    agentAdvice: "加载运动计划后，Agent 会结合你的基础信息和健康限制评估今日安排。",
    planForm: {
      title: "",
      detail: "",
      planTime: ""
    }
  },

  onLoad() {
    this.setData({
      todayText: this.formatToday()
    });
    this.fetchExercisePlan();
  },

  onPullDownRefresh() {
    this.fetchExercisePlan().then(() => {
      wx.stopPullDownRefresh();
    });
  },

  onUnload() {
    if (this.exerciseAdviceTimer) {
      clearTimeout(this.exerciseAdviceTimer);
    }
  },

  fetchExercisePlan() {
    const cachedState = this.loadCachedState();

    this.setData({
      loading: true
    });

    return this.requestExercisePlan()
      .then((data) => {
        const planItems = this.normalizePlan(data, false);
        const uploadedRecords = this.normalizeRecords(cachedState.uploadedRecords);

        this.commitExerciseData(planItems, uploadedRecords, {
          loading: false
        });
        this.scheduleExerciseAdvice(planItems);
      })
      .catch(() => {
        const planItems = this.mergeCachedPlan(DEFAULT_PLAN, cachedState.planItems);
        const uploadedRecords = this.normalizeRecords(cachedState.uploadedRecords);

        this.commitExerciseData(planItems, uploadedRecords, {
          loading: false
        });
        this.scheduleExerciseAdvice(planItems);
      });
  },

  requestExercisePlan() {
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
            resolve(res.data);
            return;
          }
          reject(new Error(`Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  handlePlanChange(event) {
    const checkedMap = {};
    const checkedValues = event.detail.value || [];

    checkedValues.forEach((id) => {
      checkedMap[id] = true;
    });

    const planItems = this.data.planItems.map((item) =>
      Object.assign({}, item, {
        completed: Boolean(checkedMap[item.id])
      })
    );

    this.commitExerciseData(planItems, this.data.uploadedRecords);
    this.saveExerciseState(planItems, this.data.uploadedRecords);
    this.scheduleExerciseAdvice(planItems);
    this.syncPlanCompletion(planItems).catch(() => {
      wx.showToast({
        title: "计划已本地保存",
        icon: "none"
      });
    });
  },

  handleOpenPlanForm() {
    this.setData({
      planFormVisible: true,
      swipedPlanId: ""
    });
  },

  handleClosePlanForm() {
    if (this.data.savingPlan) {
      return;
    }

    this.setData({
      planFormVisible: false
    });
  },

  handlePlanFormInput(event) {
    const field = event.currentTarget.dataset.field;
    const updates = {};

    if (!field) {
      return;
    }

    updates[`planForm.${field}`] = event.detail.value;
    this.setData(updates);
  },

  handlePlanTimeChange(event) {
    this.setData({
      "planForm.planTime": event.detail.value
    });
  },

  handleCreatePlan() {
    const form = this.data.planForm;
    const title = form.title.trim();
    const detail = form.detail.trim();
    const planTime = form.planTime.trim();

    if (!title) {
      wx.showToast({
        title: "请输入运动名称",
        icon: "none"
      });
      return;
    }

    if (!planTime) {
      wx.showToast({
        title: "请选择计划时间",
        icon: "none"
      });
      return;
    }

    this.setData({
      savingPlan: true
    });

    this.createExercisePlan({
      exercise_name: title,
      description: detail,
      plan_time: planTime
    })
      .then((createdPlan) => {
        const createdItems = this.normalizePlan({ plan: [createdPlan] }, false);
        const planItems = this.data.planItems.concat(createdItems);

        this.commitExerciseData(planItems, this.data.uploadedRecords, {
          planFormVisible: false,
          savingPlan: false,
          planForm: {
            title: "",
            detail: "",
            planTime: ""
          }
        });
        this.saveExerciseState(planItems, this.data.uploadedRecords);
        this.scheduleExerciseAdvice(planItems);
      })
      .catch(() => {
        this.setData({
          savingPlan: false
        });
        wx.showToast({
          title: "添加失败，请稍后重试",
          icon: "none"
        });
      });
  },

  createExercisePlan(payload) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}${EXERCISE_PLAN_PATH}`,
        method: "POST",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        data: Object.assign({}, payload, {
          plan_date: this.formatDateForApi(new Date())
        }),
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

  handlePlanTouchStart(event) {
    const touch = event.changedTouches && event.changedTouches[0];
    this.planTouchStartX = touch ? touch.clientX : 0;
  },

  handlePlanTouchMove(event) {
    const touch = event.changedTouches && event.changedTouches[0];
    const planId = String(event.currentTarget.dataset.id || "");

    if (!touch || !planId) {
      return;
    }

    const deltaX = touch.clientX - this.planTouchStartX;

    if (deltaX < -36 && this.data.swipedPlanId !== planId) {
      this.setData({
        swipedPlanId: planId
      });
    } else if (deltaX > 24 && this.data.swipedPlanId === planId) {
      this.setData({
        swipedPlanId: ""
      });
    }
  },

  handleDeletePlan(event) {
    const planId = String(event.currentTarget.dataset.id || "");

    if (!planId) {
      return;
    }

    wx.showModal({
      title: "删除计划",
      content: "确认删除这条运动计划？",
      confirmText: "删除",
      confirmColor: "#b9442f",
      success: (res) => {
        if (!res.confirm) {
          return;
        }

        this.deleteExercisePlan(planId)
          .then(() => {
            const planItems = this.data.planItems.filter((item) => item.id !== planId);
            this.commitExerciseData(planItems, this.data.uploadedRecords, {
              swipedPlanId: ""
            });
            this.saveExerciseState(planItems, this.data.uploadedRecords);
            this.scheduleExerciseAdvice(planItems);
          })
          .catch(() => {
            wx.showToast({
              title: "删除失败，请稍后重试",
              icon: "none"
            });
          });
      }
    });
  },

  deleteExercisePlan(planId) {
    const numericId = Number(planId);

    if (!Number.isFinite(numericId) || numericId <= 0) {
      return Promise.resolve({
        skipped: true
      });
    }

    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}${EXERCISE_PLAN_PATH}/${numericId}`,
        method: "DELETE",
        header: app.getAuthHeader ? app.getAuthHeader() : {},
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(res.data);
            return;
          }
          reject(new Error(`Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  handleUploadRecord() {
    if (wx.chooseMedia) {
      wx.chooseMedia({
        count: 1,
        mediaType: ["image", "video"],
        sourceType: ["album", "camera"],
        camera: "back",
        success: (res) => {
          const file = res.tempFiles && res.tempFiles[0];
          if (file) {
            this.addUploadedRecord(file);
          }
        }
      });
      return;
    }

    wx.chooseImage({
      count: 1,
      sourceType: ["album", "camera"],
      success: (res) => {
        const tempFiles = res.tempFiles || [];
        const file = tempFiles[0] || {
          tempFilePath: res.tempFilePaths[0],
          size: 0
        };

        this.addUploadedRecord(Object.assign({}, file, {
          fileType: "image"
        }));
      }
    });
  },

  addUploadedRecord(file) {
    const now = new Date();
    const fileType = file.fileType || "image";
    const record = {
      id: `record-${now.getTime()}`,
      title: fileType === "video" ? "运动视频记录" : "运动图片记录",
      subtitle: `${this.formatRecordTime(now)} 上传`,
      filePath: file.tempFilePath,
      fileType,
      preview: fileType === "image" ? file.tempFilePath : "",
      status: app.globalData.apiBaseUrl ? "同步中" : "待同步"
    };
    const uploadedRecords = [record].concat(this.data.uploadedRecords);

    this.commitExerciseData(this.data.planItems, uploadedRecords);
    this.saveExerciseState(this.data.planItems, uploadedRecords);

    this.uploadExerciseRecord(record)
      .then((result) => {
        this.updateRecordStatus(record.id, result.skipped ? "待同步" : "已同步");
      })
      .catch(() => {
        this.updateRecordStatus(record.id, "待同步");
        wx.showToast({
          title: "记录已本地保存",
          icon: "none"
        });
      });
  },

  uploadExerciseRecord(record) {
    const baseUrl = app.globalData.apiBaseUrl || "";

    if (!baseUrl) {
      return Promise.resolve({
        skipped: true
      });
    }

    return new Promise((resolve, reject) => {
      wx.uploadFile({
        url: `${baseUrl}${EXERCISE_RECORD_UPLOAD_PATH}`,
        filePath: record.filePath,
        name: "exercise_record",
        formData: {
          record_id: record.id,
          file_type: record.fileType
        },
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(res);
            return;
          }
          reject(new Error(`Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  syncPlanCompletion(planItems) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}${EXERCISE_PLAN_UPDATE_PATH}`,
        method: "POST",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        data: {
          plan_date: this.formatDateForApi(new Date()),
          plan: planItems.map((item) => ({
            id: item.id,
            completed: item.completed
          }))
        },
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            resolve(res.data);
            return;
          }
          reject(new Error(`Unexpected status code: ${res.statusCode}`));
        },
        fail: reject
      });
    });
  },

  updateRecordStatus(recordId, status) {
    const uploadedRecords = this.data.uploadedRecords.map((record) => {
      if (record.id !== recordId) {
        return record;
      }

      return Object.assign({}, record, {
        status
      });
    });

    this.commitExerciseData(this.data.planItems, uploadedRecords);
    this.saveExerciseState(this.data.planItems, uploadedRecords);
  },

  handleRefreshExerciseAdvice() {
    this.refreshExerciseAdvice(this.data.planItems);
  },

  scheduleExerciseAdvice(planItems) {
    if (this.exerciseAdviceTimer) {
      clearTimeout(this.exerciseAdviceTimer);
    }

    this.exerciseAdviceTimer = setTimeout(() => {
      this.refreshExerciseAdvice(planItems);
    }, 300);
  },

  refreshExerciseAdvice(planItems) {
    const items = Array.isArray(planItems) ? planItems : [];

    if (!items.length) {
      this.setData({
        advising: false,
        agentAdvice: "今天还没有运动计划。建议先添加 1-3 项低到中等强度安排，再让 Agent 根据你的基础信息评估是否合适。"
      });
      return;
    }

    const requestId = Date.now();
    this.exerciseAdviceRequestId = requestId;
    this.setData({
      advising: true
    });

    this.requestExerciseAdvice(items)
      .then((data) => {
        if (this.exerciseAdviceRequestId !== requestId) {
          return;
        }

        this.setData({
          advising: false,
          agentAdvice: data.answer || this.buildFallbackExerciseAdvice(items)
        });

        if (data.session_id) {
          this.saveAdviceSessionId(data.session_id);
        }
      })
      .catch(() => {
        if (this.exerciseAdviceRequestId !== requestId) {
          return;
        }

        this.setData({
          advising: false,
          agentAdvice: this.buildFallbackExerciseAdvice(items)
        });
      });
  },

  requestExerciseAdvice(planItems) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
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
          session_id: this.ensureAdviceSessionId(),
          message: this.buildExerciseAdvicePrompt(planItems)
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

  buildExerciseAdvicePrompt(planItems) {
    const completedCount = planItems.filter((item) => item.completed).length;
    const planLines = planItems
      .map((item, index) => {
        const status = item.completed ? "已完成" : "未完成";
        return `${index + 1}. ${item.title}，计划时间/时长：${item.duration || "未填写"}，说明：${item.detail || "无"}，状态：${status}`;
      })
      .join("\n");

    return [
      "请结合我的用户基础信息（性别、年龄、身高体重、基础疾病/健康限制等）评价今天的运动计划是否合适。",
      `今日完成情况：${completedCount}/${planItems.length} 项。`,
      "请重点判断强度、时长、风险点，并给出可执行调整建议。",
      "回答控制在 120 字以内，不要诊断疾病，不要给药物建议。",
      `今日运动计划：\n${planLines}`
    ].join("\n");
  },

  buildFallbackExerciseAdvice(planItems) {
    const completedCount = planItems.filter((item) => item.completed).length;
    const completionRate = planItems.length ? Math.round((completedCount / planItems.length) * 100) : 0;

    if (completionRate >= 80) {
      return "今日运动完成度较高。建议保留 5-10 分钟拉伸和补水，后续不要继续叠加高强度训练，避免恢复不足。";
    }

    return "今日计划还未完全完成。建议优先完成低到中等强度项目，如快走、拉伸或核心稳定训练；如有不适，降低强度并缩短时长。";
  },

  ensureAdviceSessionId() {
    try {
      const storedSessionId = wx.getStorageSync(ADVICE_SESSION_STORAGE_KEY);
      if (storedSessionId) {
        return storedSessionId;
      }
    } catch (error) {
      // 本地缓存不可用时使用新的建议会话。
    }

    const sessionId = `wx-exercise-advice-${Date.now()}`;
    this.saveAdviceSessionId(sessionId);
    return sessionId;
  },

  saveAdviceSessionId(sessionId) {
    try {
      wx.setStorageSync(ADVICE_SESSION_STORAGE_KEY, sessionId);
    } catch (error) {
      // 缓存失败不影响本次建议生成。
    }
  },

  commitExerciseData(planItems, uploadedRecords, extraData) {
    const completedCount = planItems.filter((item) => item.completed).length;
    const completionRate = planItems.length ? Math.round((completedCount / planItems.length) * 100) : 0;
    const data = Object.assign(
      {
        planItems,
        uploadedRecords,
        completedCount,
        completionRate
      },
      extraData || {}
    );

    this.setData(data);
  },

  normalizePlan(data, fallbackToDefault) {
    const source = Array.isArray(data) ? data : data && (data.plan || data.items);
    const plan = Array.isArray(source) && source.length
      ? source
      : fallbackToDefault
        ? DEFAULT_PLAN
        : [];

    return plan.map((item, index) => {
      const fallback = DEFAULT_PLAN[index] || DEFAULT_PLAN[0];

      return {
        id: String(item.id || fallback.id || `plan-${index}`),
        title: item.title || item.name || fallback.title,
        detail: item.detail || item.description || item.meta || fallback.detail,
        duration: item.duration || item.plan_time || item.time || fallback.duration,
        completed: Boolean(item.completed)
      };
    });
  },

  normalizeRecords(records) {
    if (!Array.isArray(records)) {
      return [];
    }

    return records
      .filter((record) => record && record.id && record.title)
      .map((record) =>
        Object.assign(
          {
            subtitle: "已上传",
            filePath: "",
            fileType: "image",
            preview: "",
            status: "待同步"
          },
          record
        )
      );
  },

  mergeCachedPlan(planItems, cachedPlan) {
    const cachedMap = {};

    if (Array.isArray(cachedPlan)) {
      cachedPlan.forEach((item) => {
        cachedMap[String(item.id)] = Boolean(item.completed);
      });
    }

    return planItems.map((item) => {
      if (!Object.prototype.hasOwnProperty.call(cachedMap, item.id)) {
        return item;
      }

      return Object.assign({}, item, {
        completed: cachedMap[item.id]
      });
    });
  },

  loadCachedState() {
    try {
      return wx.getStorageSync(STORAGE_KEY) || {};
    } catch (error) {
      return {};
    }
  },

  saveExerciseState(planItems, uploadedRecords) {
    try {
      wx.setStorageSync(STORAGE_KEY, {
        planItems,
        uploadedRecords
      });
    } catch (error) {
      // 本地缓存失败不影响当前页面状态。
    }
  },

  formatToday() {
    const date = new Date();
    const month = date.getMonth() + 1;
    const day = date.getDate();
    const weekMap = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
    return `${month}月${day}日 ${weekMap[date.getDay()]}`;
  },

  formatRecordTime(date) {
    const month = date.getMonth() + 1;
    const day = date.getDate();
    const hours = this.padNumber(date.getHours());
    const minutes = this.padNumber(date.getMinutes());

    return `${month}月${day}日 ${hours}:${minutes}`;
  },

  formatDateForApi(date) {
    const year = date.getFullYear();
    const month = this.padNumber(date.getMonth() + 1);
    const day = this.padNumber(date.getDate());
    return `${year}-${month}-${day}`;
  },

  padNumber(value) {
    return value < 10 ? `0${value}` : String(value);
  },

  noop() {},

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
