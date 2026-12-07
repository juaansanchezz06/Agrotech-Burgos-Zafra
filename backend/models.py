
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    ForeignKey,
    CheckConstraint,
    Index,
    text,
)

from sqlalchemy.orm import relationship

from .database import Base


# ==================================================
# USUARIOS
# ==================================================

class User(Base):

    __tablename__ = "users"

    id = Column(
        Integer,
        primary_key=True,
    )

    username = Column(
        String,
        unique=True,
        index=True,
    )

    password_hash = Column(
        String,
    )

    role = Column(
        String,
        default="user",
    )

    parcels = relationship(
        "Parcel",
        back_populates="owner",
    )


# ==================================================
# PARCELAS
# ==================================================

class Parcel(Base):

    __tablename__ = "parcels"

    __table_args__ = (
        CheckConstraint(
            "TRIM(name) <> ''",
            name="chk_parcels_name",
        ),

        Index(
            "idx_parcels_user_id",
            "user_id",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
    )

    name = Column(
        String,
        nullable=False,
    )

    location = Column(
        String,
        nullable=True,
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True,
    )

    owner = relationship(
        "User",
        back_populates="parcels",
    )

    sensors = relationship(
        "Sensor",
        back_populates="parcel",
    )


# ==================================================
# SENSORES
# ==================================================

class Sensor(Base):

    __tablename__ = "sensors"

    __table_args__ = (

        CheckConstraint(
            "TRIM(type) <> ''",
            name="chk_sensors_type",
        ),

        CheckConstraint(
            "TRIM(unit) <> ''",
            name="chk_sensors_unit",
        ),

        CheckConstraint(
            """
            threshold_low IS NULL
            OR threshold_high IS NULL
            OR threshold_low <= threshold_high
            """,
            name="chk_sensors_thresholds",
        ),

        Index(
            "idx_sensors_parcel_id",
            "parcel_id",
        ),
    )

    id = Column(
        String,
        primary_key=True,
    )

    parcel_id = Column(
        Integer,
        ForeignKey("parcels.id"),
        nullable=False,
    )

    type = Column(
        String,
        nullable=False,
    )

    unit = Column(
        String,
        nullable=False,
    )

    description = Column(
        String,
        nullable=True,
    )

    threshold_low = Column(
        Float,
        nullable=True,
    )

    threshold_high = Column(
        Float,
        nullable=True,
    )

    parcel = relationship(
        "Parcel",
        back_populates="sensors",
    )

    data = relationship(
        "SensorData",
        back_populates="sensor",
    )


# ==================================================
# MEDICIONES DE SENSORES
# ==================================================

class SensorData(Base):

    __tablename__ = "sensor_data"

    __table_args__ = (

        CheckConstraint(
            "TRIM(timestamp) <> ''",
            name="chk_sensor_data_timestamp",
        ),

        CheckConstraint(
            """
            value NOT IN (
                'NaN'::double precision,
                'Infinity'::double precision,
                '-Infinity'::double precision
            )
            """,
            name="chk_sensor_data_value_finite",
        ),

        Index(
            "idx_sensor_data_sensor_timestamp",
            "sensor_id",
            text(
                "substr(replace(timestamp, 'T', ' '), 1, 19)"
            ),
            "id",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
    )

    sensor_id = Column(
        String,
        ForeignKey("sensors.id"),
        nullable=False,
    )

    # Se mantiene como texto para conservar
    # la compatibilidad con el sistema actual.

    timestamp = Column(
        String,
        nullable=False,
    )

    value = Column(
        Float,
        nullable=False,
    )

    sensor = relationship(
        "Sensor",
        back_populates="data",
    )
