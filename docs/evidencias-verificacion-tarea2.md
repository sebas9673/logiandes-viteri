# Anexo de evidencias de verificación de la Tarea 2

Fecha de verificación: 28/11/2026. Base de código auditada: `16f3404`. Se preservan los dos CSV históricos.

## Plan e inventario de Proxmox

- El último plan completo comunicado por el autor terminó con código 2, `0 to add, 4 to change, 0 to destroy`. Las cuatro diferencias fueron altas en sitio de `pool_id = "logiandes"`. El diagnóstico anterior atribuyó los reemplazos a marcas `tainted`, posteriormente retiradas. No se aplicó el plan.
- La API autenticada confirmó `scsi0` de APP A en `local-lvm:vm-210-disk-0` y APP B en `local:211/vm-211-disk-0.qcow2`, con formato `qcow2` y tamaño de 6 GiB. `unused0` de la VM 211 conserva `local-lvm:vm-211-disk-0`. Ambos almacenes admiten discos y residen en `pve`. El espacio disponible observado fue de aproximadamente 13,84 GiB en `local-lvm` y 13,11 GiB en `local`. El autor volvió a comprobar el balanceo A/B tras migrar APP B.
- En `pve`, la API mostró activos `vmbr0`, `vmbr11`, `vmbr12` y `vmbr21`. Solo `vmbr0` mostró un puerto físico, `nic0`. Las IP de Cloud-Init leídas coinciden con el inventario del registro.

## Acceso y aplicación

Verificación SSH con llave, sin autenticación interactiva, comprobación estricta de claves de host y sin cambiar servicios.

| Destino | Resultado observado |
|---|---|
| Bastión | SSH por llave y sudo desde `192.168.204.1/32`. UFW activo y entrada denegada por defecto. TCP/22 desde el LB quedó bloqueado. |
| APP A y APP B | ProxyJump y sudo por llave. Las reglas UFW aceptan SSH solo desde `10.0.11.3` y `10.0.12.3` respectivamente y HTTP 8080 solo desde `10.0.11.2` y `10.0.12.2`. Se comprobaron los rechazos desde los orígenes inversos. |
| Balanceador | SSH privado vía bastión desde `10.0.11.3/32`, con rechazo de TCP/22 directo desde la red cliente. UFW acepta HTTP desde `192.168.204.0/24`. |
| Frontal HTTP | Ambas apps devolvieron 200 en `/` y `/healthz`. Se validó la configuración de HAProxy, se recargó con `GET /healthz` y se comprobó alternancia A/B. |

Ansible Core 2.21.6 y `community.general` 14.0.1 pasaron `ansible-playbook --syntax-check` en un entorno aislado. El endurecimiento del laboratorio se realizó de forma escalonada con respaldos y rollback temporizado.

Se comprobaron conexiones nuevas con llave y sudo en las cuatro VM, además de rechazo de root, contraseña y teclado interactivo. Se canceló cada rollback tras las verificaciones.

## Bloqueo y cifrado de GitLab

Transcripción proporcionada por el autor a partir de una terminal compartida en ChatGPT. No se dispone de un archivo original verificado.

```text
Error: Error acquiring the state lock
Error message: HTTP remote state already locked:
ID=06b7fc95-8156-4d95-9b17-a56f339f2a1f
Lock Info:
Operation: OperationTypePlan
Who: sebas9673
Version: 1.13.10
Created: 2026-11-28 21:53:20.182 +0000 UTC
```

El rechazo observado acredita que GitLab reconoció un bloqueo activo. El diagnóstico autenticado confirmó un payload cifrado con metadatos de clave y que OpenTofu pudo leerlo con la configuración PBKDF2/AES-GCM. Queda pendiente una prueba controlada de contención y confirmar la revocación y rotación del token expuesto fuera del repositorio.

## Failover histórico

