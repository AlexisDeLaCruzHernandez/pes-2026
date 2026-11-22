#ifndef MADGWICK_H
#define MADGWICK_H

#include <stdbool.h>

/**
 * @brief Estructura de estado del Filtro de Madgwick (6-DOF IMU)
 */
typedef struct {
    float q0, q1, q2, q3; /* Cuaternión de orientación */
    float beta;           /* Ganancia del filtro (típicamente 0.04 a 0.1) */
    float sample_freq;    /* Frecuencia de muestreo en Hz (ej: 500.0f) */
} madgwick_t;

/**
 * @brief Estructura auxiliar para ángulos de Euler en radianes y grados
 */
typedef struct {
    float roll;  /* Inclinación lateral (eje X) */
    float pitch; /* Inclinación longitudinal (eje Y) */
    float yaw;   /* Derivada de rumbo (eje Z, drift de giro sin magnetómetro) */
} euler_angles_t;

/**
 * @brief Inicializa el filtro de Madgwick con los parámetros por defecto.
 */
void madgwick_init(madgwick_t *filter, float sample_freq, float beta);

/**
 * @brief Actualiza la orientación usando lecturas de Acelerómetro y Giroscopio (6-DOF).
 * 
 * @param filter Puntero a la estructura de estado
 * @param gx, gy, gz Velocidades angulares en rad/s
 * @param ax, ay, az Aceleraciones lineales en m/s² (o unidades g)
 */
void madgwick_update_imu(madgwick_t *filter, float gx, float gy, float gz, float ax, float ay, float az);

/**
 * @brief Convierte el cuaternión de estado a ángulos de Euler (Roll, Pitch, Yaw).
 */
void madgwick_get_euler_angles(const madgwick_t *filter, euler_angles_t *angles);

#endif /* MADGWICK_H */
