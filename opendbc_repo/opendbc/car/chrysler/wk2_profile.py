"""Compatibility shim — prefer opendbc.car.chrysler.wk2."""

from opendbc.car.chrysler.wk2 import *  # noqa: F401,F403
from opendbc.car.chrysler.wk2 import (  # noqa: F401
  FINGERPRINTS, PROFILE_BY_FP, applies, long_limits_for, profile_for,
)
from opendbc.car.chrysler.wk2.eu_crd_overland_air import CURB_KG as EU_CRD_OVERLAND_AIR_CURB_KG
from opendbc.car.chrysler.wk2.eu_crd_overland_air import TORQUE_MAX as EU_CRD_TORQUE_MAX
from opendbc.car.chrysler.wk2.us_36_gas import CURB_KG as GASOLINE_CURB_KG
from opendbc.car.chrysler.wk2.us_36_gas import TORQUE_MAX as GASOLINE_TORQUE_MAX
