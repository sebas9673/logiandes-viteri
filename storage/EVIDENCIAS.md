# Evidencias observadas — Tarea 4 (07/12/2026)

El informe de ocho páginas reúne las verificaciones. Este registro describe salidas **efectivamente observadas** en el laboratorio y evita confundirlas con capacidades teóricas o pasos pendientes.

## MinIO y continuidad

- `mc admin info logi`: dos nodos, cuatro unidades en línea, cero fuera de línea, `EC:2`.
- `APP B`: `mount -o remount,ro /srv/minio/d2`, y `findmnt` confirmó `ro`. Desde APP A, `mc cat` y `mc cp` al bucket `documentos` funcionaron mientras duró la restricción. `APP B`: `mount -o remount,rw /srv/minio/d2`; `findmnt` confirmó `rw`.
- **Alcance:** prueba de lectura/escritura frente a filesystem de una unidad montado `ro`; no se desprendió disco, no se mató el proceso MinIO y no se informó ninguna unidad offline.
- MinIO HTTPS `https://10.0.21.10:9000/minio/health/live` respondió `200` con CA confiable.

## Buckets e IAM

- `documentos`: versionado; cuota 954 MiB; clave SSE-KMS predeterminada `clave-documentos-2`.
- `evidencias`: cuota 238 MiB; clave `clave-evidencias-1`.
- `pg-backups`: versionado; cuota 1,9 GiB; clave `clave-respaldos-1`.
- `mc admin user ls logi`: `auditoria-parent`, `backups-parent`, `documentos-parent`, `evidencias-parent` asignados a políticas individuales.
- Cuenta de servicio de respaldos: `mc ls prueba/pg-backups` devolvió `prueba-permisos.txt` y `repo/` (permitido); `mc ls prueba/documentos` devolvió `Access Denied` (denegado).
- `backups.json` contiene `DeleteObject` en `pg-backups/*`. **No se verificó la denegación de borrado de backups; está pendiente corregir esa capacidad sin romper pgBackRest.**

## Vault y KES

- Bastión `sudo systemctl is-active vault kes`: `active`, `active`.
- Vault TLS en `10.0.21.3:8200`, KES en `10.0.21.3:7373`.
- `sudo env VAULT_ADDR=https://10.0.21.3:8200 VAULT_CACERT=/opt/logiandes/vault/certs/ca.crt vault status`: `Initialized true`, `Sealed false`, `Storage Type file`, Vault `1.21.4`, `HA Enabled false`, Shamir `Total Shares 1 / Threshold 1`.
- Claves configuradas: `clave-documentos-2`, `clave-evidencias-1`, `clave-respaldos-1`; `clave-documentos-1` conservada para objetos anteriores. La rotación de predeterminada no implica recifrado histórico.

## pgBackRest (repositorio MinIO aislado)

- `stanza: logiandes`, `status: ok`, `cipher: aes-256-cbc`.
- FULL `20261207-013249F`: del `2026-12-07 01:32:49 UTC` al `01:37:19 UTC`, tamaño base 29,9 MB; copia 4 MB.
- WAL copiados desde el AWS habitual a MinIO aislado: `000000080000000000000037` y `000000080000000000000038`.
- `pgbackrest ... verify` terminó con `completed successfully` sobre el FULL `20261207-013249F`.
- Restauración a `/tmp/logiandes-restore-test`: 1.281 archivos recuperados.
- PostgreSQL iniciado con recuperación separada en puerto `5544`; alcanzó estado consistente, recibió/reprodujo WAL y, tras reanudar, `pg_is_in_recovery()` devolvió `false`. La instancia aislada se detuvo; no se detuvo ni alteró Patroni.
- Al cierre, `pgbackrest info` listaba dos FULL: `20261207-010630F` y `20261207-013249F`, junto a WAL min/max `037`–`038`.
- **Límite de cifrado:** los FULL anteceden la configuración SSE-KMS predeterminada del bucket; su `AES-256-CBC` de pgBackRest está confirmado. No se ha verificado que esos FULL tengan SSE-KMS retroactivo.

## Repositorio y alcance

El tag `entregable-4` inicialmente apuntó al commit `ca09e3cf0bd7484e834459dd9fa168e78189d426`. Este registro amplía la documentación posterior y deberá incorporarse al commit final y a la **misma etiqueta** para que el enlace del informe resuelva correctamente.
