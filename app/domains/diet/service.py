import base64
import hashlib
import hmac
import json
import mimetypes
import posixpath
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import PurePath
from urllib.parse import quote
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.domains.diet.repository import DietLogRepository
from app.domains.diet.schemas import (
    DietImageUploadPolicyRequest,
    DietImageUploadPolicyResponse,
    DietLogAnalyzeRequest,
    DietLogCreate,
)
from app.llm.factory import get_chat_model


class DietService:
    def __init__(self, db: Session | None = None) -> None:
        self.db = db

    def build_image_upload_policy(
        self,
        data: DietImageUploadPolicyRequest,
    ) -> DietImageUploadPolicyResponse:
        access_key_id = settings.aliyun_access_key_id
        access_key_secret = settings.aliyun_access_key_secret
        if not access_key_id or not access_key_secret:
            raise AppError("Aliyun OSS credentials are not configured.", status_code=503)

        endpoint = _normalize_endpoint(settings.aliyun_oss_endpoint)
        bucket = settings.aliyun_oss_bucket
        meal_date = data.meal_date or date.today()
        object_key = _build_diet_object_key(
            user_id=data.user_id,
            filename=data.filename,
            content_type=data.content_type,
            meal_date=meal_date,
        )
        content_type = _resolve_image_content_type(data.content_type, object_key)
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=settings.aliyun_oss_upload_policy_expires_seconds
        )
        policy = {
            "expiration": expires_at.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "conditions": [
                ["starts-with", "$key", _diet_day_prefix(data.user_id, meal_date)],
                ["starts-with", "$Content-Type", "image/"],
                ["content-length-range", 1, settings.aliyun_oss_upload_max_bytes],
                {"success_action_status": "201"},
            ],
        }
        encoded_policy = base64.b64encode(
            json.dumps(policy, separators=(",", ":")).encode("utf-8")
        ).decode("ascii")
        signature = base64.b64encode(
            hmac.new(
                access_key_secret.encode("utf-8"),
                encoded_policy.encode("utf-8"),
                hashlib.sha1,
            ).digest()
        ).decode("ascii")
        upload_url = f"https://{bucket}.{endpoint}"
        image_url = f"{upload_url}/{quote(object_key, safe='/')}"

        return DietImageUploadPolicyResponse(
            upload_url=upload_url,
            image_url=image_url,
            object_key=object_key,
            form_data={
                "key": object_key,
                "policy": encoded_policy,
                "OSSAccessKeyId": access_key_id,
                "Signature": signature,
                "success_action_status": "201",
                "Content-Type": content_type,
            },
            expires_at=expires_at,
        )

    def create_log(self, data: DietLogCreate):
        if self.db is None:
            raise AppError("Database session is not configured.", status_code=500)
        return DietLogRepository(self.db).create(data)

    def analyze_and_create_log(self, data: DietLogAnalyzeRequest):
        if self.db is None:
            raise AppError("Database session is not configured.", status_code=500)

        repo = DietLogRepository(self.db)
        existing_logs = repo.list_by_user_and_date(data.user_id, data.meal_date, limit=50)
        analysis = self._analyze_diet_image(data, existing_logs)
        return repo.create(
            DietLogCreate(
                user_id=data.user_id,
                meal_date=data.meal_date,
                meal_type=data.meal_type,
                image_url=data.image_url,
                recognized_items=analysis["recognized_items"],
                total_calories_kcal=analysis["total_calories_kcal"],
                total_weight_g=analysis["total_weight_g"],
                advice=analysis["advice"],
                notes=_build_analysis_notes(data.daily_calorie_limit_kcal, existing_logs),
            ),
            status=analysis["status"],
        )

    def list_logs(self, user_id: int, meal_date: date | None = None, limit: int = 50):
        if self.db is None:
            raise AppError("Database session is not configured.", status_code=500)
        return DietLogRepository(self.db).list_by_user_and_date(
            user_id=user_id,
            meal_date=meal_date or date.today(),
            limit=limit,
        )

    def _analyze_diet_image(
        self,
        data: DietLogAnalyzeRequest,
        existing_logs: list,
    ) -> dict:
        consumed_before = _sum_calories(existing_logs)
        prompt = _build_diet_analysis_prompt(
            data=data,
            existing_logs=existing_logs,
            consumed_before=consumed_before,
        )
        try:
            response = get_chat_model().bind(temperature=0.2, timeout=60).invoke(
                [
                    SystemMessage(
                        content=(
                            "你是减肥小程序的饮食图片分析 Agent。"
                            "你需要识别图片中的食物类别，估算克重和热量，结合用户今日已摄入和上限给出下一顿建议。"
                            "估算必须谨慎，不要声称精确称重。只返回 JSON，不要 Markdown。"
                        ),
                    ),
                    HumanMessage(
                        content=[
                            {"type": "image_url", "image_url": {"url": data.image_url}},
                            {"type": "text", "text": prompt},
                        ],
                    ),
                ]
            )
            return _normalize_analysis_result(
                _message_content_to_text(response.content),
                daily_limit=data.daily_calorie_limit_kcal,
                consumed_before=consumed_before,
            )
        except Exception:
            return {
                "recognized_items": [],
                "total_calories_kcal": None,
                "total_weight_g": None,
                "advice": "暂时无法完成图片分析，请稍后重试。当前记录已保存。",
                "status": "pending_review",
            }


