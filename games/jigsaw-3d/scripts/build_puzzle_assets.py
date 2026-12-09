"""
Asset Pipeline Entrypoint: Build & Slice 3D Puzzle Figurine
-----------------------------------------------------------
Run with:
  blender --background --python scripts/build_puzzle_assets.py

To plug in a different 3D character model in the future, swap the imported
`build_character_model` function (or add a CLI argument) while keeping the
generic `voronoi_slicer` completely unchanged.
"""

import os
import sys
import bpy

# Ensure workspace scripts/ directory is importable inside Blender Python
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from models.gingerbread_house import build_character_model, create_interior_material
from voronoi_slicer import slice_model_into_voronoi_pieces, export_glb


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.materials):
        bpy.data.materials.remove(block)


def main() -> None:
    clear_scene()

    workspace_root = os.path.dirname(SCRIPT_DIR)
    out_dir = os.path.join(workspace_root, "assets", "models")
    os.makedirs(out_dir, exist_ok=True)

    complete_path = os.path.join(out_dir, "gingerbread_complete.glb")
    pieces_path = os.path.join(out_dir, "gingerbread_pieces.glb")

    print("[Pipeline] Building Christmas Gingerbread House 3D model...")
    figure_obj = build_character_model()
    interior_mat = create_interior_material()

    # Export seamless complete figure
    export_glb([figure_obj], complete_path)

    # Slice into 12 irregular 3D Voronoi solid pieces
    print("[Pipeline] Slicing gingerbread house into 12 irregular 3D Voronoi pieces...")
    pieces = slice_model_into_voronoi_pieces(
        source_obj=figure_obj,
        num_pieces=12,
        interior_mat=interior_mat,
        seed=1225,
    )

    # Export all 12 pieces together
    export_glb(pieces, pieces_path)
    print("[Pipeline] Done!")


if __name__ == "__main__":
    main()
