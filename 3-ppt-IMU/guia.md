# Guía Maestra de Presentación — Proyecto Final PES

> **Estado:** Borrador inicial para revisión e iteración.  
> **Objetivo:** Definir y consensuar el orden, el contenido de cada diapositiva, las figuras y la integración de multimedia antes de generar los archivos `.tex` modulares en `slides/`.

---

## 1. Metadatos y Configuración General

Completar antes de pasar a la etapa de generación de `main.tex`:

| Campo | Valor propuesto / Placeholder |
| :--- | :--- |
| **Título** | Seguimiento de Trayectoria Peatonal 3D mediante IMU (Madgwick + ZUPT Adaptativo) |
| **Título corto (pie de página)** | Navegación Inercial Peatonal 3D — PES |
| **Subtítulo** | Trabajo Práctico Final — Procesamiento Embebido de Señales (Etapas 1 y 2) |
| **Autores** | `[Completar Nombre(s) y Apellido(s)]` |
| **Institución / Cátedra** | UTN Facultad Regional Avellaneda — Dpto. de Ingeniería Electrónica |
| **Docentes** | Ing. Martín Enríquez – Ing. Axel Gómez |
| **Fecha** | `[Completar fecha de defensa]` |
| **Repositorio GitHub** | `[Completar URL del repositorio]` |
| **Clase LaTeX** | `UTNPPT.cls` (Beamer 16:9, tema Madrid/whale, logo `images/logo-universidad3.png`) |
| **Duración objetivo** | **~20–22 minutos** de exposición (< 25 min) + **Demostración en vivo** |

---

## 2. Arquitectura Modular de Archivos `.tex`

Cada bloque temático vivirá en un archivo independiente dentro de `slides/` e ingresará en `main.tex` mediante `\sectionframe` + `\input{slides/...}`:

```text
PES-ppt/
├── main.tex                          # Portada, Agenda, separadores de bloque, \input y Cierre
├── UTNPPT.cls                        # Clase Beamer institucional UTN FRA
├── guia.md                           # Este documento de planificación
├── slides/
│   ├── 00-problematica.tex           # Bloque 0: Problemática 3D y alcance PES (2 slides)
│   ├── 01-cuaterniones.tex           # Bloque 1: Representación con cuaterniones (2 slides)
│   ├── 02-filtros.tex                # Bloque 2: Fusión sensorial y filtro de Kalman (2 slides)
│   ├── 03-madgwick.tex               # Bloque 3: Filtro de Madgwick y Etapa 1 (3 slides)
│   ├── 04-error-acumulado.tex        # Bloque 4: Error acumulado y timelapses .mp4 (2 slides)
│   ├── 05-intro-zupt.tex             # Bloque 5: Introducción a ZUPT (2 slides)
│   ├── 06-zupt-detalle.tex           # Bloque 6: Algoritmo ZUPT adaptativo en detalle (3 slides)
│   ├── 07-calibracion.tex            # Bloque 7: Ejemplos de calibración (3 slides)
│   ├── 08-verificacion.tex           # Bloque 8: Verificación No Causal vs. Causal + Resumen Causal (5 slides)
│   └── 09-conclusiones.tex           # Bloque 9: Conclusiones, mejoras futuras y paso a demo (1–2 slides)
├── diagramas/                        # Diagramas TikZ modulares (si se decide dibujarlos)
├── images/                           # Capturas y gráficos existentes
└── videos/                           # (Sugerida) Carpeta para alojar los timelapses .mp4
```

---

## 3. Panorama General y Presupuesto de Tiempo

| Bloque | Archivo `.tex` | Diapositivas | Tiempo est. | Enfoque principal |
| :--- | :--- | :---: | :---: | :--- |
| **Inicio** | `main.tex` | 2 | 1,0 min | Portada + Agenda |
| **0. Problemática 3D** | `slides/00-problematica.tex` | 2 | 2,0 min | Contexto peatonal 3D, física de doble integración y arquitectura PES |
| **1. Cuaterniones** | `slides/01-cuaterniones.tex` | 2 | 2,0 min | Por qué no Euler (*gimbal lock*) y álgebra esencial de cuaterniones |
| **2. Filtros existentes** | `slides/02-filtros.tex` | 2 | 2,0 min | Fusión IMU y desventajas del Filtro de Kalman (EKF) en embebidos |
| **3. Filtro de Madgwick** | `slides/03-madgwick.tex` | 3 | 2,5 min | Justificación, descenso de gradiente + fusión e implementación Etapa 1 |
| **4. Error acumulado** | `slides/04-error-acumulado.tex` | 2 | 2,5 min | Deriva por doble integración + **Timelapses `.mp4`** |
| **5. Introducción ZUPT** | `slides/05-intro-zupt.tex` | 2 | 1,5 min | Ciclo de marcha peatonal y concepto de reinicio de velocidad ($\mathbf{v}=0$) |
| **6. ZUPT en detalle** | `slides/06-zupt-detalle.tex` | 3 | 3,0 min | Umbral fijo vs. AWGF-ZVD (FFT deslizante), GLRT $T(k)$ y modo causal |
| **7. Calibración** | `slides/07-calibracion.tex` | 3 | 2,0 min | 3 regímenes de caminata + ajuste polinómico de curva $\gamma(f_{\text{human}})$ |
| **8. Verificación** | `slides/08-verificacion.tex` | 5 | 4,0 min | 4 comparativas en paralelo (No Causal vs. Causal) + 1 cierre consolidado Causal |
| **9. Cierre y Demo** | `slides/09-conclusiones.tex` + `main.tex` | 2 | 1,5 min | Conclusiones, mejoras futuras, referencias y paso a **Demo en vivo** |
| **Total** | **10 bloques + `main.tex`** | **28** *(24 de contenido)* | **~24,0 min** *(objetivo 20–22 min)* | **Margen libre para Demo en vivo y preguntas** |

