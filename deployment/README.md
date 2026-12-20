# Despliegue reproducible del Proyecto Final

La topología usa las cinco VMs existentes. Los pasos de instalación inicial corresponden a servicios aún ausentes sobre esas mismas VMs. Para recuperar una instalación existente, restaurar la configuración, las identidades y los datos asociados antes de arrancar cada dependencia. Una corrida desde cero con discos y estado nuevos queda fuera de esta topología.

| VM | Rol | Dependencias persistentes |
| --- | --- | --- |
| 210 APP A | Patroni/PostgreSQL, etcd, MinIO, RabbitMQ, relay y workers | Datos PostgreSQL y WAL, unidades de MinIO, directorio RabbitMQ |
| 211 APP B | Patroni/PostgreSQL, etcd, MinIO, RabbitMQ, servicios y construcción Docker | Datos PostgreSQL y WAL, unidades de MinIO, directorio RabbitMQ |
| 212 LB | HAProxy HTTP/PostgreSQL y miembro RabbitMQ | Configuración HAProxy y datos del broker |
| 213 bastión | SSH, etcd, Vault y KES | Estado etcd y Vault, configuración y CA de KES |
| 214 logi-k8s | K3s/containerd, Linkerd, Keycloak, WAF, APIs, HPA, KEDA y observabilidad | Estado K3s y PVC de Keycloak, Prometheus, Grafana, Tempo y Loki |

## 0. Prerrequisitos y secretos

- Registrar versiones y referencias exactas, IP y rutas reales, capacidad y uso de discos y el nodo Proxmox. KVM está documentado en las cinco VMs. Antes de una intervención comprobar recuperación por consola, accesos SSH y copias de configuración y datos. VM 214 comparte el único host Proxmox. [Registro de KVM](../docs/tarea7/registro-kvm.md)
- Verificar desde los orígenes reales las rutas hacia PostgreSQL por HAProxy en `10.0.21.2:5432`, RabbitMQ TLS 5671, S3/MinIO HTTPS y OTLP privado. Limitar UFW y restricciones de Proxmox al origen requerido. Confirmar el `pg_hba` efectivo y persistente en Patroni, incluidos los orígenes que ve el primario detrás del LB. Conservar la CA y los SAN correctos. Mantener el puerto 30419 cerrado hasta configurar mTLS y el filtro para APP A/B.
- Custodiar fuera de Git las credenciales y la frase del backend GitLab, el acceso Proxmox, las llaves SSH, CA privadas, credenciales y material TLS de PostgreSQL y pgBackRest, cookie y usuarios RabbitMQ, claves de desellado Vault, AppRole KES, identidades MinIO, secretos OIDC y TLS de WAF y Collector. Guardar los archivos locales con permisos restrictivos. No guardar planes, salidas de estado ni capturas con credenciales.
- Comprobar backups recuperables y conservar llaves antiguas necesarias para descifrar objetos. Antes de reanudar servicios revisar qué nodo PostgreSQL es líder. El 19/12 se verificó APP A como líder y APP B como réplica síncrona con lag 0. Confirmar los roles al arrancar.
- Desde Windows, ejecutar `powershell -NoProfile -File deployment/check-hosts.ps1` para consultar por SSH los relojes, recursos y estado básico de las cinco VMs. Revisar la salida de cada servicio. Para comprobar el contexto Kubernetes y el acceso HTTPS al WAF, usar [check-stack.sh](check-stack.sh).

## 1. Incorporación de la VM 214 a OpenTofu

