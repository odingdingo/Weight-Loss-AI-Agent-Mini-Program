from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.domains.profile.schemas import UserRead


class WechatPhoneLoginRequest(BaseModel):
    phone_code: str | None = Field(default=None, description="Code from WeChat getPhoneNumber.")
    phone_number: str | None = Field(default=None, description="Trusted phone number for local testing.")
    nickname: str | None = None
    avatar_url: str | None = None
    gender: str | None = None

    @model_validator(mode="after")
    def require_phone_source(self):
        if not self.phone_code and not self.phone_number:
            raise ValueError("phone_code or phone_number is required")
        return self


class WechatOpenIdLoginRequest(BaseModel):
    login_code: str = Field(description="Code from wx.login.")


class AuthSession(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserRead
    is_new_user: bool
