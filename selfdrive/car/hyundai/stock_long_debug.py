"""Hyundai stock-cruise diagnostic stages. Version 1.0.0: report controller gates."""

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
