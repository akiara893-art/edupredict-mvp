from __future__ import annotations

from datetime import datetime, date
from pathlib import Path
from typing import Dict, Tuple

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

STUDENTS_FILE = DATA_DIR / "estudiantes_base.csv"
INSTITUTIONS_FILE = DATA_DIR / "instituciones.csv"
EVENTS_FILE = DATA_DIR / "eventos.csv"
INTERVENTIONS_FILE = DATA_DIR / "intervenciones.csv"

AARRR_MAP: Dict[str, str] = {
    "page_opened": "Adquisición",
    "demo_requested": "Adquisición",
    "school_dataset_uploaded": "Activación",
    "risk_dashboard_viewed": "Activación",
    "student_risk_profile_viewed": "Activación",
    "risk_report_generated": "Activación",
    "first_intervention_plan_generated": "Activación",
    "followup_registered": "Retención",
    "pricing_interest_submitted": "Revenue",
    "demo_referred": "Referral",
}

REQUIRED_COLUMNS = {
    "Estudiante_ID",
    "Institucion_ID",
    "Nombre",
    "Grado",
    "Seccion",
    "Asistencia_Pct",
    "Promedio_Notas",
    "Repitencia",
    "Factor_Socioeconomico",
}

st.set_page_config(
    page_title="EduPredict MVP",
    page_icon="📘",
    layout="wide",
    initial_sidebar_state="expanded",
)


def ensure_csv(path: Path, columns: list[str]) -> None:
    if not path.exists():
        pd.DataFrame(columns=columns).to_csv(path, index=False)


def read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def append_row(path: Path, row: Dict[str, object], columns: list[str]) -> None:
    ensure_csv(path, columns)
    df = read_csv(path)
    row_df = pd.DataFrame([row], columns=columns)
    df = pd.concat([df, row_df], ignore_index=True)
    df.to_csv(path, index=False)


def log_event(
    event_name: str,
    institution_id: str,
    user_role: str,
    student_id: str = "",
    cohort: str = "COHORTE_EDUPREDICT_JULIO_SEM_01",
    detail: str = "",
) -> None:
    columns = [
        "Fecha_Hora",
        "Event_Name",
        "Institucion_ID",
        "Usuario_Rol",
        "Estudiante_ID",
        "Cohorte",
        "Fase_AARRR",
        "Detalle",
    ]
    append_row(
        EVENTS_FILE,
        {
            "Fecha_Hora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Event_Name": event_name,
            "Institucion_ID": institution_id,
            "Usuario_Rol": user_role,
            "Estudiante_ID": student_id,
            "Cohorte": cohort,
            "Fase_AARRR": AARRR_MAP.get(event_name, "Otro"),
            "Detalle": detail,
        },
        columns,
    )


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    rename_map = {
        "Asistencia": "Asistencia_Pct",
        "Asistencia_%": "Asistencia_Pct",
        "Promedio": "Promedio_Notas",
        "Notas": "Promedio_Notas",
        "Factor": "Factor_Socioeconomico",
        "Socioeconomico": "Factor_Socioeconomico",
    }
    df = df.rename(columns={c: rename_map.get(c, c) for c in df.columns})
    return df


def calculate_risk(row: pd.Series) -> Tuple[int, str, str, str]:
    asistencia = float(row.get("Asistencia_Pct", 100) or 100)
    promedio = float(row.get("Promedio_Notas", 20) or 20)
    repitencia = str(row.get("Repitencia", "No")).strip().lower()
    socio = str(row.get("Factor_Socioeconomico", "Bajo riesgo")).strip().lower()

    score = 0
    reasons = []

    if asistencia < 75:
        score += 40
        reasons.append("inasistencia recurrente")
    elif asistencia < 85:
        score += 25
        reasons.append("asistencia irregular")
    elif asistencia < 90:
        score += 10
        reasons.append("asistencia en observación")

    if promedio < 11:
        score += 35
        reasons.append("rendimiento académico crítico")
    elif promedio < 13:
        score += 25
        reasons.append("bajo rendimiento académico")
    elif promedio < 15:
        score += 10
        reasons.append("rendimiento académico en observación")

    if repitencia in {"sí", "si", "yes", "1", "true"}:
        score += 15
        reasons.append("antecedente de repitencia")

    if "alto" in socio:
        score += 20
        reasons.append("factor socioeconómico crítico")
    elif "medio" in socio:
        score += 10
        reasons.append("factor socioeconómico moderado")

    score = min(score, 100)
    if score >= 70:
        level = "Alto"
        recommendation = "Citar al apoderado, asignar tutoría inmediata y realizar seguimiento semanal."
    elif score >= 40:
        level = "Medio"
        recommendation = "Programar tutoría preventiva, revisar asistencia y monitorear evolución académica."
    else:
        level = "Bajo"
        recommendation = "Mantener seguimiento regular y reforzar hábitos de asistencia."

    main_factor = reasons[0].capitalize() if reasons else "Sin factor crítico evidente"
    return score, level, main_factor, recommendation


