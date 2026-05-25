from __future__ import annotations

import base64
import email.utils
import hashlib
import hmac
import mimetypes
import os
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


def load_env_file(path: Path, override: bool = False) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and (override or key not in os.environ):
            os.environ[key] = value


load_env_file(Path(".env.example"))
load_env_file(Path(".env"), override=True)

BUCKET = os.getenv("ALIYUN_OSS_BUCKET", "health-agent")
ENDPOINT = os.getenv("ALIYUN_OSS_ENDPOINT", "oss-cn-beijing.aliyuncs.com")
OBJECT_PREFIX = os.getenv("ALIYUN_OSS_PREFIX", "miniapp/resources/static").strip("/")
LOCAL_DIR = Path(
    os.getenv(
        "ALIYUN_OSS_LOCAL_DIR",
        "frontend_health/resources/images/overview",
    )
)


def main() -> None:
    access_key_id = os.getenv("ALIYUN_ACCESS_KEY_ID")
    access_key_secret = os.getenv("ALIYUN_ACCESS_KEY_SECRET")

    if not access_key_id or not access_key_secret:
        raise SystemExit(
            "Missing ALIYUN_ACCESS_KEY_ID or ALIYUN_ACCESS_KEY_SECRET. "
            "Create a .env file in the project root from .env.example, then fill the real OSS keys there."
        )

    if not LOCAL_DIR.exists():
        raise SystemExit(f"Local image directory does not exist: {LOCAL_DIR}")

    files = [path for path in sorted(LOCAL_DIR.iterdir()) if path.is_file()]
    if not files:
        raise SystemExit(f"No files found in {LOCAL_DIR}")

    for file_path in files:
        object_key = f"{OBJECT_PREFIX}/{file_path.name}" if OBJECT_PREFIX else file_path.name
        upload_file(file_path, object_key, access_key_id, access_key_secret)
        print(f"uploaded {file_path} -> oss://{BUCKET}/{object_key}")


def upload_file(
    file_path: Path,
    object_key: str,
    access_key_id: str,
    access_key_secret: str,
) -> None:
    body = file_path.read_bytes()
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    content_md5 = base64.b64encode(hashlib.md5(body).digest()).decode("ascii")
    date = email.utils.formatdate(usegmt=True)
    canonicalized_resource = f"/{BUCKET}/{object_key}"
    signature = sign_request(
        access_key_secret=access_key_secret,
        method="PUT",
        content_md5=content_md5,
        content_type=content_type,
        date=date,
        canonicalized_resource=canonicalized_resource,
    )
    encoded_object_key = quote(object_key, safe="/")
    url = f"https://{BUCKET}.{ENDPOINT}/{encoded_object_key}"
    request = Request(
        url=url,
        data=body,
        method="PUT",
        headers={
            "Authorization": f"OSS {access_key_id}:{signature}",
            "Cache-Control": "public, max-age=31536000",
            "Content-MD5": content_md5,
            "Content-Disposition": "inline",
            "Content-Type": content_type,
            "Date": date,
            "Host": f"{BUCKET}.{ENDPOINT}",
        },
    )

    with urlopen(request, timeout=30) as response:
        if response.status not in (200, 201):
            raise RuntimeError(f"Upload failed for {file_path}: HTTP {response.status}")


def sign_request(
    access_key_secret: str,
    method: str,
    content_md5: str,
    content_type: str,
    date: str,
    canonicalized_resource: str,
) -> str:
    string_to_sign = "\n".join(
        [
            method,
            content_md5,
            content_type,
            date,
            canonicalized_resource,
        ]
    )
    digest = hmac.new(
        access_key_secret.encode("utf-8"),
        string_to_sign.encode("utf-8"),
        hashlib.sha1,
    ).digest()
    return base64.b64encode(digest).decode("ascii")


if __name__ == "__main__":
    main()
