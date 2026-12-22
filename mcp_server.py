"""MCP server for social-auto-upload (Web 版).

把 sau_backend.py 的 HTTP API 包装成 MCP tools，通过 streamable-http 暴露，
供远程 / 内网穿透后的 MCP 客户端调用。

设计：
- 不直接 import 后端，而是用 httpx 走 HTTP，和后端解耦（后端带 playwright 等重依赖）。
- Bearer token 鉴权：必须设置 SAU_MCP_TOKEN 才能启动，公网暴露禁止裸奔。
- 传输：streamable-http，默认挂在 /mcp。
- 后端地址由 SAU_BACKEND_URL 指定，容器内默认是 http://sau:5409。
"""
from __future__ import annotations

import hmac
import os
from typing import Any

import httpx
import uvicorn
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AnyHttpUrl

BACKEND_URL = os.environ.get("SAU_BACKEND_URL", "http://sau:5409").rstrip("/")
MCP_TOKEN = os.environ.get("SAU_MCP_TOKEN", "").strip()
PUBLIC_URL = os.environ.get("SAU_MCP_PUBLIC_URL", "http://localhost:8000").rstrip("/")
HOST = os.environ.get("SAU_MCP_HOST", "0.0.0.0")
PORT = int(os.environ.get("SAU_MCP_PORT", "8000"))
HTTP_TIMEOUT = float(os.environ.get("SAU_HTTP_TIMEOUT", "300"))

if not MCP_TOKEN:
    raise SystemExit(
        "SAU_MCP_TOKEN 未设置。MCP 服务会对公网开放，必须设置 Bearer token 才能启动。"
    )


class _StaticTokenVerifier(TokenVerifier):
    """固定 Bearer token 校验（常量时间比较，避免时序侧信道）。"""

    async def verify_token(self, token: str) -> AccessToken | None:
        if not hmac.compare_digest(token, MCP_TOKEN):
            return None
        return AccessToken(
            token=token,
            client_id="sau-mcp-client",
            scopes=["mcp:invoke"],
        )


mcp = FastMCP(
    "social-auto-upload",
    json_response=True,
    stateless_http=True,
    token_verifier=_StaticTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl(PUBLIC_URL),
        resource_server_url=AnyHttpUrl(PUBLIC_URL),
        required_scopes=["mcp:invoke"],
    ),
    # 供 ngrok / cloudflared 等内网穿透使用，避免公网 Host 头触发 421 Misdirected Request
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
    ),
)


def _check(resp: httpx.Response) -> dict[str, Any]:
    """统一检查后端响应：HTTP 错误或业务 code != 200 都抛给客户端。"""
    try:
        payload = resp.json()
    except Exception:
        resp.raise_for_status()
        return {"code": resp.status_code, "msg": resp.text, "data": None}
    if resp.status_code >= 400 or (isinstance(payload, dict) and payload.get("code") not in (200, None)):
        raise RuntimeError(
            f"后端返回错误 HTTP {resp.status_code}: "
            f"{payload.get('msg') if isinstance(payload, dict) else payload}"
        )
    return payload


async def _get(path: str, params: dict[str, Any] | None = None) -> Any:
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        resp = await client.get(f"{BACKEND_URL}{path}", params=params)
    return _check(resp)


async def _post(path: str, payload: Any) -> Any:
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        resp = await client.post(f"{BACKEND_URL}{path}", json=payload)
    return _check(resp)


async def _post_file(path: str, files: dict, data: dict[str, Any] | None = None) -> Any:
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        resp = await client.post(f"{BACKEND_URL}{path}", files=files, data=data)
    return _check(resp)


@mcp.tool()
async def list_files() -> Any:
    """列出后端已上传的视频文件。返回 id / filename / filesize / file_path 等，file_path 用于发布时的 fileList。"""
    return await _get("/getFiles")


