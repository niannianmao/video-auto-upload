# social-auto-upload

![Python](https://img.shields.io/badge/Python-3.10--3.12-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/github/license/dreammis/social-auto-upload)
![Release](https://img.shields.io/github/v/release/dreammis/social-auto-upload?display_name=tag)

多平台内容发布工具：统一 `sau` CLI + 面向 Codex / Claude Code / WorkBuddy 等 Agent 的 Skill + Web 管理界面。
视频、文章、图文发布，支持定时；变更记录见 [CHANGELOG.md](./CHANGELOG.md)。

## 🆕 本次新增功能

基于 Web 版新增三项能力，一键部署即可用：

| 功能 | 说明 | 文档 |
| --- | --- | --- |
| **Docker Compose 部署** | 单容器同时跑 Web 后端(5409)与 MCP(8000)，数据持久化、自动建库、全链路国内镜像加速 | [docker-compose.yml](./docker-compose.yml) |
| **MCP 服务** | 把后端 API 包装成 9 个 MCP tools（列账号/上传视频/发布等），streamable-http + Bearer token 鉴权，供远程 Agent 调用 | [docs/mcp.md](./docs/mcp.md) |
| **Cookie 导出扩展** | Chrome/Edge 扩展，从已登录的抖音页面一键导出 Playwright storage_state JSON（支持 httpOnly cookie） | [browser-extension/](./browser-extension/) |

快速开始：`cp .env.example .env`（填 `SAU_MCP_TOKEN`）→ `docker compose up -d --build` → 访问 `:5409`，MCP 端点 `:8000/mcp`。

## 支持平台

| 平台 | 视频 | 文章 | 图文 | 定时 | 平台 | 视频 | 文章 | 图文 | 定时 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 抖音 | ✅ | - | ✅ | ✅ | 小红书 | ✅ | - | ✅ | ✅ |
| 快手 | ✅ | - | ✅ | ✅ | Bilibili | ✅ | - | - | ✅ |
| 视频号 | ✅ | - | - | ✅ | 百家号 | ✅ | - | - | - |
| 大鱼号 | ✅ | ✅ | - | ✅ | 支付宝生活号 | ✅ | - | - | - |
| 微博 | ✅ | - | - | - | 虎扑 | ✅ | - | - | - |
| TikTok | ✅ | - | - | ✅ | 雪球 | - | ✅ | - | - |
| YouTube | ✅ | - | - | 开发中 | 知乎 | ✅ | ✅ | - | 实验性 |
| 微信公众号 | - | ✅ | - | - | Facebook / Page | ✅ | - | ✅ | ✅ |
| Instagram | ✅ | - | ✅ | - | | | | | |

`✅` 支持；`-` 不适用。各平台详细用法见对应 [Skill](./skills/) 与 [CLI 文档](./docs/CLI.md)。

## 快速开始

### 1. 安装

普通用户按 [安装说明](./docs/install.md) 用 `uv` 安装；更新见 [更新说明](./docs/update.md)。

### 2. 登录账号

```bash
sau douyin login --account creator
sau douyin check --account creator
```

`--account` 是本地会话别名，用于区分多个账号；换成 `kuaishou`、`xiaohongshu`、`bilibili` 等即可。

### 3. 发布

```bash
# 视频
sau douyin upload-video --account creator --file videos/demo.mp4 --title "标题" --desc "简介"

# 图文（抖音/快手/小红书/Facebook/Instagram）
sau douyin upload-note --account creator --images videos/1.png videos/2.png --title "标题" --note "正文"

# 文章（大鱼号/雪球/知乎/微信公众号，正文来自文件）
sau dayu upload-article --account creator --title "标题" --content-file examples/article.md
```

参数详情见 [CLI 使用说明](./docs/CLI.md)。视频统一用 `title + desc + tags`，图片笔记用 `title + note + tags`。
抖音短信二次验证时优先读取项目根目录 `verify_code.txt`。

## AI Agent

用 `OpenClaw` / `Codex` / `Claude Code` 时，把仓库与 [Agent Bootstrap Prompt](./docs/agent-bootstrap.md) 交给 Agent，它会按主线安装并验证 `douyin`/`bilibili`/`kuaishou`/`xiaohongshu` 入口。

从 GitHub 安装单个 Skill：

```bash
npx skills add dreammis/social-auto-upload --skill douyin-upload
```

总入口：[social-auto-upload](./skills/social-auto-upload/SKILL.md)；各平台 Skill 在 [`skills/`](./skills/) 下，分发渠道见 [docs/skill-distribution.md](./docs/skill-distribution.md)。

## 文档

- [安装说明](./docs/install.md) · [更新说明](./docs/update.md) · [CLI 使用说明](./docs/CLI.md)
- [大鱼号视频](./docs/dayu.md) · [大鱼号文章](./docs/dayu-article.md) · [雪球长文](./docs/xueqiu.md) · [文章主题渲染](./docs/article.md)
- [MCP 服务](./docs/mcp.md) · [历史 Web 版本](./docs/legacy-web.md) · [文档站](https://sap-doc.nasdaddy.com/)

## 贡献

Fork → 建分支 → 提交 → Push → PR。提交前确认有权发布内容并同意按 [MIT License](./LICENSE) 发布；`skills/` 下按各自 `SKILL.md` 声明的许可证（当前产品 Skill 为 MIT-0）。新增/修改平台时同步更新能力表、平台 Skill 和分发目录。

## 致谢与许可证

Bilibili 上传能力基于 [biliup](https://github.com/biliup/biliup)。仓库主体采用 [MIT License](./LICENSE)，第三方组件按其各自许可证约束。
