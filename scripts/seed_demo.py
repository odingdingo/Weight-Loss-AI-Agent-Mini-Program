from datetime import date, timedelta

from app.db.models import *  # noqa: F403
from app.db.session import SessionLocal
from app.domains.diet.models import DietLog
from app.domains.health_logs.models import WeightRecord
from app.domains.profile.models import User
from app.domains.workout.models import ExercisePlan, ExerciseRecord
from app.rag.service import RAGService


def seed() -> None:
    db = SessionLocal()
    try:
        user = User(
            external_id="demo-user-001",
            name="Lily",
            gender="female",
            age=29,
            height_cm=168,
            weight_kg=68,
            target_weight_kg=60,
            medical_conditions=[
                {"name": "高血压", "severity": "mild", "notes": "自报，需低盐和中低强度运动", "is_active": True},
                {"name": "膝关节不适", "severity": "mild", "notes": "跑步后偶发不适", "is_active": True},
            ],
            lifestyle="久坐办公，想通过饮食和运动减脂",
            goals="3 个月内稳步减重，提升心肺能力",
            preferences="喜欢快走和清淡饮食",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        today = date.today()
        db.add_all(
            [
                WeightRecord(user_id=user.id, record_date=today - timedelta(days=2), weight_kg=68.4),
                WeightRecord(user_id=user.id, record_date=today - timedelta(days=1), weight_kg=68.1),
                WeightRecord(user_id=user.id, record_date=today, weight_kg=67.9),
                ExercisePlan(
                    user_id=user.id,
                    plan_date=today,
                    title="低冲击减脂计划",
                    items=[
                        {"id": "warmup", "name": "动态热身", "duration_minutes": 8},
                        {"id": "walk", "name": "快走", "duration_minutes": 25, "intensity": "moderate"},
                        {"id": "stretch", "name": "拉伸放松", "duration_minutes": 8},
                    ],
                    disease_constraints=[
                        {"condition": "高血压", "rule": "避免突然高强度冲刺"},
                        {"condition": "膝关节不适", "rule": "优先低冲击运动"},
                    ],
                    agent_advice="今天以快走为主，避免跑跳和憋气发力。",
                ),
                ExerciseRecord(
                    user_id=user.id,
                    record_date=today,
                    exercise_name="快走",
                    completed=True,
                    duration_minutes=25,
                    intensity="moderate",
                    notes="完成后膝盖无明显不适",
                ),
                DietLog(
                    user_id=user.id,
                    meal_date=today,
                    meal_type="lunch",
                    recognized_items=[
                        {"name": "米饭", "category": "主食", "estimated_grams": 150, "estimated_kcal": 174},
                        {"name": "鸡胸肉", "category": "蛋白质", "estimated_grams": 120, "estimated_kcal": 198},
                    ],
                    total_calories_kcal=372,
                    total_weight_g=270,
                    advice="蛋白质充足，晚餐可增加蔬菜并控制主食量。",
                    status="estimated",
                ),
            ]
        )
        db.commit()

        RAGService().import_document(
            "减肥管理应结合体重趋势、饮食热量、运动完成情况和基础疾病限制。"
            "存在慢性病或疼痛限制时，应降低运动强度并优先遵循医生建议。",
            {"source": "demo_seed", "topic": "weight_loss"},
        )
        print(f"Seeded demo user id={user.id}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