> **Nota de ritmo:** Para mantenerse cómodamente debajo de los 25 minutos, las diapositivas priorizarán **esquemas visuales, gráficos grandes y 3–5 viñetas cortas**, evitando bloques largos de texto. Los `\sectionframe` opcionales pueden agruparse en 3 grandes actos (Acto I: Orientación y Madgwick; Acto II: Deriva y ZUPT; Acto III: Calibración, Verificación y Demo) para no agregar pausas innecesarias entre bloques cortos.

---

## 4. Guion Detallado Bloque por Bloque

### Inicio (`main.tex`)
- **Slide I.1 — Portada (`\titleframe`)**: Título, subtítulo, autores, cátedra PES (UTN FRA), logo `images/logo-universidad3.png` y fecha.
- **Slide I.2 — Agenda**: Vista en 2 columnas:
  - *Columna izquierda (Etapa 1 — Orientación):* Problemática 3D, Cuaterniones, Filtros existentes, Filtro de Madgwick, Error acumulado y timelapses.
  - *Columna derecha (Etapa 2 — Navegación 3D):* Introducción a ZUPT, Algoritmo ZUPT adaptativo, Calibración, Verificación (No Causal vs. Causal), Conclusiones y Demo en vivo.

---

### Bloque 0 — Problemática Principal y Alcance del Proyecto (`slides/00-problematica.tex`)

- **Slide 0.1 — El desafío de mapear movimiento humano en 3D**
  - **Objetivo:** Plantear el problema central de localización peatonal sin referencias externas.
  - **Puntos clave:**
    - Limitación de GNSS en interiores/subsuelos y alto costo de infraestructura preinstalada (UWB, Wi-Fi, cámaras ópticas).
    - Alternativa autónoma: **IMU (acelerómetro + giroscopio triaxial)** montada en el pie del usuario.
    - Problema físico central: medir orientación 3D en tiempo real para proyectar la aceleración al marco global, descontar la gravedad $\mathbf{g}$ e integrar dos veces hasta posición.
  - **Recurso visual:** Diagrama conceptual breve (TikZ o esquema de ejes cuerpo vs. marco global).

- **Slide 0.2 — Arquitectura del sistema y alcance del TP (Etapas 1 y 2)**
  - **Objetivo:** Conectar la problemática con los requisitos de PES y mostrar el pipeline hardware/software.
  - **Puntos clave:**
    - **Etapa 1 (Embebido — Orientación):** Sensor **MPU6050** + microcontrolador **ESP32-C3** ejecutando el filtro de Madgwick $\rightarrow$ transmisión de cuaterniones a PC y visualización de orientación.
    - **Etapa 2 (Procesamiento 3D — Posición):** Algoritmo **ZUPT adaptativo** en Python $\rightarrow$ compensación de velocidad en apoyos y reconstrucción de trayectoria 3D.
  - **Recurso visual:** Diagrama en bloques end-to-end en TikZ (`diagramas/arquitectura-sistema.tex`): `MPU6050` $\rightarrow$ `ESP32-C3 (Madgwick)` $\rightarrow$ `PC / Python (FFT + GLRT + ZUPT)` $\rightarrow$ `Trayectoria 3D`.

---

### Bloque 1 — Los Cuaterniones (`slides/01-cuaterniones.tex`)

