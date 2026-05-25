# Weight Loss Health Agent

面向减肥和体重管理场景的微信小程序与后端服务。项目围绕“基础信息记录、每日体重追踪、运动计划执行、饮食识别与建议、Agent 个性化反馈”构建闭环，帮助用户持续记录身体状态，并根据健康约束调整运动和饮食建议。

本项目是非诊断型健康管理工具。年龄、身高、体重、基础疾病等信息只作为生活方式建议的约束输入，不用于疾病诊断，不提供处方、用药或治疗方案，也不能替代医生。

## 产品定位

减肥小程序的核心目标是帮助用户把体重管理过程数据化、可追踪、可反馈：

- 记录个人基础信息：年龄、身高、体重、基础疾病、健康目标和偏好。
- 每天记录体重，查看体重曲线和阶段变化。
- 查看运动计划，记录每日运动完成情况。
- Agent 根据用户基础疾病和健康限制，给出更合适的运动计划推荐。
- 上传食物图片后，系统分析食物类别、估算克重和热量，并给出饮食建议。
- 周期性汇总体重、运动、饮食记录，形成可调整的减肥建议。

## 核心功能

### 1. 用户基础信息

用户可以维护自己的健康画像，包括：

- 年龄
- 身高
- 当前体重
- 基础疾病或健康限制
- 减肥目标
- 运动和饮食偏好

这些信息会作为 Agent 生成建议时的上下文。例如用户存在高血压、糖尿病、膝关节不适或胃病时，运动强度、运动类型、饮食建议都会受到约束。

### 2. 体重记录

体重页面用于记录每日体重，并展示体重趋势：

- 顶部展示体重曲线图。
- 展示当前体重、区间变化和记录范围。
- 支持添加体重记录。
- 当前前端先使用页面内模拟数据，后续可替换为数据库读取。

### 3. 运动计划

运动页面用于展示和执行每日运动计划：

- 展示今日运动计划。
- 支持勾选运动完成状态。
- 支持上传运动记录图片或视频。
- Agent 可结合基础疾病和健康限制推荐更安全的运动方案。

示例：膝关节不适用户优先推荐低冲击运动；高血压用户避免突然高强度训练；糖尿病用户提示关注运动前后低血糖风险。

### 4. 饮食识别与建议

饮食页面面向食物图片上传和营养估算：

- 用户上传食物图片。
- 系统识别大致食物类别。
- 系统估算食物克重和热量。
- Agent 根据识别结果、减肥目标和健康限制给出饮食建议。

当前前端已有食物图片上传入口和模拟展示逻辑；图片识别、克重估算、热量估算和饮食建议生成是后续重点接入能力。

### 5. 健康 Agent

Agent 负责结合用户画像、健康日志、知识库和约束规则生成建议：

- 读取用户基础信息和基础疾病。
- 读取近期体重、运动、饮食记录。
- 检索健康知识库。
- 应用健康约束规则。
- 输出运动、饮食和体重管理建议。

Agent 的回答必须保持非诊断边界：只提供生活方式建议，不做疾病判断，不提供医疗处方。

## 技术栈

后端：

- Python 3.11+
- FastAPI
- MySQL + SQLAlchemy
- Chroma
- LangGraph
- Pydantic / pydantic-settings
- python-dotenv
- uv

前端：

- 微信小程序原生框架
- WXML / WXSS / JavaScript
- 自定义底部 TabBar

## 目录结构

```text
app/
  api/                 # API 聚合路由
  agent/               # LangGraph Agent 编排
  constraints/         # 健康约束规则
  core/                # 配置、日志、异常、依赖
  db/                  # 数据库连接、Base、初始化
  domains/             # profile/health_logs(weight_records)/diet/workout/chat 等业务域
  llm/                 # LLM 与 Embedding 抽象及 provider
  mcp/                 # MCP 客户端适配层
  memory/              # 短期/长期记忆抽象与实现
  prompts/             # 提示词模板
  rag/                 # Chroma RAG 封装
  safety/              # 安全边界与免责声明
  tools/               # 工具接口、注册、内置工具
frontend_health/
  pages/
    index/             # 首页总览
    checkin/           # 体重记录与趋势
    exercise/          # 运动计划与完成记录
    diet/              # 饮食图片上传
    chat/              # Agent 对话
    profile/           # 用户基础信息
  components/
    app-tabbar/        # 自定义底部导航
scripts/
  create_tables.py     # 初始化 MySQL 表
  seed_demo.py         # 写入少量 demo 数据
tests/
docs/
```

