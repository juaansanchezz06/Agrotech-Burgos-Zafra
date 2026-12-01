import os
import math
import logging
import secrets

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from typing import List, Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from fastapi.security import APIKeyHeader

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
)

from sqlalchemy import func, text, or_
from sqlalchemy.orm import Session, selectinload

from ..database import get_db

from ..models import (
    User,
    Parcel,
    Sensor,
    SensorData,
)

from ..schemas import (
    ParcelOut,
    SensorOut,
    SensorDataIn,
    SensorDataOut,
)

from ..auth import (
    get_current_user,
    require_admin,
)

from ..services.scada_service import (
    leer_estado,
    transaccion_scada,
    registrar_evento,
)

from sqlalchemy.exc import SQLAlchemyError

from ..services.service_status import (
    ALARM_SERVICE,
    obtener_estado_servicio,
)

router = APIRouter(
    prefix="/api",
    tags=["Datos Agrícolas"],
)

logger = logging.getLogger("agrotech.scada")


# ==================================================
# AUTENTICACION DE SENSORES
# ==================================================

SENSOR_API_KEY = os.getenv("SENSOR_API_KEY", "")

sensor_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
)


def require_sensor_key(
    api_key: Optional[str] = Depends(sensor_key_header),
):

    if len(SENSOR_API_KEY.encode("utf-8")) < 32:

        raise HTTPException(
            status_code=503,
            detail="Recepción de mediciones no configurada",
        )

    if (
        not api_key
        or not secrets.compare_digest(
            api_key.encode("utf-8"),
            SENSOR_API_KEY.encode("utf-8"),
        )
    ):

        raise HTTPException(
            status_code=401,
            detail="Dispositivo no autorizado",
        )


class ControlAction(BaseModel):

    en_marcha: Optional[StrictBool] = None

    modo_automatico: Optional[StrictBool] = None

    valvula_general: Optional[StrictBool] = None

    parcel_id: Optional[int] = Field(
        default=None,
        gt=0,
        strict=True,
    )

    valvula_abierta: Optional[StrictBool] = None

    emergencia: Optional[StrictBool] = None

    rearme: Optional[StrictBool] = None

    model_config = ConfigDict(
        extra="forbid"
    )


# ==================================================
# CONFIGURACION DE UMBRALES
# ==================================================

class ThresholdAction(BaseModel):

    threshold_low: Optional[StrictFloat] = None

    threshold_high: Optional[StrictFloat] = None

    model_config = ConfigDict(
        extra="forbid"
    )


# ==================================================
# FUNCIONES AUXILIARES
# ==================================================

class GlobalThresholdAction(BaseModel):
    # Los cuatro campos son obligatorios; null significa sin límite.
    temp_min: Optional[StrictFloat]
    temp_max: Optional[StrictFloat]
    hum_min: Optional[StrictFloat]
    hum_max: Optional[StrictFloat]

    model_config = ConfigDict(extra="forbid")


def is_system_parcel(parcel: Parcel) -> bool:

    return (parcel.name or "").strip().upper() in (
        "SISTEMA",
        "EXTERIOR",
        "EXTERIOR_PARCELAS",
    )


def normalize_sensor_type(sensor: Sensor) -> str:

    return (sensor.type or "").strip().lower()


def parse_timestamp(value: str) -> datetime:

    try:

        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if len(value) < 19:
            raise ValueError("Fecha incompleta")

        if parsed.tzinfo is None:

            # Convencion provisional para datos antiguos.
            parsed = parsed.replace(
                tzinfo=timezone.utc
            )

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError, OverflowError):

        raise HTTPException(
            status_code=422,
            detail="Fecha y hora no válidas",
        )


def normalize_timestamp(value: str) -> str:

    return parse_timestamp(value).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def timestamp_expression():

    # Admite los formatos antiguos con espacio
    # y los formatos ISO con T.
    return func.substr(
        func.replace(
            SensorData.timestamp,
            "T",
            " ",
        ),
        1,
        19,
    )


