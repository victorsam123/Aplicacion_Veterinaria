from flask import Flask, render_template, request, redirect, url_for, flash, abort, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from datetime import datetime, date, timedelta
from sqlalchemy import or_

from config import Config
from models import db, Usuario, Propietario, Mascota, Consulta, Vacuna, Cita

from io import BytesIO
from flask import send_file
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.login_message = "Debes iniciar sesión para acceder."
login_manager.init_app(app)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(Usuario, int(user_id))


def solo_admin():
    if current_user.rol != "admin":
        abort(403)


def actualizar_estados_vacunas():
    hoy = date.today()
    vacunas = Vacuna.query.all()

    for vacuna in vacunas:
        if vacuna.proxima_dosis:
            if vacuna.proxima_dosis < hoy:
                vacuna.estado = "Vencida"
            elif vacuna.proxima_dosis == hoy:
                vacuna.estado = "Pendiente"

    db.session.commit()


@app.route("/")
def inicio():
    return redirect(url_for("login"))


# =========================
# LOGIN
# =========================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario_ingresado = request.form.get("usuario", "").strip()
        password_ingresado = request.form.get("password", "").strip()

        if not usuario_ingresado or not password_ingresado:
            flash("Debes completar usuario y contraseña.", "danger")
            return redirect(url_for("login"))

        usuario = Usuario.query.filter_by(usuario=usuario_ingresado).first()

        if usuario and usuario.check_password(password_ingresado):
            if not usuario.activo:
                flash("El usuario está inactivo.", "danger")
                return redirect(url_for("login"))

            login_user(usuario)
            flash(f"Bienvenido, {usuario.nombre}.", "success")
            return redirect(url_for("dashboard"))

        flash("Usuario o contraseña incorrectos.", "danger")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("login"))


# =========================
# DASHBOARD
# =========================
@app.route("/dashboard")
@login_required
def dashboard():
    actualizar_estados_vacunas()

    hoy = date.today()
    en_7_dias = hoy + timedelta(days=7)

    total_propietarios = Propietario.query.count()
    total_mascotas = Mascota.query.count()
    total_perros = Mascota.query.filter(Mascota.especie.ilike("%perro%")).count()
    total_gatos = Mascota.query.filter(Mascota.especie.ilike("%gato%")).count()

    vacunas_vencidas = Vacuna.query.filter(
        Vacuna.proxima_dosis.isnot(None),
        Vacuna.proxima_dosis < hoy
    ).count()

    vacunas_hoy = Vacuna.query.filter(
        Vacuna.proxima_dosis == hoy
    ).count()

    vacunas_proximas = Vacuna.query.filter(
        Vacuna.proxima_dosis.isnot(None),
        Vacuna.proxima_dosis > hoy,
        Vacuna.proxima_dosis <= en_7_dias
    ).count()

    citas_hoy = Cita.query.filter(Cita.fecha == hoy).count()

    citas_pendientes = Cita.query.filter(
        Cita.estado == "Pendiente"
    ).count()

    mascotas_recientes = Mascota.query.order_by(Mascota.id.desc()).limit(5).all()

    proximas_citas = Cita.query.filter(
        Cita.fecha >= hoy
    ).order_by(Cita.fecha.asc(), Cita.hora.asc()).limit(5).all()

    return render_template(
        "dashboard.html",
        total_propietarios=total_propietarios,
        total_mascotas=total_mascotas,
        total_perros=total_perros,
        total_gatos=total_gatos,
        vacunas_vencidas=vacunas_vencidas,
        vacunas_hoy=vacunas_hoy,
        vacunas_proximas=vacunas_proximas,
        citas_hoy=citas_hoy,
        citas_pendientes=citas_pendientes,
        mascotas_recientes=mascotas_recientes,
        proximas_citas=proximas_citas
    )


# =========================
# PROPIETARIOS
# =========================
@app.route("/propietarios")
@login_required
def propietarios():
    q = request.args.get("q", "").strip()

    if q:
        lista = Propietario.query.filter(
            or_(
                Propietario.nombre.ilike(f"%{q}%"),
                Propietario.apellido.ilike(f"%{q}%"),
                Propietario.cedula.ilike(f"%{q}%"),
                Propietario.telefono.ilike(f"%{q}%"),
                Propietario.correo.ilike(f"%{q}%")
            )
        ).order_by(Propietario.id.desc()).all()
    else:
        lista = Propietario.query.order_by(Propietario.id.desc()).all()

    return render_template("propietarios.html", propietarios=lista, q=q)


@app.route("/propietarios/<int:id>")
@login_required
def detalle_propietario(id):
    propietario = Propietario.query.get_or_404(id)
    return render_template("propietario_detalle.html", propietario=propietario)


