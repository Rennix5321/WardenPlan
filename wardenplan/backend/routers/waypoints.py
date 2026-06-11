"""Waypoints Router — управление точками маршрута с пересчётом"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
import httpx, logging

from database import get_db
from models.models import Trip, Waypoint, User
from schemas.schemas import WaypointCreate, WaypointUpdate, WaypointResponse
from services.auth_service import get_current_user
from routers.trips import check_trip_access

router = APIRouter()
logger = logging.getLogger("wanderplan.waypoints")

# OSRM серверы для каждого профиля
OSRM_SERVERS = {
    "driving": "https://router.project-osrm.org/route/v1/car",
    "walking": "https://routing.openstreetmap.de/routed-foot/route/v1/foot",
    "cycling": "https://routing.openstreetmap.de/routed-bike/route/v1/bike",
    "transit": "https://router.project-osrm.org/route/v1/car",
}
DURATION_MULT = {"driving": 1.0, "walking": 1.0, "cycling": 1.0, "transit": 1.35}


async def get_route_info(lat1, lng1, lat2, lng2, mode: str = "driving"):
    """Запрашивает маршрут у OSRM, с fallback на основной сервер."""
    base = OSRM_SERVERS.get(mode, OSRM_SERVERS["driving"])
    mult = DURATION_MULT.get(mode, 1.0)
    url = f"{base}/{lng1},{lat1};{lng2},{lat2}?overview=false"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.get(url)
            d = r.json()
            if d.get("code") == "Ok" and d.get("routes"):
                return {"distance": d["routes"][0]["distance"],
                        "duration": (d["routes"][0]["duration"] / 60.0) * mult}
    except Exception as e:
        logger.warning(f"OSRM primary ({mode}) failed: {e}")
    # Fallback
    try:
        fb = {"driving":"car","walking":"foot","cycling":"bike","transit":"car"}.get(mode,"car")
        url2 = f"https://router.project-osrm.org/route/v1/{fb}/{lng1},{lat1};{lng2},{lat2}?overview=false"
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.get(url2)
            d = r.json()
            if d.get("code") == "Ok" and d.get("routes"):
                return {"distance": d["routes"][0]["distance"],
                        "duration": (d["routes"][0]["duration"] / 60.0) * mult}
    except Exception as e:
        logger.warning(f"OSRM fallback failed: {e}")
    return None


def normalize_order(db: Session, trip: Trip):
    """
    Гарантирует: старт — первый, финиш — последний, остальные между ними.
    Вызывается после любого изменения состава точек.
    """
    wps = sorted(trip.waypoints, key=lambda w: w.order)
    starts  = [w for w in wps if w.is_start]
    ends    = [w for w in wps if w.is_end]
    middles = [w for w in wps if not w.is_start and not w.is_end]
    ordered = starts + middles + ends
    for i, wp in enumerate(ordered):
        wp.order = i
    db.commit()
    return ordered


@router.get("/", response_model=List[WaypointResponse])
def get_waypoints(trip_id: str, db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_user)):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    check_trip_access(trip, current_user)
    return sorted(trip.waypoints, key=lambda w: w.order)


@router.post("/", response_model=WaypointResponse, status_code=201)
async def add_waypoint(trip_id: str, data: WaypointCreate,
                       db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    check_trip_access(trip, current_user, require_edit=True)

    existing = sorted(trip.waypoints, key=lambda w: w.order)

    # Заменяем старый старт/финиш если добавляем новый
    if data.is_start:
        for w in [x for x in existing if x.is_start]:
            db.delete(w)
        db.flush()
        existing = [w for w in trip.waypoints if not w.is_start]
    if data.is_end:
        for w in [x for x in existing if x.is_end]:
            db.delete(w)
        db.flush()
        existing = [w for w in trip.waypoints if not w.is_end]

    wp = Waypoint(
        trip_id=trip_id, name=data.name, description=data.description,
        address=data.address, category=data.category,
        latitude=data.latitude, longitude=data.longitude,
        stay_duration=data.stay_duration, order=0,
        is_start=data.is_start, is_end=data.is_end,
        segment_mode=data.segment_mode
    )
    db.add(wp)
    db.flush()

    # Нормализуем порядок (старт→середина→финиш)
    ordered = normalize_order(db, trip)

    # Считаем маршрут от предыдущей точки
    idx = next((i for i, w in enumerate(ordered) if w.id == wp.id), -1)
    if idx > 0:
        prev = ordered[idx - 1]
        mode = wp.segment_mode or trip.travel_mode or "driving"
        route = await get_route_info(prev.latitude, prev.longitude,
                                     wp.latitude, wp.longitude, mode)
        if route:
            wp.route_distance = route["distance"]
            wp.route_duration = route["duration"]

    # Пересчитываем следующую точку (её сегмент теперь от новой)
    if 0 <= idx < len(ordered) - 1:
        nxt = ordered[idx + 1]
        mode2 = nxt.segment_mode or trip.travel_mode or "driving"
        route2 = await get_route_info(wp.latitude, wp.longitude,
                                      nxt.latitude, nxt.longitude, mode2)
        if route2:
            nxt.route_distance = route2["distance"]
            nxt.route_duration = route2["duration"]

    db.commit()
    db.refresh(wp)
    return wp


@router.put("/{wp_id}", response_model=WaypointResponse)
async def update_waypoint(trip_id: str, wp_id: str, data: WaypointUpdate,
                          db: Session = Depends(get_db),
                          current_user: User = Depends(get_current_user)):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    check_trip_access(trip, current_user, require_edit=True)

    wp = db.query(Waypoint).filter(Waypoint.id == wp_id,
                                   Waypoint.trip_id == trip_id).first()
    if not wp: raise HTTPException(404, "Точка не найдена")

    seg_changed = (data.segment_mode is not None and
                   data.segment_mode != wp.segment_mode)

    if data.name is not None:          wp.name = data.name
    if data.description is not None:   wp.description = data.description
    if data.address is not None:       wp.address = data.address
    if data.category is not None:      wp.category = data.category
    if data.stay_duration is not None: wp.stay_duration = data.stay_duration
    if data.order is not None:         wp.order = data.order
    if data.segment_mode is not None:  wp.segment_mode = data.segment_mode or None
    db.commit()

    # Пересчитываем сегмент если изменился режим
    if seg_changed:
        ordered = sorted(trip.waypoints, key=lambda w: w.order)
        idx = next((i for i, w in enumerate(ordered) if w.id == wp_id), -1)
        if idx > 0:
            prev = ordered[idx - 1]
            mode = wp.segment_mode or trip.travel_mode or "driving"
            route = await get_route_info(prev.latitude, prev.longitude,
                                         wp.latitude, wp.longitude, mode)
            if route:
                wp.route_distance = route["distance"]
                wp.route_duration = route["duration"]
            db.commit()

    db.refresh(wp)
    return wp


@router.delete("/{wp_id}", status_code=204)
def delete_waypoint(trip_id: str, wp_id: str,
                    db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_user)):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    check_trip_access(trip, current_user, require_edit=True)

    wp = db.query(Waypoint).filter(Waypoint.id == wp_id,
                                   Waypoint.trip_id == trip_id).first()
    if not wp: raise HTTPException(404, "Точка не найдена")
    db.delete(wp)
    db.commit()
    normalize_order(db, trip)


@router.post("/reorder", response_model=List[WaypointResponse])
def reorder_waypoints(trip_id: str, ordered_ids: List[str],
                      db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    check_trip_access(trip, current_user, require_edit=True)

    for i, wp_id in enumerate(ordered_ids):
        db.query(Waypoint).filter(
            Waypoint.id == wp_id, Waypoint.trip_id == trip_id
        ).update({"order": i})
    db.commit()
    return normalize_order(db, trip)


@router.post("/recalculate", response_model=List[WaypointResponse])
async def recalculate_routes(trip_id: str,
                              db: Session = Depends(get_db),
                              current_user: User = Depends(get_current_user)):
    """
    Пересчитывает route_distance и route_duration для всех точек.
    Учитывает segment_mode каждой точки (приоритет над travel_mode поездки).
    Вызывается при смене travel_mode или после reorder.
    """
    trip = db.query(Trip).filter(Trip.id == trip_id).first()
    if not trip: raise HTTPException(404, "Путешествие не найдено")
    check_trip_access(trip, current_user, require_edit=True)

    ordered = sorted(trip.waypoints, key=lambda w: w.order)
    for i in range(1, len(ordered)):
        prev = ordered[i - 1]
        cur  = ordered[i]
        mode = cur.segment_mode or trip.travel_mode or "driving"
        route = await get_route_info(
            prev.latitude, prev.longitude,
            cur.latitude, cur.longitude,
            mode
        )
        if route:
            cur.route_distance = route["distance"]
            cur.route_duration = route["duration"]
        else:
            cur.route_distance = None
            cur.route_duration = None

    db.commit()
    return ordered
