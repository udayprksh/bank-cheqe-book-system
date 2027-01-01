"""Account numbers are refused in free text; ordinary numbers are not."""

import pytest

from app.api import free_text
from tests.test_branch_requests import URL, branch1, payload  # noqa: F401


@pytest.mark.parametrize("text", ["1112345678901", "A/c 1112 3456 7890", "ref 123456789"])
def test_long_numbers_are_refused(text):
    with pytest.raises(ValueError, match=free_text.MESSAGE):
        free_text.check(text)


@pytest.mark.parametrize(
    "text",
    ["Serials 101-125, 126-150", "Call on 2027-01-01", "CBR-2027-000001", "9 sheets", None],
)
def test_ordinary_text_passes(text):
    assert free_text.check(text) == text


@pytest.mark.parametrize(
    "fields",
    [
        {"remarks": "account 1112345678901"},
        {"authorization_reference": "1112 3456 78901"},
        {"customer_name": "Test 1112345678901"},
        {"account_number": "123456", "remarks": "number 12-34-56"},
    ],
)
def test_a_request_with_an_account_number_in_free_text_is_refused(branch1, fields):  # noqa: F811
    response = branch1.post(URL, json=payload(**fields))

    assert response.status_code == 422
    assert response.json()["error"]["message"] == free_text.MESSAGE
    assert "1112345678901" not in response.text
    assert branch1.get(URL).json() == []