@app.route("/propietarios/nuevo", methods=["GET", "POST"])
@login_required
def nuevo_propietario():
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        apellido = request.form.get("apellido", "").strip()
        cedula = request.form.get("cedula", "").strip()
        telefono = request.form.get("telefono", "").strip()
        direccion = request.form.get("direccion", "").strip()
        correo = request.form.get("correo", "").strip()

        if not nombre or not apellido:
            flash("Nombre y apellido son obligatorios.", "danger")
            return redirect(url_for("nuevo_propietario"))

        nuevo = Propietario(
            nombre=nombre,
            apellido=apellido,
            cedula=cedula,
            telefono=telefono,
            direccion=direccion,
            correo=correo
        )

        db.session.add(nuevo)
        db.session.commit()
        flash("Propietario registrado correctamente.", "success")
        return redirect(url_for("propietarios"))

    return render_template("propietario_form.html", propietario=None)


@app.route("/propietarios/editar/<int:id>", methods=["GET", "POST"])
@login_required
def editar_propietario(id):
    propietario = Propietario.query.get_or_404(id)

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        apellido = request.form.get("apellido", "").strip()

        if not nombre or not apellido:
            flash("Nombre y apellido son obligatorios.", "danger")
            return redirect(url_for("editar_propietario", id=id))

        propietario.nombre = nombre
        propietario.apellido = apellido
        propietario.cedula = request.form.get("cedula", "").strip()
        propietario.telefono = request.form.get("telefono", "").strip()
        propietario.direccion = request.form.get("direccion", "").strip()
        propietario.correo = request.form.get("correo", "").strip()

        db.session.commit()
        flash("Propietario actualizado correctamente.", "success")
        return redirect(url_for("propietarios"))

    return render_template("propietario_form.html", propietario=propietario)


@app.route("/propietarios/eliminar/<int:id>", methods=["POST"])
@login_required
def eliminar_propietario(id):
    solo_admin()
    propietario = Propietario.query.get_or_404(id)
    db.session.delete(propietario)
    db.session.commit()
    flash("Propietario eliminado correctamente.", "warning")
    return redirect(url_for("propietarios"))


# =========================
# MASCOTAS
# =========================
@app.route("/mascotas")
@login_required
def mascotas():
    q = request.args.get("q", "").strip()

    if q:
        lista = Mascota.query.join(Propietario).filter(
            or_(
                Mascota.nombre.ilike(f"%{q}%"),
                Mascota.especie.ilike(f"%{q}%"),
                Mascota.raza.ilike(f"%{q}%"),
                Mascota.color.ilike(f"%{q}%"),
                Propietario.nombre.ilike(f"%{q}%"),
                Propietario.apellido.ilike(f"%{q}%")
            )
        ).order_by(Mascota.id.desc()).all()
    else:
        lista = Mascota.query.order_by(Mascota.id.desc()).all()

    return render_template("mascotas.html", mascotas=lista, q=q)


@app.route("/mascotas/nueva", methods=["GET", "POST"])
@login_required
def nueva_mascota():
    propietarios = Propietario.query.order_by(Propietario.nombre.asc()).all()

    if not propietarios:
        flash("Primero debes registrar al menos un propietario.", "warning")
        return redirect(url_for("propietarios"))

    if request.method == "POST":
        propietario_id = request.form.get("propietario_id")
        nombre = request.form.get("nombre", "").strip()
        especie = request.form.get("especie", "").strip()
        raza = request.form.get("raza", "").strip()
        sexo = request.form.get("sexo", "").strip() or None
        color = request.form.get("color", "").strip()
        fecha_nacimiento = request.form.get("fecha_nacimiento")
        peso = request.form.get("peso")
        observaciones = request.form.get("observaciones", "").strip()

        if not propietario_id or not nombre or not especie:
            flash("Propietario, nombre y especie son obligatorios.", "danger")
            return redirect(url_for("nueva_mascota"))

        try:
            fecha_convertida = datetime.strptime(fecha_nacimiento, "%Y-%m-%d").date() if fecha_nacimiento else None
        except ValueError:
            flash("La fecha de nacimiento no es válida.", "danger")
            return redirect(url_for("nueva_mascota"))

        try:
            peso_convertido = float(peso) if peso else None
        except ValueError:
            flash("El peso debe ser numérico.", "danger")
            return redirect(url_for("nueva_mascota"))

        nueva = Mascota(
            propietario_id=propietario_id,
            nombre=nombre,
            especie=especie,
            raza=raza,
            sexo=sexo,
            color=color,
            fecha_nacimiento=fecha_convertida,
            peso=peso_convertido,
            observaciones=observaciones
        )

        db.session.add(nueva)
        db.session.commit()
        flash("Mascota registrada correctamente.", "success")
        return redirect(url_for("mascotas"))

    return render_template("mascota_form.html", mascota=None, propietarios=propietarios)


