#!/usr/bin/env python3
"""
================================================================================
Calibrador Paso a Paso de Frecuencia de Caminata (FFT de ||gyro||) y Umbral ZUPT
================================================================================

Flujo secuencial en Matplotlib (sin ventanas recargadas):
  1. Abre primero 'caminata_lenta.csv' en una ventana limpia con solo 2 gráficos:
       - Arriba: Espectro FFT de la norma del giroscopio ||w|| = sqrt(gx^2 + gy^2 + gz^2)
                 mostrando la frecuencia fundamental de marcha f_human [Hz].
       - Abajo:  Norma ||w||, curva log10(T(k)) del detector GLRT y zonas verdes
                 de pisada (apoyo plantar / ZUPT) detectadas.
  2. Permite ajustar el umbral con un deslizador (Slider) y ver en tiempo real
     cuántas pisadas se detectan frente a las zancadas reales (evitando falsos negativos).
  3. Al pulsar el botón "Guardar y Siguiente ->" (o cerrar/avanzar), pasa
     automáticamente a 'caminata_normal.csv' y luego a 'caminata_rapida.csv'.
  4. Al finalizar los 3 pasos, ajusta el polinomio gamma(f_human) = a*f^3 + b*f^2 + c*f + d,
     muestra la curva final en Matplotlib y guarda 'zupt_calib.json'.

Ejecución:
  python calibrar_zupt.py
"""

import json
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from matplotlib.widgets import Button, Slider
from scipy.ndimage import binary_closing, binary_opening
from scipy.signal import find_peaks