def prepare_students(df: pd.DataFrame) -> pd.DataFrame:
    df = normalize_columns(df)
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Faltan columnas obligatorias: {', '.join(sorted(missing))}")

    df = df.copy()
    results = df.apply(calculate_risk, axis=1, result_type="expand")
    results.columns = ["Riesgo_Score", "Nivel_Riesgo", "Factor_Principal", "Recomendacion"]
    return pd.concat([df, results], axis=1)


def load_students() -> pd.DataFrame:
    return prepare_students(read_csv(STUDENTS_FILE))


def load_institutions() -> pd.DataFrame:
    return read_csv(INSTITUTIONS_FILE)


def risk_badge(level: str) -> str:
    if level == "Alto":
        return "Riesgo Alto"
    if level == "Medio":
        return "Riesgo Medio"
    return "Riesgo Bajo"


def build_report(student: pd.Series, institution_name: str) -> str:
    return f"""
REPORTE DE RIESGO - EDUPREDICT

Institución: {institution_name}
Estudiante: {student['Nombre']}
Grado y sección: {student['Grado']} - {student['Seccion']}
Nivel de riesgo: {student['Nivel_Riesgo']} ({student['Riesgo_Score']}/100)
Factor principal: {student['Factor_Principal']}

Variables revisadas:
- Asistencia: {student['Asistencia_Pct']}%
- Promedio de notas: {student['Promedio_Notas']}
- Repitencia: {student['Repitencia']}
- Factor socioeconómico: {student['Factor_Socioeconomico']}

Recomendación de intervención:
{student['Recomendacion']}

Acción sugerida:
Registrar seguimiento con tutor responsable y verificar evolución en la próxima semana.
""".strip()


institutions = load_institutions()
if institutions.empty:
    st.error("No se encontraron instituciones base. Revisa la carpeta data.")
    st.stop()

with st.sidebar:
    st.title("EduPredict")
    institution_name = st.selectbox("Institución", institutions["Institucion"].tolist())
    institution = institutions[institutions["Institucion"] == institution_name].iloc[0]
    institution_id = institution["Institucion_ID"]
    cohort = institution.get("Cohorte", "COHORTE_EDUPREDICT_JULIO_SEM_01")
    role = st.selectbox("Rol de usuario", ["Director", "Coordinador académico", "Docente tutor", "Administrador"])
    st.caption(f"Cohorte: {cohort}")
    st.divider()
    page = st.radio(
        "Navegación",
        [
            "Inicio",
            "Carga de datos",
            "Dashboard de riesgo",
            "Reporte e intervención",
            "Tracking y cohortes",
            "Pricing y referral",
            "Backstage MVP",
        ],
    )

if "page_opened_logged" not in st.session_state:
    log_event("page_opened", institution_id, role, cohort=cohort, detail="Ingreso inicial al MVP")
    st.session_state["page_opened_logged"] = True

try:
    students = load_students()
except Exception as exc:
    st.error(f"Error al cargar estudiantes: {exc}")
    st.stop()

students_inst = students[students["Institucion_ID"] == institution_id].copy()
if students_inst.empty:
    students_inst = students.copy()

st.title("EduPredict MVP")
st.caption("Plataforma de alertas tempranas para prevenir la deserción escolar")

