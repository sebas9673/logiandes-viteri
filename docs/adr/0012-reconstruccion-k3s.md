# ADR-0012 — Adopción y reconstrucción de VM 214

**Estado:** implementado y validado estáticamente · **Fecha:** 2026-12-17.

Se mantienen cinco VMs en la topología. La VM 214 existente se incorpora mediante una importación protegida y un plan completo sin cambios de infraestructura. La variante de reconstrucción utiliza el ID 214 libre en un destino autorizado y un recurso distinto. Ambas rutas quedan desactivadas por defecto y son mutuamente excluyentes. Las NIC, discos y KVM de la VM existente requieren inventario real antes de activar la adopción.

Docker construye en APP B con un commit y digest de base explícitos. La imagen se importa en el runtime containerd de VM 214. Los manifiestos renderizados distinguen APIs y workers para controlar cuándo empieza el consumo de RabbitMQ.

La validación local cubre formato, análisis de configuración, guarda de planes y render de workloads. La construcción en APP B, la importación en containerd y la ejecución de Saga se observaron el 18/12. Quedan pendientes el plan remoto de adopción y una reconstrucción desde cero cronometrada. [Jornada](../proyecto-final/resultados.md#18-de-diciembre-de-2026) [Despliegue y reversión](../../deployment/README.md)
