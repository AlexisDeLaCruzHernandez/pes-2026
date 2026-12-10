# Objetivo
Analizar el orden de la presentacion y el detalle de cada punto agregarla a la respuesta para ayudar a definir una estructura final.
El proyecto de la materia Procesamiento Embebido de Señales (PES)

La bibliografia, los lineamientos del os profesores y el informe se encuentran en `/references`
Las capturas se encuentran dentro de los subfolders de `/images/`
Ademas se cuenta con timelapses en formato mp4 que no se encuentran cargados en esta carpeta

Siguiendo el archivo del filtro de madgwick, lo primero a explicar son:
0. La problematica principal de querer mapear el movimiento de una persona en un espacio 3D
1. Los cuaterniones
2. la existencia de distintos filtros como el de kalman y sus desventajas principales
3. Porque se eligio el filtro de madgwick
4. Que problemas tiene con el error acumulado y muestra de timelapses
5. La introduccion del algoritmo de ZUPT
6. Funcionamiento del algortmo en detalle y porque reduce/compensa el error del filtro
7. Ejemplos de la calibracion
8. Ejemplos de verificacion

Cada uno de estos puntos puede ocupar multiples diaposisitvas.

El objetivo es que sea facil de editar asi que se usara varios .tex, uno por bloque tematico e insertarlos con \input.

Unicamente hacer una devolucion de la planificacion de la ppt para luego definir la estructura final y generar bloque a bloque los archivos .tex