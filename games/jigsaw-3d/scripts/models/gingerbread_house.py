"""
3D Puzzle Model Builder: Christmas Gingerbread House Diorama (お菓子の家とツリーのクリスマスフィギュア)
---------------------------------------------------------------------------------------------------
Builds a cute, rounded, miniature-figurine-style colorful Christmas Sweets House Diorama
watertight mesh integrating:
  - Unified Snowy Cookie-Cake Diorama Base with biscuit coaster rim, piped whipped-cream
    border, colorful marble-choco stepping stones, and cream dollops
  - Rich Confectionery Gingerbread House (center-back):
      * Warm gingerbread cookie walls + 4 striped wafer-roll / biscuit-stick corner pillars
        topped with whipped-cream dollops + piped white icing foundation beads
      * Chocolate-waffle pitched roof with raised dark-chocolate waffle grid, strawberry-pink
        icing stripes, thick piped whipped-cream ridge & scalloped dripping eaves, and rows of
        colorful glossy gumdrops / marble-choco candies
      * Stacked chocolate-wafer brick chimney with white icing mortar, melting marshmallow
        snow cap, and cute mini marshmallows
      * Front (-Y): Embossed chocolate-bar arched door with piped white icing arch, swirl,
        candy wreath & candy doorknob; biscuit/pretzel-framed glowing sugar-glass window with
        frosted sill; flower-piped round attic sugar-glass window
      * Left (-X): Striped candy cane, peppermint swirl candy, strawberry macaron & gumdrops
      * Right (+X): Plump strawberry heart cookie with icing border, biscuit-framed glowing
        sugar-glass side window, mint macaron & gumdrops
      * Back (+Y): Golden star cookie with icing border, segmented chocolate bar (板チョコ),
        twin macarons & icing accents
  - Christmas Tree (front-left): 3 snow-dusted evergreen tiers, golden star topper, bulbs
  - Presents Cluster (front-right): 3 colorful wrapped gift boxes with ribbons & bows
  - Standing Striped Candy Canes planted in the snow around the diorama

Because all elements are boolean-unioned into one solid diorama figure, every
element (house, tree, presents, candy canes) is sliced into the 12 Voronoi
puzzle pieces and assembled by the player!

Exposes:
  build_character_model() -> bpy.types.Object
  create_interior_material() -> bpy.types.Material
"""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


