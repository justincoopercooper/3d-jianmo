"""Symmetric, C2 lower-jaw morphs in world mm (front -Y, up +Z).

Run with NumPy/SciPy outside Blender. Input landmarks and semantic masks belong
to the character. No registration, mesh writes, or changes to lida_face_form.
"""

from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

TIP_FRACTION = .125


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ease(u):
    t = np.clip(u, 0., 1.)
    return t**3 * (10 + t * (-15 + 6*t))


def rear_fade(depth, width):
    # Integral of t times a cubic cutoff on the final quarter. This follows
    # the receding cheek without creating a second ridge behind the first one.
    t = np.clip(depth / width, 0., 1.)
    e = .25
    u = np.clip((1-t)/e, 0., 1.)
    tail = e * (u**3 - .5*u**4 - e*(.75*u**4 - .4*u**5))
    body = ((1-e)**2 - np.minimum(t, 1-e)**2) / 2
    falloff = (tail + body) / (.5 - .5*e + .15*e*e)
    return 1 - (1 - falloff)*ease(t/.15)


def signed_rows(points, ridge, axis, levels):
    sides = []
    for sign in (-1, 1):
        row = points[ridge & ((points[:, 0] - axis) * sign > 0)]
        require(len(row) > 5, 'Missing ridge on one side')
        z, i = np.unique(row[:, 2], return_index=True)
        require(z[0] <= levels.min() and z[-1] >= levels.max(), 'Ridge does not cover the jaw')
        sides.append(np.array([np.interp(levels, z, row[i, dim]) for dim in (0, 1)]))
    return np.array(sides)


@dataclass(frozen=True)
class Profile:
    center: float
    bottom: float
    span: float
    radius: np.ndarray
    depth: np.ndarray
    bias: float

    @classmethod
    def measure(cls, p, ridge, axis_hint, lip_z, bias=1.11):
        bottom = float(p[ridge, 2].min())
        span = float(min(lip_z) - bottom)
        require(np.isfinite(span) and span > 0 and 1 <= bias <= 2.5, 'Bad jaw landmarks')
        u = np.linspace(.03, 1., 256)
        left, right = signed_rows(p, ridge, axis_hint, bottom + u*span)
        center = float(np.median((left[0] + right[0]) / 2))
        radius = (right[0] - left[0]) / 2
        depth = (right[1] + left[1]) / 2
        require(np.all(radius > 0) and radius[-1] > radius[0], 'Check ridge winding or axis')
        return cls(center, bottom, span, np.polyfit(u, radius, 4), np.polyfit(u, depth, 4), bias)

    def field(self, points):
        x, y, z = points.T
        t = np.clip((z - self.bottom) / self.span, 0., 1.)
        s = abs(x - self.center)
        radius = np.maximum(np.polyval(self.radius, t), .05*self.span)
        depth = (y - np.polyval(self.depth, t)) / self.span
        # Quintic edges protect the facial midline, lips and rear jaw-to-neck fold.
        inner = .53 * radius
        lateral = ease((s - inner) / (.86*radius - inner))
        anterior = ease((depth + .80) / .64)
        end = .48 + .26*ease((t - .19) / .32)
        posterior = rear_fade(depth, end)
        # Broaden the shoulder of the bell so the flanks straighten without
        # denting the middle. The whole tip and everything at lip height stay put.
        h = np.clip((t - TIP_FRACTION) / (1 - TIP_FRACTION), 0., 1.)
        u = self.bias * h / (1 + (self.bias - 1)*h)
        f = 4*u*(1-u)
        bell = f**3 * (3 - 2*f)
        return lateral * anterior * posterior * bell