- **Slide 1.1 — ¿Por qué cuaterniones y no ángulos de Euler?**
  - **Objetivo:** Justificar la representación matemática elegida para orientación 3D.
  - **Puntos clave:**
    - Ángulos de Euler ($\psi, \theta, \phi$): intuitivos, pero presentan singularidades (**bloqueo de cardán / *gimbal lock***) cuando el cabeceo se acerca a $\pm 90^\circ$ y requieren múltiples funciones trigonométricas costosas.
    - **Cuaterniones unitarios**: número hipercomplejo 4D sin singularidades, compacto (4 escalares), ideal para composición suave de rotaciones y bajo costo en MCU.
  - **Recurso visual:** Esquema comparativo compacto (Euler vs. Cuaternión unitario / representación eje-ángulo $\theta$ alrededor de $\hat{\mathbf{r}}$).

- **Slide 1.2 — Álgebra esencial de cuaterniones para IMU**
  - **Objetivo:** Introducir solo las 4 operaciones que luego usa el filtro de Madgwick y la rotación de aceleraciones.
  - **Puntos clave / Ecuaciones:**
    - Definición eje-ángulo unitario: ${}^A_B\hat{\mathbf{q}} = \left[\cos\tfrac{\theta}{2},\; -r_x\sin\tfrac{\theta}{2},\; -r_y\sin\tfrac{\theta}{2},\; -r_z\sin\tfrac{\theta}{2}\right]$.
    - Conjugado (inversión de marco): $\hat{\mathbf{q}}^* = [q_1, -q_2, -q_3, -q_4]$.
    - Producto de Hamilton ($\otimes$, no conmutativo) para componer rotaciones.
    - Rotación de un vector 3D (clave para llevar $\mathbf{a}$ del sensor al mundo): ${}^B\mathbf{v} = {}^A_B\hat{\mathbf{q}} \otimes {}^A\mathbf{v} \otimes {}^A_B\hat{\mathbf{q}}^*$.
  - **Recurso visual:** Caja visual destacando el rol de cada ecuación en el pipeline.

---

### Bloque 2 — Filtros de Orientación Existentes (`slides/02-filtros.tex`)

- **Slide 2.1 — La necesidad de fusión sensorial en una IMU**
  - **Objetivo:** Explicar por qué ningún sensor individual alcanza por sí solo.
  - **Puntos clave:**
    - **Giroscopio ($\boldsymbol{\omega}$):** buena respuesta dinámica a corto plazo, pero al integrar la velocidad angular acumula **deriva (*drift*)** por *bias* y ruido.
    - **Acelerómetro ($\mathbf{a}$):** brinda referencia absoluta respecto a la gravedad a largo plazo, pero es corrompido por aceleraciones lineales del movimiento.
    - **Fusión sensorial:** combinar la dinámica limpia del giroscopio con la referencia gravitatoria del acelerómetro (y opcionalmente magnetómetro en sistemas MARG).
  - **Recurso visual:** Tabla o esquema de 2 columnas (Fortalezas / Debilidades de Gyro vs. Accel).

- **Slide 2.2 — Filtro de Kalman (EKF) y alternativas: sus desventajas principales**
  - **Objetivo:** Fundamentar por qué se descartó un EKF para el sistema embebido (siguiendo Madgwick 2010).
  - **Puntos clave:**
    - **Kalman / EKF** (estándar comercial: Xsens, VectorNav, etc.): alta precisión, pero:
      1. **Alta carga computacional:** vectores de estado grandes, operaciones matriciales y linealización (Jacobianos) en cada paso.
      2. **Altas frecuencias de muestreo requeridas:** la regresión lineal exige $f_s$ muy superior al ancho de banda humano (ej. \qty{512}{\hertz} a \qty{30}{\kilo\hertz} en sistemas comerciales).
      3. **Implementación y sintonización complejas:** ajuste delicado de matrices de covarianza ($P, Q, R$).
    - **Alternativas más livianas:** filtros fijos/difusos (limitados a ciertas dinámicas) y filtro complementario de Mahony (eficiente, base inspiradora para enfoques de bajo costo).
  - **Recurso visual:** Tabla comparativa cualitativa (`EKF` vs. `Complementario/Mahony` vs. `Madgwick` — anticipando el Bloque 3).

---

### Bloque 3 — Por qué se eligió el Filtro de Madgwick (`slides/03-madgwick.tex`)

- **Slide 3.1 — Ventajas decisivas del Filtro de Madgwick**
  - **Objetivo:** Presentar los argumentos cuantitativos que justifican su elección en el ESP32-C3.
  - **Puntos clave:**
    - **Muy bajo costo computacional:** solo **109 operaciones escalares** por actualización en modo IMU (277 en MARG) $\Rightarrow$ ideal para microcontroladores de recursos limitados.
    - **Eficaz a bajas frecuencias de muestreo:** mantiene buen desempeño incluso desde \qty{10}{\hertz}.
    - **Sintonización simple:** **1 único parámetro físico ajustable ($\beta$)** vinculado al error medio cero del giroscopio.
    - **Alta precisión comprobada:** error RMS $< 0.6^\circ$ estático y $< 0.8^\circ$ dinámico (comparable o superior a un Kalman comercial según el reporte de Madgwick).
  - **Recurso visual:** Tarjetas destacadas con los 4 indicadores clave (109 ops / baja $f_s$ / 1 parámetro $\beta$ / $<0.8^\circ$ RMS).

