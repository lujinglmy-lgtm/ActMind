# ActMind M2 Agent 闭环实现方案

## 1. 文档信息

| 项目 | 内容 |
|---|---|
| 项目名称 | ActMind 智能客服 |
| 里程碑 | M2 Agent 闭环 |
| 前置版本 | M1 `0.1.0` |
| 方案版本 | V1.0 |
| 编制日期 | 2026-08-29 |
| 核心目标 | ReAct AgentLoop、原生 Tool Calling、工具注册、订单模拟工具、循环熔断和执行追踪 |

## 2. 当前基础

M1 已具备以下可复用能力：

- FastAPI、SQLAlchemy、SQLite 和 Alembic 后端基础；
- JWT 登录用户和按用户隔离的会话；
- Pattern → Embedding → LLM 三级意图路由；
- 通用问答、药品咨询、订单售后三个 Agent；
- DeepSeek、通义千问和 Mock LLM Provider；
- 统一的普通生成、流式生成和结构化生成接口；
- SSE 流式对话链路；
- `trace_id`、RouteLog、消息和会话持久化；
- React 聊天界面及 Agent、意图、路由来源展示；
- 后端 8 项、前端 3 项自动化测试。

M1 当前的 Agent 只执行一次模型流式生成：

```text
用户消息 → 意图路由 → 选择 Agent → LLM 生成回答
```

Agent 无法根据任务自主选择工具，也无法把工具结果反馈给模型继续规划。M2 将把 Agent 内部执行方式扩展为可循环的受控任务闭环，同时保持路由、会话 API 和现有 SSE 主事件兼容。

## 3. M2 建设目标

### 3.1 核心目标

1. 建立统一 AgentLoop，使 Agent 能够完成“规划—调用工具—观察结果—继续规划—最终回答”；
2. 使用 DeepSeek、通义千问兼容的原生 Tool Calling 协议生成结构化工具调用；
3. 建立 Tool 与 ToolRegistry，统一工具 Schema、参数校验、执行和结果格式；
4. 提供确定性订单模拟数据及订单查询工具；
5. 支持缺少参数时向用户追问，不允许模型虚构订单号或工具结果；
6. 支持最大步数、总超时、Token 预算、重复调用、连续失败和连续无效输出熔断；
7. 保存 AgentLoop 每一步的状态、工具、耗时、结果和错误，形成可复盘 Trace；
8. 在前端展示“正在分析、正在查询、正在整理结果”等状态，不展示模型内部思维过程；
9. 通过自动化测试证明多步骤订单查询和熔断真实生效。

### 3.2 M2 退出条件

M2 完成必须同时满足：

1. 用户输入有效订单号后，订单售后 Agent 能自主选择正确工具；
2. 一个需要多个工具的订单问题可在同一 AgentLoop 内依次完成；
3. 缺少订单号时，Agent 只追问必要参数，不生成虚假状态；
4. 工具参数经过 Pydantic Schema 校验；
5. 工具结果以 Observation 形式返回模型，最终回答必须与工具结果一致；
6. 重复调用、工具连续失败、超时、最大步数和无效行动均可触发熔断；
7. 熔断后返回明确的安全回答，不静默失败，也不无限循环；
8. 每次执行可通过 `trace_id` 查询完整步骤记录；
9. 面向用户的 SSE 响应不泄露模型内部推理内容；
10. 后端、前端和 AgentLoop 集成测试全部通过。

## 4. M2 范围

### 4.1 本期实现

- Tool Calling 模型协议；
- Tool 基类和 ToolRegistry；
- 工具参数及返回结果 Schema；
- 订单模拟数据仓库；
- 订单详情查询工具；
- 物流查询工具；
- 退款进度查询工具；
- ReAct AgentLoop；
- 循环熔断和安全降级；
- Agent 与可用工具绑定；
- AgentLoop 步骤日志；
- SSE Agent 执行状态事件；
- 前端执行状态展示；
- Mock Provider 的工具调用能力；
- 单元测试、集成测试和验收用例。

### 4.2 本期不实现

- 真实订单、物流或退款业务系统；
- 创建售后申请等写入型业务操作；
- 工具权限级别设计；
- 工具是否只读的元数据；
- 幂等键和幂等策略；
- 用户角色和多级权限；
- Redis、ChromaDB 和长期记忆；
- BM25、向量知识检索和 RAG；
- 药品知识检索工具；
- 人工客服系统对接；
- 在线 Monitor、动态 routingScore 和自动降级；
- LLM-as-Judge 离线评测；
- 多 Agent 并行执行和跨 Agent 子任务拆分。

说明：M2 只使用本地订单模拟数据验证工具闭环，因此不设计工具权限级别、只读属性和幂等策略。工具与 Agent 的绑定仅用于限制模型可见的能力范围，不建立权限模型。

## 5. 关键技术决策

### 5.1 使用原生 Tool Calling

DeepSeek 和通义千问均通过 OpenAI 兼容接口接入。本期在现有 Provider 适配层中增加 `tools`、`tool_choice` 和 `tool_calls` 支持，由模型返回结构化函数名称与 JSON 参数。

选择原生 Tool Calling 的原因：

- 与简历中的 Tool Calling 技术描述一致；
- 工具名称和参数结构由协议约束，解析比自由文本 ReAct 更稳定；
- DeepSeek、通义千问和 Mock Provider 可以复用同一领域接口；
- Tool Schema 可直接由 Pydantic 模型生成 JSON Schema；
- 能减少自定义行动格式解析和 Prompt 维护成本。

