# Tarea 4 — Almacenamiento de objetos seguro y claves

**Estado:** Implementación y pruebas funcionales en laboratorio; no es un despliegue desatendido de producción. Fecha de verificación: 07/12/2026.

Este directorio documenta lo que realmente se implementó. No contiene credenciales de MinIO, claves privadas, certificados de CA privada, claves de desellado ni secreto AppRole.

## Topología probada

| Componente | Ubicación | Acceso |
|---|---|---|
| MinIO nodo A, dos unidades | VM 210 `logi-app-a` | `10.0.21.10:9000` HTTPS |
| MinIO nodo B, dos unidades | VM 211 `logi-app-b` | `10.0.21.11:9000` HTTPS |
| Vault persistente (`file`), KES | VM 213 `logi-bastion` | Vault `10.0.21.3:8200`; KES `10.0.21.3:7373` |
| PostgreSQL/Patroni | APP A / APP B | Red de datos `vmbr21`, `10.0.21.0/24` |

Cada APP dispone de dos discos de 2 GB montados en `/srv/minio/d1` y `/srv/minio/d2`. Los datos se presentan al contenedor por `/data1` y `/data2`. `compose.yml` utiliza la imagen `RELEASE.2025-09-07T16-13-09Z`, `network_mode: host`, TLS y paridad `EC:2`. Los dos nodos comparten un único host Proxmox: eso sigue siendo un punto de fallo.

**Paridad `EC:2`:** con cuatro unidades, el diseño contempla hasta dos fallas de unidad para lectura y una para escritura. La prueba de laboratorio **no desconectó** unidades: se remonta temporalmente `d2` de APP B en modo `ro`, se verifican lectura y escritura S3 y se devuelve el montaje a `rw`. MinIO reportó cuatro unidades en línea durante la comprobación. No se afirma una caída física demostrada.

## Archivos del repositorio

- `compose.yml`: configuración aplicada a MinIO (referencias a rutas del laboratorio).
- `minio.env.example`: **solo nombres de variables**, sin credenciales; crear un `minio.env` privado en cada nodo.
- `vault/vault.hcl`: Vault con TLS y persistencia `file`.
- `kes/config.yml.example`: configuración de KES sin `approle.id` ni `approle.secret` reales.
- `policies/*.json`: cuatro políticas **activas al cierre**, incluida la excepción de borrado de respaldos.
- `scripts/verificar-minio.sh` y `scripts/verificar-vault-kes.sh`: comprobaciones **de solo lectura**, requieren servicios desplegados y credenciales locales apropiadas; no instalan ni modifican servicios.
- `EVIDENCIAS.md`: salidas observadas, fechas, límites y comprobaciones de pgBackRest.

## Preparación y reproducibilidad

1. Aprovisionar APP A, APP B y bastión según `infra/`; asegurar enrutamiento por `vmbr21`, dos unidades de disco por APP y los puntos de montaje. La infraestructura de Tarea 2 no reconstruye automáticamente todo el laboratorio con un solo `tofu apply`.
2. Generar y custodiar fuera de Git una autoridad certificadora y los certificados/llaves TLS de MinIO, Vault y KES, con SAN para las direcciones utilizadas. Instalar el certificado CA de confianza donde se usen los clientes HTTPS.
3. Preparar en ambos nodos `minio.env` a partir del ejemplo, con identidad root exclusiva del laboratorio y configuración KES; restringir sus permisos. Montar los certificados en `/opt/logiandes/minio/certs` y colocar `compose.yml` en `/opt/logiandes/minio/`.
4. Preparar Vault persistente en bastión con `vault/vault.hcl`, inicializar una vez y custodiar las claves de desellado **fuera de Git**. Instalar KES con su configuración y AppRole autorizado, gestionando las credenciales mediante un mecanismo protegido.
5. Iniciar primero Vault y KES, después MinIO en APP A y APP B. Verificar el clúster, TLS, buckets, cuotas, versionado, políticas y KMS con los comandos de los scripts. Los buckets fueron `documentos` (cuota 954 MiB, versionado), `evidencias` (238 MiB) y `pg-backups` (1,9 GiB, versionado).
6. Registrar las identidades y las políticas por servicio de manera no administrativa: `documentos-parent`, `evidencias-parent`, `backups-parent` y `auditoria-parent`. Un perfil auditor dispone de lectura sobre los tres buckets. Las cuentas de servicio efectivas **no** se guardan en el repositorio.
7. Crear en KMS las claves por dominio (`clave-documentos-1`, `clave-documentos-2`, `clave-evidencias-1`, `clave-respaldos-1`) y establecer las predeterminadas para cada bucket. **No borrar las claves anteriores sin comprobar objetos existentes.**
8. Para recuperar Vault tras reinicio: con `VAULT_ADDR=https://10.0.21.3:8200` y `VAULT_CACERT=/opt/logiandes/vault/certs/ca.crt`, consultar `vault status`. Si `Sealed=true`, un operador autorizado debe ejecutar `vault operator unseal` e introducir la clave en el prompt interactivo; nunca pegarla en comandos, logs ni Git. Tras comprobar `Sealed=false`, validar KES y el descifrado de objetos. El sello Shamir 1/1 es un límite del laboratorio, no una recomendación de producción.

