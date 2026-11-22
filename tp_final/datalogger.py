import serial
import struct
import csv

PORT = "/dev/ttyACM0"
BAUD = 115200
PAYLOAD_FMT = "<I10f"  # uint32 timestamp_us + 10 floats (44 bytes)
PAYLOAD_SIZE = struct.calcsize(PAYLOAD_FMT)

ser = serial.Serial(PORT, BAUD, timeout=1)

with open("caminata_raw.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["timestamp_us", "ax", "ay", "az", "gx", "gy", "gz", "q0", "q1", "q2", "q3"])
    print("Grabando... Presiona Ctrl+C para detener.")

    try:
        while True:
            if ser.read(1) == b"\xaa" and ser.read(1) == b"\x55":
                payload = ser.read(PAYLOAD_SIZE)
                chk = ser.read(1)
                if len(payload) == PAYLOAD_SIZE and len(chk) == 1:
                    calc_chk = 0
                    for b in payload:
                        calc_chk ^= b
                    if calc_chk == chk[0]:
                        row = struct.unpack(PAYLOAD_FMT, payload)
                        writer.writerow(row)
    except KeyboardInterrupt:
        print("\nGrabación finalizada.")
    finally:
        ser.close()