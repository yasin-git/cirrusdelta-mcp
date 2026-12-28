"""Explicit export profiles. The server never guesses the currency or cost basis."""

from datetime import datetime, timedelta, timezone

FORMATS = {
    "focus": (
        "BillingPeriodStart",
        "BillingPeriodEnd",
        "BillingCurrency",
        "ServiceName",
        "ChargeCategory",
        "BilledCost",
    ),
    "aws": (
        "bill/BillingPeriodStartDate",
        "bill/BillingPeriodEndDate",
        "lineItem/CurrencyCode",
        "lineItem/ProductCode",
        "lineItem/LineItemType",
        "lineItem/UnblendedCost",
    ),
    "azure": (
        "billingPeriodStartDate",
        "billingPeriodEndDate",
        "billingCurrency",
        "ProductName",
        "chargeType",
        "costInBillingCurrency",
    ),
    "gcp": ("invoice_month", "currency", "service", "category", "amount"),
}
FORMATS["ce"] = FORMATS["focus"]
BASIS = {
    "ce": "AWS Cost Explorer UnblendedCost",
    "focus": "BilledCost",
    "aws": "CUR UnblendedCost",
    "azure": "MCA costInBillingCurrency before credits and taxes",
    "gcp": "Invoice month cost plus signed credits",
}


def next_month(start):
    try:
        return (start.replace(day=1) + timedelta(days=32)).replace(day=1)
    except OverflowError:
        raise ValueError("Next month is outside the supported UTC range") from None


def azure_date(text):
    fmt = "%m/%d/%Y" if "/" in text else "%Y-%m-%d"
    return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)


def normalize(source, fields):
    if source == "azure":
        start = azure_date(fields[0])
        # This profile accepts an inclusive date, unlike FOCUS's exclusive end.
        end = azure_date(fields[1]) + timedelta(days=1)
        if start.day != 1 or end != next_month(start):
            raise ValueError("Expected an inclusive Azure calendar month")
        return start.isoformat(), end.isoformat(), *fields[2:]
    if source == "gcp":
        if len(fields[0]) != 6 or not fields[0].isdigit():
            raise ValueError("Expected YYYYMM")
        start = datetime.strptime(fields[0], "%Y%m").replace(tzinfo=timezone.utc)
        return start.isoformat(), next_month(start).isoformat(), *fields[1:]
    return fields
