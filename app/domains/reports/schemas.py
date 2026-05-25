from pydantic import BaseModel


class WeeklyReportRead(BaseModel):
    user_id: int
    summary: str
    highlights: list[str]
    risk_notes: list[str]
    next_week_focus: list[str]

