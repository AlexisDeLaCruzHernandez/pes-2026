#include <zephyr/kernel.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/logging/log.h>
#include <math.h>

#include "madgwick.h"

#define MADGWICK_BETA   0.03f // Gigante (>0.1)-> Vibra -> Acelerometro ruidoso
                                  // Chiquito (<0.001)-> Deriva con el tiempo -> Error del giroscopio

#define MPU6050_REG_CONFIG 	0x1A
#define MPU6050_I2C_ADDR   	0x68
#define MPU6050_SAMPLE_RATE	500

#define NUM_SAMPLES		1000
#define DECIMATION		5
#define MPU6050_NODE    DT_ALIAS(sensor_mpu6050)

static const struct device *sensor_mpu6050 = DEVICE_DT_GET(MPU6050_NODE);
static const struct device *console_dev = DEVICE_DT_GET(DT_CHOSEN(zephyr_console));

static float offset_gyro[3] = {0.0f, 0.0f, 0.0f};
static float g_ref = 9.80665f;
static bool is_calibrated = false;
static madgwick_t filter;

typedef struct __attribute__((packed)){
	uint32_t timestamp_us;
    float ax, ay, az;
    float gx, gy, gz;
    float q0, q1, q2, q3;
} imu_packet_t;

K_MSGQ_DEFINE(imu_msgq, sizeof(imu_packet_t), 64, 4);

LOG_MODULE_REGISTER(main, LOG_LEVEL_INF);

static void configure_mpu6050_dlpf(void)
{
    const struct device *i2c_dev = DEVICE_DT_GET(DT_NODELABEL(i2c1));

    if (!device_is_ready(i2c_dev)) {
        LOG_ERR("I2C bus no disponible para configurar DLPF");
        return;
    }
    uint8_t dlpf_val = 0x02;
    int ret = i2c_reg_write_byte(i2c_dev, MPU6050_I2C_ADDR, MPU6050_REG_CONFIG, dlpf_val);
    if (ret < 0) {
        LOG_ERR("Error escribiendo DLPF en MPU6050: %d", ret);
    } else {
        LOG_INF("DLPF configurado en 94Hz (CFG=2)");
    }
}

static void calibrate_mpu6050(const struct device *dev)
{
	float sum_gyro[3] = {0.0f, 0.0f, 0.0f};
	float sum_g_norm = 0.0f;
	struct sensor_value gyro[3];
	struct sensor_value accel[3];

	LOG_INF("\nIniciando calibración... NO MOVER EL SENSOR");

	for (int i = 0; i < NUM_SAMPLES; i++) {
        sensor_sample_fetch(dev);
        sensor_channel_get(dev, SENSOR_CHAN_GYRO_XYZ, gyro);
		sensor_channel_get(dev, SENSOR_CHAN_ACCEL_XYZ, accel);
        
        sum_gyro[0] += sensor_value_to_float(&gyro[0]);
        sum_gyro[1] += sensor_value_to_float(&gyro[1]);
        sum_gyro[2] += sensor_value_to_float(&gyro[2]);

		float ax = sensor_value_to_float(&accel[0]);
        float ay = sensor_value_to_float(&accel[1]);
        float az = sensor_value_to_float(&accel[2]);
        sum_g_norm += sqrtf(ax * ax + ay * ay + az * az);

        k_msleep(2); // 2 ms * 1000 = 2000 ms = 2 seg
    }

    offset_gyro[0] = sum_gyro[0] / NUM_SAMPLES;
    offset_gyro[1] = sum_gyro[1] / NUM_SAMPLES;
    offset_gyro[2] = sum_gyro[2] / NUM_SAMPLES;

	g_ref = sum_g_norm / NUM_SAMPLES;

    is_calibrated = true;
    LOG_INF("Calibracion OK | g_ref=%.5f | Offsets Gyro: X=%.5f, Y=%.5f, Z=%.5f",
            (double)g_ref, (double)offset_gyro[0], (double)offset_gyro[1], (double)offset_gyro[2]);
}

