# 文澜 WenLan

> 从框架到成稿，每一步都可核对。

一个**多租户、可校验**的中文文稿写作助手：LangGraph 编排「搭框架 → 找素材 → 做校验」三个节点，React 提供接近日常 Agent 产品的写作工作台。没有模型密钥也能完整跑通。

[![CI](https://github.com/zengqile/wenlan-writer/actions/workflows/ci.yml/badge.svg)](https://github.com/zengqile/wenlan-writer/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-0f6b5c)](backend/requirements.txt)
[![React 19](https://img.shields.io/badge/react-19-365f91)](frontend/package.json)
[![License: MIT](https://img.shields.io/badge/license-MIT-a16207)](LICENSE)

![写作台](docs/screenshots/home.png)

## 为什么不是又一个「一键生成」

通用聊天模型能写出「像公文」的句子，但很难保证：文种对不对、结构全不全、数据有没有出处、结束语是否匹配、引用能不能回溯。文澜把写作拆成三个可以被检查的节点：

| 节点 | 做什么 | 产物 |
| --- | --- | --- |
| **01 搭框架** | 识别文种（8 类），按文种规范生成一级结构、受众、语气和字数约束 | 可执行提纲、每节检索词 |
| **02 找素材** | 当前租户内做 BM25 + 字符向量混合检索，按段落分配证据，组织初稿 | 带 `[n]` 引用的初稿、证据列表 |
| **03 做校验** | Python 规则脚本 + 模型逐条复述规则自测；必要时自动修订一次 | 分数、问题清单、规则自测、可导出成稿 |

## 快速开始

### 方式一：一条命令（推荐）

```powershell
# Windows PowerShell
.\start.ps1
```

```bash
# macOS / Linux
./start.sh
```

脚本会创建虚拟环境、安装依赖、构建前端，并在 <http://127.0.0.1:8000> 启动完整应用（FastAPI 同时托管构建后的 React）。首次启动会自动写入 3 个演示租户和 24 份示例材料。

### 方式二：前后端分离开发

```powershell
# 终端 1 · 后端
python -m venv .venv
.\.venv\Scripts\pip install -r backend\requirements.txt
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000

# 终端 2 · 前端
cd frontend
npm install
npm run dev
```

打开 <http://127.0.0.1:5173>。Vite 会把 `/api` 代理到 8000。

### 方式三：Docker Compose

```bash
docker compose up --build
# http://localhost:8080
```

## 配置模型（可选）

复制 `.env.example` 为 `.env`：

```dotenv
LLM_API_KEY=sk-...
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
OFFLINE_MODE=0
```

任何兼容 OpenAI Chat Completions 协议的服务都可以。未配置时使用**确定性本地引擎**：框架、成稿、规则评审全部可运行，界面会显示「离线演示引擎」。模型调用失败时也会自动降级，不会让整条写作链断掉。

## 功能

- **8 类文种**：通知、工作报告、讲话稿、工作总结、工作方案、请示、调研报告、新闻稿；每种都有独立结构、结束语与校验规则。
- **混合 RAG**：中文 bigram 的 BM25 + TF-IDF 余弦 + 关键词命中，三路加权；按章节分配证据，引用编号可回跳。
- **规则 + 模型双校验**：标题、结构、篇幅、占位内容、语体、引用编号、序号、结束语、主送对象、时限等 10 余项；模型逐条复述规则并评分，结果与成稿一起保存。
- **多租户隔离**：所有会话、消息、运行记录、文档、片段都带 `tenant_id`；SQL 查询与检索索引双重过滤；跨租户读取返回 404。
- **对话式写作**：SSE 实时推送节点状态，支持继续追问、重新生成、导出 Markdown / 纯文本。
- **素材库**：新增、检索、预览、删除；自动切片、关键词标注，立即参与下一次检索。
- **可离线运行**：SQLite + 本地检索 + 本地写作引擎，无外部服务依赖。

![写作过程](docs/screenshots/workspace.png)

## 架构

```mermaid
flowchart LR
    UI[React 工作台] -->|POST /api/chat/stream| API[FastAPI]
    API --> G[LangGraph]
    subgraph G[三节点写作图]
      F[framework<br/>文种与结构] --> M[materials<br/>混合检索与成稿]
      M --> V[validation<br/>规则脚本与模型自测]
    end
    F -.->|tenant_id| DB[(SQLite)]
    M -.->|tenant_id| DB
    V -.->|规则结果| API
    API -->|SSE: stage / final| UI
    DB --- T[tenants / conversations / messages / runs / documents / chunks]
```

更详细的设计见 [docs/architecture.md](docs/architecture.md)，接口见 [docs/api.md](docs/api.md)。

## 多租户说明

演示环境通过 `X-Tenant-Id` 选择写作空间，便于体验三套隔离数据。**生产环境应把租户身份放在可信网关之后**（SSO / OIDC / 反向代理注入），不要直接信任浏览器传入的 header。数据层的隔离已经落实：

- 每张业务表都有 `tenant_id`，外键级联删除；
- 会话、素材、运行记录的读取都带 `tenant_id = ?`；
- RAG 只加载当前租户的 chunks；
- 测试覆盖跨租户读取、文档隔离与对话隔离。

## 测试

```powershell
cd backend
..\.venv\Scripts\python -m pytest -q
```

当前覆盖：三节点图端到端、文种路由、规则命中、混合检索、租户隔离、SSE 聊天、Markdown 导出。前端以 `npm run build` 作为类型与构建检查。

还可以直接运行规则脚本：

```powershell
..\.venv\Scripts\python backend\scripts\validate_doc.py --file draft.md --genre notice --target 1200 --materials 8
```

## 目录

```
backend/
  app/
    graph/          # LangGraph 状态、三个节点、SSE 事件
    services/       # 混合检索、LLM 客户端、素材服务
    api/routes.py   # FastAPI 路由与 SSE
    genre.py        # 8 类文种规范
    rules.py        # Python 规则引擎 + 模型评审
    seed.py         # 演示租户与材料
  scripts/validate_doc.py
  tests/
frontend/
  src/components/   # Composer / Pipeline / DraftView / EvidencePanel
  src/pages/        # 写作台 / 对话 / 素材库 / 历史
docs/
  architecture.md
  api.md
  screenshots/
```

## 已知边界

- 演示租户身份是 header 级的，生产需要接入真实登录；
- 本地检索是中小规模（万级片段以内）的实现，更大规模应替换为 pgvector / Milvus；
- 模型规则自测仍是「辅助评审」，不能替代正式公文的人工核稿、合法性审查与保密审查；
- 自动修订最多一次，避免在事实层面反复改写。

## License

MIT © 2026 ZENG QILE
