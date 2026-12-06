"""Schematic landmarks in the existing SUMO network's local coordinates."""

import math
import xml.etree.ElementTree as ET

import field_net as fn


def world(origin, point):
    """Express offsets along Gwangnaru-ro (E) and Neungdong-ro (N)."""
    u, v = point
    _, _, ex, ey, _, _ = fn.ARM_SPECS["E"]
    _, _, nx, ny, _, _ = fn.ARM_SPECS["N"]
    return origin[0] + u * ex + v * nx, origin[1] + u * ey + v * ny


def rectangle(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def district_shapes():
    blocks = [
        ("campus", "#e8e2d2", rectangle(-148, 18, 129, 130)),
        ("park", "#bcd4ab", rectangle(18, 18, 135, 143)),
        ("south-west", "#e3dfd4", rectangle(-153, -145, 133, 125)),
        ("south-east", "#eadfd5", rectangle(18, -145, 135, 125)),
        ("park-plaza", "#d9e1c2", rectangle(18, 24, 35, 29)),
        ("park-walk-east", "#edf0d8", rectangle(24, 42, 124, 5)),
        ("park-walk-north", "#edf0d8", rectangle(57, 45, 5, 100)),
        ("campus-walk", "#f4ede0", rectangle(-117, 28, 97, 6)),
    ]
    buildings = [
        (-84, 40, 19, 17, "#ae8a77"), (-57, 35, 19, 13, "#c5a390"),
        (-82, 66, 24, 16, "#a0917e"), (-53, 61, 20, 14, "#bd9f85"),
        (-33, 51, 10, 22, "#a18c76"), (-78, 94, 36, 20, "#b68f7f"),
        (-40, -45, 13, 24, "#ad9e92"), (-63, -39, 14, 17, "#b2a49b"),
        (-88, -49, 16, 25, "#c4aea0"), (-49, -75, 18, 19, "#b2a49b"),
        (22, -45, 19, 19, "#af9a8d"), (46, -42, 15, 19, "#b2a49b"),
        (67, -51, 17, 24, "#bda494"), (38, -74, 30, 18, "#bcaa9c"),
    ]
    for i, (x, y, w, h, roof) in enumerate(buildings):
        blocks.extend(((f"shade-{i}", "#89847a", rectangle(x + 2, y - 2, w, h)),
                       (f"roof-{i}", roof, rectangle(x, y, w, h)),
                       (f"rooflight-{i}", "#dbccc0", rectangle(x + 2, y + h - 3, w - 4, 1))))
    trees = [(25, 55), (34, 61), (46, 56), (46, 73), (49, 89), (70, 57), (87, 58),
             (76, 78), (91, 79), (100, 56), (113, 74), (95, 99), (74, 101),
             (-23, 41), (-26, 78), (-62, 59), (-96, 34), (-31, -48), (23, -66)]
    for i, (x, y) in enumerate(trees):
        radius = 3.5
        points = [(x + radius * math.cos(k * math.tau / 10),
                   y + radius * math.sin(k * math.tau / 10)) for k in range(10)]
        blocks.append((f"tree-{i}", "#729a72", points))
    return blocks


# Relative positions from campus and park directions. Footprints are schematic.
PLACES = (
    ("Sejong University", "세종대학교", (-62, 43)),
    ("Children's Grand Park", "어린이대공원", (58, 46)),
    ("Exit 6", "6번", (-19, 23)),
    ("Exit 1", "1번", (19, 23)),
    ("Line 7 Station", "어린이대공원역 · 7호선", (35, -29)),
)


def write_gui_layers(folder, origin):
    overlays = ET.Element("additional")
    for i, (name, color, points) in enumerate(district_shapes()):
        shape = " ".join(f"{x:.2f},{y:.2f}" for x, y in (world(origin, p) for p in points))
        ET.SubElement(overlays, "poly", id=name, color=color, shape=shape, fill="1",
                      layer=str(-20 + i * .05))
    for i, (name, _, point) in enumerate(PLACES):
        x, y = world(origin, point)
        ET.SubElement(overlays, "poi", id=f"place-{i}", type=name, x=f"{x:.2f}", y=f"{y:.2f}",
                      color="25,102,116", layer="3", width="1.25", height="1.25")
    additional = folder / "landmarks.add.xml"
    fn.xml_write(additional, overlays)
    settings = ET.Element("viewsettings")
    scheme = ET.SubElement(settings, "scheme", name="Campus")
    ET.SubElement(scheme, "background", backgroundColor="222,230,220")
    ET.SubElement(scheme, "vehicles", vehicleMode="10", vehicleQuality="2")
    ET.SubElement(scheme, "persons", personMode="0", personQuality="2",
                  person_minSize="5.0", person_exaggeration="3.5")
    ET.SubElement(scheme, "pois", poiType_show="1", poiType_color="18,42,56",
                  poiType_size="65", poiType_constantSize="1")
    gui = folder / "landmarks.gui.xml"
    fn.xml_write(gui, settings)
    return additional, gui
