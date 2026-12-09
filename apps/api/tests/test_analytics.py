import pytest
from fastapi import HTTPException

from nexus.analytics import candidate, retrieve, validate


def test_sales_query_policy() -> None:
    report = retrieve("Gross sales by categroy")
    assert report == ("gross sales", "category", "items")
    statement = candidate(*report)
    validate(statement)
    with pytest.raises(ValueError):
        validate(statement.replace("LIMIT 501", "LIMIT 502"))
    with pytest.raises(ValueError):
        validate("SELECT day FROM analytics.receipts")
    with pytest.raises(HTTPException):
        retrieve("Monthly gross sales for April only")
