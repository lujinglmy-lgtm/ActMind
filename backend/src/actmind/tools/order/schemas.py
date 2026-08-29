from datetime import date, datetime

from pydantic import BaseModel, Field


class OrderIdArgs(BaseModel):
    order_id: str = Field(pattern=r"^AM\d{8}$")


class LogisticsRecord(BaseModel):
    company: str
    tracking_no: str
    status: str
    latest_location: str
    estimated_delivery: date | None = None


class RefundRecord(BaseModel):
    refund_id: str
    status: str
    submitted_at: datetime
    expected_complete_at: datetime | None = None


class MockOrder(BaseModel):
    order_id: str
    product_name: str
    order_status: str
    created_at: datetime
    logistics: LogisticsRecord | None = None
    refund: RefundRecord | None = None


class MockOrdersFile(BaseModel):
    orders: list[MockOrder]


class OrderDetailResult(BaseModel):
    order_id: str
    product_name: str
    order_status: str
    created_at: datetime


class LogisticsResult(BaseModel):
    order_id: str
    company: str
    tracking_no: str
    status: str
    latest_location: str
    estimated_delivery: date | None = None


class RefundProgressResult(BaseModel):
    order_id: str
    refund_id: str
    status: str
    submitted_at: datetime
    expected_complete_at: datetime | None = None