def validate_sensor_value(
    sensor: Sensor,
    value: float,
):

    if not math.isfinite(value):

        raise HTTPException(
            status_code=422,
            detail="La medición no es un número finito",
        )

    sensor_type = normalize_sensor_type(sensor)

    unit = (sensor.unit or "").strip()

    if (
        sensor_type in ("humedad", "altura")
        and unit == "%"
    ):

        if not 0 <= value <= 100:

            raise HTTPException(
                status_code=422,
                detail="El porcentaje debe estar entre 0 y 100",
            )

    if sensor_type in ("viento", "luz"):

        if value < 0:

            raise HTTPException(
                status_code=422,
                detail="La medición no puede ser negativa",
            )



def check_parcel_access(
    parcel: Optional[Parcel],
    current_user: User,
):

    # El administrador tiene acceso completo.

    if current_user.role == "admin":
        return

    # Comprobar que la parcela existe.

    if parcel is None:

        raise HTTPException(
            status_code=403,
            detail="No tienes acceso a esta parcela",
        )

    # Los sensores generales son compartidos.

    if is_system_parcel(parcel):
        return

    # Las fincas agrícolas siguen siendo privadas.

    if parcel.user_id != current_user.id:

        raise HTTPException(
            status_code=403,
            detail="No tienes acceso a esta parcela",
        )




def get_visible_parcels(
    db: Session,
    current_user: User,
):

    query = db.query(Parcel).options(
        selectinload(Parcel.sensors)
    )

    if current_user.role != "admin":

        query = query.filter(

            or_(

                # Fincas asignadas al usuario.

                Parcel.user_id == current_user.id,

                # Sensores generales compartidos.

                func.upper(
                    func.trim(
                        Parcel.name
                    )
                ).in_((

                    "SISTEMA",

                    "EXTERIOR",

                    "EXTERIOR_PARCELAS",
                )),
            )
        )

    return query.order_by(
        Parcel.id
    ).all()



# ==================================================
# 1. CONSULTAR PARCELAS
# ==================================================

@router.get(
    "/parcels",
    response_model=List[ParcelOut],
)

