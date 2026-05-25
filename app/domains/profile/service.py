import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import mimetypes
import posixpath
from pathlib import PurePath
from urllib.parse import quote
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.domains.profile.condition_extractor import MedicalConditionExtractor
from app.domains.profile.repository import UserRepository
from app.domains.profile.schemas import (
    ProfileAvatarUploadPolicyRequest,
    ProfileAvatarUploadPolicyResponse,
    UserCreate,
    UserUpdate,
)


class UserService:
    def __init__(self, db: Session) -> None:
        self.repo = UserRepository(db)

    def create_user(self, data: UserCreate):
        return self.repo.create(data)

    def get_user(self, user_id: int):
        user = self.repo.get(user_id)
        if not user:
            raise AppError("User not found", status_code=404)
        return user

    def update_user(self, user_id: int, data: UserUpdate):
        user = self.repo.get(user_id)
        if not user:
            raise AppError("User not found", status_code=404)
        update_payload = data.model_dump(exclude_unset=True)
        medical_conditions_text = update_payload.pop("medical_conditions_text", None)
        if medical_conditions_text is not None:
            conditions, _ = MedicalConditionExtractor().extract(medical_conditions_text)
            update_payload["medical_conditions"] = conditions
        data = UserUpdate(**update_payload)
        return self.repo.update(user, data)

    def list_users(self, limit: int = 50):
        return self.repo.list(limit)

    def build_avatar_upload_policy(
        self,
        user_id: int,
        data: ProfileAvatarUploadPolicyRequest,
    ) -> ProfileAvatarUploadPolicyResponse:
        access_key_id = settings.aliyun_access_key_id
        access_key_secret = settings.aliyun_access_key_secret
        if not access_key_id or not access_key_secret:
            raise AppError("Aliyun OSS credentials are not configured.", status_code=503)

        endpoint = settings.aliyun_oss_endpoint.removeprefix("https://").removeprefix("http://").rstrip("/")
        bucket = settings.aliyun_oss_bucket
        object_key = _build_avatar_object_key(user_id, data.filename, data.content_type)
        content_type = _resolve_avatar_content_type(data.content_type, object_key)
        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=settings.aliyun_oss_upload_policy_expires_seconds
        )
        prefix = _avatar_prefix(user_id)
        policy = {
            "expiration": expires_at.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "conditions": [
                ["starts-with", "$key", prefix],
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
        avatar_url = f"{upload_url}/{quote(object_key, safe='/')}"

        return ProfileAvatarUploadPolicyResponse(
            upload_url=upload_url,
            avatar_url=avatar_url,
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


def _build_avatar_object_key(user_id: int, filename: str | None, content_type: str | None) -> str:
    suffix = _guess_avatar_suffix(filename, content_type)
    return f"{_avatar_prefix(user_id)}{uuid4().hex}{suffix}"


def _avatar_prefix(user_id: int) -> str:
    prefix = settings.aliyun_oss_diet_prefix.strip("/")
    return posixpath.join(prefix, "userdata", str(user_id), "avatar", "")


def _guess_avatar_suffix(filename: str | None, content_type: str | None) -> str:
    suffix = PurePath((filename or "").split("?", 1)[0]).suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png", ".webp"}:
        return suffix
    guessed = mimetypes.guess_extension(content_type or "")
    if guessed in {".jpg", ".jpeg", ".png", ".webp"}:
        return guessed
    return ".jpg"


def _resolve_avatar_content_type(content_type: str | None, object_key: str) -> str:
    if content_type and content_type.startswith("image/"):
        return "image/jpeg" if content_type == "image/jpg" else content_type
    return mimetypes.guess_type(object_key)[0] or "image/jpeg"