- **Slide 3.2 — Principio de funcionamiento del filtro (IMU)**
  - **Objetivo:** Explicar intuitivamente cómo fusiona giroscopio y acelerómetro mediante descenso de gradiente.
  - **Puntos clave:**
    - Predicción de tasa de cambio desde el giroscopio: $\dot{\mathbf{q}}_{\omega,t} = \frac{1}{2}\hat{\mathbf{q}}_{\text{est},t-1} \otimes \boldsymbol{\omega}_t$.
    - Corrección desde el acelerómetro: una sola iteración de **descenso de gradiente** analítico ($\nabla f / \|\nabla f\|$) que alinea la gravedad estimada con la medida.
    - Fusión ponderada por $\beta$: $\dot{\mathbf{q}}_{\text{est},t} = \dot{\mathbf{q}}_{\omega,t} - \beta \frac{\nabla f}{\|\nabla f\|}$, seguida de integración y normalización.
  - **Recurso visual:** `images/filtro-madgwick.jpeg` (diagrama en bloques oficial de la implementación IMU).

- **Slide 3.3 — Implementación Embebida (Etapa 1)**
  - **Objetivo:** Mostrar la materialización de la Etapa 1 antes de pasar al problema de posición.
  - **Puntos clave:**
    - Lectura de acelerómetro y giroscopio desde **MPU6050** por I2C en **ESP32-C3**.
    - Cómputo embebido del filtro de Madgwick en tiempo real y envío de cuaterniones a PC.
    - Resultado de Etapa 1: reconstrucción precisa de **orientación 3D** del sensor, pero sin estimación de desplazamiento espacial.
  - **Recurso visual:** `[Opcional: foto del montaje en el pie o captura de la visualización de orientación de Etapa 1, o mini-esquema de flujo]`.

---

### Bloque 4 — Error Acumulado y Muestra de Timelapses (`slides/04-error-acumulado.tex`)

- **Slide 4.1 — De orientación a posición 3D: el problema de la doble integración**
  - **Objetivo:** Explicar por qué Madgwick solo no alcanza para reconstruir trayectorias.
  - **Puntos clave:**
    - Pipeline cinemático:
      1. Rotar aceleración al marco global y restar gravedad: $\mathbf{a}_{\text{lin}} = \mathbf{q}\mathbf{a}_S\mathbf{q}^* - \mathbf{g}$.
      2. Primera integración $\Rightarrow$ velocidad: $\mathbf{v}_k = \mathbf{v}_{k-1} + \mathbf{a}_{\text{lin}}\Delta t$.
      3. Segunda integración $\Rightarrow$ posición: $\mathbf{p}_k = \mathbf{p}_{k-1} + \mathbf{v}_{k-1}\Delta t$.
    - **Efecto amplificador del error:** un error de inclinación pequeño ($\delta\theta$) inyecta una componente espuria de gravedad ($g\sin\delta\theta$) que, junto al *bias* y ruido de una IMU de bajo costo, crece **linealmente en velocidad** y **cuadráticamente (o cúbicamente por drift angular) en posición**.
    - Resultado práctico: la posición diverge decenas de metros en apenas segundos (en nuestros ensayos: **48–60 m** de deriva en una vuelta rectangular).
  - **Recurso visual:** Ecuaciones limpias + gráfico esquemático de crecimiento $\propto t^2 / t^3$ de la deriva.

- **Slide 4.2 — Evidencia Experimental: Timelapses del Error Acumulado**
  - **Objetivo:** Mostrar visualmente la deriva sin compensación (punto clave de `CONTEXT.md`).
  - **Puntos clave:**
    - Observación directa del comportamiento real al integrar la aceleración sin corrección de velocidad.
    - Transición natural hacia la pregunta: *¿cómo acotamos el crecimiento del error sin agregar GPS ni sensores externos?*
  - **Recurso visual / Multimedia:** **Integración de timelapse(s) `.mp4`** (ver Sección 5 sobre cómo embeber/vincular `.mp4` en Beamer).  
    - *Pendiente a definir:* nombre exacto del/los archivo(s) `.mp4` y fotograma de portada (poster) a guardar en `videos/` e `images/`.

---

### Bloque 5 — Introducción al Algoritmo ZUPT (`slides/05-intro-zupt.tex`)

