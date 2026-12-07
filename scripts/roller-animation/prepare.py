"""Export the animation meshes from NICE STEP files. Units are millimetres."""
import argparse
from pathlib import Path
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.StlAPI import StlAPI_Writer

def export(shape, path):
    BRepMesh_IncrementalMesh(shape, 0.035, False, 0.16, True).Perform()
    writer = StlAPI_Writer()
    writer.ASCIIMode = False
    if not writer.Write(shape, str(path)):
        raise RuntimeError(f"Cannot export {path}")

def cylinder(radius, height, origin=(0, 0, 0), axis=(0, 0, 1)):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*origin), gp_Dir(*axis)), radius, height).Shape()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step_directory", type=Path)
    parser.add_argument("bearing", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    parts = {
        "hub": "NICE-07-05-001", "pulley": "NICE-07-05-003",
        "shaft-0": "NICE-07-05-004", "shaft-1": "NICE-07-05-005", "shaft-2": "NICE-07-05-006",
        "m3-22": "Socket button head screw M3x0.5 x 22",
        "ring": "90154A273_External Retaining Ring", "m3": "Socket button head screw M3x0.5 x 35",
        "short": "Round_M5_10_Bolt", "axial": "Socket_M5_10_Bolt",
    }
    sources = {key: args.step_directory / f"Main - {name}.step" for key, name in parts.items()}
    sources["bearing"] = args.bearing
    for key, source in sources.items():
        reader = STEPControl_Reader()
        if reader.ReadFile(str(source)) != IFSelect_RetDone or not reader.TransferRoots():
            raise ValueError(f"Cannot read {source}")
        export(reader.OneShape(), args.output / f"{key}.stl")
    # Short sample of tube; the shoulder is at z=1.5 and the four hub holes at z=11.5.
    tube = BRepAlgoAPI_Cut(cylinder(17.5, 72, (0, 0, 1.5)), cylinder(15.55, 74, (0, 0, 0.5))).Shape()
    for axis in [(1, 0, 0), (0, 1, 0)]:
        origin = (-20 * axis[0], -20 * axis[1], 11.5)
        tube = BRepAlgoAPI_Cut(tube, cylinder(2.75, 40, origin, axis)).Shape()
    export(tube, args.output / "tube.stl")

if __name__ == "__main__":
    main()
