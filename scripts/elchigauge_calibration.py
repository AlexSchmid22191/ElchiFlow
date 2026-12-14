import csv
import time
from datetime import datetime

import minimalmodbus

dev = minimalmodbus.Instrument('COM10', 1)
dev.serial.baudrate = 9600

time.sleep(4)

i = 1

filename = datetime.now().strftime("measurement_%Y%m%d_%H%M%S.csv")

with open(filename, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["timestamp", "pressure", "voltage", "raw_adc"])
    f.flush()

    print(f"Logging to {filename} - press Ctrl+C to stop")

    try:
        while True:
            try:
                pressure = dev.read_float(1+2*i, number_of_registers=2, byteorder=minimalmodbus.BYTEORDER_BIG)
                voltage = dev.read_float(17+2*i, number_of_registers=2, byteorder=minimalmodbus.BYTEORDER_BIG)
                raw_adc = dev.read_long(9+2*i, signed=True, byteorder=minimalmodbus.BYTEORDER_BIG)
            except (IOError, ValueError) as e:
                # A single failed read (timeout, bad CRC) shouldn't stop the logging
                print(f"Read error: {e}")
                time.sleep(2)
                continue

            timestamp = datetime.now().isoformat(timespec="milliseconds")
            writer.writerow([timestamp, pressure, voltage, raw_adc])
            f.flush()

            print(f"{timestamp}\t{pressure}\t{voltage}\t{raw_adc}")
            time.sleep(2)
    except KeyboardInterrupt:
        print(f"\nStopped. Data saved to {filename}")