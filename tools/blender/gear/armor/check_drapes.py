"""Run with python scripts/check_drapes.py (NumPy, no Blender)."""
import numpy as np

from drapefix import DRAPE_BONES, VENT_Y, fold_weights
import robeslit

COL = {name: i for i, name in enumerate(DRAPE_BONES)}
HIP = 0.94
KNEE = 0.49


def field(P, strength=1.0, side=None):
    W = np.zeros((len(P), len(COL)))
    W[:, COL["pelvis"]] = 1.0
    return fold_weights(P, W, COL, strength, side)


def skirt(levels, n=360):
    a, z = np.meshgrid(np.arange(n) * (2*np.pi / n), levels)
    return np.column_stack((0.225*np.sin(a.ravel()), VENT_Y - 0.155*np.cos(a.ravel()), z.ravel()))


def rotate(P, degrees):
    a = np.radians(degrees)
    c, s = np.cos(a), np.sin(a)
    return P @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def deform(P, W, pose):
    Q = P * W[:, [COL["pelvis"]]]
    capsules = []
    for (flex, bend), suffix, x in zip(pose, ("l", "r"), (0.092, -0.092)):
        hip = np.array([x, VENT_Y, HIP])
        knee = np.array([x, VENT_Y, KNEE])
        joint = hip + rotate(knee - hip, flex)
        ankle = joint + rotate([0, 0, -0.41], flex - bend)
        Q += (hip + rotate(P - hip, flex)) * W[:, [COL["thigh_" + suffix]]]
        Q += (joint + rotate(P - knee, flex - bend)) * W[:, [COL["calf_" + suffix]]]
        capsules.extend([(hip, joint, 0.080, 0.055), (joint, ankle, 0.055, 0.055)])
    return Q, capsules


def clearance(Q, capsules):
    gaps = []
    for a, b, ra, rb in capsules:
        # Minimise distance to a sphere swept from a to b with linear radius.
        length = np.linalg.norm(b - a)
        axis = (b - a) / length
        along = (Q - a) @ axis
        radial = np.linalg.norm(Q - a - along[:, None] * axis, axis=1)
        slope = (rb - ra) / length
        t = np.clip(along + slope * radial / np.sqrt(1 - slope**2), 0, length)
        gaps.append(np.hypot(radial, along - t) - (ra + slope * t))
    return np.min(gaps, axis=0)


def mesh_gap(grid, pose, closed, sample=None):
    """Interpolate deformed triangles, including both possible quad diagonals."""
    P = grid.reshape(-1, 3)
    Q, caps = deform(P, field(P if sample is None else sample), pose)
    Q = Q.reshape(grid.shape)
    if closed:
        Q = np.concatenate([Q, Q[:, :1]], axis=1)
    a, b = Q[:-1, :-1], Q[:-1, 1:]
    c, d = Q[1:, :-1], Q[1:, 1:]
    triangles = np.array([(a, b, c), (b, c, d), (a, b, d), (a, c, d)])
    samples = np.array([(i, j, 10 - i - j) for i in range(11) for j in range(11-i)]) / 10
    points = samples @ triangles.transpose(0, 2, 3, 1, 4)
    return clearance(points.reshape(-1, 3), caps).min()