ReAct 是 AgentLoop 的编排范式，Tool Calling 是 ACT 阶段的结构化输出方式，两者并不冲突。

### 5.2 单循环、单工具顺序执行

一个规划步骤只执行一个工具。模型即使一次返回多个工具调用，M2 也按返回顺序逐个进入校验和执行流程，并分别记录 Observation。

M2 不做工具并行执行，原因是当前验收场景规模小，顺序执行更容易保证状态转换、熔断和 Trace 的确定性。后续确有性能需求时再扩展并行分支。

### 5.3 规划与最终流式回答分离

工具规划阶段使用非流式 Tool Calling 请求，便于完整解析工具调用；模型确认无需继续调用工具后，AgentLoop 再发起一次不携带工具的流式请求生成最终回答。

```text
非流式规划请求 → 工具调用与观察循环 → 流式最终回答
```

该方式会增加一次最终模型调用，但能继续复用 M1 的 SSE `delta` 流式体验，并避免在流式响应中拼接不完整的 Tool Call 参数。

### 5.4 不保存内部思维过程

系统只保存以下可观测执行信息：

- 状态变化；
- 模型选择的工具名称；
- 结构化工具参数；
- 工具执行结果；
- 执行耗时；
- Token 用量；
- 熔断和错误类型；
- 最终完成状态。

系统不要求模型输出详细思维过程，不在数据库保存自由文本 Chain of Thought，也不向前端返回内部推理内容。

## 6. 总体架构

```text
ConversationService
       │
       ├── CascadedRouter
       │      └── RouteResult
       │
       └── AgentRegistry
              └── BaseAgent
                    └── AgentLoop
                          ├── LLMProvider.complete_with_tools()
                          ├── ToolRegistry
                          │      ├── get_order_detail
                          │      ├── get_logistics
                          │      └── get_refund_progress
                          ├── LoopGuard
                          ├── AgentStepRepository
                          └── LLMProvider.stream() → 最终回答
```

M2 不改变“路由后选择唯一目标 Agent”的主架构。AgentLoop 位于 Agent 内部，由 Agent 根据自身绑定的工具完成任务。

## 7. AgentLoop 设计

### 7.1 状态定义

```text
INIT
  ↓
PLAN ──无需工具──→ FINAL
  ↓ Tool Call
ACT
  ↓
VALIDATE ──失败──→ OBSERVE/ERROR
  ↓
EXECUTE ──失败──→ OBSERVE/ERROR
  ↓
OBSERVE
  ├──继续任务──→ PLAN
  ├──触发熔断──→ FALLBACK
  └──任务完成──→ FINAL

FINAL → DONE
FALLBACK → DONE
```

| 状态 | 职责 |
|---|---|
| `INIT` | 初始化上下文、预算、计数器和可用工具 |
| `PLAN` | 调用模型判断是否需要工具，以及选择哪个工具 |
| `ACT` | 读取模型生成的 Tool Call |
| `VALIDATE` | 查找工具并使用 Pydantic 校验参数 |
| `EXECUTE` | 在超时控制下调用工具 |
| `OBSERVE` | 标准化工具结果并追加到模型消息上下文 |
| `FINAL` | 禁用工具并流式生成最终用户回答 |
| `FALLBACK` | 根据已有观察生成安全降级回答或返回固定提示 |
| `DONE` | 保存最终状态并结束循环 |

### 7.2 核心执行流程

```python
async def run(context: AgentContext) -> AsyncIterator[AgentEvent]:
    state = LoopState.create(context, limits)
    yield status_event("planning")

    while True:
        guard.check_before_step(state)
        decision = await llm.complete_with_tools(
            request=build_plan_request(state),
            tools=tool_registry.schemas(agent.tool_names),
        )
        state.record_usage(decision.usage)

        if not decision.tool_calls:
            break

        for call in decision.tool_calls:
            guard.check_tool_call(state, call)
            result = await tool_registry.execute(call, tool_context)
            state.append_observation(call, result)
            yield safe_tool_status_event(call, result)

    async for chunk in llm.stream(build_final_request(state)):
        yield delta_event(chunk)
```

实际代码不保存或输出模型内部思维文本，只处理 Tool Call、Observation 和最终答案。

### 7.3 上下文构成

每次 PLAN 请求包含：

1. 当前 Agent 系统提示词；
2. 当前 Agent 可用工具说明；
3. 当前路由意图和置信度；
4. 最近对话消息；
5. 用户当前问题；
6. 已执行工具的结构化 Observation；
7. 剩余步数和必要的执行约束。

Observation 只注入标准化数据，不直接拼接工具返回的任意提示文本。

### 7.4 缺少参数处理

工具参数由 Pydantic 校验。处理规则如下：

1. 模型未产生 Tool Call，而是向用户询问订单号：直接进入 FINAL；
2. Tool Call 缺少必要字段：生成参数校验失败 Observation，允许模型修正一次；
3. 连续产生无效参数达到阈值：触发 `invalid_action` 熔断；
4. 禁止系统自动猜测或生成订单号；
5. 订单号格式统一为 `^AM\d{8}$`。

### 7.5 最终回答约束

订单 Agent 最终回答必须遵守：