- **Slide 5.1 — Biomecánica de la marcha peatonal con sensor en el pie**
  - **Objetivo:** Aprovechar una restricción física del cuerpo humano como "sensor virtual".
  - **Puntos clave:**
    - Al montar la IMU en el calzado, cada ciclo de marcha posee 4 fases bien diferenciadas (Wang et al., 2024):
      - **S1:** impacto de talón hasta apoyo total ($\omega_y < 0$).
      - **Intervalo de velocidad cero (ZVI / apoyo plano):** el pie permanece momentáneamente quieto sobre el suelo ($\|\boldsymbol{\omega}\| \approx 0$, $\|\mathbf{a}\| \approx g$).
      - **S2:** despegue del talón hasta abandonar el suelo.
      - **S3:** fase de balanceo (*swing*) hacia adelante ($\omega_y > 0$).
  - **Recurso visual:** Diagrama limpio del ciclo de marcha (o esquema de las 4 fases S1 – ZVI – S2 – S3 sobre la señal de giroscopio/acelerómetro).

- **Slide 5.2 — ¿Qué es ZUPT (*Zero Velocity Update*)?**
  - **Objetivo:** Presentar la idea central y su impacto sobre la acumulación de error.
  - **Puntos clave:**
    - Durante cada **intervalo de velocidad cero (ZVI)** detectado, sabemos físicamente que $\mathbf{v}_{\text{real}} = \mathbf{0}$.
    - **Acción de ZUPT:** reiniciar/corregir la velocidad estimada a cero en cada apoyo del pie.
    - **Consecuencia fundamental:** la integración de velocidad deja de acumular error a lo largo de todo el recorrido y solo acumula error durante la fracción de segundo de **un único paso** (cambiando deriva cuadrática ilimitada por crecimiento acotado paso a paso).
  - **Recurso visual:** Comparación conceptual (velocidad sin ZUPT derivando continuamente vs. velocidad con ZUPT reseteada a 0 en cada pisada).

---

### Bloque 6 — Funcionamiento Detallado de ZUPT Adaptativo (`slides/06-zupt-detalle.tex`)

- **Slide 6.1 — El problema del umbral fijo al variar la velocidad de marcha**
  - **Objetivo:** Justificar por qué no basta un detector ZUPT clásico con umbral constante.
  - **Puntos clave:**
    - Los detectores tradicionales comparan la energía inercial contra un umbral fijo $\gamma$.
    - Si el usuario camina más lento, más rápido o cambia de ritmo, un umbral fijo falla: produce **falsos positivos** durante el balanceo o **pérdida de apoyos** (no resetea la velocidad).
  - **Recurso visual:** `images/detection-error-zupt.jpeg` (casos reales de detección incorrecta con umbral fijo, Fig. 1 de Wang et al., 2024).

- **Slide 6.2 — Arquitectura AWGF-ZVD y extracción de frecuencia de marcha (FFT)**
  - **Objetivo:** Explicar cómo el algoritmo adapta el umbral a la cadencia real del usuario.
  - **Puntos clave:**
    - **Flujo del algoritmo:** señal del giroscopio $\rightarrow$ análisis espectral por ventana deslizante (**FFT** de la norma $\|\boldsymbol{\omega}\| = \sqrt{\omega_x^2+\omega_y^2+\omega_z^2}$) $\rightarrow$ extracción de la frecuencia fundamental de marcha $f_{\text{human}}(t)$.
    - A partir de $f_{\text{human}}(t)$ se evalúa una curva calibrada que determina dinámicamente el umbral óptimo $\gamma(f_{\text{human}})$.
    - Ventajas frente a métodos de *Machine Learning* o SPWVD: liviano computacionalmente, sin datasets masivos y adaptable a distintos ritmos.
  - **Recurso visual:** `images/IMU-workflow.jpeg` (flujo general: Acelerómetro + Giroscopio $\rightarrow$ GLRT + Análisis de Frecuencia de Marcha $\rightarrow$ Umbrales $\rightarrow$ Detección ZVI $\rightarrow$ Navegación).

