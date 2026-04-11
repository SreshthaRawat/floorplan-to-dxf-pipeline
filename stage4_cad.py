from dotenv import load_dotenv
load_dotenv()

import ezdxf
from ezdxf import colors
import json
import math

# Configuration
INPUT_JSON = "geometry_calibrated.json"
OUTPUT_DXF = "output.dxf"

def create_dxf(geometry):
    print("-- Stage 4: CAD File Generation --")

    doc = ezdxf.new(dxfversion="R2010")
    msp = doc.modelspace()

    # Layers
    doc.layers.add("WALLS",   color=colors.WHITE)
    doc.layers.add("DOORS",   color=colors.CYAN)
    doc.layers.add("WINDOWS", color=colors.YELLOW)
    doc.layers.add("LABELS",  color=colors.GREEN)

    walls_added   = 0
    doors_added   = 0
    windows_added = 0
    labels_added  = 0

    # Walls (image Y down, DXF Y up)
    for wall in geometry.get("walls", []):
        x1, y1 = wall["x1"], -wall["y1"]
        x2, y2 = wall["x2"], -wall["y2"]
        msp.add_line(
            start=(x1, y1),
            end=(x2, y2),
            dxfattribs={"layer": "WALLS", "lineweight": 50}
        )
        walls_added += 1

    # Doors: opening segment plus 90° swing arc
    for door in geometry.get("doors", []):
        x, y   = door["x"], -door["y"]
        width  = door.get("width", 90)  # cm; default if omitted
        radius = width

        msp.add_line(
            start=(x, y),
            end=(x + width, y),
            dxfattribs={"layer": "DOORS", "lineweight": 25}
        )

        msp.add_arc(
            center=(x, y),
            radius=radius,
            start_angle=0,
            end_angle=90,
            dxfattribs={"layer": "DOORS", "lineweight": 25}
        )
        doors_added += 1

    # Windows: span plus end ticks
    for window in geometry.get("windows", []):
        x1, y1 = window["x1"], -window["y1"]
        x2, y2 = window["x2"], -window["y2"]

        msp.add_line(
            start=(x1, y1),
            end=(x2, y2),
            dxfattribs={"layer": "WINDOWS", "lineweight": 25}
        )

        dx = x2 - x1
        dy = y2 - y1
        length = math.sqrt(dx*dx + dy*dy)
        if length > 0:
            tick = 15  # cm
            nx = -dy / length * tick
            ny =  dx / length * tick

            msp.add_line(
                start=(x1, y1),
                end=(x1 + nx, y1 + ny),
                dxfattribs={"layer": "WINDOWS", "lineweight": 15}
            )
            msp.add_line(
                start=(x2, y2),
                end=(x2 + nx, y2 + ny),
                dxfattribs={"layer": "WINDOWS", "lineweight": 15}
            )
        windows_added += 1

    # Room labels (proximity: centers within 150 cm; alternate +30 / -30 DXF Y among bumped rooms)
    rooms = geometry.get("rooms", [])
    centers = [(r["cx"], r["cy"]) for r in rooms]
    n_rooms = len(rooms)
    label_y_bump = []
    for i, (cx_i, cy_i) in enumerate(centers):
        bump = False
        for j, (cx_j, cy_j) in enumerate(centers):
            if i == j:
                continue
            if math.hypot(cx_i - cx_j, cy_i - cy_j) <= 150:
                bump = True
                break
        label_y_bump.append(bump)

    label_dy = [0.0] * n_rooms
    bumped_indices = [i for i in range(n_rooms) if label_y_bump[i]]
    bumped_indices.sort(key=lambda i: (centers[i][1], centers[i][0]))
    for k, i in enumerate(bumped_indices):
        label_dy[i] = 30.0 if k % 2 == 0 else -30.0

    def split_room_name_two_lines(name):
        s = name.strip()
        n = len(s)
        mid = n // 2

        slash_positions = [i for i, c in enumerate(s) if c == "/"]
        if slash_positions:
            best_pair = None
            best_score = None
            for i in slash_positions:
                left, right = s[:i].strip(), s[i + 1 :].strip()
                if not left or not right:
                    continue
                score = abs(len(left) - len(right))
                if best_score is None or score < best_score:
                    best_score = score
                    best_pair = (left, right)
            if best_pair:
                return best_pair

        if " - " in s:
            a, b = s.split(" - ", 1)
            a, b = a.strip(), b.strip()
            if a and b:
                return a, b

        hyphen_candidates = []
        for i in range(1, n - 1):
            if s[i] != "-":
                continue
            left, right = s[:i].strip(), s[i + 1 :].strip()
            if len(left) >= 3 and len(right) >= 3:
                hyphen_candidates.append(
                    (abs(len(left) - len(right)), left, right)
                )
        if hyphen_candidates:
            hyphen_candidates.sort(key=lambda t: t[0])
            return hyphen_candidates[0][1], hyphen_candidates[0][2]

        cut = s.rfind(" ", 0, mid + 1)
        if cut <= 0:
            cut = s.find(" ", mid)
        if cut <= 0 or cut >= n - 1:
            line1, line2 = s[:mid].strip(), s[mid:].strip()
        else:
            line1, line2 = s[:cut].strip(), s[cut + 1 :].strip()
        if not line1 or not line2:
            line1, line2 = s[:mid].strip(), s[mid:].strip()
        return line1, line2

    for idx, room in enumerate(rooms):
        x, y = room["cx"], -room["cy"]
        y += label_dy[idx]
        name = room["name"]
        if len(name) <= 12:
            msp.add_text(
                name,
                dxfattribs={
                    "layer": "LABELS",
                    "height": 18,
                    "insert": (x, y),
                    "halign": 1,
                    "valign": 0,
                },
            )
        else:
            h = 14
            line1, line2 = split_room_name_two_lines(name)
            msp.add_text(
                line1,
                dxfattribs={
                    "layer": "LABELS",
                    "height": h,
                    "insert": (x, y + h),
                    "halign": 1,
                    "valign": 0,
                },
            )
            msp.add_text(
                line2,
                dxfattribs={
                    "layer": "LABELS",
                    "height": h,
                    "insert": (x, y - h),
                    "halign": 1,
                    "valign": 0,
                },
            )
        labels_added += 1

    doc.saveas(OUTPUT_DXF)

    print(f"Walls added:   {walls_added}")
    print(f"Doors added:   {doors_added}")
    print(f"Windows added: {windows_added}")
    print(f"Labels added:  {labels_added}")
    print(f"\nDXF saved to {OUTPUT_DXF}")
    print("-- Stage 4 complete --")

def run():
    with open(INPUT_JSON, "r") as f:
        geometry = json.load(f)
    create_dxf(geometry)

if __name__ == "__main__":
    run()
    