static void serial_tx_thread(void *p1, void *p2, void *p3)
{
    imu_packet_t pkt;
    const uint8_t header[2] = {0xAA, 0x55};

    while (1) {
        k_msgq_get(&imu_msgq, &pkt, K_FOREVER);

        const uint8_t *raw = (const uint8_t *)&pkt;
        uint8_t checksum = 0;
        for (size_t i = 0; i < sizeof(imu_packet_t); i++) {
            checksum ^= raw[i];
        }

        uart_poll_out(console_dev, header[0]);
        uart_poll_out(console_dev, header[1]);
        for (size_t i = 0; i < sizeof(imu_packet_t); i++) {
            uart_poll_out(console_dev, raw[i]);
        }
        uart_poll_out(console_dev, checksum);
    }
}

K_THREAD_DEFINE(tx_tid, 1024, serial_tx_thread, NULL, NULL, NULL, 7, 0, 0);

static int process_mpu6050(const struct device *dev)
{
	if (!is_calibrated) {
        return 0;
    }
	
	static float accel_read[3] = {0.0f, 0.0f, 0.0f};
	static float gyro_read[3] = {0.0f, 0.0f, 0.0f};
	static uint16_t samples_count = 0;
	
	struct sensor_value accel[3];
	struct sensor_value gyro[3];
	int rc = sensor_sample_fetch(dev);

	if(rc == 0) {
		rc = sensor_channel_get(dev, SENSOR_CHAN_ACCEL_XYZ, accel);
	}
	if(rc == 0) {
		rc = sensor_channel_get(dev, SENSOR_CHAN_GYRO_XYZ, gyro);
	}

	if(rc == 0) {
        /*
		imu_packet_t pkt;
		pkt.timestamp_us = k_cyc_to_us_floor32(k_cycle_get_32());
        
		pkt.ax = sensor_value_to_float(&accel[0]);
        pkt.ay = sensor_value_to_float(&accel[1]);
        pkt.az = sensor_value_to_float(&accel[2]);
        
        pkt.gx = sensor_value_to_float(&gyro[0]) - offset_gyro[0];
        pkt.gy = sensor_value_to_float(&gyro[1]) - offset_gyro[1];
        pkt.gz = sensor_value_to_float(&gyro[2]) - offset_gyro[2];
        
		madgwick_update_imu(&filter, pkt.gx, pkt.gy, pkt.gz, pkt.ax, pkt.ay, pkt.az);
        
        pkt.q0 = filter.q0;
        pkt.q1 = filter.q1;
        pkt.q2 = filter.q2;
        pkt.q3 = filter.q3;
        
        k_msgq_put(&imu_msgq, &pkt, K_NO_WAIT);
        */

		samples_count++;
		for(uint8_t i = 0; i < 3; i++) {
			accel_read[i] = sensor_value_to_float(&accel[i]);
			gyro_read[i] = sensor_value_to_float(&gyro[i]) - offset_gyro[i];
		}

		madgwick_update_imu(&filter, gyro_read[0], gyro_read[1], gyro_read[2], accel_read[0], accel_read[1], accel_read[2]);
		
		if(samples_count == DECIMATION) {
			printk("Q: %.4f, %.4f, %.4f, %.4f\n", filter.q0, filter.q1, filter.q2, filter.q3);
    		samples_count = 0;
		}
	} 
    else {
        LOG_ERR("Sample fetch/get failed: %d", rc);
	}

	return rc;
}

static void handle_mpu6050_ready(const struct device *dev, const struct sensor_trigger *trig) {
	process_mpu6050(dev);
}

int main(void) {
    static struct sensor_trigger trigger;
    
    if(!device_is_ready(sensor_mpu6050) || !device_is_ready(console_dev)) {
        LOG_ERR("Device %s is not ready", sensor_mpu6050->name);
        return 0;
    }

	configure_mpu6050_dlpf();

	madgwick_init(&filter, 500.0f, MADGWICK_BETA);

	calibrate_mpu6050(sensor_mpu6050);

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
