# ADR-0003 Modelo de despliegue

## Estado

Propuesto para la Tarea 1.

**Seguimiento del Proyecto Final.** La propuesta híbrida conserva su alcance original. La adenda registra el despliegue local de Tarea 2. La adopción y reconstrucción de VM 214 se documentan en el [ADR 0012](0012-reconstruccion-k3s.md).

## Fecha

2026-11-25

## Contexto

Oracle WMS debe permanecer en la instalación local. Hay que revisar los intercambios de datos personales entre la instalación, la nube y terceros para identificar las obligaciones aplicables bajo la LOPDP.

## Alternativas

- Despliegue híbrido con la aplicación en AWS y Oracle WMS local. Conserva el WMS y requiere conectividad y reconciliación entre ambos entornos.
- Migración completa a la nube, incluido el WMS. Requiere evaluar compatibilidad, migración de datos y continuidad de los centros de distribución.

## Decisión

Se propone un despliegue híbrido con entrada HTTPS mediante AWS ALB y Oracle WMS en la instalación local. Queda por definir el protocolo y las características del enlace, incluida la decisión sobre un enlace privado. También quedan por definir la región AWS y las ubicaciones de los recursos, las copias y el tratamiento de datos.

## Consecuencias

- **Positivas.** Conserva la operación del WMS local durante la modernización y permite evaluar la capacidad de la aplicación en nube.
- **Negativas.** Según cómo se defina la integración, una falla del enlace o del WMS puede afectar la disponibilidad compuesta de pedidos. La residencia de datos y los flujos hacia proveedores y terceros requieren evaluación antes de seleccionar ubicaciones.

## Cumplimiento

- Documentar el protocolo, los datos intercambiados y las confirmaciones, así como el comportamiento ante una pérdida del enlace. Simular una interrupción del WMS para verificar qué etapas del flujo de pedidos pueden continuar y cómo se reconcilian los datos.
- Inventariar datos personales y ubicaciones previstas de almacenamiento, respaldo y procesamiento. Registrar la evaluación de residencia, transferencias, obligaciones aplicables bajo la LOPDP y controles antes de aprobar región y ubicaciones.
- Validar la estimación de costos de la configuración seleccionada frente al presupuesto mensual.


## Adenda Tarea 2 — Validación mediante virtualización local (2026-11-27)

**Alcance:** la elección de AWS híbrido de la Tarea 1 permanece como una hipótesis de arquitectura futura; no fue desplegada ni validada en AWS. Para la Tarea 2 se eligió la ruta **B, virtualización local**, por restricciones de costo y disponibilidad del entorno.

**Implementación.** OpenTofu y el proveedor bpg/proxmox declararon tres bridges de aplicación/datos (`vmbr11`, `vmbr12`, `vmbr21`) y cuatro VMs (210–213) bajo Proxmox VE 9.2.2 sobre VMware Workstation. El estado usa el backend HTTP de GitLab. Cloud-Init inicializa IP y llave. HAProxy, UFW y los servicios web del laboratorio activo se configuraron de manera escalonada. El playbook existente prepara el aprovisionamiento declarativo de invitados para un ensayo desde cero.

**Compensaciones:** la separación de App A y App B es lógica por red; las dos comparten un único hipervisor físico y almacenamiento local. Por tanto, la falla del host sigue siendo un punto único de falla. El entorno anidado requirió desactivar KVM e intervenir manualmente sobre el formato de importación de la imagen Ubuntu.

**Evidencia.** Se observó balanceo alternado entre APP A y APP B, acceso SSH mediante bastión y restricciones UFW en las aplicaciones.

- La [prueba original](../ha-evidence.csv) registró 240 solicitudes, 238 HTTP 200 y 2 errores. Los eventos de la VM quedaron fuera de la ventana de monitoreo y la prueba no permitió relacionar los errores con el apagado.
- La [prueba sincronizada](../failover-20261128-015037.csv) registró 274 solicitudes, 272 HTTP 200 y 2 errores `000` (01:51:03 y 01:51:08 UTC). El 99,27 % de éxito observado corresponde a las solicitudes del experimento.
- El apagado de la VM 210 (APP A) se confirmó a las 01:51:03 UTC y su encendido a las 01:51:36 UTC. APP B respondió con HTTP 200 a 21 solicitudes desde el apagado confirmado hasta antes de solicitar el encendido a las 01:51:33 UTC. Contando hasta antes de la confirmación del encendido, respondió a 23.
- La primera respuesta posterior de APP A llegó a las 01:53:42 UTC, 126 segundos después del encendido confirmado. Ese intervalo mide la reincorporación de extremo a extremo e incluye el arranque lento de Ubuntu sin KVM.

**Validaciones.** `tofu fmt -check -recursive infra` y `tofu -chdir=infra/envs/dev validate` terminaron correctamente. TFLint 0.66.0 terminó sin advertencias. Gitleaks 8.30.1 analizó 13 commits sin detectar filtraciones. Los detalles figuran en el [registro de la Tarea 2](../registro-tarea2.md).

**Verificación adicional del 28/11/2026.** APP A usa `local-lvm` y APP B usa `local` con QCOW2. Los dos almacenes comparten el nodo `pve`. Se verificaron SSH por llave, rechazo de root y contraseña, UFW activo y bastión limitado a `192.168.204.1/32`. HAProxy comprueba `GET /healthz`. La prueba de parada del servicio HTTP registró 359 HTTP 200 de 361 solicitudes y 9,71 s entre DOWN y UP del balanceador. El diagnóstico autenticado confirmó el estado cifrado y consta un rechazo de bloqueo activo en GitLab. Véase el [anexo de evidencias](../evidencias-verificacion-tarea2.md).

**Pendientes.** Demostrar el ciclo completo de IaC en un entorno aislado, automatizar la selección de KVM y verificar el aprovisionamiento de invitados desde cero. Queda por demostrar la contención controlada entre dos clientes y confirmar la revocación y rotación del token expuesto.
