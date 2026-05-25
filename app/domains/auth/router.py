from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.domains.auth.schemas import AuthSession, WechatOpenIdLoginRequest, WechatPhoneLoginRequest
from app.domains.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/wechat/phone-login", response_model=AuthSession)
def wechat_phone_login(payload: WechatPhoneLoginRequest, db: Session = Depends(get_db)):
    return AuthService(db).login_with_wechat_phone(payload)


@router.post("/wechat/login", response_model=AuthSession)
def wechat_login(payload: WechatOpenIdLoginRequest, db: Session = Depends(get_db)):
    return AuthService(db).login_with_wechat_openid(payload)
