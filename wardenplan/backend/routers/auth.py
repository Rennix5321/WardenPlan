"""
Auth Router — регистрация, вход, подтверждение email
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request
from sqlalchemy.orm import Session
import json, uuid

from database import get_db
from models.models import User, AuditLog
from schemas.schemas import UserCreate, TokenResponse, LoginRequest, UserResponse
from services.auth_service import hash_password, verify_password, create_access_token
from services.email_service import send_verification_email

router = APIRouter()


def log_action(db, user_id, action, resource_type=None, resource_id=None, ip=None, details=None):
    entry = AuditLog(
        user_id=user_id, action=action,
        resource_type=resource_type, resource_id=resource_id,
        ip_address=ip,
        details=json.dumps(details, ensure_ascii=False) if details else None
    )
    db.add(entry)
    db.commit()


@router.post("/register", response_model=dict, status_code=201)
async def register(
    data: UserCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    db: Session = Depends(get_db)
):
    existing = db.query(User).filter(User.email == data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Пользователь с таким email уже существует")

    user = User.create(
        email=data.email,
        name=data.name,
        hashed_password=hash_password(data.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    background_tasks.add_task(
        send_verification_email,
        to_email=user.email,
        user_name=user.name,
        token=user.verification_token
    )

    log_action(db, user.id, "USER_REGISTERED", "user", user.id,
               ip=request.client.host if request.client else None,
               details={"email": user.email})

    return {
        "message": "Пользователь зарегистрирован. Проверьте email для подтверждения.",
        "email": user.email
    }


@router.get("/verify-email", response_model=dict)
def verify_email(token: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verification_token == token).first()
    if not user:
        raise HTTPException(status_code=400, detail="Неверный или истёкший токен")
    if user.is_verified:
        return {"message": "Email уже подтверждён"}
    user.is_verified = True
    user.verification_token = None
    db.commit()
    log_action(db, user.id, "EMAIL_VERIFIED", "user", user.id)
    return {"message": "Email успешно подтверждён"}


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user or not verify_password(data.password, user.hashed_password):
        log_action(db, None, "LOGIN_FAILED",
                   ip=request.client.host if request.client else None,
                   details={"email": data.email})
        raise HTTPException(status_code=401, detail="Неверный email или пароль")

    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Сначала подтвердите email")

    token = create_access_token({"sub": user.id})
    log_action(db, user.id, "LOGIN_SUCCESS", "user", user.id,
               ip=request.client.host if request.client else None)

    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/resend-verification", response_model=dict)
async def resend_verification(
    email: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == email).first()
    if not user or user.is_verified:
        return {"message": "Если email зарегистрирован и не подтверждён — письмо будет отправлено"}

    user.verification_token = str(uuid.uuid4())
    db.commit()

    background_tasks.add_task(
        send_verification_email,
        to_email=user.email,
        user_name=user.name,
        token=user.verification_token
    )
    return {"message": "Письмо отправлено повторно"}