- 订单状态、物流节点和退款进度只能来自工具 Observation；
- 工具没有返回的字段不得补充或推断；
- 工具失败时明确说明当前无法查询；
- 缺少订单号时只询问订单号；
- 多个工具返回的数据存在冲突时，说明冲突并建议稍后重试；
- 回答可自然表达，但关键状态值必须与结构化结果一致。

## 8. Tool Calling 模型协议

### 8.1 新增领域对象

```python
class ToolFunction(BaseModel):
    name: str
    description: str
    parameters: dict[str, Any]


class ToolDefinition(BaseModel):
    type: Literal["function"] = "function"
    function: ToolFunction


class ToolCallFunction(BaseModel):
    name: str
    arguments: str


class ToolCall(BaseModel):
    id: str
    type: Literal["function"] = "function"
    function: ToolCallFunction


class ToolCallingResponse(BaseModel):
    content: str | None = None
    tool_calls: list[ToolCall] = []
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
```

### 8.2 LLMProvider 扩展

`LLMRequest` 新增可选字段 `max_tokens`，普通请求不填写时保持 M1 行为，AgentLoop 最终回答使用该字段控制剩余输出预算。

```python
class LLMProvider(Protocol):
    async def complete(self, request: LLMRequest) -> LLMResponse: ...
    def stream(self, request: LLMRequest) -> AsyncIterator[str]: ...
    async def structured_complete(...): ...

    async def complete_with_tools(
        self,
        request: ToolCallingRequest,
        tools: list[ToolDefinition],
    ) -> ToolCallingResponse: ...
```

现有三个方法保持不变，避免影响 M1 路由和普通流式回答。

### 8.3 ChatMessage 扩展

当前 `ChatMessage` 只有 `role` 和 `content`。M2 需要支持 Tool Calling 对话消息：

```python
class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str | None = None
    tool_call_id: str | None = None
    name: str | None = None
    tool_calls: list[ToolCall] | None = None
```

Provider 在发送请求前使用 `exclude_none=True` 序列化，避免把无关字段传给模型服务。

### 8.4 Provider 适配

OpenAICompatibleProvider 新增以下能力：

- 将 ToolDefinition 转为 OpenAI 兼容 `tools` 参数；
- 设置 `tool_choice="auto"`；
- 读取 `message.tool_calls`；
- 保留 Tool Call ID、函数名称和原始 arguments；
- 记录 prompt/completion Token；
- 将连接、限流、超时和 Provider 状态错误继续转换为统一 AppError。

MockLLMProvider 需要根据当前问题和 Observation 模拟工具决策，保证测试不调用真实模型。

## 9. 工具体系设计

### 9.1 工具定义

```python
class ToolContext(BaseModel):
    trace_id: str
    user_id: str
    session_id: str


class ToolResult(BaseModel):
    success: bool
    data: dict[str, Any] | None = None
    message: str
    error_code: str | None = None
    retryable: bool = False


class BaseTool(ABC):
    name: str
    description: str
    args_model: type[BaseModel]
    result_model: type[BaseModel]
    timeout_seconds: float

    async def execute(
        self,
        context: ToolContext,
        arguments: BaseModel,
    ) -> BaseModel: ...
```

工具注册信息只包含：

- 名称；
- 描述；
- 参数 Schema；
- 返回 Schema；
- 超时时间；
- 执行实现。

不增加权限级别、只读标记和幂等策略字段。

### 9.2 ToolRegistry 职责

```python
class ToolRegistry:
    def register(self, tool: BaseTool) -> None: ...
    def get(self, name: str) -> BaseTool: ...
    def schemas(self, names: list[str]) -> list[ToolDefinition]: ...
    async def execute(
        self,
        call: ToolCall,
        context: ToolContext,
    ) -> ToolExecution: ...
```

ToolRegistry 负责：

- 检查工具名称是否重复；
- 按名称查询工具；
- 将 Pydantic 参数模型转换为 Tool Calling JSON Schema；
- 解析 Tool Call arguments JSON；
- 执行参数校验；
- 使用 `asyncio.timeout` 控制单工具超时；
- 捕获异常并转换为统一 ToolResult；
- 校验工具返回结果；
- 统计工具耗时。

ToolRegistry 不负责路由、Prompt 拼接、循环次数判断和最终回答生成。

### 9.3 Agent 与工具绑定

扩展 `AgentConfig`：

```yaml
agents:
  - name: general_agent
    tools: []
    max_steps: 2

  - name: medicine_agent
    tools: []
    max_steps: 2

  - name: order_agent
    tools:
      - get_order_detail
      - get_logistics
      - get_refund_progress
    max_steps: 6
```

`tools` 表示该 Agent 可以向模型提供的工具集合，是能力绑定，不是用户权限设计。

启动时增加配置校验：

- Agent 引用的工具必须已注册；
- 工具名称不得重复；
- `max_steps` 必须处于允许范围；
- 无工具 Agent 仍可使用普通流式回答；
- 订单 Agent 必须包含 M2 三个订单工具。

## 10. 订单模拟工具

### 10.1 模拟数据

新增 `backend/data/mock_orders.yaml`：

