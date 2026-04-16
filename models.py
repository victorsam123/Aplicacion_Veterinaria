from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    usuario = db.Column(db.String(50), unique=True, nullable=False)
    correo = db.Column(db.String(120))
    password = db.Column(db.String(255), nullable=False)
    rol = db.Column(
        db.Enum("admin", "veterinario", "recepcionista", name="roles_usuario"),
        default="recepcionista",
        nullable=False
    )
    activo = db.Column(db.Boolean, default=True, nullable=False)

    consultas_realizadas = db.relationship(
        "Consulta",
        back_populates="usuario",
        lazy=True
    )

    def set_password(self, password_plano):
        self.password = generate_password_hash(password_plano)

    def check_password(self, password_plano):
        return check_password_hash(self.password, password_plano)


class Propietario(db.Model):
    __tablename__ = "propietarios"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    apellido = db.Column(db.String(100), nullable=False)
    cedula = db.Column(db.String(30))
    telefono = db.Column(db.String(30))
    direccion = db.Column(db.String(255))
    correo = db.Column(db.String(120))

    mascotas = db.relationship(
        "Mascota",
        back_populates="propietario",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy=True
    )

    citas = db.relationship(
        "Cita",
        back_populates="propietario",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy=True
    )


class Mascota(db.Model):
    __tablename__ = "mascotas"

    id = db.Column(db.Integer, primary_key=True)
    propietario_id = db.Column(
        db.Integer,
        db.ForeignKey("propietarios.id", ondelete="CASCADE"),
        nullable=False
    )
    nombre = db.Column(db.String(100), nullable=False)
    especie = db.Column(db.String(50), nullable=False)
    raza = db.Column(db.String(100))
    sexo = db.Column(db.String(20))
    color = db.Column(db.String(50))
    fecha_nacimiento = db.Column(db.Date)
    peso = db.Column(db.Float)
    observaciones = db.Column(db.Text)

    propietario = db.relationship(
        "Propietario",
        back_populates="mascotas"
    )

    consultas = db.relationship(
        "Consulta",
        back_populates="mascota",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy=True
    )

    vacunas = db.relationship(
        "Vacuna",
        back_populates="mascota",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy=True
    )

    citas = db.relationship(
        "Cita",
        back_populates="mascota",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy=True
    )


class Consulta(db.Model):
    __tablename__ = "consultas"

    id = db.Column(db.Integer, primary_key=True)
    mascota_id = db.Column(
        db.Integer,
        db.ForeignKey("mascotas.id", ondelete="CASCADE"),
        nullable=False
    )
    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False
    )
    fecha = db.Column(db.DateTime, default=db.func.now(), nullable=False)
    motivo = db.Column(db.Text, nullable=False)
    diagnostico = db.Column(db.Text)
    tratamiento = db.Column(db.Text)
    observaciones = db.Column(db.Text)
    prioridad = db.Column(db.String(20), default="Media")

    mascota = db.relationship(
        "Mascota",
        back_populates="consultas"
    )

    usuario = db.relationship(
        "Usuario",
        back_populates="consultas_realizadas"
    )


class Vacuna(db.Model):
    __tablename__ = "vacunas"

    id = db.Column(db.Integer, primary_key=True)
    mascota_id = db.Column(
        db.Integer,
        db.ForeignKey("mascotas.id", ondelete="CASCADE"),
        nullable=False
    )
    nombre_vacuna = db.Column(db.String(100), nullable=False)
    dosis = db.Column(db.String(50))
    fecha_aplicacion = db.Column(db.Date, nullable=False)
    proxima_dosis = db.Column(db.Date)
    estado = db.Column(db.String(20), default="Aplicada")
    observaciones = db.Column(db.Text)

    mascota = db.relationship(
        "Mascota",
        back_populates="vacunas"
    )


class Cita(db.Model):
    __tablename__ = "citas"

    id = db.Column(db.Integer, primary_key=True)
    mascota_id = db.Column(
        db.Integer,
        db.ForeignKey("mascotas.id", ondelete="CASCADE"),
        nullable=False
    )
    propietario_id = db.Column(
        db.Integer,
        db.ForeignKey("propietarios.id", ondelete="CASCADE"),
        nullable=False
    )
    fecha = db.Column(db.Date, nullable=False)
    hora = db.Column(db.Time, nullable=False)
    motivo = db.Column(db.Text, nullable=False)
    estado = db.Column(db.String(20), default="Pendiente")
    observaciones = db.Column(db.Text)

    mascota = db.relationship(
        "Mascota",
        back_populates="citas"
    )

    propietario = db.relationship(
        "Propietario",
        back_populates="citas"
    )