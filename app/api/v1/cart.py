from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.identity import User
from app.models.orders import SavedCustomerCart
from app.schemas.cart import ReplaceCartRequest, SavedCartResponse

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=SavedCartResponse)
def get_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedCartResponse:
    cart = db.get(SavedCustomerCart, current_user.id)
    return SavedCartResponse(items=cart.items if cart else [])


@router.put("", response_model=SavedCartResponse)
def replace_cart(
    payload: ReplaceCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedCartResponse:
    items = [item.model_dump(mode="json", by_alias=True) for item in payload.items]
    statement = insert(SavedCustomerCart).values(
        customer_id=current_user.id,
        items=items,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[SavedCustomerCart.customer_id],
        set_={"items": items, "updated_at": func.now()},
    )
    db.execute(statement)
    db.commit()
    return SavedCartResponse(items=payload.items)
