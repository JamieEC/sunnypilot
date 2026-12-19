"""Test the low-steering-speed alert with pytest. Version 1.0.0: check the steering threshold."""

from types import SimpleNamespace

import pytest

from cereal import car
from openpilot.selfdrive.controls.lib.events import below_steer_speed_alert
from openpilot.selfdrive.ui.soundd import Soundd, sound_list


@pytest.mark.parametrize(("speed", "expected"), [
  (15.0, car.CarControl.HUDControl.AudibleAlert.prompt),
  (14.0, car.CarControl.HUDControl.AudibleAlert.prompt),
  (13.99, car.CarControl.HUDControl.AudibleAlert.promptSingleHigh),
])
def test_below_steer_speed_sound(speed, expected):
  cp = SimpleNamespace(minSteerSpeed=14.0)
  cs = SimpleNamespace(vEgo=speed)

  assert below_steer_speed_alert(cp, cs, None, True, 0).audible_alert == expected


def test_no_minimum_steer_speed_keeps_existing_sound():
  cp = SimpleNamespace(minSteerSpeed=0.0)
  cs = SimpleNamespace(vEgo=-0.1)

  assert below_steer_speed_alert(cp, cs, None, True, 0).audible_alert == car.CarControl.HUDControl.AudibleAlert.prompt


@pytest.mark.parametrize("quiet_drive", [False, True])
def test_steering_speed_sound_plays_once_in_quiet_drive(quiet_drive):
  alert = car.CarControl.HUDControl.AudibleAlert.promptSingleHigh
  soundd = Soundd.__new__(Soundd)
  soundd.current_alert = alert
  soundd.quiet_drive = quiet_drive

  assert soundd.should_play_sound()
  assert sound_list[alert][1] == 1
