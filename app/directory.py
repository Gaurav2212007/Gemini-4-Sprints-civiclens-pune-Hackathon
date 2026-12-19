import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.schemas import EmergencyHelplineOut, GeminiTriageSchema, TriageResponseOut

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "pune_civic_directory.json"


@lru_cache(maxsize=1)
def load_directory() -> Dict[str, Any]:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Pune civic directory not found at {DATA_PATH}")
    with DATA_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * radius_km * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def is_within_pune_bounds(lat: float, lng: float) -> bool:
    bbox = load_directory()["bounding_box"]
    return (
        bbox["min_lat"] <= lat <= bbox["max_lat"]
        and bbox["min_lng"] <= lng <= bbox["max_lng"]
    )


def find_nearest_ward_by_gps(lat: float, lng: float) -> Tuple[Dict[str, Any], float]:
    directory = load_directory()
    best_ward = directory["wards"][0]
    best_dist = float("inf")
    for ward in directory["wards"]:
        c = ward["centroid"]
        dist = haversine_km(lat, lng, c["lat"], c["lng"])
        if dist < best_dist:
            best_dist = dist
            best_ward = ward
    return best_ward, round(best_dist, 2)


def find_ward_by_locality(locality_text: str) -> Optional[Dict[str, Any]]:
    if not locality_text:
        return None
    directory = load_directory()
    needle = locality_text.strip().lower()

    # Exact ward_id match
    for ward in directory["wards"]:
        if ward["ward_id"].lower() == needle:
            return ward

    # Exact locality match
    for ward in directory["wards"]:
        for loc in ward["localities"]:
            if loc.lower() == needle:
                return ward

    # Substring match across localities and ward names
    for ward in directory["wards"]:
        if needle in ward["ward_name"].lower():
            return ward
        for loc in ward["localities"]:
            if needle in loc.lower() or loc.lower() in needle:
                return ward

    return None


def resolve_location_hint(
    locality: Optional[str],
    landmark: Optional[str],
    lat: Optional[float],
    lng: Optional[float],
) -> Dict[str, Any]:
    """Deterministically pre-matches a PMC regional ward from locality and/or browser GPS."""
    matched_ward = None
    distance_km = None
    in_bounds = None

    if locality:
        matched_ward = find_ward_by_locality(locality)
    if not matched_ward and landmark:
        matched_ward = find_ward_by_locality(landmark)

    if lat is not None and lng is not None:
        in_bounds = is_within_pune_bounds(lat, lng)
        gps_ward, distance_km = find_nearest_ward_by_gps(lat, lng)
        if not matched_ward:
            matched_ward = gps_ward

    return {
        "matched_ward": matched_ward,
        "gps_distance_km": distance_km,
        "within_pune_bounds": in_bounds,
    }


