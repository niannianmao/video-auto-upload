# 抖音 Cookie 导出器（浏览器扩展）

一个 Chrome / Edge Manifest V3 扩展：从**已登录**的抖音页面导出 Cookie，
格式为 Playwright `storage_state`，可直接供 social-auto-upload 的 Web 版 / MCP 使用。

## 为什么用扩展

原来的 `export_douyin_cookie.sh` 走 Chrome DevTools 协议，需要先带 `--remote-debugging-port=9222`
启动浏览器，比较麻烦。扩展的优势：

- `chrome.cookies` API 能读到 **httpOnly** Cookie（`document.cookie` 读不到），登录态完整。
- 不需要开调试端口，正常上网的浏览器装了就能用。
- 自动带上各页面 origin 的 localStorage（抖音部分登录态存在这里）。

## 安装

1. 打开 `chrome://extensions/`（Edge 是 `edge://extensions/`）
2. 打开右上角 **开发者模式**
3. 点 **加载已解压的扩展程序**，选择本目录 `browser-extension/`
4. 浏览器工具栏出现"抖音 Cookie 导出器"，可点图钉固定

> 开发者模式加载的扩展，重启浏览器后仍在，但浏览器可能提示"关闭开发者模式"——忽略即可。

## 使用

1. 在浏览器里打开并登录 <https://creator.douyin.com>（确认是登录状态）
2. 点工具栏的扩展图标
3. 填账号名（可选，用于文件名，如 `creator`）
4. 点 **导出 Cookie JSON**
5. 在保存对话框选位置，得到 `douyin_{账号名}.json`

输出格式示例：

```json
{
  "cookies": [
    {
      "name": "sessionid",
      "value": "xxx",
      "domain": ".douyin.com",
      "path": "/",
      "expires": 1234567890,
      "httpOnly": true,
      "secure": true,
      "sameSite": "Lax"
    }
  ],
  "origins": [
    { "origin": "https://creator.douyin.com", "localStorage": [] }
  ]
}
```

与 `myUtils/login.py` 里 `context.storage_state()` 的产物格式一致。

## 导入到 social-auto-upload

导出的 JSON 只是文件，后端认账号还需要**数据库里有对应记录**。两条路：

### 方式 A：覆盖已有账号的 cookie（推荐）

1. 在 Web 页面（`:5409`）扫码登录一次，建立账号记录
2. 记下该账号在 `getAccounts` 接口返回的 `filePath`
3. 把导出的 JSON 重命名为该 `filePath`，覆盖宿主机 `./cookiesFile/` 里的文件

### 方式 B：通过 MCP 上传

调用 MCP 工具 `upload_cookie`，参数：

- `account_id`：`list_accounts` 返回的账号 `id`（账号需先存在）
- `platform`：`3`（抖音）
- `filename`：如 `douyin_creator.json`（必须以 .json 结尾）
- `content_base64`：JSON 文件内容的 base64 编码

```bash
base64 -w0 douyin_creator.json   # Linux
# Windows PowerShell: [Convert]::ToBase64String([IO.File]::ReadAllBytes("douyin_creator.json"))
```

## 安全提醒

- 导出的 JSON 是**完整登录凭证**，拿到即可操作你的抖音账号。勿上传、勿外传、勿提交到 git。
- `.gitignore` 已忽略 `cookiesFile`/`cookies`，但导出文件默认落在"下载"目录，注意别手动放进版本库。
- 用完及时删除下载目录里的 JSON。

## 字段说明

| 字段 | 来源 | 说明 |
| --- | --- | --- |
| `expires` | Chrome `expirationDate` | session cookie 为 `-1` |
| `sameSite` | Chrome `sameSite` | 已做 `strict→Strict` / `lax→Lax` / `no_restriction→None` 映射 |
| `origins` | 页面 localStorage | 只采集打开的抖音标签页 origin |
| 域名过滤 | `domain` | 仅 douyin.com / bytedance.com 系，避免带上其它站点的敏感 Cookie |
