"""Hyundai stock-cruise diagnostic stages.

Version 1.0.0: report controller gates.
customReservedRawData0 carries two bytes: stage and current requested button.
"""

from enum import IntEnum


class StockLongStage(IntEnum):
  OFF = 0
  CRUISE_OFF = 1
  CANCEL_RESUME = 2
  BUTTON_HELD = 3
  BUTTON_COOLDOWN = 4
  BUTTON_PAUSE = 5
  TX_TIMER = 6
  TX_QUEUED = 7
  EVALUATING = 8


STAGE_LABELS = {
  StockLongStage.OFF: "STOCK CTRL OFF",
  StockLongStage.CRUISE_OFF: "WAIT CRUISE",
  StockLongStage.CANCEL_RESUME: "CANCEL / RESUME",
  StockLongStage.BUTTON_HELD: "WAIT BUTTON RELEASE",
  StockLongStage.BUTTON_COOLDOWN: "WAIT BUTTON COOLDOWN",
  StockLongStage.BUTTON_PAUSE: "WAIT BUTTON PAUSE",
  StockLongStage.TX_TIMER: "WAIT TX TIMER",
  StockLongStage.TX_QUEUED: "TX PREPARED",
  StockLongStage.EVALUATING: "EVALUATING",
}


def stock_long_stage(stock_enabled, cruise_enabled, cancel_resume, button_held, cooldown, pause, requested, queued):
  if not stock_enabled:
    return StockLongStage.OFF
  if cancel_resume:
    return StockLongStage.CANCEL_RESUME
  if not cruise_enabled:
    return StockLongStage.CRUISE_OFF
  if button_held:
    return StockLongStage.BUTTON_HELD
  if cooldown:
    return StockLongStage.BUTTON_COOLDOWN
  if requested:
    return StockLongStage.TX_QUEUED if queued else StockLongStage.TX_TIMER
  if pause:
    return StockLongStage.BUTTON_PAUSE
  return StockLongStage.EVALUATING


def decode_stock_long_debug(data, age):
  if age is None or age > 0.5:
    return "WAIT CONTROLLER", 0
  if len(data) != 2 or data[0] not in STAGE_LABELS:
    return "DEBUG INVALID", 0
  return STAGE_LABELS[data[0]], data[1]