def build_grounding_system_instruction() -> str:
    """Builds the authoritative Pune civic grounding system instruction for Gemini 4."""
    directory = load_directory()
    wards_summary = [
        {
            "ward_id": w["ward_id"],
            "ward_name": w["ward_name"],
            "ward_name_mr": w["ward_name_mr"],
            "localities": w["localities"],
            "email": w["email"],
        }
        for w in directory["wards"]
    ]
    depts_summary = {
        k: {
            "agency": v["agency"],
            "name": v["name"],
            "email": v["email"],
            "sla_label": v["sla_label"],
            "covers_hazards": v["covers_hazards"],
        }
        for k, v in directory["departments"].items()
    }

    return f"""You are CivicLens Pune, an expert Multimodal Civic Hazard Triage & Hyper-Local Jurisdiction Router for Pune citizens.

YOUR MISSION:
1. Carefully inspect the uploaded street photo to verify whether it depicts a genuine civic/public safety hazard.
2. Assess physical hazard severity honestly from visual evidence (crater size/depth, road lane coverage, exposed electrical conductors/open feeder pillar doors, stagnant flood depth, garbage volume/leachate, dark unlit carriageway, or footpath obstruction forcing pedestrians into traffic).
3. Route jurisdiction strictly using the embedded Pune Civic Directory below:
   - Open transformer boxes, exposed distribution feeder pillars (DP), sparking overhead/underground cables -> agency="MSEDCL", department_key="msedcl_pune", is_emergency=true, severity="CRITICAL" (or "HIGH"), with an urgent safety warning to stay >= 3 meters away, avoid wet surfaces, and call MSEDCL 1912 / Emergency 112 immediately.
   - Potholes / damaged asphalt / sunken utility trenches -> agency="PMC", department_key="pmc_road".
   - Overflowing garbage bins / open dumping / biomedical or street waste -> agency="PMC", department_key="pmc_swm".
   - Broken, flickering, leaning, or dark municipal streetlights -> agency="PMC", department_key="pmc_electrical".
   - Fallen trees or dangerously hanging branches -> agency="PMC", department_key="pmc_garden_disaster" (set is_emergency=true if blocking active road lanes or touching overhead wires).
   - Street waterlogging, flooded underpasses, or overflowing/choked storm drains -> agency="PMC", department_key="pmc_drainage" (set is_emergency=true if deep water hides open manholes or submerges lanes).
   - Illegal footpath hawker/vehicle/construction encroachment blocking pedestrian right-of-way -> agency="JOINT_PMC_TRAFFIC", department_key="pmc_encroachment_traffic" (or department_key="pune_traffic_police", agency="PUNE_TRAFFIC_POLICE" if purely illegal vehicle parking/signal hazard).
   - If the photo is NOT a civic/street hazard (e.g. selfie, indoor desk, pet, meme), set is_valid_civic_hazard=false, hazard_category="not_a_hazard", severity="LOW", severity_score=1, is_emergency=false, and politely state in the draft fields that a clear street hazard photo is required before filing with PMC/MSEDCL.
4. Select the exact `ward_id` corresponding to the user's Pune locality/GPS hint.
5. Draft THREE complete, formal, respectful, ready-to-send civic complaints grounded in the specific visual details seen in THIS photo, the exact reported Pune location/landmark/GPS, the regional ward office name, and the expected SLA:
   - `complaint_mr`: Formal Marathi (शुद्ध व औपचारिक मराठी अर्जाची भाषा, उदा. "प्रति, माननीय सहाय्यक आयुक्त / कार्यकारी अभियंता... विषय: ... महोदय,").
   - `complaint_hi`: Formal Hindi (औपचारिक हिंदी शिकायत पत्र, उदा. "सेवा में, माननीय सहायक आयुक्त / कार्यकारी अभियंता... विषय: ... महोदय,").
   - `complaint_en`: Formal official English ("To, The Assistant Municipal Commissioner / Executive Engineer... Subject: ... Respected Sir/Madam,").
   Leave `[Citizen Name / नागरिक नाव]` and `[Mobile Number]` placeholders solely at the signature block.

PUNE 15 PMC REGIONAL WARD OFFICES:
{json.dumps(wards_summary, ensure_ascii=False)}

PUNE CIVIC DEPARTMENTS & NON-PMC UTILITIES:
{json.dumps(depts_summary, ensure_ascii=False)}
"""


