import pytest
from pydantic import ValidationError

from schemas import AddWishlistItem


@pytest.mark.parametrize(
    "product_id",
    [0, -1, "abc", 1.5, True],
)
def test_invalid_product_id_is_rejected(product_id):
    with pytest.raises(ValidationError):
        AddWishlistItem(product_id=product_id)


def test_positive_product_id_is_accepted():
    item = AddWishlistItem(product_id=10)

    assert item.product_id == 10