#include <zephyr/kernel.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/logging/log.h>
#include <math.h>

#include "madgwick.h"

/* ======================================= CONFIGURACIÓN ======================================= */

#define STREAM                  0                           // 0: Graficar orientación en tiempo real; 1: Grabar recorrido

#define MADGWICK_BETA           0.03f                       // Gigante (>0.1)-> Vibra -> Acelerometro ruidoso
                                                            // Chiquito (<0.001)-> Deriva con el tiempo -> Error del giroscopio

#define MPU6050_NODE            DT_ALIAS(sensor_mpu6050)    // Nodo del sensor MPU6050
#define MPU6050_BUS             DT_BUS(MPU6050_NODE)        // Bus I2C del MPU6050
#define MPU6050_I2C_ADDR        DT_REG_ADDR(MPU6050_NODE)   // Address del MPU6050

#define MPU6050_REG_SMPLRT_DIV  0x19                        // Registro del divisor de frecuencia de muestreo
#define MPU6050_REG_CONFIG 	    0x1A                        // Registro de configuración
#define MPU6050_DLPF_CFG        0x02                        // DLPF 94Hz acelerometro 98Hz giroscopio
#define MPU6050_BASE_RATE_HZ    1000                        // Frecuencia base del sensor con DLPF activado

#define MPU6050_SAMPLE_RATE	    500                         // Frecuencia de muestreo esperada del MPU6050
#define SAMPLE_PERIOD_US        (1000000 / MPU6050_SAMPLE_RATE)
#define MAX_GAP_SAMPLES         50                          // Limite de muestras perdidas

#define NUM_SAMPLES		        1000                        // Cantidad de muestras para calibración
#define CALIB_MIN_VALID         (NUM_SAMPLES * 9 / 10)      // 90% de muestras leidas correctamente
#define CALIB_MAX_GYRO_STD      0.05f                       // Desvio máximo del girsocopio en reposo
#define CALIB_G_MIN             9.0f                        // Valor minimo de gravedad considerado
#define CALIB_G_MAX             11.0f                       // Valor maximo de gravedad considerado
#define CALIB_MAX_RETRIES       3                           // Intentos de calibración

#define DECIMATION		5                                   // Cantidad de muestras para enviar dato en modo STREAM

/* ========================================= VARIABLES ========================================= */

static const struct device *sensor_mpu6050 = DEVICE_DT_GET(MPU6050_NODE);
static const struct device *i2c_mpu6050    = DEVICE_DT_GET(MPU6050_BUS);
static const struct device *console_dev    = DEVICE_DT_GET(DT_CHOSEN(zephyr_console));

static float offset_gyro[3] = {0.0f, 0.0f, 0.0f};   // Offset de giroscopios
static float accel_ref[3] = {0.0f, 0.0f, 0.0f};     // Aceleracion media en reposo para orientación inicial
static float g_ref = 9.80665f;                      // Gravedad leida por el sensor
static bool is_calibrated = false;                  // Flag de calibración
static madgwick_t filter;                           // Estructura del filtro de Madgwick

/**
 * @brief Paquete que se envía por UART en modo STREAM (48 bytes)
 */
typedef struct __attribute__((packed)){
    uint32_t seq;           // Número de muestra
	uint32_t timestamp_us;  // Tiempo transcurrido desde la primer muestra
    float ax, ay, az;       // Aceleración
    float gx, gy, gz;       // Velocidad angular con offset corregido
    float q0, q1, q2, q3;   // Cuaternion de orientación
} imu_packet_t;

#if STREAM
K_MSGQ_DEFINE(imu_msgq, sizeof(imu_packet_t), 64, 4);   // Cola de envio de datos 
#endif

LOG_MODULE_REGISTER(main, LOG_LEVEL_INF);

/* ========================================= FUNCIONES ========================================= */

/**
 * @brief Configura el filtro pasa bajos interno del MPU6050 y verifica su aplicación
 * @return 0 si el DLFP y la frecuencia de muestrep quedó bien configurado, negativo si hay error
 */
