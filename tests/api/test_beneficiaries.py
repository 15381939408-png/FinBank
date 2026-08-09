"""收款人 API 测试：新增、查询、删除、重复数据与跨用户权限隔离。"""

from __future__ import annotations

import pytest


@pytest.fixture
def beneficiary_users(flows):  # type: ignore[no-untyped-def]
    return flows.onboard(("CNY",)), flows.onboard(("CNY",))


@pytest.mark.api
def test_add_and_list_beneficiary(beneficiary_users) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = beneficiary_users
    number = receiver.accounts["CNY"]["account_no"]
    created = sender.client.add_beneficiary(str(number), "Alice")
    assert created.status_code == 201
    assert created.json()["data"]["name"] == "Alice"
    assert sender.client.get("/api/v1/beneficiaries").json()["data"][0]["account_no"] == number


@pytest.mark.api
def test_duplicate_beneficiary_is_rejected(beneficiary_users) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = beneficiary_users
    number = str(receiver.accounts["CNY"]["account_no"])
    assert sender.client.add_beneficiary(number).status_code == 201
    response = sender.client.add_beneficiary(number)
    assert response.status_code == 409
    assert response.json()["code"] == "BENEFICIARY_EXISTS"


@pytest.mark.api
def test_own_account_cannot_be_beneficiary(flows) -> None:  # type: ignore[no-untyped-def]
    user = flows.onboard(("CNY",))
    response = user.client.add_beneficiary(str(user.accounts["CNY"]["account_no"]))
    assert response.status_code == 422
    assert response.json()["code"] == "OWN_ACCOUNT"


@pytest.mark.api
def test_unknown_account_cannot_be_beneficiary(authenticated_client) -> None:  # type: ignore[no-untyped-def]
    response = authenticated_client.add_beneficiary("8800000000000000")
    assert response.status_code == 404
    assert response.json()["code"] == "TARGET_NOT_FOUND"


@pytest.mark.api
def test_delete_beneficiary(beneficiary_users) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = beneficiary_users
    row = sender.client.add_beneficiary(str(receiver.accounts["CNY"]["account_no"])).json()["data"]
    assert sender.client.delete(f"/api/v1/beneficiaries/{row['id']}").status_code == 200
    assert sender.client.get("/api/v1/beneficiaries").json()["data"] == []


@pytest.mark.api
def test_delete_unknown_beneficiary(authenticated_client) -> None:  # type: ignore[no-untyped-def]
    response = authenticated_client.delete("/api/v1/beneficiaries/999999")
    assert response.status_code == 404


@pytest.mark.api
def test_beneficiaries_are_private(beneficiary_users, flows) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = beneficiary_users
    stranger = flows.onboard(("USD",))
    sender.client.add_beneficiary(str(receiver.accounts["CNY"]["account_no"]))
    assert stranger.client.get("/api/v1/beneficiaries").json()["data"] == []


@pytest.mark.api
def test_cannot_delete_another_users_beneficiary(beneficiary_users, flows) -> None:  # type: ignore[no-untyped-def]
    sender, receiver = beneficiary_users
    stranger = flows.onboard(("USD",))
    row = sender.client.add_beneficiary(str(receiver.accounts["CNY"]["account_no"])).json()["data"]
    assert stranger.client.delete(f"/api/v1/beneficiaries/{row['id']}").status_code == 404


@pytest.mark.api
@pytest.mark.parametrize(
    "payload",
    [
        {"account_no": "8800000000000000", "name": ""},
        {"account_no": "8800000000000000", "name": "x"},
        {"account_no": "8800000000000000", "name": "x" * 81},
        {"account_no": "short", "name": "Receiver"},
        {"account_no": "8" * 21, "name": "Receiver"},
        {"account_no": "8800000000000000"},
        {"name": "Receiver"},
        {},
    ],
)
def test_beneficiary_input_validation(authenticated_client, payload: dict[str, str]) -> None:  # type: ignore[no-untyped-def]
    response = authenticated_client.post("/api/v1/beneficiaries", json=payload)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