def _build_diet_object_key(
    user_id: int,
    filename: str | None,
    content_type: str | None,
    meal_date: date,
) -> str:
    suffix = _guess_image_suffix(filename, content_type)
    return f"{_diet_day_prefix(user_id, meal_date)}{uuid4().hex}{suffix}"


def _diet_day_prefix(user_id: int, meal_date: date) -> str:
    prefix = settings.aliyun_oss_diet_prefix.strip("/")
    return posixpath.join(prefix, "userdata", str(user_id), "diet", meal_date.isoformat(), "")


def _guess_image_suffix(filename: str | None, content_type: str | None) -> str:
    suffix = PurePath((filename or "").split("?", 1)[0]).suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        return suffix

    guessed = mimetypes.guess_extension(content_type or "")
    if guessed in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        return guessed

    return ".jpg"


def _resolve_image_content_type(content_type: str | None, object_key: str) -> str:
    if content_type and content_type.startswith("image/"):
        return "image/jpeg" if content_type == "image/jpg" else content_type
    return mimetypes.guess_type(object_key)[0] or "image/jpeg"


def _normalize_endpoint(endpoint: str) -> str:
    return endpoint.removeprefix("https://").removeprefix("http://").rstrip("/")


def _build_diet_analysis_prompt(
    data: DietLogAnalyzeRequest,
    existing_logs: list,
    consumed_before: float,
) -> str:
    limit_text = (
        f"{data.daily_calorie_limit_kcal:.0f} kcal"
        if data.daily_calorie_limit_kcal is not None
        else "未设置"
    )
    existing_items = [
        {
            "meal_type": log.meal_type,
            "total_calories_kcal": log.total_calories_kcal,
            "recognized_items": log.recognized_items,
        }
        for log in existing_logs
    ]
    return (
        "你是一个营养师，但是用户正在进行减肥，你需要分析用户上传的饮食图片，识别食物名称和类别，估算克重和热量，并结合用户的减脂目标和今日已摄入给出下一顿建议。"
        f"餐次：{data.meal_type}\n"
        f"用餐日期：{data.meal_date.isoformat()}\n"
        f"图片 URL：{data.image_url}\n"
        f"用户设置的今日最大摄入：{limit_text}\n"
        f"本次餐前今日已估算摄入：{consumed_before:.0f} kcal\n"
        f"今日已有饮食记录：{json.dumps(existing_items, ensure_ascii=False, default=str)}\n"
        "请返回严格 JSON，字段如下："
        '{"recognized_items":[{"name":"食物名称","category":"类别","estimated_grams":克重数字或null,'
        '"estimated_kcal":热量数字或null,"confidence":0到1}],'
        '"total_calories_kcal":总热量数字或null,'
        '"total_weight_g":总克重数字或null,'
        '"advice":"结合今日总摄入、剩余额度和减脂目标给出的建议，包含下一顿建议；'
        '如果已经接近或超过上限，明确建议减少或停止额外摄入。"}'
    )


