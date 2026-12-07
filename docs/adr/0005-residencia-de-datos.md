# ADR 0005 — Residencia de datos

**Proyecto:** LogiAndes  
**Estado:** Aceptado para el laboratorio; pendiente de evaluación legal y operativa antes de producción  
**Fecha:** 07/12/2026

## Contexto

LogiAndes necesita guardar documentos operativos, fotografías, firmas y respaldos de PostgreSQL. Estos datos pueden contener información personal, por lo que se requieren controles de acceso, cifrado, conservación y recuperación. El laboratorio utiliza dos nodos MinIO con cuatro unidades sobre la misma infraestructura Proxmox, con codificación de borrado `EC:2`. Vault y KES gestionan las claves utilizadas por SSE-KMS.

La infraestructura local del laboratorio **no acredita por sí sola residencia física en Ecuador**. Esta decisión describe la arquitectura prevista y los riesgos que deberán comprobarse en producción.

## Alternativas y compensaciones

| Alternativa | Ventajas | Costos, riesgos y recuperación |
|---|---|---|
| Solo local | Menor latencia dentro de la red privada; custodia directa de objetos y claves | Requiere inversión y operación propias. Las cuatro unidades comparten el mismo host Proxmox: no hay DR ante una falla total del sitio |
| Solo nube extranjera | Permite separar físicamente el almacenamiento; facilita una estrategia de DR | Transferencia internacional de datos personales, costos variables de almacenamiento, solicitudes y salida de datos; dependencia de red y proveedor |
| Mixta | Operación de baja latencia en MinIO y copia de respaldos de base de datos fuera del sitio | Administración de dos destinos, costos locales más nube y necesidad de validar qué conjuntos de datos cuentan realmente con copia externa |

## Decisión

Para el laboratorio se elige el **esquema mixto**: MinIO para `documentos`, `evidencias` y `pg-backups`, con AWS S3 `us-east-1` como destino externo ya existente para respaldos y WAL de PostgreSQL.

El destino habitual de AWS permaneció funcionando. La integración de MinIO con pgBackRest se ejecutó usando una **configuración aislada**, sin reemplazar de forma permanente el repositorio de producción; los segmentos WAL necesarios se transfirieron manualmente para la verificación. Por tanto, **no se ha demostrado una replicación automática continua AWS ↔ MinIO** ni una copia externa de documentos o evidencias.

La elección mantiene coherencia con la adenda de virtualización local del ADR-0003: la solución híbrida original en AWS sigue siendo una hipótesis de producción, no un despliegue validado. La región y localización física definitivas quedan sujetas a una decisión posterior.

## Inventario y custodia de claves

| Dato | Bucket | Clave KMS predeterminada | Datos personales | Retención | Residencia prevista |
|---|---|---|---|---|---|
| Guías y facturas | `documentos` | `clave-documentos-2` | Sí: nombres, identificaciones, RUC, direcciones | Conforme a las obligaciones documentales/tributarias aplicables; plazo exacto por definir | MinIO local del entorno operativo |
| Fotografías y firmas de entrega | `evidencias` | `clave-evidencias-1` | Sí: imágenes, firmas y datos asociados | Según finalidad y política de conservación por aprobar | MinIO local del entorno operativo |
| PostgreSQL y WAL | `pg-backups` | `clave-respaldos-1` | Posibles datos personales de la base | Dos FULL **observados** y WAL `037/038`; no equivale a una retención automática validada | MinIO local + destino AWS S3 existente |

**Jerarquía:** Vault persistente (almacén de claves y tránsito de KES) → KES → claves SSE-KMS por dominio → claves de datos usadas en objetos MinIO. El cambio de la clave predeterminada **no recifra retroactivamente** los objetos existentes. La clave `clave-documentos-1` se conserva para los objetos cifrados con ella y `clave-documentos-2` se aplica por defecto a nuevos objetos de `documentos`.

Los respaldos FULL `20261207-010630F` y `20261207-013249F` se escribieron en MinIO **antes** de configurar SSE-KMS predeterminado en `pg-backups`. Su cifrado de repositorio pgBackRest `AES-256-CBC` está confirmado; no debe afirmarse que esos objetos recibieron retroactivamente SSE-KMS.

Vault utiliza `storage "file"` sobre el bastión, TLS con CA del laboratorio y sello Shamir 1/1 (solo apropiado para esta práctica). Se verificó `Initialized=true` y `Sealed=false`. Las claves privadas, secretos AppRole y material de desellado se mantienen fuera del repositorio.

## LOPDP y recuperación ante desastres

La Ley Orgánica de Protección de Datos Personales (LOPDP) y su reglamento obligan a revisar las bases legales, medidas de seguridad, relaciones contractuales y condiciones aplicables a las transferencias internacionales antes de usar almacenamiento en otra jurisdicción. No se concluye que el esquema propuesto satisfaga automáticamente los requisitos legales.

Antes de producción se deberán definir: ubicación geográfica exacta, responsables y encargados, garantías para transferencias, contratos, plazos de conservación y eliminación, clasificación de datos, RTO/RPO, pruebas periódicas de recuperación, costos de transferencia y almacenamiento, custodia y respaldo de las claves de Vault, y copia fuera del sitio para `documentos` y `evidencias` si el análisis de riesgos la exige.

## Evidencias y límites verificados el 07/12/2026

- MinIO: dos nodos, cuatro unidades en línea, paridad `EC:2`. Teóricamente, hasta dos unidades perdidas para lectura y una para escritura según la distribución; **no se realizó una pérdida física de disco**. Se montó `APP B /srv/minio/d2` temporalmente como solo lectura y continuaron operaciones S3; posteriormente volvió a `rw`. MinIO siguió informando cuatro unidades en línea.
- TLS: consulta HTTPS de MinIO con CA confiable, Vault consultado mediante su CA; Vault y KES `active`.
- IAM: una cuenta de respaldos listó `pg-backups` correctamente y recibió `Access Denied` al intentar listar `documentos`.
- pgBackRest: FULL `20261207-013249F`, `verify` completado, restauración aislada de 1.281 archivos y arranque PostgreSQL en puerto `5544`, con WAL `037/038` reproducidos; instancia de prueba detenida sin cambiar Patroni.
- La política activa `logi-backups` **aún permite `s3:DeleteObject`** en objetos de `pg-backups` para el funcionamiento observado de pgBackRest. Esta excepción no cumple íntegramente el requisito de una cuenta de respaldos sin borrado. Separar las operaciones de mantenimiento/expiración y comprobar un permiso de eliminación limitado es trabajo pendiente; no se ha aplicado esa restricción.
- El repositorio contiene configuraciones y políticas sin archivos de credenciales; la reconstrucción íntegra de VMs, certificados y claves sigue requiriendo procedimientos manuales y material que deliberadamente no se versiona.

## Referencias del proyecto

- [Configuración, pruebas y límites de la Tarea 4](../../storage/README.md)
- [ADR-0003: modelo de despliegue](0003-modelo-de-despliegue.md)
- [Entregable 4 de GitHub](https://github.com/sebas9673/logiandes-viteri/tree/entregable-4)
