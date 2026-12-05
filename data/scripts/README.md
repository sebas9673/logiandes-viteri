# Tarea 3 — Medición reproducible de failover

El generador registró los ensayos reales [asíncrono](../evidencias/t3-async-01/) y [síncrono](../evidencias/t3-sync-01/). Mide escrituras SQL confirmadas desde el cliente. La selección del modo, la parada del líder y su reincorporación se gestionan fuera del generador.

## Dependencia

En el equipo que ejecutará las pruebas, con Python 3.10 o superior:

```bash
python -m pip install -r data/scripts/requirements.txt
```

Configurar localmente `PG_TEST_DSN` con un usuario autorizado de **una base exclusiva de pruebas de LogiAndes**, apuntando al endpoint RW (que sigue al primario). **No guardar ni imprimir contraseñas en Git, comandos compartidos o capturas. No apuntar a Inter360/DDEV.** Los comandos usan `--expected-db` para impedir errores de destino.

## Reproducción en una base de pruebas

1. Preparar la tabla independiente (hacerlo una sola vez):

   ```bash
   python data/scripts/failover_probe.py init --expected-db logiandes_t3
   ```

2. Usar la [configuración dinámica de Patroni](../../docs/registro-tarea3.md#configuración-dinámica-de-patroni) para seleccionar el modo en una ventana de prueba autorizada. Comprobar el líder y el estado de la réplica con `patronictl list` y `SELECT application_name, state, sync_state FROM pg_stat_replication;` en el primario. Para el ensayo síncrono, esperar una réplica en `streaming` con `sync_state=sync`. En el equipo de pruebas iniciar la carga con la duración y el período de la corrida asíncrona original:

   ```bash
   python data/scripts/failover_probe.py run --expected-db logiandes_t3 --mode async --out ./t3-async-repeticion --duration-sec 120 --period-ms 200
   ```

3. Mientras sigue la carga, en el líder de la prueba detener `logiandes-patroni` con `docker stop -t 1 logiandes-patroni`. Mantener disponible el generador y el endpoint RW al perder al líder. Inmediatamente después de confirmar la caída, registrar el marcador desde otra terminal del **mismo equipo y sistema operativo que ejecuta el generador**:

   ```bash
   python data/scripts/failover_probe.py mark --out ./t3-async-repeticion --event fallo_confirmado
   ```

   Esta marca es manual y su precisión debe contrastarse con los logs del clúster. Las dos terminales deben estar en el **mismo sistema operativo**, porque los tiempos monotónicos no se comparan entre diferentes máquinas.

4. Esperar el final de la ejecución. Con el endpoint RW ya apuntando al nuevo primario:

   ```bash
   python data/scripts/failover_probe.py report --out ./t3-async-repeticion
   ```

5. Reincorporar el nodo detenido bajo Patroni y comprobar que la réplica vuelva a `streaming` antes de cambiar de modo. Para el ensayo síncrono usar `--mode sync --duration-sec 180 --period-ms 200` y un directorio nuevo, por ejemplo `./t3-sync-repeticion`. Usar esa misma ruta en `mark` y `report`. Cada corrida tiene un UUID propio. Las carpetas de evidencias publicadas se conservan intactas.

## Datos y límites de interpretación

- `intentos.csv`: cada operación, ACK (INSERT confirmado), error sin ACK, tiempo UTC, tiempo monotónico y latencia observada en el cliente. El archivo se sincroniza a disco después de cada intento.
- `marcadores.csv`: marca manual del fallo confirmado (no sustituye logs de Patroni/hipervisor).
- `resumen.json`: número e identificadores de ACK ausentes en el nuevo primario, RTO observado desde el marcador al primer ACK posterior, p95 de escrituras con ACK (antes del fallo y total) y RPO temporal **aproximado**, cuando puede estimarse.
- **RPO principal** de la consigna: cantidad e identificadores de escrituras **confirmadas al cliente** que no existen tras el failover. Un error de conexión no se considera ACK perdido.
- **P95 de escritura**: solo `INSERT` exitosos, medidos desde el cliente; no equivale al p95 de la API HTTP. Los intentos sin confirmación se contabilizan por separado.
- La variable `--mode` **etiqueta** la corrida; no cambia la configuración PostgreSQL. Registrar pruebas externas (`patronictl list`, `pg_stat_replication`, configuración) que acrediten el modo utilizado.
- El RTO depende de registrar el fallo casi al mismo tiempo que ocurre. Para el informe, cruzar el marcador con el timestamp real del evento y del primer ACK recuperado.
- El RPO temporal no es el tiempo de restauración PITR. La restauración y el archivado WAL se prueban por separado con pgBackRest.

- `finalizado.txt`: el generador lo escribe cuando termina la carga. En el ensayo síncrono se creó manualmente tras comprobar que el proceso había terminado, para generar el resumen a partir de los CSV originales.

El ensayo asíncrono registró 460 ACK, 0 perdidos, RTO de 10,051 s y p95 SQL de 16,471 ms. El síncrono registró 732 ACK, 0 perdidos, RTO de 16,276 s y p95 SQL de 18,119 ms. Estas mediciones corresponden a las corridas del laboratorio.
