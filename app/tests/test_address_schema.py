import unittest

from pydantic import ValidationError

from app.schemas.addresses import AddressResponse, AddressWrite


class AddressSchemaTests(unittest.TestCase):
    def test_normalizes_recipient_phone_and_serializes_frontend_fields(self) -> None:
        payload = AddressWrite.model_validate({
            "label": "Nhà riêng",
            "recipientName": "Nguyễn An",
            "phone": "090 123 4567",
            "street": "12 Đường A",
            "detail": "Phường 1, Quận 1, TP. Hồ Chí Minh",
            "note": "",
        })
        response = AddressResponse(
            id="9ef61ef8-e3c1-4f4a-a7e5-2d8425343bf3",
            label=payload.label,
            recipient_name=payload.recipient_name,
            phone=payload.phone,
            street=payload.street,
            detail=payload.detail,
            note=payload.note,
            is_default=True,
        )

        self.assertEqual(payload.phone, "+84901234567")
        self.assertEqual(
            response.model_dump(mode="json", by_alias=True)["recipientName"],
            "Nguyễn An",
        )
        self.assertTrue(response.model_dump(by_alias=True)["isDefault"])

    def test_rejects_invalid_vietnamese_phone_and_empty_address(self) -> None:
        with self.assertRaises(ValidationError):
            AddressWrite.model_validate({
                "label": "Nhà riêng",
                "recipientName": "Nguyễn An",
                "phone": "123456",
                "street": "12 Đường A",
                "detail": "Phường 1, Quận 1",
            })
        with self.assertRaises(ValidationError):
            AddressWrite.model_validate({
                "label": "Nhà riêng",
                "recipientName": "Nguyễn An",
                "phone": "0901234567",
                "street": " ",
                "detail": "Phường 1, Quận 1",
            })


if __name__ == "__main__":
    unittest.main()
