from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.core.config import settings
from app.core.exceptions import AppError


class WechatClient:
    token_url = "https://api.weixin.qq.com/cgi-bin/token"
    code2session_url = "https://api.weixin.qq.com/sns/jscode2session"
    phone_url = "https://api.weixin.qq.com/wxa/business/getuserphonenumber"

    def get_openid(self, login_code: str) -> str:
        if not settings.wechat_app_id or not settings.wechat_app_secret:
            raise AppError("WECHAT_APP_ID and WECHAT_APP_SECRET are required", status_code=500)

        query = urlencode(
            {
                "appid": settings.wechat_app_id,
                "secret": settings.wechat_app_secret,
                "js_code": login_code,
                "grant_type": "authorization_code",
            }
        )
        payload = self._get_json(f"{self.code2session_url}?{query}")
        if payload.get("errcode"):
            raise AppError(payload.get("errmsg", "WeChat login failed"), status_code=502)

        openid = payload.get("openid")
        if not openid:
            raise AppError("WeChat response did not include openid", status_code=502)
        return str(openid)

    def get_phone_number(self, phone_code: str) -> str:
        if not settings.wechat_app_id or not settings.wechat_app_secret:
            raise AppError("WECHAT_APP_ID and WECHAT_APP_SECRET are required", status_code=500)

        access_token = self._get_access_token()
        payload = self._post_json(
            f"{self.phone_url}?{urlencode({'access_token': access_token})}",
            {"code": phone_code},
        )
        if payload.get("errcode", 0) != 0:
            raise AppError(payload.get("errmsg", "WeChat phone verification failed"), status_code=502)

        phone_info = payload.get("phone_info") or {}
        phone_number = phone_info.get("purePhoneNumber") or phone_info.get("phoneNumber")
        if not phone_number:
            raise AppError("WeChat response did not include phone number", status_code=502)
        return str(phone_number)

    def _get_access_token(self) -> str:
        query = urlencode(
            {
                "grant_type": "client_credential",
                "appid": settings.wechat_app_id,
                "secret": settings.wechat_app_secret,
            }
        )
        payload = self._get_json(f"{self.token_url}?{query}")
        access_token = payload.get("access_token")
        if not access_token:
            raise AppError(payload.get("errmsg", "Failed to fetch WeChat access token"), status_code=502)
        return str(access_token)

    def _get_json(self, url: str) -> dict:
        request = Request(url, method="GET")
        return self._send(request)

    def _post_json(self, url: str, payload: dict) -> dict:
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return self._send(request)

    def _send(self, request: Request) -> dict:
        try:
            with urlopen(request, timeout=10) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise AppError(f"WeChat API HTTP error: {exc.code}", status_code=502) from exc
        except URLError as exc:
            raise AppError(f"WeChat API request failed: {exc.reason}", status_code=502) from exc
        except json.JSONDecodeError as exc:
            raise AppError("WeChat API returned invalid JSON", status_code=502) from exc
