"""
Trips Router — CRUD для путешествий
ГОСТ Р ИСО/МЭК 27001-2012, A.9 — контроль доступа по ролям
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from typing import List
import logging

from database import get_db
from models.models import Trip, TripParticipant, User
from schemas.schemas import TripCreate, TripUpdate, TripResponse
from services.auth_service import get_current_user

router = APIRouter()
logger = logging.getLogger("wanderplan.trips")


def check_trip_access(trip: Trip, user: User, require_edit: bool = False) -> str:
    """Guard Clause — проверка прав доступа (ГОСТ Р ИСО/МЭК 27001-2012, A.9)"""
    if trip.owner_id == user.id:
        return "owner"
    participant = next((p for p in trip.participants if p.user_id == user.id), None)
    if not participant:
        raise HTTPException(status_code=403, detail="Нет доступа к этому путешествию")
    if require_edit and participant.role not in ("organizer",):
        raise HTTPException(status_code=403, detail="Требуется роль организатора или владельца")
    return participant.role


def load_trip(trip_id: str, db: Session) -> Trip:
    trip = db.query(Trip).options(
        joinedload(Trip.waypoints),
        joinedload(Trip.participants).joinedload(TripParticipant.user),
        joinedload(Trip.owner)
    ).filter(Trip.id == trip_id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Путешествие не найдено")
    return trip


@router.get("/", response_model=List[TripResponse])
def get_trips(
    archived: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Получить путешествия пользователя. archived=false — активные, archived=true — завершённые."""
    opts = [
        joinedload(Trip.waypoints),
        joinedload(Trip.participants).joinedload(TripParticipant.user),
        joinedload(Trip.owner)
    ]
    owned = db.query(Trip).filter(
        Trip.owner_id == current_user.id,
        Trip.is_archived == archived
    ).options(*opts).all()

    participant_trips = db.query(Trip).join(TripParticipant).filter(
        TripParticipant.user_id == current_user.id,
        Trip.is_archived == archived
    ).options(*opts).all()

    seen = {t.id for t in owned}
    return owned + [t for t in participant_trips if t.id not in seen]


@router.post("/", response_model=TripResponse, status_code=201)
def create_trip(
    data: TripCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    trip = Trip(
        name=data.name,
        description=data.description,
        start_date=data.start_date,
        end_date=data.end_date,
        travel_mode=data.travel_mode or "driving",
        owner_id=current_user.id
    )
    db.add(trip)
    db.commit()
    return load_trip(trip.id, db)


@router.get("/{trip_id}", response_model=TripResponse)
def get_trip(
    trip_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    trip = load_trip(trip_id, db)
    check_trip_access(trip, current_user)
    return trip


@router.put("/{trip_id}", response_model=TripResponse)
def update_trip(
    trip_id: str,
    data: TripUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    trip = load_trip(trip_id, db)
    check_trip_access(trip, current_user, require_edit=True)
    if data.name is not None:        trip.name = data.name
    if data.description is not None: trip.description = data.description
    if data.start_date is not None:  trip.start_date = data.start_date
    if data.end_date is not None:    trip.end_date = data.end_date
    if data.travel_mode is not None: trip.travel_mode = data.travel_mode
    db.commit()
    return load_trip(trip_id, db)


@router.delete("/{trip_id}", status_code=204)
def delete_trip(
    trip_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Путешествие не найдено")
    if trip.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Только владелец может удалить поездку")
    db.delete(trip)
    db.commit()


@router.post("/{trip_id}/archive", response_model=TripResponse)
def archive_trip(
    trip_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Завершить путешествие (только владелец). Видно всем участникам в архиве."""
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Путешествие не найдено")
    if trip.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Только владелец может завершить поездку")
    trip.is_archived = True
    db.commit()
    return load_trip(trip_id, db)


@router.post("/{trip_id}/unarchive", response_model=TripResponse)
def unarchive_trip(
    trip_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Восстановить завершённое путешествие (только владелец)."""
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Путешествие не найдено")
    if trip.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Только владелец может восстановить поездку")
    trip.is_archived = False
    db.commit()
    return load_trip(trip_id, db)