- [Prueba inicial](ha-evidence.csv). 240 solicitudes, 238 HTTP 200, dos errores. Los eventos de VM no coinciden con la ventana de monitoreo.
- [Prueba sincronizada](failover-20261128-015037.csv). 274 solicitudes de 01:50:40 a 01:55:36 UTC, 272 HTTP 200, dos errores y 99,27 % de éxito observado. APP B respondió a 21 solicitudes entre el apagado confirmado y la solicitud de encendido. APP A volvió a responder a las 01:53:42 UTC, 126 s después del encendido confirmado. Ese intervalo incluye el arranque de Ubuntu sin KVM.
- La configuración histórica registrada usó comprobaciones a `/` con `inter=2s`, `fall=2` y `rise=2`. Los CSV no contienen los eventos internos DOWN/UP de HAProxy. Dos comprobaciones consecutivas son necesarias para declarar caída o recuperación. Con comprobaciones instantáneas a intervalos fijos, el intervalo de detección esperado sería aproximadamente 2 a 4 s. En ejecución influyen la fase del muestreo, la duración de cada comprobación y los timeouts. Los 126 s miden la reincorporación observada de extremo a extremo.
- La consulta de las fuentes disponibles de HAProxy en el LB no recuperó transiciones DOWN/UP para la ventana original. No se repitió el apagado.

## Failover del servicio HTTP con health checks nuevos

Se revisaron los tres archivos temporales de la prueba: solicitudes, registro de systemd y registro de HAProxy. En 190 s monotónicos hubo 361 solicitudes, 359 HTTP 200 (168 A, 191 B) y 2 errores `000`, con 99,45 % de éxito observado. Mediana exitosa: 32 ms. P95: 76 ms. Se detuvo y recuperó solo `logiandes-web.service` en APP A y ambas apps quedaron sanas.

| Fuente | Observación |
|---|---|
| HAProxy | DOWN a las 23:22:16.115330 UTC por conexión rechazada. UP a las 23:22:25.826920 UTC con HTTP 200. Intervalo entre eventos: 9,71 s. |
| systemd de APP A | Parada confirmada a las 23:10:29.364354 UTC. Arranque confirmado a las 23:10:41.881790 UTC. Intervalo interno: 12,52 s. |
| Monitor | Dos errores `000`. El reloj UTC retrocedió cinco veces y el intervalo entre el primer y último registro UTC fue 177,988 s. |

Los relojes de las tres fuentes no estaban sincronizados. Se usan intervalos de un mismo reloj. El valor de 9,71 s mide el tiempo entre DOWN y UP del balanceador.

## Validaciones estáticas

- OpenTofu 1.13.10: `fmt -check -recursive infra` y `validate` correctos. TFLint 0.66.0 sin advertencias.
- Gitleaks 8.30.1 no detectó filtraciones en el historial ni en los archivos vigentes escaneados.

## Rúbrica oficial

Fuente: transcripción de la consigna de UDLA MASC0003-8 proporcionada por el autor. Son cinco criterios de 20 puntos cada uno.

| Criterio | Descriptor del nivel EXCELENTE |
|---|---|
| Aplicación de infraestructura como código | Implementa módulos reutilizables y parametrizados de red y cómputo; despliega y destruye el entorno íntegramente con OpenTofu/Terraform y validaciones correctas. |
| Segmentación de red y redundancia | Configura subred pública, privadas de aplicación y de datos, dos nodos en zonas/hosts distintos y balanceador con comprobaciones de salud operativas. |
| Seguridad de acceso y gestión del estado | Implementa bastión, SSH solo por llaves, bloqueo de root, firewall mínimo, estado remoto bloqueado y protegido y verificación sin secretos en Git. |
| Pruebas de tolerancia a fallos y análisis | Ejecuta prueba controlada de caída y recuperación, registra solicitudes, detección y reincorporación, interpreta métricas y justifica ajustes de health checks. |
| Informe técnico y trazabilidad del repositorio | Entrega PDF claro con diagramas, reglas, resultados y enlace al repositorio etiquetado; documenta coherencia con la Tarea 1 y actualiza ADR cuando corresponde. |

La Ruta B admite Proxmox con separación lógica de redes y almacenes y exige documentar la limitación del host único. APP A y APP B usan bridges y almacenes lógicos diferentes sobre `pve`.
