"""Reject incompatible anatomy/wardrobe rather than silently stretching it."""
import json,math
from pathlib import Path
REQUIRED={'torso','head','arms','legs','hands','feet','wardrobe'}
AGES={'toddler','preschool','school_age','adolescent','young_adult','adult','older_adult'}
BUILDS={'slender','average','athletic','broad','fuller','stocky'}
# A family is an approved geometry contract, not just a string chosen by a recipe.
FAMILY_SPECS={'woodcutter_side_adult_average_v1':('adult','average')}
def positive(v):return isinstance(v,(float,int)) and not isinstance(v,bool) and math.isfinite(v) and v>0
def point(m,p):return (m[0]*p[0]+m[1]*p[1]+m[2],m[3]*p[0]+m[4]*p[1]+m[5])
def validate_profile(p):
 if p['age_family'] not in AGES or p['body_build'] not in BUILDS or not positive(p['height_m']):raise ValueError('Invalid age, build or height')
 family=p['asset_family']
 if FAMILY_SPECS.get(family)!=(p['age_family'],p['body_build']):raise ValueError('Age/build not calibrated for this family')
 if not isinstance(family,str) or not family or set(p['compatible_parts'])!=REQUIRED or any(v!=family for v in p['compatible_parts'].values()):raise ValueError('Incompatible part family; calibrated art required')
 f=p['fit']
 for k in ('torso_waist_px','shoulder_px','neck_px','sleeve_shoulder_px','torso_scale','hand_scale','panel_scale'):
  if len(f[k])!=2 or not all(positive(v) for v in f[k]):raise ValueError(k)
 for k in ('sleeve_width','forearm_width','thigh_width','shin_width'):
  if not positive(f[k]):raise ValueError(k)
 if f['shoulder_px'][1]<=f['neck_px'][1]:raise ValueError('Shoulder above neck socket')
 if not positive(p['wardrobe']['panel_reference_length_px']):raise ValueError('Invalid hem length')
 return p
def load_profile(path):return validate_profile(json.loads(Path(path).read_text()))
