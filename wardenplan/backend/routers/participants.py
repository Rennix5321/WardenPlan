"""Participants Router"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List

from database import get_db
from models.models import Trip, TripParticipant, User
from schemas.schemas import InviteRequest, ParticipantResponse
from services.auth_service import get_current_user
from services.email_service import send_invitation_email
from routers.trips import check_trip_access

router = APIRouter()


@router.get("/", response_model=List[ParticipantResponse])
def get_participants(trip_id: str, db: Session = Depends(get_db),
                     current_user: User = Depends(get_current_user)):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    check_trip_access(trip, current_user)
    return trip.participants


@router.post("/invite", response_model=dict, status_code=201)
async def invite_participant(
    trip_id: str, data: InviteRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    check_trip_access(trip, current_user, require_edit=True)

    if data.email == current_user.email:
        raise HTTPException(400, "Нельзя пригласить самого себя")

    invited_user = db.query(User).filter(User.email == data.email).first()
    if invited_user:
        if invited_user.id == trip.owner_id:
            raise HTTPException(400, "Этот пользователь уже является владельцем")
        existing = db.query(TripParticipant).filter(
            TripParticipant.trip_id == trip_id,
            TripParticipant.user_id == invited_user.id
        ).first()
        if existing:
            raise HTTPException(400, "Пользователь уже приглашён")
        participant = TripParticipant(trip_id=trip_id, user_id=invited_user.id, role=data.role)
        db.add(participant)
        db.commit()

    background_tasks.add_task(
        send_invitation_email,
        to_email=data.email,
        trip_name=trip.name,
        inviter_name=current_user.name,
        role=data.role,
        trip_id=trip_id
    )

    return {"message": "Приглашение отправлено", "user_found": invited_user is not None}


@router.put("/{user_id}/role", response_model=ParticipantResponse)
def change_role(trip_id: str, user_id: str, role: str,
                db: Session = Depends(get_db),
                current_user: User = Depends(get_current_user)):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    if trip.owner_id != current_user.id:
        raise HTTPException(403, "Только владелец может менять роли")
    if role not in ("organizer", "member"):
        raise HTTPException(400, "Допустимые роли: organizer, member")

    p = db.query(TripParticipant).filter(
        TripParticipant.trip_id == trip_id, TripParticipant.user_id == user_id
    ).first()
    if not p: raise HTTPException(404, "Участник не найден")
    p.role = role
    db.commit()
    db.refresh(p)
    return p


@router.delete("/{user_id}", status_code=204)
def remove_participant(trip_id: str, user_id: str,
                       db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    if trip.owner_id != current_user.id and user_id != current_user.id:
        raise HTTPException(403, "Нет прав для удаления участника")

    p = db.query(TripParticipant).filter(
        TripParticipant.trip_id == trip_id, TripParticipant.user_id == user_id
    ).first()
    if not p: raise HTTPException(404, "Участник не найден")
    db.delete(p)
    db.commit()
