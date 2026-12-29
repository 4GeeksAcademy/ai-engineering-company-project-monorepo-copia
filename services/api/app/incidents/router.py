from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import Response

from app.core.audit import audit
from app.core.security import get_current_user
from app.incidents.analysis import AnalysisResult, CSVAnalysisError, analyze_csv
from app.incidents.schemas import AnalysisResponse


router = APIRouter(prefix="/api/incidents", tags=["incidents"])
latest_result: AnalysisResult | None = None


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_incidents(
    request: Request,
    file: UploadFile | None = File(None),
    current: dict = Depends(get_current_user),
) -> dict:
    global latest_result

    if file is None or not file.filename:
        audit("incidents.analyze", "rejected", request,
              str(current["id"]), "sin fichero")
        raise HTTPException(
            status_code=400, detail="Debes seleccionar un fichero CSV.")
    if not file.filename.lower().endswith(".csv"):
        audit("incidents.analyze", "rejected",
              request, str(current["id"]), "extension no valida")
        raise HTTPException(
            status_code=400, detail="El fichero debe tener extensión .csv.")

    content = await file.read()
    try:
        result = analyze_csv(content)
    except CSVAnalysisError as error:
        audit("incidents.analyze", "rejected",
              request, str(current["id"]), "CSV no valido")
        raise HTTPException(status_code=400, detail=str(error)) from error
    finally:
        await file.close()

    latest_result = result
    audit("incidents.analyze", "success", request, str(current["id"]))
    return result.to_dict()


@router.get("/results/export", response_model=None, response_class=Response, responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}, "description": "Resultados agregados en CSV"}})
def export_results(
    request: Request,
    current: dict = Depends(get_current_user),
) -> Response:
    if latest_result is None:
        audit("incidents.export", "not_found", request, str(current["id"]))
        raise HTTPException(
            status_code=404,
            detail="Todavía no hay resultados. Analiza un CSV primero.",
        )

    audit("incidents.export", "success", request, str(current["id"]))
    return Response(
        content=latest_result.to_csv(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="resultados_healthcore.csv"'},
    )

    lines = ["incident_id,problems"]
    for row in latest_result.invalid_rows:
        problems = "; ".join(row["problems"])
        lines.append(f'{row["incident_id"]},{problems}')
    body = "\n".join(lines)

    return Response(
        content=body,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=invalid-rows.csv"},
    )
