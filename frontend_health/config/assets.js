const OSS_BASE_URL = "https://health-agent.oss-cn-beijing.aliyuncs.com/miniapp/resources/static";

const buildOverviewImageUrl = (filename) => `${OSS_BASE_URL}/${encodeURIComponent(filename)}`;

module.exports = {
  overviewImages: {
    agent: buildOverviewImageUrl("agent.svg"),
    done: buildOverviewImageUrl("done.png"),
    eat: buildOverviewImageUrl("eat.png"),
    run: buildOverviewImageUrl("run.png"),
    todo: buildOverviewImageUrl("todo_palette_modified.svg"),
    hurdler: buildOverviewImageUrl("跨栏跑步.png"),
    avatar: buildOverviewImageUrl("长发职业女.png"),
    chicken: buildOverviewImageUrl("鸡腿.png")
  }
};
