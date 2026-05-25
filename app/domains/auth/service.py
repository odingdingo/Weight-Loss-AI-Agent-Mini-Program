from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import create_access_token
from app.domains.auth.schemas import WechatOpenIdLoginRequest, WechatPhoneLoginRequest
from app.domains.auth.wechat import WechatClient
from app.domains.profile.repository import UserRepository
from app.domains.profile.schemas import UserCreate


class AuthService:
    def __init__(self, db: Session, wechat_client: WechatClient | None = None) -> None:
        self.repo = UserRepository(db)
        self.wechat_client = wechat_client or WechatClient()

    def login_with_wechat_phone(self, data: WechatPhoneLoginRequest) -> dict:
        phone_number = data.phone_number
        if not phone_number and data.phone_code:
            phone_number = self.wechat_client.get_phone_number(data.phone_code)

        normalized_phone = self._normalize_phone_number(phone_number)
        user = self.repo.get_by_phone_number(normalized_phone)
        is_new_user = user is None

        if user is None:
            user = self.repo.create(
                UserCreate(
                    phone_number=normalized_phone,
                    name=(data.nickname or "微信用户").strip() or "微信用户",
                    avatar_url=data.avatar_url,
                    gender=data.gender or "unknown",
                )
            )

        access_token, expires_at = create_access_token(str(user.id))
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_at": expires_at,
            "user": user,
            "is_new_user": is_new_user,
        }

    def login_with_wechat_openid(self, data: WechatOpenIdLoginRequest) -> dict:
        openid = self.wechat_client.get_openid(data.login_code)
        external_id = f"wechat:{openid}"
        user = self.repo.get_by_external_id(external_id)
        is_new_user = user is None

        if user is None:
            user = self.repo.create(
                UserCreate(
                    external_id=external_id,
                    name="微信用户",
                    gender="unknown",
                )
            )

        access_token, expires_at = create_access_token(str(user.id))
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_at": expires_at,
            "user": user,
            "is_new_user": is_new_user,
        }

    def _normalize_phone_number(self, phone_number: str | None) -> str:
        cleaned = re.sub(r"\s+", "", str(phone_number or ""))
        if cleaned.startswith("+"):
            candidate = f"+{re.sub(r'[^0-9]', '', cleaned[1:])}"
        else:
            candidate = re.sub(r"[^0-9]", "", cleaned)

        if not candidate or len(candidate.lstrip("+")) < 7:
            raise AppError("Invalid phone number", status_code=400)
        return candidate