static int configure_mpu6050_dlpf(void)
{
    uint8_t reg_config = 0;
    uint8_t reg_div = 0;
    int ret;

    if(!device_is_ready(i2c_mpu6050)) {
        LOG_ERR("I2C bus no disponible para configurar DLPF");
        return -1;
    }

    // Escribir el DLPF
    ret = i2c_reg_write_byte(i2c_mpu6050, MPU6050_I2C_ADDR, MPU6050_REG_CONFIG, MPU6050_DLPF_CFG);
    if(ret != 0) {
        LOG_ERR("Error escribiendo DLPF (%d)", ret);
        return ret;
    }

    // Leemos el DLPF para verificar escritura
    ret = i2c_reg_read_byte(i2c_mpu6050, MPU6050_I2C_ADDR, MPU6050_REG_CONFIG, &reg_config);
    if(ret != 0) {
        LOG_ERR("Error leyendo DLPF (%d)", ret);
        return ret;
    }
    if((reg_config & 0x07) != MPU6050_DLPF_CFG) {
        LOG_ERR("DLPF no aplicado: leido 0x%02X, esperado 0x%02X", reg_config, MPU6050_DLPF_CFG);
        return -EIO;
    }

    // Comprobamos que la frecuencia de muestreo sean los 500Hz esperados
    ret = i2c_reg_read_byte(i2c_mpu6050, MPU6050_I2C_ADDR, MPU6050_REG_SMPLRT_DIV, &reg_div);
    if(ret != 0) {
        LOG_ERR("Error leyendo SMPLRT_DIV (%d)", ret);
        return ret;
    }
    uint32_t rate_hz = MPU6050_BASE_RATE_HZ / (1U + reg_div); // Calculo de frecuencia luego de división
    if(rate_hz != MPU6050_SAMPLE_RATE) {
        LOG_ERR("Frecuencia de muestreo real %u Hz != %u Hz esperados (smplrt-div=%u)",
                (unsigned int)rate_hz, (unsigned int)MPU6050_SAMPLE_RATE, (unsigned int)reg_div);
        return -EINVAL;
    }

    LOG_INF("DLPF OK (0x%02X) | Fs = %u Hz", reg_config, (unsigned int)rate_hz);
    return 0;
}

/**
 * @brief Lecturas del sensor en reposo para encontrar offsets y referencias
 * @return 0 si no hay errores, -EIO lecturas insuficientes, -EAGAIN se movió el sensor, -ERANGE valores absurdos
 */
