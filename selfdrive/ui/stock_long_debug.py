#!/usr/bin/env python3
import signal
import time

signal.signal(signal.SIGINT, signal.SIG_DFL)

import cereal.messaging as messaging
from openpilot.selfdrive.car.hyundai.stock_long_debug import decode_stock_long_debug

from PyQt5.QtCore import QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QPainter
from PyQt5.QtWidgets import QApplication, QWidget


CLU11_ADDRESS = 0x4F1
CLU11_BUS = 0
BUTTON_NAMES = {
  0: "NONE",
  1: "RES/ACCEL",
  2: "SET/DECEL",
  3: "GAP",
  4: "CANCEL",
}


def button_name(button):
  return BUTTON_NAMES.get(int(button), f"UNKNOWN ({button})")


class RotatedDebugWindow(QWidget):
  def __init__(self, screen):
    super().__init__()
    self.lines = []
    self.font = QFont("monospace")
    panel_width = int(screen.width() * 0.36)
    font_size = min(screen.width() // 40, int(panel_width / 7 * 0.7), 48)
    self.font.setPixelSize(max(20, font_size))
    self.font.setBold(True)
    self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
    self.setAttribute(Qt.WA_TranslucentBackground)
    self.setAttribute(Qt.WA_TransparentForMouseEvents)

    width = panel_width
    height = int(screen.height() * 0.82)
    self.setGeometry(screen.x() + 24, screen.y() + 80, width, height)

  def setLines(self, lines):
    self.lines = lines
    self.update()

  def paintEvent(self, _event):
    painter = QPainter(self)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.translate(self.width(), 0)
    painter.rotate(90)

    content_rect = QRectF(0, 0, self.height(), self.width())
    painter.fillRect(content_rect, QColor(0, 0, 0, 205))
    painter.setPen(QColor("#5ee7ff"))
    painter.drawRect(content_rect.adjusted(1, 1, -1, -1))
    painter.setFont(self.font)
    metrics = painter.fontMetrics()
    line_height = metrics.lineSpacing() + 3
    available_width = int(content_rect.width()) - 32
    y = 16 + metrics.ascent()
    for text, color in self.lines:
      if y + metrics.descent() > content_rect.height() - 12:
        break
      painter.setPen(QColor(color))
      painter.drawText(16, y, metrics.elidedText(text, Qt.ElideRight, available_width))
      y += line_height
    painter.end()


def main():
  app = QApplication([])
  screen = app.primaryScreen().geometry()

  window = RotatedDebugWindow(screen)

  sm = messaging.SubMaster(["carParams", "carState"])
  tx_sock = messaging.sub_sock("sendcan")
  rx_sock = messaging.sub_sock("can")
  debug_sock = messaging.sub_sock("customReservedRawData0")
  last_tx_time = None
  last_tx_button = 0
  last_tx_valid = False
  last_rx_time = None
  last_rx_button = 0
  last_debug_time = None
  last_debug_data = b""

  def update():
    nonlocal last_tx_time, last_tx_button, last_tx_valid, last_rx_time, last_rx_button, last_debug_time, last_debug_data
    sm.update(0)
    now = time.monotonic()

    for msg in messaging.drain_sock(tx_sock):
      for frame in msg.sendcan:
        if frame.address == CLU11_ADDRESS and frame.src == CLU11_BUS and len(frame.dat):
          last_tx_button = frame.dat[0] & 0x7
          last_tx_time = msg.logMonoTime * 1e-9
          last_tx_valid = msg.valid

    for msg in messaging.drain_sock(rx_sock):
      for frame in msg.can:
        if frame.address == CLU11_ADDRESS and frame.src == CLU11_BUS and len(frame.dat):
          button = frame.dat[0] & 0x7
          if button:
            last_rx_button = button
            last_rx_time = msg.logMonoTime * 1e-9

    for msg in messaging.drain_sock(debug_sock):
      if msg.valid:
        last_debug_data = bytes(msg.customReservedRawData0)
        last_debug_time = msg.logMonoTime * 1e-9

    if not sm.updated["carParams"] and not sm.alive["carParams"]:
      window.setLines([("WAIT: CAR PARAMS", "#ffcc66")])
      window.show()
      return

    cp = sm["carParams"]
    if not cp.customStockLongAvailable or cp.openpilotLongitudinalControl:
      window.hide()
      return
    if not sm.alive["carState"] or not sm.valid["carState"]:
      window.setLines([("WAIT: CAR DATA", "#ffcc66")])
      window.show()
      return

    cs = sm["carState"]
    debug = cs.customStockLong
    cruise_state = cs.cruiseState
    read_speed_kph = cruise_state.speed * 3.6
    tx_seconds = None if last_tx_time is None else max(0., now - last_tx_time)
    rx_seconds = None if last_rx_time is None else max(0., now - last_rx_time)
    debug_seconds = None if last_debug_time is None else max(0., now - last_debug_time)
    tx_age = "never" if tx_seconds is None else f"{tx_seconds:.1f}s"
    rx_age = "never" if rx_seconds is None else f"{rx_seconds:.1f}s"
    stage, requested_button = decode_stock_long_debug(last_debug_data, debug_seconds)

    window.setLines([
      (f"STAGE: {stage}", "#ffcc66"),
      (f"TARGET: {debug.finalSpeedKph:.1f} km/h", "#ffcc66"),
      (f"CAR SET: {read_speed_kph:.1f} km/h", "#62e890"),
      (f"CTRL: {debug.vSetDis:.0f} > {debug.targetSpeed:.0f}", "#d7dce2"),
      (f"REQ: {button_name(requested_button)}", "#62e890"),
      (f"TX{'!' if last_tx_time is not None and not last_tx_valid else ''}: {button_name(last_tx_button)} {tx_age}", "#ffc857"),
      (f"RX: {button_name(last_rx_button)} {rx_age}", "#5ee7ff"),
    ])
    window.show()

  timer = QTimer()
  timer.timeout.connect(update)
  timer.start(100)
  app.exec_()


if __name__ == "__main__":
  main()
