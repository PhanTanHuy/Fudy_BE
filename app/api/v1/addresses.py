from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.identity import Address, User
from app.schemas.addresses import AddressResponse, AddressWrite

router = APIRouter(prefix="/addresses", tags=["addresses"])


def _address_response(address: Address) -> AddressResponse:
    return AddressResponse(
        id=address.id,
        label=address.label,
        recipient_name=address.receiver_name,
        phone=address.receiver_phone,
        street=address.street,
        detail=address.detail,
        note=address.note or "",
        is_default=address.is_default,
    )


def _get_owned_address(db: Session, user_id: UUID, address_id: UUID) -> Address:
    address = db.scalar(
        select(Address).where(Address.id == address_id, Address.user_id == user_id)
    )
    if address is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy địa chỉ.")
    return address


def _ordered_addresses(db: Session, user_id: UUID) -> list[Address]:
    return list(
        db.scalars(
            select(Address)
            .where(Address.user_id == user_id)
            .order_by(Address.is_default.desc(), Address.created_at, Address.id)
        )
    )


@router.get("", response_model=list[AddressResponse])
def list_addresses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AddressResponse]:
    return [_address_response(address) for address in _ordered_addresses(db, current_user.id)]


@router.get("/{address_id}", response_model=AddressResponse)
def get_address(
    address_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AddressResponse:
    return _address_response(_get_owned_address(db, current_user.id, address_id))


@router.post("", response_model=AddressResponse, status_code=status.HTTP_201_CREATED)
def create_address(
    payload: AddressWrite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AddressResponse:
    has_default = db.scalar(
        select(Address.id)
        .where(Address.user_id == current_user.id, Address.is_default.is_(True))
        .limit(1)
    ) is not None
    is_default = not has_default
    if is_default:
        db.execute(
            update(Address)
            .where(Address.user_id == current_user.id)
            .values(is_default=False)
        )

    address = Address(
        user_id=current_user.id,
        label=payload.label,
        receiver_name=payload.recipient_name,
        receiver_phone=payload.phone,
        street=payload.street,
        detail=payload.detail,
        note=payload.note,
        is_default=is_default,
    )
    db.add(address)
    db.commit()
    db.refresh(address)
    return _address_response(address)


@router.put("/{address_id}", response_model=AddressResponse)
def update_address(
    address_id: UUID,
    payload: AddressWrite,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AddressResponse:
    address = _get_owned_address(db, current_user.id, address_id)
    address.label = payload.label
    address.receiver_name = payload.recipient_name
    address.receiver_phone = payload.phone
    address.street = payload.street
    address.detail = payload.detail
    address.note = payload.note
    db.commit()
    db.refresh(address)
    return _address_response(address)


@router.patch("/{address_id}/default", response_model=AddressResponse)
def set_default_address(
    address_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AddressResponse:
    address = _get_owned_address(db, current_user.id, address_id)
    db.execute(
        update(Address)
        .where(Address.user_id == current_user.id)
        .values(is_default=False)
    )
    address.is_default = True
    db.commit()
    db.refresh(address)
    return _address_response(address)


@router.delete("/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(
    address_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    address = _get_owned_address(db, current_user.id, address_id)
    was_default = address.is_default
    if was_default:
        address.is_default = False
        db.flush()
    db.delete(address)
    db.flush()

    if was_default:
        replacement = db.scalar(
            select(Address)
            .where(Address.user_id == current_user.id)
            .order_by(Address.created_at, Address.id)
            .limit(1)
        )
        if replacement is not None:
            replacement.is_default = True

    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
