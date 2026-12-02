#!/usr/bin/env python3
"""
Datalogger del MPU6050 (firmware Zephyr con STREAM = 1)

Trama: 0xAA 0x55 | payload (48 bytes) | checksum XOR del payload
Payload "<II10f": seq, timestamp_us, ax ay az (m/s^2), gx gy gz (rad/s), q0 q1 q2 q3

Notas sobre los datos:
  - gx gy gz llegan con el offset del giroscopio YA RESTADO por el micro
  - seq y timestamp_us cuentan desde que el firmware empezó a muestrear 
  - Por si quedaron datos viejos en las colas, se descartan los primeros

Uso:
    python datalogger.py                       # /dev/ttyACM0, archivo con fecha y hora
    python datalogger.py --port /dev/ttyACM1 --out prueba_01.csv
    python datalogger.py --skip 0              # no descartar nada al inicio
    python datalogger.py --no-dtr-rts          # si la placa se reinicia al abrir el puerto
    python datalogger.py --out prueba_01.csv   # Nombre de archivo especifico
Ctrl+C para detener.
"""
import argparse
import csv
import math
import os
import struct
import sys
import time
from datetime import datetime

import serial

HEADER = b"\xaa\x55"
PAYLOAD_FMT = "<II10f"
PAYLOAD_SIZE = struct.calcsize(PAYLOAD_FMT)      # 48
FRAME_SIZE = len(HEADER) + PAYLOAD_SIZE + 1      # 51
COLUMNS = ["seq", "timestamp_us", "ax", "ay", "az", "gx", "gy", "gz", "q0", "q1", "q2", "q3"]

# Límites para validar una trama
MAX_ACCEL = 170.0        # m/s^2 por eje (rango +-16 g = 157 m/s^2, más un margen)
MAX_GYRO = 40.0          # rad/s por eje (rango +-2000 °/s = 34.9 rad/s, más un margen)
QUAT_NORM_TOL = 0.02     # el firmware normaliza el cuaternión: su norma debe ser ~1
SEQ_RESET_GAP = 100000   # un salto de seq mayor que esto se interpreta como reinicio de la placa
TIME_GAP_FACTOR = 1.75   # dt mayor a 1.75 períodos con seq contiguo = interrupción perdida
NO_DATA_WARN_S = 3.0     # avisar si pasan estos segundos sin ninguna trama válida


def xor_checksum(data: bytes) -> int:
    c = 0
    for b in data:
        c ^= b
    return c


def frame_is_plausible(row) -> bool:
    """True si los valores de la trama son finitos y están dentro de rangos físicos razonables."""
    # Se usa "not (x <= limite)" para que NaN también cuente como inválido
    for v in row[2:5]:
        if not abs(v) <= MAX_ACCEL:
            return False
    for v in row[5:8]:
        if not abs(v) <= MAX_GYRO:
            return False
    norm = math.sqrt(sum(v * v for v in row[8:12]))
    return abs(norm - 1.0) <= QUAT_NORM_TOL