def _normalize_analysis_result(
    raw_text: str,
    daily_limit: float | None,
    consumed_before: float,
) -> dict:
    payload = _extract_json_object(raw_text)
    items = payload.get("recognized_items")
    if not isinstance(items, list):
        items = []

    recognized_items = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        recognized_items.append(
            {
                "name": name,
                "category": str(item.get("category") or "未分类").strip(),
                "estimated_grams": _to_optional_float(item.get("estimated_grams")),
                "estimated_kcal": _to_optional_float(item.get("estimated_kcal")),
                "confidence": _clamp_confidence(item.get("confidence")),
            }
        )

    total_calories = _to_optional_float(payload.get("total_calories_kcal"))
    if total_calories is None:
        item_calories = [
            item["estimated_kcal"]
            for item in recognized_items
            if item.get("estimated_kcal") is not None
        ]
        total_calories = sum(item_calories) if item_calories else None

    total_weight = _to_optional_float(payload.get("total_weight_g"))
    advice = str(payload.get("advice") or "").strip()
    if not advice:
        advice = _fallback_advice(total_calories, daily_limit, consumed_before)

    return {
        "recognized_items": recognized_items,
        "total_calories_kcal": total_calories,
        "total_weight_g": total_weight,
        "advice": advice,
        "status": "estimated" if total_calories is not None or recognized_items else "pending_review",
    }


def _message_content_to_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(part for part in parts if part)
    return str(content or "")


def _extract_json_object(text_value: str) -> dict:
    cleaned = text_value.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end >= start:
        cleaned = cleaned[start : end + 1]
    payload = json.loads(cleaned)
    return payload if isinstance(payload, dict) else {}


def _to_optional_float(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clamp_confidence(value) -> float | None:
    confidence = _to_optional_float(value)
    if confidence is None:
        return None
    return max(0.0, min(1.0, confidence))


def _sum_calories(logs: list) -> float:
    return sum(float(log.total_calories_kcal or 0) for log in logs)


def _fallback_advice(
    current_calories: float | None,
    daily_limit: float | None,
    consumed_before: float,
) -> str:
    if current_calories is None:
        return "图片已保存，但暂时无法可靠估算热量。下一顿建议选择清淡、高蛋白和高纤维食物，并控制主食和油脂。"
    consumed_after = consumed_before + current_calories
    if daily_limit is None:
        return f"本餐约 {current_calories:.0f} kcal。下一顿建议补充蔬菜和优质蛋白，少油少糖，主食按饥饿程度控制。"
    remaining = daily_limit - consumed_after
    if remaining <= 0:
        return (
            f"本餐后今日估算摄入约 {consumed_after:.0f} kcal，已达到或超过 {daily_limit:.0f} kcal 上限。"
            "后续建议不再额外进食热量型食物，如明显饥饿可选择少量低热量蔬菜或无糖饮品。"
        )
    return (
        f"本餐后今日估算摄入约 {consumed_after:.0f} kcal，距离上限约剩 {remaining:.0f} kcal。"
        "下一顿建议以蔬菜和优质蛋白为主，控制油脂和精制碳水。"
    )


def _build_analysis_notes(daily_limit: float | None, existing_logs: list) -> str | None:
    if daily_limit is None:
        return None
    return (
        f"daily_calorie_limit_kcal={daily_limit:.0f}; "
        f"consumed_before_kcal={_sum_calories(existing_logs):.0f}"
    )
