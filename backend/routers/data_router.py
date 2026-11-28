from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timezone
from pydantic import BaseModel
from ..database import get_db
from ..models import User, Parcel, Sensor, SensorData
from ..schemas import ParcelOut, SensorOut, SensorDataIn, SensorDataOut
from ..auth import get_current_user

router = APIRouter(prefix="/api", tags=["Datos Agrícolas"])

# --- Estado en memoria de actuadores y modos SCADA ---
scada_state = {
    "en_marcha": True,
    "modo_automatico": True,
    "valvula_general": True,
    "valvulas_fincas": {},  # {parcel_id: bool}
}

class ControlAction(BaseModel):
    en_marcha: Optional[bool] = None
    modo_automatico: Optional[bool] = None
    valvula_general: Optional[bool] = None
    parcel_id: Optional[int] = None
    valvula_abierta: Optional[bool] = None


# 1. GET /api/parcels -> listar parcelas
@router.get("/parcels", response_model=List[ParcelOut])
def get_user_parcels(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == "admin":
        return db.query(Parcel).all()
    return db.query(Parcel).filter(Parcel.user_id == current_user.id).all()


# 2. GET /api/parcels/{id}/sensors -> sensores de parcela
@router.get("/parcels/{id}/sensors", response_model=List[SensorOut])
def get_parcel_sensors(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    parcel = db.query(Parcel).filter(Parcel.id == id).first()
    if not parcel:
        raise HTTPException(status_code=404, detail="Parcela no encontrada")
    if current_user.role != "admin" and parcel.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tienes acceso a esta parcela")
    return parcel.sensors


# 3. POST /api/sensors/{sensor_id}/data -> enviar dato sensor (fuentes externas o simulador)
@router.post("/sensors/{sensor_id}/data", response_model=SensorDataOut, status_code=status.HTTP_201_CREATED)
def ingest_sensor_data(
    sensor_id: str,
    payload: SensorDataIn,
    db: Session = Depends(get_db),
):
    sensor = db.query(Sensor).filter(Sensor.id == sensor_id).first()
    if not sensor:
        raise HTTPException(status_code=404, detail=f"Sensor '{sensor_id}' no registrado")

    ts = payload.timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    reading = SensorData(sensor_id=sensor_id, timestamp=ts, value=payload.value)
    db.add(reading)
    db.commit()
    db.refresh(reading)
    return reading


# 4. GET /api/sensors/{sensor_id}/data?from=&to=&limit= -> histórico
@router.get("/sensors/{sensor_id}/data", response_model=List[SensorDataOut])
def get_sensor_readings(
    sensor_id: str,
    from_ts: Optional[str] = Query(None, alias="from"),
    to_ts: Optional[str] = Query(None, alias="to"),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sensor = db.query(Sensor).filter(Sensor.id == sensor_id).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor no encontrado")

    if current_user.role != "admin" and sensor.parcel.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="No tienes acceso a este sensor")

    query = db.query(SensorData).filter(SensorData.sensor_id == sensor_id)
    if from_ts:
        query = query.filter(SensorData.timestamp >= from_ts)
    if to_ts:
        query = query.filter(SensorData.timestamp <= to_ts)

    readings = query.order_by(SensorData.timestamp.desc()).limit(limit).all()
    return list(reversed(readings))


# 5. GET /api/dashboard -> resumen (último valor, alertas y estado SCADA)
@router.get("/dashboard")
@router.get("/dashboard/summary", include_in_schema=False)
def get_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    parcels = (
        db.query(Parcel).all()
        if current_user.role == "admin"
        else db.query(Parcel).filter(Parcel.user_id == current_user.id).all()
    )

    result = {"fincas": [], "sistema": {}, "alertas": [], "control": scada_state}

    for parcel in parcels:
        is_system = parcel.name.upper() in ("SISTEMA", "EXTERIOR")
        sensors_payload = {}

        for sensor in parcel.sensors:
            readings = (
                db.query(SensorData)
                .filter(SensorData.sensor_id == sensor.id)
                .order_by(SensorData.timestamp.desc())
                .limit(15)
                .all()
            )
            readings = list(reversed(readings))
            latest_val = readings[-1].value if readings else 0.0

            # Comprobación de alertas por umbral
            if readings:
                if sensor.threshold_low is not None and latest_val < sensor.threshold_low:
                    result["alertas"].append({
                        "parcel": parcel.name,
                        "sensor_id": sensor.id,
                        "type": sensor.type,
                        "level": "low",
                        "value": latest_val,
                        "threshold": sensor.threshold_low,
                        "message": f"{parcel.name}: {sensor.type} bajo ({latest_val}{sensor.unit} < {sensor.threshold_low}{sensor.unit})",
                    })
                if sensor.threshold_high is not None and latest_val > sensor.threshold_high:
                    result["alertas"].append({
                        "parcel": parcel.name,
                        "sensor_id": sensor.id,
                        "type": sensor.type,
                        "level": "high",
                        "value": latest_val,
                        "threshold": sensor.threshold_high,
                        "message": f"{parcel.name}: {sensor.type} alto ({latest_val}{sensor.unit} > {sensor.threshold_high}{sensor.unit})",
                    })

            sensors_payload[sensor.type] = {
                "id": sensor.id,
                "type": sensor.type,
                "unit": sensor.unit,
                "description": sensor.description,
                "threshold_low": sensor.threshold_low,
                "threshold_high": sensor.threshold_high,
                "value": latest_val,
                "history": [
                    {"time": r.timestamp[11:19] if len(r.timestamp) >= 19 else r.timestamp, "value": r.value}
                    for r in readings
                ],
            }

        if is_system:
            result["sistema"] = sensors_payload
        else:
            if parcel.id not in scada_state["valvulas_fincas"]:
                scada_state["valvulas_fincas"][parcel.id] = False
            result["fincas"].append({
                "id": parcel.id,
                "name": parcel.name,
                "location": parcel.location,
                "valvula_abierta": scada_state["valvulas_fincas"][parcel.id],
                "sensors": sensors_payload,
            })

    return result


# Endpoint auxiliar para los botones SCADA de la web
@router.post("/dashboard/control")
def update_scada_control(
    action: ControlAction,
    current_user: User = Depends(get_current_user),
):
    if action.en_marcha is not None:
        scada_state["en_marcha"] = action.en_marcha
        if not action.en_marcha:
            scada_state["valvula_general"] = False
            for pid in scada_state["valvulas_fincas"]:
                scada_state["valvulas_fincas"][pid] = False
        else:
            scada_state["valvula_general"] = True

    if action.modo_automatico is not None:
        scada_state["modo_automatico"] = action.modo_automatico

    if action.valvula_general is not None and scada_state["en_marcha"]:
        scada_state["valvula_general"] = action.valvula_general

    if action.parcel_id is not None and action.valvula_abierta is not None:
        if scada_state["en_marcha"] and not scada_state["modo_automatico"]:
            scada_state["valvulas_fincas"][action.parcel_id] = action.valvula_abierta

    return scada_state