def open_port(args) -> serial.Serial:
    """Abre el puerto y descarta lo que haya quedado en el buffer del sistema operativo."""
    ser = serial.Serial()
    ser.port = args.port
    ser.baudrate = args.baud        
    ser.timeout = 0.1
    if args.no_dtr_rts:
        ser.dtr = False   
        ser.rts = False
    ser.open()
    ser.reset_input_buffer()
    return ser


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/ttyACM0")
    ap.add_argument("--baud", type=int, default=460800)
    ap.add_argument("--out", default=None)
    ap.add_argument("--fs", type=float, default=500.0, help="frecuencia de muestreo esperada [Hz]")
    ap.add_argument("--skip", type=float, default=0.5, help="segundos iniciales a descartar")
    ap.add_argument("--no-dtr-rts", action="store_true", help="no activar DTR/RTS al abrir el puerto")
    args = ap.parse_args()

    out = args.out or datetime.now().strftime("caminata_%Y%m%d_%H%M%S.csv")
    nominal_period_us = 1e6 / args.fs

    try:
        ser = open_port(args)
    except (serial.SerialException, OSError) as e:
        print(f"No se pudo abrir {args.port}: {e}")
        return 1

    buf = bytearray()
    n_ok = n_written = n_skipped = 0      # tramas válidas / escritas al CSV / descartadas al inicio
    n_bad = n_invalid = 0                 # checksum incorrecto / valores fuera de rango
    n_lost = n_tgaps = n_resets = 0       # tramas perdidas (seq) / interrupciones perdidas (tiempo) / reinicios
    n_bytes = 0
    last_seq = last_ts = None
    first_frame_time = rec_start = None
    warned_no_data = False
    t_start = last_status = last_flush = time.monotonic()

    with open(out, "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(COLUMNS)
        print(f"Grabando en {out} ... Ctrl+C para detener.")

        try:
            while True:
                data = ser.read(max(1, ser.in_waiting))
                n_bytes += len(data)
                buf += data

                while True:
                    i = buf.find(HEADER)
                    if i < 0:
                        del buf[:-1]          # conservar el último byte por si es 0xAA
                        break
                    if i > 0:
                        del buf[:i]           # descarta texto/basura previa al header
                    if len(buf) < FRAME_SIZE:
                        break                 # frame incompleto: esperar más bytes

                    payload = bytes(buf[2:2 + PAYLOAD_SIZE])
                    if xor_checksum(payload) != buf[2 + PAYLOAD_SIZE]:
                        n_bad += 1
                        del buf[:1]           # falso header: avanzar 1 byte y volver a buscar
                        continue

                    row = struct.unpack(PAYLOAD_FMT, payload)
                    if not frame_is_plausible(row):
                        n_invalid += 1        # checksum OK pero valores imposibles: se trata como falso header
                        del buf[:1]
                        continue

                    del buf[:FRAME_SIZE]
                    n_ok += 1
                    now = time.monotonic()
                    seq, ts = row[0], row[1]

                    # Primera trama válida: informar desde cuándo muestrea el firmware
                    if first_frame_time is None:
                        first_frame_time = now
                        secs = ts * 1e-6
                        print(f"Primera trama: seq={seq}, el firmware lleva ~{secs:.1f} s muestreando.")
                        if secs < 5.0:
                            print("  -> La placa recién se (re)inició: mantené el sensor QUIETO unos segundos.")

                    # Descartar los primeros segundos (pueden venir tramas viejas con saltos de seq/tiempo)
                    if now - first_frame_time < args.skip:
                        n_skipped += 1
                        last_seq, last_ts = seq, ts
                        continue

                    # Control de continuidad
                    if last_seq is not None:
                        gap = (seq - last_seq - 1) & 0xFFFFFFFF
                        if gap < SEQ_RESET_GAP:
                            n_lost += gap
                            dt_us = (ts - last_ts) & 0xFFFFFFFF
                            if gap == 0 and dt_us > TIME_GAP_FACTOR * nominal_period_us:
                                n_tgaps += 1  # seq contiguo pero pasó más tiempo: se perdió una interrupción
                        else:
                            n_resets += 1
                            print("\nseq reiniciado (¿se reseteó la placa?)")
                    last_seq, last_ts = seq, ts

                    if rec_start is None:
                        rec_start = now

                    # float32 necesita 9 cifras significativas para ser exacto
                    writer.writerow([seq, ts] + [f"{x:.9g}" for x in row[2:]])
                    n_written += 1

                now = time.monotonic()
                if now - last_flush >= 1.0:
                    f.flush()
                    os.fsync(f.fileno())      # fuerza la escritura a disco
                    last_flush = now
                if n_ok == 0 and not warned_no_data and now - t_start >= NO_DATA_WARN_S:
                    warned_no_data = True
                    print(f"\nPasaron {NO_DATA_WARN_S:.0f} s sin tramas válidas (bytes recibidos: {n_bytes}). "
                          "¿Puerto correcto? ¿Firmware con STREAM = 1?")
                if now - last_status >= 1.0:
                    if rec_start is None:
                        print(f"\r esperando datos...  bytes={n_bytes}", end="", flush=True)
                    else:
                        t = max(now - rec_start, 1e-9)
                        print(f"\r t={t:6.1f}s  guardadas={n_written}  ~{n_written / t:5.1f} Hz  "
                              f"perdidas(seq)={n_lost}  huecos(tiempo)={n_tgaps}  "
                              f"checksum_mal={n_bad}  invalidas={n_invalid}", end="", flush=True)
                    last_status = now

        except KeyboardInterrupt:
            print("\nGrabación finalizada.")
        except (serial.SerialException, OSError) as e:
            print(f"\nSe perdió la conexión con el puerto: {e}")
        finally:
            f.flush()
            os.fsync(f.fileno())
            try:
                ser.close()
            except Exception:
                pass

    print(f"Total: {n_written} muestras guardadas en {out} "
          f"(descartadas al inicio: {n_skipped})")
    print(f"  perdidas por seq: {n_lost} | interrupciones perdidas (tiempo): {n_tgaps} | "
          f"reinicios de placa: {n_resets}")
    print(f"  checksum incorrecto: {n_bad} | tramas con valores inválidos: {n_invalid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
