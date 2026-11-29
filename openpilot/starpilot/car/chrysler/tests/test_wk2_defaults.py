"""Galaxy defaults are written once for this Jeep and then left to the user."""
import json
import os
import tempfile
import unittest
from types import SimpleNamespace

from opendbc.car.chrysler.values import CAR
from opendbc.car.chrysler.wk2 import LANE_CENTERING_STRENGTH, LANE_CHANGE_DELAY_S
from openpilot.starpilot.car.chrysler.wk2_defaults import apply_saved_defaults
from openpilot.starpilot.lateral.lane_change_preferences import decode


class Files:
  def __init__(self, root):
    self.root = root
    self.bools = {}

  def get_param_path(self, key):
    return os.path.join(self.root, key)

  def get(self, key):
    path = self.get_param_path(key)
    if not os.path.exists(path):
      return None
    with open(path, 'rb') as handle:
      return handle.read()

  def put(self, key, value):
    os.makedirs(self.root, exist_ok=True)
    data = value if isinstance(value, bytes) else str(value).encode()
    with open(self.get_param_path(key), 'wb') as handle:
      handle.write(data)

  def put_bool(self, key, value):
    self.bools[key] = value


class TestWk2Defaults(unittest.TestCase):
  def test_generic_defaults_migrate_once(self):
    root = tempfile.mkdtemp()
    try:
      params = Files(root)
      params.put('LaneCenteringStrength', b'1.5')
      params.put('LaneChangePreferences', json.dumps({
        'version': 7, 'enabled': True, 'minimumSpeedMps': 2.2352, 'onePerSignal': True,
        'autoLaneChange': True, 'autoDelayS': 1.0, 'minimumLaneWidthM': 2.7432,
        'closeGap': True, 'closeGapSeconds': 0.75, 'durationS': 5.777777777777778,
        'turnSignalGuidance': True, 'autoRequiresCruise': True,
      }).encode())
      from opendbc.car.chrysler.values import WK2_2019
      for fp in WK2_2019:
        params.put('LaneCenteringStrength', b'1.5')
        params.put('LaneChangePreferences', json.dumps({
          'version': 7, 'enabled': True, 'minimumSpeedMps': 2.2352, 'onePerSignal': True,
          'autoLaneChange': True, 'autoDelayS': 1.0, 'minimumLaneWidthM': 2.7432,
          'closeGap': True, 'closeGapSeconds': 0.75, 'durationS': 5.777777777777778,
          'turnSignalGuidance': True, 'autoRequiresCruise': True,
        }).encode())
        params.bools.clear()
        cp = SimpleNamespace(carFingerprint=fp)
        apply_saved_defaults(params, cp)
        self.assertEqual(params.get('LaneCenteringStrength'), str(LANE_CENTERING_STRENGTH).encode())
        policy = decode(params.get('LaneChangePreferences'))
        self.assertEqual(policy.auto_delay_s, LANE_CHANGE_DELAY_S)
        self.assertTrue(policy.auto_lane_change)
        self.assertTrue(policy.auto_requires_cruise)
        self.assertIs(params.bools['ExperimentalMode'], False)
        params.bools.clear()
        params.put('LaneCenteringStrength', b'1.2')
        apply_saved_defaults(params, cp)
        self.assertEqual(params.get('LaneCenteringStrength'), b'1.2')
        self.assertNotIn('ExperimentalMode', params.bools)
    finally:
      for name in os.listdir(root):
        os.remove(os.path.join(root, name))
      os.rmdir(root)

  def test_other_cars_are_left_alone(self):
    params = Files(tempfile.mkdtemp())
    apply_saved_defaults(params, SimpleNamespace(carFingerprint=CAR.JEEP_GRAND_CHEROKEE))
    self.assertEqual(params.bools, {})

  def test_weak_line_does_not_move_the_anchored_center(self):
    from openpilot.starpilot.lateral.lane_tracking import SingleLineTracker
    x = [float(i) for i in range(0, 40, 2)]
    def line(y):
      return SimpleNamespace(x=x, y=[y] * len(x), yStd=[0.05] * len(x))
    source = SimpleNamespace(
      laneLines=[line(0.0), line(-1.25), line(1.82), line(0.0)],
      laneLineProbs=[0.0, 0.95, 0.25, 0.0],
      laneLineStds=[0.0, 0.05, 0.05, 0.0],
      position=line(0.0),
      roadEdges=[],
      roadEdgeStds=[],
    )
    tracker = SingleLineTracker(spacing=1.55, min_clearance=1.227)
    tracker.target(source, 1, 15.0, 0.01, 0.0)
    self.assertAlmostEqual(tracker.spacing, 1.55)
    self.assertIsNotNone(tracker.path)
    self.assertAlmostEqual(float(tracker.path[1][0]), 0.30, places=2)
