from typing import List, Literal, Optional
from pydantic import BaseModel, Field

HazardCategory = Literal[
    "pothole",
    "overflowing_garbage",
    "broken_streetlight",
    "fallen_tree",
    "waterlogging",
    "footpath_encroachment",
    "open_transformer_box",
    "other_civic_hazard",
    "not_a_hazard",
]

SeverityLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]

AgencyType = Literal[
    "PMC",
    "MSEDCL",
    "PUNE_TRAFFIC_POLICE",
    "JOINT_PMC_TRAFFIC",
]

WardIdLiteral = Literal[
    "yerawada_kalas_dhanori",
    "nagar_road_vadgaonsheri",
    "dhole_patil_road",
    "aundh_baner",
    "shivajinagar_ghole_road",
    "kothrud_bavdhan",
    "warje_karvenagar",
    "sinhagad_road",
    "dhankawadi_sahakarnagar",
    "bibwewadi",
    "kondhwa_yewalewadi",
    "wanowrie_ramtekdi",
    "hadapsar_mundhwa",
    "bhavani_peth",
    "kasba_vishrambaugwada",
]

DepartmentKeyLiteral = Literal[
    "pmc_road",
    "pmc_swm",
    "pmc_electrical",
    "pmc_garden_disaster",
    "pmc_drainage",
    "pmc_encroachment_traffic",
    "msedcl_pune",
    "pune_traffic_police",
]


class GeminiTriageSchema(BaseModel):
    """Strict flat JSON Schema passed to client.interactions.create response_format."""

    is_valid_civic_hazard: bool = Field(
        description="True if the uploaded image clearly shows a street, civic infrastructure, sanitation, traffic, or public utility hazard."
    )
    hazard_category: HazardCategory = Field(
        description="Primary detected street hazard category."
    )
    hazard_title: str = Field(
        description="Crisp 4 to 9 word headline summarizing the specific hazard seen in the photo."
    )
    visual_observations: List[str] = Field(
        description="2 to 4 concrete visual observations from the photo (size, depth, exposed wires, traffic lane blockage, standing water, pedestrian risk)."
    )
    severity: SeverityLevel = Field(
        description="Overall public risk level: CRITICAL, HIGH, MEDIUM, or LOW."
    )
    severity_score: int = Field(
        description="Integer risk score from 1 (minor) to 10 (immediate life safety danger)."
    )
    is_emergency: bool = Field(
        description="True for immediate life/safety threats such as open transformer boxes, exposed live electrical wires, fallen trees blocking roads/powerlines, or deep waterlogging."
    )
    safety_warning: str = Field(
        description="Direct, actionable citizen safety warning if HIGH/CRITICAL/emergency (e.g., keep 3m distance, avoid wet contact, call 1912/112); empty string if routine low risk."
    )
    agency: AgencyType = Field(
        description="Responsible authority: PMC, MSEDCL (for transformers/power distribution), PUNE_TRAFFIC_POLICE, or JOINT_PMC_TRAFFIC."
    )
    ward_id: WardIdLiteral = Field(
        description="Matched PMC Regional Ward Office ID for the reported Pune locality or GPS coordinates."
    )
    department_key: DepartmentKeyLiteral = Field(
        description="Matched department or utility key from pune_civic_directory.json."
    )
    routing_rationale: str = Field(
        description="1 to 2 concise sentences explaining why this specific agency, department, and ward office hold jurisdiction."
    )
    email_subject: str = Field(
        description="Formal actionable email subject line including [URGENT/CIVIC COMPLAINT], hazard type, locality, and ward name."
    )
    complaint_mr: str = Field(
        description="Complete formal civic complaint application in natural Marathi (Devanagari script) addressed to the specific officer/department with location, visual findings, and SLA request."
    )
    complaint_hi: str = Field(
        description="Complete formal civic complaint letter in natural Hindi (Devanagari script) addressed to the specific officer/department with location, visual findings, and SLA request."
    )
    complaint_en: str = Field(
        description="Complete formal civic complaint letter in crisp official English addressed to the specific officer/department with location, visual findings, and SLA request."
    )


class EmergencyHelplineOut(BaseModel):
    label: str
    number: str
    tel_uri: str
    scope: str


class TriageResponseOut(BaseModel):
    """Enriched API response combining Gemini 4 multimodal analysis with verified directory contacts."""

    is_valid_civic_hazard: bool
    hazard_category: HazardCategory
    hazard_category_label: str
    hazard_title: str
    visual_observations: List[str]
    severity: SeverityLevel
    severity_score: int
    is_emergency: bool
    safety_warning: str

    agency: AgencyType
    agency_badge: str
    department_key: DepartmentKeyLiteral
    department_name: str
    department_name_mr: str
    department_name_hi: str

    ward_id: WardIdLiteral
    ward_number: int
    ward_name: str
    ward_name_mr: str
    ward_address: str
    ward_phone: str

    to_email: str
    cc_email: str
    sla_hours: int
    sla_label: str
    routing_rationale: str

    reported_location_display: str
    gps_coordinates: Optional[str] = None
    within_pune_bounds: Optional[bool] = None

    email_subject: str
    complaint_mr: str
    complaint_hi: str
    complaint_en: str

    recommended_helplines: List[EmergencyHelplineOut]
    model_used: str
    interaction_id: str
    latency_ms: int