@app.route("/mascotas/editar/<int:id>", methods=["GET", "POST"])
@login_required
def editar_mascota(id):
    mascota = Mascota.query.get_or_404(id)
    propietarios = Propietario.query.order_by(Propietario.nombre.asc()).all()

    if request.method == "POST":
        propietario_id = request.form.get("propietario_id")
        nombre = request.form.get("nombre", "").strip()
        especie = request.form.get("especie", "").strip()
        raza = request.form.get("raza", "").strip()
        sexo = request.form.get("sexo", "").strip() or None
        color = request.form.get("color", "").strip()
        fecha_nacimiento = request.form.get("fecha_nacimiento")
        peso = request.form.get("peso")
        observaciones = request.form.get("observaciones", "").strip()

        if not propietario_id or not nombre or not especie:
            flash("Propietario, nombre y especie son obligatorios.", "danger")
            return redirect(url_for("editar_mascota", id=id))

        try:
            fecha_convertida = datetime.strptime(fecha_nacimiento, "%Y-%m-%d").date() if fecha_nacimiento else None
        except ValueError:
            flash("La fecha de nacimiento no es válida.", "danger")
            return redirect(url_for("editar_mascota", id=id))

        try:
            peso_convertido = float(peso) if peso else None
        except ValueError:
            flash("El peso debe ser numérico.", "danger")
            return redirect(url_for("editar_mascota", id=id))

        mascota.propietario_id = propietario_id
        mascota.nombre = nombre
        mascota.especie = especie
        mascota.raza = raza
        mascota.sexo = sexo
        mascota.color = color
        mascota.fecha_nacimiento = fecha_convertida
        mascota.peso = peso_convertido
        mascota.observaciones = observaciones

        db.session.commit()
        flash("Mascota actualizada correctamente.", "success")
        return redirect(url_for("mascotas"))

    return render_template("mascota_form.html", mascota=mascota, propietarios=propietarios)


@app.route("/mascotas/<int:id>")
@login_required
def detalle_mascota(id):
    mascota = Mascota.query.get_or_404(id)
    consultas = Consulta.query.filter_by(mascota_id=mascota.id).order_by(Consulta.fecha.desc()).all()
    vacunas = Vacuna.query.filter_by(mascota_id=mascota.id).order_by(Vacuna.fecha_aplicacion.desc()).all()

    return render_template(
        "mascota_detalle.html",
        mascota=mascota,
        consultas=consultas,
        vacunas=vacunas
    )

@app.route("/mascotas/eliminar/<int:id>", methods=["POST"])
@login_required
def eliminar_mascota(id):
    solo_admin()
    mascota = Mascota.query.get_or_404(id)
    db.session.delete(mascota)
    db.session.commit()
    flash("Mascota eliminada correctamente.", "warning")
    return redirect(url_for("mascotas"))