@mcp.tool()
async def list_accounts(valid_only: bool = True) -> Any:
    """列出账号。valid_only=True（默认）会逐个校验 cookie 有效性，较慢；False 快速返回不做校验。

    返回数据含 id / type / filePath / userName / status。发布时 accountList 用 filePath 字段。
    type: 1=小红书 2=视频号 3=抖音 4=快手。status=1 表示 cookie 有效。
    """
    path = "/getValidAccounts" if valid_only else "/getAccounts"
    return await _get(path)


def _decode_base64(content_base64: str) -> bytes:
    """将 base64 字符串解码为原始字节，非法时抛出 ValueError。"""
    import base64

    try:
        return base64.b64decode(content_base64, validate=True)
    except Exception as exc:
        raise ValueError(f"content_base64 不是合法的 base64: {exc}")


@mcp.tool()
async def upload_video(
    filename: str,
    content_base64: str,
    custom_name: str | None = None,
) -> Any:
    """上传视频或封面图片文件到后端。content_base64 是文件内容的 base64 编码字符串。

    filename 为原始文件名（含扩展名，如 douyin.mp4 或 cover.jpg）；custom_name 可选，重命名（不含扩展名）。
    返回 data.filepath，即发布时 fileList（视频）或 thumbnail（封面）要用的唯一文件名。单文件上限由后端决定（约 160MB）。
    """
    raw = _decode_base64(content_base64)
    files = {"file": (filename, raw)}
    data = {"filename": custom_name} if custom_name else None
    return await _post_file("/uploadSave", files=files, data=data)


@mcp.tool()
async def add_account(
    platform: int,
    content_base64: str,
    filename: str = "cookie.json",
    user_name: str | None = None,
) -> Any:
    """新增一个账号并上传其 cookie（Playwright storage_state JSON），支持同平台添加多个账号。

    当需要添加第一个、第二个或更多账号时，请使用本工具（而不是 upload_cookie）。
    platform: 平台标识 1=小红书 2=视频号 3=抖音 4=快手。
    content_base64: cookie JSON 文件内容的 base64 编码字符串。
    filename: 以 .json 结尾的原始文件名（如 "douyin_年年不宕机.json"）；后端会保留该原文件名，若重名则直接覆盖。
    user_name: 可选，账号备注名；不传时自动从 filename 下划线后缀提取（如 "douyin_年年不宕机.json" -> "年年不宕机"）。
    返回 data 含账号的 id / type / filePath / userName / status，其中 filePath 可直接用于 publish_video 的 account_list。
    """
    raw = _decode_base64(content_base64)
    if not filename.endswith(".json"):
        raise ValueError("filename 必须以 .json 结尾")
    files = {"file": (filename, raw)}
    data: dict[str, Any] = {"platform": str(platform)}
    if user_name and user_name.strip():
        data["userName"] = user_name.strip()
    return await _post_file("/addAccount", files=files, data=data)


@mcp.tool()
async def upload_cookie(
    account_id: int,
    platform: int,
    filename: str,
    content_base64: str,
) -> Any:
    """更新【已有】账号的 cookie（Playwright storage_state JSON）。

    仅用于刷新/覆盖已存在账号的 cookie；如果要新增账号（如添加第二个账号），请使用 add_account。
    account_id: list_accounts 返回的已有账号 id；platform: 平台标识 1=小红书 2=视频号 3=抖音 4=快手。
    filename: 以 .json 结尾的文件名；content_base64: JSON 内容的 base64 编码。
    """
    raw = _decode_base64(content_base64)
    if not filename.endswith(".json"):
        raise ValueError("filename 必须以 .json 结尾")
    files = {"file": (filename, raw)}
    data = {"id": str(account_id), "platform": str(platform)}
    return await _post_file("/uploadCookie", files=files, data=data)


