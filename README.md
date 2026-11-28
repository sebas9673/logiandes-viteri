# LogiAndes — Arquitectura de Soluciones en Nube (UDLA)

**Autor:** Ramiro Sebastián Viteri Tobar Subia  
**Repositorio del proyecto integrador:** [GitHub](https://github.com/sebas9673/logiandes-viteri)  
**Tarea 1:** Documento de arquitectura y evaluación Well-Architected.  
**Tarea 2:** Infraestructura base como código con alta disponibilidad — **Ruta B**, Proxmox VE 9.2.2 dentro de VMware Workstation.

## Estructura

- `docs/arquitectura.md`, `docs/revision-well-architected.md`, `docs/diagramas/`, `docs/adr/`: documentación y decisiones de la Tarea 1.
- `docs/ha-evidence.csv`: primera prueba HTTP (240 solicitudes).
- `docs/failover-20261128-015037.csv`: prueba definitiva sincronizada con los eventos de la VM 210 (274 solicitudes).
- `docs/registro-tarea2.md`: resultados verificados, limitaciones y pendientes del laboratorio.
- [Informe técnico de la Tarea 2](output/pdf/informe-tarea2-logiandes.pdf) y [anexo de evidencias](docs/evidencias-verificacion-tarea2.md), con el inventario observado, las pruebas de acceso y la procedencia de la evidencia de bloqueo.
- `docs/scripts/monitor-ha.sh`: código del monitor HTTP para futuras pruebas.
- `infra/modules/network/`: puentes privados `vmbr11`, `vmbr12`, `vmbr21`.
- `infra/modules/compute/`: módulo para cuatro VMs Ubuntu (2 apps, HAProxy y bastión).
- `infra/envs/dev/`: invocación de módulos, backend HTTP de GitLab y ejemplo de cloud-init.

## Entorno probado

La definición de OpenTofu 1.13.10, con el proveedor `bpg/proxmox` 0.124.0, desplegó cuatro VMs en el pool `logiandes` sobre un único nodo `pve`, con estado remoto configurado en GitLab. La red de acceso del laboratorio es `192.168.204.0/24`; no es una red pública de Internet.

| VM | ID | IP | Rol |
|---|---:|---|---|
| `logi-app-a` | 210 | `10.0.11.10` | HTTP de prueba, puerto 8080 |
| `logi-app-b` | 211 | `10.0.12.10` | HTTP de prueba, puerto 8080 |
| `logi-lb` | 212 | `192.168.204.20` | HAProxy 2.8, puerto 80 |
| `logi-bastion` | 213 | `192.168.204.21` | SSH, acceso a ambas redes de aplicación |

Las dos aplicaciones demostraron balanceo `roundrobin` y se activaron reglas UFW para SSH solo desde el bastión y HTTP solo desde HAProxy. Se comprobó el acceso SSH por llave mediante `ProxyJump`.

## Resultados y advertencias de reproducibilidad

La prueba sincronizada del 28/11/2026 registró **274 solicitudes, 272 HTTP 200 y 2 errores**, con **99,27 % de éxito observado**. Los dos errores ocurrieron al confirmarse el apagado de APP A y cinco segundos después. APP B respondió durante la interrupción y APP A volvió a responder 126 segundos después del encendido confirmado, incluido el arranque lento de Ubuntu sin KVM. El porcentaje corresponde a las solicitudes de la prueba. Véase [el registro de la Tarea 2](docs/registro-tarea2.md).

La primera prueba registró **240 solicitudes, 238 HTTP 200 y 2 errores** (**99,17 % de éxito observado**). Los eventos de apagado y encendido quedaron fuera de la ventana del monitor y no pudieron relacionarse temporalmente con los errores.

**No se debe afirmar que este repositorio reconstruye toda la aplicación únicamente con `tofu apply`.** En el laboratorio se realizaron pasos manuales: se desactivó KVM por virtualización anidada (`qm set --kvm 0`), se corrigieron discos Ubuntu porque la imagen QCOW2 estaba etiquetada `.raw`, se instalaron servicios HTTP/HAProxy y se activó UFW. El archivo `cloud-init.yaml` incluido es un ejemplo aún no conectado al proveedor. Estos son límites pendientes de automatización.

**Seguridad.** El token personal de GitLab expuesto fuera del repositorio durante el laboratorio sigue pendiente de revocación y rotación. Esta acción sigue siendo necesaria tras el escaneo limpio de Gitleaks. `backend.tf` no almacena credenciales.

## Validaciones y pendientes

Se registraron resultados correctos en `tofu fmt -check -recursive infra` y `tofu -chdir=infra/envs/dev validate`. TFLint 0.66.0 terminó sin advertencias y Gitleaks 8.30.1 analizó 13 commits sin detectar filtraciones. Durante el alta se observó un `tofu plan` sin cambios ni destrucciones de recursos previos.

Queda pendiente comprobar el bloqueo concurrente del estado remoto y verificar las restricciones SSH del bastión (origen administrador `/32` y rechazo del acceso de root y por contraseña).

## Límites

Las dos apps están en redes privadas diferentes, pero comparten **el mismo host físico Proxmox y almacenamiento local**. Es tolerancia a pérdida de una instancia de aplicación, no alta disponibilidad ante caída del host. `vmbr21` es una reserva aislada para la futura etapa de datos, no hay PostgreSQL desplegado.
