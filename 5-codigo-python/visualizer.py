import serial                       # Lectura del puerto serie (pyserial)
import re                           # Expresiones regulares para extraer el cuaternión del texto
import math                         # Funciones matemáticas (sqrt, atan2, asin...)
from vpython import (               # Gráficos 3D que se muestran en el navegador
    canvas, vertex, triangle, compound, label, arrow, wtext,
    vector, color, rate
)

# ============================== CONFIGURACIÓN ==============================

SERIAL_PORT = '/dev/ttyACM0'                        # Puerto serie del ESP32-S3
BAUD_RATE = 460800

MODEL_OBJ = "assets/MPU6050.obj"                           # Modelo 3D de la placa
MODEL_MTL = "assets/MPU6050.mtl"                           # Materiales del modelo
MODEL_SCALE = 0.1                                   # Escala del modelo 3D

CANVAS_WIDTH = None                                 # Ancho según pantalla
CANVAS_HEIGHT = None                                # Altura según pantalla
CANVAS_ASPECT = 16 / 10                             # Relación de aspecto del gráfico
SCREEN_W_FRACTION = 0.85                            # Porcentaje máximo del ancho de pantalla que ocupa el gráfico
SCREEN_H_FRACTION = 0.65                            # Porcentaje máximo del alto de pantalla que ocupa el gráfico
FALLBACK_SIZE = (1000, 625)                         # Tamaño si no se puede detectar la pantalla

PAGE_BG = "#E4E8EF"                               # Color base de la página
CANVAS_BG = "#F3F5F9"                             # Color de fondo del gráfico 3D
READOUT_EVERY = 1                                   # Actualiza el texto cada frame     

# ============================== FUNCIONES ==============================
def get_canvas_size():
    """Devuelve (ancho, alto) del gráfico adaptado a la resolución de la pantalla."""
    # Si el tamaño se fijó a mano arriba, se respeta tal cual
    if CANVAS_WIDTH and CANVAS_HEIGHT:
        return int(CANVAS_WIDTH), int(CANVAS_HEIGHT)
    try:
        import tkinter                              # Se utiliza tkinter para detectar la resolución de pantalla
        root = tkinter.Tk()                         
        root.withdraw()                             # No muestra la pantalla
        screen_w = root.winfo_screenwidth()         # Ancho de pantalla en píxeles
        screen_h = root.winfo_screenheight()        # Alto de pantalla en píxeles
        root.destroy()                              # Se cierra la ventana temporal
    except Exception:
        return FALLBACK_SIZE                        # Sin tkinter o sin entorno gráfico

    width = int(min(screen_w * SCREEN_W_FRACTION, screen_h * SCREEN_H_FRACTION * CANVAS_ASPECT))
    height = int(width / CANVAS_ASPECT)
    return width, height

def load_obj_with_mtl(obj_path, mtl_path, scale=0.1, min_area=1e-6):
    """Carga un modelo .obj con sus colores .mtl y lo convierte en un objeto 3D de VPython."""
    materials = {}                                  # Diccionario nombre_material -> color (r, g, b)
    current_mat = None                              # Material que se está leyendo en el .mtl

    # --- Lectura del archivo de materiales (.mtl) ---
    with open(mtl_path, "r") as f:
        for line in f:
            parts = line.strip().split()            # Separar la línea en palabras
            if not parts:
                continue                            # Saltar líneas vacías
            if parts[0] == "newmtl":                # Comienza un material nuevo
                current_mat = parts[1]
            elif parts[0] == "Kd" and current_mat:  # Kd = color difuso del material
                materials[current_mat] = (float(parts[1]), float(parts[2]), float(parts[3]))

    verts = []                                      # Vértices ya transformados y escalados: tuplas (x, y, z)
    tris = []                                       # Triángulos de VPython que forman el modelo
    active_color = vector(0.7, 0.7, 0.7)            # Color
    skipped = 0                                     # Contador de triángulos descartados por ser casi nulos

    # --- Lectura del archivo de geometría (.obj) ---
    with open(obj_path, "r") as f:
        for line in f:
            parts = line.split()
            if not parts:
                continue
            tag = parts[0]                          # Primera palabra: tipo de línea (v, usemtl, f...)
            if tag == "v":                          # Vértice: se escala y se invierte Z para ajustar los ejes
                x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                verts.append((x * scale, y * scale, -z * scale))
            elif tag == "usemtl":                   # Cambio de material: a partir de acá se usa ese color
                m = materials.get(parts[1])
                if m:
                    active_color = vector(*m)
            elif tag == "f":                        # Cara (polígono): se parte en triángulos
                idx = [int(p.split("/")[0]) - 1 for p in parts[1:]]     # Índices de vértices (el .obj cuenta desde 1)
                for i in range(1, len(idx) - 1):                        # Triangulación en abanico
                    a, b, c = verts[idx[0]], verts[idx[i]], verts[idx[i + 1]]
                    # Vectores de dos lados del triángulo
                    ux, uy, uz = b[0]-a[0], b[1]-a[1], b[2]-a[2]
                    vx, vy, vz = c[0]-a[0], c[1]-a[1], c[2]-a[2]
                    # Producto vectorial = normal del triángulo (sin normalizar)
                    nx = uy*vz - uz*vy
                    ny = uz*vx - ux*vz
                    nz = ux*vy - uy*vx
                    m2 = math.sqrt(nx*nx + ny*ny + nz*nz)               # Módulo = 2 * área del triángulo
                    if m2 == 0 or (m2 / 2) < min_area:                  # Descartar triángulos degenerados o diminutos
                        skipped += 1
                        continue
                    n = vector(nx/m2, ny/m2, nz/m2)                     # Normal unitaria (para el sombreado)
                    v0 = vertex(pos=vector(*a), normal=n, color=active_color, shininess=0)
                    v1 = vertex(pos=vector(*b), normal=n, color=active_color, shininess=0)
                    v2 = vertex(pos=vector(*c), normal=n, color=active_color, shininess=0)
                    tris.append(triangle(vs=[v0, v1, v2]))

    print(f"Triángulos: {len(tris)} (descartados: {skipped})")
    # Se fusionan todos los triángulos en un solo objeto: mucho más liviano de mover y rotar
    return compound(tris, origin=vector(0, 0, 0))

