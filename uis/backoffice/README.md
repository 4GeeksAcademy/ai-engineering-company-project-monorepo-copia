# Backoffice de HealthCore

Interfaz web (Next.js) para analizar el fichero de incidencias y gestionar el directorio de proveedores.

## Requisitos

- Node.js 20 o posterior
- La API en marcha (ver `services/api/README.md`)

## Arranque

1. Arranca primero la API, en el puerto 8000:

   ```bash
   cd services/api
   uv sync
   uv run seed
   uv run uvicorn app.main:app --reload
   ```

   El seed crea 15 proveedores y el usuario demo `profesor.demo@ejemplo.com` / `Demo-Proveedores-2026`.

2. En otra terminal, arranca el backoffice:

   ```bash
   cd uis/backoffice
   npm install
   npm run dev
   ```

3. Abre `http://localhost:3000`, pulsa **Seleccionar fichero CSV**, elige `scripts/incidents-healthcore.csv` y pulsa **Analizar fichero**. Con ese fichero debe verse: 100 procesados, 94 válidos, 6 inválidos y satisfacción media 3.58. El botón **Exportar CSV** descarga las métricas.

## Configuración

No hay variables obligatorias. Si la API no está en `http://127.0.0.1:8000`, copia `.env.example` a `.env.local` y cambia `HEALTHCORE_API_URL`.

## Privacidad

La pantalla y el CSV exportado solo muestran métricas agregadas. Nunca aparecen identificadores de pacientes.
