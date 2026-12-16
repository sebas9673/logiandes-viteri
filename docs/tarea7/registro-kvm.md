# Registro de habilitación de KVM — Tarea 7

**Fecha de verificación:** 16 de diciembre de 2026.

## Cambio y estado observado

Antes del cambio, las máquinas virtuales del laboratorio usaban emulación de CPU. Con VBS desactivado, se verificó que Proxmox tenía acceso a las extensiones VMX y a `/dev/kvm`. Se habilitó KVM en las VMs 210, 211, 212, 213 y 214, que pasaron a usar virtualización acelerada por hardware.

Después del cambio se observó el nodo K3s en estado `Ready` y se comprobó el funcionamiento de Linkerd, Keycloak, Saga y `metrics-server`.

## Mediciones observadas

| Métrica | Valor observado |
| --- | --- |
| CPU | 91m (2 %) |
| Memoria | 1948Mi (49 %) |
| Carga media (1, 5 y 15 minutos) | 0.04, 0.14, 0.08 |

Estas mediciones corresponden a una observación puntual posterior a la habilitación de KVM. El cumplimiento de los SLO y la comparación controlada entre emulación y virtualización acelerada quedan fuera del alcance de este registro.
