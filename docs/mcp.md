# MCP 服务使用说明

MCP 服务（`mcp_server.py`）把 Web 后端的 HTTP API 包装成 MCP tools，通过 **streamable-http** 暴露，
供远程 MCP 客户端（Claude Code / Codex / Cursor / WorkBuddy 等）调用。适合内网穿透后从外部触发发布任务。

MCP 与 Web 后端**运行在同一个容器**里（入口脚本同时拉起两个进程）：5409 是 Web 后端，8000 是 MCP，
MCP 通过 `http://127.0.0.1:5409` 调用后端。任一进程退出，容器会重启两者。

## 1. 启动

```bash
cp .env.example .env
# 编辑 .env，务必设置 SAU_MCP_TOKEN（见下）
docker compose up -d --build
```

- MCP 服务默认监听宿主机 `8000` 端口，端点路径 `/mcp`。
- 未设置 `SAU_MCP_TOKEN` 时 MCP 服务会**拒绝启动**（防止公网裸奔）。

生成 token：

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## 2. 内网穿透

把宿主机的 `8000` 端口映射出去即可。以 cloudflared 为例：

```bash
cloudflared tunnel --url http://localhost:8000
```

拿到公网地址（如 `https://xxx.trycloudflare.com`）后，**回填到 `.env` 的 `SAU_MCP_PUBLIC_URL`**，
然后重建容器使配置生效：

```bash
docker compose up -d --force-recreate
```

> `SAU_MCP_PUBLIC_URL` 只用于 OAuth 资源元数据声明，不影响 token 校验，但建议填对以免客户端告警。

**安全建议**：
- 只把 MCP 的 8000 端口穿透出去，Web 后端 5409 留在内网（compose 里可去掉 sau 的 `ports` 映射）。
- token 走 HTTPS 传输，避免明文 HTTP 穿透。
- 定期轮换 token。

## 3. 客户端配置

streamable-http + Bearer token。把 `<PUBLIC_URL>` 换成你的公网地址，`<TOKEN>` 换成 `.env` 里的 token。

**Claude Code：**

```bash
claude mcp add sau --transport http <PUBLIC_URL>/mcp \
  --header "Authorization: Bearer <TOKEN>"
```

**通用 JSON 配置（多数客户端通用）：**

```json
{
  "mcpServers": {
    "sau": {
      "url": "<PUBLIC_URL>/mcp",
      "transport": "streamable-http",
      "headers": {
        "Authorization": "Bearer <TOKEN>"
      }
    }
  }
}
```

## 4. 可用 tools

| 工具 | 作用 |
| --- | --- |
| `list_files` | 列出已上传视频，取 `file_path` 用于发布 |
| `list_accounts(valid_only)` | 列账号；默认校验 cookie 有效性（较慢） |
| `upload_video(filename, content_base64, custom_name?)` | 上传视频，返回 `data.filepath` |
| `add_account(platform, content_base64, filename?, user_name?)` | 新增账号并上传 cookie（保留原文件名、重名覆盖；`user_name` 省略时取文件名前缀后部分），返回账号 `id` 与 `filePath` |
| `upload_cookie(account_id, platform, filename, content_base64)` | 更新已有账号的 cookie |
| `publish_video(...)` | 发布单个视频（异步提交） |
| `publish_video_batch(tasks)` | 批量发布 |
| `delete_file(file_id)` | 删除视频文件及记录 |
| `delete_account(account_id)` | 删除账号及 cookie |
| `update_account(account_id, type, user_name)` | 改账号平台/备注名 |

典型发布流程：

1. `list_accounts` 拿到有效账号的 `filePath` → `accountList`
2. `upload_video` 上传视频，或用 `list_files` 找已有的 → `fileList`
3. `publish_video(type, title, file_list, account_list, tags)` 提交发布

**平台 type**：1=小红书 2=视频号 3=抖音 4=快手。

> 注意：`list_valid_accounts` 会真实访问各平台校验 cookie，穿透环境下若后端容器网络不通外网，校验会失败。发布动作同样依赖后端容器能访问目标平台。

## 5. 常见问题

- **404 / 连接拒绝**：确认容器在跑（`docker compose ps`）、8000 端口映射正确、穿透指向 `8000`。
- **401 Unauthorized**：token 不对，检查客户端 `Authorization` header 与 `.env` 的 `SAU_MCP_TOKEN` 是否一致。
- **发布报错**：看容器日志 `docker compose logs -f sau`，MCP 只是转发，真实错误在后端。
- **改了 token / 配置没生效**：`docker compose up -d --force-recreate` 重建容器。
- **只有一个进程在跑**：入口脚本用 `wait -n` 监听，任一进程退出会终止另一个并整体重启，日志里能看到 `[entrypoint] 检测到服务退出`。