def get_user_parcels(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    return get_visible_parcels(
        db,
        current_user,
    )


# ==================================================
# 2. CONSULTAR SENSORES DE UNA PARCELA
# ==================================================

@router.get(
    "/parcels/{id}/sensors",
    response_model=List[SensorOut],
)

def get_parcel_sensors(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    parcel = (
        db.query(Parcel)
        .filter(Parcel.id == id)
        .first()
    )

    if parcel is None:

        raise HTTPException(
            status_code=404,
            detail="Parcela no encontrada",
        )

    check_parcel_access(
        parcel,
        current_user,
    )

    return parcel.sensors


# ==================================================
# 3. RECIBIR MEDICIONES
# ==================================================

@router.post(
    "/sensors/{sensor_id}/data",
    response_model=SensorDataOut,
    status_code=status.HTTP_201_CREATED,
)

def ingest_sensor_data(
    sensor_id: str,
    payload: SensorDataIn,
    db: Session = Depends(get_db),
    authorized=Depends(require_sensor_key),
):

    sensor = (
        db.query(Sensor)
        .filter(Sensor.id == sensor_id)
        .first()
    )

    if sensor is None:

        raise HTTPException(
            status_code=404,
            detail="Sensor no registrado",
        )

    validate_sensor_value(
        sensor,
        payload.value,
    )

    now = datetime.now(timezone.utc)

    measured_at = (
        parse_timestamp(payload.timestamp)
        if payload.timestamp is not None
        else now
    )

    if measured_at > now + timedelta(minutes=5):

        raise HTTPException(
            status_code=422,
            detail="La medición tiene una fecha futura",
        )

    timestamp = measured_at.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    reading = SensorData(
        sensor_id=sensor_id,
        timestamp=timestamp,
        value=payload.value,
    )

    db.add(reading)
    db.commit()
    db.refresh(reading)

    return reading


# ==================================================
# 4. CONSULTAR HISTORICOS
# ==================================================

@router.get(
    "/sensors/{sensor_id}/data",
    response_model=List[SensorDataOut],
)

def get_sensor_readings(
    sensor_id: str,

    from_ts: Optional[str] = Query(
        None,
        alias="from",
        max_length=40,
    ),

    to_ts: Optional[str] = Query(
        None,
        alias="to",
        max_length=40,
    ),

    limit: int = Query(
        50,
        ge=1,
        le=500,
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(get_current_user),
):

    sensor = (
        db.query(Sensor)
        .filter(Sensor.id == sensor_id)
        .first()
    )

    if sensor is None:

        raise HTTPException(
            status_code=404,
            detail="Sensor no encontrado",
        )

    check_parcel_access(
        sensor.parcel,
        current_user,
    )

    start = (
        normalize_timestamp(from_ts)
        if from_ts is not None
        else None
    )

    end = (
        normalize_timestamp(to_ts)
        if to_ts is not None
        else None
    )

    if start and end and start > end:

        raise HTTPException(
            status_code=422,
            detail="La fecha inicial supera la fecha final",
        )

    ts = timestamp_expression()

    query = db.query(SensorData).filter(
        SensorData.sensor_id == sensor_id
    )

    if start:

        query = query.filter(
            ts >= start
        )

    if end:

        query = query.filter(
            ts <= end
        )

    readings = (
        query
        .order_by(
            ts.desc(),
            SensorData.id.desc(),
        )
        .limit(limit)
        .all()
    )

    return list(reversed(readings))


# ==================================================
# ULTIMA MEDICION VALIDA DE CADA SENSOR
# ==================================================

def get_latest_readings(
    db: Session,
    sensor_ids: list[str],
):

    if not sensor_ids:
        return {}

    ts = timestamp_expression()

    ranked = (

        db.query(

            SensorData.id.label("reading_id"),

            func.row_number().over(

                partition_by=SensorData.sensor_id,

                order_by=(
                    ts.desc().nullslast(),
                    SensorData.id.desc(),
                ),

            ).label("position"),
        )

        .filter(

            SensorData.sensor_id.in_(sensor_ids),

            SensorData.value.isnot(None),

            SensorData.value > float("-inf"),

            SensorData.value < float("inf"),
        )

        .subquery()
    )

    readings = (

        db.query(SensorData)

        .join(
            ranked,
            SensorData.id == ranked.c.reading_id,
        )

        .filter(
            ranked.c.position == 1
        )

        .all()
    )

    return {
        reading.sensor_id: reading
        for reading in readings
    }



# ==================================================
# 5. DASHBOARD PRINCIPAL OPTIMIZADO
# ==================================================

@router.get("/dashboard")

@router.get(
    "/dashboard/summary",
    include_in_schema=False,
)

def get_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    # ==============================================
    # PARCELAS Y SENSORES AUTORIZADOS
    # ==============================================

    parcels = get_visible_parcels(
        db,
        current_user,
    )

    control_snapshot = leer_estado(db)

    visible_ids = {
        parcel.id
        for parcel in parcels
        if not is_system_parcel(parcel)
    }

    # ==============================================
    # RESTRICCIONES DE USUARIOS NORMALES
    # ==============================================

    if current_user.role != "admin":

        control_snapshot = {

            "simulado": True,

            "emergencia_activa": (
                control_snapshot["emergencia_activa"]
            ),

            "valvulas_fincas": {

                pid: value

                for pid, value in
                control_snapshot["valvulas_fincas"].items()

                if pid in visible_ids
            },
        }

    # ==============================================
    # ESTRUCTURA DE RESPUESTA
    # ==============================================

    result = {
        "fincas": [],
        "sistema": {},
        "alertas": [],
        "control": control_snapshot,
    }

    # ==============================================
    # RECUPERAR TODAS LAS ULTIMAS MEDICIONES
    # MEDIANTE UNA SOLA CONSULTA
    # ==============================================

    sensor_ids = [

        sensor.id

        for parcel in parcels

        for sensor in parcel.sensors
    ]

    latest_readings = get_latest_readings(
        db,
        sensor_ids,
    )

    # ==============================================
    # CONSTRUIR DASHBOARD
    # ==============================================

    for parcel in parcels:

        sensors_payload = {}

        for sensor in parcel.sensors:

            sensor_type = normalize_sensor_type(
                sensor
            )

            latest = latest_readings.get(
                sensor.id
            )

            latest_val = (
                latest.value
                if latest is not None
                else None
            )

            # ======================================
            # ALERTAS DE LIMITES CONFIGURADOS
            # ======================================

            if latest_val is not None:

                thresholds = [

                    (
                        "low",
                        sensor.threshold_low,
                    ),

                    (
                        "high",
                        sensor.threshold_high,
                    ),
                ]

                for level, threshold in thresholds:

                    if (
                        threshold is None
                        or not math.isfinite(threshold)
                    ):

                        continue

                    alert = (

                        latest_val < threshold

                        if level == "low"

                        else latest_val > threshold
                    )

                    if alert:

                        label = (

                            "bajo"

                            if level == "low"

                            else "alto"
                        )

                        
                        result["alertas"].append({

                            "parcel": parcel.name,

                            "parcel_id": parcel.id,

                            "ubicacion": (
                                "EXTERIOR"
                                if is_system_parcel(parcel)
                                else f"FINCA {parcel.id}"
                            ),

                            "sensor_id": sensor.id,

                            "type": sensor_type,

                            "level": level,

                            "value": latest_val,

                            "threshold": threshold,

                            "unit": sensor.unit or "",

                            "timestamp": latest.timestamp,

                            "deviation": round(
                                latest_val - threshold,
                                4,
                            ),

                            "message": (
                                f"{parcel.name}: "
                                f"{sensor_type} {label} "
                                f"({latest_val} {sensor.unit})"
                            ),
                        })


            # ======================================
            # INFORMACION ACTUAL DEL SENSOR
            # ======================================

            sensors_payload[sensor_type] = {

                "id": sensor.id,

                "type": sensor_type,

                "unit": sensor.unit,

                "description": sensor.description,

                "threshold_low": sensor.threshold_low,

                "threshold_high": sensor.threshold_high,

                "value": latest_val,

                "has_data": latest is not None,

                "last_update": (

                    latest.timestamp

                    if latest is not None

                    else None
                ),

                # Los historicos se consultan mediante
                # el endpoint especifico de sensores.

                "history": [],
            }

        # ==========================================
        # SENSORES EXTERIORES
        # ==========================================

        if is_system_parcel(parcel):

            result["sistema"].update(
                sensors_payload
            )

        # ==========================================
        # FINCAS AGRICOLAS
        # ==========================================

        else:

            result["fincas"].append({

                "id": parcel.id,

                "name": parcel.name,

                "location": parcel.location,

                "valvula_abierta": (

                    control_snapshot

                    .get("valvulas_fincas", {})

                    .get(parcel.id, False)
                ),

                "sensors": sensors_payload,
            })

    return result

# ==================================================
# 6. CONTROL SCADA SIMULADO
# EXCLUSIVO PARA ADMINISTRADORES
# ==================================================

def detener_sistema(state: dict):

    state["en_marcha"] = False

    state["valvula_general"] = False

    for pid in state["valvulas_fincas"]:

        state["valvulas_fincas"][pid] = False


@router.post("/dashboard/control")

def update_scada_control(
    action: ControlAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):

    # ==============================================
    # VALIDACION DE LA ACCION RECIBIDA
    # ==============================================

    payload = action.model_dump(
        exclude_none=True
    )
    payload = action.model_dump(
        exclude_none=True
    )
        
    if not payload:

        raise HTTPException(
            status_code=422,
            detail="No se ha indicado ninguna acción",
        )

    if (
        action.parcel_id is None
    ) != (
        action.valvula_abierta is None
    ):

        raise HTTPException(
            status_code=422,
            detail=(
                "Debes indicar la parcela "
                "y el estado de su válvula"
            ),
        )

    # La emergencia y el rearme deben enviarse
    # como acciones independientes.

    if (
        action.emergencia is not None
        or action.rearme is not None
    ):

        if len(payload) != 1:

            raise HTTPException(
                status_code=422,
                detail=(
                    "La emergencia y el rearme deben "
                    "ser acciones independientes"
                ),
            )

        if (
            action.emergencia is False
            or action.rearme is False
        ):

            raise HTTPException(
                status_code=422,
                detail="Acción de emergencia no válida",
            )

    # ==============================================
    # COMPROBAR LA PARCELA
    # ==============================================

    if action.parcel_id is not None:

        parcel = (
            db.query(Parcel)
            .filter(
                Parcel.id == action.parcel_id
            )
            .first()
        )

        if parcel is None or is_system_parcel(parcel):

            raise HTTPException(
                status_code=404,
                detail="Parcela de riego no válida",
            )

    # ==============================================
    # BLOQUEO DE OPERACIONES SIMULTANEAS
    # ==============================================

    with transaccion_scada(
        db,
        current_user,
        payload,
    ) as scada_state:

        new_state = deepcopy(scada_state)

        # ==========================================
        # ACTIVAR EMERGENCIA
        # ==========================================

        if action.emergencia is True:

            detener_sistema(new_state)

            # Conservar la fecha y el usuario que
            # activaron inicialmente la emergencia.

            if not new_state["emergencia_activa"]:

                new_state["emergencia_activa"] = True

                new_state["emergencia_fecha"] = (
                    datetime.now(timezone.utc)
                    .isoformat()
                )

                new_state["emergencia_usuario_id"] = (
                    current_user.id
                )

                new_state["rearme_fecha"] = None

                new_state["rearme_usuario_id"] = None

                logger.warning(
                    "EMERGENCIA SCADA SIMULADA: "
                    "usuario_id=%s fecha=%s",
                    current_user.id,
                    new_state["emergencia_fecha"],
                )

            scada_state.update(new_state)

            return deepcopy(scada_state)

        # ==========================================
        # REARMAR EL SISTEMA
        # ==========================================

        if action.rearme is True:

            if not new_state["emergencia_activa"]:

                raise HTTPException(
                    status_code=409,
                    detail="No existe una emergencia activa",
                )

            # El rearme nunca debe arrancar el sistema.

            detener_sistema(new_state)

            new_state["emergencia_activa"] = False

            new_state["rearme_fecha"] = (
                datetime.now(timezone.utc)
                .isoformat()
            )

            new_state["rearme_usuario_id"] = (
                current_user.id
            )

            logger.warning(
                "REARME SCADA SIMULADO: "
                "usuario_id=%s fecha=%s",
                current_user.id,
                new_state["rearme_fecha"],
            )

            scada_state.update(new_state)

            return deepcopy(scada_state)

        # ==========================================
        # ENCLAVAMIENTO DE EMERGENCIA
        # ==========================================

        if new_state["emergencia_activa"]:

            # Se permite reiterar una orden de paro,
            # pero no se elimina la emergencia.

            if payload == {"en_marcha": False}:

                detener_sistema(new_state)

                scada_state.update(new_state)

                return deepcopy(scada_state)

            raise HTTPException(
                status_code=409,
                detail=(
                    "Emergencia activa. "
                    "Es necesario rearmar el sistema"
                ),
            )

        # ==========================================
        # MARCHA Y PARO
        # ==========================================

        if action.en_marcha is not None:

            new_state["en_marcha"] = (
                action.en_marcha
            )

            if not action.en_marcha:

                detener_sistema(new_state)

        # ==========================================
        # MODO MANUAL Y AUTOMATICO
        # ==========================================

        if action.modo_automatico is not None:

            new_state["modo_automatico"] = (
                action.modo_automatico
            )

            if action.modo_automatico:

                new_state["valvula_general"] = False

                for pid in new_state["valvulas_fincas"]:

                    new_state["valvulas_fincas"][pid] = False

        # ==========================================
        # VALVULA GENERAL
        # ==========================================

        if action.valvula_general is not None:

            if action.valvula_general and (
                not new_state["en_marcha"]
                or new_state["modo_automatico"]
            ):

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "La apertura manual requiere "
                        "el sistema en marcha y modo manual"
                    ),
                )

            new_state["valvula_general"] = (
                action.valvula_general
            )

            if not action.valvula_general:

                for pid in new_state["valvulas_fincas"]:

                    new_state["valvulas_fincas"][pid] = False

        # ==========================================
        # VALVULAS DE FINCAS
        # ==========================================

        if action.valvula_abierta is not None:

            if action.valvula_abierta and (
                not new_state["en_marcha"]
                or new_state["modo_automatico"]
                or not new_state["valvula_general"]
            ):

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "No se cumplen las condiciones "
                        "para abrir la válvula"
                    ),
                )

            new_state["valvulas_fincas"][
                action.parcel_id
            ] = action.valvula_abierta

        # ==========================================
        # CONFIRMAR NUEVO ESTADO
        # ==========================================

        scada_state.update(new_state)

        response = deepcopy(scada_state)

    logger.info(
        "SCADA simulado: usuario_id=%s accion=%s",
        current_user.id,
        payload,
    )

    return response

