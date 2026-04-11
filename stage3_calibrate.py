from dotenv import load_dotenv
load_dotenv()

import json
import math
import cv2

# Configuration
INPUT_JSON = "geometry.json"
INPUT_IMAGE = "floorplan.png"
OUTPUT_JSON = "geometry_calibrated.json"
REAL_WIDTH_CM = 1000  # reference width from plan scale (e.g. 10 m bar)
GRID_SNAP_CM = 5

def snap_to_grid(value, grid=GRID_SNAP_CM):
    return round(round(value / grid) * grid, 2)

def normalize_wall(wall):
    dx = abs(wall["x2"] - wall["x1"])
    dy = abs(wall["y2"] - wall["y1"])
    if dx == 0 and dy == 0:
        return None
    angle = math.degrees(math.atan2(dy, dx))
    if angle < 3:
        mid_y = (wall["y1"] + wall["y2"]) / 2
        wall["y1"] = mid_y
        wall["y2"] = mid_y
    elif angle > 87:
        mid_x = (wall["x1"] + wall["x2"]) / 2
        wall["x1"] = mid_x
        wall["x2"] = mid_x
    return wall

def calibrate():
    print("-- Stage 3: Coordinate Calibration --")

    # Source image size (pixels).
    img = cv2.imread(INPUT_IMAGE)
    img_h, img_w = img.shape[:2]
    print(f"Image dimensions: {img_w}x{img_h}px")

    with open(INPUT_JSON, "r") as f:
        geometry = json.load(f)

    # Bounding box of wall endpoints in pixel space.
    all_x = []
    all_y = []
    for wall in geometry.get("walls", []):
        all_x += [wall["x1"], wall["x2"]]
        all_y += [wall["y1"], wall["y2"]]

    if not all_x:
        raise Exception("No walls found in geometry.json")

    geo_min_x = min(all_x)
    geo_max_x = max(all_x)
    geo_min_y = min(all_y)
    geo_max_y = max(all_y)
    geo_w = geo_max_x - geo_min_x
    geo_h = geo_max_y - geo_min_y

    print(f"Geometry bbox:    x={geo_min_x:.0f}..{geo_max_x:.0f}, y={geo_min_y:.0f}..{geo_max_y:.0f}")
    print(f"Geometry size:    {geo_w:.0f}x{geo_h:.0f}px")
    print(f"Image size:       {img_w}x{img_h}px")

    if geo_max_x > img_w or geo_max_y > img_h:
        print(f"WARNING: Geometry exceeds image bounds -- rescaling to fit")

    # Map pixel coordinates through full image size so DXF aspect ratio matches the raster
    # (bbox-based Y scaling distorted layouts when walls did not span the full image height).
    pixels_per_cm = img_w / REAL_WIDTH_CM
    real_height_cm = (img_h / img_w) * REAL_WIDTH_CM
    print(f"Real dimensions:  {REAL_WIDTH_CM}cm x {real_height_cm:.0f}cm")
    print(f"Calibration:      image-relative (full {img_w}x{img_h}px -> cm)")
    print(f"Scale:            {pixels_per_cm:.4f} px/cm")

    def remap_x(px):
        return snap_to_grid((px / img_w) * REAL_WIDTH_CM)

    def remap_y(px):
        return snap_to_grid((px / img_h) * real_height_cm)

    calibrated = {
        "rooms": [],
        "walls": [],
        "doors": [],
        "windows": [],
        "meta": {
            "calibration": "image_pixels",
            "pixels_per_cm": pixels_per_cm,
            "grid_snap_cm": GRID_SNAP_CM,
            "units": "centimetres",
            "image_width_px": img_w,
            "image_height_px": img_h,
            "real_width_cm": REAL_WIDTH_CM,
            "real_height_cm": real_height_cm
        }
    }

    # Rooms
    for room in geometry.get("rooms", []):
        calibrated["rooms"].append({
            "name": room["name"],
            "cx": remap_x(room["cx"]),
            "cy": remap_y(room["cy"])
        })
    print(f"Converted {len(calibrated['rooms'])} rooms")

    # Walls
    skipped = 0
    for wall in geometry.get("walls", []):
        w = {
            "x1": remap_x(wall["x1"]),
            "y1": remap_y(wall["y1"]),
            "x2": remap_x(wall["x2"]),
            "y2": remap_y(wall["y2"])
        }
        w = normalize_wall(w)
        if w is None:
            skipped += 1
            continue
        if w["x1"] == w["x2"] and w["y1"] == w["y2"]:
            skipped += 1
            continue
        calibrated["walls"].append(w)
    print(f"Converted {len(calibrated['walls'])} walls ({skipped} skipped)")

    # Doors
    for door in geometry.get("doors", []):
        calibrated["doors"].append({
            "x": remap_x(door["x"]),
            "y": remap_y(door["y"]),
            "width": snap_to_grid(door.get("width", 90) / pixels_per_cm)
        })
    print(f"Converted {len(calibrated['doors'])} doors")

    # Windows
    for window in geometry.get("windows", []):
        calibrated["windows"].append({
            "x1": remap_x(window["x1"]),
            "y1": remap_y(window["y1"]),
            "x2": remap_x(window["x2"]),
            "y2": remap_y(window["y2"])
        })
    print(f"Converted {len(calibrated['windows'])} windows")

    with open(OUTPUT_JSON, "w") as f:
        json.dump(calibrated, f, indent=2)

    print(f"\nCalibrated geometry saved to {OUTPUT_JSON}")
    print("-- Stage 3 complete --")

if __name__ == "__main__":
    calibrate()