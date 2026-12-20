"""Iris registration, artwork ink tracking and constrained frontal profiles.

Image coordinates are pixel centres. The fitting frame has the same orientation
as the orthographic camera and the same pixel pitch as the source artwork.
"""

import cv2
import numpy as np
import osqp
from scipy import sparse
from scipy.interpolate import BSpline
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.optimize import minimize


def registration(ref, model):
    a, b = [np.asarray(m['centers_px']) for m in (ref, model)]
    f = complex(*(a[1]-a[0])) / complex(*(b[1]-b[0]))
    rot = np.array([[f.real, -f.imag], [f.imag, f.real]]) / abs(f)
    c = a.mean(0)
    aligned = np.column_stack([np.eye(2)*abs(f), c-abs(f)*b.mean(0)])
    to_art = np.column_stack([rot, c-rot @ c])
    model_to_art = to_art @ np.vstack([aligned, [0, 0, 1]])
    paired = b @ model_to_art[:, :2].T + model_to_art[:, 2]
    assert np.max(abs(paired-a)) < 1e-9
    return aligned, to_art, model_to_art


def trace_ink(image, mid, spacing, start_y, end_y, seed, max_width, *, ink_mode='auto'):
    """Track each cheek from an unambiguous row in both directions.

    Select the skin-facing edge when two strokes join (e.g. the neck and
    the jaw). Never treat the midpoint of a merged run as the outline.
    ink_mode: 'warm' (warm brown ink only), 'dark' (neutral/black/gray/navy dark ink),
    or 'auto' (try warm ink first, then fall back to neutral dark ink).
    """
    r, g, b = image.astype(np.int16).transpose(2, 0, 1)
    luma = (77 * r + 150 * g + 29 * b) >> 8
    warm_dark = (g < 114) & (r - g > 20) & (g - b > 4)
    neutral_dark = (luma < 115) & (np.maximum(np.maximum(r, g), b) < 140)
    if ink_mode == 'warm':
        modes = [('warm', warm_dark, g)]
    elif ink_mode == 'dark':
        modes = [('dark', neutral_dark, luma)]
    elif ink_mode == 'auto':
        modes = [('warm', warm_dark, g), ('dark', neutral_dark, luma)]
    else:
        raise ValueError(f'Unknown ink_mode: {ink_mode}')

    rows = np.arange(min(start_y), end_y+1)
    last_error = None
    for _, dark, weight_chan in modes:
        lines = np.full((len(rows), 2), np.nan)
        widths = np.full_like(lines, np.nan)
        tones = []
        for side, sign in enumerate((-1, 1)):
            for direction in (-1, 1):
                x = mid + sign * seed[1]*spacing
                slope = -sign * .4
                for y in range(seed[0], start_y[side]-1 if direction < 0 else end_y+1, direction):
                    j = y-rows[0]
                    pred = x+direction*slope
                    ids = np.flatnonzero(dark[y] & (sign*(np.arange(len(dark[y]))-mid) > 0))
                    candidates = []
                    width = max_width * np.hypot(1, slope)
                    for run in np.split(ids, np.flatnonzero(np.diff(ids) > 1)+1):
                        if len(run) < 2:
                            continue
                        edge = run[0] if sign > 0 else run[-1]
                        if len(run) > 1.35*width:
                            center = edge + sign*(width-1)/2
                        else:
                            w = np.maximum(1., 145.-weight_chan[y, run])
                            center = np.average(run, weights=w)
                        score = abs(center-pred) + .024*float(weight_chan[y, run].min())
                        candidates.append((score, center, run))
                    if not candidates:
                        x = pred
                        continue
                    cost, xnew, run = min(candidates, key=lambda t: t[0])
                    if cost > (.030 if y == seed[0] else .011)*spacing:
                        x = pred
                        continue
                    if y != seed[0]:
                        slope = np.clip(.87*slope+.13*(xnew-x)*direction, -3.4, 3.4)
                    x = lines[j, side] = xnew
                    widths[j, side] = len(run)
                    if abs(len(run)-width) < .3*width:
                        tones.append(image[y, int(round(x))])
        normal_widths = []
        ok = True
        for side in (0, 1):
            x = lines[:, side]
            valid = np.isfinite(x)
            if valid.sum() < .93*(end_y-start_y[side]):
                ok = False
                last_error = ValueError('Contour tracking lost the outline ink')
                break
            interp = np.interp(rows, rows[valid], x[valid])
            baseline = gaussian_filter1d(median_filter(interp, 7), 6)
            valid &= abs(x-baseline) < .004*spacing
            x[~valid] = np.nan
            slope = np.gradient(baseline)
            normal_widths.extend((widths[valid, side]/np.hypot(1, slope[valid])).tolist())
        if ok:
            return rows, lines, float(np.median(normal_widths)), np.median(tones, axis=0).round().astype(int)
    raise last_error or ValueError('Contour tracking lost the outline ink')


