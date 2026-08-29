from pydantic import BaseModel

from actmind.tools.base import BaseTool, ToolContext
from actmind.tools.order.repository import MockOrderRepository
from actmind.tools.order.schemas import (
    LogisticsResult,
    OrderDetailResult,
    OrderIdArgs,
    RefundProgressResult,
)


class GetOrderDetailTool(BaseTool):
    name = "get_order_detail"
    description = "根据订单号查询商品名称、下单时间和当前订单状态"
    args_model = OrderIdArgs
    result_model = OrderDetailResult

    def __init__(self, repository: MockOrderRepository) -> None:
        self.repository = repository

    async def execute(self, context: ToolContext, arguments: BaseModel) -> BaseModel:
        args = OrderIdArgs.model_validate(arguments)
        order = self.repository.get(args.order_id)
        return OrderDetailResult(
            order_id=order.order_id,
            product_name=order.product_name,
            order_status=order.order_status,
            created_at=order.created_at,
        )


class GetLogisticsTool(BaseTool):
    name = "get_logistics"
    description = "根据订单号查询物流公司、运单号、最新位置和预计送达日期"
    args_model = OrderIdArgs
    result_model = LogisticsResult

    def __init__(self, repository: MockOrderRepository) -> None:
        self.repository = repository

    async def execute(self, context: ToolContext, arguments: BaseModel) -> BaseModel:
        args = OrderIdArgs.model_validate(arguments)
        order = self.repository.get(args.order_id)
        if not order.logistics:
            raise LookupError("ORDER_NOT_SHIPPED:订单尚未发货，暂无物流信息")
        return LogisticsResult(
            order_id=order.order_id,
            **order.logistics.model_dump(),
        )


class GetRefundProgressTool(BaseTool):
    name = "get_refund_progress"
    description = "根据订单号查询已提交退款的处理状态和预计完成时间"
    args_model = OrderIdArgs
    result_model = RefundProgressResult

    def __init__(self, repository: MockOrderRepository) -> None:
        self.repository = repository

    async def execute(self, context: ToolContext, arguments: BaseModel) -> BaseModel:
        args = OrderIdArgs.model_validate(arguments)
        order = self.repository.get(args.order_id)
        if not order.refund:
            raise LookupError("REFUND_NOT_FOUND:该订单没有退款记录")
        return RefundProgressResult(
            order_id=order.order_id,
            **order.refund.model_dump(),
        )