def hex_color(h):
    """Convierte '#RRGGBB' en un vector de VPython con componentes de 0 a 1."""
    h = h.lstrip('#')
    return vector(*(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)))

def quat_to_euler_deg(q0, q1, q2, q3):
    """Convierte el cuaternión (w, x, y, z) a roll, pitch, yaw en grados (convención Z-Y-X)."""
    roll = math.atan2(2.0 * (q0*q1 + q2*q3), 1.0 - 2.0 * (q1*q1 + q2*q2))
    sin_pitch = max(-1.0, min(1.0, 2.0 * (q0*q2 - q3*q1)))              # Se limita a [-1, 1] por errores numéricos
    pitch = math.asin(sin_pitch)
    yaw = math.atan2(2.0 * (q0*q3 + q1*q2), 1.0 - 2.0 * (q2*q2 + q3*q3))
    return math.degrees(roll), math.degrees(pitch), math.degrees(yaw)

# Expresión regular para extraer "Q: q0, q1, q2, q3" de las líneas de texto que manda Zephyr
regex_quat = re.compile(r"Q:\s*(-?\d+\.\d+),\s*(-?\d+\.\d+),\s*(-?\d+\.\d+),\s*(-?\d+\.\d+)")

# ============================== PÁGINA Y ESCENA 3D ==============================
canvas_w, canvas_h = get_canvas_size()                                  # Tamaño del gráfico según la pantalla
print(f"Tamaño del gráfico: {canvas_w}x{canvas_h}")

# Título en HTML: dos líneas centradas
TITLE_HTML = (
    "<div class='imu-head'>"
    "<div class='imu-title'>Orientación del IMU</div>"
    "<div class='imu-sub'>MPU6050 &middot; Filtro de Madgwick</div>"
    "</div>"
)

# Crear la escena (gráfico 3D)
scene = canvas(title=TITLE_HTML, width=canvas_w, height=canvas_h, background=hex_color(CANVAS_BG))
#scene.visible = False          # Ocultar todo hasta que termine la carga del modelo
print("Cargando modelo 3D...")

# Estilos CSS de la página
scene.append_to_caption(f"""
<style>
    html, body {{
        margin: 0;
        min-height: 100vh;
        background: radial-gradient(circle at 50% 0%, #F7F9FC 0%, {PAGE_BG} 65%, #CBD2DD 100%);
        font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        color: #2B3340;
    }}
    #glowscript {{
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center;
        padding: 20px 12px 32px 12px;
    }}
    .imu-head {{ margin-bottom: 14px; text-align: center; }}
    .imu-title {{ font-size: 2rem; font-weight: 700; letter-spacing: 0.4px; }}
    .imu-sub {{ font-size: 0.95rem; color: #6B7686; margin-top: 2px; }}
    canvas {{
        border: none !important;
        border-radius: 16px;
        box-shadow: 0 12px 32px rgba(30, 40, 60, 0.20), 0 2px 6px rgba(30, 40, 60, 0.10) !important;
    }}
</style>
""")

scene.range = 4                                 # Zoom: la escena muestra de -4 a 4 unidades
scene.up = vector(0, 1, 0)                      # El eje vertical de la pantalla es Y de VPython
scene.ambient = color.white                     # Luz ambiente blanca
for light in scene.lights:
    light.color = color.black                   # Se apagan las luces direccionales
scene.forward = vector(-0.6, -0.45, 0.6)        # Dirección de mirada de la cámara (vista en perspectiva)

# --- EJES DE REFERENCIA GLOBALES (X, Y, Z) ---
axis_len = 2.5                                  # Largo de cada flecha de eje
axis_width = 0.04                               # Grosor de las flechas

