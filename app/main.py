from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile

load_dotenv()
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.directory import (
    enrich_triage_result,
    find_nearest_ward_by_gps,
    is_within_pune_bounds,
    load_directory,
)
from app.gemini_service import (
    InvalidImageError,
    MissingAPIKeyError,
    get_configured_model,
    is_api_key_configured,
    run_gemini_civic_triage,
)
from app.schemas import TriageResponseOut

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
MAX_UPLOAD_BYTES = 12 * 1024 * 1024  # 12 MB ceiling

app = FastAPI(
    title="CivicLens Pune",
    description="Multimodal AI Civic Hazard Triage & Hyper-Local Department Router for Pune Citizens",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "civiclens-pune",
        "model": get_configured_model(),
        "api_key_configured": is_api_key_configured(),
    }


@app.get("/api/directory")
def get_civic_directory():
    directory = load_directory()
    return {
        "city": directory["city"],
        "municipal_body": directory["municipal_body"],
        "emergency_helplines": directory["emergency_helplines"],
        "wards": directory["wards"],
        "hazard_catalog": directory["hazard_catalog"],
        "departments": directory["departments"],
        "model": get_configured_model(),
        "api_key_configured": is_api_key_configured(),
    }


@app.get("/api/resolve-gps")
def resolve_gps_ward(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lng: float = Query(..., ge=-180.0, le=180.0),
):
    ward, distance_km = find_nearest_ward_by_gps(lat, lng)
    in_bounds = is_within_pune_bounds(lat, lng)
    return {
        "within_pune_bounds": in_bounds,
        "distance_km": distance_km,
        "ward_id": ward["ward_id"],
        "ward_number": ward["ward_number"],
        "ward_name": ward["ward_name"],
        "ward_name_mr": ward["ward_name_mr"],
        "suggested_locality": ward["localities"][0] if ward["localities"] else ward["ward_name"],
        "email": ward["email"],
        "phone": ward["phone"],
    }


@app.post("/api/triage", response_model=TriageResponseOut)
async def triage_street_hazard(
    image: UploadFile = File(..., description="Street hazard photo (JPEG, PNG, WEBP)"),
    locality: str = Form("", description="Pune locality or neighborhood"),
    landmark: Optional[str] = Form(None, description="Optional street name or landmark"),
    lat: Optional[float] = Form(None, description="Optional browser GPS latitude"),
    lng: Optional[float] = Form(None, description="Optional browser GPS longitude"),
    citizen_note: Optional[str] = Form(None, description="Optional brief note from citizen"),
):
    clean_locality = (locality or "").strip()
    clean_landmark = (landmark or "").strip() or None
    clean_note = (citizen_note or "").strip() or None

    if not clean_locality and (lat is None or lng is None):
        raise HTTPException(
            status_code=400,
            detail="Please select a Pune locality or enable Browser GPS so we can route your complaint to the right ward.",
        )

    raw_bytes = await image.read(MAX_UPLOAD_BYTES + 1)
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Image exceeds the 12 MB upload limit. Please choose a smaller photo.",
        )

    try:
        ai_result, model_used, interaction_id, latency_ms = run_gemini_civic_triage(
            raw_image_bytes=raw_bytes,
            content_type=image.content_type,
            locality=clean_locality,
            landmark=clean_landmark,
            lat=lat,
            lng=lng,
            citizen_note=clean_note,
        )
    except InvalidImageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MissingAPIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Live Gemini API triage failed: {exc}",
        ) from exc

    return enrich_triage_result(
        ai_result=ai_result,
        locality=clean_locality,
        landmark=clean_landmark,
        lat=lat,
        lng=lng,
        model_used=model_used,
        interaction_id=interaction_id,
        latency_ms=latency_ms,
    )


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_frontend():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend bundle not found.")
    return FileResponse(str(index_path))