def check_field():
    P = skirt(np.linspace(0.12, 1.01, 90))
    W = field(P)
    for weights in (W, field(P, 0.5)):
        assert np.isfinite(weights).all() and weights.min() >= 0
        assert (np.count_nonzero(weights, axis=1) <= 4).all()
        np.testing.assert_allclose(weights.sum(axis=1), 1.0, atol=1e-12)
    np.testing.assert_allclose(field(P * [-1, 1, 1]), W[:, [0, 1, 2, 3, 5, 4, 7, 6]], atol=1e-12)
    np.testing.assert_allclose(field(P, 0)[:, COL["pelvis"]], 1.0)

    # Two sheets 12 mm apart on the same horizontal normals, opposing tags.
    P = P[P[:, 2] < 0.855]
    normal = P - np.column_stack((np.clip(P[:, 0], -0.092, 0.092),
                                  np.full(len(P), VENT_Y), P[:, 2]))
    outer = P + 0.012 * normal / np.linalg.norm(normal, axis=1, keepdims=True)
    tags = np.ones(len(P))
    np.testing.assert_allclose(field(P, side=tags), field(outer, side=-tags), atol=1e-12)
    seam = np.array([[0.21, VENT_Y, z] for z in np.linspace(0.12, 0.85, 80)])
    np.testing.assert_allclose(field(seam + [0, 1e-6, 0]), field(seam - [0, 1e-6, 0]), atol=1e-8)
    front, side, back, waist, rear_knee, rear_hem = field(np.array([
        [0.06, -0.11, 0.65], [0.21, VENT_Y, 0.65], [0, 0.15, 0.72],
        [0, 0.15, 0.92], [0.06, 0.15, 0.49], [0.06, 0.15, 0.14]]))
    assert front[COL["thigh_l"]] > 0.99 and side[COL["thigh_l"]] > 0.99
    assert 0 < back[COL["pelvis"]] < 0.2 and waist[COL["pelvis"]] > 0.7
    assert rear_hem[COL["calf_r"]] > rear_knee[COL["calf_r"]]
    assert rear_hem[COL["calf_l"]] > 0.8
    print("Field, mirror, layer and seam checks passed")


def check_poses():
    # The angle between the hip-to-ring axis and the posed thigh is the
    # residual opening error. A pelvis-locked ring would read the full flex.
    P = skirt([0.72, 0.60, 0.49, 0.14])
    for flex in (30, 90, 130):
        Q, caps = deform(P, field(P), [(flex, 0)] * 2)
        axes = Q.reshape(-1, 360, 3).mean(axis=1) - [0, VENT_Y, HIP]
        direction = rotate([0, 0, -1], flex)
        cosines = axes @ direction / np.linalg.norm(axes, axis=1)
        error = np.degrees(np.arccos(np.clip(cosines, -1, 1))).max()
        gap = clearance(Q, caps).min()
        print(f"Hip {flex:3d} deg    max axis error {error:.2f} deg    min gap {1000*gap:.2f} mm")
        assert gap > 0 and error < 5

    robe = skirt(np.linspace(0.83, 0.125, 11), 30).reshape(-1, 30, 3)
    x, z = np.meshgrid(np.linspace(-0.12, 0.12, 14), np.linspace(0.83, 0.58, 7))
    tabard = np.stack([x, np.full_like(x, VENT_Y - 0.117), z], axis=-1)
    for name, pose in (("run", [(45, 30), (-20, 55)]),
                       ("sprint", [(65, 55), (-25, 75)]),
                       ("tuck", [(130, 100)] * 2)):
        robe_gap = mesh_gap(robe, pose, True)
        tab_gap = mesh_gap(tabard, pose, False)
        print(f"{name:6s}    robe {1000*robe_gap:.2f} mm    tabard {1000*tab_gap:.2f} mm")
        assert min(robe_gap, tab_gap) > 0


def check_slits():
    """Two independent half-lofts. T2 needs new centre vertices, T3 has them."""
    for tier, nu, nv, hem in (("t2", 30, 12, 0.135), ("t3", 28, 11, 0.125)):
        angles = np.arange(nu) * (2 * np.pi / nu) - np.pi / 2
        angles = np.r_[0, angles[(angles > 1e-6) & (angles < np.pi - 1e-6)], np.pi]
        levels = np.sort(np.r_[robeslit.TOP, np.linspace(1.066, hem, nv + 1)])[::-1]
        a, z = np.meshgrid(angles, levels[levels < 0.85])
        panels = []
        for sign in (1, -1):
            P = np.column_stack((sign * 0.225 * np.sin(a.ravel()),
                                 VENT_Y - 0.155 * np.cos(a.ravel()), z.ravel()))
            co, sample = robeslit.lap_points(P, np.full(len(P), sign))
            fixed = P[:, 2] >= robeslit.TOP
            np.testing.assert_allclose(co[fixed], P[fixed])
            np.testing.assert_allclose(sample[fixed], P[fixed])
            assert np.all(sign * sample[:, 0] >= -1e-10)
            assert not robeslit.robe_island(co)
            panels.append((co.reshape(*z.shape, 3), sample))
        left, right = [grid[-1, [0, -1]] for grid, sample in panels]
        np.testing.assert_allclose(right[:, 0] - left[:, 0], robeslit.LAP)
        np.testing.assert_allclose(right[:, 1] - left[:, 1], robeslit.DEPTH)
        assert robeslit.robe_island(np.vstack([p for _, p in panels]))
        for label, pose in (("run", [(45, 30), (-20, 55)]),
                            ("sprint", [(65, 55), (-25, 75)]),
                            ("tuck", [(130, 100)] * 2)):
            gap = min(mesh_gap(grid, pose, False, sample) for grid, sample in panels)
            lips = []
            for grid, sample in panels:
                q, _ = deform(grid.reshape(-1, 3), field(sample), pose)
                lips.append(q.reshape(grid.shape)[-1, [0, -1]])
            front, back = np.linalg.norm(lips[0] - lips[1], axis=1)
            print(f"{tier} {label:6s}  min gap {1000*gap:.2f} mm  lip distances {front:.3f}/{back:.3f} m")
            assert gap > 0
            if label != "tuck":
                assert front > back > 0.10


