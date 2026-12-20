# ADR-0004 — Modo de replicación de PostgreSQL

**Estado:** Aceptado para el laboratorio de la Tarea 3  
**Fecha:** 2026-12-05

## Contexto

LogiAndes fijó un RTO ≤ 30 min y un RPO ≤ 1 min para sus pedidos. En la Tarea 3 se desplegó PostgreSQL 16 con Patroni en APP A y APP B, con etcd de tres miembros. Patroni coordina la elección del líder y HAProxy dirige el tráfico RW al primario. Se realizaron ensayos reales de caída del líder bajo carga de escritura. Antes del ensayo síncrono se verificó `app-a|sync` en `pg_stat_replication`.

| Indicador | Asíncrono | Síncrono |
|---|---:|---:|
| RTO observado | 10,051 s | 16,276 s |
| RPO temporal aproximado en la muestra | 0,0 s | 0,0 s |
| ACK confirmados perdidos | 0 | 0 |
| p95 de INSERT confirmado (corrida completa) | 16,471 ms | 18,119 ms |
| Intentos / ACK / errores sin ACK | 584 / 460 / 124 | 874 / 732 / 142 |

## Alternativas

- **Asíncrona:** permite confirmar sin esperar el acuse de la réplica, reduciendo dependencia y posiblemente latencia. Existe riesgo de pérdida de transacciones confirmadas si falla el líder con WAL todavía no replicado.
- **Síncrona:** aumenta la protección de transacciones confirmadas cuando existe una réplica elegible. Requiere más coordinación y puede afectar latencia y disponibilidad de escritura, dependiendo de la política Patroni.
- **Mixta:** usar `synchronous_commit` distinto por operación, reservando mayor protección para pedidos y menor latencia para telemetría no crítica. No fue ensayada en esta entrega.

## Decisión

Se adopta **`synchronous_mode: true`** en Patroni para las transacciones críticas de pedidos. La prueba verificó una réplica efectiva con `sync_state=sync` y, tras detener el primario bajo carga, no registró ACK perdidos. La muestra síncrona tuvo p95 1,648 ms superior (≈10 %) y RTO 6,225 s mayor que la asíncrona. Es una elección de laboratorio; estos dos ensayos no permiten atribuir diferencias exclusivamente al modo de replicación ni garantizan RPO cero para cualquier fallo.

## Consecuencias y seguimiento

- Una sola réplica mantiene capacidad limitada ante fallos múltiples. Debe definirse la política de disponibilidad cuando no quede una réplica síncrona elegible; `synchronous_mode_strict` no se activó expresamente en esta prueba.
- Conservar WAL archivado, respaldos cifrados y procedimientos PITR. En la Tarea 4 se revisará el almacenamiento de objetos definitivo.
- El RTO registrado se mide entre un **marcador manual** de caída y el primer ACK posterior, no desde una sonda automática del hipervisor.
- Los valores p95 son de **INSERT SQL** vistos por el generador, no latencias de la API HTTP (<400 ms, objetivo separado).
- El archivo `finalizado.txt` del ensayo síncrono se creó manualmente al encontrar el proceso terminado. El marcador original, los 874 intentos CSV y el cotejo de ACK proceden de la prueba real.
- Repetir mediciones antes de aplicar estos valores como SLO productivos.

**Evidencias publicadas.** [Registro y configuración dinámica](../registro-tarea3.md), [ensayo asíncrono](../../data/evidencias/t3-async-01/) y [ensayo síncrono](../../data/evidencias/t3-sync-01/).

**Adenda del Proyecto Final, 19/12/2026.** El ensayo síncrono registró 581 intentos, 573 ACK, 8 errores y cero ACK perdidos. Se observaron 5,264315 s desde el primer error hasta el primer ACK recuperado. El RTO de 0,034 s calculado desde el marcador manual se midió después de haber recuperado un ACK. Al cierre APP A quedó como Leader y APP B Sync Standby, lag 0. [Cierre técnico](../proyecto-final/resultados.md#19-de-diciembre-de-2026)

**Referencia técnica:** https://patroni.readthedocs.io/en/latest/replication_modes.html
