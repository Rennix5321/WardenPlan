"""Database Models — SQLAlchemy ORM"""
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text, Integer, Float, Index
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime
import uuid

Base = declarative_base()

def gen_uuid():
    return str(uuid.uuid4())

class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=gen_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    hashed_password = Column(String(512), nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    verification_token = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    owned_trips = relationship("Trip", back_populates="owner", foreign_keys="Trip.owner_id")
    trip_participations = relationship("TripParticipant", back_populates="user")

    @classmethod
    def create(cls, email, name, hashed_password):
        return cls(
            id=gen_uuid(), email=email, name=name,
            hashed_password=hashed_password,
            is_verified=False,
            verification_token=str(uuid.uuid4()),
        )

class Trip(Base):
    __tablename__ = "trips"
    id = Column(String, primary_key=True, default=gen_uuid)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    start_date = Column(String(10), nullable=True)
    end_date = Column(String(10), nullable=True)
    travel_mode = Column(String(20), default="driving")
    owner_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    is_archived = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    owner = relationship("User", back_populates="owned_trips", foreign_keys=[owner_id])
    waypoints = relationship("Waypoint", back_populates="trip",
                             order_by="Waypoint.order", cascade="all, delete-orphan")
    participants = relationship("TripParticipant", back_populates="trip",
                                cascade="all, delete-orphan")

class Waypoint(Base):
    __tablename__ = "waypoints"
    id = Column(String, primary_key=True, default=gen_uuid)
    trip_id = Column(String, ForeignKey("trips.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    address = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    stay_duration = Column(Integer, nullable=True)
    order = Column(Integer, nullable=False, default=0)
    is_start = Column(Boolean, default=False)
    is_end = Column(Boolean, default=False)
    segment_mode = Column(String(20), nullable=True)
    route_distance = Column(Float, nullable=True)
    route_duration = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    trip = relationship("Trip", back_populates="waypoints")

class TripParticipant(Base):
    __tablename__ = "trip_participants"
    id = Column(String, primary_key=True, default=gen_uuid)
    trip_id = Column(String, ForeignKey("trips.id"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    role = Column(String(20), nullable=False, default="member")
    invited_at = Column(DateTime, default=datetime.utcnow)
    accepted_at = Column(DateTime, nullable=True)
    trip = relationship("Trip", back_populates="participants")
    user = relationship("User", back_populates="trip_participations")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String, primary_key=True, default=gen_uuid)
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    action = Column(String(100), nullable=False)
    resource_type = Column(String(50), nullable=True)
    resource_id = Column(String, nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(512), nullable=True)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