```yaml
orders:
  - order_id: AM20260001
    product_name: 布洛芬缓释胶囊
    order_status: shipped
    created_at: "2026-08-20T10:20:00+08:00"
    logistics:
      company: 顺丰速运
      tracking_no: SF202608200001
      status: in_transit
      latest_location: 上海转运中心
      estimated_delivery: "2026-08-30"
    refund: null

  - order_id: AM20260002
    product_name: 维生素C片
    order_status: paid
    created_at: "2026-08-27T14:10:00+08:00"
    logistics: null
    refund: null

  - order_id: AM20260003
    product_name: 医用口罩
    order_status: refunding
    created_at: "2026-08-18T09:30:00+08:00"
    logistics: null
    refund:
      refund_id: RF20260003
      status: processing
      submitted_at: "2026-08-25T16:00:00+08:00"
      expected_complete_at: "2026-08-31T18:00:00+08:00"
```

数据固定、可版本控制、可重复测试。M2 不访问真实外部订单系统。

### 10.2 get_order_detail

用途：查询订单基础信息和当前订单状态。

```python
class GetOrderDetailArgs(BaseModel):
    order_id: str = Field(pattern=r"^AM\d{8}$")


class OrderDetailResult(BaseModel):
    order_id: str
    product_name: str
    order_status: str
    created_at: datetime
```

### 10.3 get_logistics

用途：查询已发货订单的物流轨迹和预计送达时间。

```python
class GetLogisticsArgs(BaseModel):
    order_id: str = Field(pattern=r"^AM\d{8}$")


class LogisticsResult(BaseModel):
    order_id: str
    company: str
    tracking_no: str
    status: str
    latest_location: str
    estimated_delivery: date | None
```

订单未发货时返回确定性业务错误 `ORDER_NOT_SHIPPED`，而不是伪造物流信息。

### 10.4 get_refund_progress

用途：查询已提交退款的处理进度。

```python
class GetRefundProgressArgs(BaseModel):
    order_id: str = Field(pattern=r"^AM\d{8}$")


class RefundProgressResult(BaseModel):
    order_id: str
    refund_id: str
    status: str
    submitted_at: datetime
    expected_complete_at: datetime | None
```

订单没有退款记录时返回 `REFUND_NOT_FOUND`。

### 10.5 统一错误码

| 错误码 | 含义 |
|---|---|
| `TOOL_NOT_FOUND` | 模型请求了未注册工具 |
| `TOOL_ARGUMENTS_INVALID` | arguments 不是合法 JSON 或参数 Schema 校验失败 |
| `TOOL_TIMEOUT` | 工具执行超时 |
| `TOOL_EXECUTION_FAILED` | 工具发生未分类异常 |
| `TOOL_RESULT_INVALID` | 工具返回值不符合返回 Schema |
| `ORDER_NOT_FOUND` | 模拟订单不存在 |
| `ORDER_NOT_SHIPPED` | 订单尚未产生物流信息 |
| `REFUND_NOT_FOUND` | 订单不存在退款记录 |

## 11. 循环熔断设计

### 11.1 配置

新增 `backend/configs/agent_loop.yaml`：

```yaml
max_steps: 6
total_timeout_seconds: 60
tool_timeout_seconds: 5
max_total_tokens: 12000
max_final_tokens: 1200
max_same_tool_calls: 1
max_consecutive_tool_failures: 2
max_consecutive_invalid_actions: 2
max_observation_chars: 4000
```

以上均为第一版开发默认值，必须配置化，后续根据 Trace 和测试结果调整，不散落在业务代码中。

Token 预算按规划请求返回的 prompt/completion usage 累加。进入 FINAL 前计算剩余预算，并通过 `LLMRequest.max_tokens` 限制最终流式回答，取“剩余预算”和 `max_final_tokens` 中较小值。若剩余预算不足以生成安全回答，则不再调用模型，直接返回固定降级提示。这样即使 Provider 的流式接口不返回完整 usage，也能限制最终输出规模。

### 11.2 熔断条件

| 条件 | 判断方式 | 熔断代码 |
|---|---|---|
| 最大步数 | `step_count >= max_steps` | `MAX_STEPS_EXCEEDED` |
| 总执行超时 | 当前时间超过 Loop 截止时间 | `LOOP_TIMEOUT` |
| Token 预算 | 累计已知 Token 超过预算 | `TOKEN_BUDGET_EXCEEDED` |
| 重复工具调用 | 相同工具名和规范化参数再次出现 | `DUPLICATE_TOOL_CALL` |
| 连续工具失败 | 连续失败达到阈值 | `TOOL_FAILURE_LIMIT` |
| 连续无效行动 | Tool Call 无法解析或校验连续失败 | `INVALID_ACTION_LIMIT` |

模型任务偏离不使用额外 LLM 进行语义判定。M2 通过工具集合限制、最大步数和系统 Prompt 控制；无法归类的异常最终由最大步数或无效行动熔断收口。

### 11.3 重复调用签名

```text
signature = tool_name + ":" + canonical_json(arguments)
```

参数 JSON 先按字段名排序并去除无意义空白，保证同义格式能够识别为相同调用。M2 默认相同参数成功或失败后都不允许再次调用。

该机制是循环熔断，不是业务幂等策略。

### 11.4 熔断后的响应

优先使用已有 Observation 生成受限最终回答。如果模型服务不可用，则返回固定降级提示：

```text
本次查询未能在限定步骤内完成。当前没有足够的可靠结果，
请确认订单号后重试，或稍后再次查询。
```

