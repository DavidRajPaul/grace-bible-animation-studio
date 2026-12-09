"""One metric 2.5D state for the existing family gait and directional rendering.

Coordinates: forward X, down Y, lateral Z. The original sagittal contact solver
is authoritative. Parallel lateral limb planes are an explicit initial model,
not a 3D gait solver; yaw/roll, lateral weight shift and turns remain open.
"""
from dataclasses import dataclass
import math
from types import MappingProxyType
import numpy as np
from family_gait import pose, rot
from procedural_tailor import from_record

VIEWS = ('side_right', 'front')

@dataclass(frozen=True)
class Widths:
    chest: float
    waist: float
    hip: float
    neck: float
    head: float
    stance: float
    def __post_init__(self):
        if not all(math.isfinite(x) and x > 0 for x in vars(self).values()):
            raise ValueError('invalid transverse dimensions')
        if not self.neck < self.head < self.chest or self.stance >= self.hip:
            raise ValueError('incompatible transverse dimensions')

def widths_for(record, body=None):
    """Explicit build/age width defaults, independent of ID and costume.

    These are calibration candidates, not measurements of approved artwork.
    Can be overridden by a validated Widths object for a new character.
    """
    b = body or from_record(record)
    build = record.family.build
    chest, waist, hip = {
        'slender': (.92, .73, .90), 'average': (.96, .80, .92),
        'athletic': (.96, .74, .83), 'stocky': (1.01, .94, .98),
        'fuller': (1.04, .96, 1.09), 'broad': (1.02, .84, .92),
    }[build]
    w = b.shoulder
    head = b.head_height * (.77 if record.family.age == 'school_age' else .72)
    # Broad stylized head and leg sockets with measured lateral clearance.
    hip = max(w * hip, 4.2 * b.leg_radius)
    return Widths(w * chest, w * waist, hip, b.neck, head,
                  max(2.08 * b.leg_radius, hip * .49))

def xyz(p, lateral=0.):
    return float(p[0]), float(p[1]), float(lateral)

def project(point, view):
    if view == 'side_right': return point[0], point[1]
    if view == 'front': return point[2], point[1]
    raise ValueError('unregistered projection ' + str(view))

def depth(point, view):
    if view == 'side_right': return point[2]
    if view == 'front': return point[0]
    raise ValueError('unregistered projection ' + str(view))

@dataclass(frozen=True)
class Leg:
    points: tuple
    pitch: float
    contact: bool
    anchor: tuple | None
    pivot: float | None
    flex: float
    limit_exceeded: bool
    stance: float | None

    @property
    def contact_point(self):
        """The active heel/toe pivot on the ground, not the stride reference."""
        return None if not self.contact else (self.anchor[0]+self.pivot,0.,self.anchor[2])

@dataclass(frozen=True)
class MetricPose:
    family_id: str
    mode: str
    time: float
    root: tuple
    pelvis: tuple
    spine: tuple
    shoulder_center: tuple
    neck: tuple
    head: tuple
    arms: tuple
    legs: tuple
    lean: float
    phase: float
    flight: bool
    widths: Widths
    sockets: object

    @property
    def orientations(self):
        """Pitch/yaw/roll in degrees; only existing sagittal torso lean is solved."""
        return MappingProxyType({'pelvis':(0.,0.,0.),'torso':(self.lean,0.,0.),'head':(0.,0.,0.)})

    def sagittal(self):
        """Lossless adapter for the existing side garment and limb solvers."""
        legs = []
        for leg in self.legs:
            data = dict(points=tuple(project(p, 'side_right') for p in leg.points),
                        ankle=project(leg.points[-1], 'side_right'),
                        pitch=leg.pitch, contact=leg.contact, flex=leg.flex,
                        limit_exceeded=leg.limit_exceeded)
            if leg.contact:
                data.update(anchor=leg.anchor[0], pivot=leg.pivot, stance=leg.stance)
            legs.append(data)
        return dict(root=self.root[0], hip=project(self.pelvis, 'side_right'),
                    legs=legs, arms=[tuple(project(p, 'side_right') for p in arm) for arm in self.arms],
                    shoulder=project(self.shoulder_center, 'side_right'),
                    lean=self.lean, phase=self.phase, flight=self.flight)

    def screen(self, point, view, origin, scale):
        """Orthographic treadmill camera; constant metric scale, not per-actor zoom."""
        x, y = project(point, view)
        if view == 'side_right': x -= self.root[0]
        return np.array((origin[0] + scale*x, origin[1] + scale*y))


def sample(record, time, mode='walk', widths=None, *, arm_clearance=False):
    if mode not in record.gaits:
        raise ValueError('unsupported motion profile: ' + mode)
    if not math.isfinite(time): raise ValueError('invalid time')
    b = from_record(record)
    w = widths or widths_for(record, b)
    p = pose(record, time, mode)  # exactly one locomotion calculation
    hip = p['hip']; angle = math.radians(p['lean'])
    def bodypoint(x, y):
        u,v = rot(x,y,angle)
        return xyz((hip[0]+u,hip[1]+v))
    neck = bodypoint(*record.sockets['neck'])
    head = bodypoint(record.sockets['neck'][0], record.sockets['neck'][1]-b.head_height*.48)
    arms=[]; legs=[]
    for i, sign in enumerate((-1, 1)):
        arm=tuple(xyz(q, sign*b.shoulder/2) for q in p['arms'][i])
        if arm_clearance:
            # Rotate complete limb about shoulder along forward axis, preserving
            # both segment lengths. Angle responds to actual sagittal swing.
            shoulder=np.asarray(arm[0]); swing=abs(arm[-1][0]-arm[0][0]); a=sign*math.radians(8+min(10,18*swing/b.torso))
            c,si=math.cos(a),math.sin(a); rotation=np.array([[1,0,0],[0,c,-si],[0,si,c]])
            arm=tuple(tuple(shoulder+rotation@(np.asarray(q)-shoulder)) for q in arm)
        arms.append(arm)
        l = p['legs'][i]; z = sign*w.stance/2
        legs.append(Leg(tuple(xyz(q,z) for q in l['points']), l['pitch'], l['contact'],
                        (l['anchor'],0.,z) if l['contact'] else None,
                        l.get('pivot'), l['flex'], l['limit_exceeded'], l.get('stance')))
    sockets = MappingProxyType({'head':head, 'neck':neck, 'waist':xyz(hip),
                                'left_shoulder':arms[0][0], 'right_shoulder':arms[1][0],
                                'left_wrist':arms[0][-1], 'right_wrist':arms[1][-1]})
    return MetricPose(record.family.id,mode,time,(p['root'],0.,0.),xyz(hip),
                      (xyz(hip),bodypoint(0,-b.torso*.5),neck),xyz(p['shoulder']),neck,head,
                      tuple(arms),tuple(legs),p['lean'],p['phase'],p['flight'],w,sockets)