## 快速启动

1. 安装 uv 后创建后端环境：

```bash
uv sync --extra dev
```

如果项目路径包含中文且 Windows 当前编码为 GBK，editable 安装可能触发 `.pth` 编码问题，可改用：

```bash
uv sync --extra dev --no-editable
```

2. 准备环境变量：

```bash
cp .env.example .env
```

默认 LLM provider 已配置为智谱 BigModel：

```env
LLM_PROVIDER=zhipu
LLM_MODEL=glm-5v-turbo
LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4
ZHIPU_API_KEY=你的智谱 API Key
ZHIPU_THINKING_TYPE=enabled
ZHIPU_MAX_TOKENS=4096
```

当前默认模型为智谱 GLM-5V-Turbo，支持通过 URL 传入图片。`POST /api/v1/chat` 可携带 `image_urls`：

```json
{
  "user_id": 1,
  "session_id": "wx-chat-demo",
  "message": "请识别这张食物图片，并给出饮食建议",
  "image_urls": ["https://example.com/meal.jpg"]
}
```

后端会按智谱文档将图片 URL 转成 `messages[].content` 里的 `image_url` 多模态片段。

如果需要切回本地占位响应，可设置 `LLM_PROVIDER=stub`。

3. 创建 MySQL 数据库和用户，或调整 `.env` 中的连接信息：

```sql
CREATE DATABASE health_agent CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

4. 初始化表和 demo 数据：

```bash
uv run python scripts/create_tables.py
uv run python scripts/seed_demo.py
```

如果需要删除旧表并按当前减肥小程序的简化结构重建：

```bash
uv run python scripts/create_tables.py --drop-first
uv run python scripts/seed_demo.py
```

如果已经有旧版 `diet_logs` 表，但不想删表，可执行非破坏性迁移补齐饮食图片字段：

```bash
uv run python scripts/migrate_diet_logs_table.py
```

数据库结构说明见 `docs/database_schema.md`。

5. 启动后端 API：

```bash
uv run uvicorn app.main:app --reload
```

打开 `http://127.0.0.1:8000/docs` 查看接口。

6. 启动小程序前端：

使用微信开发者工具导入 `frontend_health/` 目录，运行小程序页面。

### Tavily MCP 网页检索

Agent 可以通过 Tavily MCP 查询基础疾病与运动禁忌相关网页资料。项目使用现有 stdio MCP 客户端，启动命令为官方推荐的 `npx -y tavily-mcp@latest`，本机需要 Node.js 20+。

在 `.env` 中配置：

```env
TAVILY_API_KEY=tvly-你的 Tavily API Key
TAVILY_MCP_ENABLED=true
TAVILY_MCP_PACKAGE=tavily-mcp@latest
TAVILY_SEARCH_DEPTH=basic
TAVILY_SEARCH_MAX_RESULTS=5
```

配置后，当用户问题涉及运动、锻炼、训练、禁忌或基础疾病时，Agent 会把 Tavily 检索结果作为辅助参考注入回答提示词。没有配置 `TAVILY_API_KEY` 时会自动跳过网页检索。

## 小程序静态资源

小程序首页和个人页使用的 `frontend_health/resources/images/overview` 图片已迁移为阿里云 OSS 远程资源，默认访问前缀：

```text
https://health-agent.oss-cn-beijing.aliyuncs.com/miniapp/resources/static
```

