import serial
import re
from vpython import (
    canvas, vertex, triangle, compound, label, arrow,
    vector, color, rate, cross, norm, mag
)
import math

# --- CONFIGURACIÓN ---
SERIAL_PORT = '/dev/ttyACM0'  # Ajustar a tu puerto
BAUD_RATE = 115200

"""
def load_obj_with_mtl(obj_path, mtl_path, scale=0.1):
    materials = {}
    current_mat = None
    with open(mtl_path, "r") as f:
        for line in f:
            parts = line.strip().split()
            if not parts:
                continue
            if parts[0] == "newmtl":
                current_mat = parts[1]
            elif parts[0] == "Kd" and current_mat:
                materials[current_mat] = vector(float(parts[1]), float(parts[2]), float(parts[3]))

    verts = []
    tris = []
    active_color = vector(0.7, 0.7, 0.7)

    with open(obj_path, "r") as f:
        for line in f:
            parts = line.strip().split()
            if not parts:
                continue
            if parts[0] == "v":
                x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                # Rotado 90° en horizontal para alinear X/Y del PCB con los ejes del IMU.
                # Si queda invertido 180°, cambiá esta línea por: vector(-z, y, x) * scale
                verts.append(vector(z, y, -x) * scale)
            elif parts[0] == "usemtl":
                active_color = materials.get(parts[1], active_color)
            elif parts[0] == "f":
                idx = [int(p.split("/")[0]) - 1 for p in parts[1:]]
                for i in range(1, len(idx) - 1):
                    p0 = verts[idx[0]]
                    p1 = verts[idx[i]]
                    p2 = verts[idx[i + 1]]

                    # Calcular la normal real de la cara para evitar sombreado corrupto
                    c = cross(p1 - p0, p2 - p0)
                    if mag(c) == 0:
                        continue
                    n = norm(c)

                    v0 = vertex(pos=p0, normal=n, color=active_color, shininess=0)
                    v1 = vertex(pos=p1, normal=n, color=active_color, shininess=0)
                    v2 = vertex(pos=p2, normal=n, color=active_color, shininess=0)
                    tris.append(triangle(vs=[v0, v1, v2]))

    return compound(tris, origin=vector(0, 0, 0))
"""

def load_obj_with_mtl(obj_path, mtl_path, scale=0.1, min_area=1e-6):
    materials = {}
    current_mat = None
    with open(mtl_path, "r") as f:
        for line in f:
            parts = line.strip().split()
            if not parts:
                continue
            if parts[0] == "newmtl":
                current_mat = parts[1]
            elif parts[0] == "Kd" and current_mat:
                materials[current_mat] = (float(parts[1]), float(parts[2]), float(parts[3]))

    verts = []  # tuplas (x, y, z) ya transformadas y escaladas
    tris = []
    active_color = vector(0.7, 0.7, 0.7)
    skipped = 0

    with open(obj_path, "r") as f:
        for line in f:
            parts = line.split()
            if not parts:
                continue
            tag = parts[0]
            if tag == "v":
                x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                verts.append((z * scale, y * scale, -x * scale))
            elif tag == "usemtl":
                m = materials.get(parts[1])
                if m:
                    active_color = vector(*m)
            elif tag == "f":
                idx = [int(p.split("/")[0]) - 1 for p in parts[1:]]
                for i in range(1, len(idx) - 1):
                    a, b, c = verts[idx[0]], verts[idx[i]], verts[idx[i + 1]]
                    ux, uy, uz = b[0]-a[0], b[1]-a[1], b[2]-a[2]
                    vx, vy, vz = c[0]-a[0], c[1]-a[1], c[2]-a[2]
                    nx = uy*vz - uz*vy
                    ny = uz*vx - ux*vz
                    nz = ux*vy - uy*vx
                    m2 = math.sqrt(nx*nx + ny*ny + nz*nz)
                    if m2 == 0 or (m2 / 2) < min_area:
                        skipped += 1
                        continue
                    n = vector(nx/m2, ny/m2, nz/m2)
                    v0 = vertex(pos=vector(*a), normal=n, color=active_color, shininess=0)
                    v1 = vertex(pos=vector(*b), normal=n, color=active_color, shininess=0)
                    v2 = vertex(pos=vector(*c), normal=n, color=active_color, shininess=0)
                    tris.append(triangle(vs=[v0, v1, v2]))

    print(f"Triángulos: {len(tris)} (descartados: {skipped})")
    return compound(tris, origin=vector(0, 0, 0))

