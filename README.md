# CivicLens Pune 🇮🇳

**Live Demo:** [https://civiclens-pune-533148731223.asia-south1.run.app/](https://civiclens-pune-533148731223.asia-south1.run.app/)  
**Repository:** [Gaurav2212007/Gemini-4-Sprints-civiclens-pune-Hackathon](https://github.com/Gaurav2212007/Gemini-4-Sprints-civiclens-pune-Hackathon)

**Mobile-First Multimodal AI Civic Triage & Hyper-Local 15-Ward Department Router for Pune Citizens**  
*Built for Gemini 4 Sprints Pune · Powered by the `google-genai` Interactions API (`client.interactions.create`)*

---

## Key Capabilities

1. **Live Multimodal Street Hazard Analysis**: Upload or snap a photo of a street hazard (**pothole, overflowing garbage, broken streetlight, fallen tree, waterlogging, footpath encroachment, or open transformer box**). Gemini 4 (`gemini-4-hydrogen`) inspects visual severity (`1–10`), extracts concrete street evidence, and rejects non-hazard photos cleanly.
2. **Hyper-Local Pune Jurisdiction Grounding (`data/pune_civic_directory.json`)**:
   - Covers all **15 PMC Regional Ward Offices** across 100+ Pune neighborhoods + Haversine browser GPS lookup.
   - Distinguishes **PMC Municipal Departments** (`Road`, `Solid Waste`, `Electrical`, `Garden/Disaster`, `Stormwater Drainage`, `Anti-Encroachment`) from non-PMC utilities like **MSEDCL (`1912`)** for open transformer boxes/live wires and **Pune City Traffic Police (`112` / `020-26208225`)**.
   - Deterministic post-AI contact enrichment guarantees verified official email addresses, ward phones, and SLAs (zero hallucinated contacts).
3. **High-Risk Public Safety Alerts**: Prominent emergency banner with one-tap click-to-call buttons (`1800-1030-222`, `1912`, `112`) whenever electrical, flooding, or road-blocking hazards are detected.
4. **Trilingual Formal Complaint Generation (`मराठी` · `हिंदी` · `English`)**: Instant language tabs with live editable text, **One-Tap Copy Draft**, prefilled **`mailto:` Dispatch**, and **Gmail Web** compose fallback.

---

## Local Setup & Run (Windows PowerShell)

```powershell
git clone [https://github.com/Gaurav2212007/Gemini-4-Sprints-civiclens-pune-Hackathon.git](https://github.com/Gaurav2212007/Gemini-4-Sprints-civiclens-pune-Hackathon.git)
cd Gemini-4-Sprints-civiclens-pune-Hackathon

# 1. Create & activate virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies (includes google-genai >= 3.8.0)
pip install -r requirements.txt

# 3. Configure your live Gemini API key (NO hardcoded keys or mocks)
$env:GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
$env:GEMINI_MODEL = "gemini-4-hydrogen"

# 4. Start the FastAPI server on port 8080
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
