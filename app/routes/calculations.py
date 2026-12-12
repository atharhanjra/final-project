"""
Calculation routes (BREAD) plus stats.

Every route needs a valid JWT, and users can only see and change their own
calculations.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.calculation_service import (
    create_calculation,
    delete_calculation,
    get_calculation,
    list_calculations,
    summarize_calculations,
    update_calculation,
)
from app.database import get_db
from app.models.user import User
from app.routes.users import get_current_user
from app.schemas.calculation import (
    CalculationCreate,
    CalculationRead,
    CalculationRequest,
    CalculationStats,
)

router = APIRouter(prefix="/calculations", tags=["calculations"])


def find_own_calculation(db: Session, calc_id: int, user: User):
    """
    Return the user's calculation, or stop with a 404 error.

    Another user's calculation is treated as "not found", so it isn't even
    revealed that it exists.
    """
    calculation = get_calculation(db, calc_id)
    if calculation is None or calculation.user_id != user.id:
        raise HTTPException(status_code=404, detail="Calculation not found")
    return calculation


@router.get("", response_model=List[CalculationRead])
def browse_calculations(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """Browse: return all of the logged-in user's calculations."""
    return list_calculations(db, current_user.id)


# Has to go above /{calc_id} or "stats" gets read as an id
@router.get("/stats", response_model=CalculationStats)
def calculation_stats(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """Stats: a summary of the logged-in user's calculations."""
    calculations = list_calculations(db, current_user.id)
    return summarize_calculations(calculations)


@router.get("/{calc_id}", response_model=CalculationRead)
def read_calculation(
    calc_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """Read: return one of the user's calculations by its id."""
    return find_own_calculation(db, calc_id, current_user)


@router.put("/{calc_id}", response_model=CalculationRead)
def edit_calculation(
    calc_id: int,
    calc_in: CalculationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Edit: change a calculation's numbers or type, and recompute the result."""
    calculation = find_own_calculation(db, calc_id, current_user)
    return update_calculation(db, calculation, calc_in)


@router.post("", response_model=CalculationRead, status_code=201)
def add_calculation(
    calc_in: CalculationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add: create a new calculation owned by the logged-in user."""
    # The owner always comes from the token, never from the request body
    data = CalculationCreate(a=calc_in.a, b=calc_in.b, type=calc_in.type, user_id=current_user.id)
    return create_calculation(db, data)


@router.delete("/{calc_id}", status_code=204)
def remove_calculation(
    calc_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """Delete: remove one of the user's calculations."""
    calculation = find_own_calculation(db, calc_id, current_user)
    delete_calculation(db, calculation)