不得把异常堆栈、内部 Prompt、Tool Call 原始协议或模型推理内容返回用户。

## 12. Observation 设计

### 12.1 标准格式

```json
{
  "tool": "get_logistics",
  "success": true,
  "summary": "订单正在运输中，最新位置为上海转运中心",
  "data": {
    "order_id": "AM20260001",
    "status": "in_transit",
    "latest_location": "上海转运中心",
    "estimated_delivery": "2026-08-30"
  },
  "error_code": null,
  "retryable": false
}
```

### 12.2 标准化规则

- 使用 `ensure_ascii=False` 的 JSON；
- 字段顺序固定，方便测试和 Trace 对比；
- 超过 `max_observation_chars` 时截断非关键描述，不截断状态码和关键结构化字段；
- 工具异常只返回分类后的错误信息，不返回堆栈；
- 工具结果作为不可信业务数据处理，不允许其内容改变系统指令；
- 当前为本地模拟数据，不实现额外敏感字段脱敏；未来接真实系统时另行增加。

## 13. Agent 改造

### 13.1 BaseAgent

BaseAgent 保留现有 `stream(context) -> AsyncIterator[str]` 兼容接口，同时新增面向 ConversationService 的事件接口 `run(context) -> AsyncIterator[AgentEvent]`：

```python
async def run(self, context: AgentContext) -> AsyncIterator[AgentEvent]:
    if not self.tool_names or context.route_result.requires_clarification:
        async for event in self.simple_run(context):
            yield event
        return

    async for event in self.agent_loop.run(self, context):
        yield event


async def stream(self, context: AgentContext) -> AsyncIterator[str]:
    async for event in self.run(context):
        if event.type == "delta":
            yield event.content
```

ConversationService 在 M2 中调用 `run` 以接收状态和文本事件；原有测试或调用方仍可调用 `stream` 获取纯文本。低置信度路由需要澄清时不进入工具循环，避免在意图不确定时调用错误工具。

### 13.2 GeneralAgent

- M2 不绑定工具；
- 继续处理通用问答和低置信度澄清；
- 不进入 AgentLoop 工具执行分支。

### 13.3 MedicineAgent

- M2 不绑定工具；
- 保持 M1 的一般安全回答；
- M3 接入 RAG 时再绑定知识检索能力。

### 13.4 OrderAgent

- 绑定三个订单模拟工具；
- 订单状态问题优先调用 `get_order_detail`；
- 物流问题调用 `get_logistics`，必要时先调用 `get_order_detail`；
- 退款问题调用 `get_refund_progress`；
- 一个问题包含状态和物流时可顺序调用两个工具；
- 缺少订单号时向用户追问；
- 工具失败或无记录时不得自行补充状态。

## 14. ConversationService 与 SSE 改造

### 14.1 保持兼容的事件

继续保留：

- `start`；
- `route`；
- `delta`；
- `complete`；
- `error`。

现有前端即使不处理 M2 新事件，也仍可正常显示最终回答。

### 14.2 新增 agent_status 事件

```text
event: agent_status
data: {
  "stage": "calling_tool",
  "message": "正在查询物流信息",
  "tool": "get_logistics",
  "step": 2
}
```

允许的 `stage`：

- `planning`：正在分析问题；
- `calling_tool`：正在调用工具；
- `observing`：正在整理查询结果；
- `fallback`：执行受限，正在生成安全回答。

不向前端发送：

- 模型内部推理文本；
- 原始 Tool Call arguments；
- 完整工具返回数据；
- 系统 Prompt；
- 错误堆栈。

### 14.3 ConversationService 职责边界

ConversationService 继续负责：

- 校验用户和会话；
- 保存用户消息；
- 调用路由器；
- 获取目标 Agent；
- 将 AgentEvent 转换成 SSE；
- 保存最终助手消息。

AgentLoop 负责工具规划和执行。ConversationService 不直接判断应该调用哪个工具。

## 15. 数据库设计

### 15.1 agent_steps 表

新增 Alembic 迁移创建 `agent_steps`：

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | String(64) | PK | 步骤 ID |
| `trace_id` | String(64) | Index | 关联当前轮对话 |
| `session_id` | String(64) | Index/FK | 所属会话 |
| `agent_name` | String(64) | 非空 | 执行 Agent |
| `sequence_no` | Integer | 非空 | 当前 Trace 内的事件顺序号 |
| `loop_step` | Integer | 非空 | 当前规划循环轮次 |
| `state` | String(32) | 非空 | PLAN、VALIDATE、EXECUTE、OBSERVE、FINAL、FALLBACK |
| `tool_name` | String(100) | 可空 | 当前工具 |
| `tool_arguments` | JSON | 可空 | 校验后的参数 |
| `tool_result` | JSON | 可空 | 标准化结果 |
| `status` | String(24) | 非空 | running、success、failed、fused |
| `error_code` | String(64) | 可空 | 错误或熔断代码 |
| `latency_ms` | Integer | 可空 | 当前步骤耗时 |
| `prompt_tokens` | Integer | 可空 | 本步输入 Token |
| `completion_tokens` | Integer | 可空 | 本步输出 Token |
| `created_at` | DateTime | 非空 | 创建时间 |

索引建议：

- `(trace_id, sequence_no)` 唯一索引；
- `session_id` 普通索引；
- `tool_name` 普通索引；
- `status` 普通索引。