static int calibrate_mpu6050(const struct device *dev)
{
	float sum_gyro[3] = {0.0f, 0.0f, 0.0f};     // Suma de lecturas del giroscopio
    float sum_gyro_sq[3] = {0.0f, 0.0f, 0.0f};  // Suma de cuadrados del giroscopio para el desvio
	float sum_accel[3] = {0.0f, 0.0f, 0.0f};    // Suma de lecturas del acelerometro
    float sum_g_norm = 0.0f;                    // Suma de la norma de la aceleración    
	uint32_t valid = 0;                         // Lecturas correctas
    struct sensor_value gyro[3];
	struct sensor_value accel[3];

	LOG_INF("\nIniciando calibración... NO MOVER EL SENSOR");

	for(int i = 0; i < NUM_SAMPLES; i++) {
        int rc = sensor_sample_fetch(dev);
        if(rc == 0) {
            rc = sensor_channel_get(dev, SENSOR_CHAN_GYRO_XYZ, gyro);
        }
        if(rc == 0) {
            rc = sensor_channel_get(dev, SENSOR_CHAN_ACCEL_XYZ, accel);
        }
        if(rc != 0) { // En caso de error descartamos
            k_msleep(2);
            continue;
        }
        
        float a[3];
        for(uint8_t k = 0; k < 3; k++) {
            float g = sensor_value_to_float(&gyro[k]);
            a[k] = sensor_value_to_float(&accel[k]);
            sum_gyro[k] += g;
            sum_gyro_sq[k] += g * g;
            sum_accel[k] += a[k];
        }
        sum_g_norm += sqrtf(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]);
        valid ++;

        k_msleep(2); // 2 ms * 1000 = 2000 ms = 2 seg
    }

    if(valid < CALIB_MIN_VALID) {
        LOG_ERR("Calibración fallida: solo %u/%u lecturas válidas", (unsigned int)valid, (unsigned int)NUM_SAMPLES);
        return -EIO;
    }

    // Promedios
    float mean_gyro[3];
    float mean_accel[3];
    float mean_g = sum_g_norm / valid;
    for(uint8_t k = 0; k < 3; k++) {
        mean_gyro[k] = sum_gyro[k] / valid;
        mean_accel[k] = sum_accel[k] / valid;

        // Verificar que el sensor estuvo quieto: desvío estándar = sqrt(E[x²] - E[x]²)
        float var = sum_gyro_sq[k] / valid - mean_gyro[k] * mean_gyro[k];
        float std = sqrtf(var > 0.0f ? var : 0.0f);
        if(std > CALIB_MAX_GYRO_STD) {
            LOG_WRN("Calibración fallida: el sensor se movió (std gyro[%d]=%.4f rad/s)", k, (double)std);
            return -EAGAIN;
        }
    }

    // Verificar que la gravedad está en el rango
    if(mean_g < CALIB_G_MIN || mean_g > CALIB_G_MAX) {
        LOG_ERR("Calibración fallida: gravedad fuera de rango (%.3f m/s²)", (double)mean_g);
        return -ERANGE;
    }

    // Calibración correcta
    for(uint8_t k = 0; k < 3; k++) {
        offset_gyro[k] = mean_gyro[k];
        accel_ref[k] = mean_accel[k];
    }
    g_ref = mean_g;
    is_calibrated = true;
    
    LOG_INF("Calibracion OK (%u muestras) | g_ref=%.5f | Offsets Gyro: X=%.5f, Y=%.5f, Z=%.5f",
            (unsigned int)valid, (double)g_ref,
            (double)offset_gyro[0], (double)offset_gyro[1], (double)offset_gyro[2]);
    return 0;
}

#if STREAM
/**
 * @brief Hilo que envia los datos del sensor por UART
 */
static void serial_tx_thread(void *p1, void *p2, void *p3)
{
    imu_packet_t pkt;
    uint8_t frame[2 + sizeof(imu_packet_t) + 1];

    frame[0] = 0xAA;
    frame[1] = 0x55;

    while (1) {
        k_msgq_get(&imu_msgq, &pkt, K_FOREVER);

        memcpy(&frame[2], &pkt, sizeof(pkt));
        
        uint8_t checksum = 0;
        for (size_t i = 0; i < sizeof(imu_packet_t); i++) {
            checksum ^= frame[2 + i];
        }
        frame[2 + sizeof(pkt)] = checksum;

        for (size_t i = 0; i < sizeof(frame); i++) {
            uart_poll_out(console_dev, frame[i]);
        }
    }
}

K_THREAD_DEFINE(tx_tid, 1024, serial_tx_thread, NULL, NULL, NULL, 7, 0, 0);
#endif

/**
 * @brief Obtiene los datos de los sensores y aplica el filtro de Madgwick
 */
