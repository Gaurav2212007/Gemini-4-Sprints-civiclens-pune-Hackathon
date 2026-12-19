import base64
import io
import os
import time
from typing import Optional, Tuple

from google import genai
from PIL import Image, ImageOps

from app.directory import build_grounding_system_instruction, resolve_location_hint
from app.schemas import GeminiTriageSchema

DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
MAX_IMAGE_DIMENSION = 1600
SUPPORTED_DIRECT_MIMES = {"image/jpeg", "image/png", "image/webp"}


class MissingAPIKeyError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing from environment variables."""


class InvalidImageError(ValueError):
    """Raised when the uploaded file is not a valid readable image."""


def get_configured_model() -> str:
    return os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL


def is_api_key_configured() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def normalize_image_bytes(raw_bytes: bytes, content_type: Optional[str]) -> Tuple[bytes, str]:
    """Validates and normalizes uploaded street photos (EXIF orientation + max dimension cap)."""
    if not raw_bytes:
        raise InvalidImageError("Uploaded image file is empty.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            width, height = img.size
            needs_resize = max(width, height) > MAX_IMAGE_DIMENSION
            incoming_mime = (content_type or "").lower().strip()

            if not needs_resize and incoming_mime in SUPPORTED_DIRECT_MIMES and img.mode in ("RGB", "RGBA"):
                return raw_bytes, incoming_mime

            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            elif img.mode == "L":
                img = img.convert("RGB")

            if needs_resize:
                img.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION), Image.Resampling.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=86, optimize=True)
            return buf.getvalue(), "image/jpeg"
    except InvalidImageError:
        raise
    except Exception as exc:
        raise InvalidImageError(
            "Uploaded file could not be decoded as a valid image (supported: JPEG, PNG, WEBP)."
        ) from exc


def build_user_context_prompt(
    locality: str,
    landmark: Optional[str],
    lat: Optional[float],
    lng: Optional[float],
    citizen_note: Optional[str],
) -> str:
    hint = resolve_location_hint(locality=locality, landmark=landmark, lat=lat, lng=lng)
    matched_ward = hint["matched_ward"]

    lines = [
        "CITIZEN FIELD REPORT CONTEXT (PUNE, MAHARASHTRA):",
        f"- Selected / Reported Locality: {locality or 'Not specified (use GPS hint)'}",
    ]
    if landmark:
        lines.append(f"- Nearby Landmark / Street Detail: {landmark}")
    if lat is not None and lng is not None:
        bounds_note = (
            "Inside Pune metropolitan bounds"
            if hint["within_pune_bounds"]
            else "Outside core PMC bounds (still route to closest Pune ward & note coordinates)"
        )
        lines.append(f"- Browser GPS Coordinates: {lat:.5f}, {lng:.5f} ({bounds_note})")
    if matched_ward:
        dist_suffix = (
            f" (~{hint['gps_distance_km']} km from ward centroid)"
            if hint["gps_distance_km"] is not None
            else ""
        )
        lines.append(
            f"- Pre-Matched PMC Regional Ward Hint: ward_id='{matched_ward['ward_id']}' "
            f"({matched_ward['ward_name']} / {matched_ward['ward_name_mr']}){dist_suffix}"
        )
    if citizen_note:
        lines.append(f"- Additional Citizen Observation: {citizen_note}")

    lines.append(
        "\nAnalyze the attached street image, determine exact severity and safety risks, "
        "confirm the Pune jurisdiction routing, and generate formal complaints in Marathi, Hindi, and English."
    )
    return "\n".join(lines)


def run_gemini_civic_triage(
    raw_image_bytes: bytes,
    content_type: Optional[str],
    locality: str,
    landmark: Optional[str] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    citizen_note: Optional[str] = None,
) -> Tuple[GeminiTriageSchema, str, str, int]:
    """Calls the live Gemini 4 Interactions API (client.interactions.create) with strict JSON schema."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise MissingAPIKeyError(
            "GEMINI_API_KEY environment variable is not set. Configure GEMINI_API_KEY to run live Gemini triage."
        )

    normalized_bytes, mime_type = normalize_image_bytes(raw_image_bytes, content_type)
    image_b64 = base64.b64encode(normalized_bytes).decode("utf-8")

    model_name = get_configured_model()
    system_instruction = build_grounding_system_instruction()
    user_prompt = build_user_context_prompt(
        locality=locality,
        landmark=landmark,
        lat=lat,
        lng=lng,
        citizen_note=citizen_note,
    )

    client = genai.Client(api_key=api_key)
    started = time.perf_counter()

    interaction = client.interactions.create(
        model=model_name,
        system_instruction=system_instruction,
        input=[
            {
                "type": "image",
                "data": image_b64,
                "mime_type": mime_type,
            },
            {
                "type": "text",
                "text": user_prompt,
            },
        ],
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": GeminiTriageSchema.model_json_schema(),
        },
        store=False,
    )

    latency_ms = int((time.perf_counter() - started) * 1000)

    output_text = getattr(interaction, "output_text", None)
    if not output_text:
        raise RuntimeError("Gemini Interactions API returned an empty output_text response.")

    parsed = GeminiTriageSchema.model_validate_json(output_text)
    interaction_id = getattr(interaction, "id", None) or "live-interaction"
    return parsed, model_name, interaction_id, latency_ms
