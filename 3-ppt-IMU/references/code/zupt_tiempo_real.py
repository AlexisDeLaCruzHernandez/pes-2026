#!/usr/bin/env python3
"""
Visualizador 3D en tiempo real de trayectoria peatonal ZUPT (VPython + Serial / CSV).
Requiere: pip install vpython pyserial numpy scipy
"""

import argparse
import queue
import threading
import time
import numpy as np
import serial
from vpython import arrow, canvas, color, curve, label, rate, sphere, vector

from verificar_zupt_causal import ProcesadorZUPTCausal


def parsear_linea_imu(linea: str):
    """Parsea una línea 'timestamp_us,ax,ay,az,gx,gy,gz,q0,q1,q2,q3' ignorando logs."""
    linea = linea.strip()
    if not linea or linea.startswith("#") or linea.startswith("***") or linea.startswith("["):
        return None
    partes = linea.split(",")
    if len(partes) < 11:
        return None
    try:
        vals = [float(p) for p in partes[:11]]
    except ValueError:
        return None

    t_us = vals[0]
    accel = np.array(vals[1:4], dtype=np.float64)
    gyro = np.array(vals[4:7], dtype=np.float64)
    q = np.array(vals[7:11], dtype=np.float64)
    return t_us, accel, gyro, q


def hilo_lector_serial(port: str, baud: int, proc: ProcesadorZUPTCausal, cola: queue.Queue, stop_ev: threading.Event):
    with serial.Serial(port, baudrate=baud, timeout=0.5) as ser:
        ser.reset_input_buffer()
        while not stop_ev.is_set():
            raw = ser.readline()
            if not raw:
                continue
            parsed = parsear_linea_imu(raw.decode("utf-8", errors="ignore"))
            if parsed is None:
                continue
            res = proc.procesar_muestra(*parsed)
            if proc.idx % 8 == 0 or res["evento_paso"] is not None:
                cola.put(res)


def hilo_lector_csv(csv_path: str, velocidad: float, proc: ProcesadorZUPTCausal, cola: queue.Queue, stop_ev: threading.Event):
    with open(csv_path, "r", encoding="utf-8") as f:
        t_us_prev = None
        for linea in f:
            if stop_ev.is_set():
                break
            parsed = parsear_linea_imu(linea)
            if parsed is None:
                continue
            t_us = parsed[0]
            if t_us_prev is not None and velocidad > 0:
                dt_s = max(0.0, (t_us - t_us_prev) * 1e-6) / velocidad
                if dt_s > 0:
                    time.sleep(min(dt_s, 0.05))
            t_us_prev = t_us

            res = proc.procesar_muestra(*parsed)
            if proc.idx % 8 == 0 or res["evento_paso"] is not None:
                cola.put(res)