- **Slide 6.3 — Estadístico GLRT $T(k)$, compensación y transición a modo Causal**
  - **Objetivo:** Detallar el criterio matemático de detección y explicar por qué reduce el error del filtro + diferencia No Causal vs. Causal.
  - **Puntos clave:**
    - **Estadístico GLRT** sobre ventana $w$ combinando varianza de aceleración respecto a $g$ y energía angular:
      $$T(k) = \frac{1}{w}\sum_{j} \left[ \frac{1}{\sigma_a^2}\left\|\mathbf{a}_j - g\frac{\bar{\mathbf{a}}_k}{\|\bar{\mathbf{a}}_k\|}\right\|^2 + \frac{1}{\sigma_\omega^2}\|\boldsymbol{\omega}_j\|^2 \right]$$
      *(puede incluirse en LaTeX nativo o mediante `images/GLRT.jpeg`)*.
    - **Regla de decisión:** si $T(k) \le \gamma_k$ $\Rightarrow$ hipótesis $H_1$ (apoyo / velocidad cero $\rightarrow$ resetear $\mathbf{v}=\mathbf{0}$); si $T(k) > \gamma_k$ $\Rightarrow$ $H_0$ (pie en movimiento).
    - **Por qué compensa el error del filtro:** al forzar $\mathbf{v}=\mathbf{0}$ en cada núcleo de apoyo (donde los errores residuales de inclinación de Madgwick habrían generado velocidad falsa), se impide que ese sesgo se integre a lo largo de múltiples pasos.
    - **No Causal (offline) vs. Causal (tiempo real):** la ventana centrada usa muestras futuras (solo posprocesamiento), mientras que la **FFT y ventana causal** usan únicamente muestras pasadas, habilitando ejecución en tiempo real (Etapa 2).

---

### Bloque 7 — Ejemplos de Calibración (`slides/07-calibracion.tex`)

- **Slide 7.1 — Calibración interactiva: Caminata Lenta y Normal**
  - **Objetivo:** Mostrar la herramienta de calibración en Python sobre los dos primeros regímenes.
  - **Puntos clave:**
    - **Paso 1/3 — Caminata lenta (`caminata_lenta.csv`):** $f_{\text{human}} = \qty{0.619}{\hertz}$ (74 pasos/min) $\rightarrow$ umbral $\log_{10}(\gamma) = 4.60$ ($\gamma = 39\,811$), 26 apoyos detectados.
    - **Paso 2/3 — Caminata normal (`caminata_normal.csv`):** $f_{\text{human}} = \qty{0.774}{\hertz}$ (93 pasos/min) $\rightarrow$ umbral $\log_{10}(\gamma) = 5.00$ ($\gamma = 100\,000$), 19 apoyos detectados.
  - **Recurso visual:** `images/calibracion/Calibrar_ZUPT_Lenta.png` y `images/calibracion/Calibrar_ZUPT_Normal.png` (en 2 filas o 2 columnas amplias).

- **Slide 7.2 — Calibración interactiva: Caminata Rápida y resumen de parámetros**
  - **Objetivo:** Completar el tercer punto de calibración y sintetizar la dependencia física $\gamma$ vs. $f_{\text{human}}$.
  - **Puntos clave:**
    - **Paso 3/3 — Caminata rápida (`caminata_rapida.csv`):** $f_{\text{human}} = \qty{0.960}{\hertz}$ (115 pasos/min) $\rightarrow$ umbral $\log_{10}(\gamma) = 5.40$ ($\gamma = 251\,189$), 16 apoyos detectados.
    - A mayor velocidad de caminata, los apoyos son más breves y ruidosos $\Rightarrow$ el umbral $\gamma$ debe crecer progresivamente para no perder pisadas.
  - **Recurso visual:** `images/calibracion/Calibrar_ZUPT_Rapida.png` + tabla compacta con los 3 puntos calibrados.

- **Slide 7.3 — Curva final calibrada $\gamma(f_{\text{human}})$**
  - **Objetivo:** Mostrar el modelo continuo que alimenta el detector adaptativo.
  - **Puntos clave:**
    - Ajuste polinómico de **grado 2** sobre los 3 puntos calibrados: $(0.62\text{ Hz},\; 39\,811)$, $(0.77\text{ Hz},\; 100\,000)$ y $(0.96\text{ Hz},\; 251\,189)$.
    - Permite adaptar automáticamente $\gamma_k$ ante aceleraciones o desaceleraciones durante un recorrido real sin recalibrar.
  - **Recurso visual:** `images/calibracion/Calibrar_ZUPT_Umbral.png` (a ancho casi completo).

---

### Bloque 8 — Ejemplos de Verificación: No Causal vs. Causal (`slides/08-verificacion.tex`)

> **Diseño acordado:** 4 diapositivas en paralelo (No Causal a la izquierda vs. Causal a la derecha) sobre el mismo ensayo cerrado (`caminata_rectangular.csv`) para comparar rendimientos directamente, cerrando con 1 diapositiva consolidada que agrupa la **opción Causal** (mejor rendimiento y apta para tiempo real).

- **Slide 8.1 — Seguimiento dinámico de $f_{\text{human}}(t)$ y umbral adaptativo (Paralelo)**
  - **Objetivo:** Contrastar la adaptación del umbral en posprocesamiento vs. en tiempo real causal.
  - **Comparación:** Ambos detectan fielmente el cambio de ritmo (aumento a $\sim \qty{1.0}{\hertz}$ entre $t = 32$ y $40\text{ s}$) y elevan $\log_{10}(\gamma(f))$ automáticamente; el detector causal logra capturar 41 pisadas limpias frente a 39 en el no causal.
  - **Recursos visuales (lado a lado):**
    - Izquierda (No Causal): `images/verificacion-no-causal/Verificación_ZUPT_FFT_Umbral .png` *(ver nota técnica de nombre en Sección 6)*.
    - Derecha (Causal): `images/verificacion-causal/ZUPT_Causal_FFT_Umbral.png`.