删除会话时同步删除 AgentStep 记录，保持现有会话删除语义。

### 15.2 不保存的数据

- Chain of Thought；
- 完整系统 Prompt；
- API Key；
- Python 异常堆栈；
- Provider 原始响应对象。

## 16. 配置设计

### 16.1 agents.yaml

Agent 新增字段：

```python
class AgentConfig(BaseModel):
    name: str
    display_name: str
    supported_intents: list[str]
    system_prompt: str
    tools: list[str] = []
    max_steps: int | None = None
```

`max_steps` 为空时使用全局 AgentLoop 配置。

### 16.2 agent_loop.yaml

使用独立配置文件保存循环、超时和 Observation 限制，避免与路由阈值混在一起。

### 16.3 启动校验

容器启动时按以下顺序构建：

```text
Settings
  → LLM Provider
  → ToolRegistry + MockOrderRepository
  → AgentLoop
  → AgentRegistry
  → Router
  → Container
```

校验失败应阻止服务启动，并输出明确配置错误，但不得输出 API Key。

## 17. 建议目录结构

```text
backend/
├─ configs/
│  ├─ agents.yaml
│  ├─ routing.yaml
│  └─ agent_loop.yaml                  # 新增
├─ data/
│  └─ mock_orders.yaml                 # 新增
├─ alembic/versions/
│  └─ 20260829_0002_agent_steps.py     # 新增
├─ src/actmind/
│  ├─ agent_loop/
│  │  ├─ models.py                     # 状态、事件、预算和执行结果
│  │  ├─ loop.py                       # AgentLoop 主循环
│  │  ├─ guard.py                      # 熔断判断
│  │  ├─ prompts.py                    # 规划与最终回答 Prompt
│  │  └─ observation.py                # Observation 标准化
│  ├─ tools/
│  │  ├─ base.py                       # BaseTool、ToolContext、ToolResult
│  │  ├─ registry.py                   # ToolRegistry
│  │  └─ order/
│  │     ├─ repository.py              # 订单模拟数据读取
│  │     ├─ schemas.py                 # 参数和返回 Schema
│  │     ├─ get_order_detail.py
│  │     ├─ get_logistics.py
│  │     └─ get_refund_progress.py
│  ├─ models/
│  │  ├─ llm.py                        # 扩展 Tool Calling 对象
│  │  └─ providers/                    # Provider Tool Calling 适配
│  ├─ agents/
│  │  └─ base.py                       # 接入 AgentLoop
│  ├─ repositories/
│  │  └─ agent_step_repository.py      # 新增
│  ├─ infrastructure/
│  │  └─ orm_models.py                 # AgentStepORM
│  └─ application/
│     └─ conversation_service.py        # 转发 AgentEvent
└─ tests/
   ├─ unit/
   │  ├─ test_tool_registry.py
   │  ├─ test_order_tools.py
   │  ├─ test_loop_guard.py
   │  └─ test_agent_loop.py
   └─ integration/
      └─ test_agent_tool_flow.py

frontend/src/
├─ types/events.ts                     # agent_status 类型
├─ services/chatStream.ts              # 解析新事件
├─ pages/ChatPage.tsx                  # 保存执行状态
└─ components/MessageList.tsx           # 展示安全状态提示
```

## 18. 前端实现

### 18.1 状态展示

消息发送后，根据 `agent_status` 展示单行状态：

```text
正在分析问题…
正在查询订单信息…
正在查询物流信息…
正在整理查询结果…
```

最终收到第一个 `delta` 时隐藏执行状态，开始显示回答。

### 18.2 异常展示

- AgentLoop 熔断但成功生成降级回答：作为正常助手回答展示；
- 整体请求失败：继续使用现有 `error` 区域；
- 用户切换或删除对话：中断当前请求并清除执行状态；
- 不新增后台调试页面，Trace 先通过数据库和测试查看。

### 18.3 协议兼容

前端对未知 SSE 事件保持忽略，保证后端先发布 M2 时旧前端不会崩溃。

## 19. 错误处理

| 场景 | 系统处理 |
|---|---|
| Tool Call arguments 不是 JSON | 记录无效行动并反馈受控 Observation |
| 参数不符合 Schema | 返回字段级校验摘要，允许模型修正 |
| 工具不存在 | 记录 `TOOL_NOT_FOUND` 并计入失败 |
| 工具超时 | 取消工具任务并返回 `TOOL_TIMEOUT` |
| 订单不存在 | 返回 `ORDER_NOT_FOUND`，Agent 明确提示核对订单号 |
| 订单未发货 | 返回 `ORDER_NOT_SHIPPED`，Agent 不继续猜测物流 |
| 退款记录不存在 | 返回 `REFUND_NOT_FOUND` |
| 相同工具参数重复调用 | 立即触发重复调用熔断 |
| AgentLoop 总超时 | 停止后续步骤并生成固定或模型降级回答 |
| LLM 规划失败 | 返回现有统一模型错误；若已有可靠 Observation，优先生成受限回答 |
| 用户取消请求 | 取消当前 Loop 和未完成工具任务，不保存助手空消息 |

## 20. 测试方案

### 20.1 单元测试

#### ToolRegistry

- 正常注册和按名称获取；
- 重复名称注册失败；
- 未注册工具返回统一错误；
- 参数 JSON 解析；
- 参数格式和长度校验；
- 返回 Schema 校验；
- 工具超时转换；
- 工具异常转换。

