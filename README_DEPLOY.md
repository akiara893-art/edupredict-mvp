# EduPredict MVP - Streamlit

Este proyecto es un MVP rápido de EduPredict: una plataforma de alertas tempranas para prevenir la deserción escolar.

## Archivos

- `app.py`: aplicación principal.
- `requirements.txt`: dependencias para el despliegue.
- `data/estudiantes_base.csv`: estudiantes de prueba.
- `data/instituciones.csv`: instituciones piloto.
- `data/eventos.csv`: tracking AARRR.
- `data/intervenciones.csv`: seguimientos registrados.

## Ejecutar localmente

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Desplegar en Streamlit Community Cloud

1. Crear un repositorio público en GitHub.
2. Subir estos archivos al repositorio.
3. Entrar a Streamlit Community Cloud.
4. Crear una app nueva.
5. Seleccionar el repositorio.
6. En archivo principal colocar: `app.py`.
7. Presionar Deploy.

## Flujo de prueba

1. Entrar a Inicio.
2. Abrir Dashboard de riesgo.
3. Ir a Reporte e intervención.
4. Seleccionar un estudiante con riesgo alto.
5. Generar reporte de intervención.
6. Registrar seguimiento.
7. Revisar Tracking y cohortes.
8. Registrar interés de pago o recomendación.

## Nota metodológica

Este MVP usa estrategia Mago de Oz: el riesgo se calcula mediante reglas simples, no mediante IA avanzada. Esto permite validar el valor del producto antes de invertir en desarrollo completo.
