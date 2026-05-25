const app = getApp();

const CHART_WIDTH = 570;
const CHART_HEIGHT = 330;
const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

const PERIOD_OPTIONS = [
  { label: "周", value: "week", subtitle: "近 7 天", rangeDays: 6 },
  { label: "月", value: "month", subtitle: "近 30 天", rangeDays: 29 },
  { label: "年", value: "year", subtitle: "近 12 个月", rangeDays: 364 }
];

const DEFAULT_WEIGHT_RECORDS = [
  { id: "weight-1", date: "2026-05-10", weight: 68.8 },
  { id: "weight-2", date: "2026-05-11", weight: 68.6 },
  { id: "weight-3", date: "2026-05-12", weight: 68.4 },
  { id: "weight-4", date: "2026-05-13", weight: 68.5 },
  { id: "weight-5", date: "2026-05-14", weight: 68.2 },
  { id: "weight-6", date: "2026-05-15", weight: 68.0 },
  { id: "weight-7", date: "2026-05-16", weight: 67.9 }
];

Page({
  data: {
    periodOptions: PERIOD_OPTIONS,
    activePeriod: "week",
    chartSubtitle: PERIOD_OPTIONS[0].subtitle,
    weightRecords: DEFAULT_WEIGHT_RECORDS,
    chartPoints: [],
    chartSegments: [],
    dateLabels: [],
    yAxisLabels: [],
    latestWeight: "--",
    latestDate: "--",
    weightChangeText: "--",
    weightRangeText: "--",
    weightLoading: false,
    savingWeight: false,
    addModalVisible: false,
    newWeight: "",
    newDate: ""
  },

  onLoad() {
    this.refreshWeightView();
    this.fetchWeightRecords();
  },

  handlePeriodChange(event) {
    const period = event.currentTarget.dataset.period;

    if (!period || period === this.data.activePeriod) {
      return;
    }

    this.setData(
      {
        activePeriod: period,
        chartSubtitle: this.getPeriodSubtitle(period)
      },
      () => {
        this.refreshWeightView();
        this.fetchWeightRecords();
      }
    );
  },

  fetchWeightRecords() {
    const period = this.data.activePeriod;
    this.setData({
      weightLoading: true,
      chartSubtitle: "同步中"
    });

    this.requestWeightRecords(period)
      .then((data) => {
        if (this.data.activePeriod !== period) {
          return;
        }

        const records = data
          .map((item) => this.normalizeWeightRecord(item))
          .filter((item) => item.date && Number.isFinite(item.weight));

        this.setData(
          {
            weightRecords: records,
            weightLoading: false,
            chartSubtitle: this.getPeriodSubtitle(period)
          },
          () => this.refreshWeightView()
        );
      })
      .catch(() => {
        if (this.data.activePeriod !== period) {
          return;
        }

        this.setData(
          {
            weightLoading: false,
            chartSubtitle: this.getPeriodSubtitle(period)
          },
          () => this.refreshWeightView()
        );
      });
  },

  requestWeightRecords(period) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    const query = [
      `period=${encodeURIComponent(period)}`,
      "limit=500"
    ].join("&");

    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}/api/v1/health-logs/me/weights?${query}`,
        method: "GET",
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

  refreshWeightView() {
    const records = this.data.weightRecords
      .map((item) => ({
        id: item.id,
        date: item.date,
        weight: Number(item.weight)
      }))
      .filter((item) => item.date && Number.isFinite(item.weight))
      .sort((left, right) => left.date.localeCompare(right.date));

    if (!records.length) {
      this.setData({
        chartPoints: [],
        chartSegments: [],
        dateLabels: [],
        yAxisLabels: [],
        latestWeight: "--",
        latestDate: this.formatSummaryDateLabel(this.getToday()),
        weightChangeText: "--",
        weightRangeText: "--"
      });
      return;
    }

    const weights = records.map((item) => item.weight);
    const minWeight = Math.min.apply(null, weights);
    const maxWeight = Math.max.apply(null, weights);
    const padding = Math.max((maxWeight - minWeight) * 0.18, 0.3);
    const chartMin = minWeight - padding;
    const chartMax = maxWeight + padding;
    const chartRange = chartMax - chartMin || 1;
    const valueLabelStep = this.getLabelStep(records.length, this.data.activePeriod === "week" ? 7 : 6);

    const chartPoints = records.map((item, index) => {
      const x = records.length === 1 ? 50 : (index / (records.length - 1)) * 100;
      const y = 100 - ((item.weight - chartMin) / chartRange) * 100;
      const isEdge = index === 0 || index === records.length - 1;

      return {
        id: item.id,
        x: Number(x.toFixed(2)),
        y: Number(y.toFixed(2)),
        weight: item.weight.toFixed(1),
        label: this.formatDateLabel(item.date),
        style: `left: ${x.toFixed(2)}%; top: ${y.toFixed(2)}%;`,
        showValue: records.length <= 10 || isEdge || index % valueLabelStep === 0
      };
    });

    const chartSegments = chartPoints.slice(1).map((point, index) => {
      const previous = chartPoints[index];
      const dx = point.x - previous.x;
      const dy = point.y - previous.y;
      const pixelDx = (dx / 100) * CHART_WIDTH;
      const pixelDy = (dy / 100) * CHART_HEIGHT;
      const length = (Math.sqrt(pixelDx * pixelDx + pixelDy * pixelDy) / CHART_WIDTH) * 100;
      const angle = Math.atan2(pixelDy, pixelDx) * (180 / Math.PI);
      const weightDelta = Number(point.weight) - Number(previous.weight);
      const trendClass =
        weightDelta > 0 ? "trend-segment-up" : weightDelta < 0 ? "trend-segment-down" : "trend-segment-flat";

      return {
        id: `${previous.id}-${point.id}`,
        x: previous.x,
        y: previous.y,
        length: Number(length.toFixed(2)),
        angle: Number(angle.toFixed(2)),
        trendClass,
        style: [
          `left: ${previous.x}%;`,
          `top: ${previous.y}%;`,
          `width: ${length.toFixed(2)}%;`,
          `transform: rotate(${angle.toFixed(2)}deg);`
        ].join(" ")
      };
    });

    const latest = records[records.length - 1];
    const first = records[0];
    const change = latest.weight - first.weight;
    const changePrefix = change > 0 ? "+" : "";

    this.setData({
      chartPoints,
      chartSegments,
      dateLabels: this.buildDateLabels(records),
      yAxisLabels: this.buildYAxisLabels(chartMin, chartMax),
      latestWeight: latest.weight.toFixed(1),
      latestDate: this.formatSummaryDateLabel(this.getToday()),
      weightChangeText: `${changePrefix}${change.toFixed(1)} kg`,
      weightRangeText: `${minWeight.toFixed(1)}-${maxWeight.toFixed(1)} kg`
    });
  },

  buildYAxisLabels(min, max) {
    const steps = 3;

    return Array.from({ length: steps + 1 }).map((_, index) => {
      const top = (index / steps) * 100;
      const value = max - ((max - min) * index) / steps;

      return {
        id: `axis-${index}`,
        top: Number(top.toFixed(2)),
        value: value.toFixed(1),
        style: `top: ${top.toFixed(2)}%;`
      };
    });
  },

  buildDateLabels(records) {
    const step = this.getLabelStep(records.length, 5);

    return records
      .map((item, index) => ({
        id: `date-${item.id}`,
        x: records.length === 1 ? 50 : Number(((index / (records.length - 1)) * 100).toFixed(2)),
        label: this.formatDateLabel(item.date),
        index,
        style: `left: ${records.length === 1 ? "50.00" : ((index / (records.length - 1)) * 100).toFixed(2)}%;`
      }))
      .filter((item) => item.index === 0 || item.index === records.length - 1 || item.index % step === 0);
  },

  getLabelStep(length, maxLabels) {
    return Math.max(1, Math.ceil(length / maxLabels));
  },

  handleOpenAddModal() {
    this.setData({
      addModalVisible: true,
      newWeight: "",
      newDate: this.getToday()
    });
  },

  handleCloseAddModal() {
    if (this.data.savingWeight) {
      return;
    }

    this.setData({
      addModalVisible: false,
      newWeight: ""
    });
  },

  handleWeightInput(event) {
    this.setData({
      newWeight: event.detail.value
    });
  },

  handleDateChange(event) {
    this.setData({
      newDate: event.detail.value
    });
  },

  handleSaveWeight() {
    const weight = Number(this.data.newWeight);

    if (!Number.isFinite(weight) || weight <= 0) {
      wx.showToast({
        title: "请输入有效体重",
        icon: "none"
      });
      return;
    }

    const date = this.data.newDate || this.getToday();
    const localRecord = {
      id: `weight-${Date.now()}`,
      date,
      weight: Number(weight.toFixed(1))
    };

    this.setData({
      savingWeight: true
    });

    this.createWeightRecord(date, weight)
      .then((data) => {
        const savedRecord = this.normalizeWeightRecord(data);
        this.upsertWeightRecord(savedRecord.date ? savedRecord : localRecord, "已保存");
      })
      .catch(() => {
        this.upsertWeightRecord(localRecord, "已本地保存");
      });
  },

  createWeightRecord(date, weight) {
    const baseUrl = app.globalData.apiBaseUrl || DEFAULT_API_BASE_URL;
    return new Promise((resolve, reject) => {
      if (!app.globalData.userId) {
        reject(new Error("User is not logged in"));
        return;
      }

      wx.request({
        url: `${baseUrl}/api/v1/health-logs`,
        method: "POST",
        header: Object.assign({
          "content-type": "application/json"
        }, app.getAuthHeader ? app.getAuthHeader() : {}),
        data: {
          log_date: date,
          weight_kg: Number(weight.toFixed(1))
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

  upsertWeightRecord(record, toastTitle) {
    const records = this.data.weightRecords
      .filter((item) => item.date !== record.date)
      .concat(record);

    this.setData(
      {
        weightRecords: records,
        savingWeight: false,
        addModalVisible: false,
        newWeight: ""
      },
      () => {
        this.refreshWeightView();
        wx.showToast({
          title: toastTitle,
          icon: "none",
          duration: 1100
        });
      }
    );
  },

  normalizeWeightRecord(record) {
    const date = record.record_date || record.log_date || record.date || "";
    const rawWeight = record.weight_kg === undefined ? record.weight : record.weight_kg;
    const weight = Number(rawWeight);

    return {
      id: record.id ? `weight-${record.id}` : `${date}-${rawWeight}`,
      date,
      weight
    };
  },

  getPeriodOption(period) {
    return PERIOD_OPTIONS.find((item) => item.value === period) || PERIOD_OPTIONS[0];
  },

  getPeriodSubtitle(period) {
    return this.getPeriodOption(period).subtitle;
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
  },

  noop() {},

  formatDateLabel(dateText) {
    const parts = String(dateText).split("-");

    if (parts.length < 3) {
      return dateText;
    }

    if (this.data.activePeriod === "year") {
      return `${Number(parts[0])}/${Number(parts[1])}`;
    }

    return `${Number(parts[1])}/${Number(parts[2])}`;
  },

  formatSummaryDateLabel(dateText) {
    const parts = String(dateText).split("-");

    if (parts.length < 3) {
      return dateText;
    }

    return `${Number(parts[1])}/${Number(parts[2])}`;
  },

  getToday() {
    const date = new Date();
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");

    return `${year}-${month}-${day}`;
  }
});