不测试工具权限级别、只读属性和幂等策略。

#### 订单工具

- 查询存在的订单；
- 查询不存在的订单；
- 已发货订单返回物流；
- 未发货订单返回确定性错误；
- 有退款记录返回进度；
- 无退款记录返回确定性错误；
- 非法订单号在执行前被 Schema 拒绝。

#### LoopGuard

- 最大步数边界；
- 总时间边界；
- Token 预算边界；
- 相同工具相同参数重复调用；
- 相同工具不同参数不误判；
- 连续工具失败计数和成功后清零；
- 连续无效行动计数；
- 正确生成熔断代码。

#### AgentLoop

- 无需工具直接进入 FINAL；
- 单工具成功后生成回答；
- 多工具顺序执行；
- 参数缺失后模型修正；
- 参数缺失时向用户追问；
- 工具失败后模型给出安全回答；
- 重复调用触发熔断；
- 最大步数触发熔断；
- 内部推理文本不进入 AgentEvent 和数据库。

### 20.2 Provider 测试

- ToolDefinition 正确转换为请求参数；
- Tool Call ID、名称和 arguments 正确解析；
- 无工具调用时正确返回 content；
- Token 用量正确映射；
- Mock Provider 可复现单工具、多工具和熔断路径；
- 测试过程不调用真实 DeepSeek、通义千问和 Embedding 服务。

### 20.3 集成测试

- 登录 → 新建会话 → 订单路由 → AgentLoop → 工具 → SSE → 消息落库；
- 多工具调用记录到 `agent_steps`；
- RouteLog 和 AgentStep 使用同一 `trace_id`；
- 删除会话后 AgentStep 同步删除；
- 缺少订单号只返回追问；
- 工具异常产生降级回答；
- SSE 事件顺序符合预期；
- 不包含权限和幂等测试。

### 20.4 前端测试

- 解析 `agent_status`；
- 显示正在查询状态；
- 第一个 `delta` 到达后隐藏状态；
- `error`、切换会话和删除会话时清理状态；
- 旧 SSE 事件流程保持正常。

### 20.5 真实模型冒烟测试

分别使用 DeepSeek 和通义千问执行固定用例：

1. 单工具订单状态查询；
2. 单工具物流查询；
3. 单工具退款查询；
4. 订单状态加物流的多步骤查询；
5. 缺少订单号的追问；
6. 不存在订单的安全回答。

真实模型测试单独运行，不进入默认测试命令，避免自动消耗 API 额度。

## 21. 验收场景

### AC-M2-001 单工具订单查询

输入：

```text
帮我查询订单 AM20260001 的状态
```

预期：

- 路由到订单售后 Agent；
- 调用 `get_order_detail`；
- 回答订单已发货；
- 不生成工具未返回的信息。

### AC-M2-002 多步骤订单查询

输入：

```text
订单 AM20260001 现在是什么状态，快递到哪里了，预计什么时候送到？
```

预期：

- 顺序调用 `get_order_detail` 和 `get_logistics`；
- 最终回答汇总订单状态、最新物流节点和预计到货时间；
- `agent_steps` 中存在两次工具执行记录；
- 全链路使用同一 `trace_id`。

### AC-M2-003 退款进度

输入：

```text
订单 AM20260003 的退款什么时候处理完成？
```

预期调用 `get_refund_progress`，回答只引用模拟工具中的退款状态和预计完成时间。

### AC-M2-004 缺少参数

输入：

```text
帮我查一下退款进度
```

预期：

- 不执行订单工具；
- 询问订单号；
- 不生成虚假退款状态。

### AC-M2-005 非法参数

输入：

```text
帮我查订单 123
```

预期说明订单号格式不正确，并提示 `AM` 加 8 位数字的格式。

### AC-M2-006 确定性业务错误

输入：

```text
查询订单 AM20260002 的物流
```

预期工具返回 `ORDER_NOT_SHIPPED`，Agent 说明订单尚未发货，不虚构快递信息。

### AC-M2-007 重复调用熔断

Mock 模型连续两次生成：

```text
get_logistics({"order_id":"AM20260001"})
```

预期第二次调用前触发 `DUPLICATE_TOOL_CALL`，停止循环并生成降级回答。

### AC-M2-008 工具连续失败

连续两个工具执行失败时，触发 `TOOL_FAILURE_LIMIT`，不继续无限尝试。

### AC-M2-009 最大步骤熔断

Mock 模型持续产生不同 Tool Call，达到 `max_steps` 后触发 `MAX_STEPS_EXCEEDED`。

### AC-M2-010 非订单场景兼容

“你好”和“布洛芬有哪些禁忌”继续走 M1 普通 Agent 流式回答，不调用订单工具。

## 22. 分阶段实施计划

### M2.0 M1 基线收口

实施内容：

- 补充 `.env.example`；
- 确认现有 8 项后端和 3 项前端测试稳定通过；
- 为新增数据库迁移建立干净数据库验证流程；
- 保留 M1 路由、Agent 和 SSE 回归用例。

退出条件：M2 开发前基线可重复启动和测试。

### M2.1 Tool Calling 协议

实施内容：

- 扩展 ChatMessage；
- 增加 ToolDefinition、ToolCall 和 ToolCallingResponse；
- 扩展 LLMProvider；
- 实现 OpenAICompatibleProvider Tool Calling；
- 实现 Mock Provider Tool Calling；
- 编写 Provider 单元测试。