远程图片地址集中配置在 `frontend_health/config/assets.js`。微信开发者工具打包时会通过 `frontend_health/project.config.json` 忽略本地 `resources/images/overview` 目录，避免静态图片进入小程序包。

上传本地图片到 OSS 前，先复制 `.env.example` 为 `.env`，再把真实密钥写入 `.env`。不要把真实密钥写进 `.env.example`：

```env
ALIYUN_ACCESS_KEY_ID=你的 AccessKey ID
ALIYUN_ACCESS_KEY_SECRET=你的 AccessKey Secret
ALIYUN_OSS_BUCKET=health-agent
ALIYUN_OSS_ENDPOINT=oss-cn-beijing.aliyuncs.com
ALIYUN_OSS_PREFIX=miniapp/resources/static
ALIYUN_OSS_DIET_PREFIX=miniapp
ALIYUN_OSS_LOCAL_DIR=frontend_health/resources/images/overview
```

执行上传：

```bash
python scripts/upload_overview_images_to_oss.py
```

上传后需要在微信公众平台后台配置 `https://health-agent.oss-cn-beijing.aliyuncs.com` 为小程序合法下载域名，否则真机环境可能无法加载远程图片。

饮食页图片上传会先请求 `POST /api/v1/diet/upload-policy` 获取 OSS 直传表单，再通过小程序 `wx.uploadFile` 上传到 `miniapp/userdata/{user_id}/diet/YYYY-MM-DD/`。真机环境还需要把 `https://health-agent.oss-cn-beijing.aliyuncs.com` 配置为小程序合法上传域名。

## 示例接口

- `POST /api/v1/profiles/users`
- `GET /api/v1/profiles/users/{user_id}`
- `POST /api/v1/health-conditions`
- `GET /api/v1/health-conditions/users/{user_id}`
- `POST /api/v1/health-logs`
- `POST /api/v1/chat`
- `POST /api/v1/diet/upload-policy`
- `POST /api/v1/diet/logs`
- `POST /api/v1/diet/logs/analyze`
- `GET /api/v1/diet/users/{user_id}/logs?meal_date=YYYY-MM-DD`
- `GET /api/v1/health-logs/users/{user_id}/weights?period=week|month|year`
- `POST /api/v1/rag/documents`
- `GET /api/v1/reports/users/{user_id}/weekly`

## 架构说明

- MySQL 保存用户画像、基础疾病、体重记录、运动记录、饮食记录、计划和反馈。
- Chroma 负责健康知识文档的向量检索，用于辅助 Agent 生成建议。
- `app/llm` 暴露统一 LLM/Embedding 接口，当前默认使用智谱 BigModel；本地开发仍可通过 `LLM_PROVIDER=stub` 切回占位响应。
- `app/agent` 使用 LangGraph 编排上下文读取、记忆读取、RAG 检索、约束应用、工具决策和响应生成。
- `app/constraints` 内置高血压、胃炎/胃病、膝关节不适、糖尿病规则样例，用于过滤和修正运动与饮食建议。
- `app/tools` 提供统一工具协议和注册中心，后续可接入食物识别、热量估算、运动计划生成等工具。
- `app/mcp` 是独立适配层，后续接入可穿戴设备、日历、提醒和外部健康数据源时不要把逻辑散落到业务层。

## 后续开发重点

- 将体重记录页面接入数据库，支持历史记录读取、添加、修改和删除。
- 建立减肥目标模型，例如目标体重、目标周期、每周合理减重范围。
- 完善运动计划生成逻辑，让 Agent 根据基础疾病、BMI、运动偏好和完成情况动态调整计划。
- 接入食物图片识别能力，输出食物类别、估算克重、热量和营养结构。
- 建立饮食日志模型，保存每餐图片、识别结果、热量估算和 Agent 建议。
- 为 Agent 增加工具调用路由、反馈学习、计划版本管理和人工安全审核策略。
- 用 Alembic 替代 `create_all` 管理数据库迁移。
- 补齐领域服务单元测试、API 集成测试和小程序关键流程测试。