def smooth_profile(rows, values, confidence, pitch, *, convex=False, roughness=2.):
    """Cubic B-spline with a bending penalty and optional shape constraints.

    Non-increasing first differences and non-positive second derivatives
    prevent a waist at lip level even where a cheek is partially hidden.
    """
    lo, hi = rows[0], rows[-1]
    knots = np.r_[[lo]*3, np.linspace(lo, hi, int(np.ceil((hi-lo)/pitch))+1), [hi]*3]
    size = len(knots)-4
    basis = BSpline(knots, np.eye(size), 3)
    B = basis(rows)
    D = basis(np.unique(knots), 2) * pitch**2
    weighted = B.T * confidence
    H = weighted @ B + roughness * D.T @ D
    rhs = weighted @ values
    if convex:
        A = np.vstack((D, basis(lo, 1)*pitch))
        problem = osqp.OSQP()
        problem.setup(P=sparse.csc_matrix(np.triu(H)), q=-rhs,
                      A=sparse.csc_matrix(A), l=None, u=np.zeros(len(A)),
                      verbose=False, eps_abs=1e-8, eps_rel=1e-9, max_iter=20000)
        solved = problem.solve(raise_error=True)
        co = solved.x
        if np.max(A @ co) > 1e-5:
            raise ValueError('Unexpected inward bend')
    else:
        co = np.linalg.solve(H, rhs)
    return BSpline(knots, co, 3)


def section_matrix(p, patch, heights, rear_limit):
    """Barycentric section matrix, reusable because the fit never changes Y/Z."""
    from lida_vchin_safe import slices
    indices, weights, counts = [], [], []
    # A section clipped by a depth plane can have its extreme inside a face,
    # not on an edge. Include the ray/triangle hits at this plane as well.
    a, b, c = p[patch].transpose(1, 0, 2)
    v, w = b-a, c-a
    det = v[:, 1]*w[:, 2] - v[:, 2]*w[:, 1]
    lo, hi = p[patch, 2].min(1), p[patch, 2].max(1)
    for i, (edges, frac, xy) in enumerate(slices(p, patch, heights)):
        use = xy[:, 1] <= rear_limit[i]
        front = edges[use]
        indices.append(front.ravel())
        weights.append(np.column_stack([1.-frac[use], frac[use]]).ravel())
        ix = np.flatnonzero((lo <= heights[i]) & (hi >= heights[i]) & (abs(det) > 1e-12))
        dy, dz = rear_limit[i]-a[ix, 1], heights[i]-a[ix, 2]
        u = (dy*w[ix, 2] - dz*w[ix, 1]) / det[ix]
        t = (dz*v[ix, 1] - dy*v[ix, 2]) / det[ix]
        valid = (u >= 0.) & (t >= 0.) & (u+t <= 1.)
        indices.append(patch[ix[valid]].ravel())
        weights.append(np.column_stack([1.-u-t, u, t])[valid].ravel())
        counts.extend((len(front), valid.sum()))
        if counts[-1] + counts[-2] == 0:
            raise ValueError(f'Missing skin at {heights[i]:.3f}')
    nnz = np.repeat(np.tile([2, 3], len(heights)), counts)
    ptr = np.r_[0, nnz.cumsum()]
    rows = np.r_[0, np.cumsum(counts)[1::2]]
    return sparse.csr_matrix((np.concatenate(weights), np.concatenate(indices), ptr),
                             shape=(rows[-1], len(p))), rows


def flanks(x, rows):
    pairs = np.array([(np.argmin(x[a:b])+a, np.argmax(x[a:b])+a) for a,b in zip(rows, rows[1:])])
    return pairs, x[pairs]*[-1., 1.]


def profile_samples(p, patch, heights, axis, rear_limit):
    """Intersect the actual triangles, retaining both flank points and depth."""
    samples, rows = section_matrix(p, patch, heights, rear_limit)
    pairs, radius = flanks(samples @ p[:, 0] - axis, rows)
    return np.stack([radius, (samples @ p[:, 1])[pairs]], axis=-1)