def hex_color(h):
    h = h.lstrip('#')
    return vector(*(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)))

# Expresión regular para extraer Q: q0, q1, q2, q3 del log de Zephyr
regex_quat = re.compile(r"Q:\s*(-?\d+\.\d+),\s*(-?\d+\.\d+),\s*(-?\d+\.\d+),\s*(-?\d+\.\d+)")

# --- CONFIGURACIÓN DE LA ESCENA 3D ---
scene = canvas(title="Orientación IMU - Filtro Madgwick", width=800, height=600, background=hex_color("#DDDDDD"))
#scene.visible = False   # no se muestra nada hasta que termine la carga
print("Cargando modelo 3D...")
scene.append_to_caption("""
<style>
    body { background-color: #DDDDDD; }
    canvas { border: none !important; box-shadow: none !important; }
</style>
""")
scene.range = 4
scene.up = vector(0, 1, 0)
scene.ambient = color.white
for light in scene.lights:
    light.color = color.black
scene.forward = vector(-0.6, -0.45, 0.6)

# --- EJES DE REFERENCIA GLOBALES (X, Y, Z) ---
axis_len = 2.5
axis_width = 0.04

axis_x = arrow(pos=vector(0, 0, 0), axis=vector(axis_len, 0, 0), shaftwidth=axis_width, color=color.orange)
axis_y = arrow(pos=vector(0, 0, 0), axis=vector(0, 0, -axis_len), shaftwidth=axis_width, color=color.green)
axis_z = arrow(pos=vector(0, 0, 0), axis=vector(0, axis_len, 0), shaftwidth=axis_width, color=color.blue)

label(pos=vector(axis_len + 0.25, 0, 0), text='X', color=color.orange, box=False, opacity=0, height=14)
label(pos=vector(0, 0, -(axis_len + 0.25)), text='Y', color=color.green, box=False, opacity=0, height=14)
label(pos=vector(0, axis_len + 0.25, 0), text='Z', color=color.blue, box=False, opacity=0, height=14)

# Prisma rectangular (Placa / Sensor)
board = load_obj_with_mtl("MPU6050.obj", "MPU6050.mtl", scale=0.1)

# Flecha central indicando la Normal (Eje Z local)
normal_arrow = arrow(pos=vector(0, 0, 0), axis=vector(0, 1.5, 0), shaftwidth=0.1, color=color.red)

scene.visible = True    # recién ahora aparece todo
print("Modelo cargado.")

def update_3d_model(q0, q1, q2, q3):
    w, x, y, z = q0, -q1, -q2, q3

    # Eje X rotado
    vx_x = 1.0 - 2.0*(y*y + z*z)
    vx_y = 2.0*(x*y + w*z)
    vx_z = 2.0*(x*z - w*y)

    # Eje Z rotado (La normal del sensor)
    vz_x = 2.0*(x*z + w*y)
    vz_y = 2.0*(y*z - w*x)
    vz_z = 1.0 - 2.0*(x*x + y*y)

    board_axis = vector(vx_x, vx_z, -vx_y) 
    board_up = vector(vz_x, vz_z, -vz_y)

    # Actualizar geometría del prisma
    board.axis = board_axis
    board.up = board_up
    
    # La flecha apunta a la normal. 
    # IMPORTANTE: No modificar normal_arrow.up, VPython lo calcula solo en base al axis
    normal_arrow.axis = board_up * 1.5

# --- BUCLE PRINCIPAL ---
try:
    with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=0.1) as ser:
        print(f"Escuchando en {SERIAL_PORT}...")
        while True:
            rate(60) # 60 FPS visuales
            
            latest_line = None
            # VACIAR BUFFER: Leemos hasta que no haya datos pendientes, guardando solo el último
            while ser.in_waiting > 0:
                try:
                    latest_line = ser.readline().decode('utf-8').strip()
                except UnicodeDecodeError:
                    pass
            
            # Actualizamos el modelo solo con el dato más reciente
            if latest_line:
                match = regex_quat.search(latest_line)
                if match:
                    q0, q1, q2, q3 = map(float, match.groups())
                    update_3d_model(q0, q1, q2, q3)

except serial.SerialException as e:
    print(f"Error abriendo puerto serie: {e}")
except KeyboardInterrupt:
    print("\nSimulación finalizada.")
