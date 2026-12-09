"""
Generic 3D Voronoi Puzzle Slicer (Model-Agnostic)
-------------------------------------------------
Slices ANY watertight Blender mesh object into `num_pieces` irregular 3D Voronoi
solid pieces with exact matching cross-sections and exports:
  - complete_glb_path (seamless unified figure)
  - pieces_glb_path   (N irregular solid pieces, each pivoted at its centroid)

Because every pair of adjacent Voronoi cells shares the exact same mathematical
bisecting plane, adjacent pieces have perfectly matching cross-sections and
assemble back into the exact original figure.
"""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree


def _sample_interior_points(
    obj: bpy.types.Object,
    target_samples: int = 2400,
    seed: int = 42,
) -> list[Vector]:
    """Sample points strictly inside the watertight mesh using BVH parity raycasts."""
    rng = random.Random(seed)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(obj, depsgraph)

    world_verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    bb_min = Vector((
        min(v.x for v in world_verts),
        min(v.y for v in world_verts),
        min(v.z for v in world_verts),
    ))
    bb_max = Vector((
        max(v.x for v in world_verts),
        max(v.y for v in world_verts),
        max(v.z for v in world_verts),
    ))

    # Ray directions for robust parity test
    ray_dir = Vector((0.613, 0.527, 0.588)).normalized()

    def is_inside(pt: Vector) -> bool:
        hits = 0
        origin = pt.copy()
        for _ in range(16):
            loc, _norm, _idx, _dist = bvh.ray_cast(origin, ray_dir)
            if loc is None:
                break
            hits += 1
            origin = loc + ray_dir * 1e-4
        return (hits % 2) == 1

    inside_pts: list[Vector] = []
    max_attempts = target_samples * 18
    for _ in range(max_attempts):
        if len(inside_pts) >= target_samples:
            break
        pt = Vector((
            rng.uniform(bb_min.x, bb_max.x),
            rng.uniform(bb_min.y, bb_max.y),
            rng.uniform(bb_min.z, bb_max.z),
        ))
        if is_inside(pt):
            inside_pts.append(pt)

    return inside_pts


