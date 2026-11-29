#ifndef MADGWICK_H
#define MADGWICK_H

#include <stdbool.h>

/**
 * @brief Estructura de estado del Filtro de Madgwick
 */
typedef struct {
    float q0, q1, q2, q3; // Cuaternión de orientación
    float beta;           // Ganancia del filtro
} madgwick_t;

/**
 * @brief Inicializa el filtro de Madgwick con los parámetros por defecto.
 * @param   filter  Puntero a la estructura de estado del filtro
 * @param   beta    Ganancia inicial del filtro
 */
void madgwick_init(madgwick_t *filter, float beta);

/**
 * @brief Cambia la ganancia beta en tiempo de ejecución
 * @param   filter  Puntero a la estructura de estado del filtro
 * @param   beta    Nueva ganancia del filtro
 */
void madgwick_set_beta(madgwick_t *filter, float beta);

/**
 * @brief Inicializa el cuaternión a partir de la dirección de la gravedad medida.
 * @param   filter      Puntero a la estructura de estado del filtro
 * @param   ax, ay, az  Aceleración media medida en reposo
 */
void madgwick_init_from_accel(madgwick_t *filter, float ax, float ay, float az);

/**
 * @brief Aplica el filtro de Madgwick
 * @param   filter      Puntero a la estructura de estado del filtro
 * @param   gx, gy, gz  Velocidades angulares en rad/s
 * @param   ax, ay, az  Aceleraciones lineales en m/s²
 * @param   dt          Tiempo entre actualizaciones de datos
 */
void madgwick_update_imu(madgwick_t *filter, float gx, float gy, float gz, float ax, float ay, float az, float dt);

#endif /* MADGWICK_H */