def main():
    parser = argparse.ArgumentParser(description="Visualizador 3D ZUPT en tiempo real")
    parser.add_argument("--port", default="/dev/ttyACM0", help="Puerto serie Zephyr (ej. /dev/ttyACM0)")
    parser.add_argument("--baud", type=int, default=115200, help="Baudrate del puerto serie")
    parser.add_argument("--csv", default=None, help="Reproducir un CSV en tiempo real en lugar de abrir serie")
    parser.add_argument("--vel", type=float, default=1.0, help="Multiplicador de velocidad al reproducir CSV")
    parser.add_argument("--calib", default="zupt_calib.json", help="Archivo JSON de calibración")
    args = parser.parse_args()

    proc = ProcesadorZUPTCausal(calib_path=args.calib)
    cola = queue.Queue()
    stop_ev = threading.Event()

    # Escena VPython (mapeo: X_vp = X_mundo, Y_vp = Z_altura, Z_vp = -Y_mundo para vista natural)
    def a_vp(p: np.ndarray) -> vector:
        return vector(float(p[0]), float(p[2]), float(-p[1]))

    escena = canvas(
        title="<b>Trayectoria 3D ZUPT en Tiempo Real</b><br>",
        width=1280,
        height=760,
        background=color.gray(0.14),
        center=vector(0, 0.3, 0),
        forward=vector(-0.6, -0.45, -0.65),
        up=vector(0, 1, 0),
    )

    # Ejes de referencia en el origen (1 m)
    arrow(pos=vector(0, 0, 0), axis=vector(1.0, 0, 0), shaftwidth=0.025, color=color.red)
    arrow(pos=vector(0, 0, 0), axis=vector(0, 0, -1.0), shaftwidth=0.025, color=color.green)
    arrow(pos=vector(0, 0, 0), axis=vector(0, 1.0, 0), shaftwidth=0.025, color=color.blue)
    label(pos=vector(1.1, 0, 0), text="X [m]", box=False, opacity=0, color=color.red)
    label(pos=vector(0, 0, -1.1), text="Y [m]", box=False, opacity=0, color=color.green)
    label(pos=vector(0, 1.1, 0), text="Z [m]", box=False, opacity=0, color=color.blue)

    # Grilla de suelo (plano Z = 0)
    for g in range(-15, 16, 1):
        curve(pos=[vector(g, 0, -15), vector(g, 0, 15)], radius=0.004, color=color.gray(0.28))
        curve(pos=[vector(-15, 0, g), vector(15, 0, g)], radius=0.004, color=color.gray(0.28))

    sphere(pos=vector(0, 0, 0), radius=0.07, color=color.white)
    pie_actual = sphere(pos=vector(0, 0, 0), radius=0.065, color=color.cyan)
    traza_pasos = curve(pos=[vector(0, 0, 0)], radius=0.022, color=color.cyan)
    traza_viva = curve(pos=[vector(0, 0, 0)], radius=0.014, color=color.yellow)

    hud = label(
        pos=vector(0, 1.6, 0),
        text="Esperando datos...",
        height=14,
        box=True,
        background=color.black,
        opacity=0.65,
    )

    if args.csv:
        hilo = threading.Thread(
            target=hilo_lector_csv,
            args=(args.csv, args.vel, proc, cola, stop_ev),
            daemon=True,
        )
    else:
        hilo = threading.Thread(
            target=hilo_lector_serial,
            args=(args.port, args.baud, proc, cola, stop_ev),
            daemon=True,
        )
    hilo.start()

    try:
        while True:
            rate(60)
            ultimo_res = None
            while not cola.empty():
                res = cola.get_nowait()
                ultimo_res = res
                evento = res["evento_paso"]

                if evento is not None:
                    # Agregar la curva corregida de la zancada recién cerrada
                    for pt_sw in evento["trayectoria_paso"][::2]:
                        traza_pasos.append(a_vp(pt_sw))
                    pt_fin = evento["pos"]
                    traza_pasos.append(a_vp(pt_fin))

                    # Reiniciar la traza provisional de balanceo
                    traza_viva.clear()
                    traza_viva.append(a_vp(pt_fin))

                    # Marcar pisada y distancia del paso
                    vp_pisada = a_vp(pt_fin)
                    sphere(pos=vp_pisada, radius=0.055, color=color.orange)
                    if evento["dist_paso"] >= 0.05:
                        label(
                            pos=vp_pisada + vector(0, 0.14, 0),
                            text=f"{evento['dist_paso']:.2f} m",
                            height=11,
                            box=True,
                            background=color.black,
                            opacity=0.55,
                        )
                else:
                    traza_viva.append(a_vp(res["pos"]))

            if ultimo_res is not None:
                p = ultimo_res["pos"]
                vp_p = a_vp(p)
                pie_actual.pos = vp_p
                pie_actual.color = color.green if ultimo_res["zupt_vel"] else color.cyan
                escena.center = vp_p
                hud.pos = vp_p + vector(0, 0.9, 0)
                hud.text = (
                    f"Pisadas: {len(proc.pisadas)} | f_marcha: {ultimo_res['f_hum']:.2f} Hz\n"
                    f"Pos: ({p[0]:.2f}, {p[1]:.2f}, {p[2]:+.2f}) m"
                )
    except KeyboardInterrupt:
        stop_ev.set()


if __name__ == "__main__":
    main()
    