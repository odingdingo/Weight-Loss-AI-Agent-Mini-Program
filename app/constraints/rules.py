from pydantic import BaseModel


class HealthConstraintRule(BaseModel):
    condition_key: str
    aliases: list[str]
    exercise_constraints: list[str]
    diet_constraints: list[str]
    routine_constraints: list[str]
    risk_notes: list[str]
    recommended_alternatives: list[str]


RULES: list[HealthConstraintRule] = [
    HealthConstraintRule(
        condition_key="hypertension",
        aliases=["高血压", "hypertension", "blood pressure"],
        exercise_constraints=["避免突然高强度冲刺和憋气用力", "优先选择中低强度有氧"],
        diet_constraints=["控制钠盐摄入", "减少高盐加工食品"],
        routine_constraints=["规律睡眠", "避免长期熬夜和过量咖啡因"],
        risk_notes=["如血压持续异常或伴随胸痛、头晕，应及时就医"],
        recommended_alternatives=["快走", "轻度骑行", "低盐高钾蔬果搭配"],
    ),
    HealthConstraintRule(
        condition_key="gastritis",
        aliases=["胃病", "胃炎", "gastritis"],
        exercise_constraints=["饭后避免立即剧烈运动"],
        diet_constraints=["避免辛辣、油炸、过酸和过量酒精", "少量多餐"],
        routine_constraints=["规律进餐", "避免长期空腹"],
        risk_notes=["持续腹痛、黑便或呕血需要医疗评估"],
        recommended_alternatives=["温和蒸煮食物", "饭后散步", "规律早餐"],
    ),
    HealthConstraintRule(
        condition_key="knee_discomfort",
        aliases=["膝关节不适", "膝盖痛", "knee pain"],
        exercise_constraints=["避免高冲击跳跃和长时间下坡跑", "注意动作稳定性"],
        diet_constraints=["保证蛋白质和钙摄入，控制体重负担"],
        routine_constraints=["训练后留出恢复时间"],
        risk_notes=["肿胀、卡顿或明显疼痛应暂停训练并咨询专业人士"],
        recommended_alternatives=["游泳", "椭圆机", "臀腿稳定性训练"],
    ),
    HealthConstraintRule(
        condition_key="diabetes",
        aliases=["糖尿病", "diabetes", "血糖"],
        exercise_constraints=["避免空腹高强度运动", "运动前后关注低血糖风险"],
        diet_constraints=["控制精制糖和高升糖指数食物", "稳定碳水分配"],
        routine_constraints=["规律进餐和睡眠", "记录血糖反馈"],
        risk_notes=["低血糖症状、血糖持续异常时应及时就医"],
        recommended_alternatives=["低 GI 主食", "餐后步行", "力量训练与有氧结合"],
    ),
]

