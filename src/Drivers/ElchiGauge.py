import struct
import threading
from typing import Literal

import minimalmodbus

import src.Drivers.AbstractBaseClasses as base

# Input registers (read-only, FC4): live measurement data
REG_VERSION = 0
REG_PRESSURE_BASE = 1   # 2 registers per channel, float, high word first
REG_RAW_BASE = 9        # 2 registers per channel, signed 32-bit int, high word first
REG_VOLT_BASE = 17      # 2 registers per channel, float, high word first
REG_FAULT_BASE = 25     # 1 register per channel

# Holding registers (read/write, FC3/FC6/FC16): settings persisted in EEPROM.
# Must match HOLDING_REGISTER_BASE in the firmware.
HOLDING_REGISTER_BASE = 100
FULLRANGE_CHANNELS = 3  # The firmware only provides REG_FULLRANGE_1..3

Coefficient = Literal['a', 'b', 'c']
CAL_COEFFICIENTS: tuple[Coefficient, ...] = ('a', 'b', 'c')


class ElchiGauge(base.AbstractPressureSensor):
    """
    Driver class for the ElchiGauge 4-channel pressure gauge (Modbus RTU).

    Calibration per channel: V = a + b*code + c*code^2
    """
    INPUT_FC: int = 4
    HOLDING_FC: int = 3

    def __init__(self, port: str, slave_address: int = 1, baudrate: int = 9600, timeout: float = 0.5,
                 holding_register_base: int = HOLDING_REGISTER_BASE) -> None:
        self.instrument: minimalmodbus.Instrument = minimalmodbus.Instrument(port, slave_address)
        self.instrument.serial.baudrate = baudrate
        self.instrument.serial.timeout = timeout
        self.instrument.clear_buffers_before_each_transaction = True
        self.holding_register_base: int = holding_register_base
        self.com_lock: threading.Lock = threading.Lock()

    @property
    def channels(self) -> int:
        return 4

    def close(self) -> None:
        self.instrument.serial.close()

    def _check_channel(self, channel: int, max_channel: int | None = None) -> None:
        max_channel = self.channels if max_channel is None else max_channel
        assert 1 <= channel <= max_channel, f'Invalid channel {channel}'

    # ---------- input registers ----------

    def _read_input_float(self, address: int) -> float:
        with self.com_lock:
            return self.instrument.read_float(address, functioncode=self.INPUT_FC, number_of_registers=2,
                                              byteorder=minimalmodbus.BYTEORDER_BIG)

    def read_version(self) -> int:
        """Read firmware version"""
        with self.com_lock:
            return self.instrument.read_register(REG_VERSION, functioncode=self.INPUT_FC)

    def read_pressure(self, channel: int) -> float:
        """Read pressure of a channel"""
        self._check_channel(channel)
        return self._read_input_float(REG_PRESSURE_BASE + 2 * (channel - 1))

    def read_raw(self, channel: int) -> int:
        """Read raw ADC code of a channel"""
        self._check_channel(channel)
        with self.com_lock:
            return self.instrument.read_long(REG_RAW_BASE + 2 * (channel - 1), functioncode=self.INPUT_FC,
                                             signed=True, byteorder=minimalmodbus.BYTEORDER_BIG)

    def read_voltage(self, channel: int) -> float:
        """Read sensor voltage of a channel"""
        self._check_channel(channel)
        return self._read_input_float(REG_VOLT_BASE + 2 * (channel - 1))

    def read_fault(self, channel: int) -> int:
        """Read fault register of a channel"""
        self._check_channel(channel)
        with self.com_lock:
            return self.instrument.read_register(REG_FAULT_BASE + channel - 1, functioncode=self.INPUT_FC)

    def read_all_pressures(self) -> list[float]:
        """Read the pressures of all channels in a single transaction"""
        with self.com_lock:
            regs = self.instrument.read_registers(REG_PRESSURE_BASE, 2 * self.channels, functioncode=self.INPUT_FC)
        return list(struct.unpack(f'>{self.channels}f', struct.pack(f'>{2 * self.channels}H', *regs)))

    # ---------- holding registers ----------

    def _fullrange_address(self, channel: int) -> int:
        self._check_channel(channel, FULLRANGE_CHANNELS)
        return self.holding_register_base + channel - 1

    def _cal_address(self, channel: int, coefficient: Coefficient) -> int:
        self._check_channel(channel)
        assert coefficient in CAL_COEFFICIENTS, f'Invalid coefficient {coefficient}'
        return (self.holding_register_base + FULLRANGE_CHANNELS
                + 6 * (channel - 1) + 2 * CAL_COEFFICIENTS.index(coefficient))

    def read_fullrange(self, channel: int) -> int:
        """Read full range setting of a channel (channels 1-3)"""
        with self.com_lock:
            return self.instrument.read_register(self._fullrange_address(channel), functioncode=self.HOLDING_FC)

    def write_fullrange(self, channel: int, value: int) -> None:
        """Write full range setting of a channel (channels 1-3), FC6"""
        with self.com_lock:
            self.instrument.write_register(self._fullrange_address(channel), int(value), functioncode=6)

    def read_calibration_coefficient(self, channel: int, coefficient: Coefficient) -> float:
        """Read a single calibration coefficient ('a', 'b' or 'c') of a channel"""
        address = self._cal_address(channel, coefficient)
        with self.com_lock:
            return self.instrument.read_float(address, functioncode=self.HOLDING_FC, number_of_registers=2,
                                              byteorder=minimalmodbus.BYTEORDER_BIG)

    def write_calibration_coefficient(self, channel: int, coefficient: Coefficient, value: float) -> None:
        """Write a single calibration coefficient ('a', 'b' or 'c') of a channel, FC16 (both words at once)"""
        address = self._cal_address(channel, coefficient)
        with self.com_lock:
            self.instrument.write_float(address, float(value), number_of_registers=2,
                                        byteorder=minimalmodbus.BYTEORDER_BIG)

    def read_calibration(self, channel: int) -> dict[Coefficient, float]:
        """Read calibration of a channel as dict {'a': ..., 'b': ..., 'c': ...}"""
        return {c: self.read_calibration_coefficient(channel, c) for c in CAL_COEFFICIENTS}

    def write_calibration(self, channel: int, a: float, b: float, c: float) -> None:
        """Write all calibration coefficients of a channel"""
        for name, value in zip(CAL_COEFFICIENTS, (a, b, c)):
            self.write_calibration_coefficient(channel, name, value)
