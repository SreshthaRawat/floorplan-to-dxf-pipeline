from dotenv import load_dotenv
load_dotenv()

import ezdxf
from ezdxf import colors
import json
import math

# -- CONFIG --
INPUT_JSON = "geometry_calibrated.json"
OUTPUT_DXF = "output.dxf"

def create_dxf(geometry):
    print("-- Stage 4: CAD File Generation --")

    doc = ezdxf.new(dxfversion="R2010")
    msp = doc.modelspace()

    # -- LAYERS --
    doc.layers.add("WALLS",   color=colors.WHITE)
    doc.layers.add("DOORS",   color=colors.CYAN)
    doc.layers.add("WINDOWS", color=colors.YELLOW)
    doc.layers.add("LABELS",  color=colors.GREEN)

    walls_added   = 0
    doors_added   = 0
    windows_added = 0
    labels_added  = 0

    # -- WALLS --
    for wall in geometry.get("walls", []):
        x1, y1 = wall["x1"], -wall["y1"]  # flip Y axis (DXF Y goes up, image Y goes down)
        x2, y2 = wall["x2"], -wall["y2"]
        msp.add_line(
            start=(x1, y1),
            end=(x2, y2),
            dxfattribs={"layer": "WALLS", "lineweight": 50}
        )
        walls_added += 1

    # -- DOORS --
    # Draw door as a line (opening) + arc (swing radius)
    for door in geometry.get("doors", []):
        x, y   = door["x"], -door["y"]
        width  = door.get("width", 90)  # default 90cm if missing
        radius = width

        # Door opening line
        msp.add_line(
            start=(x, y),
            end=(x + width, y),
            dxfattribs={"layer": "DOORS", "lineweight": 25}
        )

        # Door swing arc
        msp.add_arc(
            center=(x, y),
            radius=radius,
            start_angle=0,
            end_angle=90,
            dxfattribs={"layer": "DOORS", "lineweight": 25}
        )
        doors_added += 1

    # -- WINDOWS --
    for window in geometry.get("windows", []):
        x1, y1 = window["x1"], -window["y1"]
        x2, y2 = window["x2"], -window["y2"]

        # Window line
        msp.add_line(
            start=(x1, y1),
            end=(x2, y2),
            dxfattribs={"layer": "WINDOWS", "lineweight": 25}
        )

        # Small perpendicular tick marks at each end to indicate window
        dx = x2 - x1
        dy = y2 - y1
        length = math.sqrt(dx*dx + dy*dy)
        if length > 0:
            tick = 15  # tick length in cm
            nx = -dy / length * tick  # perpendicular direction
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

    # -- ROOM LABELS --
    for room in geometry.get("rooms", []):
        x, y = room["cx"], -room["cy"]
        msp.add_text(
            room["name"],
            dxfattribs={
                "layer": "LABELS",
                "height": 20,  # text height in cm
                "insert": (x, y),
                "halign": 1,   # center aligned
                "valign": 0
            }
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
    