Los procedimientos de emisión CA, instalación de sistemas, credenciales y recuperación de claves **no son totalmente automáticos** con estos archivos; para reproducir se necesita acceso administrativo y material privado generado en el destino.

## Rotación y cifrado por dominio

La clave predeterminada de `documentos` pasó de `clave-documentos-1` a `clave-documentos-2`; `evidencias` usa `clave-evidencias-1` y `pg-backups` usa `clave-respaldos-1`. El esquema es Vault → KES → clave KMS por dominio → clave de datos por objeto. El cambio de predeterminada no recifra objetos existentes: para conservar su lectura se deben mantener las claves anteriores.

El FULL de pgBackRest `20261207-013249F` se realizó **antes** de habilitar SSE-KMS predeterminado en `pg-backups`: se verificó su cifrado propio `AES-256-CBC`; no se declara cifrado SSE-KMS retroactivo de ese FULL. Se debe probar la clave KMS efectiva sobre objetos nuevos con `mc stat`.

## Respaldos y recuperación

El PostgreSQL 16 real continuó usando AWS S3 para WAL. Se realizó una integración **aislada** de pgBackRest con MinIO `pg-backups` como repositorio `repo1` en un archivo de configuración temporal, sin modificar el destino habitual. El FULL `20261207-013249F` terminó correctamente; pgBackRest `verify` pasó, se restauraron 1.281 archivos en `/tmp/logiandes-restore-test` y PostgreSQL arrancó desde esa copia en `:5544` con WAL `037/038`. Se detuvo únicamente la instancia de prueba. El archivo de configuración aislada, sus variables y certificados no se publicaron porque dependían de credenciales y rutas temporales del laboratorio; faltaría versionar una plantilla comprobada para una reproducción totalmente automatizada.

**Doble capa:** pgBackRest cifra el repositorio independientemente de MinIO (`AES-256-CBC`); MinIO aplica SSE-KMS a **nuevos objetos después de configurar la clave predeterminada**. No se debe atribuir SSE-KMS a los FULL anteriores al cambio sin verificar su metadato.

## Políticas IAM y brecha pendiente

| Identidad | Bucket autorizado | Alcance verificado |
|---|---|---|
| `documentos-parent` | `documentos` | Lectura, escritura y borrado según política activa |
| `evidencias-parent` | `evidencias` | Lectura y escritura, sin borrar |
| `backups-parent` | `pg-backups` | Lectura, escritura y **borrado habilitado** |
| `auditoria-parent` | Todos | Solo lectura |

Se verificó con una cuenta de servicio de respaldos: `ls pg-backups` funcionó y `ls documentos` devolvió `Access Denied`.

**Excepción:** la política activa `policies/backups.json` contiene `s3:DeleteObject`. Se concedió porque pgBackRest hizo una llamada `DELETE` al puntero `repo/backup/logiandes/latest` durante el FULL. Quitarla sin más **puede romper los respaldos**. La solución objetivo es separar la expiración de respaldos y limitar las eliminaciones que pgBackRest necesite para sus punteros, después de realizar un ensayo funcional y de permisos. No se ha desplegado esa política objetivo; no se afirma que la cuenta actual sea de solo escritura.

## Comprobaciones rápidas, sin cambiar servicios

En APP A (alias `logi` configurado para `sudo mc`): `bash storage/scripts/verificar-minio.sh`, usando la ruta correspondiente tras copiar scripts, o ejecutar los mismos comandos de forma individual. En bastión: `bash storage/scripts/verificar-vault-kes.sh`. Estos scripts no reemplazan pruebas reales de fallo, rotación, recuperación ni control de acceso y no deben subirse outputs que incluyan material sensible.

Véanse también [evidencias resumidas](EVIDENCIAS.md) y [ADR 0005](../docs/adr/0005-residencia-de-datos.md).
