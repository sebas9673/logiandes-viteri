# ADR 0005 — Residencia de datos

**Proyecto:** LogiAndes  
**Estado:** Aceptado para el laboratorio  
**Fecha:** 07/12/2026

## Contexto

LogiAndes almacena documentos, evidencias de entrega y respaldos de PostgreSQL. Estos archivos pueden contener información personal y necesitan controles de acceso, cifrado, retención y recuperación.

La infraestructura implementada utiliza MinIO distribuido entre APP A y APP B, con cuatro unidades y paridad EC:2. Vault y KES permiten administrar el cifrado SSE-KMS. PostgreSQL utiliza pgBackRest para respaldos cifrados.

## Alternativas consideradas

**Almacenamiento exclusivamente local:** permite mayor control sobre datos y claves, pero mantiene el riesgo de pérdida ante una falla física del sitio.

**Almacenamiento exclusivamente en nube extranjera:** facilita la recuperación fuera del sitio, aunque genera dependencia de terceros, costos y obligaciones relacionadas con datos personales.

**Esquema mixto:** combina almacenamiento bajo control local con respaldos cifrados externos. Requiere administrar ambos destinos.

## Decisión

Se selecciona un esquema mixto. MinIO será el almacenamiento operativo para documentos, evidencias y respaldos, mientras que AWS S3 en `us-east-1` permite conservar una copia externa de PostgreSQL.

En el laboratorio, AWS continúa recibiendo los WAL automáticamente. El respaldo hacia MinIO se realizó de manera independiente, con incorporación manual de los WAL correspondientes.

La ubicación física de producción en Ecuador deberá confirmarse antes del despliegue definitivo.

## Inventario

| Datos | Bucket | Retención |
|---|---|---|
| Guías y facturas | documentos | Según normativa aplicable |
| Fotos y firmas | evidencias | Según finalidad del tratamiento |
| PostgreSQL | pg-backups | Dos FULL y WAL conforme a política |

Los tres conjuntos pueden contener datos personales.

## Seguridad y custodia

Se utiliza TLS para las comunicaciones y SSE-KMS mediante KES y Vault para el cifrado de objetos. pgBackRest proporciona una segunda capa de cifrado AES-256-CBC.

La jerarquía contempla la protección de claves en Vault, su utilización mediante KES y claves de cifrado de datos para los objetos. La rotación debe conservar el acceso a los objetos cifrados con claves anteriores.

La LOPDP y su reglamento requieren evaluar las garantías aplicables al tratamiento y transferencia internacional de datos personales. Antes de producción deberán verificarse contratos, fundamento jurídico, ubicación real, plazos de conservación y custodia de claves.

## Validación y limitaciones

Se verificó el clúster MinIO con cuatro unidades en línea y EC:2. El respaldo `20261207-013249F` pasó la verificación de pgBackRest y fue restaurado en un directorio aislado.

Permanece pendiente documentar una prueba efectiva de pérdida de unidad y el arranque de PostgreSQL desde la copia restaurada.

El esquema debe revisarse cuando se modifique la ubicación física del servicio, el tratamiento de datos personales o la estrategia de recuperación.