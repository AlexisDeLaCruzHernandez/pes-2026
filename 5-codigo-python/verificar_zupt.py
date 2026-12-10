#!/usr/bin/env python3
"""
Verificador de Calibración ZUPT Adaptativo (FFT + GLRT + Reconstrucción 2D/3D).
Soporta piso plano, rampas (por actitud en apoyo) y escaleras sin umbral duro de desnivel.
"""

import json
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.ndimage import binary_closing, binary_opening
from scipy.signal import find_peaks


def rotar_cuaternion(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    vx, vy, vz = v[:, 0], v[:, 1], v[:, 2]
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return np.column_stack([
        vx + w * tx + (y * tz - z * ty),
        vy + w * ty + (z * tx - x * tz),
        vz + w * tz + (x * ty - y * tx),
    ])


def rotar_cuaternion_inverso(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    q_conj = np.column_stack([q[:, 0], -q[:, 1], -q[:, 2], -q[:, 3]])
    return rotar_cuaternion(q_conj, v)


def evaluar_gamma(f_hz: float, coefs: list) -> float:
    f_eff = float(np.clip(f_hz, 0.50, 1.30))
    return max(float(np.polyval(coefs, f_eff)), 10.0)


def verificar(
    csv_path: str = "data-log/caminata_rectangular.csv",
    calib_path: str = "zupt_calib.json",
    recorte_borde_s: float = 0.06,
):
    with open(calib_path, "r", encoding="utf-8") as f:
        calib = json.load(f)

    c_dict = calib["cubic_coeffs_abcd"]
    coefs = [c_dict["a"], c_dict["b"], c_dict["c"], c_dict["d"]]

    df = pd.read_csv(csv_path)
    t = (df["timestamp_us"].values - df["timestamp_us"].values[0]) * 1e-6
    dt = np.diff(t, prepend=t[0])
    dt[0] = np.median(dt[1:])
    dt = np.clip(dt, 1e-4, 0.05)
    fs = float(1.0 / np.median(dt))

    accel = df[["ax", "ay", "az"]].values.astype(np.float64)
    gyro = df[["gx", "gy", "gz"]].values.astype(np.float64)
    q = df[["q0", "q1", "q2", "q3"]].values.astype(np.float64)
    gnorm = np.linalg.norm(gyro, axis=1)

    # 1. Estadístico GLRT T(k) con ventana w = 41 muestras (~80 ms)
    w_glrt = 41
    kernel = np.ones(w_glrt) / w_glrt
    a_bar = np.column_stack([np.convolve(accel[:, c], kernel, mode="same") for c in range(3)])
    g_vec = calib["g_ref"] * (a_bar / np.maximum(np.linalg.norm(a_bar, axis=1, keepdims=True), 1e-6))
    err_acc = np.sum((accel - g_vec) ** 2, axis=1) / calib["var_a"]
    err_gyr = np.sum(gyro ** 2, axis=1) / calib["var_g"]
    t_glrt = np.convolve(err_acc + err_gyr, kernel, mode="same")
    log_t = np.log10(np.maximum(t_glrt, 1e-2))

    # 2. Estimación adaptativa en ventana deslizante (3.0 s, actualización cada 0.20 s)
    win_muestras = int(round(3.0 * fs))
    paso = int(round(0.20 * fs))
    gamma_t = np.full(len(t), evaluar_gamma(0.62, coefs))
    f_t = np.zeros(len(t))

    for idx_fin in range(paso, len(t) + paso, paso):
        idx_fin = min(idx_fin, len(t))
        idx_ini = max(0, idx_fin - win_muestras)
        seg = gnorm[idx_ini:idx_fin]

        if len(seg) < 32 or np.std(seg) < 0.08:
            f_hum = 0.0
        else:
            x = seg - np.mean(seg)
            n_fft = 16384
            spec = np.abs(np.fft.rfft(x, n=n_fft))
            freqs = np.fft.rfftfreq(n_fft, d=1.0 / fs)
            banda = (freqs >= 0.35) & (freqs <= 1.80)
            fb, sb = freqs[banda], spec[banda] / max(float(np.max(spec[banda])), 1e-12)
            picos, _ = find_peaks(sb, prominence=0.08, distance=max(1, int(round(0.25 / (fs / n_fft)))))
            f_hum = float(fb[picos[int(np.argmax(sb[picos]))]]) if len(picos) > 0 else float(fb[int(np.argmax(sb))])

        g_val = evaluar_gamma(f_hum, coefs) if f_hum > 0.1 else evaluar_gamma(0.55, coefs)
        idx_fill = max(0, idx_fin - paso)
        gamma_t[idx_fill:idx_fin] = g_val
        f_t[idx_fill:idx_fin] = f_hum

    # 3. Detección ZUPT y núcleo de apoyo pleno (zupt_vel)
    gnorm_suave = np.convolve(gnorm, kernel, mode="same")
    min_len = max(3, int(round(0.04 * fs)))
    est = np.ones(min_len, dtype=bool)
    raw_cond = (t_glrt <= gamma_t) & (gnorm_suave < 0.75)
    zupt = binary_opening(binary_closing(raw_cond, structure=est), structure=est)

    cambios = np.diff(zupt.astype(int), prepend=0, append=0)
    inicios_apoyo = np.where(cambios == 1)[0]
    fines_apoyo = np.where(cambios == -1)[0]

    recorte = int(round(recorte_borde_s * fs))
    min_nucleo = max(3, int(round(0.03 * fs)))
    zupt_vel = np.zeros_like(zupt)
    for ini, fin in zip(inicios_apoyo, fines_apoyo):
        n_seg = fin - ini
        if n_seg > min_nucleo:
            trim = min(recorte, (n_seg - min_nucleo) // 2)
            zupt_vel[ini + trim : fin - trim] = True
        else:
            zupt_vel[ini:fin] = True

    activo = gnorm > 0.5
    i0, i1 = np.where(activo)[0][[0, -1]]
    tramo = zupt[i0 : i1 + 1]
    tramo_vel = zupt_vel[i0 : i1 + 1]

    cambios_apoyo = np.where(np.diff(tramo_vel.astype(int)) == 1)[0] + 1 + i0
    idx_pisadas = np.concatenate(([i0], cambios_apoyo)) if tramo_vel[0] else cambios_apoyo

    n_pisadas = len(idx_pisadas)
    pct_apoyo = 100.0 * float(np.mean(tramo))

    # 4. Reconstrucción de trayectoria
    a_mundo = rotar_cuaternion(q, accel)
    mascara_quieto = zupt_vel & (gnorm < 0.25)
    if np.sum(mascara_quieto) >= 50:
        g_reposo = np.median(a_mundo[mascara_quieto], axis=0)
    else:
        g_reposo = np.mean(a_mundo[: min(250, i0 if i0 > 50 else 250)], axis=0)
    a_lineal = a_mundo - g_reposo

    v_libre = np.cumsum(a_lineal * dt[:, None], axis=0)
    p_libre = np.cumsum(v_libre * dt[:, None], axis=0)

    v_zupt = np.zeros_like(a_lineal)
    intervalos_balanceo = []
    v_err_z_lista = []
    inicio_balanceo = None

    for k in range(1, len(t)):
        if zupt_vel[k]:
            v_zupt[k] = 0.0
            if inicio_balanceo is not None:
                n_sw = k - inicio_balanceo
                if n_sw > 2:
                    v_err = v_zupt[k - 1].copy()
                    v_err_z_lista.append(float(v_err[2]))

                    # En X-Y: corrección lineal uniforme (deriva suave por orientación)
                    rampa_xy = np.linspace(0.0, 1.0, n_sw)
                    v_zupt[inicio_balanceo:k, 0] -= rampa_xy * v_err[0]
                    v_zupt[inicio_balanceo:k, 1] -= rampa_xy * v_err[1]

                    # En Z: ponderada por jerk |da_z| para absorber el choque del talón
                    jerk_z = np.abs(np.diff(a_lineal[inicio_balanceo - 1 : k, 2]))
                    pesos_z = np.cumsum(jerk_z + 1e-3)
                    pesos_z /= pesos_z[-1]
                    v_zupt[inicio_balanceo:k, 2] -= pesos_z * v_err[2]

                intervalos_balanceo.append((inicio_balanceo, k))
                inicio_balanceo = None
        else:
            if inicio_balanceo is None:
                inicio_balanceo = k
            v_zupt[k] = v_zupt[k - 1] + 0.5 * (a_lineal[k] + a_lineal[k - 1]) * dt[k]

    v_prom = 0.5 * (v_zupt[:-1] + v_zupt[1:])
    p_zupt = np.vstack([np.zeros(3), np.cumsum(v_prom * dt[1:, None], axis=0)])

    # 5. Fusión en Z con inclinación del pie en apoyo (detecta plano, rampas y escaleras)
    g_body_unit = accel / np.maximum(np.linalg.norm(accel, axis=1, keepdims=True), 1e-6)
    idx_ref = np.where(zupt_vel[: max(i0, 50)])[0]
    g_body_0 = np.median(g_body_unit[idx_ref], axis=0) if len(idx_ref) >= 10 else g_body_unit[0]

    z_corr = np.zeros(len(t))
    z_actual = 0.0
    idx_prev = 0

    for ini, fin in intervalos_balanceo:
        z_corr[idx_prev:ini] = z_actual

        dp_xy = p_zupt[fin, :2] - p_zupt[ini - 1, :2]
        d_xy = float(np.linalg.norm(dp_xy))
        dz_perfil = p_zupt[ini:fin, 2] - p_zupt[ini - 1, 2]
        dz_inercial = float(p_zupt[fin, 2] - p_zupt[ini - 1, 2])
        n_sw = fin - ini

        fin_apoyo = fin
        while fin_apoyo < len(t) and zupt_vel[fin_apoyo]:
            fin_apoyo += 1

        if d_xy > 0.15 and (fin_apoyo - fin) >= 3:
            u_mundo = np.array([[dp_xy[0] / d_xy, dp_xy[1] / d_xy, 0.0]])
            g_apoyo = np.median(g_body_unit[fin:fin_apoyo], axis=0)
            q_apoyo = np.median(q[fin:fin_apoyo], axis=0)[None, :]
            u_body = rotar_cuaternion_inverso(q_apoyo, u_mundo)[0]

            sin_pendiente = float(np.dot(g_apoyo - g_body_0, u_body))
            sin_pendiente = float(np.clip(sin_pendiente, -0.5, 0.5))
            pendiente_rad = float(np.arcsin(sin_pendiente))
            dz_rampa = d_xy * float(np.tan(pendiente_rad))
        else:
            dz_rampa = 0.0

        if abs(dz_inercial - dz_rampa) > 0.16:
            dz_objetivo = dz_inercial
        else:
            dz_objetivo = dz_rampa

        if n_sw > 1:
            dz_perfil = dz_perfil + np.linspace(0.0, dz_objetivo - dz_inercial, n_sw)
        z_corr[ini:fin] = z_actual + dz_perfil
        z_actual += dz_objetivo
        idx_prev = fin

    z_corr[idx_prev:] = z_actual
    p_zupt[:, 2] = z_corr

    pts_pisadas = p_zupt[idx_pisadas]
    distancias_paso = [
        float(np.linalg.norm(pts_pisadas[0, :2])) if i == 0
        else float(np.linalg.norm(pts_pisadas[i, :2] - pts_pisadas[i - 1, :2]))
        for i in range(len(pts_pisadas))
    ]

    dist_neta = float(np.linalg.norm(p_zupt[-1, :2]))
    recorrido = float(np.sum(np.linalg.norm(np.diff(p_zupt[:, :2], axis=0), axis=1)))
    deriva_libre = float(np.linalg.norm(p_libre[-1, :2]))
    desnivel_final = float(p_zupt[-1, 2])
    pico_g = float(np.max(np.linalg.norm(accel, axis=1)) / calib["g_ref"])
    v_err_z_med = float(np.mean(v_err_z_lista)) if v_err_z_lista else 0.0

    print(f"=== Verificación sobre {csv_path} ===")
    print(f"  Pisadas ZUPT detectadas : {n_pisadas} (Tiempo en apoyo: {pct_apoyo:.1f}%)")
    print(f"  Distancia neta ZUPT     : {dist_neta:.2f} m (Recorrido total: {recorrido:.2f} m)")
    print(f"  Desnivel Z final        : {desnivel_final:+.2f} m")
    print(f"  Deriva final SIN ZUPT   : {deriva_libre:.2f} m")
    print(f"  Diag. impacto IMU       : pico={pico_g:.2f} g | v_err_z medio={v_err_z_med:+.3f} m/s")

    encabezado = (
        f"Verificación Calibración ZUPT — {csv_path}  |  "
        f"Pisadas: {n_pisadas}  |  Distancia XY: {dist_neta:.2f} m  |  ΔZ: {desnivel_final:+.2f} m"
    )

    # --- VENTANA 1: Frecuencia y Detección de Pisadas ---
    fig_det, (ax_freq, ax_glrt) = plt.subplots(
        2, 1, sharex=True, figsize=(12, 7.5), num="1. Frecuencia y Detección"
    )
    fig_det.suptitle(encabezado, fontsize=11, fontweight="bold")

    ax_freq.plot(t, f_t, color="#1f77b4", lw=2, label="Frecuencia detectada f_human(t)")
    ax_freq.set_title("1. Adaptación de Frecuencia de Marcha (FFT Deslizante)")
    ax_freq.set_ylabel("f_human [Hz]")
    ax_freq.set_ylim(0.0, 1.6)
    ax_freq.grid(True, alpha=0.3)
    ax_freq.legend(loc="upper left")

    ax_glrt.plot(t, log_t, color="#ff7f0e", lw=1.3, label="GLRT log10(T(k))")
    ax_glrt.plot(t, np.log10(gamma_t), color="#d62728", ls="--", lw=2, label="Umbral dinámico log10(γ(f))")
    ax_glrt.fill_between(t, -1, 8, where=zupt, color="#2ca02c", alpha=0.18, label="Detección pisada")
    ax_glrt.fill_between(t, -1, 8, where=zupt_vel, color="#2ca02c", alpha=0.35, label="Núcleo v=0")
    ax_glrt.set_title("2. Detección de Pisadas con Umbral Adaptativo")
    ax_glrt.set_xlabel("Tiempo [s]")
    ax_glrt.set_ylabel("log10(T)")
    ax_glrt.set_xlim(t[0], t[-1])
    ax_glrt.set_ylim(-0.5, 7.5)
    ax_glrt.grid(True, alpha=0.3)
    ax_glrt.legend(loc="upper right", ncol=2, fontsize=8.5)
    fig_det.tight_layout()

    # --- VENTANA 2: Trayectoria 2D (Sin ZUPT vs. Con ZUPT, sin marcas de pasos) ---
    fig_2d_comp, ax_comp = plt.subplots(figsize=(10, 7.5), num="2. Trayectoria 2D (Comparación)")
    fig_2d_comp.suptitle(encabezado, fontsize=11, fontweight="bold")

    ax_comp.plot(
        p_libre[:, 0], p_libre[:, 1],
        color="#d62728", ls=":", lw=1.5,
        label=f"Sin ZUPT (deriva={deriva_libre:.1f} m)",
    )
    ax_comp.plot(
        p_zupt[:, 0], p_zupt[:, 1],
        color="#1f77b4", lw=2.3,
        label=f"Con ZUPT ({dist_neta:.2f} m)",
    )
    ax_comp.scatter([0], [0], color="black", s=65, zorder=8, label="Inicio")
    ax_comp.scatter([p_zupt[-1, 0]], [p_zupt[-1, 1]], color="#2ca02c", s=85, zorder=8, label="Fin ZUPT")
    ax_comp.set_title("Trayectoria Reconstruida (Comparación Sin ZUPT vs. Con ZUPT)")
    ax_comp.set_xlabel("X [m]")
    ax_comp.set_ylabel("Y [m]")
    ax_comp.set_aspect("equal", adjustable="datalim")
    ax_comp.grid(True, alpha=0.3)
    ax_comp.legend(loc="best")
    fig_2d_comp.tight_layout()

    # --- VENTANA 3: Trayectoria 2D (Solo Con ZUPT + Pisadas y Distancias) ---
    fig_2d_pasos, ax_pasos = plt.subplots(figsize=(10, 7.5), num="3. Trayectoria 2D (Pasos ZUPT)")
    fig_2d_pasos.suptitle(encabezado, fontsize=11, fontweight="bold")

    ax_pasos.plot(
        p_zupt[:, 0], p_zupt[:, 1],
        color="#1f77b4", lw=2.3,
        label=f"Con ZUPT ({dist_neta:.2f} m)",
    )

    if len(pts_pisadas) > 0:
        ax_pasos.scatter(
            pts_pisadas[:, 0], pts_pisadas[:, 1],
            color="#ff7f0e", edgecolor="black", s=45, zorder=6,
            label="Pisada ZUPT",
        )
        for i, (pt, d_paso) in enumerate(zip(pts_pisadas, distancias_paso)):
            if i == 0 and d_paso < 0.05:
                continue
            ax_pasos.annotate(
                f"{d_paso:.2f} m",
                xy=(pt[0], pt[1]),
                xytext=(5, 5),
                textcoords="offset points",
                fontsize=8,
                color="#222222",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75),
                zorder=7,
            )

    ax_pasos.scatter([0], [0], color="black", s=65, zorder=8, label="Inicio")
    ax_pasos.scatter([p_zupt[-1, 0]], [p_zupt[-1, 1]], color="#2ca02c", s=85, zorder=8, label="Fin ZUPT")
    ax_pasos.set_title("Trayectoria Reconstruida con ZUPT y Longitud de Paso (Plano X-Y)")
    ax_pasos.set_xlabel("X [m]")
    ax_pasos.set_ylabel("Y [m]")
    ax_pasos.set_aspect("equal", adjustable="datalim")
    ax_pasos.grid(True, alpha=0.3)
    ax_pasos.legend(loc="best")
    fig_2d_pasos.tight_layout()

    # --- VENTANA 4: Trayectoria 3D ---
    fig_3d = plt.figure(figsize=(11, 8), num="4. Trayectoria 3D")
    ax3d = fig_3d.add_subplot(111, projection="3d")
    fig_3d.suptitle(encabezado, fontsize=11, fontweight="bold")

    ax3d.plot(
        p_zupt[:, 0], p_zupt[:, 1], p_zupt[:, 2],
        color="#1f77b4", lw=2.0,
        label="Trayectoria ZUPT 3D",
    )
    if len(pts_pisadas) > 0:
        ax3d.scatter(
            pts_pisadas[:, 0], pts_pisadas[:, 1], pts_pisadas[:, 2],
            color="#ff7f0e", edgecolor="black", s=45, depthshade=False, zorder=6,
            label="Pisada ZUPT",
        )

    ax3d.scatter([0], [0], [0], color="black", s=65, depthshade=False, zorder=8, label="Inicio")
    ax3d.scatter(
        [p_zupt[-1, 0]], [p_zupt[-1, 1]], [p_zupt[-1, 2]],
        color="#2ca02c", s=85, depthshade=False, zorder=8, label="Fin ZUPT",
    )

    dx = max(float(np.ptp(p_zupt[:, 0])), 0.1)
    dy = max(float(np.ptp(p_zupt[:, 1])), 0.1)
    z_min, z_max = float(np.min(p_zupt[:, 2])), float(np.max(p_zupt[:, 2]))
    ax3d.set_zlim(min(-2.0, z_min - 0.2), max(2.0, z_max + 0.2))
    ax3d.set_box_aspect((dx, dy, 0.38 * max(dx, dy)))

    ax3d.set_title("Trayectoria Reconstruida en 3D (X-Y-Z)", pad=10)
    ax3d.set_xlabel("X [m]", labelpad=8)
    ax3d.set_ylabel("Y [m]", labelpad=8)
    ax3d.set_zlabel("Z [m]", labelpad=8)
    ax3d.legend(loc="upper right")
    fig_3d.subplots_adjust(left=0.02, right=0.98, bottom=0.03, top=0.90)

    plt.show()


if __name__ == "__main__":
    archivo = sys.argv[1] if len(sys.argv) > 1 else "data-log/caminata_rectangular.csv"
    verificar(archivo)
    