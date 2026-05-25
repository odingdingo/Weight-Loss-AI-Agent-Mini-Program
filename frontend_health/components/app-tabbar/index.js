Component({
  properties: {
    // 当前页面对应的 tab key，用于高亮底部导航项。
    active: {
      type: String,
      value: "home"
    }
  },

  data: {
    // 底部 TabBar 入口配置：包含首页总览和核心健康功能入口。
    tabs: [
      { key: "home", label: "总览", path: "/pages/index/index", iconClass: "icon-home" },
      { key: "checkin", label: "体重", path: "/pages/checkin/index", iconClass: "icon-checkin" },
      { key: "exercise", label: "运动", path: "/pages/exercise/index", iconClass: "icon-exercise" },
      { key: "diet", label: "饮食", path: "/pages/diet/index", iconClass: "icon-diet" },
      { key: "chat", label: "Agent", path: "/pages/chat/index", iconClass: "icon-chat" },
      { key: "profile", label: "我的", path: "/pages/profile/index", iconClass: "icon-profile" }
      
    ]
  },

  methods: {
    // 使用 reLaunch 切换底部页面，避免普通 navigateTo 连续点击堆叠页面栈。
    handleTap(event) {
      const { key, path } = event.currentTarget.dataset;

      if (!path || key === this.properties.active) {
        return;
      }

      wx.reLaunch({
        url: path
      });
    }
  }
});
