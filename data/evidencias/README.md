# Evidencias de Tarea 3

Este índice reúne las evidencias publicadas de la Tarea 3. Para la metodología y los límites de interpretación, véase el [registro técnico](../../docs/registro-tarea3.md).

- [t3-async-01](t3-async-01/): ensayo asíncrono con el generador en APP B.
- [t3-sync-01](t3-sync-01/): ensayo síncrono con el generador en APP A.
- [patroni-list.txt](patroni-list.txt): captura de Patroni con APP A como líder y APP B como réplica síncrona en `streaming`, con retraso reportado de cero.
- [pgbackrest-info.txt](pgbackrest-info.txt): estado de la stanza, cifrado, rango WAL archivado y respaldos completo y diferencial.
- [pitr-verificacion.txt](pitr-verificacion.txt): consulta que devolvió `DATO_A_RECUPERAR` en la instancia restaurada. La cronología, los tiempos y la ampliación de disco se describen en el registro técnico.

Cada corrida contiene `intentos.csv`, `marcadores.csv`, `run.json`, `resumen.json` y `finalizado.txt`. En el ensayo síncrono se creó manualmente el archivo de cierre tras comprobar que el proceso había terminado. Los intentos, el marcador de caída y el cotejo de ACK corresponden a esa corrida.