def enrich_triage_result(
    ai_result: GeminiTriageSchema,
    locality: str,
    landmark: Optional[str],
    lat: Optional[float],
    lng: Optional[float],
    model_used: str,
    interaction_id: str,
    latency_ms: int,
) -> TriageResponseOut:
    """Merges Gemini's structured output with deterministic verified contacts from pune_civic_directory.json."""
    directory = load_directory()

    wards_by_id = {w["ward_id"]: w for w in directory["wards"]}
    ward = wards_by_id.get(ai_result.ward_id) or directory["wards"][0]

    # If user explicitly chose a known locality, ensure deterministic ward alignment
    explicit_ward = find_ward_by_locality(locality)
    if explicit_ward:
        ward = explicit_ward

    depts = directory["departments"]
    dept = depts.get(ai_result.department_key) or depts["pmc_road"]

    # Deterministic routing guard for open transformer box -> always MSEDCL
    if ai_result.hazard_category == "open_transformer_box":
        dept = depts["msedcl_pune"]

    hazard_labels = {h["key"]: h["label"] for h in directory["hazard_catalog"]}
    hazard_label = hazard_labels.get(
        ai_result.hazard_category,
        "Non-Hazard Image" if ai_result.hazard_category == "not_a_hazard" else "Civic Infrastructure Hazard",
    )

    # Compute verified To & CC email routing
    # For PMC hazards: To = Department Email, CC = Regional Ward Office Email (+ Disaster Cell if emergency)
    # For MSEDCL / Traffic Police: To = Utility/Police Email, CC = Regional Ward Office Email
    to_email = dept["email"]
    cc_candidates: List[str] = [ward["email"]]
    if dept.get("cc_central") and dept["cc_central"] not in (to_email, ward["email"]):
        cc_candidates.append(dept["cc_central"])
    cc_email = ",".join(cc_candidates)

    sla_hours = (
        dept["sla_emergency_hours"]
        if (ai_result.is_emergency or ai_result.severity in ("CRITICAL", "HIGH"))
        else dept["sla_hours"]
    )

    # Select relevant helplines (always include PMC 1800-1030-222, MSEDCL 1912, Emergency 112 prioritized by agency)
    all_helplines = {h["id"]: h for h in directory["emergency_helplines"]}
    ordered_ids = ["pmc_toll_free", "msedcl_power", "national_emergency"]
    if dept["agency"] == "MSEDCL":
        ordered_ids = ["msedcl_power", "national_emergency", "pmc_toll_free"]
    elif ai_result.hazard_category in ("fallen_tree", "waterlogging"):
        ordered_ids = ["pmc_disaster_cell", "pmc_toll_free", "national_emergency"]
    elif ai_result.is_emergency:
        ordered_ids = ["national_emergency", "pmc_toll_free", "msedcl_power"]

    recommended_helplines = [
        EmergencyHelplineOut(
            label=all_helplines[hid]["label"],
            number=all_helplines[hid]["number"],
            tel_uri=all_helplines[hid]["tel_uri"],
            scope=all_helplines[hid]["scope"],
        )
        for hid in ordered_ids
        if hid in all_helplines
    ]

    loc_parts = [p.strip() for p in [locality, landmark] if p and p.strip()]
    reported_location_display = ", ".join(loc_parts) if loc_parts else ward["ward_name"]

    gps_str = None
    in_bounds = None
    if lat is not None and lng is not None:
        gps_str = f"{lat:.5f}, {lng:.5f}"
        in_bounds = is_within_pune_bounds(lat, lng)

    clamped_score = max(1, min(10, ai_result.severity_score))

    return TriageResponseOut(
        is_valid_civic_hazard=ai_result.is_valid_civic_hazard,
        hazard_category=ai_result.hazard_category,
        hazard_category_label=hazard_label,
        hazard_title=ai_result.hazard_title,
        visual_observations=ai_result.visual_observations,
        severity=ai_result.severity,
        severity_score=clamped_score,
        is_emergency=ai_result.is_emergency,
        safety_warning=ai_result.safety_warning,
        agency=dept["agency"],
        agency_badge=dept["agency_badge"],
        department_key=dept["department_key"],
        department_name=dept["name"],
        department_name_mr=dept["name_mr"],
        department_name_hi=dept["name_hi"],
        ward_id=ward["ward_id"],
        ward_number=ward["ward_number"],
        ward_name=ward["ward_name"],
        ward_name_mr=ward["ward_name_mr"],
        ward_address=ward["address"],
        ward_phone=ward["phone"],
        to_email=to_email,
        cc_email=cc_email,
        sla_hours=sla_hours,
        sla_label=dept["sla_label"],
        routing_rationale=ai_result.routing_rationale,
        reported_location_display=reported_location_display,
        gps_coordinates=gps_str,
        within_pune_bounds=in_bounds,
        email_subject=ai_result.email_subject,
        complaint_mr=ai_result.complaint_mr,
        complaint_hi=ai_result.complaint_hi,
        complaint_en=ai_result.complaint_en,
        recommended_helplines=recommended_helplines,
        model_used=model_used,
        interaction_id=interaction_id,
        latency_ms=latency_ms,
    )
