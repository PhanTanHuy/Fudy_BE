from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


CartText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
CartId = Annotated[str, StringConstraints(min_length=1, max_length=1200)]
CartPrice = Annotated[float, Field(ge=0, le=100_000_000, allow_inf_nan=False)]


class CartModifierOptionSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: CartId
    name: CartText
    price: CartPrice


class CartModifierGroupSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: CartId
    name: CartText
    required: bool
    options: list[CartModifierOptionSnapshot] = Field(max_length=100)


class CartFoodSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: CartId
    restaurant_id: CartId = Field(alias="restaurantId")
    restaurant_name: str | None = Field(default=None, alias="restaurantName", max_length=255)
    name: CartText
    description: str = Field(max_length=4000)
    category: CartText
    image_url: str = Field(alias="imageUrl", max_length=2048)
    price: CartPrice
    original_price: CartPrice | None = Field(default=None, alias="originalPrice")
    rating: Annotated[float, Field(ge=0, le=5, allow_inf_nan=False)]
    is_popular: bool = Field(default=False, alias="isPopular")
    modifier_groups: list[CartModifierGroupSnapshot] = Field(
        default_factory=list, alias="modifierGroups", max_length=50
    )


class CartItemSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: CartId
    food: CartFoodSnapshot
    quantity: Annotated[int, Field(ge=1, le=99)]
    selected_options: list[CartModifierOptionSnapshot] = Field(
        default_factory=list, alias="selectedOptions", max_length=100
    )
    note: str = Field(max_length=500)
    unit_price: CartPrice = Field(alias="unitPrice")


class SavedCartResponse(BaseModel):
    items: list[CartItemSnapshot] = Field(max_length=100)


class ReplaceCartRequest(SavedCartResponse):
    pass