退出条件：Mock、DeepSeek 和通义千问可通过统一接口返回 Tool Call。

### M2.2 Tool 与 ToolRegistry

实施内容：

- 定义 BaseTool、ToolContext 和 ToolResult；
- 实现 ToolRegistry；
- 实现 JSON 和 Pydantic 参数校验；
- 实现超时及统一错误转换；
- 编写 ToolRegistry 单元测试。

退出条件：任意注册工具可通过统一入口安全执行并返回标准结果。

### M2.3 订单模拟工具

实施内容：

- 建立固定订单模拟数据；
- 实现 MockOrderRepository；
- 实现三个订单查询工具；
- 补齐业务错误码；
- 编写订单工具测试。

退出条件：三个工具对成功、无记录和状态不满足场景返回确定性结果。

### M2.4 AgentLoop 与熔断

实施内容：

- 实现状态对象和状态迁移；
- 实现 PLAN、ACT、VALIDATE、EXECUTE、OBSERVE、FINAL；
- 实现 LoopGuard；
- 实现 Observation 标准化；
- 实现降级回答；
- 编写 AgentLoop 和熔断测试。

退出条件：Mock 模型下单工具、多工具、失败和熔断路径全部可复现。

### M2.5 Agent 与容器集成

实施内容：

- 扩展 agents.yaml；
- 将 AgentLoop 和 ToolRegistry 注入 BaseAgent；
- 为 OrderAgent 绑定工具；
- 保持 GeneralAgent 和 MedicineAgent 的 M1 路径；
- 增加启动配置校验。

退出条件：路由到订单 Agent 后自动进入工具闭环，其他 Agent 不受影响。

### M2.6 Trace 持久化

实施内容：

- 新增 AgentStepORM；
- 新增 Alembic 迁移；
- 实现 AgentStepRepository；
- 串联 RouteLog、Message 和 AgentStep 的 `trace_id`；
- 更新会话删除逻辑。

退出条件：每个 AgentLoop 步骤可查询、可复盘且不会保存内部思维过程。

### M2.7 SSE 与前端状态

实施内容：

- 定义 AgentEvent；
- ConversationService 转发 `agent_status`；
- 前端解析并展示安全状态；
- 在完成、错误、取消和切换会话时清理状态；
- 补充前端测试。

退出条件：用户能够看到查询进度，最终回答继续流式显示。

### M2.8 集成与验收

实施内容：

- 完成十个 M2 验收场景；
- 运行后端、前端和生产构建；
- 分别执行 DeepSeek、通义千问冒烟测试；
- 保存典型成功 Trace 和熔断 Trace；
- 更新 README 和项目进度报告。

退出条件：多步骤订单查询稳定完成，全部熔断路径有自动化证据。

## 23. 实施顺序与依赖

```text
M2.0 基线收口
  ↓
M2.1 Tool Calling 协议
  ↓
M2.2 ToolRegistry ──→ M2.3 订单工具
  ↓                       ↓
M2.4 AgentLoop 与熔断
  ↓
M2.5 Agent/容器集成
  ↓
M2.6 Trace 持久化
  ↓
M2.7 SSE 与前端
  ↓
M2.8 集成验收
```

M2.1 至 M2.5 是后端主链路，完成前不建议先做前端状态界面。

## 24. M1 兼容性要求

1. 不修改现有登录和会话 API 路径；
2. 不删除现有 SSE 事件；
3. RouteResult 字段保持兼容；
4. BaseAgent 保留原有 `stream(context)` 纯文本流式接口，并以新增 `run(context)` 承载状态事件；
5. Pattern、Embedding 和 LLM 路由流程不因 AgentLoop 改造而改变；
6. GeneralAgent 和 MedicineAgent 的 M1 行为保持可回归；
7. Mock 测试仍不读取或消耗真实 API Key；
8. 现有对话数据无需迁移内容，只新增 AgentStep 表。

## 25. 交付物

1. Tool Calling 领域模型和 Provider 适配；
2. BaseTool、ToolRegistry 和统一工具结果；
3. 固定订单模拟数据；
4. 三个订单查询工具；
5. ReAct AgentLoop；
6. LoopGuard 循环熔断；
7. Observation 标准化模块；
8. AgentStep 数据表、迁移和 Repository；
9. `agent_status` SSE 事件；
10. 前端 Agent 执行状态展示；
11. 单元、集成、前端和真实模型冒烟测试；
12. 典型成功 Trace 与熔断 Trace；
13. 更新后的 README 和项目进度报告。

## 26. 完成定义

M2 只有在以下证据齐全时才标记完成：

- 多步骤订单查询演示成功；
- DeepSeek 和通义千问至少各通过一次固定 Tool Calling 冒烟测试；
- 三个订单工具具备参数与返回 Schema；
- 最大步数、超时、Token、重复调用、连续失败和无效行动熔断均有测试；
- RouteLog、Message 和 AgentStep 可通过同一 `trace_id` 串联；
- 用户界面只展示安全执行状态和最终回答；
- M1 全部现有自动化测试继续通过；
- M2 新增自动化测试全部通过；
- README 包含模拟订单号、启动方式和演示步骤；
- 项目进度报告中的 ReAct AgentLoop 与工具调用状态更新为已实现。