def check_soulbinder():
    """Model the T2 open coat and separate apron, and T3 closed vestment."""
    coat = np.linspace(0.03 * 2 * np.pi, np.pi, 16)
    vest = np.r_[0, np.deg2rad(np.arange(6, 180, 12)), np.pi]
    apron = np.r_[0, np.linspace(0.105 / 9, 0.105, 5)]
    for part, angles, top, hem, nv, openings in (
        ("coat", coat, 1.05, 0.32, 13, ("rear",)),
        ("apron", apron, 1.07, 0.60, 10, ("front",)),
        ("vest", vest, 1.05, 0.43, 11, ("front", "rear")),
    ):
        levels = np.linspace(top, hem, nv + 1)
        a, z = np.meshgrid(angles, np.sort(np.r_[robeslit.TOP, levels[levels < 0.85]])[::-1])
        if part == "apron":
            x = a * (1 + 0.05 * (top - z) / (top - hem))
            y = np.full_like(z, VENT_Y - 0.175)
        else:
            x = 0.225 * np.sin(a)
            y = VENT_Y - 0.155 * np.cos(a)
        halves = []
        for sign in (1, -1):
            P = np.column_stack(((sign * x).ravel(), y.ravel(), z.ravel()))
            co, sample = robeslit.lap_points(P, np.full(len(P), sign), openings=openings)
            fixed = P[:, 2] >= robeslit.TOP
            if part == "coat":
                fixed |= P[:, 1] < VENT_Y  # preserve the existing open front
            np.testing.assert_allclose(co[fixed], P[fixed])
            np.testing.assert_allclose(sample[fixed], P[fixed])
            assert np.all(sign * sample[:, 0] >= -1e-10)
            halves.append((co.reshape(*z.shape, 3), sample))
        edges = [0 if where == "front" else -1 for where in openings]
        left, right = [grid[-1, edges] for grid, _ in halves]
        np.testing.assert_allclose(right[:, 0] - left[:, 0], robeslit.LAP)
        np.testing.assert_allclose(right[:, 1] - left[:, 1], robeslit.DEPTH)
        for label, pose in (("run", [(45, 30), (-20, 55)]),
                            ("sprint", [(65, 55), (-25, 75)]),
                            ("tuck", [(130, 100)] * 2)):
            gap = min(mesh_gap(grid, pose, False, sample) for grid, sample in halves)
            lips = []
            for grid, sample in halves:
                q, _ = deform(grid.reshape(-1, 3), field(sample), pose)
                lips.append(q.reshape(grid.shape)[-1, edges])
            separation = np.linalg.norm(lips[0] - lips[1], axis=1)
            print(f"Soulbinder {part:5s} {label:6s}  min gap {1000*gap:.2f} mm  "
                  f"min slit separation {separation.min():.3f} m")
            assert gap > 0
            if label != "tuck":
                assert separation.min() > 0.10


if __name__ == "__main__":
    check_field()
    check_poses()
    check_slits()
    check_soulbinder()