def balance_sections(p, graph, triangles, patch, heights, axis, rear_limit, displacement, clear):
    """Compensate for interpolation on unequal left/right triangulations.

    Project the symmetric continuous field onto the two sampled mesh flanks.
    Penalize changes to that field and its gradient. Hard locks remain outside
    the system. Re-evaluate the active triangles after each projection.
    """
    rows_op, rows = section_matrix(p, patch, heights, rear_limit)
    x = rows_op @ p[:, 0] - axis
    _, initial = flanks(x, rows)
    raw = initial[:, 1]-initial[:, 0]
    # Where both sides are visible, bound the radius mismatch as well. A
    # locked vertex must not be shifted to undo asymmetry already in the base.
    tol = .046
    allowance = np.where(clear, tol, .040)
    lo, hi = raw-allowance, raw+allowance
    paired = clear & (abs(raw) < 2*tol)
    lo[paired] = np.maximum(lo[paired], -tol)
    hi[paired] = np.minimum(hi[paired], tol)
    active = np.flatnonzero(displacement)
    dx = displacement[active]
    op = rows_op[:, active]
    start = x + op @ dx
    pairs, radii = flanks(start, rows)
    # Only optimize a two-ring neighbourhood of the actual support edges.
    support = np.zeros(len(p), bool)
    support[rows_op[pairs.ravel()].indices] = True
    for _ in range(2):
        support |= (graph @ support) > 0
    active = active[support[active]]
    dx = displacement[active]
    op = rows_op[:, active]
    local = graph[active].copy()
    local.data = 1./np.maximum(local.data, .25)**2
    laplace = sparse.diags(local.sum(1).A1) - local[:, active]
    reg = sparse.eye(len(active)) + 1.25*laplace
    limit = np.minimum(1., .16+abs(dx)*2.)
    lower = np.where(dx > 0., np.maximum(-limit, -dx*.95), -limit)
    upper = np.where(dx < 0., np.minimum(limit, -dx*.95), limit)
    # Exclude only samples which provably cannot become extrema within the
    # correction bounds. This keeps the active-flank search inexpensive.
    ids = np.repeat(np.arange(len(heights)), np.diff(rows))
    side = (start > 0).astype(int)
    use = abs(start) >= radii[ids, side]-2*limit.max()-.001
    blocks = ids[use]*2+side[use]
    order = np.argsort(blocks)
    ptr = np.r_[0, np.bincount(blocks).cumsum()]
    assert np.all(np.diff(ptr) > 0)
    signs = np.sign(start[use][order])
    constant = abs(start[use][order])
    coeff = op[use][order].multiply(signs[:, None]).tocsr()
    transpose = coeff.T.tocsr()
    groups = blocks[order]
    def objective(correction, penalty, power):
        projected = constant + coeff @ correction
        outer = np.maximum.reduceat(projected, ptr[:-1])
        diff = outer[1::2] - outer[::2]
        err = diff - np.clip(diff, lo, hi)
        slope = err * np.power(err/.01, power-2)
        cost = reg @ correction
        peaks = outer[groups] == projected
        grad = np.zeros(len(projected))
        grad[peaks] = (slope[groups[peaks]//2] * signs[peaks] /
                       np.bincount(groups[peaks])[groups[peaks]])
        return (.5*(correction @ cost) + penalty*(err @ slope)/power,
                cost + penalty*(transpose @ grad))
    correction = np.zeros(len(active))
    for penalty, power in ((200., 2), (5000., 2), (50000., 4), (500000., 8)):
        result = minimize(objective, correction, args=(penalty, power), method='L-BFGS-B',
                          bounds=list(zip(lower, upper)), jac=True,
                          options={'ftol': 1.e-13, 'maxiter': 600, 'maxls': 60, 'maxcor': 20})
        correction = result.x
        _, radii = flanks(start + op @ correction, rows)
        diff = radii[:, 1]-radii[:, 0]
        if np.max(abs(diff-raw)) < .048 and np.max(abs(diff[paired])) < .048:
            break
    answer = displacement.copy()
    answer[active] += correction
    # Sliver triangles at the ear weld can rotate excessively even when the
    # measured boundary is smooth. Relax only the unsampled neighbours.
    free = (answer != 0.) & (rows_op.getnnz(axis=0) == 0)
    affected = triangles[(answer[triangles] != 0).any(1)]
    def normals(d):
        q = p[affected].copy()
        q[:, :, 0] += d[affected]
        a, b, c = q.transpose(1, 0, 2)
        return np.cross(b-a, c-a)
    old = normals(np.zeros(len(p)))
    unit = old/np.linalg.norm(old, axis=1)[:, None]
    for _ in range(10):
        current = normals(answer)
        norm = np.linalg.norm(current, axis=1)
        cos = (current*unit).sum(axis=1)/norm
        bad = cos < .23
        if not bad.any():
            break
        # Gradient of n0 dot n - 0.3 |n| with respect to each local x.
        tri = affected[bad]
        goal = unit[bad] - .30*current[bad]/norm[bad, None]
        opposite = p[tri[:, [1,2,0]]] - p[tri[:, [2,0,1]]]
        grad = opposite[:, :, 1]*goal[:, None, 2] - opposite[:, :, 2]*goal[:, None, 1]
        grad *= free[tri]
        step = (.30-cos[bad])*norm[bad] / np.maximum(1.e-12, (grad**2).sum(1))
        np.add.at(answer, tri, (grad*step[:, None]).clip(-.12, .12))
    if cos.min() < .2 or (answer*displacement < 0.).any():
        raise ValueError('Unstable surface at a constrained flank')
    return answer
