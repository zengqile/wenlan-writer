# API

Base URL：`http://127.0.0.1:8000`。除 `/api/health`、`/api/meta`、`/api/tenants` 外，所有接口都需要：

```http
X-Tenant-Id: beichen
```

演示租户：`beichen`（北辰政务）、`hangyuan`（航远教务）、`yunlan`（云岚品牌）。

## 元信息

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 |
| GET | `/api/meta` | 文种、语气、篇幅、引擎状态、流水线定义 |
| GET | `/api/tenants` | 租户列表与统计 |
| GET | `/api/overview` | 当前租户概览：统计、最近对话、最近素材 |

## 写作

### POST `/api/chat/stream`

请求：

```json
{
  "conversation_id": null,
  "content": "推进政务服务“一网通办”提质增效，2027年一季度前完成窗口整合与数据共享",
  "genre": "notice",
  "tone": "庄重规范",
  "length": 1200,
  "use_materials": true
}
```

- `genre` 可为 `auto` 或 8 个文种 key；
- 不传 `conversation_id` 时自动创建会话；
- 响应为 `text/event-stream`，事件顺序：`meta → stage×N → final → done`；
- 前端用 `fetch` + `ReadableStream` 消费，不能用原生 `EventSource`（它不支持 POST）。

`final` 事件核心字段：

```json
{
  "run_id": "run_xxx",
  "conversation": { "id": "conv_xxx", "title": "关于……的通知", "genre": "notice" },
  "message": { "id": "msg_xxx", "role": "assistant", "content": "……", "meta": {} },
  "framework": { "sections": [] },
  "materials": [{ "citation": 1, "title": "……", "snippet": "……" }],
  "validation": { "score": 92, "passed": true, "checks": [] }
}
```

### 会话与运行

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/conversations` | 当前租户会话列表 |
| GET | `/api/conversations/{id}` | 会话与全部消息（含 meta） |
| DELETE | `/api/conversations/{id}` | 删除会话、消息、运行记录 |
| GET | `/api/runs/{run_id}` | 单次运行的请求与完整结果 |
| GET | `/api/runs/{run_id}/export?format=md\|txt` | 导出成稿 |

## 素材

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/documents?q=` | 当前租户素材，支持标题/正文/标签搜索 |
| GET | `/api/documents/{id}` | 素材详情 |
| POST | `/api/documents` | 新增素材并切片 |
| DELETE | `/api/documents/{id}` | 删除素材及其 chunks |
| GET | `/api/search?q=&top_k=` | 混合检索预览 |
| POST | `/api/search` | 同上，body：`{"query":"...","top_k":6}` |

新增素材：

```json
{
  "title": "北辰区2027年数字政府建设工作要点",
  "content": "……",
  "genre": "plan",
  "tags": ["数字政府", "一网通办"]
}
```

## 错误

| 状态码 | 场景 |
| --- | --- |
| 404 | 租户不存在；会话/素材/运行记录不存在或属于其他租户 |
| 422 | 参数校验失败、文种不支持、素材内容过短 |
| 500 | 未捕获的服务端错误（SSE 场景会转为 `error` 事件） |

## curl 示例

```bash
curl -N http://127.0.0.1:8000/api/chat/stream \
  -H "Content-Type: application/json" \
  -H "X-Tenant-Id: beichen" \
  -d '{"content":"写一份推进一网通办提质增效的通知","genre":"notice","length":1000,"use_materials":true}'
```
