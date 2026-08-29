# ActMind 智能客服

ActMind是一个基于LLM的多Agent智能客服项目。当前已完成M1核心功能和M2 Agent闭环，包含登录、会话、三级级联路由、三个Agent、DeepSeek/通义千问双模型适配、原生Tool Calling、订单模拟工具、AgentLoop熔断和SSE流式聊天界面。M1已完成400条独立数据的双模型路由评测和阈值冻结，但V1锁定测试仍有1条Pattern跨域误判，尚未标记为完整验收通过。

## 一键启动

确保项目根目录已经创建`.env`并填写API Key，然后双击`start.cmd`，或者在PowerShell执行：

```powershell
Set-Location 'D:\秋招\ActMind'
.\start.ps1
```

脚本会检查并启动前后端，按`Ctrl+C`可同时关闭两个服务。运行日志保存在`logs`目录。

## 当前功能

- 预置用户JWT登录
- SQLite会话与消息持久化
- Pattern → Embedding → LLM级联路由
- 通用问答、药品咨询、订单售后三个Agent
- DeepSeek与通义千问配置切换
- 阿里云`text-embedding-v4`
- React流式聊天页面
- ReAct风格AgentLoop与原生Tool Calling
- 订单详情、物流、退款进度三个模拟工具
- 最大步数、超时、Token、重复调用、连续失败与无效行动熔断
- Agent执行步骤Trace持久化与前端安全状态提示
- Mock模式无API Key本地运行

## M2订单工具演示

可使用以下固定模拟订单：

| 订单号 | 场景 |
|---|---|
| `AM20260001` | 已发货，可查询订单状态、物流位置和预计送达时间 |
| `AM20260002` | 已支付未发货，用于验证暂无物流的安全回答 |
| `AM20260003` | 退款处理中，可查询退款进度 |

推荐演示问题：

```text
订单 AM20260001 现在是什么状态，快递到哪里了，预计什么时候送到？
```

系统会依次调用`get_order_detail`和`get_logistics`，前端显示安全执行状态，最终回答只引用工具结果。

每轮对话返回的`trace_id`可用于查询Agent执行步骤：

```text
GET /api/v1/sessions/{session_id}/traces/{trace_id}/steps
```

## 后端启动

项目使用uv管理Python 3.12和依赖。

```powershell
Copy-Item .env.example .env
Set-Location backend
uv sync
uv run uvicorn actmind.main:app --reload
```

M1开发模式会在首次启动时自动创建SQLite表。Alembic迁移文件已保留用于后续数据库版本升级，不需要在已有开发数据库上重复执行初始迁移。

如需在全新数据库验证完整迁移链，可显式指定目标数据库：

```powershell
uv run alembic -x db_url=sqlite:///./data/migration_check.db upgrade head
```

默认Mock模式下演示账号：

```text
用户名：demo
密码：demo123456
```

正式使用前请在`.env`修改演示密码和JWT密钥。

API文档：`http://127.0.0.1:8000/docs`

## 前端启动

```powershell
Set-Location frontend
pnpm install
pnpm dev
```

访问：`http://localhost:5173`

## 切换模型

DeepSeek：

```dotenv
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-v4-flash
DEEPSEEK_API_KEY=your-key
```

通义千问：

```dotenv
LLM_PROVIDER=qwen
QWEN_MODEL=qwen-plus
DASHSCOPE_API_KEY=your-key
```

真实Embedding：

```dotenv
EMBEDDING_PROVIDER=aliyun
EMBEDDING_MODEL=text-embedding-v4
EMBEDDING_DIMENSIONS=1024
DASHSCOPE_API_KEY=your-key
```

## 测试

```powershell
Set-Location backend
uv run pytest
```

```powershell
Set-Location frontend
pnpm test
pnpm build
```

详细设计见[需求文档](docs/ActMind智能客服系统需求文档.md)与[M1实现方案](docs/M1基础框架实现方案.md)。

路由验收资料见[测试方案](docs/M1路由验收测试方案.md)与[测试结果](docs/M1路由验收测试结果.md)，版本化数据集和原始结果保存在`backend/evaluation`。
