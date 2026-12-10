#!/usr/bin/env python3
"""
Verificador Causal de Calibración ZUPT Adaptativo (FFT + GLRT + Reconstrucción 2D/3D).
Procesa muestra por muestra utilizando únicamente datos actuales y pasados.
"""

import argparse
from collections import deque
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.signal import find_peaks


def multiplicar_cuaterniones(q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
    w1, x1, y1, z1 = q1[0], q1[1], q1[2], q1[3]
    w2, x2, y2, z2 = q2[0], q2[1], q2[2], q2[3]
    return np.array([
        w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
        w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
        w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
        w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
    ], dtype=np.float64)


def conjugar_cuaternion(q: np.ndarray) -> np.ndarray:
    return np.array([q[0], -q[1], -q[2], -q[3]], dtype=np.float64)


def aplicar_correccion_yaw(q: np.ndarray, theta_yaw: float) -> np.ndarray:
    mitad = 0.5 * theta_yaw
    qz = np.array([np.cos(mitad), 0.0, 0.0, np.sin(mitad)], dtype=np.float64)
    qc = multiplicar_cuaterniones(qz, q)
    return qc / max(float(np.linalg.norm(qc)), 1e-12)


def rotar_cuaternion_1d(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    w, x, y, z = q[0], q[1], q[2], q[3]
    vx, vy, vz = v[0], v[1], v[2]
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return np.array([
        vx + w * tx + (y * tz - z * ty),
        vy + w * ty + (z * tx - x * tz),
        vz + w * tz + (x * ty - y * tx),
    ], dtype=np.float64)


def evaluar_gamma(f_hz: float, coefs: list) -> float:
    f_eff = float(np.clip(f_hz, 0.50, 1.30))
    return max(float(np.polyval(coefs, f_eff)), 10.0)


class ProcesadorZUPTCausal:
    """Procesador inercial ZUPT muestra a muestra."""

    def __init__(self, calib_path: str = "zupt_calib.json", recorte_borde_s: float = 0.06, fs_nom: float = 500.0):
        with open(calib_path, "r", encoding="utf-8") as f:
            calib = json.load(f)

        c_dict = calib["cubic_coeffs_abcd"]
        self.coefs = [c_dict["a"], c_dict["b"], c_dict["c"], c_dict["d"]]
        self.g_ref = float(calib["g_ref"])
        self.var_a = float(calib["var_a"])
        self.var_g = float(calib["var_g"])
        self.recorte_borde_s = float(recorte_borde_s)

        # Estado temporal causal
        self.t0_us = None
        self.t_prev = None
        self.dt_hist = deque(maxlen=100)
        self.fs = float(fs_nom)

        # Buffers circulares causales para GLRT (ventana w = 41 muestras)
        self.w_glrt = 41
        self.buf_acc = deque(maxlen=self.w_glrt)
        self.buf_err = deque(maxlen=self.w_glrt)
        self.buf_gnorm = deque(maxlen=self.w_glrt)

        # Buffer deslizante causal para FFT de frecuencia de marcha (3.0 s)
        self.buf_fft = deque(maxlen=int(round(3.0 * self.fs)))
        self.muestras_desde_fft = 0
        self.f_hum_actual = 0.0
        self.gamma_actual = evaluar_gamma(0.62, self.coefs)

        # Máquina de estados causal para detección de apoyo (histéresis)
        self.in_stance = False
        self.stance_len = 0
        self.cnt_true = 0
        self.cnt_false = 0
        self.zupt_vel_prev = False

        # Calibración causal de gravedad y deriva residual de yaw en reposo
        self.movimiento_iniciado = False
        self.init_a_mundo = []
        self.init_wz_mundo = []
        self.g_reposo = np.array([0.0, 0.0, self.g_ref], dtype=np.float64)
        self.ref_lista = False
        self.reposo_largo_cnt = 0
        self.q_prev_raw = None
        self.wz_bias = 0.0
        self.theta_yaw_corr = 0.0

        # Integración libre (sin ZUPT)
        self.v_libre = np.zeros(3, dtype=np.float64)
        self.p_libre = np.zeros(3, dtype=np.float64)

        # Integración con ZUPT y buffers de la zancada en curso
        self.a_lineal_prev = np.zeros(3, dtype=np.float64)
        self.v_curr = np.zeros(3, dtype=np.float64)
        self.p_curr = np.zeros(3, dtype=np.float64)
        self.p_ancla = np.zeros(3, dtype=np.float64)

        self.swing_dt = []
        self.swing_v = []
        self.swing_p = []
        self.stance_confirmadas = 0

        # Historial completo para verificación / graficación
        self.idx = 0
        self.hist_t = []
        self.hist_f = []
        self.hist_gamma = []
        self.hist_log_t = []
        self.hist_zupt = []
        self.hist_zupt_vel = []
        self.hist_p_libre = []
        self.hist_p_zupt = []
        self.pisadas = []
        self.distancias_paso = []
        self.v_err_z_lista = []

    def _actualizar_fft(self) -> None:
        seg = np.asarray(self.buf_fft, dtype=np.float64)
        if len(seg) < 32 or np.std(seg) < 0.08:
            self.f_hum_actual = 0.0
        else:
            x = seg - np.mean(seg)
            n_fft = 16384
            spec = np.abs(np.fft.rfft(x, n=n_fft))
            freqs = np.fft.rfftfreq(n_fft, d=1.0 / self.fs)
            banda = (freqs >= 0.35) & (freqs <= 1.80)
            fb, sb = freqs[banda], spec[banda] / max(float(np.max(spec[banda])), 1e-12)
            picos, _ = find_peaks(sb, prominence=0.08, distance=max(1, int(round(0.25 / (self.fs / n_fft)))))
            if len(picos) > 0:
                self.f_hum_actual = float(fb[picos[int(np.argmax(sb[picos]))]])
            else:
                self.f_hum_actual = float(fb[int(np.argmax(sb))])

        if self.f_hum_actual > 0.1:
            self.gamma_actual = evaluar_gamma(self.f_hum_actual, self.coefs)
        else:
            self.gamma_actual = evaluar_gamma(0.55, self.coefs)

    def _cerrar_paso(self) -> dict | None:
        if len(self.swing_p) == 0:
            return None

        sw_dt = np.asarray(self.swing_dt, dtype=np.float64)
        sw_v = np.asarray(self.swing_v, dtype=np.float64)
        sw_p = np.asarray(self.swing_p, dtype=np.float64)
        n_sw = len(sw_p)
        dur_sw = float(np.sum(sw_dt))

        # Filtra micro-cortes (< 140 ms) sin descartar pasos rápidos en suelo plano
        if dur_sw < 0.14:
            inicio_idx = self.idx - self.stance_confirmadas - n_sw + 1
            self.p_curr = self.p_ancla.copy()
            for idx_hist in range(max(0, inicio_idx), len(self.hist_p_zupt)):
                self.hist_p_zupt[idx_hist] = self.p_curr.copy()
            self.swing_dt.clear()
            self.swing_v.clear()
            self.swing_p.clear()
            return None

        if n_sw > 2:
            v_err = sw_v[-1].copy()
            dz_raw = float(sw_p[-1, 2] - self.p_ancla[2])
            self.v_err_z_lista.append(float(v_err[2]))

            tau = np.linspace(0.0, 1.0, n_sw)
            # Corrección lineal uniforme en X-Y
            sw_v[:, 0] -= tau * v_err[0]
            sw_v[:, 1] -= tau * v_err[1]

            if dz_raw > 0.07:
                # Subida de escalera o rampa: corrección lineal recupera la ganancia real de altura
                sw_v[:, 2] -= tau * v_err[2]
            else:
                # Suelo plano o bajada: anula v_z al aterrizar sin inyectar deriva vertical por el choque de talón
                sw_v[-1, 2] = 0.0

            # Re-integración trapezoidal del paso corregido
            v_ini = np.zeros(3, dtype=np.float64)
            v_ext = np.vstack([v_ini, sw_v])
            v_prom = 0.5 * (v_ext[:-1] + v_ext[1:])
            sw_p = self.p_ancla + np.cumsum(v_prom * sw_dt[:, None], axis=0)

        # Actualizar posiciones pasadas de la zancada ya corregida
        inicio_idx = self.idx - self.stance_confirmadas - n_sw + 1
        for i in range(n_sw):
            idx_hist = inicio_idx + i
            if 0 <= idx_hist < len(self.hist_p_zupt):
                self.hist_p_zupt[idx_hist] = sw_p[i].copy()

        self.p_curr = sw_p[-1].copy()
        for idx_hist in range(max(0, inicio_idx + n_sw), len(self.hist_p_zupt)):
            self.hist_p_zupt[idx_hist] = self.p_curr.copy()

        d_paso = float(np.linalg.norm(self.p_curr[:2] - self.p_ancla[:2]))
        self.pisadas.append(self.p_curr.copy())
        self.distancias_paso.append(d_paso)
        self.p_ancla = self.p_curr.copy()

        self.swing_dt.clear()
        self.swing_v.clear()
        self.swing_p.clear()

        return {
            "pos": self.p_curr.copy(),
            "dist_paso": d_paso,
            "trayectoria_paso": sw_p.copy(),
        }

    def procesar_muestra(
        self,
        timestamp_us: float,
        accel: np.ndarray,
        gyro: np.ndarray,
        q: np.ndarray,
    ) -> dict:
        if self.t0_us is None:
            self.t0_us = float(timestamp_us)
            t = 0.0
            dt = 1.0 / self.fs
        else:
            t = (float(timestamp_us) - self.t0_us) * 1e-6
            dt = float(np.clip(t - self.t_prev, 1e-4, 0.05))
            self.dt_hist.append(dt)
            self.fs = float(1.0 / np.median(self.dt_hist))
        self.t_prev = t

        gnorm = float(np.linalg.norm(gyro))
        acc_norm = float(np.linalg.norm(accel))

        # Tasa instantánea de deriva en yaw del cuaternión entrante
        wz_inst = 0.0
        if self.q_prev_raw is not None and dt > 1e-5:
            dq_w = multiplicar_cuaterniones(q, conjugar_cuaternion(self.q_prev_raw))
            if dq_w[0] < 0.0:
                dq_w = -dq_w
            wz_inst = 2.0 * float(dq_w[3]) / dt
        self.q_prev_raw = q.copy()

        # 1. Estadístico GLRT causal
        self.buf_acc.append(accel)
        acc_arr = np.asarray(self.buf_acc, dtype=np.float64)
        a_bar = np.mean(acc_arr, axis=0)
        a_bar_norm = float(np.linalg.norm(a_bar))
        acc_std = float(np.linalg.norm(np.std(acc_arr, axis=0)))
        g_vec = self.g_ref * (a_bar / max(a_bar_norm, 1e-6))

        err_acc = float(np.sum((accel - g_vec) ** 2)) / self.var_a
        err_gyr = float(np.sum(gyro ** 2)) / self.var_g
        self.buf_err.append(err_acc + err_gyr)
        self.buf_gnorm.append(gnorm)

        t_glrt = float(np.mean(self.buf_err))
        log_t = float(np.log10(max(t_glrt, 1e-2)))
        gnorm_suave = float(np.mean(self.buf_gnorm))

        # 2. Actualización causal de FFT cada 0.20 s
        win_objetivo = max(32, int(round(3.0 * self.fs)))
        if self.buf_fft.maxlen != win_objetivo:
            self.buf_fft = deque(self.buf_fft, maxlen=win_objetivo)
        self.buf_fft.append(gnorm)
        self.muestras_desde_fft += 1

        paso_fft = max(1, int(round(0.20 * self.fs)))
        if self.muestras_desde_fft >= paso_fft:
            self._actualizar_fft()
            self.muestras_desde_fft = 0

        # Piso físico de respaldo para apoyos breves cuando gamma_actual es bajo
        gamma_efectivo = self.gamma_actual
        if gnorm_suave < 0.35 and acc_std < 1.50:
            gamma_efectivo = max(gamma_efectivo, 6500.0)

        # 3. Máquina de estados causal de pisada (histéresis + bloqueo de caída libre)
        min_len = max(3, int(round(0.04 * self.fs)))
        raw_cond = (
            (t_glrt <= gamma_efectivo)
            and (gnorm_suave < 0.72)
            and (a_bar_norm > self.g_ref - 1.80)
        )

        if not self.in_stance:
            self.cnt_true = (self.cnt_true + 1) if raw_cond else 0
            if self.cnt_true >= min_len:
                self.in_stance = True
                self.stance_len = self.cnt_true
                self.cnt_false = 0
        else:
            self.stance_len += 1
            self.cnt_false = (self.cnt_false + 1) if (not raw_cond) else 0
            if self.cnt_false >= min_len:
                self.in_stance = False
                self.stance_len = 0
                self.cnt_true = 0

        zupt_k = self.in_stance
        recorte = int(round(self.recorte_borde_s * self.fs))
        zupt_vel_k = self.in_stance and (self.stance_len > recorte)

        # 4. Gravedad causal y corrección de deriva de yaw en reposo
        if not self.movimiento_iniciado:
            if gnorm <= 0.35 and len(self.init_a_mundo) < 400:
                a_m_raw = rotar_cuaternion_1d(q, accel)
                self.init_a_mundo.append(a_m_raw)
                self.g_reposo = np.median(np.asarray(self.init_a_mundo), axis=0)
                if self.idx > 0:
                    self.init_wz_mundo.append(wz_inst)
                    self.wz_bias = float(np.median(self.init_wz_mundo))
                self.ref_lista = len(self.init_a_mundo) >= 15
            elif gnorm > 0.35:
                self.movimiento_iniciado = True

        # Solo refinar g_reposo y wz_bias en reposo prolongado (> 0.5 s quieto), nunca durante apoyos de marcha
        if zupt_vel_k and gnorm < 0.06 and abs(acc_norm - float(np.linalg.norm(self.g_reposo))) < 0.15:
            self.reposo_largo_cnt += 1
            if self.reposo_largo_cnt > int(round(0.5 * self.fs)):
                q_tmp = aplicar_correccion_yaw(q, self.theta_yaw_corr)
                a_m_corr = rotar_cuaternion_1d(q_tmp, accel)
                self.g_reposo = 0.995 * self.g_reposo + 0.005 * a_m_corr
                self.wz_bias = 0.995 * self.wz_bias + 0.005 * wz_inst
        else:
            self.reposo_largo_cnt = 0

        self.theta_yaw_corr -= self.wz_bias * dt
        q_corr = aplicar_correccion_yaw(q, self.theta_yaw_corr)
        a_mundo = rotar_cuaternion_1d(q_corr, accel)
        a_lineal = a_mundo - self.g_reposo

        # Integración libre (referencia sin ZUPT)
        self.v_libre = self.v_libre + a_lineal * dt
        self.p_libre = self.p_libre + self.v_libre * dt

        # 5. Integración ZUPT causal
        evento_paso = None
        if zupt_vel_k:
            if not self.zupt_vel_prev:
                self.stance_confirmadas = 0

            self.v_curr = np.zeros(3, dtype=np.float64)
            self.stance_confirmadas += 1

            # Cerrar zancada tras 5 muestras (~10 ms) de apoyo pleno confirmado
            if len(self.swing_p) > 0 and self.stance_confirmadas == 5:
                evento_paso = self._cerrar_paso()
        else:
            # Si un apoyo fue demasiado corto (< 5 muestras plenas), cerrar antes de despegar
            if self.zupt_vel_prev and len(self.swing_p) > 0:
                evento_paso = self._cerrar_paso()

            v_next = self.v_curr + 0.5 * (a_lineal + self.a_lineal_prev) * dt
            p_next = self.p_curr + 0.5 * (self.v_curr + v_next) * dt
            self.v_curr = v_next
            self.p_curr = p_next

            self.swing_dt.append(dt)
            self.swing_v.append(self.v_curr.copy())
            self.swing_p.append(self.p_curr.copy())

        self.a_lineal_prev = a_lineal.copy()
        self.zupt_vel_prev = zupt_vel_k

        # Guardar trazas
        self.hist_t.append(t)
        self.hist_f.append(self.f_hum_actual)
        self.hist_gamma.append(gamma_efectivo)
        self.hist_log_t.append(log_t)
        self.hist_zupt.append(zupt_k)
        self.hist_zupt_vel.append(zupt_vel_k)
        self.hist_p_libre.append(self.p_libre.copy())
        self.hist_p_zupt.append(self.p_curr.copy())
        self.idx += 1

        return {
            "t": t,
            "pos": self.p_curr.copy(),
            "zupt": zupt_k,
            "zupt_vel": zupt_vel_k,
            "f_hum": self.f_hum_actual,
            "evento_paso": evento_paso,
        }


def verificar(
    csv_path: str = "data-log/caminata_rectangular.csv",
    calib_path: str = "zupt_calib.json",
    recorte_borde_s: float = 0.06,
):
    df = pd.read_csv(csv_path)
    proc = ProcesadorZUPTCausal(calib_path=calib_path, recorte_borde_s=recorte_borde_s)

    ts = df["timestamp_us"].values.astype(np.float64)
    accels = df[["ax", "ay", "az"]].values.astype(np.float64)
    gyros = df[["gx", "gy", "gz"]].values.astype(np.float64)
    qs = df[["q0", "q1", "q2", "q3"]].values.astype(np.float64)

    for k in range(len(df)):
        proc.procesar_muestra(ts[k], accels[k], gyros[k], qs[k])

    t = np.asarray(proc.hist_t)
    f_t = np.asarray(proc.hist_f)
    gamma_t = np.asarray(proc.hist_gamma)
    log_t = np.asarray(proc.hist_log_t)
    zupt = np.asarray(proc.hist_zupt, dtype=bool)
    zupt_vel = np.asarray(proc.hist_zupt_vel, dtype=bool)
    p_libre = np.asarray(proc.hist_p_libre)
    p_zupt = np.asarray(proc.hist_p_zupt)
    pts_pisadas = np.asarray(proc.pisadas) if proc.pisadas else np.empty((0, 3))
    distancias_paso = proc.distancias_paso

    n_pisadas = len(pts_pisadas)
    pct_apoyo = 100.0 * float(np.mean(zupt))
    dist_neta_xy = float(np.linalg.norm(p_zupt[-1, :2]))
    dist_neta_3d = float(np.linalg.norm(p_zupt[-1]))
    recorrido = float(np.sum(np.linalg.norm(np.diff(p_zupt[:, :2], axis=0), axis=1)))
    deriva_libre = float(np.linalg.norm(p_libre[-1, :2]))
    desnivel_final = float(p_zupt[-1, 2])
    pico_g = float(np.max(np.linalg.norm(accels, axis=1)) / proc.g_ref)
    v_err_z_med = float(np.mean(proc.v_err_z_lista)) if proc.v_err_z_lista else 0.0

    print(f"=== Verificación Causal sobre {csv_path} ===")
    print(f"  Pisadas ZUPT detectadas : {n_pisadas} (Tiempo en apoyo: {pct_apoyo:.1f}%)")
    print(f"  Distancia neta XY       : {dist_neta_xy:.2f} m (Recorrido total: {recorrido:.2f} m)")
    print(f"  Desnivel Z final        : {desnivel_final:+.2f} m")
    print(f"  Error cierre 3D         : {dist_neta_3d:.2f} m")
    print(f"  Deriva final SIN ZUPT   : {deriva_libre:.2f} m")
    print(f"  Diag. impacto IMU       : pico={pico_g:.2f} g | v_err_z medio={v_err_z_med:+.3f} m/s")

    encabezado = (
        f"Verificación Causal ZUPT — {csv_path}  |  "
        f"Pisadas: {n_pisadas}  |  Error XY: {dist_neta_xy:.2f} m  |  ΔZ: {desnivel_final:+.2f} m  |  3D: {dist_neta_3d:.2f} m"
    )

    # --- VENTANA 1: Frecuencia y Detección de Pisadas ---
    fig_det, (ax_freq, ax_glrt) = plt.subplots(
        2, 1, sharex=True, figsize=(12, 7.5), num="1. Frecuencia y Detección"
    )
    fig_det.suptitle(encabezado, fontsize=11, fontweight="bold")

    ax_freq.plot(t, f_t, color="#1f77b4", lw=2, label="Frecuencia detectada f_human(t)")
    ax_freq.set_title("1. Adaptación de Frecuencia de Marcha (FFT Deslizante Causal)")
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

    # --- VENTANA 2: Trayectoria 2D (Comparación Sin ZUPT vs. Con ZUPT) ---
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
        label=f"Con ZUPT ({dist_neta_xy:.2f} m)",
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
        label=f"Con ZUPT ({dist_neta_xy:.2f} m)",
    )

    if len(pts_pisadas) > 0:
        ax_pasos.scatter(
            pts_pisadas[:, 0], pts_pisadas[:, 1],
            color="#ff7f0e", edgecolor="black", s=45, zorder=6,
            label="Pisada ZUPT",
        )
        for pt, d_paso in zip(pts_pisadas, distancias_paso):
            if d_paso < 0.05:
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
    parser = argparse.ArgumentParser(description="Verificador causal ZUPT")
    parser.add_argument("csv", nargs="?", default="data-log/caminata_rectangular.csv", help="Archivo CSV de entrada")
    parser.add_argument("--calib", default="zupt_calib.json", help="Archivo JSON de calibración")
    parser.add_argument("--recorte", type=float, default=0.1, help="Recorte de borde de apoyo [s]")
    args = parser.parse_args()

    verificar(csv_path=args.csv, calib_path=args.calib, recorte_borde_s=args.recorte)