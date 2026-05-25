const app = getApp();

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
const DIET_UPLOAD_POLICY_PATH = "/api/v1/diet/upload-policy";
const DIET_ANALYZE_PATH = "/api/v1/diet/logs/analyze";
const CALORIE_LIMIT_STORAGE_KEY = "health_agent_diet_daily_calorie_limit";

const MEAL_OPTIONS = [
  { key: "breakfast", label: "早餐" },
  { key: "lunch", label: "中餐" },
  { key: "dinner", label: "晚餐" },
  { key: "snack", label: "零食" },
  { key: "other", label: "其他" }
];

const FOOD_SLOTS = [
  { left: 128, top: 120, size: 138, rotate: -10 },
  { left: 282, top: 154, size: 126, rotate: 8 },
  { left: 196, top: 238, size: 146, rotate: -4 },
  { left: 88, top: 246, size: 120, rotate: 13 },
  { left: 336, top: 254, size: 116, rotate: -12 },
  { left: 222, top: 90, size: 112, rotate: 15 }
];

Page({
  data: {
    foods: [],
    selectedFoodId: "",
    mealOptions: MEAL_OPTIONS,
    selectedMealTypeKey: "breakfast",
    customMealType: "",
    mealTypeSheetVisible: false,
    dailyCalorieLimitKcal: "1600",
    consumedCaloriesKcal: 0,
    remainingCaloriesKcal: 1600,
    loadingRecords: false,
    recognizing: false,
    advising: false,
    statusText: "餐盘待添加",
    agentAdvice: "今天还没有餐食记录。下一餐优先保证优质蛋白和蔬菜，主食按饥饿程度少量搭配。"
  },

  onLoad() {
    this.loadDailyCalorieLimit();
    this.fetchTodayDietLogs();
  },

  loadDailyCalorieLimit() {
    try {
      const storedLimit = wx.getStorageSync(CALORIE_LIMIT_STORAGE_KEY);
      if (storedLimit) {
        this.setData({
          dailyCalorieLimitKcal: String(storedLimit)
        });
      }
    } catch (error) {
      // 本地缓存失败时使用默认上限。
    }
  },

  handleCalorieLimitInput(event) {
    const dailyCalorieLimitKcal = event.detail.value;
    const stats = this.calculateDietStats(this.data.foods, dailyCalorieLimitKcal);

    this.setData(Object.assign({ dailyCalorieLimitKcal }, stats));

    try {
      wx.setStorageSync(CALORIE_LIMIT_STORAGE_KEY, dailyCalorieLimitKcal);
    } catch (error) {
      // 缓存失败不影响本次 Agent 分析入参。
    }
  },

  onPullDownRefresh() {
    this.fetchTodayDietLogs().finally(() => {
      wx.stopPullDownRefresh();
    });
  },

  fetchTodayDietLogs() {
    this.setData({
      loadingRecords: true,
      statusText: "正在读取今日餐食..."
    });

    return this.requestTodayDietLogs()
      .then((logs) => {
        const foods = this.buildFoodsFromLogs(logs);
        const latestAdviceLog = logs
          .slice()
          .reverse()
          .find((log) => log && log.advice);
        const stats = this.calculateDietStats(foods, this.data.dailyCalorieLimitKcal);

        this.setData(Object.assign({
          foods,
          loadingRecords: false,
          statusText: foods.length ? `今日已记录 ${foods.length} 份餐食` : "餐盘待添加",
          agentAdvice: latestAdviceLog
            ? latestAdviceLog.advice
            : foods.length
              ? "已加载今日餐食。继续上传新照片后，Agent 会更新饮食建议。"
              : "今天还没有餐食记录。下一餐优先保证优质蛋白和蔬菜，主食按饥饿程度少量搭配。"
        }, stats));
      })
      .catch(() => {
        this.setData({
          foods: [],
          consumedCaloriesKcal: 0,
          remainingCaloriesKcal: this.parsePositiveNumber(this.data.dailyCalorieLimitKcal) || 0,
          loadingRecords: false,
          statusText: "今日记录未同步",
          agentAdvice: "暂时无法读取今日餐食记录。你仍然可以上传新的餐食照片。"
        });
      });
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

  buildFoodsFromLogs(logs) {
    return (Array.isArray(logs) ? logs : [])
      .filter((log) => log && log.image_url)
      .map((log, index) => {
        return this.buildFoodFromLog(log, index);
      });
  },

  buildFoodFromLog(log, index, imageOverride) {
    const slot = FOOD_SLOTS[index % FOOD_SLOTS.length];
    const calories = this.parsePositiveNumber(log.total_calories_kcal);
    return {
      id: `diet-log-${log.id}`,
      logId: log.id,
      image: imageOverride || log.image_url,
      imageUrl: log.image_url,
      mealType: log.meal_type || "餐食",
      caloriesKcal: calories || 0,
      calorieText: calories ? `${Math.round(calories)} kcal` : "",
      positionStyle: `left: ${slot.left}rpx; top: ${slot.top}rpx; width: ${slot.size}rpx; height: ${slot.size}rpx;`,
      style: `left: ${slot.left}rpx; top: ${slot.top}rpx; width: ${slot.size}rpx; height: ${slot.size}rpx;`,
      imageStyle: `transform: rotate(${slot.rotate}deg);`
    };
  },

  calculateDietStats(foods, limitValue) {
    const consumedCaloriesKcal = Math.round(
      (foods || []).reduce((sum, food) => sum + (this.parsePositiveNumber(food.caloriesKcal) || 0), 0)
    );
    const dailyLimit = this.parsePositiveNumber(limitValue);
    const remainingCaloriesKcal = dailyLimit ? Math.round(dailyLimit - consumedCaloriesKcal) : 0;
    return {
      consumedCaloriesKcal,
      remainingCaloriesKcal
    };
  },

  handleMealTypeSelect(event) {
    const selectedMealTypeKey = event.currentTarget.dataset.key || "breakfast";

    this.setData({
      selectedMealTypeKey
    });
  },

  handleCustomMealInput(event) {
    this.setData({
      customMealType: event.detail.value
    });
  },

  handleFoodTap(event) {
    const foodId = event.currentTarget.dataset.id || "";
    this.setData({
      selectedFoodId: this.data.selectedFoodId === foodId ? "" : foodId
    });
  },

  handleUploadFood() {
    if (this.data.recognizing) {
      return;
    }

    this.setData({
      mealTypeSheetVisible: true
    });
  },

  handleCancelMealTypeSheet() {
    this.setData({
      mealTypeSheetVisible: false
    });
  },

  handleConfirmMealTypeSheet() {
    const mealType = this.resolveSelectedMealType();
    if (!mealType) {
      wx.showToast({
        title: "请输入餐次",
        icon: "none"
      });
      return;
    }

    this.setData({
      mealTypeSheetVisible: false
    });
    this.chooseFoodImage(mealType);
  },

  noop() {},

  chooseFoodImage(mealType) {
    if (wx.chooseMedia) {
      wx.chooseMedia({
        count: 1,
        mediaType: ["image"],
        sourceType: ["album", "camera"],
        camera: "back",
        success: (res) => {
          const file = res.tempFiles && res.tempFiles[0];
          if (file && file.tempFilePath) {
            this.recognizeFood(file.tempFilePath, file, mealType);
          }
        }
      });
      return;
    }

    wx.chooseImage({
      count: 1,
      sourceType: ["album", "camera"],
      success: (res) => {
        const filePath = res.tempFilePaths && res.tempFilePaths[0];

        if (filePath) {
          this.recognizeFood(filePath, {
            tempFilePath: filePath,
            fileType: "image"
          }, mealType);
        }
      }
    });
  },

  resolveSelectedMealType() {
    if (this.data.selectedMealTypeKey === "other") {
      return this.data.customMealType.trim();
    }

    const option = MEAL_OPTIONS.find((item) => item.key === this.data.selectedMealTypeKey);
    return option ? option.label : "";
  },

  recognizeFood(filePath, file, mealType) {
    const slot = FOOD_SLOTS[this.data.foods.length % FOOD_SLOTS.length];

    this.setData({
      recognizing: true,
      statusText: `正在上传${mealType}照片...`,
      agentAdvice: "照片上传中，稍后生成建议。"
    });

    this.uploadDietPhoto(filePath, file)
      .then((policy) =>
        this.analyzeDietLog(policy.image_url, mealType)
          .catch((error) => {
            throw this.withFailureStage(error, "analyze");
          })
          .then((log) => ({
            log,
            policy
          }))
      )
      .then(({ log, policy }) => {
        const food = log && log.id
          ? this.buildFoodFromLog(log, this.data.foods.length, filePath)
          : {
            id: `food-${Date.now()}`,
            image: filePath,
            imageUrl: policy.image_url,
            mealType,
            caloriesKcal: 0,
            calorieText: "",
            positionStyle: `left: ${slot.left}rpx; top: ${slot.top}rpx; width: ${slot.size}rpx; height: ${slot.size}rpx;`,
            style: `left: ${slot.left}rpx; top: ${slot.top}rpx; width: ${slot.size}rpx; height: ${slot.size}rpx;`,
            imageStyle: `transform: rotate(${slot.rotate}deg);`
          };
        const foods = this.data.foods.concat(food);
        const stats = this.calculateDietStats(foods, this.data.dailyCalorieLimitKcal);

        this.setData(Object.assign({
          foods,
          recognizing: false,
          advising: false,
          statusText: `已记录 ${foods.length} 份餐食`,
          agentAdvice: log.advice || "照片已上传，暂时没有生成新的建议。"
        }, stats));
      })
      .catch((error) => {
        console.error("Diet record failed", error);
        const statusText = this.resolveRecordFailureText(error);

        this.setData({
          recognizing: false,
          advising: false,
          statusText,
          agentAdvice: `${statusText}。已选择的照片不会保存到餐盘。`
        });
      });
  },

  uploadDietPhoto(filePath, file) {
    return this.requestUploadPolicy(filePath, file)
      .catch((error) => {
        throw this.withFailureStage(error, "upload-policy");
      })
      .then((policy) =>
        this.uploadFileToOss(filePath, policy)
          .catch((error) => {
            throw this.withFailureStage(error, "oss-upload");
          })
          .then(() => policy)
      );
  },

  requestUploadPolicy(filePath, file) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}${DIET_UPLOAD_POLICY_PATH}`,
        method: "POST",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        data: {
          filename: this.extractFilename(filePath),
          content_type: this.resolveContentType(filePath, file),
          meal_date: this.formatDateForApi(new Date())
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

  analyzeDietLog(imageUrl, mealType) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}${DIET_ANALYZE_PATH}`,
        method: "POST",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        data: {
          meal_date: this.formatDateForApi(new Date()),
          meal_type: mealType,
          image_url: imageUrl,
          daily_calorie_limit_kcal: this.parsePositiveNumber(this.data.dailyCalorieLimitKcal)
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

  withFailureStage(error, stage) {
    const wrappedError = error instanceof Error ? error : new Error(String(error || "Unknown error"));
    wrappedError.stage = stage;
    return wrappedError;
  },

  resolveRecordFailureText(error) {
    const stage = error && error.stage;

    if (stage === "upload-policy") {
      return "获取上传凭证失败";
    }

    if (stage === "oss-upload") {
      return "图片上传失败，请检查上传域名或网络";
    }

    if (stage === "analyze") {
      return "图片分析失败，请稍后重试";
    }

    return "记录失败，请稍后重试";
  },

  extractFilename(filePath) {
    const cleanedPath = String(filePath || "").split("?")[0];
    const parts = cleanedPath.split(/[\\/]/);
    return parts[parts.length - 1] || `diet-${Date.now()}.jpg`;
  },

  resolveContentType(filePath, file) {
    if (file && file.type) {
      return file.type;
    }

    const filename = this.extractFilename(filePath).toLowerCase();
    if (filename.endsWith(".png")) {
      return "image/png";
    }
    if (filename.endsWith(".webp")) {
      return "image/webp";
    }
    return "image/jpeg";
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

  parsePositiveNumber(value) {
    const numberValue = Number(value);
    if (Number.isNaN(numberValue) || numberValue <= 0) {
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
