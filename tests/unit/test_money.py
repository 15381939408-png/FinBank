"""金额单元测试：隔离验证 Decimal 四位小数与 ROUND_HALF_UP 舍入规则。"""

from decimal import Decimal

import pytest

from finbank.services import money, serialize_money


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1", "1.0000"),
        ("1.23454", "1.2345"),
        ("1.23455", "1.2346"),
        ("0.0001", "0.0001"),
        ("999999.99999", "1000000.0000"),
    ],
)
def test_money_rounding(raw: str, expected: str) -> None:
    assert serialize_money(money(Decimal(raw))) == expected