def weld(points, triangles):
    p = np.asarray(points, float)
    t = np.asarray(triangles)
    require(p.ndim == 2 and p.shape[1] == 3 and np.isfinite(p).all(), 'Invalid points')
    require(t.ndim == 2 and t.shape[1] == 3 and t.dtype.kind in 'iu' and
            t.min() >= 0 and t.max() < len(p), 'Invalid triangle indices')
    v, first, inv = np.unique(p, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    return v, inv[t], first, inv


def mesh_graph(p, t):
    edges = np.column_stack((t.ravel(), t[:, [1, 2, 0]].ravel()))
    edges = np.unique(np.sort(edges, axis=1), axis=0)
    lengths = np.linalg.norm(p[edges[:, 0]] - p[edges[:, 1]], axis=1)
    g = coo_matrix((lengths, edges.T), shape=(len(p), len(p))).tocsr()
    return g + g.T


def vertex_normals(p, t):
    a, b, c = p[t].transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    v = np.zeros_like(p)
    for j in t.T:
        np.add.at(v, j, normal)
    return v / np.maximum(1e-12, np.linalg.norm(v, axis=1)[:, None])


def domain(p, t, ridge, skin, protected, profile):
    """Flood only the skin sheet connected to the traced lower crest."""
    vn = vertex_normals(p, t)
    x = p[:, 0] - profile.center
    outward = vn[:, 0] * np.sign(x)
    fence = skin & ~protected & (vn[:, 2] < -.12) & (outward > -.04)
    seed = ridge & fence & (p[:, 2] < profile.bottom + profile.span)
    require(seed.any(), 'No unprotected skin on lower crest')
    graph = mesh_graph(p, t)
    sub = graph[fence][:, fence]
    dist = dijkstra(sub, indices=np.flatnonzero(seed[fence]), min_only=True, limit=profile.span)
    sheet = np.zeros(len(p), bool)
    sheet[fence] = np.isfinite(dist)
    return sheet, graph


def slices(p, t, levels):
    edges = np.unique(np.sort(np.column_stack((t.ravel(), t[:, [1, 2, 0]].ravel())), axis=1), axis=0)
    a, b = p[edges].transpose(1, 0, 2)
    low, high = np.minimum(a[:, 2], b[:, 2]), np.maximum(a[:, 2], b[:, 2])
    for z in levels:
        active = (low <= z) & (z <= high) & (low != high)
        q, r = a[active], b[active]
        f = (z - q[:, 2]) / (r[:, 2] - q[:, 2])
        yield edges[active], f, q + f[:, None]*(r - q)


def front_envelope(p, t, levels, center):
    """True outermost +/-X intersection of a skin patch at each given Z."""
    result = np.empty((len(levels), 2))
    for n, (_, _, xy) in enumerate(slices(p, t, levels)):
        x = xy[:, 0]
        require(x.size and x.min() < center < x.max(), 'Incomplete cross section')
        result[n] = (center - x.min(), x.max() - center)
    return result


def oblique_ink(points, triangles, sheet, profile, signed, strengths, yaw=39.):
    """Track the exposed jaw in rest coordinates over the entire preset range."""
    patch = triangles[sheet[triangles].all(1)]
    z = profile.bottom + profile.span*np.linspace(.15, .96, 240)
    rim = []
    for (i, j), f, xyz in ((edges.T, f, pos) for edges, f, pos in slices(points, patch, z)):
        dx = signed[i] + f*(signed[j]-signed[i])
        for strength in (0., *strengths):
            for side in (-1, 1):
                projected = side*(xyz[:, 0]+strength*dx) - np.tan(np.radians(yaw))*xyz[:, 1]
                rim.append(xyz[np.argmax(projected)])
    near = points[sheet]
    distance = cKDTree(rim).query(near)[0] / profile.span
    height = (near[:, 2] - profile.bottom) / profile.span
    w = np.zeros(len(points))
    w[sheet] = ease((.23-distance)/.15)*ease((1.04-height)/.20)
    return w


def components(graph, mask):
    return connected_components(graph[mask][:, mask], directed=False)[0]


def solve(points, triangles, *, face_lock, ridge, skin, guards, axis_hint, lip_z,
          cheek_release, bias=1.11):
    """Return a signed unit X field and audit data. Any protected UV copy wins.

    Face_Lock may be a broad old exclusion group. Reopen only the connected,
    below-lip skin sheet; named anatomical guards are never reopened.
    """
    p, t, first, inv = weld(points, triangles)

    def collapse(raw):
        raw = np.asarray(raw)
        require(raw.shape == inv.shape and np.isfinite(raw).all(), 'Invalid vertex mask')
        out = np.zeros(len(p), bool)
        np.logical_or.at(out, inv, raw > 0)
        return out

    old, crest, skin = map(collapse, (face_lock, ridge, skin))
    require(old.any() and crest.any() and skin.any(), 'Empty input mask')
    required = {'eyes', 'eye_corners', 'brows', 'nose', 'mouth', 'lip_corners', 'ears', 'hair', 'neck'}
    require(required <= guards.keys(), 'Explicit anatomical protection required')
    protected = np.zeros(len(p), bool)
    for label, mask in guards.items():
        resolved = collapse(mask)
        require(resolved.any(), 'Empty guard: ' + label)
        protected |= resolved
    profile = Profile.measure(p, crest, axis_hint, lip_z, bias)
    protected |= old & ~collapse(cheek_release)
    sheet, g = domain(p, t, crest, skin, protected, profile)
    field = profile.field(p)
    tip_limit = profile.bottom + TIP_FRACTION * profile.span
    eligible = sheet & (field > 0)
    require(np.all((p[eligible, 2] > tip_limit) & (p[eligible, 2] < min(lip_z))),
            'Cheek weights overlap tip or lip line')
    locked = ~eligible
    # Boundary vertices must already have smoothly reached zero. A missing
    # mask sample inside the bell is an error, never silently punch a hole.
    border = ~sheet & (g @ eligible.astype(float) > 0)
    require(not np.any(field[border] > 1e-8), 'Unsafe boundary inside C2 support')
    require(eligible.any() and not np.any(eligible & protected), 'Unsafe protected overlap')
    count = components(g, eligible)
    require(count == 2, 'Expected two separate, connected cheek patches')
    for sign in (-1, 1):
        flank = eligible & crest & (sign * (p[:, 0] - profile.center) > 0)
        require(flank.any() and field[flank].max() > .975, 'Lower ridge missing or underweighted')
    require(np.all(field[eligible] <= 1. + 1e-12), 'Unexpected peak')
    reflected = p[eligible].copy()
    reflected[:, 0] = 2*profile.center - reflected[:, 0]
    parity = float(np.max(abs(profile.field(reflected) - field[eligible])))
    require(parity < 1e-12, 'Asymmetric kernel')
    signed = np.where(eligible, np.sign(profile.center - p[:, 0])*field, 0.)
    stats = {'center_mm': profile.center, 'chin_z_mm': profile.bottom, 'lip_limit_mm': min(lip_z),
             'tip_lock_z_mm': tip_limit, 'peak_bias': bias, 'support_positions': int(eligible.sum()),
             'released_old_lock_positions': int((eligible & old).sum()),
             'mobile_crest_positions': int((eligible & crest).sum()),
             'components': count, 'analytic_mirror_error_per_mm': parity}
    return signed[inv], locked[inv], sheet[inv], profile, stats


def rear_check(points, patch, profile, dx):
    """Catch a second bulge behind a narrowed crest, invisible from the front."""
    worst = 0.
    levels = profile.bottom + profile.span*np.linspace(.16, .97, 163)
    for edges, f, xy in slices(points, patch, levels):
        i, j = edges.T
        movement = dx[i] + f*(dx[j]-dx[i])
        for sign in (-1, 1):
            radius = sign*(xy[:, 0]-profile.center)
            order = np.flatnonzero(radius > 0)
            order = order[np.argsort(xy[order, 1])]
            back = order[np.argmax(radius[order]):]
            before, after = radius[back], radius[back] + sign*movement[back]
            growth = (after - np.minimum.accumulate(after)) - (before - np.minimum.accumulate(before))
            worst = max(worst, float(growth.max()))
    return worst


def silhouette_check(points, triangles, sheet, profile, dx, target, tolerance=.05):
    """Measure both changed half-widths at matched Z on the actual output mesh."""
    require(0 < target < .2 * profile.span, 'Inset outside supported range')
    require(np.isfinite(dx).all() and np.all(dx[~sheet] == 0), 'Displacement escaped jaw')
    require(np.all(abs(dx[dx != 0]) < abs(points[dx != 0, 0] - profile.center)), 'Midline crossing')
    require(np.all(dx * (points[:, 0] - profile.center) <= 0), 'Outward displacement')
    patch = triangles[sheet[triangles].all(1)]
    # Include all triangle breakpoints in addition to 1025 regular slices.
    start, stop = profile.bottom + TIP_FRACTION*profile.span, profile.bottom + profile.span
    levels = np.unique(np.r_[points[np.unique(patch), 2], np.linspace(start, stop, 1025)])
    levels = levels[(levels >= start) & (levels <= stop)]
    before = front_envelope(points, patch, levels, profile.center)
    result = points.copy()
    result[:, 0] += dx
    after = front_envelope(result, patch, levels, profile.center)
    inset = before - after
    pair_error = float(abs(inset[:, 0] - inset[:, 1]).max())
    residual = float(abs(after[:, 0] - after[:, 1]).max())
    crest_peaks = inset.max(0)
    stats = {'rows': len(levels), 'z_range_mm': [start, stop],
             'inset_symmetry_max_mm': pair_error, 'contour_symmetry_max_mm': residual,
             'additional_rear_bulge_mm': rear_check(points, patch, profile, dx),
             'base_contour_symmetry_max_mm': float(abs(before[:, 0]-before[:, 1]).max()),
             'side_peak_mm': crest_peaks.tolist(), 'peak_z_mm': levels[inset.argmax(0)].tolist(),
             'target_mm': target}
    require(pair_error < tolerance and residual < tolerance, f'Symmetry exceeded: {stats}')
    require(stats['additional_rear_bulge_mm'] < tolerance, f'Rear contour buckled: {stats}')
    require(np.all(abs(crest_peaks - target) < tolerance), f'Wrong visible inset: {stats}')
    require(np.all(np.diff(after, axis=0) > -1e-5), 'Inverted taper in the silhouette')
    return stats, np.column_stack([levels, before, after])
