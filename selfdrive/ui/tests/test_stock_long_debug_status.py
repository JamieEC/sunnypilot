"""Test stock-longitudinal debug stages. Version 1.1.0: cover controller waits and stale messages."""

import unittest

from selfdrive.car.hyundai.stock_long_debug import StockLongStage, decode_stock_long_debug, stock_long_stage


class TestStockLongStage(unittest.TestCase):
  def test_mode_and_cruise_gates(self):
    self.assertEqual(stock_long_stage(False, False, False, False, False, False, False, False), StockLongStage.OFF)
    self.assertEqual(stock_long_stage(True, False, False, False, False, False, False, False), StockLongStage.CRUISE_OFF)
    self.assertEqual(stock_long_stage(True, True, True, False, False, False, False, False), StockLongStage.CANCEL_RESUME)

  def test_button_and_transmission_waits(self):
    self.assertEqual(stock_long_stage(True, True, False, True, True, False, False, False), StockLongStage.BUTTON_HELD)
    self.assertEqual(stock_long_stage(True, True, False, False, True, False, False, False), StockLongStage.BUTTON_COOLDOWN)
    self.assertEqual(stock_long_stage(True, True, False, False, False, True, False, False), StockLongStage.BUTTON_PAUSE)
    self.assertEqual(stock_long_stage(True, True, False, False, False, False, True, False), StockLongStage.TX_TIMER)
    self.assertEqual(stock_long_stage(True, True, False, False, False, False, True, True), StockLongStage.TX_QUEUED)
    self.assertEqual(stock_long_stage(True, True, False, False, False, False, False, False), StockLongStage.EVALUATING)

  def test_request_clears_and_stale_messages_do_not_reappear(self):
    self.assertEqual(decode_stock_long_debug(bytes((StockLongStage.TX_TIMER, 1)), 0.0), ("WAIT TX TIMER", 1))
    self.assertEqual(decode_stock_long_debug(bytes((StockLongStage.BUTTON_COOLDOWN, 0)), 0.0), ("WAIT BUTTON COOLDOWN", 0))
    self.assertEqual(decode_stock_long_debug(bytes((StockLongStage.TX_TIMER, 1)), 0.51), ("WAIT CONTROLLER", 0))
    self.assertEqual(decode_stock_long_debug(b"", None), ("WAIT CONTROLLER", 0))
    self.assertEqual(decode_stock_long_debug(b"\xff\x01", 0.0), ("DEBUG INVALID", 0))


if __name__ == "__main__":
  unittest.main()
