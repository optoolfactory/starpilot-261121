"""Jeep WK2 2019 alpha long: creep toward a stopped object the camera has not picked up yet.

The factory radar reports stopped cars well before the model treats them as a
lead (2026-11-28 logs: a stopped queue at 45-59 m while the model still followed
a departing lead). A persistent stationary radar track inside the model's
predicted path limits positive acceleration to a creep profile that can still
stop comfortably at the stop distance.

Far away, the cap only softens acceleration. Once a confirmed stopped track is
inside the distance needed to finish at the stop gap, the cap may brake at the
comfort rate. A single noisy point never qualifies: the track has to stay in
the predicted path for PERSIST_FRAMES. Stock FCW/AEB still owns a hard stop.
"""
import math

import numpy as np
from opendbc.car.chrysler.values import WK2_2019

SOURCES = ('carState', 'radarTracks', 'modelV2', 'carControl', 'selfdriveState')
MAX_AGE_NS = 250_000_000
RADAR_TO_CAMERA = 1.52

MAX_EGO_SPEED = 60. / 3.6       # urban approach aid only
MAX_OBJECT_SPEED = 2.           # m/s over ground; stopped or barely rolling
MIN_DISTANCE = 2.               # bumper noise stays out; the stop gap itself is still enforced
MAX_DISTANCE = 60.
LATERAL_GATE = 1.2              # m from the predicted path at the object range
LATERAL_GATE_PER_M = 0.01       # bearing uncertainty grows with range
PERSIST_FRAMES = 10             # 0.5 s of consecutive qualifying observations

COMFORT_DECEL = 0.6             # m/s^2 available to stop from the capped speed
CAP_GAIN = 0.5                  # 1/s, speed error -> acceleration
CREEP_ACCEL_BP = [10., 50.]
CREEP_ACCEL_V = [0.3, 0.8]


def owner_for(cp, stop_distance):
  try:
    if (cp.brand == 'chrysler' and cp.carFingerprint in WK2_2019 and
        cp.openpilotLongitudinalControl and not cp.radarUnavailable):
      return StationaryObjectCap(stop_distance)
  except (AttributeError, TypeError, ValueError):
    pass
  return None


class Obstacle:
  __slots__ = ('track_id', 'd_rel', 'y_rel', 'v_rel')

  def __init__(self, track_id, d_rel, y_rel, v_rel):
    self.track_id, self.d_rel, self.y_rel, self.v_rel = int(track_id), float(d_rel), float(y_rel), float(v_rel)


def path_lateral(path_x, path_y, distance):
  """Left-positive lateral offset of the model path at a radar range, or None past the path end."""
  x = distance + RADAR_TO_CAMERA
  if len(path_x) < 2 or len(path_x) != len(path_y) or x > path_x[-1]:
    return None
  return -float(np.interp(x, path_x, path_y))


def creep_cap(distance, v_ego, stop_distance):
  v_allow = math.sqrt(2. * COMFORT_DECEL * max(distance - stop_distance, 0.))
  raw = CAP_GAIN * (v_allow - v_ego)
  if raw >= 0.:
    return float(min(raw, np.interp(distance, CREEP_ACCEL_BP, CREEP_ACCEL_V)))
  return float(max(raw, -COMFORT_DECEL))


class StationaryObjectCap:
  def __init__(self, stop_distance):
    self.stop_distance = stop_distance
    self.reset()

  def reset(self):
    self.drive_id = 0
    self.in_path_frames: dict[int, int] = {}
    self.last_track_id = -1
    self.last_distance = 0.

  def update(self, obstacles, path_x, path_y, v_ego, active):
    """Return an acceleration cap, or None when nothing qualifies. Negative means brake."""
    if not active or not math.isfinite(v_ego) or v_ego > MAX_EGO_SPEED:
      self.in_path_frames.clear()
      return None

    seen = {}
    for ob in obstacles:
      if not all(math.isfinite(v) for v in (ob.d_rel, ob.y_rel, ob.v_rel)):
        continue
      if not MIN_DISTANCE <= ob.d_rel <= MAX_DISTANCE or abs(ob.v_rel + v_ego) > MAX_OBJECT_SPEED:
        continue
      path_y_left = path_lateral(path_x, path_y, ob.d_rel)
      if path_y_left is not None and abs(ob.y_rel - path_y_left) <= LATERAL_GATE + LATERAL_GATE_PER_M * ob.d_rel:
        seen[ob.track_id] = (self.in_path_frames.get(ob.track_id, 0) + 1, ob)
    self.in_path_frames = {tid: n for tid, (n, _) in seen.items()}

    qualified = [ob for n, ob in seen.values() if n >= PERSIST_FRAMES]
    if not qualified:
      return None
    nearest = min(qualified, key=lambda ob: ob.d_rel)
    self.last_track_id, self.last_distance = nearest.track_id, nearest.d_rel
    return creep_cap(nearest.d_rel, v_ego, self.stop_distance)

  def sample(self, sm, *, now_ns, drive_id, active):
    try:
      car = sm['carState']
      fresh = (type(now_ns) is int and active and
               all(sm.valid[name] and sm.alive[name] and sm.logMonoTime[name] <= now_ns and
                   now_ns - sm.logMonoTime[name] <= MAX_AGE_NS for name in SOURCES))
      if (not fresh or not car.canValid or car.canTimeout or car.gasPressed or car.brakePressed or
          not sm['carControl'].longActive or not sm['selfdriveState'].enabled):
        self.reset()
        return None
      if self.drive_id != drive_id:
        self.reset()
        self.drive_id = drive_id
      model = sm['modelV2']
      obstacles = [Obstacle(pt.trackId, pt.dRel, pt.yRel, pt.vRel) for pt in sm['radarTracks'].points]
      return self.update(obstacles, list(model.position.x), list(model.position.y), float(car.vEgo), True)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
      self.reset()
      return None