# Se cambian los ejes de VPython (Y vertical) para que Z quede arriba, como en el sensor
axis_x = arrow(pos=vector(0, 0, 0), axis=vector(axis_len, 0, 0), shaftwidth=axis_width, color=color.orange)
axis_y = arrow(pos=vector(0, 0, 0), axis=vector(0, 0, -axis_len), shaftwidth=axis_width, color=color.green)
axis_z = arrow(pos=vector(0, 0, 0), axis=vector(0, axis_len, 0), shaftwidth=axis_width, color=color.blue)

# Letras que identifican cada eje, un poco más allá de la punta de la flecha
label(pos=vector(axis_len + 0.25, 0, 0), text='X', color=color.orange, box=False, opacity=0, height=14)
label(pos=vector(0, 0, -(axis_len + 0.25)), text='Y', color=color.green, box=False, opacity=0, height=14)
label(pos=vector(0, axis_len + 0.25, 0), text='Z', color=color.blue, box=False, opacity=0, height=14)

# Modelo 3D de la placa
board = load_obj_with_mtl(MODEL_OBJ, MODEL_MTL, scale=MODEL_SCALE)

# Flecha roja central que indica la normal de la placa
normal_arrow = arrow(pos=vector(0, 0, 0), axis=vector(0, 1.5, 0), shaftwidth=0.1, color=color.red)

# Panel de texto debajo del gráfico con los valores en vivo
scene.append_to_caption("\n")                   # Salto de línea para separar del gráfico
readout = wtext(text="<span style='font-family:monospace;color:#6B7686'>Esperando datos del sensor...</span>")
scene.append_to_caption(
    "<div style='margin-top:6px;font-size:0.85rem;color:#6B7686'>"
    "Flecha roja: normal de la placa (eje Z del sensor)</div>"
)

scene.visible = True 
print("Modelo cargado.")


def update_3d_model(q0, q1, q2, q3):
    """Orienta el modelo y la flecha según el cuaternión (q0 = w, q1..q3 = x, y, z del sensor)."""
    # Se reasignan los ejes del sensor a los de VPython (rotación de marco de referencia)
    w, x, y, z = q0, q2, -q1, q3

    # Eje X del sensor rotado por el cuaternión (primera columna de la matriz de rotación)
    vx_x = 1.0 - 2.0*(y*y + z*z)
    vx_y = 2.0*(x*y + w*z)
    vx_z = 2.0*(x*z - w*y)

    # Eje Z del sensor rotado (es la normal de la placa; tercera columna de la matriz de rotación)
    vz_x = 2.0*(x*z + w*y)
    vz_y = 2.0*(y*z - w*x)
    vz_z = 1.0 - 2.0*(x*x + y*y)

    # Pasar los vectores al marco de VPython (Y es vertical)
    board_axis = vector(vx_x, vx_z, -vx_y)
    board_up = vector(vz_x, vz_z, -vz_y)

    # Orientar el modelo: 'axis' define hacia dónde apunta su eje X y 'up' hacia dónde su eje vertical
    board.axis = board_axis
    board.up = board_up

    # La flecha roja apunta a la normal
    normal_arrow.axis = board_up * 1.5


def update_readout(q0, q1, q2, q3):
    """Muestra el cuaternión y los ángulos de Euler en el panel de texto."""
    roll, pitch, yaw = quat_to_euler_deg(q0, q1, q2, q3)
    readout.text = (
        "<span style='font-family:monospace;font-size:0.95rem;color:#2B3340'>"
        f"Roll {roll:+7.1f}&deg; &nbsp; Pitch {pitch:+7.1f}&deg; &nbsp; Yaw {yaw:+7.1f}&deg;"
        "<br>"
        f"q = [{q0:+.3f}, {q1:+.3f}, {q2:+.3f}, {q3:+.3f}]"
        "</span>"
    )


# ============================== BUCLE PRINCIPAL ==============================
try:
    with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1) as ser:     # Abrir el puerto (se cierra solo al salir)
        print(f"Escuchando en {SERIAL_PORT}...")
        frame_count = 0                                                 # Contador de cuadros para refrescar el panel
        while True:
            rate(60)    # Limita el bucle a 60 FPS visuales
            
            latest_line = None
            # VACIAR BUFFER: Leemos hasta que no haya datos pendientes, guardando solo el último
            while ser.in_waiting > 0:
                try:
                    latest_line = ser.readline().decode('utf-8').strip()    # Una línea de texto del ESP32
                except UnicodeDecodeError:
                    pass                                                    # Bytes corruptos: se ignora la línea
            
            # Actualizamos el modelo solo con el dato más reciente
            if latest_line:
                match = regex_quat.search(latest_line)                      # Buscar "Q: ..." en la línea
                if match:
                    q0, q1, q2, q3 = map(float, match.groups())             # Convertir los 4 números a float
                    update_3d_model(q0, q1, q2, q3)                         # Mover el modelo (a 60 FPS)
                    frame_count += 1
                    if frame_count % READOUT_EVERY == 0:                   
                        update_readout(q0, q1, q2, q3)

except serial.SerialException as e:
    print(f"Error abriendo puerto serie: {e}")
except KeyboardInterrupt:
    print("\nSimulación finalizada.")