#!/usr/bin/env python3
import unittest
from unittest.mock import MagicMock, patch

from panda import Panda


class FakeClock:
  def __init__(self):
    self.t = 0.

  def monotonic(self):
    return self.t

  def sleep(self, seconds):
    self.t += seconds
    if self.t > 10 * Panda.RECONNECT_TIMEOUT:
      raise TimeoutError("still waiting for the panda")


class TestReconnect(unittest.TestCase):
  def setUp(self):
    self.clock = FakeClock()
    self.answers_at = 0.
    handle = MagicMock()
    handle.controlRead.side_effect = lambda _type, _req, _value, _index, length: bytes(length)

    def spi_connect(serial):
      self.clock.sleep(0.1)  # a silent panda takes this long
      if self.clock.t < self.answers_at:
        return None, None, None, False
      return None, handle, "serial", True

    for p in (patch("panda.python.time", self.clock),
              patch.object(Panda, "usb_connect", return_value=(None, None, None, False)),
              patch.object(Panda, "spi_connect", side_effect=spi_connect)):
      self.enterContext(p)

    self.panda = Panda("serial")

  def test_silent_panda(self):
    self.answers_at = float("inf")
    for name, reconnect in (("reconnect", self.panda.reconnect), ("connect", lambda: self.panda.connect(True, True))):
      with self.subTest(name):
        self.clock.t = 0.
        with self.assertRaises(Exception):
          reconnect()
        self.assertFalse(self.panda.connected)
        self.assertAlmostEqual(self.clock.t, Panda.RECONNECT_TIMEOUT, delta=0.5)

  def test_slow_panda(self):
    self.answers_at = Panda.RECONNECT_TIMEOUT - 1
    self.panda.reconnect()
    self.assertTrue(self.panda.connected)

  def test_no_wait(self):
    self.answers_at = 1.
    with self.assertRaises(Exception):
      self.panda.connect()
    self.assertLess(self.clock.t, 0.5)


if __name__ == "__main__":
  unittest.main()