def _compute_voronoi_seeds(
    interior_pts: list[Vector],
    num_pieces: int,
    seed: int = 42,
    lloyd_iters: int = 8,
) -> list[Vector]:
    """
    Generate well-balanced, irregular 3D Voronoi seed points inside the mesh volume
    using farthest-point initialization + Lloyd relaxation + organic jitter so
    cut planes are tilted at irregular angles (never aligned to axes or body parts).
    """
    rng = random.Random(seed + 1337)
    if len(interior_pts) < num_pieces:
        raise RuntimeError(f"Not enough interior samples ({len(interior_pts)}) for {num_pieces} pieces")

    # Farthest-point seeding for even volume coverage
    centers: list[Vector] = [interior_pts[rng.randrange(len(interior_pts))].copy()]
    while len(centers) < num_pieces:
        best_pt = None
        best_d2 = -1.0
        # Subsample for speed
        step = max(1, len(interior_pts) // 400)
        for pt in interior_pts[::step]:
            d2 = min((pt - c).length_squared for c in centers)
            if d2 > best_d2:
                best_d2 = d2
                best_pt = pt
        centers.append(best_pt.copy())

    # Lloyd relaxation (3D k-means) to equalize piece sizes
    for _ in range(lloyd_iters):
        sums = [Vector((0.0, 0.0, 0.0)) for _ in range(num_pieces)]
        counts = [0] * num_pieces
        for pt in interior_pts:
            best_i = 0
            best_d2 = (pt - centers[0]).length_squared
            for i in range(1, num_pieces):
                d2 = (pt - centers[i]).length_squared
                if d2 < best_d2:
                    best_d2 = d2
                    best_i = i
            sums[best_i] += pt
            counts[best_i] += 1
        for i in range(num_pieces):
            if counts[i] > 0:
                centers[i] = sums[i] / counts[i]

    # Add small asymmetric organic jitter so planes are never axis-aligned or symmetric
    for i in range(num_pieces):
        centers[i] += Vector((
            rng.uniform(-0.045, 0.045),
            rng.uniform(-0.045, 0.045),
            rng.uniform(-0.045, 0.045),
        ))

    return centers


def _build_voronoi_cell_mesh(
    cell_index: int,
    seeds: list[Vector],
    bb_min: Vector,
    bb_max: Vector,
    interior_mat: bpy.types.Material,
) -> bpy.types.Object:
    """Build the exact convex 3D Voronoi polyhedron for `seeds[cell_index]`."""
    bm = bmesh.new()
    margin = 0.6
    center = (bb_min + bb_max) * 0.5
    size = (bb_max - bb_min) + Vector((margin * 2, margin * 2, margin * 2))

    bmesh.ops.create_cube(bm, size=1.0)
    scale_m = Matrix.Diagonal((size.x, size.y, size.z, 1.0))
    trans_m = Matrix.Translation(center)
    bmesh.ops.transform(bm, matrix=trans_m @ scale_m, verts=bm.verts)

    si = seeds[cell_index]
    for j, sj in enumerate(seeds):
        if j == cell_index:
            continue
        mid = (si + sj) * 0.5
        normal = (sj - si).normalized()
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        res = bmesh.ops.bisect_plane(
            bm,
            geom=geom,
            dist=1e-6,
            plane_co=mid,
            plane_no=normal,
            clear_outer=True,
            clear_inner=False,
        )
        cut_edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if cut_edges:
            bmesh.ops.contextual_create(bm, geom=cut_edges)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(f"VoronoiCell_{cell_index:02d}")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(f"VoronoiCell_{cell_index:02d}", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.clear()
    obj.data.materials.append(interior_mat)
    for poly in obj.data.polygons:
        poly.material_index = 0
        poly.use_smooth = False  # Crisp flat planar Voronoi cross-sections!
    return obj


def _set_origin_to_centroid(obj: bpy.types.Object) -> None:
    """Recenter mesh vertices around bounding-box center and place object at that world position."""
    verts = obj.data.vertices
    if len(verts) == 0:
        return
    xs = [v.co.x for v in verts]
    ys = [v.co.y for v in verts]
    zs = [v.co.z for v in verts]
    centroid = Vector((
        0.5 * (min(xs) + max(xs)),
        0.5 * (min(ys) + max(ys)),
        0.5 * (min(zs) + max(zs)),
    ))
    for v in verts:
        v.co -= centroid
    obj.data.update()
    obj.location = obj.matrix_world @ centroid


def slice_model_into_voronoi_pieces(
    source_obj: bpy.types.Object,
    num_pieces: int,
    interior_mat: bpy.types.Material,
    seed: int = 2026,
) -> list[bpy.types.Object]:
    """
    Slice `source_obj` into `num_pieces` solid 3D Voronoi pieces with matching
    cross-sections. Returns the list of newly created piece objects.
    """
    world_verts = [source_obj.matrix_world @ v.co for v in source_obj.data.vertices]
    bb_min = Vector((
        min(v.x for v in world_verts),
        min(v.y for v in world_verts),
        min(v.z for v in world_verts),
    ))
    bb_max = Vector((
        max(v.x for v in world_verts),
        max(v.y for v in world_verts),
        max(v.z for v in world_verts),
    ))

    print(f"[VoronoiSlicer] Sampling interior points for {source_obj.name}...")
    interior_pts = _sample_interior_points(source_obj, target_samples=2600, seed=seed)
    print(f"[VoronoiSlicer] Sampled {len(interior_pts)} interior points.")

    seeds = _compute_voronoi_seeds(interior_pts, num_pieces=num_pieces, seed=seed, lloyd_iters=10)

    pieces: list[bpy.types.Object] = []
    for i in range(num_pieces):
        cell_obj = _build_voronoi_cell_mesh(i, seeds, bb_min, bb_max, interior_mat)

        # Duplicate source object
        piece_mesh = source_obj.data.copy()
        piece_obj = bpy.data.objects.new(f"Piece_{i:02d}", piece_mesh)
        piece_obj.matrix_world = source_obj.matrix_world.copy()
        bpy.context.collection.objects.link(piece_obj)

        # Ensure interior material is also present in material slots for clean transfer
        if interior_mat.name not in [m.name for m in piece_obj.data.materials if m]:
            piece_obj.data.materials.append(interior_mat)

        # Exact Boolean INTERSECT with convex Voronoi cell
        mod = piece_obj.modifiers.new(name="VoronoiCut", type="BOOLEAN")
        mod.operation = "INTERSECT"
        mod.solver = "EXACT"
        mod.use_self = False
        mod.object = cell_obj

        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = piece_obj.evaluated_get(depsgraph)
        result_mesh = bpy.data.meshes.new_from_object(eval_obj)

        old_mesh = piece_obj.data
        piece_obj.modifiers.clear()
        piece_obj.data = result_mesh
        bpy.data.meshes.remove(old_mesh)

        # Remove temporary Voronoi cell
        cell_mesh = cell_obj.data
        bpy.data.objects.remove(cell_obj, do_unlink=True)
        bpy.data.meshes.remove(cell_mesh)

        # Keep exterior faces smooth and interior cut faces crisp/flat
        interior_slot = -1
        for slot_idx, mat in enumerate(piece_obj.data.materials):
            if mat and mat.name == interior_mat.name:
                interior_slot = slot_idx
                break
        for poly in piece_obj.data.polygons:
            poly.use_smooth = poly.material_index != interior_slot

        _set_origin_to_centroid(piece_obj)
        vert_count = len(piece_obj.data.vertices)
        poly_count = len(piece_obj.data.polygons)
        print(f"  -> {piece_obj.name}: {vert_count} verts, {poly_count} polys, loc={tuple(round(c, 3) for c in piece_obj.location)}")
        if vert_count < 4:
            raise RuntimeError(f"Piece_{i:02d} generated empty geometry! Adjust seed.")
        piece_world_verts = [piece_obj.location + v.co for v in piece_obj.data.vertices]
        p_min = Vector((min(v.x for v in piece_world_verts), min(v.y for v in piece_world_verts), min(v.z for v in piece_world_verts)))
        p_max = Vector((max(v.x for v in piece_world_verts), max(v.y for v in piece_world_verts), max(v.z for v in piece_world_verts)))
        tol = 0.05
        if (
            p_min.x < bb_min.x - tol or p_max.x > bb_max.x + tol
            or p_min.y < bb_min.y - tol or p_max.y > bb_max.y + tol
            or p_min.z < bb_min.z - tol or p_max.z > bb_max.z + tol
        ):
            raise RuntimeError(
                f"Piece_{i:02d} exceeded source bounding box (inverted boolean)! "
                f"piece=[{tuple(round(c,2) for c in p_min)}..{tuple(round(c,2) for c in p_max)}] "
                f"source=[{tuple(round(c,2) for c in bb_min)}..{tuple(round(c,2) for c in bb_max)}]"
            )
        pieces.append(piece_obj)

    return pieces


def export_glb(objects: list[bpy.types.Object], filepath: str) -> None:
    """Export only the specified objects to a GLB file (no lights/cameras)."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format="GLB",
        use_selection=True,
        export_lights=False,
        export_cameras=False,
        export_apply=True,
        export_normals=True,
        export_materials="EXPORT",
    )
    print(f"[VoronoiSlicer] Exported {filepath} ({len(objects)} object(s))")