static int process_mpu6050(const struct device *dev)
{
	if (!is_calibrated) {
        return 0;
    }
	
    static uint32_t last_cyc;       // Ciclos de reloj de la muestra anterior
#if STREAM
    static uint64_t cyc_total;      // Ciclos acumulados desde la primera muestra
#endif
    static uint32_t seq;            // Contador de muestras
    static bool has_last = false;   // Verifica muestra anterior para calcular dt
	static float accel_read[3] = {0.0f, 0.0f, 0.0f};
	static float gyro_read[3] = {0.0f, 0.0f, 0.0f};
#if !STREAM
	static uint16_t samples_count = 0;
#endif
	
    uint32_t now_cyc = k_cycle_get_32();

	struct sensor_value accel[3];
	struct sensor_value gyro[3];
	int rc = sensor_sample_fetch(dev);

	if(rc == 0) {
		rc = sensor_channel_get(dev, SENSOR_CHAN_ACCEL_XYZ, accel);
	}
	if(rc == 0) {
		rc = sensor_channel_get(dev, SENSOR_CHAN_GYRO_XYZ, gyro);
	}

    if(rc != 0) {
        seq ++;
        return rc;
    }

    float dt = 0.0f;
    if(has_last) {
        uint32_t delta_cyc = now_cyc - last_cyc;
#if STREAM
        cyc_total += delta_cyc;
#endif
        uint32_t delta_us = k_cyc_to_us_floor32(delta_cyc);
        // Hacemos que dt sea multiple de 2ms (500Hz) para evitar Jitter
        uint32_t n = (delta_us + SAMPLE_PERIOD_US / 2) / SAMPLE_PERIOD_US;
        if(n >= 1 && n <= MAX_GAP_SAMPLES) {
            dt = (float)(n * SAMPLE_PERIOD_US) * 1e-6f;
        }
    }
    last_cyc = now_cyc;
    has_last = true;

    for(uint8_t i = 0; i < 3; i++) {
        accel_read[i] = sensor_value_to_float(&accel[i]);
        gyro_read[i] = sensor_value_to_float(&gyro[i]) - offset_gyro[i];
    }

    if(dt > 0.0f) {
        madgwick_update_imu(&filter, gyro_read[0], gyro_read[1], gyro_read[2], accel_read[0], accel_read[1], accel_read[2], dt);
    }

#if STREAM
    imu_packet_t pkt = {
        .seq = seq++,
        .timestamp_us = (uint32_t)k_cyc_to_us_floor64(cyc_total),
        .ax = accel_read[0], .ay = accel_read[1], .az = accel_read[2],
        .gx = gyro_read[0], .gy = gyro_read[1], .gz = gyro_read[2],
        .q0 = filter.q0, .q1 = filter.q1, .q2 = filter.q2, .q3 = filter.q3,
    };
    (void)k_msgq_put(&imu_msgq, &pkt, K_NO_WAIT);
#else
    seq++;
    if(++samples_count == DECIMATION) {
        printk("Q: %.4f, %.4f, %.4f, %.4f\n", filter.q0, filter.q1, filter.q2, filter.q3);
        samples_count = 0;
    }
#endif

	return rc;
}

/**
 * @brief Handler que se ejecuta con la interrupción data_ready del MPU6050
 */
static void handle_mpu6050_ready(const struct device *dev, const struct sensor_trigger *trig) {
	process_mpu6050(dev);
}

int main(void) {
    static struct sensor_trigger trigger;
    
    if(!device_is_ready(sensor_mpu6050) || !device_is_ready(console_dev)) return 0;

	if(configure_mpu6050_dlpf() != 0) return 0;

	madgwick_init(&filter, MADGWICK_BETA);

    int rc = -EIO; // Inicializamos rc con un valor de error
    for(uint8_t attempt = 0; attempt < CALIB_MAX_RETRIES; attempt++) {
        rc = calibrate_mpu6050(sensor_mpu6050);
        if(rc == 0) break;
        LOG_WRN("Intento de calibración %d/%d fallido (%d)", attempt, CALIB_MAX_RETRIES, rc);
        k_msleep(500);
    }
    if(rc != 0) return 0;

    madgwick_init_from_accel(&filter, accel_ref[0], accel_ref[1], accel_ref[2]);

	k_msleep(50);

    trigger = (struct sensor_trigger) {
		.type = SENSOR_TRIG_DATA_READY,
		.chan = SENSOR_CHAN_ALL,
	};
	if(sensor_trigger_set(sensor_mpu6050, &trigger, handle_mpu6050_ready) < 0) {
        LOG_ERR("Cannot configure trigger");
		return 0;
	}
    LOG_INF("Configured for trigged sampling");

    return 0;
}