if page == "Inicio":
    st.header("Inicio del MVP")
    col1, col2, col3 = st.columns(3)
    col1.metric("Institución", institution_name)
    col2.metric("Estudiantes analizados", len(students_inst))
    col3.metric("Cohorte", cohort)

    st.markdown(
        """
        **EduPredict** ayuda a directores, coordinadores y docentes tutores a identificar estudiantes con riesgo de abandono escolar usando variables de asistencia, rendimiento académico, repitencia y contexto socioeconómico.

        La funcionalidad central de este MVP es:
        1. revisar estudiantes en riesgo,
        2. abrir el perfil del estudiante,
        3. generar un reporte de intervención,
        4. registrar seguimiento.
        """
    )

    if st.button("Ver estudiantes en riesgo", type="primary"):
        log_event("risk_dashboard_viewed", institution_id, role, cohort=cohort, detail="CTA desde inicio")
        st.success("Evento registrado: risk_dashboard_viewed. Abre la pestaña Dashboard de riesgo desde el menú lateral.")

elif page == "Carga de datos":
    st.header("Carga de datos escolares")
    st.write("Sube un archivo CSV o Excel con las columnas mínimas requeridas. También puedes usar la data base incluida para la demo.")

    with st.expander("Ver columnas obligatorias"):
        st.code(
            "Estudiante_ID, Institucion_ID, Nombre, Grado, Seccion, Asistencia_Pct, Promedio_Notas, Repitencia, Factor_Socioeconomico",
            language="text",
        )

    uploaded_file = st.file_uploader("Subir archivo de estudiantes", type=["csv", "xlsx"])
    if uploaded_file is not None:
        try:
            if uploaded_file.name.endswith(".csv"):
                new_df = pd.read_csv(uploaded_file)
            else:
                new_df = pd.read_excel(uploaded_file)
            new_df = prepare_students(new_df)
            new_df.drop(columns=["Riesgo_Score", "Nivel_Riesgo", "Factor_Principal", "Recomendacion"]).to_csv(
                STUDENTS_FILE, index=False
            )
            log_event("school_dataset_uploaded", institution_id, role, cohort=cohort, detail=uploaded_file.name)
            st.success("Datos cargados correctamente. Ya puedes revisar el dashboard de riesgo.")
            st.dataframe(new_df, use_container_width=True)
        except Exception as exc:
            st.error(f"No se pudo procesar el archivo: {exc}")

    st.subheader("Vista rápida de la data actual")
    st.dataframe(students_inst, use_container_width=True)

