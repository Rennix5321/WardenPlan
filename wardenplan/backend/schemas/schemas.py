"""
Pydantic Schemas — валидация запросов и ответов
"""
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List
from datetime import datetime


class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=6, max_length=128)


class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    is_verified: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    password: Optional[str] = Field(None, min_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TripCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    travel_mode: Optional[str] = "driving"


class TripUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    travel_mode: Optional[str] = None


class WaypointResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    address: Optional[str] = None
    category: Optional[str] = None
    latitude: float
    longitude: float
    stay_duration: Optional[int] = None
    order: int
    is_start: bool = False
    is_end: bool = False
    segment_mode: Optional[str] = None
    route_distance: Optional[float] = None
    route_duration: Optional[float] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ParticipantResponse(BaseModel):
    id: str
    user_id: str
    role: str
    user: Optional[UserResponse] = None

    model_config = {"from_attributes": True}


class TripResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    travel_mode: str
    owner_id: str
    is_archived: bool
    created_at: datetime
    waypoints: List[WaypointResponse] = []
    participants: List[ParticipantResponse] = []
    owner: Optional[UserResponse] = None

    model_config = {"from_attributes": True}


class WaypointCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    address: Optional[str] = None
    category: Optional[str] = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    stay_duration: Optional[int] = Field(None, ge=0)
    order: Optional[int] = None
    is_start: bool = False
    is_end: bool = False
    segment_mode: Optional[str] = None


class WaypointUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1)
    description: Optional[str] = None
    address: Optional[str] = None
    category: Optional[str] = None
    stay_duration: Optional[int] = None
    order: Optional[int] = None
    segment_mode: Optional[str] = None


class InviteRequest(BaseModel):
    email: EmailStr
    role: str = Field(default="member")

    @field_validator("role")
    @classmethod
    def valid_role(cls, v):
        if v not in ("organizer", "member"):
            raise ValueError("Роль должна быть 'organizer' или 'member'")
        return v
