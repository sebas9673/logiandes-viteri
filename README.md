# LogiAndes — Arquitectura de Soluciones en Nube (UDLA)

**Autor:** Ramiro Sebastián Viteri Tobar Subia  
**Repositorio del proyecto integrador:** [GitHub](https://github.com/sebas9673/logiandes-viteri)  
**Tarea 1:** Documento de arquitectura y evaluación Well-Architected.  
**Tarea 2:** Infraestructura base como código con alta disponibilidad — **Ruta B**, Proxmox VE 9.2.2 dentro de VMware Workstation.

**Tarea 3:** Alta disponibilidad, respaldos y recuperación a un punto en el tiempo para PostgreSQL.

## Estructura

- `docs/arquitectura.md`, `docs/revision-well-architected.md`, `docs/diagramas/`, `docs/adr/`: documentación y decisiones de la Tarea 1.
- `docs/ha-evidence.csv`: primera prueba HTTP (240 solicitudes).
- `docs/failover-20261128-015037.csv`: prueba definitiva sincronizada con los eventos de la VM 210 (274 solicitudes).
- `docs/registro-tarea2.md`: resultados verificados, limitaciones y pendientes del laboratorio.
- [Anexo de evidencias](docs/evidencias-verificacion-tarea2.md), con el inventario observado, las pruebas de acceso y la procedencia de la evidencia de bloqueo.
- `docs/scripts/monitor-ha.sh`: código del monitor HTTP para futuras pruebas.
- `infra/modules/network/`: puentes privados `vmbr11`, `vmbr12`, `vmbr21`.
- `infra/modules/compute/`: módulo para cuatro VMs Ubuntu (2 apps, HAProxy y bastión).
- `infra/envs/dev/`: invocación de módulos, backend HTTP de GitLab y ejemplo de cloud-init.

## Entorno probado

El laboratorio cuenta con cuatro VMs en el nodo `pve`, gestionadas con OpenTofu 1.13.10 y `bpg/proxmox` 0.124.0, con estado remoto GitLab. La red de acceso es `192.168.204.0/24`. El pool de recursos deseado es `logiandes`.

| VM | ID | IP | Rol |
|---|---:|---|---|
| `logi-app-a` | 210 | `10.0.11.10` | HTTP de prueba, puerto 8080 |
| `logi-app-b` | 211 | `10.0.12.10` | HTTP de prueba, puerto 8080 |
| `logi-lb` | 212 | `192.168.204.20` | HAProxy 2.8, puerto 80 |
| `logi-bastion` | 213 | `192.168.204.21` | SSH, acceso a ambas redes de aplicación |

Se verificó SSH por llave con sudo y rechazo de root, contraseña y teclado interactivo en las cuatro VMs. UFW deniega la entrada por defecto. El bastión acepta SSH desde `192.168.204.1/32`, las apps aceptan SSH desde el bastión y HTTP desde HAProxy, y el LB acepta SSH por el bastión y HTTP desde la red cliente.

## Resultados y advertencias de reproducibilidad

La prueba sincronizada del 28/11/2026 registró **274 solicitudes, 272 HTTP 200 y 2 errores**, con **99,27 % de éxito observado**. Los dos errores ocurrieron al confirmarse el apagado de APP A y cinco segundos después. APP B respondió durante la interrupción y APP A volvió a responder 126 segundos después del encendido confirmado, incluido el arranque lento de Ubuntu sin KVM. El porcentaje corresponde a las solicitudes de la prueba. Véase [el registro de la Tarea 2](docs/registro-tarea2.md).

La primera prueba registró **240 solicitudes, 238 HTTP 200 y 2 errores** (**99,17 % de éxito observado**). Los eventos de apagado y encendido quedaron fuera de la ventana del monitor y no pudieron relacionarse temporalmente con los errores.

Con `GET /healthz`, `inter=2s`, `fall=2` y `rise=2`, la prueba posterior detuvo solo el servicio HTTP de APP A. En 190 s monotónicos se registraron **361 solicitudes, 359 HTTP 200 y 2 errores** (99,45 %). HAProxy registró **9,71 s entre DOWN y UP**. Tras migrar el disco de APP B, el autor volvió a comprobar el balanceo A/B. El anexo recoge las métricas y la limitación de los relojes.

**No se debe afirmar que este repositorio reconstruye toda la aplicación únicamente con `tofu apply`.** En el laboratorio se realizaron pasos manuales: se desactivó KVM por virtualización anidada (`qm set --kvm 0`), se corrigieron discos Ubuntu porque la imagen QCOW2 estaba etiquetada `.raw`, se instalaron servicios HTTP/HAProxy y se activó UFW. El archivo `cloud-init.yaml` incluido es un ejemplo aún no conectado al proveedor. Estos son límites pendientes de automatización.

**Seguridad.** El token personal de GitLab expuesto fuera del repositorio durante el laboratorio sigue pendiente de revocación y rotación. Esta acción sigue siendo necesaria tras el escaneo limpio de Gitleaks. `backend.tf` no almacena credenciales.

## Validaciones y pendientes

Pasaron `tofu fmt -check -recursive infra`, `tofu validate`, TFLint 0.66.0 y Gitleaks 8.30.1. El último plan completo comunicado por el autor terminó con código 2 y 0 altas, 4 cambios en sitio de `pool_id` y 0 bajas. No se aplicó.

El diagnóstico autenticado confirmó el objeto cifrado del estado remoto y su lectura con OpenTofu. Se observó un rechazo de bloqueo activo en GitLab. Sigue pendiente una prueba controlada de contención entre dos clientes.

## Límites

APP A usa `vmbr11` y `local-lvm`. APP B usa `vmbr12` y `local` con QCOW2. Ambos almacenes lógicos residen en el mismo nodo Proxmox. El host y el balanceador únicos siguen siendo puntos de fallo. `vmbr21`, reservado para datos en la Tarea 2, está en uso para PostgreSQL desde la Tarea 3.

## Tarea 3 — Alta disponibilidad y recuperación de PostgreSQL

La red de datos `vmbr21` (`10.0.21.0/24`) conecta PostgreSQL 16 con Patroni en APP A (`10.0.21.10`) y APP B (`10.0.21.11`). Los dos nodos y el bastión (`10.0.21.3`) forman el clúster etcd de tres miembros. HAProxy expone `10.0.21.2:5432` para lectura y escritura en el primario (`/primary`) y `10.0.21.2:5433` para lectura en la réplica (`/replica`). El balanceador HTTP de la Tarea 2 sigue operativo.

pgBackRest archiva WAL y guarda respaldos cifrados en un repositorio S3 provisional. Se ejecutaron ensayos de failover asíncrono y síncrono con un cliente SQL y se recuperó `DATO_A_RECUPERAR` mediante PITR en una instancia aislada. La primera ejecución automática del respaldo sigue sin comprobarse.

- [ADR 0004 y decisión de replicación](docs/adr/0004-modo-de-replicacion.md)
- [Registro técnico y configuración dinámica](docs/registro-tarea3.md)
- [Índice de evidencias](data/evidencias/README.md)
- [Reproducción de los ensayos SQL](data/scripts/README.md)

## Tarea 4 — Almacenamiento seguro y gestión de claves

Se implementó MinIO distribuido sobre dos nodos y cuatro unidades (`EC:2`), con TLS y cifrado gestionado mediante KES y Vault. Se verificaron accesos por servicio y recuperación de pgBackRest desde un repositorio MinIO aislado. Las pruebas y sus límites están documentados: el ensayo de fallo fue un remount `ro` y la política activa de respaldos aún incluye `DeleteObject`.

- [Configuración y procedimientos de Tarea 4](storage/README.md)
- [Registro de evidencias observadas](storage/EVIDENCIAS.md)
- [ADR 0005: residencia de datos](docs/adr/0005-residencia-de-datos.md)

**Etiqueta de entrega:** [entregable-4](https://github.com/sebas9673/logiandes-viteri/tree/entregable-4)

## Tarea 5 — Integración asíncrona y SAGA

El laboratorio usa RabbitMQ 4.2.9 en tres nodos, con 15 colas quorum, seis exchanges, 23 bindings y AMQP sobre TLS en el puerto 5671. Los servicios usan outbox en PostgreSQL y consumidores idempotentes. La SAGA de pedidos se orquesta de forma asíncrona y libera el cupo reservado como compensación si falla la asignación de vehículo.

El escenario integrado incluyó la caída de un consumidor y de un nodo RabbitMQ. Se generaron 15.000 pedidos a 24,11 pedidos/s, por debajo del objetivo sostenido de 50 pedidos/s. Al último corte, quedaban 15.000 SAGA pendientes y 12.502 registros de outbox sin publicar.

- [Resultados y limitaciones](docs/tarea5/resultados-y-limitaciones.md)
- [Catálogo de eventos](docs/tarea5/catalogo-eventos.md)
- [ADR 0006: coordinación de la SAGA](docs/adr/0006-coordinacion-saga.md)
- [Diagrama de arquitectura](docs/diagramas/workspace-tarea5.dsl)
- [Revisión Well-Architected](docs/revision-well-architected.md)
- [Configuración de mensajería](messaging/README.md)
- [Servicios y procedimientos](services/README.md)

**Etiqueta de entrega:** [entregable-5](https://github.com/sebas9673/logiandes-viteri/tree/entregable-5)

## Tarea 6 — Seguridad Zero Trust, WAF, mTLS y autorización JWT

Siete interfaces HTTP de demostración se ejecutan en un nodo K3s. Linkerd aplica mTLS y autorización por identidad de servicio. El WAF usa Nginx, ModSecurity y OWASP CRS PL1 como entrada HTTPS a Saga. Keycloak emite los JWT; Saga descarga sus claves públicas por el DNS interno de Kubernetes y conserva la validación del emisor original. Los workers AMQP/SQL siguen en APP A y APP B.

El GET protegido de Saga devolvió HTTP 401 sin Bearer, 403 con un JWT válido sin rol autorizado y 200 con el rol `despachador`. El WAF bloqueó SQLi y XSS con HTTP 403. Saga obtuvo HTTP 200 en Facturación; Notificaciones y un pod fuera de la malla obtuvieron HTTP 403. El limitador produjo HTTP 429 en el perfil reducido y la prueba quedó por debajo de la meta de 200 solicitudes/s durante 30 segundos.

- [Resultados y limitaciones](docs/tarea6/resultados-pruebas.md)
- [Evidencia JWT de Saga](docs/tarea6/evidencias-jwt-20261212.md)
- [Modelo de amenazas STRIDE](docs/tarea6/modelo-stride.md)
- [Diagrama C4 de Tarea 6](docs/diagramas/workspace-tarea6.dsl)
- [ADR 0007 sobre mTLS y autorización entre servicios](docs/adr/0007-malla-de-servicios.md)
- [ADR 0008 sobre validación JWT](docs/adr/0008-validacion-jwt.md)
- [ADR 0009 sobre WAF y CRS](docs/adr/0009-waf-crs.md)
- [Despliegue y validación de las interfaces HTTP](k8s/tarea6/README.md)
- [ServiceAccounts de las interfaces HTTP](k8s/tarea6/serviceaccounts.yaml)
- [Configuración de Keycloak](k8s/tarea6/keycloak/README.md)
- [Revisión Well-Architected](docs/revision-well-architected.md)

**Etiqueta de entrega:** [entregable-6](https://github.com/sebas9673/logiandes-viteri/tree/entregable-6)

## Tarea 7 — Escalado automático basado en métricas y eventos

Saga escala por CPU y RPS mediante HPA. Los consumidores AMQP de Facturación y Notificaciones escalan por mensajes listos mediante KEDA. Rastreo incorpora un mínimo de una réplica para evitar el arranque en frío. k6 genera pedidos autenticados y separa las métricas de Keycloak de las de pedidos.

En rampa se observaron 1.499 HTTP 201 y p95 de 35,25 ms. En pico se observaron 1.169 HTTP 201 y p95 de 21,92 ms. Tras una primera corrida interrumpida, la sostenida final completó 20 minutos con 4.801 pedidos HTTP 201, p95 de pedidos de 21,5898 ms y 0 % de errores HTTP. Las 4.876 solicitudes HTTP incluyen 75 de autenticación. La comparación antes/después sigue pendiente.

- [Guía de implementación y reversión](docs/tarea7/README.md)
- [Resultados y pendientes](docs/tarea7/resultados.md)
- [Escalado](scaling/README.md) y [perfiles de carga](load/README.md)
- [ADR 0010 sobre la estrategia de escalado](docs/adr/0010-estrategia-escalado.md)

## Proyecto Final — Despliegue y observabilidad

El laboratorio se apoya en cinco VMs Proxmox y un único nodo K3s. La guía de despliegue parte del inventario y la adopción protegida de VM 214. Continúa con PostgreSQL y HAProxy, Vault/KES y MinIO, RabbitMQ y los procesos Docker. Después prepara las imágenes en APP B, las importa en containerd y ordena Linkerd, Keycloak, APIs, WAF, observabilidad, HPA y KEDA. [Guía de despliegue y reversión](deployment/README.md)

La evidencia disponible incluye failover HTTP y PostgreSQL, restauración aislada y las corridas de escalado de Tarea 7. El Proyecto Final agrega telemetría validada localmente y procedimientos para el humo de negocio, el pico 3× y la conciliación por RUN_ID. Su verificación operativa queda pendiente. [Experimentos](chaos/README.md) · [Observabilidad y alertas](observability/README.md)

- [C4 de contexto, contenedores y despliegue](docs/diagramas/workspace-proyecto-final.dsl)
- [Índice y estado de los ADR](docs/adr/README.md)
- [Riesgos Well-Architected](docs/proyecto-final/well-architected.md)
- [Matriz de cumplimiento](docs/proyecto-final/rubrica.md) y [plantilla FinOps](docs/proyecto-final/finops.md)
- [Índice documental y niveles de evidencia](docs/proyecto-final/README.md)