- **Slide 8.2 — Impacto de ZUPT: Trayectoria Sin ZUPT vs. Con ZUPT (Paralelo)**
  - **Objetivo:** Mostrar el salto drástico en precisión al incorporar ZUPT en ambos enfoques.
  - **Comparación:**
    - **No Causal:** deriva Sin ZUPT = **\qty{48.3}{\meter}** $\rightarrow$ Con ZUPT = **\qty{0.31}{\meter}** (reducción del **99,4%**).
    - **Causal:** deriva Sin ZUPT = **\qty{60.7}{\meter}** $\rightarrow$ Con ZUPT = **\qty{0.29}{\meter}** (reducción del **99,5%**).
  - **Recursos visuales (lado a lado):**
    - Izquierda: `images/verificacion-no-causal/Verificación_ZUPT_Recorrido.png`.
    - Derecha: `images/verificacion-causal/ZUPT_Causal_Recorrido.png`.

- **Slide 8.3 — Detalle de pisadas y longitud de paso en plano X-Y (Paralelo)**
  - **Objetivo:** Validar la consistencia geométrica del recorrido rectangular y de las zancadas estimadas.
  - **Comparación:** Ambos reconstruyen la geometría cerrada del rectángulo con longitudes de paso realistas ($\sim 0.8\text{–}1.3\text{ m}$); el enfoque causal ofrece un cierre aún más preciso (\qty{0.29}{\meter} vs. \qty{0.31}{\meter}) y mayor regularidad en los giros.
  - **Recursos visuales (lado a lado):**
    - Izquierda: `images/verificacion-no-causal/Verificación_ZUPT_Pasos.png` (39 pisadas).
    - Derecha: `images/verificacion-causal/ZUPT_Causal_Pasos.png` (41 pisadas).

- **Slide 8.4 — Estabilidad vertical ($\Delta Z$) y reconstrucción 3D (Paralelo)**
  - **Objetivo:** Evidenciar la principal mejora del enfoque causal: la contención de la deriva en el eje vertical.
  - **Comparación:**
    - **No Causal:** caída vertical acumulada $\Delta Z = \qty{-0.31}{\meter}$ en suelo plano.
    - **Causal:** estabilidad casi plana con $\Delta Z = \qty{-0.10}{\meter}$ (**reducción de 3× en error vertical**).
  - **Recursos visuales (lado a lado):**
    - Izquierda: `images/verificacion-no-causal/Verificación_ZUPT_Altura.png` (o `Verificación_ZUPT_3D.png`).
    - Derecha: `images/verificacion-causal/ZUPT_Causal_Altura.png` (o `ZUPT_Causal_3D.png`).

- **Slide 8.5 — Síntesis Consolidada: Enfoque ZUPT Causal (Mejor Rendimiento)**
  - **Objetivo:** Agrupar visual y cuantitativamente los resultados de la versión seleccionada (**Causal**) como cierre del bloque experimental.
  - **Contenido:**
    - Composición visual consolidada de la solución causal: **Trayectoria 3D** (`ZUPT_Causal_3D.png`) + **Perfil de altura** (`ZUPT_Causal_Altura.png`) / **Pasos XY** (`ZUPT_Causal_Pasos.png`).
    - **Tabla comparativa final:**

      | Métrica (`caminata_rectangular.csv`) | Sin ZUPT | ZUPT No Causal | **ZUPT Causal (Elegido)** |
      | :--- | :---: | :---: | :---: |
      | **Pisadas detectadas** | — | 39 | **41** |
      | **Error de cierre XY** | \qty{48.3}{\meter} / \qty{60.7}{\meter} | \qty{0.31}{\meter} | **\qty{0.29}{\meter}** |
      | **Deriva vertical ($\Delta Z$)** | Divergente | \qty{-0.31}{\meter} | **\qty{-0.10}{\meter}** |
      | **Apto para tiempo real** | Sí (inusable) | No (offline) | **Sí (causal)** |

---

### Bloque 9 — Conclusiones, Mejoras Futuras y Cierre (`slides/09-conclusiones.tex` + `main.tex`)