@mcp.tool()
async def publish_video(
    type: int,
    title: str,
    file_list: list[str],
    account_list: list[str],
    tags: list[str] | None = None,
    category: int = 0,
    enable_timer: bool = False,
    videos_per_day: int | None = None,
    daily_times: list[int] | None = None,
    start_days: int | None = None,
    thumbnail: str = "",
    is_draft: bool = False,
    product_link: str = "",
    product_title: str = "",
    ai_declaration: bool = True,
    declaration: str | None = None,
) -> Any:
    """发布视频（任务提交后立即返回，实际发布在后端异步执行）。

    type: 平台 1=小红书 2=视频号 3=抖音 4=快手。
    title: 视频标题。
    file_list: 视频文件名列表，来自 list_files 的 file_path。
    account_list: 账号 filePath 列表，来自 list_accounts 的 filePath。
    tags: 话题标签列表，不带 #。
    enable_timer: 是否定时发布；开启时需同时给 videos_per_day / daily_times / start_days。
    is_draft: 视频号有效，是否存草稿。
    thumbnail: 抖音自定义封面文件名（可通过 upload_video 上传封面图后取返回的 data.filepath，或从 list_files 获取）。product_link/product_title: 抖音商品信息。
    ai_declaration: 是否开启 AI 生成声明（默认 True，当前对抖音「内容由AI生成」、视频号「含AI生成内容」生效；传 False 则关闭）。
    declaration: 可选，自定义声明文案（如抖音「内容为转载信息」），优先级高于 ai_declaration。
    """
    payload = {
        "type": type,
        "title": title,
        "fileList": file_list,
        "accountList": account_list,
        "tags": tags or [],
        "category": category,
        "enableTimer": enable_timer,
        "isDraft": is_draft,
        "thumbnail": thumbnail,
        "productLink": product_link,
        "productTitle": product_title,
        "aiDeclaration": ai_declaration,
    }
    if declaration is not None:
        payload["declaration"] = declaration
    if enable_timer:
        payload.update({
            "videosPerDay": videos_per_day,
            "dailyTimes": daily_times,
            "startDays": start_days,
        })
    return await _post("/postVideo", payload)


@mcp.tool()
async def publish_video_batch(tasks: list[dict[str, Any]]) -> Any:
    """批量发布视频。tasks 为多个发布任务组成的列表，每个任务的字段与 publish_video 相同（用 JSON 字段名）。

    示例 task: {"type":3, "title":"标题", "fileList":["xxx.mp4"],
                "accountList":["yyy.json"], "tags":["tag1"]}
    """
    if not isinstance(tasks, list):
        raise ValueError("tasks 必须是任务数组（list）")
    normalized = []
    for t in tasks:
        item = dict(t)
        # 允许 Python 风格参数名，映射为后端字段名
        aliases = {
            "file_list": "fileList", "account_list": "accountList",
            "enable_timer": "enableTimer", "videos_per_day": "videosPerDay",
            "daily_times": "dailyTimes", "start_days": "startDays",
            "is_draft": "isDraft", "product_link": "productLink",
            "product_title": "productTitle", "ai_declaration": "aiDeclaration",
        }
        for src, dst in aliases.items():
            if src in item and dst not in item:
                item[dst] = item.pop(src)
        normalized.append(item)
    return await _post("/postVideoBatch", normalized)


@mcp.tool()
async def delete_file(file_id: int) -> Any:
    """删除后端已上传的视频文件及其数据库记录。file_id 来自 list_files 的 id。"""
    return await _get("/deleteFile", params={"id": file_id})


@mcp.tool()
async def delete_account(account_id: int) -> Any:
    """删除账号及其 cookie 文件。account_id 来自 list_accounts 的 id。"""
    return await _get("/deleteAccount", params={"id": account_id})


@mcp.tool()
async def update_account(account_id: int, type: int, user_name: str) -> Any:
    """更新账号的平台标识和备注名。account_id 来自 list_accounts。"""
    return await _post("/updateUserinfo", {
        "id": account_id, "type": type, "userName": user_name,
    })


if __name__ == "__main__":
    app = mcp.streamable_http_app()
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")