elif page == "Dashboard de riesgo":
    st.header("Dashboard de estudiantes en riesgo")
    log_event("risk_dashboard_viewed", institution_id, role, cohort=cohort, detail="Vista dashboard")

    risk_counts = students_inst["Nivel_Riesgo"].value_counts().reindex(["Alto", "Medio", "Bajo"], fill_value=0)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total analizados", len(students_inst))
    c2.metric("Riesgo alto", int(risk_counts["Alto"]))
    c3.metric("Riesgo medio", int(risk_counts["Medio"]))
    c4.metric("Riesgo bajo", int(risk_counts["Bajo"]))

    st.subheader("Distribución de riesgo")
    st.bar_chart(risk_counts)

    st.subheader("Lista priorizada")
    level_filter = st.multiselect("Filtrar nivel de riesgo", ["Alto", "Medio", "Bajo"], default=["Alto", "Medio"])
    filtered = students_inst[students_inst["Nivel_Riesgo"].isin(level_filter)].copy()
    filtered["Prioridad"] = filtered["Nivel_Riesgo"].map({"Alto": 1, "Medio": 2, "Bajo": 3})
    filtered = filtered.sort_values(["Prioridad", "Riesgo_Score"], ascending=[True, False])
    st.dataframe(
        filtered[
            [
                "Estudiante_ID",
                "Nombre",
                "Grado",
                "Seccion",
                "Asistencia_Pct",
                "Promedio_Notas",
                "Nivel_Riesgo",
                "Riesgo_Score",
                "Factor_Principal",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )

elif page == "Reporte e intervención":
    st.header("Reporte e intervención")

    ordered = students_inst.sort_values("Riesgo_Score", ascending=False)
    student_label = st.selectbox(
        "Selecciona un estudiante",
        ordered.apply(lambda r: f"{r['Estudiante_ID']} - {r['Nombre']} - {risk_badge(r['Nivel_Riesgo'])}", axis=1).tolist(),
    )
    student_id = student_label.split(" - ")[0]
    student = students[students["Estudiante_ID"] == student_id].iloc[0]
    log_event("student_risk_profile_viewed", institution_id, role, student_id, cohort=cohort, detail="Perfil abierto")

    col1, col2 = st.columns([1, 1])
    with col1:
        st.subheader(student["Nombre"])
        st.metric("Nivel de riesgo", student["Nivel_Riesgo"], f"{student['Riesgo_Score']}/100")
        st.write(f"**Grado y sección:** {student['Grado']} - {student['Seccion']}")
        st.write(f"**Asistencia:** {student['Asistencia_Pct']}%")
        st.write(f"**Promedio:** {student['Promedio_Notas']}")
        st.write(f"**Repitencia:** {student['Repitencia']}")
        st.write(f"**Factor socioeconómico:** {student['Factor_Socioeconomico']}")
        st.write(f"**Factor principal:** {student['Factor_Principal']}")

    with col2:
        st.subheader("Recomendación")
        st.info(student["Recomendacion"])
        if st.button("Generar reporte de intervención", type="primary"):
            log_event("risk_report_generated", institution_id, role, student_id, cohort=cohort, detail="Reporte generado")
            log_event("first_intervention_plan_generated", institution_id, role, student_id, cohort=cohort, detail="Momento Aha")
            st.session_state["last_report"] = build_report(student, institution_name)
            st.success("Reporte generado. Este evento representa el Momento Aha del MVP.")

    if "last_report" in st.session_state:
        st.subheader("Reporte generado")
        st.text_area("Contenido del reporte", st.session_state["last_report"], height=330)
        st.download_button(
            "Descargar reporte TXT",
            data=st.session_state["last_report"].encode("utf-8"),
            file_name=f"reporte_{student_id}.txt",
            mime="text/plain",
        )

    st.divider()
    st.subheader("Registrar seguimiento")
    with st.form("intervention_form"):
        responsable = st.text_input("Responsable", value=role)
        tipo_accion = st.selectbox(
            "Tipo de acción",
            ["Llamada al apoderado", "Tutoría académica", "Visita/entrevista", "Derivación psicopedagógica", "Monitoreo semanal"],
        )
        estado = st.selectbox("Estado", ["Registrado", "En proceso", "Completado"])
        next_date = st.date_input("Próxima fecha de seguimiento", value=date.today())
        observation = st.text_area("Observación")
        submitted = st.form_submit_button("Guardar seguimiento")

    if submitted:
        columns = [
            "Fecha_Hora",
            "Institucion_ID",
            "Estudiante_ID",
            "Responsable",
            "Tipo_Accion",
            "Estado",
            "Proxima_Fecha",
            "Observacion",
        ]
        append_row(
            INTERVENTIONS_FILE,
            {
                "Fecha_Hora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "Institucion_ID": institution_id,
                "Estudiante_ID": student_id,
                "Responsable": responsable,
                "Tipo_Accion": tipo_accion,
                "Estado": estado,
                "Proxima_Fecha": str(next_date),
                "Observacion": observation,
            },
            columns,
        )
        log_event("followup_registered", institution_id, role, student_id, cohort=cohort, detail=tipo_accion)
        st.success("Seguimiento registrado correctamente.")

elif page == "Tracking y cohortes":
    st.header("Tracking conductual y cohortes")
    events = read_csv(EVENTS_FILE)
    interventions = read_csv(INTERVENTIONS_FILE)

    if events.empty:
        st.warning("Todavía no hay eventos registrados.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Eventos totales", len(events))
        c2.metric("Usuarios activados", events[events["Event_Name"] == "first_intervention_plan_generated"]["Institucion_ID"].nunique())
        c3.metric("Seguimientos", len(events[events["Event_Name"] == "followup_registered"]))
        c4.metric("Interés de pago", len(events[events["Event_Name"] == "pricing_interest_submitted"]))

        st.subheader("Eventos por fase AARRR")
        st.bar_chart(events["Fase_AARRR"].value_counts())

        st.subheader("Tabla de eventos")
        st.dataframe(events.sort_values("Fecha_Hora", ascending=False), use_container_width=True, hide_index=True)

    st.subheader("Matriz triangular de cohorte inicial")
    cohort_name = "COHORTE_EDUPREDICT_JULIO_SEM_01"
    activated_inst = set(events[events["Event_Name"] == "first_intervention_plan_generated"]["Institucion_ID"].dropna()) if not events.empty else set()
    retained_inst = set(events[events["Event_Name"] == "followup_registered"]["Institucion_ID"].dropna()) if not events.empty else set()
    total_cohort = institutions[institutions["Cohorte"] == cohort_name]["Institucion_ID"].nunique()
    activated = len(activated_inst)
    retained = len(retained_inst)
    week0 = 100 if total_cohort else 0
    week1 = round((retained / activated) * 100, 1) if activated else 0

    cohort_table = pd.DataFrame(
        [
            {
                "Cohorte": cohort_name,
                "Semana 0": f"{week0}%",
                "Semana 1": f"{week1}%" if retained else "En curso",
                "Semana 2": "Pendiente",
                "Semana 3": "Pendiente",
                "Semana 4": "Pendiente",
                "Interpretación": "La retención se confirma si vuelven a registrar seguimiento.",
            }
        ]
    )
    st.dataframe(cohort_table, use_container_width=True, hide_index=True)

    st.subheader("Seguimientos registrados")
    st.dataframe(interventions, use_container_width=True, hide_index=True)

elif page == "Pricing y referral":
    st.header("Pricing y referral")
    st.write("Esta sección registra señales de monetización y recomendación directa.")

    col1, col2, col3 = st.columns(3)
    col1.metric("Plan Básico", "S/200 / mes", "hasta 200 estudiantes")
    col2.metric("Plan Pro", "S/500 / mes", "hasta 600 estudiantes")
    col3.metric("Plan Institucional", "S/800 / mes", "soporte y reportes avanzados")

    with st.form("pricing_form"):
        selected_plan = st.selectbox("Plan de interés", ["Básico - S/200", "Pro - S/500", "Institucional - S/800"])
        decision = st.selectbox("Señal de pago", ["Solicita cotización", "Acepta reunión con decisor", "Acepta piloto pagado", "Solo interés verbal"])
        comments = st.text_area("Comentarios de pricing")
        submit_pricing = st.form_submit_button("Registrar interés de pago")

    if submit_pricing:
        log_event("pricing_interest_submitted", institution_id, role, cohort=cohort, detail=f"{selected_plan} | {decision} | {comments}")
        st.success("Interés de pago registrado.")

    st.divider()
    with st.form("referral_form"):
        referred_name = st.text_input("Institución recomendada")
        referred_contact = st.text_input("Correo o contacto referido")
        submit_referral = st.form_submit_button("Registrar recomendación")

    if submit_referral:
        detail = f"Institución referida: {referred_name} | Contacto: {referred_contact}"
        log_event("demo_referred", institution_id, role, cohort=cohort, detail=detail)
        st.success("Recomendación registrada.")

elif page == "Backstage MVP":
    st.header("Backstage: estrategia Mago de Oz")
    st.markdown(
        """
        Este MVP simula una plataforma inteligente, pero todavía no usa un modelo avanzado de IA en producción. Para validar rápido, el sistema calcula el riesgo con reglas simples basadas en asistencia, promedio, repitencia y factor socioeconómico.

        | Lo que ve el usuario | Lo que ocurre en el backstage |
        |---|---|
        | El sistema analiza estudiantes | Se aplican reglas y puntajes en Python |
        | Se genera una alerta de riesgo | El nivel se calcula como Bajo, Medio o Alto |
        | Aparece una recomendación | Se usa una plantilla según el nivel de riesgo |
        | Se genera un reporte | Se arma automáticamente con los datos del estudiante |
        | Se registra seguimiento | Se guarda en un archivo CSV interno |

        Esta estrategia permite validar si los colegios entienden y valoran el reporte antes de invertir en una IA más compleja o en una base de datos definitiva.
        """
    )

st.divider()
st.caption("MVP académico: EduPredict - Customer Development")
