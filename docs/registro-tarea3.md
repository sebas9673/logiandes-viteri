# LogiAndes — Registro técnico de la Tarea 3

**Ruta A:** PostgreSQL 16.16, Patroni 4.1.5, pgBackRest 2.60.1 y etcd. Reutiliza las cuatro VMs del laboratorio de Tarea 2.

## Arquitectura y controles

- **APP A**, VM 210: `10.0.21.10`, PostgreSQL/Patroni y miembro etcd.
- **APP B**, VM 211: `10.0.21.11`, PostgreSQL/Patroni y miembro etcd.
- **LB**, VM 212: `10.0.21.2:5432` RW (Patroni `/primary`), `10.0.21.2:5433` RO (Patroni `/replica`). Mantiene el balanceador HTTP de Tarea 2.
- **Bastión**, VM 213: `10.0.21.3`, tercer miembro etcd.
- **Datos** en `vmbr21`, separado de aplicación `vmbr11` y `vmbr12`.
- TLS configurado en PostgreSQL, versión mínima TLS 1.2; `pg_hba` con SCRAM-SHA-256 y rangos autorizados. Se probó escritura por RW y rechazo de escritura por RO.

## Archivado WAL y respaldos

Almacenamiento S3 provisional: bucket `logiandes-pgbackrest-viteri`, región `us-east-1`. pgBackRest usa AES-256-CBC, `repo1-retention-full=2`. Patroni guarda `archive_mode=on`, `archive_timeout=30s` y `archive_command=pgbackrest --stanza=logiandes archive-push %p`. `pgbackrest check` confirmó envío de WAL a S3, incluido `000000070000000000000025` el 05/12/2026.

| Tipo | Etiqueta | Tamaño / tiempo | Resultado |
|---|---|---|---|
| FULL | `20261204-235426F` | 22,4 MB; 172,507 s; 976 archivos | Correcto |
| Diferencial | `20261204-235426F_20261205-004651D` | 1,2 MB; 29,362 s | Correcto |

Se incluye un script simple para **diferencial lunes-sábado y completo los domingos**; se ejecuta solo en el líder y requiere instalar el cron en ambas VM. No se declara activo hasta comprobar la instalación. Credenciales S3 y clave AES no se versionan.

## Ensayos de failover

| Indicador | Asíncrono | Síncrono |
|---|---:|---:|
| Intentos | 584 | 874 |
| ACK confirmados | 460 | 732 |
| Errores sin ACK | 124 | 142 |
| ACK perdidos | 0 | 0 |
| RTO desde marcador (s) | 10,051 | 16,276 |
| RPO temporal aproximado (s) | 0,0 | 0,0 |
| p95 antes de caída (ms) | 20,256 | 32,289 |
| p95 total (ms) | 16,471 | 18,119 |

La carga se ejecutó por endpoint RW y se detuvo abruptamente el contenedor del líder con `docker stop -t 1`. El script cotejó ACK del archivo del cliente con filas presentes tras promoción. El ensayo asíncrono marcó el fallo `01:17:22.406 UTC` y primer ACK `01:17:32.456 UTC`. El síncrono marcó `01:51:10.443 UTC` y primer ACK `01:51:26.719 UTC`. Previamente se comprobó `app-a|sync`.

**Limitaciones:** un ensayo por modo; marcas de caída manuales; el p95 es de cliente SQL, no de API HTTP. El proceso síncrono terminó sin crear `finalizado.txt`; ese único archivo de cierre se escribió posteriormente para calcular el informe sobre los registros CSV reales. El antiguo líder necesitó `pg_rewind` al reincorporarse. Se corroboraron `streaming` y lag cero cuando se estabilizó.

## PITR aislado

Se insertó `id=1, dato='DATO_A_RECUPERAR'` en `logiandes_t3.t3_pitr_control`. Objetivo UTC: **`2026-12-05 01:58:23.689004+00`**. Se ejecutó `DELETE ... WHERE id=1 RETURNING *` (una fila afectada) y `pg_switch_wal`; el archivado posterior se comprobó con `pgbackrest check`.

Se restauró FULL+diferencial con `pgbackrest --type=time --target='2026-12-05 01:58:23.689004+00' --target-action=promote --archive-mode=off restore` sobre `/opt/logiandes/pitr` en APP B, sin modificar los datos del clúster. La fase de restauración de archivos duró **2m05,055 s** (medición `time`). PostgreSQL se inició de manera independiente en localhost puerto `5544` para aplicar WAL y validar el registro.

El primer arranque alcanzó el objetivo, pero falló por **`No space left on device`**. Se amplió el disco de VM 211 en Proxmox y el filesystem quedó con ~4,0 GB libres. Se reinició el mismo contenedor PITR y se completó la recuperación. La última transacción aplicada antes del objetivo tenía hora `01:58:23.672013 UTC`. A las **`02:12:25.464982 UTC`** la consulta en la copia restaurada devolvió `1 | DATO_A_RECUPERAR`.

El tiempo entre el inicio de restauración de archivos a las `02:00:28.704 UTC` y la validación a las `02:12:25.465 UTC` fue **aprox. 11m57s**, **incluyendo intervención humana para ampliar disco y reiniciar**. Es una duración integral observada con incidencia, no el tiempo técnico normal de un PITR limpio. El registro previo al DELETE se recuperó; no hay medición independiente de pérdida temporal transaccional para PITR.

## Comparación con Tarea 1

| Prueba | Objetivo | Asíncrono | Síncrono | Observación |
|---|---|---|---|---|
| RTO primario | ≤30 min | 10,051 s | 16,276 s | Cumple en los dos ensayos (marcador manual) |
| RPO primario | ≤1 min | 0 ACK perdidos | 0 ACK perdidos | Cumple en las dos muestras |
| p95 API | <400 ms | 16,471 ms SQL | 18,119 ms SQL | No es comparable directamente con API |
| PITR | recuperación antes del DELETE | — | — | Recuperó el registro en copia aislada |
| Tiempo PITR | medir | 2m05s archivos; ~11m57s con incidente | — | Separar tiempos y explicar disco lleno |

## Evidencias que deben adjuntarse al repositorio

- Carpetas **originales**, sin alterar: `t3-async-01` desde APP B y `t3-sync-01` desde APP A; ambas en `data/evidencias/`.
- `patronictl list` y `pgbackrest --stanza=logiandes info` reales (recopilar sin secretos).
- Salida del `DELETE 1`, objetivo, `restore completed successfully`, incidencia de disco y consulta que devuelve `DATO_A_RECUPERAR`.
- Configuración de Patroni, pgBackRest, HAProxy, script y política cron versionadas.

## Limitaciones y continuidad

La alta disponibilidad cubre primario y réplica pero no todo el host Proxmox ni el balanceador. La política S3 es provisional; los costes/objetos deben revisarse y limpiar recursos al terminar el proyecto si ya no se requieren. No publicar claves ni archivos de entorno. No dar por terminada la automatización de respaldos hasta instalar y comprobar cron en los dos nodos.
