from sqlalchemy.orm import Session

from app.domains.health_conditions.repository import HealthConditionRepository
from app.domains.health_logs.repository import HealthLogRepository


class ReportService:
    def __init__(self, db: Session) -> None:
        self.conditions = HealthConditionRepository(db)
        self.logs = HealthLogRepository(db)

    def build_weekly_report(self, user_id: int) -> dict:
        logs = self.logs.list_by_user(user_id, limit=7)
        conditions = self.conditions.list_by_user(user_id)
        condition_names = [item.name for item in conditions]
        return {
            "user_id": user_id,
            "summary": f"最近记录 {len(logs)} 条健康日志，当前健康约束：{', '.join(condition_names) or '无'}。",
            "highlights": ["保持连续记录", "根据反馈逐步调整计划"],
            "risk_notes": ["本报告仅用于生活方式管理，不构成诊断或治疗建议。"],
            "next_week_focus": ["稳定作息", "适量运动", "记录饮食与身体反馈"],
        }

