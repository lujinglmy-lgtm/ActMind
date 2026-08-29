from pathlib import Path

from actmind.core.loaders import load_yaml
from actmind.tools.order.schemas import MockOrder, MockOrdersFile


class MockOrderRepository:
    def __init__(self, path: Path) -> None:
        rows = load_yaml(path, MockOrdersFile).orders
        self._orders = {row.order_id: row for row in rows}

    def get(self, order_id: str) -> MockOrder:
        order = self._orders.get(order_id)
        if not order:
            raise LookupError("ORDER_NOT_FOUND:订单不存在，请核对订单号")
        return order