# ==================================================
# 7. CONFIGURACION DE UMBRALES DE SENSORES
# EXCLUSIVO PARA ADMINISTRADORES
# ==================================================

@router.patch("/thresholds/global")
def update_global_thresholds(
    action: GlobalThresholdAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Aplica los límites comunes a los seis sensores agrícolas."""
    limites = {
        "temperatura": (action.temp_min, action.temp_max),
        "humedad": (action.hum_min, action.hum_max),
    }
    try:
        for tipo, (bajo, alto) in limites.items():
            for valor in (bajo, alto):
                if valor is None:
                    continue
                if not math.isfinite(valor):
                    raise HTTPException(422, "El umbral debe ser finito")
                if tipo == "humedad" and not 0 <= valor <= 100:
                    raise HTTPException(422, "La humedad debe estar entre 0 y 100")
            if bajo is not None and alto is not None and bajo >= alto:
                raise HTTPException(422, f"El mínimo de {tipo} debe ser menor que el máximo")

        parcelas = db.query(Parcel).order_by(Parcel.id).all()
        ids = {parcela.id for parcela in parcelas if not is_system_parcel(parcela)}
        if len(ids) != 3:
            raise HTTPException(409, "Se requieren exactamente tres fincas agrícolas")

        sensores = (
            db.query(Sensor)
            .filter(
                Sensor.parcel_id.in_(ids),
                func.lower(func.trim(Sensor.type)).in_(tuple(limites)),
            )
            .order_by(Sensor.id)
            .with_for_update(of=Sensor)
            .all()
        )
        esperados = {(pid, tipo) for pid in ids for tipo in limites}
        encontrados = {(sensor.parcel_id, normalize_sensor_type(sensor)) for sensor in sensores}
        if len(sensores) != 6 or encontrados != esperados:
            raise HTTPException(409, "Cada finca debe tener un sensor de temperatura y uno de humedad")

        # Validar todos antes de modificar cualquiera.
        for sensor in sensores:
            for valor in limites[normalize_sensor_type(sensor)]:
                if valor is not None:
                    validate_sensor_value(sensor, valor)

        for sensor in sensores:
            bajo, alto = limites[normalize_sensor_type(sensor)]
            anterior = {
                "sensor_id": sensor.id,
                "threshold_low": sensor.threshold_low,
                "threshold_high": sensor.threshold_high,
            }
            nuevo = {
                "sensor_id": sensor.id,
                "threshold_low": bajo,
                "threshold_high": alto,
            }
            sensor.threshold_low = bajo
            sensor.threshold_high = alto
            registrar_evento(
                db=db,
                accion="MODIFICAR_UMBRALES",
                payload={**nuevo, "global": True},
                anterior=anterior,
                nuevo=nuevo,
                usuario=current_user,
            )
        # Una única confirmación para los seis sensores y sus auditorías.
        db.commit()
        return {"message": "Umbrales globales actualizados", "sensores_actualizados": 6}
    except HTTPException:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        logger.exception("Error al guardar los umbrales globales")
        raise HTTPException(503, "No se han podido guardar los umbrales globales")
    except Exception:
        db.rollback()
        raise


@router.patch("/sensors/{sensor_id}/thresholds")

def update_sensor_thresholds(
    sensor_id: str,
    action: ThresholdAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):

    # ==============================================
    # COMPROBAR LA SOLICITUD
    # ==============================================

    payload = action.model_dump(
        exclude_unset=True
    )

    if not payload:

        raise HTTPException(
            status_code=422,
            detail="No se ha indicado ningún umbral",
        )

    try:

        # ==========================================
        # LOCALIZAR Y BLOQUEAR EL SENSOR
        # ==========================================

        sensor = (
            db.query(Sensor)
            .filter(Sensor.id == sensor_id)
            .with_for_update(of=Sensor)
            .first()
        )

        if sensor is None:

            raise HTTPException(
                status_code=404,
                detail="Sensor no encontrado",
            )

        # ==========================================
        # CONSERVAR VALORES ANTERIORES
        # ==========================================

        anterior = {

            "sensor_id": sensor.id,

            "threshold_low": sensor.threshold_low,

            "threshold_high": sensor.threshold_high,
        }

        # ==========================================
        # OBTENER NUEVOS UMBRALES
        # ==========================================

        bajo = payload.get(
            "threshold_low",
            sensor.threshold_low,
        )

        alto = payload.get(
            "threshold_high",
            sensor.threshold_high,
        )

        # ==========================================
        # VALIDAR VALORES
        # ==========================================

        for valor in (bajo, alto):

            if valor is None:
                continue

            if not math.isfinite(valor):

                raise HTTPException(
                    status_code=422,
                    detail="El umbral debe ser un número finito",
                )

            # Reutilizar las validaciones del sensor.

            validate_sensor_value(
                sensor,
                valor,
            )

        # El inferior debe ser menor que el superior.

        if (
            bajo is not None
            and alto is not None
            and bajo >= alto
        ):

            raise HTTPException(
                status_code=422,
                detail=(
                    "El umbral inferior debe ser "
                    "menor que el superior"
                ),
            )

        # ==========================================
        # ACTUALIZAR CONFIGURACION
        # ==========================================

        sensor.threshold_low = bajo

        sensor.threshold_high = alto

        nuevo = {

            "sensor_id": sensor.id,

            "threshold_low": bajo,

            "threshold_high": alto,
        }

        # ==========================================
        # REGISTRAR AUDITORIA
        # ==========================================

        registrar_evento(

            db=db,

            accion="MODIFICAR_UMBRALES",

            payload={

                "sensor_id": sensor.id,

                **payload,
            },

            anterior=anterior,

            nuevo=nuevo,

            usuario=current_user,
        )

        # Guardar los umbrales y la auditoria
        # en la misma transaccion.

        db.commit()

        return {

            "message": "Umbrales actualizados correctamente",

            "sensor_id": nuevo["sensor_id"],

            "threshold_low": bajo,

            "threshold_high": alto,
        }

    except HTTPException:

        db.rollback()

        raise

    except SQLAlchemyError:

        db.rollback()

        logger.exception(
            "Error al modificar los umbrales"
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "No se han podido guardar "
                "los umbrales del sensor"
            ),
        )

    except Exception:

        db.rollback()

        raise


# ==================================================
# 8. CONSULTAR ALARMAS PERSISTENTES
# ==================================================

@router.get("/alarms")

def get_alarms(
    estado: str = Query(
        "activas",
        pattern="^(activas|resueltas|todas)$",
    ),
    limit: int = Query(
        100,
        ge=1,
        le=500,
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    consulta = """
        SELECT
            a.*,
            s.type AS sensor_type,
            p.id AS parcel_id,
            p.name AS parcel_name
        FROM public.sensor_alarms a
        LEFT JOIN public.sensors s
            ON a.sensor_id = s.id
        LEFT JOIN public.parcels p
            ON s.parcel_id = p.id
        WHERE 1 = 1
    """

    parametros = {
        "limit": limit,
    }

    # ==============================================
    # PERMISOS DE ACCESO
    # ==============================================

    
    
    if current_user.role != "admin":

        control_snapshot = {

            "simulado": True,

            "en_marcha": (
                control_snapshot["en_marcha"]
            ),

            "modo_automatico": (
                control_snapshot["modo_automatico"]
            ),

            "valvula_general": (
                control_snapshot["valvula_general"]
            ),

            "emergencia_activa": (
                control_snapshot["emergencia_activa"]
            ),

            "valvulas_fincas": {

                pid: value

                for pid, value in
                control_snapshot["valvulas_fincas"].items()

                if pid in visible_ids
            },
        }



    # ==============================================
    # FILTRAR POR ESTADO
    # ==============================================

    if estado == "activas":

        consulta += """
            AND a.status IN ('active', 'acknowledged')
        """

    elif estado == "resueltas":

        consulta += """
            AND a.status = 'resolved'
        """

    consulta += """
        ORDER BY a.opened_at DESC, a.id DESC
        LIMIT :limit
    """

    registros = (
        db.execute(
            text(consulta),
            parametros,
        )
        .mappings()
        .all()
    )

    resultado = []

    for registro in registros:

        alarma = dict(registro)

        # No mostrar identidades de operadores
        # a usuarios sin permisos de administracion.

        if current_user.role != "admin":

            alarma.pop("acknowledged_by", None)

            alarma.pop(
                "acknowledged_username",
                None,
            )

        resultado.append(alarma)

    return resultado


# ==================================================
# 9. RECONOCER UNA ALARMA
# EXCLUSIVO PARA ADMINISTRADORES
# ==================================================

@router.post("/alarms/{alarm_id}/acknowledge")

def acknowledge_alarm(
    alarm_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):

    try:

        consulta = text("""
            SELECT *
            FROM public.sensor_alarms
            WHERE id = :id
            FOR UPDATE
        """)

        registro = (
            db.execute(
                consulta,
                {"id": alarm_id},
            )
            .mappings()
            .one_or_none()
        )

        if registro is None:

            raise HTTPException(
                status_code=404,
                detail="Alarma no encontrada",
            )

        alarma = dict(registro)

        # ==========================================
        # COMPROBAR ESTADO
        # ==========================================

        if alarma["status"] == "resolved":

            raise HTTPException(
                status_code=409,
                detail="La alarma ya está resuelta",
            )

        # No sobrescribir el reconocimiento original.

        if alarma["status"] == "acknowledged":

            db.commit()

            return {
                "message": "La alarma ya está reconocida",
                "alarm_id": alarm_id,
                "status": "acknowledged",
            }

        # ==========================================
        # REGISTRAR RECONOCIMIENTO
        # ==========================================

        actualizar = text("""
            UPDATE public.sensor_alarms
            SET
                status = 'acknowledged',
                acknowledged_at = clock_timestamp(),
                acknowledged_by = :user_id,
                acknowledged_username = :username,
                updated_at = clock_timestamp()
            WHERE id = :id
        """)

        db.execute(
            actualizar,
            {
                "id": alarm_id,
                "user_id": current_user.id,
                "username": current_user.username,
            },
        )

        db.commit()

        return {
            "message": "Alarma reconocida correctamente",
            "alarm_id": alarm_id,
            "status": "acknowledged",
        }

    except HTTPException:

        db.rollback()

        raise

    except SQLAlchemyError:

        db.rollback()

        logger.exception(
            "Error al reconocer la alarma"
        )

        raise HTTPException(
            status_code=503,
            detail="No se ha podido reconocer la alarma",
        )

    except Exception:

        db.rollback()

        raise

# ==================================================
# 10. ESTADO DEL SERVICIO DE ALARMAS
# ==================================================

@router.get("/services/alarms/status")

def get_alarm_service_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:

        resultado = obtener_estado_servicio(
            db,
            ALARM_SERVICE,
        )

        # Los usuarios normales solamente
        # necesitan conocer el estado operativo.

        if current_user.role != "admin":

            campos_permitidos = {

                "service_name",

                "estado_real",

                "operativo",

                "last_heartbeat",

                "last_success",

                "segundos_desde_heartbeat",

                "segundos_desde_exito",
            }

            resultado = {

                clave: valor

                for clave, valor in resultado.items()

                if clave in campos_permitidos
            }

        return resultado

    except SQLAlchemyError:

        db.rollback()

        raise HTTPException(
            status_code=503,
            detail=(
                "No se puede confirmar el estado "
                "del servicio de alarmas"
            ),
        )