@app.route("/mascotas/<int:id>/pdf")
@login_required
def pdf_mascota(id):
    mascota = Mascota.query.get_or_404(id)
    consultas = Consulta.query.filter_by(mascota_id=mascota.id).order_by(Consulta.fecha.desc()).all()
    vacunas = Vacuna.query.filter_by(mascota_id=mascota.id).order_by(Vacuna.fecha_aplicacion.desc()).all()

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    y = height - 40

    def escribir_titulo(texto):
        nonlocal y
        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(40, y, texto)
        y -= 24

    def escribir_subtitulo(texto):
        nonlocal y
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(40, y, texto)
        y -= 18

    def escribir_linea(texto, font="Helvetica", size=10):
        nonlocal y
        pdf.setFont(font, size)
        lineas = simpleSplit(texto, font, size, width - 80)
        for linea in lineas:
            if y < 60:
                pdf.showPage()
                y = height - 40
            pdf.drawString(40, y, linea)
            y -= 14

    def nueva_pagina_si_hace_falta(espacio=80):
        nonlocal y
        if y < espacio:
            pdf.showPage()
            y = height - 40

    # Encabezado
    escribir_titulo("Ficha de Mascota - Veterinaria Online")
    escribir_linea(f"Fecha de emisión: {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    y -= 8

    # Datos mascota
    escribir_subtitulo("Datos de la mascota")
    escribir_linea(f"ID: {mascota.id}")
    escribir_linea(f"Nombre: {mascota.nombre}")
    escribir_linea(f"Especie: {mascota.especie}")
    escribir_linea(f"Raza: {mascota.raza or '-'}")
    escribir_linea(f"Sexo: {mascota.sexo or '-'}")
    escribir_linea(f"Color: {mascota.color or '-'}")
    escribir_linea(
        f"Fecha de nacimiento: {mascota.fecha_nacimiento.strftime('%d/%m/%Y') if mascota.fecha_nacimiento else '-'}"
    )
    escribir_linea(f"Peso: {mascota.peso or '-'} kg")
    escribir_linea(f"Observaciones: {mascota.observaciones or '-'}")
    y -= 8

    # Datos propietario
    nueva_pagina_si_hace_falta()
    escribir_subtitulo("Datos del propietario")
    escribir_linea(f"Nombre: {mascota.propietario.nombre} {mascota.propietario.apellido}")
    escribir_linea(f"Cédula: {mascota.propietario.cedula or '-'}")
    escribir_linea(f"Teléfono: {mascota.propietario.telefono or '-'}")
    escribir_linea(f"Correo: {mascota.propietario.correo or '-'}")
    escribir_linea(f"Dirección: {mascota.propietario.direccion or '-'}")
    y -= 8

    # Consultas
    nueva_pagina_si_hace_falta(120)
    escribir_subtitulo("Historial clínico")
    if consultas:
        for c in consultas:
            nueva_pagina_si_hace_falta(100)
            escribir_linea(f"Consulta #{c.id} - {c.fecha.strftime('%d/%m/%Y %H:%M')}", "Helvetica-Bold", 10)
            escribir_linea(f"Veterinario: {c.usuario.nombre}")
            escribir_linea(f"Prioridad: {c.prioridad}")
            escribir_linea(f"Motivo: {c.motivo}")
            escribir_linea(f"Diagnóstico: {c.diagnostico or '-'}")
            escribir_linea(f"Tratamiento: {c.tratamiento or '-'}")
            escribir_linea(f"Observaciones: {c.observaciones or '-'}")
            y -= 6
    else:
        escribir_linea("No hay consultas registradas.")

    y -= 8

    # Vacunas
    nueva_pagina_si_hace_falta(120)
    escribir_subtitulo("Historial de vacunas")
    if vacunas:
        for v in vacunas:
            nueva_pagina_si_hace_falta(90)
            escribir_linea(f"Vacuna #{v.id} - {v.nombre_vacuna}", "Helvetica-Bold", 10)
            escribir_linea(f"Dosis: {v.dosis or '-'}")
            escribir_linea(f"Fecha de aplicación: {v.fecha_aplicacion.strftime('%d/%m/%Y')}")
            escribir_linea(
                f"Próxima dosis: {v.proxima_dosis.strftime('%d/%m/%Y') if v.proxima_dosis else '-'}"
            )
            escribir_linea(f"Estado: {v.estado}")
            escribir_linea(f"Observaciones: {v.observaciones or '-'}")
            y -= 6
    else:
        escribir_linea("No hay vacunas registradas.")

    pdf.save()
    buffer.seek(0)

    nombre_archivo = f"ficha_mascota_{mascota.id}.pdf"
    return send_file(buffer, as_attachment=True, download_name=nombre_archivo, mimetype="application/pdf")

# =========================
# CONSULTAS VETERINARIAS
# =========================
@app.route("/consultas")
@login_required
def consultas():
    q = request.args.get("q", "").strip()

    if q:
        lista = Consulta.query.join(Mascota).join(Propietario).filter(
            or_(
                Mascota.nombre.ilike(f"%{q}%"),
                Mascota.especie.ilike(f"%{q}%"),
                Propietario.nombre.ilike(f"%{q}%"),
                Propietario.apellido.ilike(f"%{q}%"),
                Consulta.motivo.ilike(f"%{q}%"),
                Consulta.diagnostico.ilike(f"%{q}%")
            )
        ).order_by(Consulta.fecha.desc()).all()
    else:
        lista = Consulta.query.order_by(Consulta.fecha.desc()).all()

    return render_template("consultas.html", consultas=lista, q=q)


@app.route("/consultas/nueva", methods=["GET", "POST"])
@login_required
def nueva_consulta():
    mascota_preseleccionada = request.args.get("mascota_id", type=int)
    mascotas = Mascota.query.order_by(Mascota.nombre.asc()).all()
    if not mascotas:
        flash("Primero debes registrar al menos una mascota.", "warning")
        return redirect(url_for("mascotas"))

    if request.method == "POST":
        mascota_id = request.form.get("mascota_id")
        motivo = request.form.get("motivo", "").strip()
        diagnostico = request.form.get("diagnostico", "").strip()
        tratamiento = request.form.get("tratamiento", "").strip()
        observaciones = request.form.get("observaciones", "").strip()
        prioridad = request.form.get("prioridad", "Media").strip()

        if not mascota_id or not motivo:
            flash("La mascota y el motivo son obligatorios.", "danger")
            return redirect(url_for("nueva_consulta"))

        nueva = Consulta(
            mascota_id=mascota_id,
            usuario_id=current_user.id,
            motivo=motivo,
            diagnostico=diagnostico,
            tratamiento=tratamiento,
            observaciones=observaciones,
            prioridad=prioridad
        )

        db.session.add(nueva)
        db.session.commit()
        flash("Consulta registrada correctamente.", "success")
        return redirect(url_for("consultas"))

    return render_template(
    "consulta_form.html",
    consulta=None,
    mascotas=mascotas,
    mascota_preseleccionada=mascota_preseleccionada
)


@app.route("/consultas/<int:id>")
@login_required
def detalle_consulta(id):
    consulta = Consulta.query.get_or_404(id)
    return render_template("consulta_detalle.html", consulta=consulta)

@app.route("/consultas/<int:id>/pdf")
@login_required
def pdf_consulta(id):
    consulta = Consulta.query.get_or_404(id)

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 40

    def escribir_titulo(texto):
        nonlocal y
        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(40, y, texto)
        y -= 24

    def escribir_subtitulo(texto):
        nonlocal y
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(40, y, texto)
        y -= 18

    def escribir_linea(texto, font="Helvetica", size=10):
        nonlocal y
        pdf.setFont(font, size)
        lineas = simpleSplit(texto, font, size, width - 80)
        for linea in lineas:
            if y < 60:
                pdf.showPage()
                y = height - 40
            pdf.drawString(40, y, linea)
            y -= 14

    escribir_titulo("Consulta Veterinaria - Veterinaria Online")
    escribir_linea(f"Fecha de emisión: {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    y -= 8

    escribir_subtitulo("Datos generales")
    escribir_linea(f"Consulta ID: {consulta.id}")
    escribir_linea(f"Fecha de consulta: {consulta.fecha.strftime('%d/%m/%Y %H:%M')}")
    escribir_linea(f"Prioridad: {consulta.prioridad}")
    escribir_linea(f"Veterinario: {consulta.usuario.nombre}")
    y -= 8

    escribir_subtitulo("Mascota")
    escribir_linea(f"Nombre: {consulta.mascota.nombre}")
    escribir_linea(f"Especie: {consulta.mascota.especie}")
    escribir_linea(f"Raza: {consulta.mascota.raza or '-'}")
    escribir_linea(f"Sexo: {consulta.mascota.sexo or '-'}")
    y -= 8

    escribir_subtitulo("Propietario")
    escribir_linea(f"Nombre: {consulta.mascota.propietario.nombre} {consulta.mascota.propietario.apellido}")
    escribir_linea(f"Teléfono: {consulta.mascota.propietario.telefono or '-'}")
    escribir_linea(f"Correo: {consulta.mascota.propietario.correo or '-'}")
    y -= 8

    escribir_subtitulo("Detalle clínico")
    escribir_linea(f"Motivo: {consulta.motivo}")
    escribir_linea(f"Diagnóstico: {consulta.diagnostico or '-'}")
    escribir_linea(f"Tratamiento: {consulta.tratamiento or '-'}")
    escribir_linea(f"Observaciones: {consulta.observaciones or '-'}")

    pdf.save()
    buffer.seek(0)

    nombre_archivo = f"consulta_{consulta.id}.pdf"
    return send_file(
        buffer,
        as_attachment=True,
        download_name=nombre_archivo,
        mimetype="application/pdf"
    )

@app.route("/consultas/editar/<int:id>", methods=["GET", "POST"])
@login_required
def editar_consulta(id):
    consulta = Consulta.query.get_or_404(id)
    mascotas = Mascota.query.order_by(Mascota.nombre.asc()).all()

    if request.method == "POST":
        mascota_id = request.form.get("mascota_id")
        motivo = request.form.get("motivo", "").strip()
        diagnostico = request.form.get("diagnostico", "").strip()
        tratamiento = request.form.get("tratamiento", "").strip()
        observaciones = request.form.get("observaciones", "").strip()
        prioridad = request.form.get("prioridad", "Media").strip()

        if not mascota_id or not motivo:
            flash("La mascota y el motivo son obligatorios.", "danger")
            return redirect(url_for("editar_consulta", id=id))

        consulta.mascota_id = mascota_id
        consulta.motivo = motivo
        consulta.diagnostico = diagnostico
        consulta.tratamiento = tratamiento
        consulta.observaciones = observaciones
        consulta.prioridad = prioridad

        db.session.commit()
        flash("Consulta actualizada correctamente.", "success")
        return redirect(url_for("consultas"))

    return render_template("consulta_form.html", consulta=consulta, mascotas=mascotas)


@app.route("/consultas/eliminar/<int:id>", methods=["POST"])
@login_required
def eliminar_consulta(id):
    solo_admin()
    consulta = Consulta.query.get_or_404(id)
    db.session.delete(consulta)
    db.session.commit()
    flash("Consulta eliminada correctamente.", "warning")
    return redirect(url_for("consultas"))

# =========================
# VACUNAS
# =========================
@app.route("/vacunas")
@login_required
def vacunas():
    actualizar_estados_vacunas()
    q = request.args.get("q", "").strip()

    if q:
        lista = Vacuna.query.join(Mascota).join(Propietario).filter(
            or_(
                Vacuna.nombre_vacuna.ilike(f"%{q}%"),
                Vacuna.estado.ilike(f"%{q}%"),
                Mascota.nombre.ilike(f"%{q}%"),
                Propietario.nombre.ilike(f"%{q}%"),
                Propietario.apellido.ilike(f"%{q}%")
            )
        ).order_by(Vacuna.fecha_aplicacion.desc()).all()
    else:
        lista = Vacuna.query.order_by(Vacuna.fecha_aplicacion.desc()).all()

    return render_template("vacunas.html", vacunas=lista, q=q)


@app.route("/vacunas/nueva", methods=["GET", "POST"])
@login_required
def nueva_vacuna():
    mascota_preseleccionada = request.args.get("mascota_id", type=int)
    mascotas = Mascota.query.order_by(Mascota.nombre.asc()).all()

    if not mascotas:
        flash("Primero debes registrar al menos una mascota.", "warning")
        return redirect(url_for("mascotas"))

    if request.method == "POST":
        mascota_id = request.form.get("mascota_id")
        nombre_vacuna = request.form.get("nombre_vacuna", "").strip()
        dosis = request.form.get("dosis", "").strip()
        fecha_aplicacion = request.form.get("fecha_aplicacion")
        proxima_dosis = request.form.get("proxima_dosis")
        estado = request.form.get("estado", "Aplicada").strip()
        observaciones = request.form.get("observaciones", "").strip()

        if not mascota_id or not nombre_vacuna or not fecha_aplicacion:
            flash("Mascota, nombre de vacuna y fecha de aplicación son obligatorios.", "danger")
            return redirect(url_for("nueva_vacuna"))

        try:
            fecha_aplicacion_convertida = datetime.strptime(fecha_aplicacion, "%Y-%m-%d").date()
        except ValueError:
            flash("La fecha de aplicación no es válida.", "danger")
            return redirect(url_for("nueva_vacuna"))

        try:
            proxima_dosis_convertida = datetime.strptime(proxima_dosis, "%Y-%m-%d").date() if proxima_dosis else None
        except ValueError:
            flash("La próxima dosis no es válida.", "danger")
            return redirect(url_for("nueva_vacuna"))

        nueva = Vacuna(
            mascota_id=mascota_id,
            nombre_vacuna=nombre_vacuna,
            dosis=dosis,
            fecha_aplicacion=fecha_aplicacion_convertida,
            proxima_dosis=proxima_dosis_convertida,
            estado=estado,
            observaciones=observaciones
        )

        db.session.add(nueva)
        db.session.commit()
        flash("Vacuna registrada correctamente.", "success")
        return redirect(url_for("vacunas"))

    return render_template(
        "vacuna_form.html",
        vacuna=None,
        mascotas=mascotas,
        mascota_preseleccionada=mascota_preseleccionada
    )


@app.route("/vacunas/<int:id>")
@login_required
def detalle_vacuna(id):
    vacuna = Vacuna.query.get_or_404(id)
    return render_template("vacuna_detalle.html", vacuna=vacuna)


@app.route("/vacunas/editar/<int:id>", methods=["GET", "POST"])
@login_required
def editar_vacuna(id):
    vacuna = Vacuna.query.get_or_404(id)
    mascotas = Mascota.query.order_by(Mascota.nombre.asc()).all()

    if request.method == "POST":
        mascota_id = request.form.get("mascota_id")
        nombre_vacuna = request.form.get("nombre_vacuna", "").strip()
        dosis = request.form.get("dosis", "").strip()
        fecha_aplicacion = request.form.get("fecha_aplicacion")
        proxima_dosis = request.form.get("proxima_dosis")
        estado = request.form.get("estado", "Aplicada").strip()
        observaciones = request.form.get("observaciones", "").strip()

        if not mascota_id or not nombre_vacuna or not fecha_aplicacion:
            flash("Mascota, nombre de vacuna y fecha de aplicación son obligatorios.", "danger")
            return redirect(url_for("editar_vacuna", id=id))

        try:
            fecha_aplicacion_convertida = datetime.strptime(fecha_aplicacion, "%Y-%m-%d").date()
        except ValueError:
            flash("La fecha de aplicación no es válida.", "danger")
            return redirect(url_for("editar_vacuna", id=id))

        try:
            proxima_dosis_convertida = datetime.strptime(proxima_dosis, "%Y-%m-%d").date() if proxima_dosis else None
        except ValueError:
            flash("La próxima dosis no es válida.", "danger")
            return redirect(url_for("editar_vacuna", id=id))

        vacuna.mascota_id = mascota_id
        vacuna.nombre_vacuna = nombre_vacuna
        vacuna.dosis = dosis
        vacuna.fecha_aplicacion = fecha_aplicacion_convertida
        vacuna.proxima_dosis = proxima_dosis_convertida
        vacuna.estado = estado
        vacuna.observaciones = observaciones

        db.session.commit()
        flash("Vacuna actualizada correctamente.", "success")
        return redirect(url_for("vacunas"))

    return render_template("vacuna_form.html", vacuna=vacuna, mascotas=mascotas, mascota_preseleccionada=None)


@app.route("/vacunas/eliminar/<int:id>", methods=["POST"])
@login_required
def eliminar_vacuna(id):
    solo_admin()
    vacuna = Vacuna.query.get_or_404(id)
    db.session.delete(vacuna)
    db.session.commit()
    flash("Vacuna eliminada correctamente.", "warning")
    return redirect(url_for("vacunas"))

# =========================
# CREAR O RESETEAR ADMIN
# =========================
# @app.route("/crear-admin")
# def crear_admin():
#     usuario = Usuario.query.filter_by(usuario="admin").first()
#
#     if usuario:
#         usuario.nombre = "Administrador"
#         usuario.correo = "admin@vet.com"
#         usuario.rol = "admin"
#         usuario.activo = True
#         usuario.set_password("123456")
#         db.session.commit()
#         return "Admin actualizado correctamente. Usuario: admin | Contraseña: 123456"
#
#     admin = Usuario(
#         nombre="Administrador",
#         usuario="admin",
#         correo="admin@vet.com",
#         rol="admin",
#         activo=True
#     )
#     admin.set_password("123456")
#
#     db.session.add(admin)
#     db.session.commit()
#
#     return "Usuario admin creado correctamente. Usuario: admin | Contraseña: 123456"

# =========================
# AGENDA / CITAS
# =========================
@app.route("/citas")
@login_required
def citas():
    q = request.args.get("q", "").strip()

    if q:
        lista = Cita.query.join(Mascota).join(Propietario).filter(
            or_(
                Mascota.nombre.ilike(f"%{q}%"),
                Propietario.nombre.ilike(f"%{q}%"),
                Propietario.apellido.ilike(f"%{q}%"),
                Cita.motivo.ilike(f"%{q}%"),
                Cita.estado.ilike(f"%{q}%")
            )
        ).order_by(Cita.fecha.asc(), Cita.hora.asc()).all()
    else:
        lista = Cita.query.order_by(Cita.fecha.asc(), Cita.hora.asc()).all()

    return render_template("citas.html", citas=lista, q=q)


@app.route("/citas/nueva", methods=["GET", "POST"])
@login_required
def nueva_cita():
    mascota_preseleccionada = request.args.get("mascota_id", type=int)
    mascotas = Mascota.query.order_by(Mascota.nombre.asc()).all()
    propietarios = Propietario.query.order_by(Propietario.nombre.asc()).all()

    if request.method == "POST":
        mascota_id = request.form.get("mascota_id")
        propietario_id = request.form.get("propietario_id")
        fecha = request.form.get("fecha")
        hora = request.form.get("hora")
        motivo = request.form.get("motivo", "").strip()
        estado = request.form.get("estado", "Pendiente")
        observaciones = request.form.get("observaciones", "").strip()

        if not mascota_id or not propietario_id or not fecha or not hora or not motivo:
            flash("Todos los campos obligatorios deben completarse.", "danger")
            return redirect(url_for("nueva_cita"))

        try:
            fecha_convertida = datetime.strptime(fecha, "%Y-%m-%d").date()
            hora_convertida = datetime.strptime(hora, "%H:%M").time()
        except ValueError:
            flash("Fecha u hora no válidas.", "danger")
            return redirect(url_for("nueva_cita"))

        nueva = Cita(
            mascota_id=mascota_id,
            propietario_id=propietario_id,
            fecha=fecha_convertida,
            hora=hora_convertida,
            motivo=motivo,
            estado=estado,
            observaciones=observaciones
        )

        db.session.add(nueva)
        db.session.commit()
        flash("Cita registrada correctamente.", "success")
        return redirect(url_for("citas"))

    mascotas_json = []
    for m in mascotas:
        mascotas_json.append({
            "id": int(m.id),
            "propietario_id": int(m.propietario.id),
            "propietario_nombre": f"{m.propietario.nombre} {m.propietario.apellido}"
        })

    return render_template(
        "cita_form.html",
        cita=None,
        mascotas=mascotas,
        propietarios=propietarios,
        mascota_preseleccionada=mascota_preseleccionada,
        mascotas_json=mascotas_json
    )

@app.route("/citas/<int:id>")
@login_required
def detalle_cita(id):
    cita = Cita.query.get_or_404(id)
    return render_template("cita_detalle.html", cita=cita)


@app.route("/citas/editar/<int:id>", methods=["GET", "POST"])
@login_required
def editar_cita(id):
    cita = Cita.query.get_or_404(id)
    mascotas = Mascota.query.order_by(Mascota.nombre.asc()).all()
    propietarios = Propietario.query.order_by(Propietario.nombre.asc()).all()

    if request.method == "POST":
        mascota_id = request.form.get("mascota_id")
        propietario_id = request.form.get("propietario_id")
        fecha = request.form.get("fecha")
        hora = request.form.get("hora")
        motivo = request.form.get("motivo", "").strip()
        estado = request.form.get("estado", "Pendiente")
        observaciones = request.form.get("observaciones", "").strip()

        if not mascota_id or not propietario_id or not fecha or not hora or not motivo:
            flash("Todos los campos obligatorios deben completarse.", "danger")
            return redirect(url_for("editar_cita", id=id))

        try:
            fecha_convertida = datetime.strptime(fecha, "%Y-%m-%d").date()
            hora_convertida = datetime.strptime(hora, "%H:%M").time()
        except ValueError:
            flash("Fecha u hora no válidas.", "danger")
            return redirect(url_for("editar_cita", id=id))

        cita.mascota_id = mascota_id
        cita.propietario_id = propietario_id
        cita.fecha = fecha_convertida
        cita.hora = hora_convertida
        cita.motivo = motivo
        cita.estado = estado
        cita.observaciones = observaciones

        db.session.commit()
        flash("Cita actualizada correctamente.", "success")
        return redirect(url_for("citas"))

    mascotas_json = [
        {
            "id": m.id,
            "propietario_id": m.propietario.id,
            "propietario_nombre": f"{m.propietario.nombre} {m.propietario.apellido}"
        }
        for m in mascotas
    ]

    return render_template(
        "cita_form.html",
        cita=cita,
        mascotas=mascotas,
        propietarios=propietarios,
        mascota_preseleccionada=None,
        mascotas_json=mascotas_json
    )


@app.route("/citas/eliminar/<int:id>", methods=["POST"])
@login_required
def eliminar_cita(id):
    solo_admin()
    cita = Cita.query.get_or_404(id)
    db.session.delete(cita)
    db.session.commit()
    flash("Cita eliminada correctamente.", "warning")
    return redirect(url_for("citas"))


# =========================
# CALENDARIO DE AGENDA
# =========================
@app.route("/agenda/calendario")
@login_required
def calendario_agenda():
    return render_template("calendario.html")


@app.route("/api/citas")
@login_required
def api_citas():
    citas = Cita.query.order_by(Cita.fecha.asc(), Cita.hora.asc()).all()
    eventos = []

    for cita in citas:
        titulo = f"{cita.hora.strftime('%H:%M')} - {cita.mascota.nombre} ({cita.estado})"

        if cita.estado == "Pendiente":
            color = "#f59e0b"
        elif cita.estado == "Realizada":
            color = "#16a34a"
        elif cita.estado == "Cancelada":
            color = "#dc2626"
        else:
            color = "#2563eb"

        eventos.append({
            "id": cita.id,
            "title": titulo,
            "start": f"{cita.fecha.strftime('%Y-%m-%d')}T{cita.hora.strftime('%H:%M:%S')}",
            "url": url_for("detalle_cita", id=cita.id),
            "backgroundColor": color,
            "borderColor": color
        })

    return jsonify(eventos)

@app.route("/reportes")
@login_required
def reportes():
    total_propietarios = Propietario.query.count()
    total_mascotas = Mascota.query.count()
    total_consultas = Consulta.query.count()
    total_vacunas = Vacuna.query.count()
    total_citas = Cita.query.count()

    return render_template(
        "reportes.html",
        total_propietarios=total_propietarios,
        total_mascotas=total_mascotas,
        total_consultas=total_consultas,
        total_vacunas=total_vacunas,
        total_citas=total_citas
    )

@app.route("/estadisticas")
@login_required
def estadisticas():
    perros = Mascota.query.filter(Mascota.especie.ilike("%perro%")).count()
    gatos = Mascota.query.filter(Mascota.especie.ilike("%gato%")).count()

    pendientes = Cita.query.filter_by(estado="Pendiente").count()
    realizadas = Cita.query.filter_by(estado="Realizada").count()
    canceladas = Cita.query.filter_by(estado="Cancelada").count()

    return render_template(
        "estadisticas.html",
        perros=perros,
        gatos=gatos,
        pendientes=pendientes,
        realizadas=realizadas,
        canceladas=canceladas
    )

@app.route("/reportes/vacunas/pdf")
@login_required
def pdf_vacunas_general():
    vacunas = Vacuna.query.all()

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    y = 800
    pdf.setFont("Helvetica", 10)

    for v in vacunas:
        pdf.drawString(40, y, f"{v.mascota.nombre} - {v.nombre_vacuna} - {v.estado}")
        y -= 15
        if y < 50:
            pdf.showPage()
            y = 800

    pdf.save()
    buffer.seek(0)
    return send_file(buffer, download_name="vacunas.pdf", as_attachment=True)

@app.route("/reportes/citas/pdf")
@login_required
def pdf_citas_general():
    citas = Cita.query.all()

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    y = 800
    pdf.setFont("Helvetica", 10)

    for c in citas:
        texto = f"{c.fecha} {c.hora} - {c.mascota.nombre} - {c.estado}"
        pdf.drawString(40, y, texto)
        y -= 15

        if y < 50:
            pdf.showPage()
            y = 800

    pdf.save()
    buffer.seek(0)
    return send_file(buffer, download_name="citas.pdf", as_attachment=True)

# =========================
# ERROR 403
# =========================
@app.errorhandler(403)
def acceso_denegado(e):
    return render_template("403.html"), 403

def inicializar_bd():
    with app.app_context():
        db.create_all()

if __name__ == "__main__":
    inicializar_bd()
    app.run(debug=True)