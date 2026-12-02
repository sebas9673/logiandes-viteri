# Tarea 3 — Medición reproducible de failover

Script **preparatorio** para registrar ACK del cliente, fallos y latencia de escritura. No despliega Patroni, no cambia el modo de replicación, no provoca fallos y no ejecuta limpieza. Se adaptará a la **Guía de laboratorio 3** cuando esté disponible.

## Dependencia

En el equipo que ejecutará las pruebas, con Python 3.10 o superior:

```bash
python -m pip install -r data/scripts/requirements.txt
```

Configurar localmente `PG_TEST_DSN` con un usuario autorizado de **una base exclusiva de pruebas de LogiAndes**, apuntando al endpoint RW (que sigue al primario). **No guardar ni imprimir contraseñas en Git, comandos compartidos o capturas. No apuntar a Inter360/DDEV.** Los comandos usan `--expected-db` para impedir errores de destino.

## Secuencia prevista (una vez desplegado el cluster)

1. Preparar la tabla independiente (hacerlo una sola vez):

   ```bash
   python data/scripts/failover_probe.py init --expected-db logiandes_t3
   ```

2. Confirmar por separado que el modo de replicación corresponde a lo que se pretende medir. En una terminal del **mismo equipo de pruebas** ejecutar:

   ```bash
   python data/scripts/failover_probe.py run --expected-db logiandes_t3 --mode async --out data/evidencias/async-01 --duration-sec 180
   ```

3. Mientras sigue la carga, provocar la falla según la guía del profesor. **Inmediatamente después de confirmar la caída real**, desde otra terminal del **mismo equipo**, marcar el instante:

   ```bash
   python data/scripts/failover_probe.py mark --out data/evidencias/async-01 --event fallo_confirmado
   ```

   Esta marca es manual y su precisión debe contrastarse con los logs del clúster. Las dos terminales deben estar en el **mismo sistema operativo**, porque los tiempos monotónicos no se comparan entre diferentes máquinas.

4. Esperar el final de la ejecución. Con el endpoint RW ya apuntando al nuevo primario:

   ```bash
   python data/scripts/failover_probe.py report --out data/evidencias/async-01
   ```

5. Repetir con el modo `sync` y un directorio **nuevo** (`data/evidencias/sync-01`). Cada corrida usa un UUID diferente: no mezclar datos de pruebas.

## Datos y límites de interpretación

- `intentos.csv`: cada operación, ACK (INSERT confirmado), error sin ACK, tiempo UTC, tiempo monotónico y latencia observada en el cliente. El archivo se sincroniza a disco después de cada intento.
- `marcadores.csv`: marca manual del fallo confirmado (no sustituye logs de Patroni/hipervisor).
- `resumen.json`: número e identificadores de ACK ausentes en el nuevo primario, RTO observado desde el marcador al primer ACK posterior, p95 de escrituras con ACK (antes del fallo y total) y RPO temporal **aproximado**, cuando puede estimarse.
- **RPO principal** de la consigna: cantidad e identificadores de escrituras **confirmadas al cliente** que no existen tras el failover. Un error de conexión no se considera ACK perdido.
- **P95 de escritura**: solo `INSERT` exitosos, medidos desde el cliente; no equivale al p95 de la API HTTP. Los intentos sin confirmación se contabilizan por separado.
- La variable `--mode` **etiqueta** la corrida; no cambia la configuración PostgreSQL. Registrar pruebas externas (`patronictl list`, `pg_stat_replication`, configuración) que acrediten el modo utilizado.
- El RTO depende de registrar el fallo casi al mismo tiempo que ocurre. Para el informe, cruzar el marcador con el timestamp real del evento y del primer ACK recuperado.
- El RPO temporal no es el tiempo de restauración PITR. La restauración y el archivado WAL se prueban por separado con pgBackRest.

El script no puede verificarse contra el clúster hasta que este exista. No se han generado resultados experimentales.
