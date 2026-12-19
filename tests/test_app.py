import io
import os
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.directory import (
    enrich_triage_result,
    find_nearest_ward_by_gps,
    find_ward_by_locality,
    is_within_pune_bounds,
    load_directory,
)
from app.gemini_service import InvalidImageError, normalize_image_bytes
from app.main import app
from app.schemas import GeminiTriageSchema

client = TestClient(app)


def make_test_image_bytes(width: int = 800, height: int = 600, fmt: str = "JPEG") -> bytes:
    img = Image.new("RGB", (width, height), color=(90, 95, 102))
    draw = ImageDraw.Draw(img)
    # Draw dark irregular pothole-like ellipse on asphalt background
    draw.ellipse((220, 220, 580, 440), fill=(28, 25, 24), outline=(180, 175, 160), width=4)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_pune_directory_completeness():
    directory = load_directory()
    assert directory["city"] == "Pune"
    assert len(directory["wards"]) == 15

    ward_ids = {w["ward_id"] for w in directory["wards"]}
    assert len(ward_ids) == 15
    for ward in directory["wards"]:
        assert "@punecorporation.org" in ward["email"]
        assert len(ward["localities"]) >= 5
        assert "lat" in ward["centroid"] and "lng" in ward["centroid"]

    helpline_numbers = {h["number"] for h in directory["emergency_helplines"]}
    assert "1800-1030-222" in helpline_numbers
    assert "1912" in helpline_numbers
    assert "112" in helpline_numbers

    depts = directory["departments"]
    assert depts["msedcl_pune"]["agency"] == "MSEDCL"
    assert depts["pune_traffic_police"]["agency"] == "PUNE_TRAFFIC_POLICE"


def test_locality_and_gps_ward_resolution():
    kothrud = find_ward_by_locality("Kothrud")
    assert kothrud is not None
    assert kothrud["ward_id"] == "kothrud_bavdhan"

    viman = find_ward_by_locality("Viman Nagar")
    assert viman is not None
    assert viman["ward_id"] == "nagar_road_vadgaonsheri"

    ward, dist_km = find_nearest_ward_by_gps(18.5074, 73.8077)
    assert ward["ward_id"] == "kothrud_bavdhan"
    assert dist_km < 1.0
    assert is_within_pune_bounds(18.5074, 73.8077) is True
    assert is_within_pune_bounds(19.0760, 72.8777) is False  # Mumbai


def test_gemini_schema_is_clean_for_interactions_api():
    schema = GeminiTriageSchema.model_json_schema()
    assert schema["type"] == "object"
    required = set(schema["required"])
    for key in (
        "is_valid_civic_hazard",
        "hazard_category",
        "severity",
        "is_emergency",
        "safety_warning",
        "ward_id",
        "department_key",
        "complaint_mr",
        "complaint_hi",
        "complaint_en",
    ):
        assert key in required


def test_deterministic_msedcl_transformer_enrichment():
    sample_ai = GeminiTriageSchema(
        is_valid_civic_hazard=True,
        hazard_category="open_transformer_box",
        hazard_title="Exposed Live Feeder Pillar on Footpath",
        visual_observations=[
            "Metal transformer cabinet doors missing at pedestrian waist height",
            "Uninsulated copper busbars exposed near wet pavement",
        ],
        severity="CRITICAL",
        severity_score=10,
        is_emergency=True,
        safety_warning="Stay at least 3 meters away, avoid touching metal railings, and call MSEDCL 1912 immediately.",
        agency="MSEDCL",
        ward_id="shivajinagar_ghole_road",
        department_key="msedcl_pune",
        routing_rationale="Distribution transformers fall under MSEDCL Pune Zone jurisdiction rather than PMC.",
        email_subject="[CRITICAL SAFETY] Open Transformer Box at FC Road, Shivajinagar",
        complaint_mr="प्रति, कार्यकारी अभियंता, महावितरण पुणे...",
        complaint_hi="सेवा में, कार्यकारी अभियंता, महावितरण पुणे...",
        complaint_en="To, The Executive Engineer, MSEDCL Pune Zone...",
    )
    enriched = enrich_triage_result(
        ai_result=sample_ai,
        locality="FC Road",
        landmark="Near Goodluck Chowk",
        lat=18.5210,
        lng=73.8415,
        model_used="gemini-4-hydrogen",
        interaction_id="test-interaction-1",
        latency_ms=1420,
    )
    assert enriched.agency == "MSEDCL"
    assert enriched.to_email == "customercare@mahadiscom.in"
    assert "shivajinagar@punecorporation.org" in enriched.cc_email
    assert enriched.recommended_helplines[0].number == "1912"
    assert enriched.sla_hours == 2


def test_image_normalization_and_validation():
    oversized_png = Image.new("RGBA", (2400, 1800), color=(120, 130, 140, 255))
    buf = io.BytesIO()
    oversized_png.save(buf, format="PNG")

    norm_bytes, mime = normalize_image_bytes(buf.getvalue(), "image/png")
    assert mime == "image/jpeg"
    with Image.open(io.BytesIO(norm_bytes)) as checked:
        assert max(checked.size) <= 1600

    with pytest.raises(InvalidImageError):
        normalize_image_bytes(b"not-an-image", "text/plain")


def test_api_endpoints_and_frontend_serving(monkeypatch):
    resp_health = client.get("/health")
    assert resp_health.status_code == 200
    assert resp_health.json()["status"] == "ok"

    resp_dir = client.get("/api/directory")
    assert resp_dir.status_code == 200
    assert len(resp_dir.json()["wards"]) == 15

    resp_gps = client.get("/api/resolve-gps?lat=18.5602&lng=73.7997")
    assert resp_gps.status_code == 200
    assert resp_gps.json()["ward_id"] == "aundh_baner"

    resp_ui = client.get("/")
    assert resp_ui.status_code == 200
    assert "मराठी" in resp_ui.text
    assert "हिंदी" in resp_ui.text
    assert "mailtoDispatchLink" in resp_ui.text

    # Missing location validation -> 400
    img_bytes = make_test_image_bytes()
    resp_no_loc = client.post(
        "/api/triage",
        files={"image": ("hazard.jpg", img_bytes, "image/jpeg")},
        data={"locality": ""},
    )
    assert resp_no_loc.status_code == 400

    # Zero-mock verification: missing GEMINI_API_KEY must return 503 (never fake static data)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    resp_no_key = client.post(
        "/api/triage",
        files={"image": ("hazard.jpg", img_bytes, "image/jpeg")},
        data={"locality": "Kothrud", "landmark": "Paud Road"},
    )
    assert resp_no_key.status_code == 503
    assert "GEMINI_API_KEY" in resp_no_key.json()["detail"]


@pytest.mark.skipif(
    not os.getenv("GEMINI_API_KEY", "").strip(),
    reason="GEMINI_API_KEY not set in environment for live Gemini API integration test",
)
def test_live_gemini_triage_end_to_end():
    img_bytes = make_test_image_bytes()
    resp = client.post(
        "/api/triage",
        files={"image": ("pothole.jpg", img_bytes, "image/jpeg")},
        data={
            "locality": "Kothrud",
            "landmark": "Near Karve Statue, Paud Road",
            "citizen_note": "Deep pothole in middle lane",
        },
    )
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert payload["ward_id"] == "kothrud_bavdhan"
    assert len(payload["complaint_mr"]) > 20
    assert len(payload["complaint_hi"]) > 20
    assert len(payload["complaint_en"]) > 20
