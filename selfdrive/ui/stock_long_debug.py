#!/usr/bin/env python3
"""Stock cruise overlay. Run via the process manager. Version 1.2.0: CLU11 counter step direction."""

import signal
import time
from collections import deque

signal.signal(signal.SIGINT, signal.SIG_DFL)

import cereal.messaging as messaging

from PyQt5.QtCore import QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QPainter
from PyQt5.QtWidgets import QApplication, QWidget


CLU11_ADDRESS = 0x4F1
CLU11_BUS = 0
RECENT_WINDOW = 1.0
ECHO_SRC = 128  # Panda "returned" bus 0 frames (see panda/python/__init__.py unpack)
REJECT_SRC = 192  # Panda "rejected" bus 0 frames (see panda/python/__init__.py unpack)
COUNTER_STEPS = {0: "=", 1: "+1", 15: "-1"}  # alive counter change between consecutive CLU11 messages (mod 16)
BUTTON_NAMES = {
  0: "NONE",
  1: "RES/ACCEL",
  2: "SET/DECEL",
  3: "GAP",
  4: "CANCEL",
}
BUTTON_STATES = {
  0: "IDLE",
  1: "INCREASE",
  2: "DECREASE",
  3: "PAUSE",
}


def button_name(button):
  return BUTTON_NAMES.get(int(button), f"UNKNOWN ({button})")


class RotatedDebugWindow(QWidget):
  def __init__(self, screen):
    super().__init__()
    self.lines = []
    self.font = QFont("monospace")
    panel_width = int(screen.width() * 0.36)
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
    available_width = int(content_rect.width()) - 32
    available_height = int(content_rect.height()) - 28
    for font_size in range(52, 17, -1):
      self.font.setPixelSize(font_size)
      painter.setFont(self.font)
      metrics = painter.fontMetrics()
      line_height = metrics.lineSpacing() + 3
      if line_height * len(self.lines) <= available_height and all(
        metrics.horizontalAdvance(text) <= available_width for text, _ in self.lines
      ):
        break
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

  sm = messaging.SubMaster(["carParams", "carState", "carControl", "pandaStates"])
  sendcan_sock = messaging.sub_sock("sendcan")
  can_sock = messaging.sub_sock("can")
  sendcan_times = deque()
  tx_cycles = deque()
  echo_times = deque()
  reject_times = deque()
  last = {}
  panda_base = {}
  last_speed_change_time = None
  last_speed_change = None
  previous_reported_speed = None

  def update():
    nonlocal last_speed_change_time, last_speed_change, previous_reported_speed
    sm.update(0)
    now = time.monotonic()

    for msg in messaging.drain_sock(sendcan_sock):
      sendcan_times.append(now)
      msg_counter = None
      for frame in msg.sendcan:
        if frame.address == CLU11_ADDRESS and frame.src == CLU11_BUS and len(frame.dat) >= 4:
          msg_counter = frame.dat[3] >> 4
          last.update(tx_time=now, tx_button=frame.dat[0] & 0x7, tx_counter=msg_counter, tx_data=bytes(frame.dat).hex(" "))
      if msg_counter is not None:
        tx_cycles.append(now)
        if "msg_counter" in last:
          last["tx_step"] = COUNTER_STEPS.get((msg_counter - last["msg_counter"]) % 16, "??")
        last["msg_counter"] = msg_counter

    for msg in messaging.drain_sock(can_sock):
      for frame in msg.can:
        if frame.address == CLU11_ADDRESS and frame.src == ECHO_SRC:
          echo_times.append(now)
        elif frame.address == CLU11_ADDRESS and frame.src == REJECT_SRC:
          reject_times.append(now)

    for times in (sendcan_times, tx_cycles, echo_times, reject_times):
      while times and now - times[0] > RECENT_WINDOW:
        times.popleft()

    if not sm.updated["carParams"] and not sm.alive["carParams"]:
      window.hide()
      return

    cp = sm["carParams"]
    if not cp.customStockLongAvailable or cp.openpilotLongitudinalControl or not sm.alive["carState"]:
      window.hide()
      return

    cs = sm["carState"]
    debug = cs.customStockLong
    cruise_state = cs.cruiseState
    read_speed_kph = cruise_state.speed * 3.6

    if previous_reported_speed is not None and abs(cruise_state.speed - previous_reported_speed) > 0.01:
      last_speed_change_time = now
      last_speed_change = (previous_reported_speed * 3.6, read_speed_kph)
    previous_reported_speed = cruise_state.speed

    requested_button = int(debug.cruiseButton)
    tx_age = "never"
    if "tx_time" in last:
      tx_age = f"{(now - last['tx_time']) * 1000:.0f}ms"
    speed_change_age = "never"
    if last_speed_change_time is not None:
      speed_change_age = f"{now - last_speed_change_time:.1f}s"
    speed_change = "none"
    if last_speed_change is not None:
      speed_change = f"{last_speed_change[0]:.1f}>{last_speed_change[1]:.1f} {speed_change_age}"

    panda_text = "PANDA no data"
    panda_color = "#9aa0a6"
    if len(sm["pandaStates"]):
      ps = sm["pandaStates"][0]
      if not panda_base:
        panda_base["blocked"] = ps.safetyTxBlocked
      blocked = ps.safetyTxBlocked - panda_base["blocked"]
      panda_text = f"PANDA BLK+{blocked} TEC {ps.canState0.transmitErrorCnt}"
      panda_color = "#ff8c8c" if blocked else "#d7dce2"

    cc_alive = sm.alive["carControl"]
    request_color = "#62e890" if requested_button == 1 else "#ff875e" if requested_button == 2 else "#d7dce2"
    speed_color = "#62e890" if cruise_state.enabled else "#ffcc66"
    change_color = "#62e890" if last_speed_change is not None else "#d7dce2"
    tx_color = "#ffc857" if tx_cycles else "#9aa0a6"
    echo_color = "#5ee7ff" if echo_times else "#9aa0a6"
    window.setLines([
      (f"TGT {debug.finalSpeedKph:.1f} km/h", "#ffcc66"),
      (f"CAR {read_speed_kph:.1f} km/h {'ON' if cruise_state.enabled else 'OFF'}", speed_color),
      (f"READ {debug.vSetDis:.0f} TGT {debug.targetSpeed:.0f} D{debug.speedDiff:+.0f}", "#d7dce2"),
      (f"REQ {button_name(requested_button)} {BUTTON_STATES.get(int(debug.buttonType), str(debug.buttonType))}", request_color),
      (f"TX {len(tx_cycles)}/s CTR {last.get('tx_counter', '-')} {last.get('tx_step', '-')} {tx_age}", tx_color),
      (f"DATA {last.get('tx_data', '-')}", "#ffc857"),
      (f"ECHO {len(echo_times)}/s REJ {len(reject_times)}/s", echo_color),
      (f"SENDCAN {len(sendcan_times)}/s CC {'OK' if cc_alive else 'STALE'}", "#62e890" if cc_alive else "#ff8c8c"),
      (panda_text, panda_color),
      (f"CHANGE {speed_change}", change_color),
    ])
    window.show()

  timer = QTimer()
  timer.timeout.connect(update)
  timer.start(100)
  app.exec_()


if __name__ == "__main__":
  main()
