# 架构说明

## 1. 总体形态

文澜是一个单体仓库里的前后端分离应用：

- **后端**：FastAPI + LangGraph + SQLite。负责租户校验、会话存储、写作图编排、SSE 推送、素材入库与导出。
- **前端**：React 19 + Vite + TypeScript。负责写作台、对话工作区、素材库与历史记录。
- **部署**：开发时 Vite 代理 `/api`；生产时 FastAPI 托管 `frontend/dist`，或用 Nginx + Docker Compose。

```mermaid
flowchart TB
    subgraph Browser
      R[React SPA]
    end
    subgraph Server
      A[FastAPI]
      L[LangGraph StateGraph]
      Q[(SQLite)]
      X[LLM Client / local composer]
    end
    R -->|X-Tenant-Id + JSON| A
    A -->|SSE| R
    A --> L
    L --> X
    A --> Q
    L --> Q
```

## 2. 写作图

`backend/app/graph/builder.py` 定义了一个线性 `StateGraph`：

```mermaid
stateDiagram-v2
    [*] --> framework
    framework --> materials
    materials --> validation
    validation --> [*]
```

### State

`WritingState` 在各节点间传递：

| 字段 | 说明 |
| --- | --- |
| `tenant_id` / `tenant_name` | 租户边界与提示词上下文 |
| `topic` / `genre` / `tone` / `length` / `use_materials` | 用户请求 |
| `framework` | 文种、标题、受众、一级结构、每节检索词、约束 |
| `gather` | 素材列表、检索词、命中关键词、检索引擎 |
| `draft` | 初稿 |
| `validation` | 规则结果、模型自测、分数、修订后正文 |
| `final_text` | 最终成稿 |

### 节点

**framework**

1. 用户指定文种则直接使用；`auto` 时走可解释的关键词/正则路由（`genre.py`）。
2. 从 `GenreSpec` 取出结构、语气、受众、结束语和默认篇幅。
3. 有模型时让模型在固定骨架上细化标题、要点和检索词，并做字段级校验；失败自动回退到本地框架。
4. 产出 `sections[]`，每节带 1–3 条 `queries`，供检索节点逐节召回。

**materials**

1. 对每一节，以 `topic + section.queries` 调用混合检索，取 top 3；去重后最多 12 条。
2. 每条素材带自增 `citation`，并按 section 分配。
3. 有模型时按「只能使用给定素材、句末标注 `[n]`」生成初稿；否则使用确定性 composer：按章节把检索到的原句清洗、拼接，再补上行动句和结束语。
4. 所有引用编号都来自本次检索结果，校验节点可以反查。

**validation**

1. 先做安全修复（补结束语、压缩空行），再跑 `rules.py`。
2. 有阻断问题时，有模型则请求一次定向修订；只有修订后通过项更多、错误更少才接受。
3. 模型逐条阅读规则，输出 `rule_checks` 与问题清单；确定性规则占 68%，模型评分占 32%。
4. 最终分 ≥ 72 且没有阻断错误才 `passed=true`。

## 3. 混合检索

`backend/app/services/rag.py` 不依赖向量数据库，适合演示和中小规模知识库：

- **BM25**：中文按 bigram 切分，`k1=1.5, b=0.75`，标题权重加倍；
- **TF-IDF 余弦**：同一 bigram 词表，sublinear tf；
- **关键词命中率**：领域词典（一网通办、数据共享、人工智能等）优先；
- 融合分数：`0.45 * bm25_norm + 0.40 * cosine + 0.15 * keyword_ratio`；
- 除全局融合外，每个 query 额外取 top 2 做局部分数，避免长 query 淹没章节特定证据；
- 所有查询以 `tenant_id` 过滤 chunks，跨租户不可见。

素材入库时按段落/句子切分（默认 420 字），每段写入标题、关键词、序号。检索层不缓存全局索引，保证新素材立即可用；规模增大后可替换为 pgvector，接口不变。

## 4. SSE 协议

`POST /api/chat/stream` 返回 `text/event-stream`：

```
event: meta      → run_id, conversation_id, user_message
event: stage     → node, status=running/done/warning, summary, elapsed_ms
event: final     → message, conversation, framework, materials, validation, trace
event: error     → message
event: done      → ok
: ping           → 15s 心跳
```

LangGraph 在 worker thread 中同步执行；节点通过 `StageEmitter` 把事件用 `loop.call_soon_threadsafe` 投递到事件循环，API 从 `asyncio.Queue` 读取并转成 SSE。这样不需要把同步节点改造成异步，也能安全地推送进度。

## 5. 数据模型

```
tenants 1─n conversations 1─n messages
                 └─n runs
tenants 1─n documents 1─n chunks
```

关键约束：

- 所有业务表 `tenant_id` 外键 + 级联删除；
- `conversations`、`documents` 的查询强制带租户条件；
- `runs.result_json` 保存完整的框架、素材、校验与 trace，导出和回看都读这一份；
- SQLite 开启 WAL 与 foreign_keys，单文件便于本地演示；生产可平滑替换 PostgreSQL。

## 6. 失败与降级

| 场景 | 行为 |
| --- | --- |
| 无 `LLM_API_KEY` | 全程本地引擎，界面标记「离线演示引擎」 |
| 模型超时/429/5xx | 重试 1 次，仍失败则回退本地框架/成稿，`degraded=true` 并通过 SSE `warning` 提示 |
| 模型框架 JSON 不完整 | 逐字段合并，缺失字段回退到文种规范 |
| 校验不通过 | 有模型时定向修订一次；否则保留问题清单，前端展示，不伪装通过 |
| 检索无结果 | 继续成稿，跳过引用校验并在 UI 说明 |
| 客户端断开 | 生成器取消；已完成的结果已落库（若在 final 前断开则 run 保持 running，可在后续版本增加恢复任务） |

## 7. 取舍

- **为什么是三个节点**：把「写什么」「依据什么」「是否合格」拆开，问题定位清楚；更多节点会让演示链路变长，收益有限。
- **为什么不用向量数据库**：本地 bigram + TF-IDF 在万级片段内足够，零服务依赖，便于一键跑通；接口已按 `search(tenant, queries)` 抽象。
- **为什么保留 SQLite**：多租户隔离逻辑与数据库无关，SQLite 让 clone 后立即运行；生产替换只需改 `db.py`。
- **为什么校验不直接自动改到满分**：自动修订可能改变事实，系统只做一次定向修复，剩余问题交给人。
