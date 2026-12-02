from typing import Literal
from pydantic import BaseModel, Field


CategoryType = Literal[
    "Groceries",
    "Fuel",
    "Dining",
    "Hardware & Auto",
    "Utilities & Bills",
    "Software & Subscriptions",
    "Other",
]


class LineItem(BaseModel):
    description: str = Field(description="Item or service name as shown on the receipt")
    quantity: float = Field(default=1.0, description="Quantity purchased")
    unit_price: float | None = Field(default=None, description="Price per single unit if shown")
    total_price: float = Field(description="Total price for this line item including tax")
    vat_rate_percent: float | None = Field(
        default=None,
        description="VAT percentage if listed (e.g., 25.5, 14.0, 10.0, 0.0)",
    )


class Receipt(BaseModel):
    merchant_name: str = Field(description="Store, gas station, or company name")
    receipt_date: str = Field(description="Date of purchase in YYYY-MM-DD format")
    currency: str = Field(default="EUR", description="3-letter ISO currency code (e.g., EUR, USD)")
    category: CategoryType = Field(description="Best matching expense category")
    subtotal_excl_vat: float | None = Field(default=None, description="Net total before VAT if listed")
    vat_total: float | None = Field(default=None, description="Total VAT/tax amount if listed")
    grand_total: float = Field(description="Final amount paid including VAT")
    items: list[LineItem] = Field(default_factory=list, description="Individual purchased line items")