def _make_material(
    name: str,
    base_color: tuple[float, float, float, float],
    roughness: float = 0.78,
    metallic: float = 0.0,
    specular: float = 0.28,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = specular
        if emission_color is not None and emission_strength > 0.0:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = emission_color
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def create_interior_material() -> bpy.types.Material:
    """Warm biscuit cross-section material for Voronoi cut faces (contrasts with snow & icing)."""
    return _make_material(
        "MatteInterior",
        (0.56, 0.34, 0.16, 1.0),
        roughness=0.86,
        metallic=0.0,
        specular=0.18,
    )


def _assign_mat(obj: bpy.types.Object, mat: bpy.types.Material, smooth: bool = True) -> None:
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.material_index = 0
        poly.use_smooth = smooth


def _create_uv_sphere(
    name: str,
    location: tuple[float, float, float],
    scale: tuple[float, float, float],
    mat: bpy.types.Material,
    segments: int = 12,
    ring_count: int = 8,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=ring_count, radius=1.0)
    rot_m = Euler(rotation, "XYZ").to_matrix().to_4x4()
    scale_m = Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    trans_m = Matrix.Translation(location)
    bmesh.ops.transform(bm, matrix=trans_m @ rot_m @ scale_m, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    _assign_mat(obj, mat)
    return obj


def _create_rounded_box(
    name: str,
    location: tuple[float, float, float],
    size: tuple[float, float, float],
    bevel_width: float,
    mat: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    segments: int = 2,
) -> bpy.types.Object:
    """Create a cute rounded-corner box (watertight manifold)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    scale_m = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    bmesh.ops.transform(bm, matrix=scale_m, verts=bm.verts)
    if bevel_width > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel_width,
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    rot_m = Euler(rotation, "XYZ").to_matrix().to_4x4()
    trans_m = Matrix.Translation(location)
    bmesh.ops.transform(bm, matrix=trans_m @ rot_m, verts=bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    _assign_mat(obj, mat)
    return obj


def _create_cylinder(
    name: str,
    location: tuple[float, float, float],
    radius: float,
    depth: float,
    mat: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    segments: int = 16,
    bevel: float = 0.010,
    radius2: float | None = None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    r2 = radius if radius2 is None else radius2
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=r2,
        depth=depth,
    )
    if bevel > 0.0:
        cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        if cap_edges:
            min_r = min(radius, r2) if r2 > 0.01 else radius
            bmesh.ops.bevel(
                bm,
                geom=cap_edges,
                offset=min(bevel, min_r * 0.35, depth * 0.35),
                segments=2,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
    rot_m = Euler(rotation, "XYZ").to_matrix().to_4x4()
    trans_m = Matrix.Translation(location)
    bmesh.ops.transform(bm, matrix=trans_m @ rot_m, verts=bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    _assign_mat(obj, mat)
    return obj


def _create_extruded_2d_shape(
    name: str,
    points_2d: list[tuple[float, float]],
    thickness: float,
    bevel: float,
    location: tuple[float, float, float],
    rotation: tuple[float, float, float],
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create a watertight extruded 2D polygon (in XY, extruded along Z) with rounded edges."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    half_t = thickness * 0.5
    front_verts = [bm.verts.new(Vector((x, y, -half_t))) for x, y in points_2d]
    back_verts = [bm.verts.new(Vector((x, y, half_t))) for x, y in points_2d]

    bm.faces.new(list(reversed(front_verts)))
    bm.faces.new(back_verts)
    n = len(points_2d)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((front_verts[i], front_verts[ni], back_verts[ni], back_verts[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            segments=2,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    rot_m = Euler(rotation, "XYZ").to_matrix().to_4x4()
    trans_m = Matrix.Translation(location)
    bmesh.ops.transform(bm, matrix=trans_m @ rot_m, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    _assign_mat(obj, mat)
    return obj


def _create_house_body(
    hx: float,
    hy: float,
    hz: float,
    width: float,
    depth: float,
    wall_h: float,
    peak_h: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create the main pentagonal gingerbread house volume (walls + gable triangles)."""
    hw = width * 0.5
    profile = [
        (-hw, 0.0),
        (hw, 0.0),
        (hw, wall_h),
        (0.0, peak_h),
        (-hw, wall_h),
    ]
    return _create_extruded_2d_shape(
        "HouseBody",
        profile,
        thickness=depth,
        bevel=0.036,
        location=(hx, hy, hz),
        rotation=(math.pi * 0.5, 0.0, 0.0),
        mat=mat,
    )


def _create_wafer_corner_pillar(
    name: str,
    x: float,
    y: float,
    z_bottom: float,
    height: float,
    mat_wafer: bpy.types.Material,
    mat_stripe: bpy.types.Material,
    mat_cream: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Create a striped wafer-roll / biscuit-stick corner pillar with a whipped-cream cap."""
    parts: list[bpy.types.Object] = []
    r = 0.048
    parts.append(
        _create_cylinder(
            f"{name}_Stick",
            (x, y, z_bottom + height * 0.5),
            radius=r,
            depth=height,
            mat=mat_wafer,
            segments=14,
            bevel=0.010,
        )
    )
    # Chocolate-wafer spiral bands along the pillar
    num_bands = 5
    for k in range(num_bands):
        bz = z_bottom + 0.09 + k * ((height - 0.16) / max(1, num_bands - 1))
        parts.append(
            _create_cylinder(
                f"{name}_Band_{k}",
                (x, y, bz),
                radius=r + 0.009,
                depth=0.036,
                mat=mat_stripe,
                rotation=(0.24, 0.18, 0.0),
                segments=14,
                bevel=0.007,
            )
        )
    # Cute whipped-cream dollop at the base of the pillar
    parts.append(
        _create_uv_sphere(
            f"{name}_BaseCream",
            (x, y, z_bottom + 0.035),
            (0.068, 0.068, 0.044),
            mat_cream,
            segments=10,
            ring_count=7,
        )
    )
    return parts


def _create_whipped_cream_dollop(
    name: str,
    pos: tuple[float, float, float],
    scale: float,
    mat_cream: bpy.types.Material,
    top_mat: bpy.types.Material | None = None,
) -> list[bpy.types.Object]:
    """Create a plump 2-tier piped whipped-cream swirl dollop with optional candy/berry topper."""
    x, y, z = pos
    parts: list[bpy.types.Object] = [
        _create_uv_sphere(
            f"{name}_Base",
            (x, y, z),
            (0.068 * scale, 0.068 * scale, 0.046 * scale),
            mat_cream,
            segments=10,
            ring_count=7,
            rotation=(0.0, 0.0, 0.0),
        ),
        _create_uv_sphere(
            f"{name}_Mid",
            (x, y, z + 0.036 * scale),
            (0.046 * scale, 0.046 * scale, 0.040 * scale),
            mat_cream,
            segments=10,
            ring_count=7,
            rotation=(0.0, 0.0, 0.31),
        ),
    ]
    if top_mat is not None:
        parts.append(
            _create_uv_sphere(
                f"{name}_Top",
                (x, y, z + 0.068 * scale),
                (0.026 * scale, 0.026 * scale, 0.026 * scale),
                top_mat,
                segments=10,
                ring_count=7,
                rotation=(0.0, 0.0, 0.62),
            )
        )
    return parts


def _create_macaron(
    name: str,
    pos: tuple[float, float, float],
    radius: float,
    rotation: tuple[float, float, float],
    mat_shell: bpy.types.Material,
    mat_cream: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Create a plump 3-layer French macaron (two rounded shells + cream filling)."""
    rot_m = Euler(rotation, "XYZ").to_matrix()
    center = Vector(pos)
    off = rot_m @ Vector((0.0, 0.0, radius * 0.40))
    p_bot = center - off
    p_top = center + off
    shell_rot_a = (rotation[0], rotation[1], rotation[2] + 0.21)
    shell_rot_b = (rotation[0], rotation[1], rotation[2] + 0.47)
    return [
        _create_cylinder(
            f"{name}_Cream",
            pos,
            radius=radius * 0.92,
            depth=radius * 0.52,
            mat=mat_cream,
            rotation=rotation,
            segments=12,
            bevel=radius * 0.10,
        ),
        _create_uv_sphere(
            f"{name}_ShellA",
            (p_bot.x, p_bot.y, p_bot.z),
            (radius, radius, radius * 0.34),
            mat_shell,
            segments=12,
            ring_count=8,
            rotation=shell_rot_a,
        ),
        _create_uv_sphere(
            f"{name}_ShellB",
            (p_top.x, p_top.y, p_top.z),
            (radius, radius, radius * 0.34),
            mat_shell,
            segments=12,
            ring_count=8,
            rotation=shell_rot_b,
        ),
    ]


def _create_candy_gable_roof(
    hx: float,
    hy: float,
    hz: float,
    width: float,
    depth: float,
    wall_h: float,
    peak_h: float,
    thickness: float,
    overhang_x: float,
    overhang_y: float,
    mat_roof_base: bpy.types.Material,
    mat_waffle: bpy.types.Material,
    mat_strawberry: bpy.types.Material,
    mat_icing: bpy.types.Material,
    candy_mats: list[bpy.types.Material],
) -> list[bpy.types.Object]:
    """
    Create a rich confectionery pitched roof:
      - Milk-chocolate wafer base slabs
      - Raised dark-chocolate waffle grid ridges on both slopes
      - Sweet strawberry-pink icing frosting stripes across both slopes
      - Thick piped whipped-cream ridge dollops + scalloped dripping eaves on all 4 edges
      - Rows of glossy colorful gumdrops / marble-choco candies nestled on both slopes
    """
    hw = width * 0.5
    hd = depth * 0.5
    slope_dx = hw + overhang_x
    slope_dz = (peak_h - wall_h) * (slope_dx / hw)
    slope_len = math.hypot(slope_dx, slope_dz) + 0.05
    slope_angle = math.atan2(peak_h - wall_h, hw)
    cos_a = math.cos(slope_angle)
    sin_a = math.sin(slope_angle)
    roof_depth = depth + overhang_y * 2.0

    parts: list[bpy.types.Object] = []

    def slope_point(side: float, s_frac: float, y_off: float, normal_off: float) -> tuple[float, float, float]:
        """Point on the top surface of roof slope (`side` in {-1,+1}, `s_frac` 0=ridge..1=eave)."""
        mid_x = hx + side * (slope_dx * 0.5 - 0.01)
        mid_z = hz + peak_h - slope_dz * 0.5 + thickness * 0.35
        # Local tangent pointing down-slope along +side
        tx = side * cos_a
        tz = -sin_a
        # Outward surface normal
        nx = side * sin_a
        nz = cos_a
        dist_along = (s_frac - 0.5) * (slope_len - 0.06)
        wx = mid_x + tx * dist_along + nx * (thickness * 0.5 + normal_off)
        wy = hy + y_off
        wz = mid_z + tz * dist_along + nz * (thickness * 0.5 + normal_off)
        return (wx, wy, wz)

    for side, tag in [(-1.0, "L"), (1.0, "R")]:
        mid_x = hx + side * (slope_dx * 0.5 - 0.01)
        mid_z = hz + peak_h - slope_dz * 0.5 + thickness * 0.35
        rot = (0.0, side * slope_angle, 0.0)

        # 1. Main thick milk-chocolate wafer roof slab
        parts.append(
            _create_rounded_box(
                f"RoofSlab_{tag}",
                location=(mid_x, hy, mid_z),
                size=(slope_len, roof_depth, thickness),
                bevel_width=0.030,
                mat=mat_roof_base,
                rotation=rot,
                segments=2,
            )
        )

        # 2. Raised dark-chocolate waffle grid (horizontal & down-slope bars)
        for idx, s_frac in enumerate([0.24, 0.52, 0.79]):
            wx, wy, wz = slope_point(side, s_frac, 0.0, 0.008)
            parts.append(
                _create_rounded_box(
                    f"RoofWaffleH_{tag}_{idx}",
                    location=(wx, wy, wz),
                    size=(0.032, roof_depth - 0.05, 0.034),
                    bevel_width=0.007,
                    mat=mat_waffle,
                    rotation=rot,
                    segments=1,
                )
            )
        for idx, y_frac in enumerate([-0.33, -0.11, 0.11, 0.33]):
            y_off = y_frac * (roof_depth - 0.08)
            wx, wy, wz = slope_point(side, 0.52, y_off, 0.006)
            parts.append(
                _create_rounded_box(
                    f"RoofWaffleV_{tag}_{idx}",
                    location=(wx, wy, wz),
                    size=(slope_len - 0.10, 0.030, 0.032),
                    bevel_width=0.007,
                    mat=mat_waffle,
                    rotation=rot,
                    segments=1,
                )
            )

        # 3. Delicious strawberry-pink icing frosting stripes across the roof slopes
        for s_idx, s_frac in enumerate([0.14, 0.66]):
            wx, wy, wz = slope_point(side, s_frac, 0.0, 0.015)
            parts.append(
                _create_rounded_box(
                    f"RoofStrawStripe_{tag}_{s_idx}",
                    location=(wx, wy, wz),
                    size=(0.088, roof_depth - 0.03, 0.038),
                    bevel_width=0.014,
                    mat=mat_strawberry,
                    rotation=rot,
                    segments=2,
                )
            )

        # 4. Rows of glossy colorful gumdrops / marble-choco candies nestled on the slope
        candy_rows = [
            (0.38, [-0.34, -0.17, 0.0, 0.17, 0.34]),
            (0.86, [-0.30, -0.10, 0.10, 0.30]),
        ]
        c_counter = 0 if side < 0 else 3
        for r_idx, (s_frac, y_offsets) in enumerate(candy_rows):
            for k, y_off in enumerate(y_offsets):
                # Keep chimney footprint on back-right roof clear
                if side > 0 and s_frac < 0.55 and y_off > -0.02 and y_off < 0.28:
                    continue
                cx, cy, cz = slope_point(side, s_frac, y_off, 0.024)
                cmat = candy_mats[c_counter % len(candy_mats)]
                c_counter += 1
                parts.append(
                    _create_uv_sphere(
                        f"RoofGumdrop_{tag}_{r_idx}_{k}",
                        (cx, cy, cz),
                        (0.056, 0.056, 0.044),
                        cmat,
                        segments=10,
                        ring_count=7,
                        rotation=rot,
                    )
                )

        # 5. Thick scalloped whipped-cream piping + cute drips along the lower horizontal eaves
        eave_x, _, eave_z = slope_point(side, 0.99, 0.0, -0.010)
        n_eave = 9
        for k in range(n_eave):
            t = k / (n_eave - 1)
            ey = hy - (roof_depth * 0.46) + t * (roof_depth * 0.92)
            parts.append(
                _create_uv_sphere(
                    f"SideEaveCream_{tag}_{k}",
                    (eave_x, ey, eave_z),
                    (0.052, 0.056, 0.048),
                    mat_icing,
                    segments=10,
                    ring_count=7,
                )
            )
            # Alternating cute icing drips hanging down from the lower eave
            if k % 2 == 1:
                parts.append(
                    _create_uv_sphere(
                        f"SideEaveDrip_{tag}_{k}",
                        (eave_x + side * 0.008, ey, eave_z - 0.046),
                        (0.028, 0.028, 0.052),
                        mat_icing,
                        segments=8,
                        ring_count=6,
                    )
                )

    # 6. Thick piped whipped-cream ridge dollops marching along the top ridge
    n_ridge = 9
    ridge_z = hz + peak_h + 0.082
    for k in range(n_ridge):
        t = k / (n_ridge - 1)
        ry = hy - (roof_depth * 0.46) + t * (roof_depth * 0.92)
        parts.append(
            _create_uv_sphere(
                f"RoofRidgeCream_{k}",
                (hx, ry, ridge_z),
                (0.072, 0.068, 0.064),
                mat_icing,
                segments=10,
                ring_count=7,
            )
        )
        # Cute candy pearls perched along the whipped-cream ridge
        if k in (0, 2, 4, 6, 8):
            parts.append(
                _create_uv_sphere(
                    f"RoofRidgePearl_{k}",
                    (hx, ry, ridge_z + 0.056),
                    (0.032, 0.032, 0.028),
                    candy_mats[k % len(candy_mats)],
                    segments=10,
                    ring_count=7,
                )
            )

    # 7. Thick scalloped white icing piping + cute hanging drips along Front (-Y) & Back (+Y) gable edges
    for y_sign, y_tag in [(-1.0, "F"), (1.0, "B")]:
        ey = hy + y_sign * (hd + overhang_y + 0.008)
        for side in (-1.0, 1.0):
            n_gable = 7
            for k in range(n_gable):
                t = k / (n_gable - 1)
                bx = hx + side * (0.045 + t * (slope_dx - 0.04))
                bz = hz + (peak_h + 0.058) - t * slope_dz
                parts.append(
                    _create_uv_sphere(
                        f"GableIcing_{y_tag}_{int(side)}_{k}",
                        (bx, ey, bz),
                        (0.052, 0.044, 0.050),
                        mat_icing,
                        segments=10,
                        ring_count=7,
                    )
                )
                # Cute icing drips hanging below alternate gable beads
                if k in (1, 3, 5):
                    parts.append(
                        _create_uv_sphere(
                            f"GableDrip_{y_tag}_{int(side)}_{k}",
                            (bx, ey + y_sign * 0.006, bz - 0.048),
                            (0.024, 0.024, 0.048),
                            mat_icing,
                            segments=8,
                            ring_count=6,
                        )
                    )

    return parts


def _create_wafer_chimney(
    chim_x: float,
    chim_y: float,
    hz: float,
    mat_choc: bpy.types.Material,
    mat_milk: bpy.types.Material,
    mat_icing: bpy.types.Material,
    mat_snow: bpy.types.Material,
    mat_pink_mallow: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Create a stacked chocolate-wafer brick chimney with white icing mortar & marshmallow cap."""
    parts: list[bpy.types.Object] = []
    # Solid inner dark-chocolate core embedded cleanly into roof
    parts.append(
        _create_rounded_box(
            "ChimneyCore",
            location=(chim_x, chim_y, hz + 1.13),
            size=(0.165, 0.165, 0.36),
            bevel_width=0.016,
            mat=mat_choc,
            segments=1,
        )
    )
    # 4 alternating chocolate-wafer brick courses + white icing mortar bands
    for row in range(4):
        rz = hz + 1.01 + row * 0.072
        bmat = mat_milk if (row % 2 == 0) else mat_choc
        parts.append(
            _create_rounded_box(
                f"ChimneyBrickRow_{row}",
                location=(chim_x, chim_y, rz),
                size=(0.192, 0.192, 0.052),
                bevel_width=0.010,
                mat=bmat,
                segments=1,
            )
        )
        # Thin piped white icing mortar line between wafer courses
        if row < 3:
            parts.append(
                _create_rounded_box(
                    f"ChimneyMortar_{row}",
                    location=(chim_x, chim_y, rz + 0.036),
                    size=(0.184, 0.184, 0.022),
                    bevel_width=0.006,
                    mat=mat_icing,
                    segments=1,
                )
            )

    # Puffy melting whipped-cream / marshmallow cap overflowing the chimney top
    cap_z = hz + 1.31
    for idx, (ox, oy, oz, rx, ry, rz) in enumerate([
        (0.0, 0.0, 0.015, 0.118, 0.118, 0.078),
        (-0.074, -0.058, -0.012, 0.068, 0.068, 0.058),
        (0.074, -0.052, -0.014, 0.066, 0.066, 0.056),
        (0.058, 0.072, -0.012, 0.068, 0.068, 0.058),
        (-0.062, 0.068, -0.014, 0.064, 0.064, 0.055),
        # Cute icing drips down the front/side of the chimney
        (-0.055, -0.095, -0.055, 0.026, 0.024, 0.050),
        (0.060, -0.095, -0.048, 0.024, 0.024, 0.044),
    ]):
        parts.append(
            _create_uv_sphere(
                f"ChimneyCreamCap_{idx}",
                (chim_x + ox, chim_y + oy, cap_z + oz),
                (rx, ry, rz),
                mat_snow,
                segments=10,
                ring_count=7,
            )
        )

    # 2 cute mini marshmallows (white & pastel pink) perched on top of the cap!
    parts.append(
        _create_cylinder(
            "ChimneyMiniMallow_W",
            (chim_x - 0.034, chim_y - 0.015, cap_z + 0.088),
            radius=0.036,
            depth=0.062,
            mat=mat_snow,
            rotation=(0.18, -0.22, 0.2),
            segments=12,
            bevel=0.012,
        )
    )
    parts.append(
        _create_cylinder(
            "ChimneyMiniMallow_P",
            (chim_x + 0.038, chim_y + 0.020, cap_z + 0.084),
            radius=0.034,
            depth=0.058,
            mat=mat_pink_mallow,
            rotation=(-0.15, 0.25, -0.3),
            segments=12,
            bevel=0.012,
        )
    )
    return parts


def _create_biscuit_window(
    name: str,
    center: tuple[float, float, float],
    width: float,
    height: float,
    facing_axis: str,
    mat_biscuit: bpy.types.Material,
    mat_window: bpy.types.Material,
    mat_icing: bpy.types.Material,
    sill_candy_mats: list[bpy.types.Material],
) -> list[bpy.types.Object]:
    """
    Create a biscuit/pretzel-stick framed glowing sugar-glass window with
    piped white icing corner dots, cross-mullions, and a candy-topped frosted sill.
    `facing_axis`: '-Y' (front wall) or '+X' (right wall).
    """
    parts: list[bpy.types.Object] = []
    cx, cy, cz = center
    bar_t = 0.034
    bar_d = 0.062
    hw = width * 0.5
    hh = height * 0.5

    if facing_axis == "-Y":
        # Glowing sugar-glass pane
        parts.append(
            _create_rounded_box(
                f"{name}_Pane",
                (cx, cy - 0.018, cz),
                (width - 0.008, 0.050, height - 0.008),
                bevel_width=0.006,
                mat=mat_window,
                segments=2,
            )
        )
        # 4 pretzel/biscuit stick frame bars (distinct depths avoid coplanar boolean faces)
        parts.append(_create_rounded_box(f"{name}_Top", (cx, cy - 0.032, cz + hh), (width + 0.04, bar_d + 0.008, bar_t), 0.008, mat_biscuit, segments=2))
        parts.append(_create_rounded_box(f"{name}_Bot", (cx, cy - 0.032, cz - hh), (width + 0.04, bar_d + 0.008, bar_t), 0.008, mat_biscuit, segments=2))
        parts.append(_create_rounded_box(f"{name}_L", (cx - hw, cy - 0.030, cz), (bar_t, bar_d - 0.006, height + 0.036), 0.008, mat_biscuit, segments=2))
        parts.append(_create_rounded_box(f"{name}_R", (cx + hw, cy - 0.030, cz), (bar_t, bar_d - 0.006, height + 0.036), 0.008, mat_biscuit, segments=2))
        # Crisp biscuit cross-mullions (distinct depths)
        parts.append(_create_rounded_box(f"{name}_MulV", (cx, cy - 0.049, cz), (0.024, 0.030, height - 0.004), 0.005, mat_biscuit, segments=2))
        parts.append(_create_rounded_box(f"{name}_MulH", (cx, cy - 0.047, cz), (width - 0.004, 0.024, 0.024), 0.005, mat_biscuit, segments=2))
        # Piped white icing corner dollops + frosted sill
        for sx in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                parts.append(
                    _create_uv_sphere(
                        f"{name}_Corner_{int(sx)}_{int(sz)}",
                        (cx + sx * hw, cy - 0.052, cz + sz * hh),
                        (0.026, 0.022, 0.026),
                        mat_icing,
                        segments=8,
                        ring_count=6,
                    )
                )
        # Frosted window sill + 3 tiny colorful gumdrops
        parts.append(
            _create_rounded_box(
                f"{name}_Sill",
                (cx, cy - 0.046, cz - hh - 0.022),
                (width + 0.06, 0.072, 0.032),
                bevel_width=0.008,
                mat=mat_icing,
                segments=2,
            )
        )
        for idx, ox in enumerate([-hw * 0.62, 0.0, hw * 0.62]):
            parts.append(
                _create_uv_sphere(
                    f"{name}_SillCandy_{idx}",
                    (cx + ox, cy - 0.060, cz - hh + 0.004),
                    (0.024, 0.024, 0.022),
                    sill_candy_mats[idx % len(sill_candy_mats)],
                    segments=8,
                    ring_count=6,
                )
            )
    else:  # '+X' right wall
        parts.append(
            _create_rounded_box(
                f"{name}_Pane",
                (cx + 0.018, cy, cz),
                (0.050, width - 0.008, height - 0.008),
                bevel_width=0.006,
                mat=mat_window,
                segments=2,
            )
        )
        parts.append(_create_rounded_box(f"{name}_Top", (cx + 0.032, cy, cz + hh), (bar_d + 0.008, width + 0.04, bar_t), 0.008, mat_biscuit, segments=2))
        parts.append(_create_rounded_box(f"{name}_Bot", (cx + 0.032, cy, cz - hh), (bar_d + 0.008, width + 0.04, bar_t), 0.008, mat_biscuit, segments=2))
        parts.append(_create_rounded_box(f"{name}_L", (cx + 0.030, cy - hw, cz), (bar_d - 0.006, bar_t, height + 0.036), 0.008, mat_biscuit, segments=2))
        parts.append(_create_rounded_box(f"{name}_R", (cx + 0.030, cy + hw, cz), (bar_d - 0.006, bar_t, height + 0.036), 0.008, mat_biscuit, segments=2))
        parts.append(_create_rounded_box(f"{name}_MulV", (cx + 0.049, cy, cz), (0.030, 0.024, height - 0.004), 0.005, mat_biscuit, segments=2))
        parts.append(_create_rounded_box(f"{name}_MulH", (cx + 0.047, cy, cz), (0.024, width - 0.004, 0.024), 0.005, mat_biscuit, segments=2))
        for sy in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                parts.append(
                    _create_uv_sphere(
                        f"{name}_Corner_{int(sy)}_{int(sz)}",
                        (cx + 0.052, cy + sy * hw, cz + sz * hh),
                        (0.022, 0.026, 0.026),
                        mat_icing,
                        segments=8,
                        ring_count=6,
                    )
                )
        parts.append(
            _create_rounded_box(
                f"{name}_Sill",
                (cx + 0.046, cy, cz - hh - 0.022),
                (0.072, width + 0.06, 0.032),
                bevel_width=0.010,
                mat=mat_icing,
                segments=1,
            )
        )
        for idx, oy in enumerate([-hw * 0.55, 0.0, hw * 0.55]):
            parts.append(
                _create_uv_sphere(
                    f"{name}_SillCandy_{idx}",
                    (cx + 0.060, cy + oy, cz - hh + 0.004),
                    (0.024, 0.024, 0.022),
                    sill_candy_mats[idx % len(sill_candy_mats)],
                    segments=8,
                    ring_count=6,
                )
            )
    return parts


def _create_candy_cane_on_left_wall(
    wall_x: float,
    hy: float,
    hz: float,
    mat_red: bpy.types.Material,
    mat_white: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Create a chunky red-and-white striped candy cane embedded cleanly on the left (-X) wall."""
    parts: list[bpy.types.Object] = []
    pts: list[Vector] = []
    for i in range(8):
        t = i / 7.0
        pts.append(Vector((wall_x - 0.018, hy - 0.14, hz + 0.14 + t * 0.35)))
    hook_cy = hy - 0.05
    hook_cz = hz + 0.49
    hook_r = 0.09
    for i in range(1, 9):
        ang = math.pi - (math.pi * 1.15) * (i / 8.0)
        py = hook_cy + math.cos(ang) * hook_r
        pz = hook_cz + math.sin(ang) * hook_r
        pts.append(Vector((wall_x - 0.018, py, pz)))

    radius = 0.048
    for idx, p in enumerate(pts):
        mat = mat_red if (idx % 2 == 0) else mat_white
        parts.append(
            _create_uv_sphere(
                f"WallCandyCaneBead_{idx}",
                (p.x, p.y, p.z),
                (radius * 0.85, radius, radius),
                mat,
                segments=10,
                ring_count=7,
            )
        )
    return parts


def _create_swirl_candy_on_left_wall(
    wall_x: float,
    cy: float,
    cz: float,
    mat_white: bpy.types.Material,
    mat_pink: bpy.types.Material,
    mat_red: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Create a big recognizable peppermint swirl candy on the left (-X) wall."""
    parts: list[bpy.types.Object] = []
    parts.append(
        _create_cylinder(
            "SwirlBase",
            (wall_x - 0.016, cy, cz),
            radius=0.12,
            depth=0.07,
            mat=mat_white,
            rotation=(0.0, math.pi * 0.5, 0.0),
            segments=18,
            bevel=0.014,
        )
    )
    parts.append(
        _create_cylinder(
            "SwirlMid",
            (wall_x - 0.032, cy, cz),
            radius=0.084,
            depth=0.055,
            mat=mat_pink,
            rotation=(0.0, math.pi * 0.5, 0.0),
            segments=18,
            bevel=0.012,
        )
    )
    parts.append(
        _create_cylinder(
            "SwirlInner",
            (wall_x - 0.044, cy, cz),
            radius=0.050,
            depth=0.045,
            mat=mat_white,
            rotation=(0.0, math.pi * 0.5, 0.0),
            segments=16,
            bevel=0.008,
        )
    )
    parts.append(
        _create_uv_sphere(
            "SwirlCenter",
            (wall_x - 0.054, cy, cz),
            (0.022, 0.030, 0.030),
            mat_red,
            segments=10,
            ring_count=7,
        )
    )
    for k in range(4):
        ang = k * (math.pi * 0.5) + 0.35
        py = cy + math.cos(ang) * 0.074
        pz = cz + math.sin(ang) * 0.074
        parts.append(
            _create_uv_sphere(
                f"SwirlPetal_{k}",
                (wall_x - 0.048, py, pz),
                (0.018, 0.026, 0.026),
                mat_red,
                segments=10,
                ring_count=7,
            )
        )
    return parts


def _create_heart_cookie_on_right_wall(
    wall_x: float,
    cy: float,
    cz: float,
    mat_heart: bpy.types.Material,
    mat_icing: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Create a large, cute plump heart-shaped cookie with white icing trim on the right (+X) wall."""
    parts: list[bpy.types.Object] = []
    for tag, x_off, sc, mat in [
        ("Icing", 0.016, 1.15, mat_icing),
        ("Core", 0.034, 1.00, mat_heart),
    ]:
        lobe_r = 0.088 * sc
        lobe_dx = 0.068 * sc
        lobe_z = cz + 0.042 * sc
        thick = 0.038
        parts.append(
            _create_uv_sphere(
                f"Heart{tag}_L",
                (wall_x + x_off, cy - lobe_dx, lobe_z),
                (thick, lobe_r, lobe_r),
                mat,
                segments=12,
                ring_count=8,
            )
        )
        parts.append(
            _create_uv_sphere(
                f"Heart{tag}_R",
                (wall_x + x_off, cy + lobe_dx, lobe_z),
                (thick, lobe_r, lobe_r),
                mat,
                segments=12,
                ring_count=8,
            )
        )
        parts.append(
            _create_rounded_box(
                f"Heart{tag}_Tip",
                location=(wall_x + x_off, cy, cz - 0.025 * sc),
                size=(thick * 1.65, 0.175 * sc, 0.175 * sc),
                bevel_width=0.026 * sc,
                mat=mat,
                rotation=(math.pi * 0.25, 0.0, 0.0),
                segments=2,
            )
        )
    return parts


def _create_star_cookie_on_back_wall(
    wall_y: float,
    cx: float,
    cz: float,
    mat_star: bpy.types.Material,
    mat_icing: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Create a large 5-pointed star cookie with icing border on the back (+Y) wall."""
    pts: list[tuple[float, float]] = []
    outer_r = 0.190
    inner_r = 0.086
    for i in range(10):
        ang = math.pi * 0.5 + (math.pi * i) / 5.0
        r = outer_r if (i % 2 == 0) else inner_r
        pts.append((math.cos(ang) * r, math.sin(ang) * r))

    pts_outer = [(x * 1.14, y * 1.14) for x, y in pts]
    icing_back = _create_extruded_2d_shape(
        "StarCookieIcing",
        pts_outer,
        thickness=0.065,
        bevel=0.013,
        location=(cx, wall_y + 0.014, cz),
        rotation=(math.pi * 0.5, 0.0, 0.0),
        mat=mat_icing,
    )
    star_core = _create_extruded_2d_shape(
        "StarCookieCore",
        pts,
        thickness=0.065,
        bevel=0.011,
        location=(cx, wall_y + 0.030, cz),
        rotation=(math.pi * 0.5, 0.0, 0.0),
        mat=mat_star,
    )
    return [icing_back, star_core]


def _create_christmas_tree(
    tx: float,
    ty: float,
    tz: float,
    mat_trunk: bpy.types.Material,
    mat_leaf: bpy.types.Material,
    mat_snow: bpy.types.Material,
    mat_star: bpy.types.Material,
    bulb_mats: list[bpy.types.Material],
) -> list[bpy.types.Object]:
    """Create a chunky, snow-dusted 3-tier Christmas tree with glowing star topper & ornament bulbs."""
    parts: list[bpy.types.Object] = []

    parts.append(
        _create_cylinder(
            "TreeTrunk",
            (tx, ty, tz + 0.11),
            radius=0.095,
            radius2=0.075,
            depth=0.26,
            mat=mat_trunk,
            segments=14,
            bevel=0.012,
        )
    )

    tiers = [
        (0.33, 0.06, 0.36, 0.34, 10),
        (0.26, 0.05, 0.32, 0.57, 8),
        (0.18, 0.025, 0.28, 0.78, 6),
    ]
    for tidx, (r_bot, r_top, h, cz, n_snow) in enumerate(tiers):
        parts.append(
            _create_cylinder(
                f"TreeTier_{tidx}",
                (tx, ty, tz + cz),
                radius=r_bot,
                radius2=r_top,
                depth=h,
                mat=mat_leaf,
                segments=18,
                bevel=0.016,
            )
        )
        rim_z = tz + cz - h * 0.44
        rim_r = r_bot * 0.90
        for s in range(n_snow):
            ang = (s / n_snow) * math.pi * 2.0 + tidx * 0.4
            sx = tx + math.cos(ang) * rim_r
            sy = ty + math.sin(ang) * rim_r
            parts.append(
                _create_uv_sphere(
                    f"TreeSnowRim_{tidx}_{s}",
                    (sx, sy, rim_z),
                    (0.056, 0.056, 0.036),
                    mat_snow,
                    segments=10,
                    ring_count=7,
                )
            )

    star_pts: list[tuple[float, float]] = []
    for i in range(10):
        ang = math.pi * 0.5 + (math.pi * i) / 5.0
        r = 0.115 if (i % 2 == 0) else 0.052
        star_pts.append((math.cos(ang) * r, math.sin(ang) * r))
    parts.append(
        _create_extruded_2d_shape(
            "TreeStarTopper",
            star_pts,
            thickness=0.062,
            bevel=0.012,
            location=(tx, ty, tz + 0.96),
            rotation=(math.pi * 0.5, 0.0, 0.25),
            mat=mat_star,
        )
    )

    bulb_rings = [
        (0.28, 0.285, 6),
        (0.52, 0.215, 5),
        (0.73, 0.135, 3),
    ]
    b_idx = 0
    for bz, br, count in bulb_rings:
        for i in range(count):
            ang = (i / count) * math.pi * 2.0 + bz * 2.4
            bx = tx + math.cos(ang) * br
            by = ty + math.sin(ang) * br
            bmat = bulb_mats[b_idx % len(bulb_mats)]
            parts.append(
                _create_uv_sphere(
                    f"TreeBulb_{b_idx}",
                    (bx, by, tz + bz),
                    (0.044, 0.044, 0.044),
                    bmat,
                    segments=10,
                    ring_count=8,
                )
            )
            b_idx += 1

    return parts


def _create_present_box(
    name: str,
    location: tuple[float, float, float],
    size: tuple[float, float, float],
    yaw: float,
    box_mat: bpy.types.Material,
    rib_mat: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Create a chunky, cute wrapped present box with crossed ribbons and a top bow."""
    parts: list[bpy.types.Object] = []
    sx, sy, sz = size
    rot = (0.0, 0.0, yaw)

    parts.append(
        _create_rounded_box(
            f"{name}_Body",
            location=location,
            size=(sx, sy, sz),
            bevel_width=0.020,
            mat=box_mat,
            rotation=rot,
            segments=2,
        )
    )
    rib_w = max(0.048, min(sx, sy) * 0.22)
    parts.append(
        _create_rounded_box(
            f"{name}_RibX",
            location=location,
            size=(sx + 0.022, rib_w, sz + 0.020),
            bevel_width=0.008,
            mat=rib_mat,
            rotation=rot,
            segments=1,
        )
    )
    parts.append(
        _create_rounded_box(
            f"{name}_RibY",
            location=location,
            size=(rib_w, sy + 0.022, sz + 0.024),
            bevel_width=0.008,
            mat=rib_mat,
            rotation=rot,
            segments=1,
        )
    )

    top_z = location[2] + sz * 0.5 + 0.028
    c, s = math.cos(yaw), math.sin(yaw)
    loop_off = sx * 0.17
    for sign, tag in [(-1.0, "L"), (1.0, "R")]:
        lx = location[0] + sign * loop_off * c
        ly = location[1] + sign * loop_off * s
        parts.append(
            _create_uv_sphere(
                f"{name}_Bow_{tag}",
                (lx, ly, top_z),
                (sx * 0.19, sx * 0.13, sx * 0.13),
                rib_mat,
                segments=10,
                ring_count=8,
                rotation=(0.0, sign * 0.35, yaw),
            )
        )
    parts.append(
        _create_uv_sphere(
            f"{name}_BowKnot",
            (location[0], location[1], top_z - 0.006),
            (sx * 0.11, sx * 0.11, sx * 0.10),
            rib_mat,
            segments=10,
            ring_count=7,
        )
    )
    return parts


def _create_standing_candy_cane(
    name: str,
    base_pos: tuple[float, float, float],
    yaw: float,
    scale: float,
    mat_red: bpy.types.Material,
    mat_white: bpy.types.Material,
) -> list[bpy.types.Object]:
    """Create a chunky standing red-and-white striped candy cane planted firmly into the diorama base."""
    parts: list[bpy.types.Object] = []
    local_pts: list[tuple[float, float]] = []
    for i in range(8):
        local_pts.append((0.0, -0.02 + i * 0.044))
    hook_r = 0.082
    for i in range(1, 9):
        ang = math.pi - (math.pi * 1.15) * (i / 8.0)
        local_pts.append((hook_r + math.cos(ang) * hook_r, 0.288 + math.sin(ang) * hook_r))

    c, s = math.cos(yaw), math.sin(yaw)
    bead_r = 0.048 * scale
    for idx, (lx, lz) in enumerate(local_pts):
        wx = base_pos[0] + (lx * scale) * c
        wy = base_pos[1] + (lx * scale) * s
        wz = base_pos[2] + (lz * scale)
        mat = mat_red if (idx % 2 == 0) else mat_white
        parts.append(
            _create_uv_sphere(
                f"{name}_Bead_{idx}",
                (wx, wy, wz),
                (bead_r, bead_r, bead_r),
                mat,
                segments=10,
                ring_count=8,
            )
        )
    return parts


def _union_pair(a: bpy.types.Object, b: bpy.types.Object, tag: str) -> bpy.types.Object:
    """Exact boolean union of two watertight objects, deleting `b` and updating `a` in place."""
    existing_names = {m.name for m in a.data.materials if m}
    for mat in b.data.materials:
        if mat and mat.name not in existing_names:
            a.data.materials.append(mat)
            existing_names.add(mat.name)

    bpy.context.view_layer.objects.active = a
    mod = a.modifiers.new(name=f"Union_{tag}", type="BOOLEAN")
    mod.operation = "UNION"
    mod.solver = "EXACT"
    mod.use_self = False
    mod.object = b

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = a.evaluated_get(depsgraph)
    new_mesh = bpy.data.meshes.new_from_object(eval_obj)
    if len(new_mesh.vertices) == 0:
        raise RuntimeError(f"Boolean UNION produced empty mesh on '{a.name}' with '{b.name}'!")

    old_mesh = a.data
    a.modifiers.clear()
    a.data = new_mesh
    bpy.data.meshes.remove(old_mesh)

    b_mesh = b.data
    bpy.data.objects.remove(b, do_unlink=True)
    bpy.data.meshes.remove(b_mesh)
    return a


def _boolean_union_all(objects: list[bpy.types.Object], final_name: str) -> bpy.types.Object:
    """Balanced binary-tree exact boolean union into one clean solid manifold mesh."""
    if not objects:
        raise RuntimeError(f"No objects passed to _boolean_union_all for {final_name}")
    current = list(objects)
    round_idx = 0
    while len(current) > 1:
        next_level: list[bpy.types.Object] = []
        for i in range(0, len(current), 2):
            if i + 1 < len(current):
                merged = _union_pair(current[i], current[i + 1], f"{round_idx}_{i}")
                next_level.append(merged)
            else:
                next_level.append(current[i])
        current = next_level
        round_idx += 1

    base = current[0]
    base.name = final_name
    for poly in base.data.polygons:
        poly.use_smooth = True
    return base


def build_character_model() -> bpy.types.Object:
    """
    Build the integrated Christmas Gingerbread Sweets House Diorama 3D puzzle figurine
    (Cookie-Cake Snowy Base + Sweets Gingerbread House + Christmas Tree + Presents + Candy Canes).
    Blender coords: +X right, -Y front, +Z up (glTF converts to +Y up, +Z front).
    Dimensions: diameter ~2.16, height ~1.58.
    """
    # --- Confectionery Materials (linear RGB in Blender Principled BSDF) ---
    mat_cookie = _make_material("CookieWall", (0.52, 0.23, 0.075, 1.0), roughness=0.84)
    mat_biscuit = _make_material("BiscuitLight", (0.76, 0.48, 0.19, 1.0), roughness=0.80)
    mat_choc = _make_material("Chocolate", (0.13, 0.048, 0.020, 1.0), roughness=0.38, specular=0.45)
    mat_milk_choc = _make_material("MilkChocolate", (0.28, 0.11, 0.042, 1.0), roughness=0.46, specular=0.38)
    mat_strawberry = _make_material("StrawberryIcing", (0.95, 0.34, 0.50, 1.0), roughness=0.46, specular=0.38)
    mat_roof_red = _make_material("RoofRed", (0.76, 0.055, 0.065, 1.0), roughness=0.34, specular=0.48)
    mat_icing = _make_material("WhiteIcing", (0.98, 0.95, 0.90, 1.0), roughness=0.52, specular=0.34)
    mat_snow = _make_material("MarshmallowSnow", (0.97, 0.97, 0.99, 1.0), roughness=0.78)
    mat_pink_mallow = _make_material("MarshmallowPink", (0.98, 0.68, 0.78, 1.0), roughness=0.72)
    mat_window = _make_material(
        "WindowGlow",
        (0.99, 0.72, 0.16, 1.0),
        roughness=0.24,
        specular=0.50,
        emission_color=(1.0, 0.75, 0.24, 1.0),
        emission_strength=0.42,
    )
    mat_gold = _make_material("GoldCandy", (0.95, 0.68, 0.08, 1.0), roughness=0.30, specular=0.50)
    mat_pink = _make_material("CandyPink", (0.96, 0.26, 0.50, 1.0), roughness=0.32, specular=0.50)
    mat_mint = _make_material("CandyMint", (0.10, 0.72, 0.48, 1.0), roughness=0.32, specular=0.50)
    mat_blue = _make_material("CandyBlue", (0.12, 0.50, 0.94, 1.0), roughness=0.32, specular=0.50)
    mat_orange = _make_material("CandyOrange", (0.96, 0.36, 0.05, 1.0), roughness=0.32, specular=0.50)
    mat_purple = _make_material("CandyPurple", (0.58, 0.22, 0.86, 1.0), roughness=0.32, specular=0.50)
    mat_star = _make_material("StarCookie", (0.94, 0.68, 0.12, 1.0), roughness=0.68)

    candy_assortment = [
        mat_roof_red,
        mat_mint,
        mat_gold,
        mat_pink,
        mat_blue,
        mat_orange,
        mat_purple,
    ]

    # Tree & Present specific materials
    mat_tree_trunk = _make_material("TreeTrunk", (0.24, 0.11, 0.04, 1.0), roughness=0.85)
    mat_tree_leaf = _make_material("TreeEvergreen", (0.035, 0.28, 0.11, 1.0), roughness=0.80)
    mat_tree_star = _make_material(
        "TreeStarGlow",
        (0.98, 0.78, 0.14, 1.0),
        roughness=0.30,
        metallic=0.25,
        emission_color=(1.0, 0.80, 0.18, 1.0),
        emission_strength=0.18,
    )
    bulb_mats = [
        _make_material("TreeBulbRed", (0.92, 0.10, 0.12, 1.0), roughness=0.32, emission_color=(1.0, 0.18, 0.18, 1.0), emission_strength=0.08),
        _make_material("TreeBulbGold", (0.98, 0.74, 0.12, 1.0), roughness=0.32, emission_color=(1.0, 0.80, 0.22, 1.0), emission_strength=0.08),
        _make_material("TreeBulbBlue", (0.14, 0.62, 0.96, 1.0), roughness=0.32, emission_color=(0.24, 0.72, 1.0, 1.0), emission_strength=0.08),
        _make_material("TreeBulbWarm", (0.98, 0.94, 0.72, 1.0), roughness=0.32, emission_color=(1.0, 0.96, 0.78, 1.0), emission_strength=0.08),
        _make_material("TreeBulbPink", (0.96, 0.30, 0.54, 1.0), roughness=0.32, emission_color=(1.0, 0.42, 0.65, 1.0), emission_strength=0.08),
    ]
    mat_present_red = _make_material("PresentRed", (0.72, 0.06, 0.07, 1.0), roughness=0.62)
    mat_present_green = _make_material("PresentGreen", (0.05, 0.34, 0.15, 1.0), roughness=0.62)
    mat_present_gold = _make_material("PresentGold", (0.88, 0.56, 0.06, 1.0), roughness=0.58)
    mat_ribbon_gold = _make_material("RibbonGold", (0.96, 0.72, 0.14, 1.0), roughness=0.36)
    mat_ribbon_red = _make_material("RibbonRed", (0.82, 0.08, 0.10, 1.0), roughness=0.38)

    # =========================================================================
    # SUB-ASSEMBLY 1: UNIFIED COOKIE-CAKE SNOWY DIORAMA BASE (z = 0.0 .. 0.16)
    # =========================================================================
    base_parts: list[bpy.types.Object] = []
    # Main snowy frosting disc
    base_parts.append(
        _create_cylinder(
            "DioramaSnowBase",
            (0.0, 0.0, 0.085),
            radius=1.06,
            radius2=1.03,
            depth=0.15,
            mat=mat_snow,
            segments=32,
            bevel=0.040,
        )
    )
    # Warm biscuit coaster rim underneath
    base_parts.append(
        _create_cylinder(
            "DioramaCookieRim",
            (0.0, 0.0, 0.026),
            radius=1.08,
            radius2=1.07,
            depth=0.052,
            mat=mat_cookie,
            segments=32,
            bevel=0.014,
        )
    )
    # Piped whipped-cream border beads ringing the outer biscuit cake edge
    n_rim_beads = 24
    for i in range(n_rim_beads):
        ang = (i / n_rim_beads) * math.pi * 2.0
        rx = math.cos(ang) * 1.02
        ry = math.sin(ang) * 1.02
        base_parts.append(
            _create_uv_sphere(
                f"BaseRimCream_{i}",
                (rx, ry, 0.142),
                (0.052, 0.052, 0.038),
                mat_icing,
                segments=8,
                ring_count=6,
            )
        )

    # Cute colorful marble-choco candy stepping stones leading from front door to front rim
    stepping_stones = [
        (-0.08, -0.32, 0.162, 0.072, mat_pink),
        (-0.06, -0.47, 0.162, 0.068, mat_mint),
        (-0.03, -0.62, 0.162, 0.070, mat_gold),
        (0.01, -0.77, 0.160, 0.066, mat_blue),
        (0.05, -0.90, 0.158, 0.056, mat_orange),
    ]
    for idx, (sx, sy, sz, sr, smat) in enumerate(stepping_stones):
        base_parts.append(
            _create_uv_sphere(
                f"PathStone_{idx}",
                (sx, sy, sz),
                (sr, sr * 0.86, 0.028),
                smat,
                segments=10,
                ring_count=7,
            )
        )

    # Cute whipped-cream dollops with berry/candy toppers flanking the front path
    base_parts.extend(
        _create_whipped_cream_dollop(
            "PathDollop_L",
            (-0.24, -0.38, 0.155),
            scale=0.95,
            mat_cream=mat_icing,
            top_mat=mat_roof_red,
        )
    )
    base_parts.extend(
        _create_whipped_cream_dollop(
            "PathDollop_R",
            (0.16, -0.36, 0.155),
            scale=0.90,
            mat_cream=mat_icing,
            top_mat=mat_mint,
        )
    )

    # Soft snow drifts nestled on the diorama ground
    for idx, (dx, dy, rx, ry, rz) in enumerate([
        (-0.46, 0.62, 0.24, 0.20, 0.075),
        (0.56, 0.56, 0.22, 0.18, 0.070),
        (-0.78, -0.54, 0.19, 0.16, 0.065),
    ]):
        base_parts.append(
            _create_uv_sphere(
                f"SnowDrift_{idx}",
                (dx, dy, 0.14),
                (rx, ry, rz),
                mat_snow,
                segments=12,
                ring_count=8,
            )
        )

    print(f"[ChristmasDiorama] Unioning diorama base ({len(base_parts)} parts)...")
    base_obj = _boolean_union_all(base_parts, "Sub_Base")

    # =========================================================================
    # SUB-ASSEMBLY 2: HOUSE SHELL + WAFER CORNER PILLARS + FOUNDATION ICING
    # =========================================================================
    hx, hy, hz = 0.06, 0.16, 0.13
    W = 0.88
    D = 0.74
    WALL_H = 0.68
    PEAK_H = 1.18
    hw = W * 0.5
    hd = D * 0.5
    fy = hy - hd
    by = hy + hd
    lx = hx - hw
    rx = hx + hw

    shell_parts: list[bpy.types.Object] = []
    # Main gingerbread cookie house body
    shell_parts.append(_create_house_body(hx, hy, hz, W, D, WALL_H, PEAK_H, mat_cookie))

    # Striped wafer-roll / biscuit-stick corner pillars on all 4 corners
    for cx_s, cy_s, tag in [
        (-1.0, -1.0, "FL"),
        (1.0, -1.0, "FR"),
        (-1.0, 1.0, "BL"),
        (1.0, 1.0, "BR"),
    ]:
        shell_parts.extend(
            _create_wafer_corner_pillar(
                f"WaferPillar_{tag}",
                x=hx + cx_s * (hw + 0.004),
                y=hy + cy_s * (hd + 0.004),
                z_bottom=hz + 0.01,
                height=WALL_H - 0.01,
                mat_wafer=mat_biscuit,
                mat_stripe=mat_choc,
                mat_cream=mat_icing,
            )
        )

    # Piped white whipped-cream foundation beads around all 4 walls
    for k in range(7):
        t = (k + 0.5) / 7.0
        px = lx + t * W
        shell_parts.append(_create_uv_sphere(f"BaseIcingF_{k}", (px, fy - 0.018, hz + 0.042), (0.056, 0.044, 0.046), mat_icing, 8, 6))
        shell_parts.append(_create_uv_sphere(f"BaseIcingB_{k}", (px, by + 0.018, hz + 0.042), (0.056, 0.044, 0.046), mat_icing, 8, 6))
    for k in range(6):
        t = (k + 0.5) / 6.0
        py = fy + t * D
        shell_parts.append(_create_uv_sphere(f"BaseIcingL_{k}", (lx - 0.018, py, hz + 0.042), (0.044, 0.056, 0.046), mat_icing, 8, 6))
        shell_parts.append(_create_uv_sphere(f"BaseIcingR_{k}", (rx + 0.018, py, hz + 0.042), (0.044, 0.056, 0.046), mat_icing, 8, 6))

    print(f"[ChristmasDiorama] Unioning house shell & wafer pillars ({len(shell_parts)} parts)...")
    shell_obj = _boolean_union_all(shell_parts, "Sub_HouseShell")

    # =========================================================================
    # SUB-ASSEMBLY 3: CONFECTIONERY WAFFLE & ICING ROOF + GUMDROPS
    # =========================================================================
    roof_parts = _create_candy_gable_roof(
        hx=hx,
        hy=hy,
        hz=hz,
        width=W,
        depth=D,
        wall_h=WALL_H,
        peak_h=PEAK_H,
        thickness=0.11,
        overhang_x=0.120,
        overhang_y=0.100,
        mat_roof_base=mat_milk_choc,
        mat_waffle=mat_choc,
        mat_strawberry=mat_strawberry,
        mat_icing=mat_icing,
        candy_mats=candy_assortment,
    )
    print(f"[ChristmasDiorama] Unioning confectionery roof ({len(roof_parts)} parts)...")
    roof_obj = _boolean_union_all(roof_parts, "Sub_Roof")

    # =========================================================================
    # SUB-ASSEMBLY 4: CHOCOLATE-WAFER BRICK CHIMNEY + MARSHMALLOW CAP
    # =========================================================================
    chimney_parts = _create_wafer_chimney(
        chim_x=hx + 0.24,
        chim_y=hy + 0.12,
        hz=hz,
        mat_choc=mat_choc,
        mat_milk=mat_milk_choc,
        mat_icing=mat_icing,
        mat_snow=mat_snow,
        mat_pink_mallow=mat_pink_mallow,
    )
    print(f"[ChristmasDiorama] Unioning chocolate-wafer chimney ({len(chimney_parts)} parts)...")
    chimney_obj = _boolean_union_all(chimney_parts, "Sub_Chimney")

    # =========================================================================
    # SUB-ASSEMBLY 5: FRONT FACADE (-Y) — CHOCOLATE BISCUIT DOOR & SUGAR WINDOWS
    # =========================================================================
    front_parts: list[bpy.types.Object] = []
    door_x = hx - 0.13

    # Rich Chocolate arched door panel
    front_parts.append(
        _create_rounded_box(
            "FrontDoorPanel",
            location=(door_x, fy - 0.024, hz + 0.23),
            size=(0.20, 0.064, 0.34),
            bevel_width=0.016,
            mat=mat_choc,
            segments=1,
        )
    )
    front_parts.append(
        _create_cylinder(
            "FrontDoorArchPanel",
            (door_x, fy - 0.024, hz + 0.40),
            radius=0.100,
            depth=0.064,
            mat=mat_choc,
            rotation=(math.pi * 0.5, 0.0, 0.0),
            segments=16,
            bevel=0.010,
        )
    )
    # Embossed milk-chocolate bar squares on the door (looks like a chocolate bar!)
    for row_z in (0.14, 0.24, 0.33):
        for col_x in (-0.044, 0.044):
            front_parts.append(
                _create_rounded_box(
                    f"DoorChocSq_{row_z:.2f}_{col_x:.2f}",
                    location=(door_x + col_x, fy - 0.048, hz + row_z),
                    size=(0.068, 0.026, 0.068),
                    bevel_width=0.008,
                    mat=mat_milk_choc,
                    segments=1,
                )
            )
    # Piped white icing arch & vertical frame beads around the door
    for k in range(5):
        bz = hz + 0.09 + k * 0.075
        front_parts.append(_create_uv_sphere(f"DoorPipeL_{k}", (door_x - 0.114, fy - 0.022, bz), (0.032, 0.034, 0.032), mat_icing, 8, 6))
        front_parts.append(_create_uv_sphere(f"DoorPipeR_{k}", (door_x + 0.114, fy - 0.022, bz), (0.032, 0.034, 0.032), mat_icing, 8, 6))
    for k in range(7):
        ang = math.pi * (k / 6.0)
        ax = door_x - math.cos(ang) * 0.114
        az = hz + 0.40 + math.sin(ang) * 0.114
        front_parts.append(_create_uv_sphere(f"DoorPipeArch_{k}", (ax, fy - 0.022, az), (0.032, 0.034, 0.032), mat_icing, 8, 6))
    # Cute strawberry-icing arch swirl & glossy candy doorknob
    front_parts.append(
        _create_uv_sphere(
            "DoorArchSwirl",
            (door_x, fy - 0.050, hz + 0.43),
            (0.046, 0.022, 0.030),
            mat_strawberry,
            segments=10,
            ring_count=7,
        )
    )
    front_parts.append(
        _create_uv_sphere(
            "DoorArchCenterPearl",
            (door_x, fy - 0.064, hz + 0.43),
            (0.020, 0.018, 0.020),
            mat_icing,
            segments=8,
            ring_count=6,
        )
    )
    front_parts.append(
        _create_uv_sphere(
            "DoorKnob",
            (door_x + 0.066, fy - 0.064, hz + 0.25),
            (0.026, 0.024, 0.026),
            mat_gold,
            segments=10,
            ring_count=7,
        )
    )

    # Biscuit/pretzel-framed glowing sugar-glass front window
    front_parts.extend(
        _create_biscuit_window(
            "FrontWin",
            center=(hx + 0.20, fy, hz + 0.37),
            width=0.19,
            height=0.19,
            facing_axis="-Y",
            mat_biscuit=mat_biscuit,
            mat_window=mat_window,
            mat_icing=mat_icing,
            sill_candy_mats=[mat_pink, mat_mint, mat_gold],
        )
    )

    # Round attic glowing sugar-glass window ringed with piped whipped-cream petals
    attic_z = hz + 0.82
    front_parts.append(
        _create_cylinder(
            "AtticWinRim",
            (hx, fy - 0.016, attic_z),
            radius=0.104,
            depth=0.064,
            mat=mat_biscuit,
            rotation=(math.pi * 0.5, 0.0, 0.0),
            segments=16,
            bevel=0.012,
        )
    )
    front_parts.append(
        _create_cylinder(
            "AtticWinPane",
            (hx, fy - 0.032, attic_z),
            radius=0.074,
            depth=0.058,
            mat=mat_window,
            rotation=(math.pi * 0.5, 0.0, 0.0),
            segments=16,
            bevel=0.008,
        )
    )
    for k in range(8):
        ang = (k / 8.0) * math.pi * 2.0
        px = hx + math.cos(ang) * 0.108
        pz = attic_z + math.sin(ang) * 0.108
        front_parts.append(
            _create_uv_sphere(
                f"AtticFlowerPetal_{k}",
                (px, fy - 0.026, pz),
                (0.030, 0.028, 0.030),
                mat_icing,
                segments=8,
                ring_count=6,
            )
        )
    # Colorful marble-choco buttons on front wall
    for idx, (ox, oz, cmat) in enumerate([
        (-0.34, 0.50, mat_roof_red),
        (-0.34, 0.33, mat_gold),
        (-0.34, 0.17, mat_pink),
        (0.20, 0.15, mat_mint),
        (0.33, 0.15, mat_orange),
        (-0.18, 0.72, mat_blue),
        (0.18, 0.72, mat_strawberry),
    ]):
        front_parts.append(
            _create_uv_sphere(
                f"FrontCandy_{idx}",
                (hx + ox, fy - 0.028, hz + oz),
                (0.042, 0.030, 0.042),
                cmat,
                segments=10,
                ring_count=7,
            )
        )

    print(f"[ChristmasDiorama] Unioning front facade ({len(front_parts)} parts)...")
    front_obj = _boolean_union_all(front_parts, "Sub_FrontFacade")

    # =========================================================================
    # SUB-ASSEMBLY 6: LEFT (-X), RIGHT (+X), AND BACK (+Y) SWEETS DECORATIONS
    # =========================================================================
    sides_parts: list[bpy.types.Object] = []

    # LEFT WALL (-X): Striped candy cane + peppermint swirl + strawberry macaron + gumdrops
    sides_parts.extend(_create_candy_cane_on_left_wall(lx, hy, hz, mat_roof_red, mat_icing))
    sides_parts.extend(_create_swirl_candy_on_left_wall(lx, hy + 0.17, hz + 0.39, mat_icing, mat_strawberry, mat_roof_red))
    sides_parts.extend(
        _create_macaron(
            "LeftMacaron",
            pos=(lx - 0.022, hy + 0.16, hz + 0.18),
            radius=0.072,
            rotation=(0.0, math.pi * 0.5, 0.0),
            mat_shell=mat_strawberry,
            mat_cream=mat_icing,
        )
    )
    for idx, (oy, oz, lmat) in enumerate([
        (-0.24, 0.22, mat_mint),
        (0.25, 0.55, mat_gold),
        (0.08, 0.56, mat_blue),
    ]):
        sides_parts.append(
            _create_uv_sphere(
                f"LeftCandy_{idx}",
                (lx - 0.026, hy + oy, hz + oz),
                (0.030, 0.042, 0.042),
                lmat,
                segments=10,
                ring_count=7,
            )
        )

    # RIGHT WALL (+X): Plump strawberry heart cookie + biscuit-framed glowing window + mint macaron
    sides_parts.extend(_create_heart_cookie_on_right_wall(rx, hy - 0.13, hz + 0.38, mat_strawberry, mat_icing))
    sides_parts.extend(
        _create_biscuit_window(
            "RightWin",
            center=(rx, hy + 0.18, hz + 0.41),
            width=0.17,
            height=0.17,
            facing_axis="+X",
            mat_biscuit=mat_biscuit,
            mat_window=mat_window,
            mat_icing=mat_icing,
            sill_candy_mats=[mat_gold, mat_pink, mat_blue],
        )
    )
    sides_parts.extend(
        _create_macaron(
            "RightMacaron",
            pos=(rx + 0.022, hy + 0.17, hz + 0.18),
            radius=0.070,
            rotation=(0.0, math.pi * 0.5, 0.0),
            mat_shell=mat_mint,
            mat_cream=mat_icing,
        )
    )
    for idx, (oy, oz, gmat) in enumerate([
        (-0.26, 0.18, mat_gold),
        (-0.08, 0.18, mat_orange),
        (-0.13, 0.58, mat_roof_red),
    ]):
        sides_parts.append(
            _create_uv_sphere(
                f"RightGummy_{idx}",
                (rx + 0.028, hy + oy, hz + oz),
                (0.034, 0.044, 0.044),
                gmat,
                segments=10,
                ring_count=7,
            )
        )

    # BACK WALL (+Y): Big golden star cookie + segmented chocolate bar (板チョコ) + twin macarons
    sides_parts.extend(_create_star_cookie_on_back_wall(by, hx, hz + 0.49, mat_star, mat_icing))
    sides_parts.append(
        _create_rounded_box(
            "BackChocBarBase",
            location=(hx, by + 0.016, hz + 0.19),
            size=(0.52, 0.060, 0.15),
            bevel_width=0.014,
            mat=mat_choc,
            segments=1,
        )
    )
    # 8 raised beveled milk-chocolate bar squares (2 rows x 4 cols)
    for r_i, rz in enumerate([-0.034, 0.034]):
        for c_i, cx_off in enumerate([-0.18, -0.06, 0.06, 0.18]):
            sides_parts.append(
                _create_rounded_box(
                    f"BackChocSq_{r_i}_{c_i}",
                    location=(hx + cx_off, by + 0.044, hz + 0.19 + rz),
                    size=(0.095, 0.026, 0.052),
                    bevel_width=0.008,
                    mat=mat_milk_choc,
                    segments=1,
                )
            )
    # Twin macarons flanking the star cookie on the back wall
    sides_parts.extend(
        _create_macaron(
            "BackMacaron_L",
            pos=(hx - 0.27, by + 0.022, hz + 0.46),
            radius=0.066,
            rotation=(math.pi * 0.5, 0.0, 0.0),
            mat_shell=mat_strawberry,
            mat_cream=mat_icing,
        )
    )
    sides_parts.extend(
        _create_macaron(
            "BackMacaron_R",
            pos=(hx + 0.27, by + 0.022, hz + 0.46),
            radius=0.066,
            rotation=(math.pi * 0.5, 0.0, 0.0),
            mat_shell=mat_mint,
            mat_cream=mat_icing,
        )
    )
    for idx, (ox, oz, bmat) in enumerate([
        (-0.14, 0.78, mat_mint),
        (0.0, 0.86, mat_strawberry),
        (0.14, 0.78, mat_gold),
    ]):
        sides_parts.append(
            _create_uv_sphere(
                f"BackCandy_{idx}",
                (hx + ox, by + 0.026, hz + oz),
                (0.044, 0.032, 0.044),
                bmat,
                segments=10,
                ring_count=7,
            )
        )

    print(f"[ChristmasDiorama] Unioning left/right/back sweets ({len(sides_parts)} parts)...")
    sides_obj = _boolean_union_all(sides_parts, "Sub_SidesBack")

    # =========================================================================
    # SUB-ASSEMBLY 7: CHRISTMAS TREE (front-left on diorama base)
    # =========================================================================
    tree_parts = _create_christmas_tree(
        tx=-0.64,
        ty=-0.18,
        tz=0.13,
        mat_trunk=mat_tree_trunk,
        mat_leaf=mat_tree_leaf,
        mat_snow=mat_snow,
        mat_star=mat_tree_star,
        bulb_mats=bulb_mats,
    )
    print(f"[ChristmasDiorama] Unioning Christmas tree ({len(tree_parts)} parts)...")
    tree_obj = _boolean_union_all(tree_parts, "Sub_Tree")

    # =========================================================================
    # SUB-ASSEMBLY 8: COLORFUL PRESENTS CLUSTER (front-right on diorama base)
    # =========================================================================
    present_parts: list[bpy.types.Object] = []
    present_parts.extend(
        _create_present_box(
            "PresentRedBox",
            location=(0.58, -0.42, 0.13 + 0.13),
            size=(0.26, 0.26, 0.26),
            yaw=0.25,
            box_mat=mat_present_red,
            rib_mat=mat_ribbon_gold,
        )
    )
    present_parts.extend(
        _create_present_box(
            "PresentGreenBox",
            location=(0.79, -0.16, 0.13 + 0.105),
            size=(0.21, 0.21, 0.21),
            yaw=-0.35,
            box_mat=mat_present_green,
            rib_mat=mat_ribbon_red,
        )
    )
    present_parts.extend(
        _create_present_box(
            "PresentGoldBox",
            location=(0.34, -0.60, 0.13 + 0.095),
            size=(0.19, 0.19, 0.19),
            yaw=0.48,
            box_mat=mat_present_gold,
            rib_mat=mat_ribbon_red,
        )
    )
    print(f"[ChristmasDiorama] Unioning presents cluster ({len(present_parts)} parts)...")
    presents_obj = _boolean_union_all(present_parts, "Sub_Presents")

    # =========================================================================
    # SUB-ASSEMBLY 9: STANDING STRIPED CANDY CANES ON DIORAMA BASE
    # =========================================================================
    cane_parts: list[bpy.types.Object] = []
    cane_specs = [
        ("CaneFrontLeft", (-0.34, -0.68, 0.13), 0.50, 1.00),
        ("CaneRightBack", (0.76, 0.34, 0.13), -0.85, 1.05),
        ("CaneBackLeft", (-0.62, 0.48, 0.13), 2.25, 1.00),
    ]
    for cname, cpos, cyaw, cscale in cane_specs:
        cane_parts.extend(_create_standing_candy_cane(cname, cpos, cyaw, cscale, mat_roof_red, mat_icing))
    print(f"[ChristmasDiorama] Unioning standing candy canes ({len(cane_parts)} parts)...")
    canes_obj = _boolean_union_all(cane_parts, "Sub_Canes")

    # =========================================================================
    # FINAL MERGE: Combine all sub-assemblies into one single diorama figure
    # =========================================================================
    print("[ChristmasDiorama] Final boolean union of all diorama sub-assemblies...")
    house_complete = _boolean_union_all(
        [shell_obj, roof_obj, chimney_obj, front_obj, sides_obj],
        "Sub_HouseFull",
    )
    diorama = _boolean_union_all(
        [base_obj, house_complete, tree_obj, presents_obj, canes_obj],
        "GingerbreadHouse",
    )

    # Ensure strictly grounded at z = 0
    min_z = min((diorama.matrix_world @ v.co).z for v in diorama.data.vertices)
    if abs(min_z) > 1e-4:
        for v in diorama.data.vertices:
            v.co.z -= min_z
        diorama.data.update()

    xs = [v.co.x for v in diorama.data.vertices]
    ys = [v.co.y for v in diorama.data.vertices]
    zs = [v.co.z for v in diorama.data.vertices]
    print(
        f"[ChristmasDiorama] Built manifold mesh: {len(diorama.data.vertices)} verts, "
        f"{len(diorama.data.polygons)} polys, "
        f"X=[{min(xs):.2f},{max(xs):.2f}] Y=[{min(ys):.2f},{max(ys):.2f}] Z=[{min(zs):.2f},{max(zs):.2f}]"
    )
    return diorama