# ==============================================================================
# 1. PROCESAMIENTO DE CADA ARCHIVO CSV (FFT DE ||gyro|| + GLRT T(k))
# ==============================================================================
def analizar_caminata(csv_path: str) -> dict:
    """
    Carga un CSV de caminata y calcula:
      - Frecuencia de muestreo real (fs)
      - Parámetros de ruido en reposo (g_ref, var_a, var_g)
      - Espectro FFT normalizado de la norma 3D del giroscopio ||w||
      - Estadístico GLRT T(k) suavizado y umbral inicial sugerido sin falsos negativos
    """
    df = pd.read_csv(csv_path)

    # Se obtienen los dt desde 0 segundos (la grabación no empieza en 0)
    # El tiempo se obtiene con la mediana por si se pierde algún paquete
    t = (df["timestamp_us"].values - df["timestamp_us"].values[0]) * 1e-6
    dt = np.diff(t)
    dt_valido = dt[(dt > 1e-4) & (dt < 0.1)]
    fs = float(1.0 / np.median(dt_valido)) if len(dt_valido) > 0 else 500.0

    # Extrae matrices de los datos de aceleracion y giroscopio
    accel = df[["ax", "ay", "az"]].values.astype(np.float64)
    gyro = df[["gx", "gy", "gz"]].values.astype(np.float64)
    # Calcula la norma del giroscopio para que funcione sin importar orientación
    gnorm = np.linalg.norm(gyro, axis=1)

    # --------------------------------------------------------------------------
    # Paso A: Estimación automática de ruido en el tramo más quieto (~1 segundo)
    # --------------------------------------------------------------------------
    # Se toma una ventana en reposo
    win_reposo = max(50, min(int(round(fs)), len(accel) // 2))
    paso = max(1, win_reposo // 5)
    # Obtiene la ventana de 1 segundo con menor varianza del giroscopio
    mejor_idx = min(
        range(0, max(1, len(accel) - win_reposo), paso),
        key=lambda i: float(np.sum(np.var(gyro[i : i + win_reposo], axis=0))),
    )
    a_quieto = accel[mejor_idx : mejor_idx + win_reposo]
    g_quieto = gyro[mejor_idx : mejor_idx + win_reposo]

    # Gravedad en reposo medida
    g_ref = float(np.mean(np.linalg.norm(a_quieto, axis=1)))
    # Varianza del acelerometro y del giroscopio
    var_a = float(max(np.mean(np.var(a_quieto, axis=0)), 1e-6))
    var_g = float(max(np.mean(np.var(g_quieto, axis=0)), 1e-8))

    # --------------------------------------------------------------------------
    # Paso B: FFT sobre la norma ||gyro|| del tramo activo de caminata
    # --------------------------------------------------------------------------
    # Para la fft se descartan el inicio y el final en reposo
    activo = gnorm > 0.5
    if np.any(activo):
        idx_ini, idx_fin = np.where(activo)[0][[0, -1]]
    else:
        idx_ini, idx_fin = 0, len(gnorm) - 1

    # Resta el valor medio (componente DC) para que el pico en 0 Hz no tape la marcha
    senal_fft = gnorm[idx_ini : idx_fin + 1] - np.mean(gnorm[idx_ini : idx_fin + 1])

    # Zero-padding a 16384 muestras -> resolución espectral df = Fs / 16384 ~ 0.031 Hz
    n_fft = 16384
    espectro_full = np.abs(np.fft.rfft(senal_fft, n=n_fft))
    freqs_full = np.fft.rfftfreq(n_fft, d=1.0 / fs)

    # Recorta a la banda fisiológica de marcha [0.35 Hz, 5.0 Hz]
    banda = (freqs_full >= 0.35) & (freqs_full <= 5.0)
    f_banda = freqs_full[banda]
    s_banda = espectro_full[banda] / max(float(np.max(espectro_full[banda])), 1e-12)

    # Busca picos con prominencia mínima y toma el pico dominante como f_human
    df_bin = fs / n_fft
    picos, _ = find_peaks(s_banda, prominence=0.08, distance=max(1, int(round(0.25 / df_bin))))
    if len(picos) > 0:
        f_human = float(f_banda[picos[int(np.argmax(s_banda[picos]))]])
    else:
        f_human = float(f_banda[int(np.argmax(s_banda))])

    # --------------------------------------------------------------------------
    # Paso C: Estadístico GLRT T(k) con ventana w = 41 muestras (~80 ms)
    # --------------------------------------------------------------------------
    # Usar ~80 ms suaviza micro-vibraciones del impacto del talón y evita cortes falsos
    w_glrt = 41
    kernel = np.ones(w_glrt) / w_glrt
    a_bar = np.column_stack([np.convolve(accel[:, c], kernel, mode="same") for c in range(3)])
    g_vec = g_ref * (a_bar / np.maximum(np.linalg.norm(a_bar, axis=1, keepdims=True), 1e-6))

    err_acc = np.sum((accel - g_vec) ** 2, axis=1) / var_a
    err_gyr = np.sum(gyro ** 2, axis=1) / var_g
    t_glrt = np.convolve(err_acc + err_gyr, kernel, mode="same")
    log_t = np.log10(np.maximum(t_glrt, 1e-2))

    # --------------------------------------------------------------------------
    # Paso D: Conteo de zancadas reales y umbral inicial sugerido (sin falsos negativos)
    # --------------------------------------------------------------------------
    # Cada zancada tiene un pico claro de velocidad angular durante el balanceo del pie
    g_suave = np.convolve(gnorm, np.ones(int(0.15 * fs)) / int(0.15 * fs), mode="same")
    picos_balanceo, _ = find_peaks(g_suave, height=2.5, distance=int(0.55 * fs))

    # Entre cada par de zancadas consecutivas busca el mínimo de log10(T) (apoyo en el suelo)
    minimos_apoyo = [
        float(np.min(log_t[picos_balanceo[k] : picos_balanceo[k + 1]]))
        for k in range(len(picos_balanceo) - 1)
        if (t[picos_balanceo[k + 1]] - t[picos_balanceo[k]]) < 2.2
    ]
    minimos_validos = [m for m in minimos_apoyo if m < 5.3] or minimos_apoyo
    log_gamma_sug = round(float(np.percentile(minimos_validos, 90)) + 0.20, 2) if minimos_validos else 4.2

    return {
        "nombre": os.path.basename(csv_path),
        "t": t,
        "fs": fs,
        "gnorm": gnorm,
        "log_t": log_t,
        "idx_ini": int(idx_ini),
        "idx_fin": int(idx_fin),
        "freqs": freqs_full[freqs_full <= 5.0],
        "spec": espectro_full[freqs_full <= 5.0] / max(float(np.max(espectro_full[banda])), 1e-12),
        "f_human": f_human,
        "n_zancadas": int(len(picos_balanceo)),
        "log_gamma_sug": log_gamma_sug,
        "g_ref": g_ref,
        "var_a": var_a,
        "var_g": var_g,
    }


def detectar_pisadas(log_t: np.ndarray, log_gamma: float, fs: float, idx_ini: int, idx_fin: int):
    """
    Aplica el umbral log10(T(k)) <= log_gamma y limpia micro-cortes (< 40 ms)
    mediante apertura/cierre morfológico para evitar que una pisada se parta en dos.
    """
    min_muestras = max(3, int(round(0.04 * fs)))
    estructura = np.ones(min_muestras, dtype=bool)
    zupt_limpio = binary_opening(binary_closing(log_t <= log_gamma, structure=estructura), structure=estructura)

    # Cuenta cuántas pisadas completas se detectaron dentro de la caminata activa
    tramo = zupt_limpio[idx_ini : idx_fin + 1]
    flancos = np.diff(tramo.astype(int))
    n_pisadas = int(np.sum(flancos == 1)) + (1 if tramo[0] else 0)
    return zupt_limpio, n_pisadas


# ==============================================================================
# 2. VENTANA INTERACTIVA PASO A PASO EN MATPLOTLIB
# ==============================================================================
def calibrar_un_archivo(datos: dict, paso_num: int, total_pasos: int) -> float:
    """
    Muestra una ventana limpia con 2 gráficos para una única caminata:
      - Superior: FFT de la norma ||gyro|| y frecuencia f_human detectada.
      - Inferior: ||gyro||, log10(T(k)), línea de umbral y pisadas detectadas en verde.
    Devuelve el umbral gamma elegido por el usuario al pulsar 'Guardar y Siguiente ->'.
    """
    t = datos["t"]
    gnorm = datos["gnorm"]
    log_t = datos["log_t"]
    fs = datos["fs"]
    idx_ini, idx_fin = datos["idx_ini"], datos["idx_fin"]
    log_gamma_actual = [datos["log_gamma_sug"]]

    fig, (ax_fft, ax_tiempo) = plt.subplots(2, 1, figsize=(12, 7.5))
    plt.subplots_adjust(left=0.08, right=0.96, top=0.91, bottom=0.17, hspace=0.34)
    fig.suptitle(
        f"Paso {paso_num}/{total_pasos} — {datos['nombre']}  |  "
        f"f_human = {datos['f_human']:.3f} Hz ({datos['f_human']*120:.0f} pasos/min)",
        fontsize=12,
        fontweight="bold",
    )

    # --- Gráfico 1 (Arriba): Espectro FFT de la norma ||gyro|| ---
    ax_fft.plot(datos["freqs"], datos["spec"], color="#1f77b4", lw=1.8, label="FFT(||gyro||)")
    ax_fft.axvline(
        datos["f_human"],
        color="#d62728",
        ls="--",
        lw=2,
        label=f"f_human = {datos['f_human']:.3f} Hz",
    )
    ax_fft.set_title("1. Espectro FFT de la Norma del Giroscopio  ||ω|| = √(gx² + gy² + gz²)")
    ax_fft.set_xlabel("Frecuencia [Hz]")
    ax_fft.set_ylabel("Magnitud Normalizada")
    ax_fft.set_xlim(0.0, 5.0)
    ax_fft.set_ylim(0.0, 1.12)
    ax_fft.grid(True, alpha=0.3)
    ax_fft.legend(loc="upper right")

    # --- Gráfico 2 (Abajo): Norma ||gyro||, log10(T) y pisadas detectadas ---
    ax_tiempo.plot(t, gnorm * 0.35, color="#7f7f7f", lw=1.0, alpha=0.8, label="||gyro|| (escalado x0.35)")
    ax_tiempo.plot(t, log_t, color="#ff7f0e", lw=1.5, label="Estadístico GLRT  log10(T(k))")
    linea_umbral = ax_tiempo.axhline(
        log_gamma_actual[0],
        color="#d62728",
        ls="--",
        lw=2.0,
        label=f"Umbral log10(γ) = {log_gamma_actual[0]:.2f}",
    )

    zupt_mask, n_pisadas = detectar_pisadas(log_t, log_gamma_actual[0], fs, idx_ini, idx_fin)
    sombra_zupt = [
        ax_tiempo.fill_between(
            t, -1, 8, where=zupt_mask, color="#2ca02c", alpha=0.25, label="Pisada ZUPT detectada"
        )
    ]

    titulo_tiempo = ax_tiempo.set_title(
        f"2. Detección de Pisadas: {n_pisadas} apoyos detectados (Zancadas estimadas: {datos['n_zancadas']})"
    )
    ax_tiempo.set_xlabel("Tiempo [s]")
    ax_tiempo.set_ylabel("log10(T(k)) / ||gyro||")
    ax_tiempo.set_xlim(t[0], t[-1])
    ax_tiempo.set_ylim(-0.5, 7.5)
    ax_tiempo.grid(True, alpha=0.3)
    ax_tiempo.legend(loc="upper right", ncol=2)

    # --- Slider inferior para ajustar log10(gamma) en vivo ---
    ax_slider = plt.axes([0.15, 0.06, 0.55, 0.035])
    slider = Slider(
        ax=ax_slider,
        label="Umbral log10(γ) ",
        valmin=1.5,
        valmax=6.5,
        valinit=log_gamma_actual[0],
        valstep=0.05,
        color="#2ca02c",
    )

    def al_mover_slider(val):
        log_gamma_actual[0] = float(val)
        linea_umbral.set_ydata([val, val])
        linea_umbral.set_label(f"Umbral log10(γ) = {val:.2f} (γ = {10**val:,.0f})")

        # Redibuja el sombreado verde de pisadas detectadas
        sombra_zupt[0].remove()
        nueva_mask, n_det = detectar_pisadas(log_t, val, fs, idx_ini, idx_fin)
        sombra_zupt[0] = ax_tiempo.fill_between(
            t, -1, 8, where=nueva_mask, color="#2ca02c", alpha=0.25
        )
        titulo_tiempo.set_text(
            f"2. Detección de Pisadas: {n_det} apoyos detectados (Zancadas estimadas: {datos['n_zancadas']})"
        )
        ax_tiempo.legend(loc="upper right", ncol=2)
        fig.canvas.draw_idle()

    slider.on_changed(al_mover_slider)

    # --- Botón para confirmar y pasar a la siguiente caminata ---
    ax_btn = plt.axes([0.75, 0.05, 0.21, 0.05])
    texto_btn = "Guardar y Siguiente ->" if paso_num < total_pasos else "Guardar y Finalizar"
    boton = Button(ax_btn, texto_btn, color="#1f77b4", hovercolor="#4a90e2")
    boton.label.set_color("white")
    boton.label.set_fontweight("bold")

    def al_pulsar_siguiente(event):
        plt.close(fig)

    boton.on_clicked(al_pulsar_siguiente)

    # También permite avanzar presionando la tecla Enter
    def al_presionar_tecla(event):
        if event.key in ("enter", "return"):
            plt.close(fig)

    fig.canvas.mpl_connect("key_press_event", al_presionar_tecla)
    plt.show()

    return 10.0 ** log_gamma_actual[0]


# ==============================================================================
# 3. PROGRAMA PRINCIPAL SECUENCIAL: LENTA -> NORMAL -> RÁPIDA -> AJUSTE FINAL
# ==============================================================================
def main():
    archivos_ordenados = [
        "data-log/caminata_lenta.csv",
        "data-log/caminata_normal.csv",
        "data-log/caminata_rapida.csv",
    ]
    disponibles = [f for f in archivos_ordenados if os.path.exists(f)]
    if not disponibles:
        print("No se encontraron caminata_lenta.csv, caminata_normal.csv ni caminata_rapida.csv.")
        return

    resultados = []
    for idx, archivo in enumerate(disponibles, start=1):
        print(f"\n[{idx}/{len(disponibles)}] Analizando {archivo}...")
        datos = analizar_caminata(archivo)
        print(
            f"  -> f_human = {datos['f_human']:.3f} Hz | "
            f"Zancadas estimadas = {datos['n_zancadas']} | "
            f"Umbral inicial = 10^{datos['log_gamma_sug']:.2f} ({10**datos['log_gamma_sug']:,.0f})"
        )
        gamma_elegido = calibrar_un_archivo(datos, idx, len(disponibles))
        resultados.append(
            {
                "archivo": archivo,
                "f_human_hz": round(datos["f_human"], 4),
                "gamma_opt": round(gamma_elegido, 2),
                "log10_gamma": round(float(np.log10(gamma_elegido)), 3),
                "fs_hz": round(datos["fs"], 3),
                "g_ref": round(datos["g_ref"], 4),
                "var_a": datos["var_a"],
                "var_g": datos["var_g"],
            }
        )
        print(f"  -> Confirmado: f = {datos['f_human']:.3f} Hz  =>  gamma = {gamma_elegido:,.1f}")

    # Ordena de menor a mayor frecuencia para ajustar el polinomio gamma(f_human)
    resultados.sort(key=lambda r: r["f_human_hz"])
    xs = np.array([r["f_human_hz"] for r in resultados], dtype=np.float64)
    ys = np.array([r["gamma_opt"] for r in resultados], dtype=np.float64)

    grado = min(3, len(xs) - 1)
    coefs = np.polyfit(xs, ys, deg=grado) if grado >= 1 else np.array([ys[0]])
    coefs_abcd = np.pad(coefs, (4 - len(coefs), 0)).tolist()  # [a, b, c, d] para a*f^3 + b*f^2 + c*f + d

    salida = {
        "fs_hz": resultados[0]["fs_hz"],
        "g_ref": float(np.mean([r["g_ref"] for r in resultados])),
        "var_a": float(np.mean([r["var_a"] for r in resultados])),
        "var_g": float(np.mean([r["var_g"] for r in resultados])),
        "cubic_coeffs_abcd": {
            "a": coefs_abcd[0],
            "b": coefs_abcd[1],
            "c": coefs_abcd[2],
            "d": coefs_abcd[3],
        },
        "puntos": resultados,
    }
    with open("zupt_calib.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, indent=2)

    print("\n========================================================")
    print("CALIBRACIÓN COMPLETADA Y GUARDADA EN zupt_calib.json")
    print(json.dumps(salida, indent=2))
    print("========================================================")

    # Gráfico final de resumen con la curva ajustada gamma(f_human)
    if len(xs) >= 2:
        f_grid = np.linspace(max(0.35, xs.min() - 0.1), min(1.6, xs.max() + 0.1), 100)
        y_grid = np.maximum(np.polyval(coefs, f_grid), 10.0)

        plt.figure(figsize=(8, 4.8))
        plt.scatter(xs, ys, color="#2ca02c", s=90, zorder=5, label="Puntos calibrados")
        for r in resultados:
            plt.annotate(
                f"{r['archivo']}\n({r['f_human_hz']:.2f} Hz, {r['gamma_opt']:,.0f})",
                (r["f_human_hz"], r["gamma_opt"]),
                textcoords="offset points",
                xytext=(0, 10),
                ha="center",
                fontsize=9,
            )
        plt.plot(f_grid, y_grid, color="#1f77b4", lw=2, label=f"Ajuste polinómico (grado {grado})")
        plt.title("Curva Final Calibrada: Umbral ZUPT γ vs Frecuencia de Caminata f_human")
        plt.xlabel("Frecuencia de Caminata f_human [Hz]")
        plt.ylabel("Umbral GLRT γ")
        plt.grid(True, alpha=0.3)
        plt.legend()
        plt.tight_layout()
        plt.show()


if __name__ == "__main__":
    main()