`infra/envs/dev/vm214.tf` deja la incorporación desactivada con `vm214 = null`. El recurso dedicado usa el ID 214, comprueba que la VM existe y declara importación y `prevent_destroy`. Las VMs 210–213 conservan sus direcciones de estado. El esquema del proveedor instalado expone CPU y `kvm_arguments` pero carece de un atributo para el interruptor `kvm` de Proxmox. Confirmar `kvm` y los argumentos efectivos por separado. [Importación y argumentos del proveedor 0.124.0](https://raw.githubusercontent.com/bpg/terraform-provider-proxmox/v0.124.0/docs/resources/virtual_environment_vm.md)

Cuando el laboratorio esté disponible, desde el host Proxmox autorizado:

```bash
qm status 214
qm config 214
qm pending 214
pvesm status
```

Guardar la captura fuera de Git. Transcribir a un `vm214.tfvars` privado según el tipo de `vm214`. Incluir todos los discos conectados (interfaz, volumen existente, formato real, tamaño y opciones), las NIC en orden real (puente, MAC, modelo, VLAN y firewall), BIOS, máquina, arranque, CPU, sockets, flags, memoria y autoarranque. Verificar la IP por la red del invitado y el estado KVM efectivo; la configuración IP del invitado se conserva. Si aparecen Cloud-Init, EFI, TPM, USB, serial, discos especiales o atributos que la plantilla actual no represente, detener el proceso y ampliar el espejo con el inventario real. No sustituir el disco ni especificar `import_from` para adoptar una VM existente.

Desde la raíz del repositorio y la sesión ya autorizada con GitLab, en una ventana de revisión:

```bash
umask 077
tofu -chdir=infra/envs/dev plan -input=false -lock=true -lock-timeout=30s \
  -var-file="$VM214_TFVARS" -out="$PLAN_PRIVADO"
tofu -chdir=infra/envs/dev show -json "$PLAN_PRIVADO" |
  python3 deployment/check-adoption-plan.py --node "$PVE_NODE"
```

Usar rutas absolutas privadas para `VM214_TFVARS` y `PLAN_PRIVADO`. Revisar el plan completo también en formato humano. El guard comprueba que la única importación sea `VM 214`, que estén las otras cuatro VMs y los tres puentes en el plan y que no se propongan altas, bajas, reemplazos ni actualizaciones. Una diferencia preexistente en otra VM también bloquea la aceptación. La adopción en el estado remoto requiere una autorización posterior y un plan aprobado. Ninguno de los comandos anteriores registra la importación en el estado compartido.

### Reconstrucción de VM 214 en un destino vacío

`infra/envs/dev/vm214-new.tf` ofrece una ruta distinta de la importación. Usar `vm214_new` solo en un destino de reconstrucción autorizado, con el ID libre en Proxmox y `vm214 = null`. La primera NIC usa `vmbr0` con `public_cidr` y `public_gateway`. La segunda usa `vmbr21` con `data_cidr` y sin otra ruta por defecto. Confirmar las direcciones, nodo, imagen aprobada `STORAGE:import/ARCHIVO`, almacenamiento, CPU y disco antes de aprobar el plan. El perfil crea una VM Ubuntu de 4 GiB, con llaves SSH, apagada por defecto y con `prevent_destroy`. Preparar y verificar KVM en el host antes del primer arranque.

La ruta nueva tiene su propia dirección de estado. Mantenerla una vez registrada la creación. Cambiar de ruta en el mismo estado requiere una migración explícita de dirección y revisión del plan. La guarda de importación se reserva para la VM existente.

## 2. Servicios de base, en orden

Seguir los procedimientos versionados en el orden siguiente. En cada etapa, detenerse si falla su comprobación. Los scripts históricos de inicialización contienen operaciones de escritura; ejecutarlos solo en un alta confirmada o cuando la configuración ya provisionada se haya revisado y el operador lo autorice.

1. **Red y bastión.** Confirmar los puentes y el segmento de datos, las rutas de las cinco VMs, pools y discos existentes, el origen administrativo y SSH por salto. Aplicar únicamente cambios concretos de firewall tras verificar consola y rollback. La preparación VBS/VMX del hipervisor y la recuperación por consola siguen siendo tareas de operador. [Arquitectura y controles de infraestructura](../docs/registro-tarea2.md)
2. **PostgreSQL y HAProxy.** Usar los manifiestos de Patroni y el quorum etcd existente. En una instalación nueva configurar primero las identidades, certificados, rutas y los volúmenes; después verificar líder y acceso a escritura detrás de HAProxy. En una recuperación conservar etcd y los datos y no ejecutar un segundo bootstrap sobre el clúster. Revisar `patronictl show-config` y `list`. Reconciliar `synchronous_mode`, archivado y `pg_hba` en DCS con los valores aprobados. Preservar el destino habitual de WAL de pgBackRest; MinIO fue ensayado como repositorio aislado. [Patroni y pgBackRest](../docs/registro-tarea3.md)
3. **Vault, KES y MinIO.** Verificar estado de Vault en bastión, desellar interactivamente si corresponde, comprobar AppRole y KES y recién iniciar MinIO en APP A/B. Confirmar los puntos de montaje de las cuatro unidades y comprobar buckets, políticas, claves y lectura de objetos existentes. Inicializar Vault o emitir nuevas claves solo para un entorno comprobado vacío. Reutilizar los verificadores de solo lectura del repositorio. [Almacenamiento y claves](../storage/README.md)
4. **RabbitMQ.** Verificar el cookie común, CA, DNS y directorios persistentes. Una instalación vacía arranca en orden APP A → APP B → LB y necesita mayoría antes de importar la topología y crear usuarios. Usar los scripts declarativos existentes para la primera inicialización. En el laboratorio existente comprobar la pertenencia, permisos, colas, DLQ y mayoría con los comandos de lectura. No reimportar topología para corregir un problema de quorum. [Mensajería](../messaging/README.md)
5. **Procesos Docker e imagen.** En PostgreSQL comprobar `logi_t5` antes de inicializar, y usar la cuenta de servicio y credenciales RabbitMQ por rol. Conservar un relay activo. Para preparar la versión instrumentada, construir y distribuir con la siguiente sección. [Servicios y base de datos](../services/README.md)

## 3. Imagen única con Docker en APP B y containerd en K3s

El administrador necesita Git, Bash y SSH. APP B necesita Docker con `sudo -n` y acceso a las dependencias de construcción. En VM 214 solo se invoca `sudo -n k3s ctr`. Determinar la arquitectura del nodo con `kubectl get nodes -L kubernetes.io/arch` cuando esté disponible. Si difiere del builder, configurar y verificar un builder multiplataforma antes de continuar.

La construcción toma solo el árbol `services` del commit seleccionado. Se envían Dockerfile, dependencias y paquete Python; `.env`, evidencias y configuraciones privadas quedan fuera. La etiqueta incluye el commit completo y el digest de la imagen base. Esto fija los insumos principales, aunque una reproducción binaria exacta requeriría además fijar hashes de las distribuciones Python y conservar sus artefactos.

```bash
export BUILDER_SSH=logi-app-b K3S_SSH=logi-k8s
export K3S_ARCH=amd64                          # ajustar al valor verificado
: "${PYTHON_BASE_DIGEST:?Exportar el digest aprobado de python:3.12-slim}"
export PYTHON_BASE_DIGEST
: "${REV:?Indicar un commit local que contenga estos archivos}"
IMAGE=$(bash deployment/build-image.sh "$REV")
python3 deployment/render-workloads.py api "$IMAGE" > api.yaml
python3 deployment/render-workloads.py workers "$IMAGE" > workers.yaml
```

El script transmite el contexto desde el equipo con el repositorio a Docker en APP B, comprueba la plataforma, transmite `docker save` por SSH y verifica la referencia importada en el namespace `k8s.io`. La salida YAML debe guardarse fuera de Git. Las siete APIs comparten la referencia local. Se selecciona Saga Tarea 7 con su Service Tarea 6 y se conserva `imagePullPolicy: Never`. Los workers se renderizan por separado para que la etapa de APIs no empiece a consumir colas.

Para habilitar telemetría en los servicios Docker, usar la misma referencia en APP B y transferirla a APP A mediante `docker save | ssh ... docker load` cuando se autorice. Usar los overlays `compose.telemetry.app-a.yaml` y `compose.telemetry.app-b.yaml` con el Compose homónimo de `services/` y `LOGIANDES_IMAGE` en el entorno. Primero validar con `docker compose ... config --quiet`. Actualizar solo los roles que permanezcan en Docker, con `--no-build --pull never`. Los overlays apuntan al agente OTLP de loopback y no cambian los volúmenes ni las credenciales de Compose.

## 4. Orden de K3s y telemetría

### Vigencia reproducible de las identidades Linkerd

Para la reconstrucción, fijar la versión aprobada del chart de control plane, conservar sus valores privados fuera de Git y añadir este parámetro a los valores públicos. Las **168 horas** son la duración de emisión de identidades de los workloads. Las fechas de caducidad del certificado emisor y del ancla de confianza se verifican de forma independiente. [Valores del chart Linkerd](https://github.com/linkerd/linkerd2/blob/main/charts/linkerd-control-plane/values.yaml) · [Vigencia pública observada](../docs/proyecto-final/resultados.md#correspondencia-entre-laboratorio-y-git)

```yaml
identity:
  issuer:
    issuanceLifetime: "168h0m0s"
```

Antes de instalar o actualizar en una ventana autorizada, comprobar que el render del chart fijado contiene `-identity-issuance-lifetime=168h0m0s`. Para revisar el parámetro activo sin mostrar valores privados ni cambiar recursos:

```bash
kubectl -n linkerd get deploy linkerd-identity \
  -o jsonpath='{range .spec.template.spec.containers[*].args[*]}{.}{"\n"}{end}' \
  | grep -Fx -- '-identity-issuance-lifetime=168h0m0s'
```

Comprobar además `linkerd check` y verificar las fechas de una identidad de workload cuando se emita con la configuración. La caducidad del emisor observada anteriormente no acredita que el valor de 168 horas esté activo en el controlador.

### Secuencia

1. **K3s y Linkerd.** Reutilizar el nodo, versión, runtime y directorio de datos existentes. Para una instalación faltante, usar la versión previamente inventariada y un artefacto verificado. Confirmar `Ready`, `local-path` y metrics-server. Instalar las CRD y el plano de control de Linkerd compatibles con esa versión, verificar `linkerd check` y aplicar el namespace y las identidades de [Tarea 6](../k8s/tarea6/README.md). En una recuperación preservar certificados e identidad de la malla.
2. **Keycloak, APIs y WAF.** Reusar el PVC de Keycloak o importar una vez si está vacío. Crear los Secrets fuera de Git. Verificar emisor, DNS interno de JWKS, audiencia y el alcance del cliente de carga, incluida la asignación efectiva de `cliente-corporativo` para POST de pedidos. La asignación real en Keycloak debe verificarse tras reconstruir. Aplicar el render de APIs después de los Secrets y las ServiceAccounts. Usar las políticas de Facturación y Saga y el overlay WAF aprobado sin ampliar autorización. [Keycloak](../k8s/tarea6/keycloak/README.md) · [WAF](../k8s/tarea6/waf/README.md)
3. **Observabilidad y HPA.** Reusar Prometheus y Grafana, instalar Collector/Tempo/Loki y configurar los agentes cuando tengan certificados y conectividad. Conservar los ConfigMaps y versiones anteriores. Verificar scrape, dashboard y API de métricas del Adapter **antes** de aplicar el HPA. [Observabilidad](../observability/README.md) · [Guía de escalado](../docs/tarea7/README.md)
4. **KEDA y workers.** Verificar Secrets, CA, DNS y quorum. Instalar KEDA solo si no existe. En una migración autorizada detener solo los Docker equivalentes antes de activar los workers renderizados de Facturación, Rastreo y Notificaciones. Reutilizar los `ScaledObject` y verificar readiness y ACK. Mantener el relay y los otros roles en Docker. [Manifiestos de escalado](../scaling/README.md)

## 5. Prueba de humo y reversión

- Comprobar las cinco VMs, el primario esperado y el acceso de escritura por HAProxy mediante consulta de solo lectura. Verificar etcd, quorum RabbitMQ, MinIO/KES/Vault y pgBackRest con los verificadores de sus etapas.
- Con el contexto K3s autorizado y la CA WAF confiable, ejecutar `WAF_URL=https://nombre-privado:30080 bash deployment/check-stack.sh`. El script revisa inventario, condiciones, métricas API y HTTP 401 sin Bearer. Comprobar luego un GET autorizado con el procedimiento de Keycloak. Una prueba de POST con token de cliente crea un pedido real: requiere autorización y conciliación de su SAGA, Outbox y ACK. El dashboard, spans, Loki y alertas se verifican con ese mismo `trace_id` y tráfico aprobado.
- Antes de desplegar guardar revisión, etiquetas y configuración efectiva. Revertir un worker retirando su escalado cuando corresponda, esperando su salida y retomando el consumidor previo sin que los dos compitan. Revertir Saga al ReplicaSet anterior con sus valores de HPA aprobados. Restaurar configuración de Grafana, Prometheus y exportadores por componente. Conservar estado, volúmenes, PVC, colas, WAL, CA, llaves y recursos de equipos previos. La reversión de red requiere la sesión alternativa y el respaldo de reglas preparados.
- La [imagen histórica de Tarea 6](https://raw.githubusercontent.com/sebas9673/logiandes-viteri/27f8a76948905b1a978bd9da475ec0e0f5e3e32e/logiandes-t6.tar.gz) está en el commit de `entregable-6`. Su SHA-256 es `34df3e6c209204e8e96a95ff7240ddda128eeddb3b764c2507f2ce3dac8b5034`. Para reconstruir el Proyecto Final, usar [el script de imagen](build-image.sh), el commit seleccionado y el digest aprobado de la imagen base.

[Experimentos y prueba de humo funcional](../chaos/README.md) · [Verificación y recuperación por VM](procedimiento-por-vm.md) · [Pendientes y mediciones finales](pendientes-final.md)
