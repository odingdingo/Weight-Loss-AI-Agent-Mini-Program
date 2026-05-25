# 减肥小程序数据库结构

本文档描述当前项目面向“减肥小程序 + 健康 Agent”的简化数据库结构。旧的通用健康管理表已收敛为用户画像、体重记录、运动计划/记录、饮食记录和 Agent 记忆几类核心表。

## 建表方式

普通建表：

```bash
uv run python scripts/create_tables.py
```

删除旧表并按新结构重建：

```bash
uv run python scripts/create_tables.py --drop-first
uv run python scripts/seed_demo.py
```

`--drop-first` 会删除项目内旧表和当前表，包括旧的 `health_logs`、`health_conditions`、`workout_logs`、`routine_logs`、`plans`、`feedback_records` 等。执行前请确认不需要保留旧数据。

## 表关系概览

```text
users
  ├─ weight_records
  ├─ exercise_plans
  │    └─ exercise_records
  ├─ exercise_records
  ├─ diet_logs
  ├─ memory_messages
  └─ long_term_memories
```

## users

用户基础信息表。基础疾病直接保存在 `medical_conditions` JSON 字段中，避免为当前小程序过早拆出复杂疾病表。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | int | 主键 |
| external_id | varchar(64) | 外部用户标识，例如微信 openid 或业务用户 id |
| name | varchar(64) | 昵称 |
| gender | varchar(32) | 性别 |
| birth_date | date | 出生日期，可选 |
| age | int | 年龄 |
| height_cm | float | 身高，单位 cm |
| weight_kg | float | 当前体重，单位 kg |
| target_weight_kg | float | 目标体重，单位 kg |
| medical_conditions | json | 基础疾病或健康限制列表 |
| lifestyle | varchar(128) | 生活方式描述 |
| goals | text | 减肥目标或健康目标 |
| preferences | text | 运动、饮食偏好 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

`medical_conditions` 示例：

```json
[
  {
    "name": "高血压",
    "severity": "mild",
    "notes": "需低盐和中低强度运动",
    "is_active": true
  }
]
```

## weight_records

每日体重记录表。体重趋势图和阶段变化都从该表读取。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | int | 主键 |
| user_id | int | 关联 `users.id` |
| record_date | date | 记录日期 |
| weight_kg | float | 体重，单位 kg |
| body_fat_percent | float | 体脂率，可选 |
| notes | text | 备注 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

约束：

- `user_id + record_date` 唯一，默认一个用户一天一条体重记录。

## exercise_plans

运动计划表。Agent 根据用户基础疾病、BMI、目标和偏好生成计划后保存到这里。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | int | 主键 |
| user_id | int | 关联 `users.id` |
| plan_date | date | 计划日期 |
| title | varchar(128) | 计划标题 |
| items | json | 运动项目列表 |
| disease_constraints | json | 生成计划时应用的疾病约束 |
| agent_advice | text | Agent 对计划的解释和提醒 |
| status | varchar(32) | 状态，例如 active、completed、archived |
| source | varchar(32) | 来源，例如 agent、manual |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

`items` 示例：

```json
[
  {
    "id": "walk",
    "name": "快走",
    "duration_minutes": 25,
    "intensity": "moderate"
  }
]
```

## exercise_records

运动完成记录表。用户勾选计划、上传运动记录图片或视频时写入。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | int | 主键 |
| user_id | int | 关联 `users.id` |
| plan_id | int | 关联 `exercise_plans.id`，可为空 |
| record_date | date | 完成日期 |
| exercise_name | varchar(128) | 运动名称 |
| completed | bool | 是否完成 |
| duration_minutes | int | 运动时长 |
| intensity | varchar(32) | 强度 |
| calories_burned | float | 估算消耗热量 |
| media_url | varchar(512) | 运动图片或视频地址 |
| notes | text | 备注 |
| created_at | datetime | 创建时间 |

## diet_logs

饮食记录表。用户上传食物图片后，保存图片地址、识别结果、估算克重、热量和建议。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | int | 主键 |
| user_id | int | 关联 `users.id` |
| meal_date | date | 用餐日期 |
| meal_type | varchar(32) | 餐次，例如 breakfast、lunch、dinner、snack |
| image_url | varchar(512) | 食物图片地址 |
| recognized_items | json | 食物识别明细 |
| total_calories_kcal | float | 总热量估算，单位 kcal |
| total_weight_g | float | 总克重估算，单位 g |
| advice | text | 饮食建议 |
| status | varchar(32) | 状态，例如 pending_review、estimated、confirmed |
| notes | text | 用户备注 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

`recognized_items` 示例：

```json
[
  {
    "name": "米饭",
    "category": "主食",
    "estimated_grams": 150,
    "grams_range": [120, 180],
    "kcal_per_100g": 116,
    "estimated_kcal": 174,
    "confidence": 0.78
  }
]
```

## memory_messages

Agent 短期对话记忆表。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | int | 主键 |
| user_id | int | 关联 `users.id` |
| session_id | varchar(128) | 会话 id |
| role | varchar(16) | user 或 assistant |
| content | text | 消息内容 |
| created_at | datetime | 创建时间 |

## long_term_memories

Agent 长期记忆摘要表。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | int | 主键 |
| user_id | int | 关联 `users.id`，唯一 |
| summary | text | 长期摘要 |
| preferences | json | 用户偏好 |
| message_count | int | 已纳入记忆的消息数量 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

## 暂不单独建表的内容

- 基础疾病：当前放在 `users.medical_conditions`，因为小程序现阶段只需要作为 Agent 推荐的约束输入。
- 食物营养库：后续如果接入 USDA、中国食物成分表或自建营养库，可新增 `food_nutrition_items`。
- 运动知识库：优先放入 RAG/Chroma 或规则文件，只有需要业务化管理时再建表。
- 图片文件：不存数据库二进制，只保存 OSS/CDN URL。
