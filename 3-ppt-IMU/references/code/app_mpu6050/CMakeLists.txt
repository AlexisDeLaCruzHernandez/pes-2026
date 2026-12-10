cmake_minimum_required(VERSION 3.20.5)

find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})

project(app_mpu6050)

target_sources(app PRIVATE src/main.c src/madgwick.c)
target_include_directories(app PRIVATE .)