- **Slide 9.1 — Conclusiones, posibles mejoras y paso a la Demo en Vivo**
  - **Objetivo:** Cerrar la parte teórica-experimental cumpliendo los lineamientos de PES y dar pie a la demostración.
  - **Puntos clave:**
    - **Logros:** fusión sensorial embebida eficiente (Madgwick en ESP32-C3 + MPU6050) + algoritmo ZUPT adaptativo causal en Python que reduce la deriva en **>99%** (cierre de \qty{0.29}{\meter} en XY y \qty{-0.10}{\meter} en Z).
    - **Posibles mejoras futuras:**
      - Incorporar magnetómetro (MARG) o restricciones heurísticas (*HDR*) para mitigar deriva residual en rumbo (*yaw*) en recorridos muy largos.
      - Portar el detector ZUPT causal directamente al microcontrolador para autonomía total.
      - Integrar un EKF de estados de error (solo durante el ZVI) para corregir también sesgos de acelerómetro/giroscopio.
    - **Referencias principales (APA):** Madgwick (2010) y Wang et al. (2024).
    - **Transición:** *"A continuación: demostración en vivo del sistema."*

- **Slide 9.2 — Cierre (`\closingframe` en `main.tex`)**
  - Mensaje de agradecimiento, espacio para preguntas, autores, cátedra PES (UTN FRA) y enlace al repositorio GitHub.

---

## 5. Integración de Videos `.mp4` (Timelapse) en Beamer

En LaTeX Beamer **sí es posible** integrar un `.mp4` en el Bloque 4, pero el comportamiento depende del visor PDF utilizado durante la presentación. **No usar `media9`** (dependía de Flash, obsoleto). Las opciones viables ordenadas por confiabilidad son:

1. **Opción recomendada — Enlace clicable sobre fotograma (*poster*) con `hyperref` + compatible con `pdfpc`:**
   - Se coloca en la diapositiva una imagen fija (fotograma clave del timelapse) envuelta en `\href{run:videos/timelapse.mp4}{...}`.
   - **En `pdfpc` (presentador para Linux/macOS):** reproduce el `.mp4` **embebido directamente dentro de la diapositiva** (incluso con `?autostart&loop`).
   - **En Evince / Okular / Adobe / Foxit:** al hacer clic sobre el fotograma, abre el video instantáneamente en el reproductor del sistema (ej. VLC).
   - **Ventaja:** el PDF queda liviano, nunca falla al compilar y siempre se ve bien incluso si se comparte el PDF sin el archivo de video.
2. **Opción alternativa — Paquete `multimedia` de Beamer (`\movie`):**
   - Reproduce embebido en **Okular** y **pdfpc**, pero **no** funciona embebido en navegadores (Chrome/Edge/Firefox) ni en Adobe Reader moderno sin configuración extra.
3. **Opción 100% embebida sin archivo externo — Paquete `animate` (secuencia de PNGs):**
   - Se convierte el timelapse a fotogramas con `ffmpeg` y se incrusta con `\animategraphics`. Solo es recomendable para clips muy breves (pocos segundos, baja tasa de fps) y funciona principalmente en **Adobe Reader / Okular** (aumenta mucho el peso del PDF).
4. **Respaldo de seguridad para la defensa:** independientemente de usar la Opción 1, tener la carpeta `videos/` junto a `main.pdf` y VLC listo en segundo plano garantiza cero imprevistos frente al proyector.

---

## 6. Notas Técnicas y Checklist Antes de Generar los `.tex`

### Observaciones de archivos actuales
- [ ] **Nombre de archivo con tilde y espacio final:** en `images/verificacion-no-causal/` existe `Verificación_ZUPT_FFT_Umbral .png` (con tilde en `ó` y un espacio antes de `.png`) y los demás archivos tienen `Verificación_...`. Para evitar problemas en `pdflatex`, se recomienda renombrar los archivos de esa carpeta a nombres ASCII sin espacios (ej. `ZUPT_NoCausal_FFT_Umbral.png`, etc.) antes de generar `slides/08-verificacion.tex`.
- [ ] **Archivo `.mp4` del Bloque 4:** copiar el/los timelapse(s) en `videos/` y generar un fotograma de vista previa en `images/` (se puede extraer automáticamente con `ffmpeg`).

### Checklist de aprobación de `guia.md`
- [ ] Confirmar/ajustar metadatos de portada y cierre (Sección 1).
- [ ] Confirmar si se desean separadores `\sectionframe` por cada bloque o agrupados en 3 grandes actos (para agilizar el ritmo).
- [ ] Confirmar qué diagramas dibujar en **TikZ** (`00-problematica`, `05-intro-zupt`) vs. usar las imágenes ya presentes en `images/`.
- [ ] Confirmar en Slide 8.4 si comparar **Altura** o **3D** (o ambos en grilla 2×2), sabiendo que en Slide 8.5 se agrupan las vistas de la opción **Causal**.
- [ ] Dar el visto bueno final a `guia.md` para pasar a generar `main.tex` y los bloques `slides/00-*.tex` a `slides/09-*.tex`.
