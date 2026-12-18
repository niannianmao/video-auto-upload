from pathlib import Path

from conf import BASE_DIR
from uploader.douyin_uploader.main import cookie_auth as _douyin_cookie_auth
from uploader.ks_uploader.main import cookie_auth as _ks_cookie_auth
from uploader.tencent_uploader.main import cookie_auth as _tencent_cookie_auth
from uploader.xiaohongshu_uploader.main import cookie_auth as _xhs_cookie_auth


async def cookie_auth_douyin(account_file):
    return await _douyin_cookie_auth(account_file)


async def cookie_auth_tencent(account_file):
    return await _tencent_cookie_auth(account_file)


async def cookie_auth_ks(account_file):
    return await _ks_cookie_auth(account_file)


async def cookie_auth_xhs(account_file):
    return await _xhs_cookie_auth(account_file)


_COOKIE_AUTH_HANDLERS = {
    1: cookie_auth_xhs,      # 小红书
    2: cookie_auth_tencent,  # 视频号
    3: cookie_auth_douyin,   # 抖音
    4: cookie_auth_ks,       # 快手
}


async def check_cookie(type, file_path):
    handler = _COOKIE_AUTH_HANDLERS.get(type)
    if handler is None:
        return False
    cookie_path = Path(BASE_DIR / "cookiesFile" / file_path)
    if not cookie_path.is_file():
        return False
    return await handler(cookie_path)
