# Tarea 2 — Registro de implementación y evidencia

**Fecha de ejecución:** 27–28 noviembre 2026 (horas expresadas en UTC según salidas).  
**Ruta:** B — Proxmox VE 9.2.2 anidado en VMware Workstation.  
**Entorno IaC:** OpenTofu 1.13.10, bpg/proxmox 0.124.0.  
**Repositorio:** https://github.com/sebas9673/logiandes-viteri

## Infraestructura implementada

- `vmbr0` (acceso laboratorio, no Internet público): 192.168.204.0/24.
- `vmbr11` (App A): 10.0.11.0/24; App A 10.0.11.10:8080; LB 10.0.11.2; bastión 10.0.11.3.
- `vmbr12` (App B): 10.0.12.0/24; App B 10.0.12.10:8080; LB 10.0.12.2; bastión 10.0.12.3.
- `vmbr21`: 10.0.21.0/24 reservado para datos, sin invitado ni PostgreSQL.
- VMs: 210 (App A), 211 (App B), 212 (HAProxy), 213 (bastión); 1 vCPU, 1 GiB RAM, 6 GiB de disco cada una.

## Red y seguridad

- SSH por llave pública desde Windows al bastión, y ProxyJump a las aplicaciones.
- UFW App A: SSH 22 solo 10.0.11.3; HTTP 8080 solo 10.0.11.2; denegación entrante por defecto.
- UFW App B: SSH 22 solo 10.0.12.3; HTTP 8080 solo 10.0.12.2; denegación entrante por defecto.
- HAProxy 2.8 con roundrobin en puerto 80 y `GET /healthz` a ambas apps cada 2 s, `fall 2`, `rise 2`. Ambas apps responden HTTP 200 en `/` y `/healthz`.
- Se verificaron conexiones nuevas por llave con sudo y rechazo de root, contraseña y teclado interactivo en las cuatro VM. UFW deniega la entrada por defecto. Bastión: SSH desde `192.168.204.1/32`. LB: SSH desde `10.0.11.3/32`, HTTP desde `192.168.204.0/24`. La red cliente ya no alcanza TCP/22 del LB.

## Monitoreo y prueba de failover

La fuente `docs/ha-evidence.csv` contiene 240 registros, entre **2026-11-28 02:10:31 y 02:15:18 UTC**. Totales: 238 respuestas HTTP 200, 2 errores, 52 respuestas APP_A y 186 APP_B. El éxito observado es 238/240 = **99,17 %**. Se observaron respuestas alternadas A/B tras activar UFW.

En la primera prueba, el apagado (01:05:19 UTC) y el encendido (01:05:52 UTC) de APP A quedaron fuera de la ventana de monitoreo. Por eso, esa evidencia no permite relacionar temporalmente los dos errores con el apagado.

La [prueba definitiva](failover-20261128-015037.csv) registró las solicitudes HTTP y los eventos de la VM 210 en la misma línea de tiempo del 28/11/2026.

| Hora UTC | Observación |
|---|---|
| 01:50:40 | Inicio del monitoreo. |
| 01:51:03 | Apagado confirmado de la VM 210 (APP A) y primer error registrado como `000`. |
| 01:51:08 | Segundo error registrado como `000`. |
| 01:51:33 | Solicitud de encendido de la VM 210. |
| 01:51:36 | Encendido confirmado de la VM 210. |
| 01:53:42 | Primera respuesta HTTP 200 de APP A después del encendido. |
| 01:55:36 | Fin del monitoreo. |

APP B respondió con HTTP 200 a **21 solicitudes** desde el apagado confirmado hasta antes de solicitar el encendido. Respondió a **23** desde el apagado confirmado hasta antes de confirmar el encendido. En toda la prueba se registraron **274 solicitudes**, con **272 HTTP 200** (64 de APP A y 208 de APP B) y **2 errores `000`** sin respuesta HTTP. El **99,27 %** de éxito observado corresponde a esta muestra. Estimar un SLA anual requeriría evidencia adicional.

El monitor observó la reincorporación de APP A **126 segundos** después del encendido confirmado. Ese intervalo incluye el arranque lento de Ubuntu sin KVM y la espera hasta que el monitor registró la primera respuesta. La medición cubre la reincorporación de extremo a extremo. Los dos errores coinciden temporalmente con el apagado y la medición HTTP por sí sola no establece su causa exacta.

En una prueba posterior se detuvo solo el servicio HTTP de APP A. En 190 s monotónicos el monitor registró 361 solicitudes, 359 HTTP 200 (168 A y 191 B) y 2 errores `000`, con 99,45 % de éxito observado. La latencia exitosa tuvo mediana de 32 ms y p95 de 76 ms. HAProxy registró DOWN y UP separados por 9,71 s en su reloj. APP A confirmó 12,52 s entre parada y arranque del servicio según su propio reloj. Ambas apps quedaron sanas. Los relojes desalineados impiden medir el intervalo entre la parada y la detección usando esas dos fuentes.

## Reproducibilidad y seguridad del repositorio

Los recursos de red y cómputo se declararon con módulos `network` y `compute`, y se registraron en el estado remoto HTTP de GitLab. Sin embargo, para arrancar Ubuntu dentro de Proxmox virtualizado se ejecutó `qm set --kvm 0` y se convirtieron manualmente discos cuyo origen era una imagen QCOW2 etiquetada erróneamente `.raw`. HAProxy, servicios web y UFW se configuraron manualmente. El archivo `infra/envs/dev/cloud-init.yaml` incluido es solo un ejemplo de futura automatización, todavía no conectado al módulo de cómputo.

Las cuatro VM comparten `pve`. El `scsi0` de APP A está en `local-lvm` y el de APP B en `local` (QCOW2). La API confirmó que el disco anterior de APP B permanece en `unused0`. Son almacenes lógicos del mismo host. Tras la migración, el autor volvió a observar balanceo A/B.

## Validaciones y pendientes

- `tofu fmt -check -recursive infra` terminó correctamente.
- `tofu -chdir=infra/envs/dev validate` confirmó que la configuración es válida.
- TFLint 0.66.0 terminó sin advertencias tras declarar `required_version = ">= 1.13.0, < 2.0.0"`.
- Gitleaks 8.30.1 terminó sin detectar filtraciones.

El último plan completo comunicado terminó con código 2 y 0 altas, 4 actualizaciones de `pool_id` y 0 bajas. El diagnóstico autenticado confirmó el objeto remoto cifrado con la configuración PBKDF2/AES-GCM y la lectura por OpenTofu. Se observó rechazo de bloqueo activo. Quedan pendientes una prueba controlada de contención, la confirmación de revocación y rotación del token expuesto y un ciclo completo de IaC en un entorno aislado.

La [auditoría y el plan de verificación](verificacion-tarea2.md) describen la automatización preparada, las comprobaciones pendientes y la secuencia para ensayarla sin aplicar cambios de OpenTofu al laboratorio activo.

El [anexo de verificación](evidencias-verificacion-tarea2.md) registra las consultas de solo lectura a Proxmox, los resultados de SSH, HTTP y failover, y la transcripción del rechazo de bloqueo de GitLab.
