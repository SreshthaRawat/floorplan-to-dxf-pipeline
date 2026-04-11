from dotenv import load_dotenv
load_dotenv()

from google import genai
from google.genai import types
import json
import os

# Configuration
INPUT_IMAGE = "floorplan.png"
OUTPUT_JSON = "geometry.json"
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

def extract_geometry(image_path):
    print("-- Stage 2: Geometry Extraction via Gemini API --")

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise Exception("GEMINI_API_KEY not set in .env file")

    client = genai.Client(api_key=api_key)

    print("Loading image...")
    with open(image_path, "rb") as f:
        image_bytes = f.read()

    prompt = """You are analyzing an architectural floor plan image.

IMPORTANT: This image is wider than it is tall. The apartment is rectangular in shape,
significantly wider horizontally than vertically. Preserve this aspect ratio accurately
in all coordinates you return.

Your task is to extract all structural geometry from this floor plan.

Return ONLY a valid JSON object with this exact structure:
{
  "rooms": [
    { "name": "Living Room", "cx": 300, "cy": 250 }
  ],
  "walls": [
    { "x1": 50, "y1": 50, "x2": 950, "y2": 50 }
  ],
  "doors": [
    { "x": 200, "y": 350, "width": 30 }
  ],
  "windows": [
    { "x1": 200, "y1": 50, "x2": 260, "y2": 50 }
  ]
}

Image / exterior bounds:
- The image is 1030px wide x 780px tall
- Exterior walls run from approximately x=30 to x=1000, y=30 to y=750
- Keep all rooms and wall segments inside this exterior boundary; do not place geometry outside it

Layout and consistency:
- Trace every wall segment individually, including short walls between rooms
- Every room must be fully enclosed — verify each room has walls on all 4 sides
- The balcony is in the TOP-LEFT corner only — it does NOT span most of the plan width; it only shares part of the top edge with the main volume (narrow footprint)
- Bedroom 2 is in the BOTTOM-LEFT corner, fully enclosed and connected to the foyer wall on its right side
- Open Kitchen and Foyer / circulation (or the areas labeled similarly) must be separate rooms, each with its own closed wall loop — include the full wall along the boundary between kitchen and foyer with no gap
- Do not place any room or wall outside the exterior boundary box
- Short connector walls between rooms (like between foyer and bathroom) must be included
- Wall coordinates must be consistent — if two rooms share a wall, both sides must use the same coordinates for that wall
- Work in this order: (1) trace the exterior outline as a closed chain of wall segments around the full apartment, (2) then add all interior partition walls

Instructions:
- Identify every room and estimate its center pixel coordinate
- Identify every wall segment with start and end pixel coordinates
- Identify every door opening with its center position and approximate width in pixels
- Identify every window with start and end pixel coordinates along the wall
- All coordinates are pixel positions relative to the top-left of the image
- Be as precise as possible when estimating coordinates
- Return ONLY the JSON, no explanation, no markdown, no backticks"""

    print("Sending image to Gemini API...")

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type="image/png"),
                prompt
            ]
        )
    except Exception as e:
        msg = str(e)
        if "NOT_FOUND" in msg or "no longer available" in msg.lower():
            raise Exception(
                f"Model '{GEMINI_MODEL}' is unavailable for this API key. "
                "Set GEMINI_MODEL in .env to a current model, e.g. gemini-2.5-flash."
            ) from e
        raise

    raw = response.text
    print(f"\nRaw response:\n{raw}\n")

    cleaned_raw = raw.strip()
    if cleaned_raw.startswith("```"):  # optional ``` / ```json wrapper
        cleaned_raw = cleaned_raw.split("\n", 1)[1]
        cleaned_raw = cleaned_raw.rsplit("```", 1)[0]

    try:
        geometry = json.loads(cleaned_raw)
        with open(OUTPUT_JSON, "w") as f:
            json.dump(geometry, f, indent=2)
        print(f"Geometry saved to {OUTPUT_JSON}")
        print(f"\nSummary:")
        print(f"  Rooms found:   {len(geometry.get('rooms', []))}")
        print(f"  Walls found:   {len(geometry.get('walls', []))}")
        print(f"  Doors found:   {len(geometry.get('doors', []))}")
        print(f"  Windows found: {len(geometry.get('windows', []))}")
    except json.JSONDecodeError as e:
        print(f"JSON parsing failed: {e}")
        print("Saving raw response to geometry_raw.txt")
        with open("geometry_raw.txt", "w") as f:
            f.write(raw)

if __name__ == "__main__":
    extract_geometry(INPUT_IMAGE)
    