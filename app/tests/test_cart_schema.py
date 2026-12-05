import unittest

from pydantic import ValidationError

from app.schemas.cart import ReplaceCartRequest


class SavedCartSchemaTests(unittest.TestCase):
    def test_round_trips_frontend_cart_item_shape(self) -> None:
        item = {
            "id": "meal:extra-cheese:less-sauce",
            "food": {
                "id": "meal",
                "restaurantId": "restaurant",
                "restaurantName": "Test Restaurant",
                "name": "Test Meal",
                "description": "A test meal",
                "category": "Main",
                "imageUrl": "https://example.test/meal.png",
                "price": 45000,
                "rating": 4.5,
                "modifierGroups": [],
            },
            "quantity": 2,
            "selectedOptions": [{"id": "extra-cheese", "name": "Cheese", "price": 5000}],
            "note": "Less sauce",
            "unitPrice": 50000,
        }

        payload = ReplaceCartRequest.model_validate({"items": [item]})
        restored = payload.items[0].model_dump(mode="json", by_alias=True)

        self.assertEqual(
            restored,
            {
                **item,
                "food": {**item["food"], "isPopular": False, "originalPrice": None},
            },
        )

    def test_rejects_invalid_quantity_and_oversized_cart(self) -> None:
        item = {
            "id": "meal",
            "food": {
                "id": "meal",
                "restaurantId": "restaurant",
                "name": "Test Meal",
                "description": "",
                "category": "Main",
                "imageUrl": "",
                "price": 45000,
                "rating": 4.5,
            },
            "quantity": 0,
            "note": "",
            "unitPrice": 45000,
        }

        with self.assertRaises(ValidationError):
            ReplaceCartRequest.model_validate({"items": [item]})
        with self.assertRaises(ValidationError):
            ReplaceCartRequest.model_validate({"items": [dict(item, quantity=1)] * 101})


if __name__ == "__main__":
    unittest.main()
