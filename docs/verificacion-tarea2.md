# Auditoría y plan de verificación de la Tarea 2

Los cinco criterios oficiales transcritos por el autor y las pruebas vigentes constan en el [anexo de evidencias](evidencias-verificacion-tarea2.md). Los CSV históricos se conservan íntegros.

| Criterio | Punto de partida | Evidencia actual | Pendiente |
|---|---|---|---|
| Reproducibilidad | KVM y aprovisionamiento manuales | Módulos parametrizados, imagen opcional verificada, plan completo sin reemplazos comunicado por el autor | Ciclo completo con estado, IDs y entorno aislados |
| Redes y almacenamiento | `vmbr11`, `vmbr12` y `vmbr21` | APP A en `local-lvm`, APP B en `local` con QCOW2. Separación lógica confirmada por API | Host único. Independencia física sin acreditar |
| Acceso endurecido | ProxyJump y UFW inicial en apps | UFW activo y alcance mínimo en las cuatro VM. SSH con llave, rechazo de root y contraseña, bastión `/32`, pruebas positivas y negativas | Probar el aprovisionamiento automatizado en invitados nuevos |
| Redundancia de aplicación | Prueba histórica de apagado de VM: 272/274 HTTP 200 | `/healthz` activo y 359/361 HTTP 200 ante parada del servicio. DOWN/UP separados por 9,71 s | Sincronizar relojes para calcular parada a detección con precisión |
| Estado remoto | HTTP GitLab y PBKDF2/AES-GCM declarados | Payload cifrado leído por OpenTofu y rechazo de bloqueo observado | Contención controlada y confirmación de rotación del token expuesto |
| Validaciones | Validaciones históricas registradas | OpenTofu, TFLint, Gitleaks y comprobación de sintaxis de Ansible | Validar sobre un entorno desechable el aprovisionamiento completo |

## Proveedor, inventario y reemplazos

La API confirmó dos almacenes de imágenes habilitados en `pve`: `local-lvm` con unos 13,84 GiB libres y `local` con unos 13,11 GiB libres. Esto acredita la separación lógica de la Ruta B. El espacio informado no acredita capacidad reservada ni un entorno desechable: la raíz de desarrollo usa el nodo, IDs y bridges del laboratorio. El ensayo completo requiere un destino aislado, estado exclusivo, IDs libres y una copia de la configuración con reservas explícitas de red y almacenamiento. Los archivos existentes ya contienen la importación con checksum, el arranque diferido, el paso de KVM en el host y el playbook de invitados. Queda por verificar esa secuencia de extremo a extremo y automatizar su coordinación.

- El proveedor 0.124.0 permite importar con `disk.import_from` y descargar contenido `import` con checksum. En un ensayo nuevo, configurar `bootstrap_image` con la URL HTTPS fechada del QCOW2 oficial de Ubuntu Noble y su SHA-256 publicado. El nombre de destino termina en `.qcow2`. Proxmox necesita salida HTTPS, un almacenamiento `local` que admita `import` y los permisos de descarga. El laboratorio activo conserva por defecto la referencia a la imagen histórica. [VM](https://raw.githubusercontent.com/bpg/terraform-provider-proxmox/v0.124.0/docs/resources/virtual_environment_vm.md) · [Descarga](https://raw.githubusercontent.com/bpg/terraform-provider-proxmox/v0.124.0/docs/resources/virtual_environment_download_file.md)
- `kvm_arguments` añade argumentos a QEMU. La opción nativa `kvm` de Proxmox se gestiona por separado. En un nodo de ensayo aislado, con los IDs libres y sin autoarranque, crear las VM con `start_vms=false`. Desde la consola del nodo ejecutar la copia de `infra/provision/prepare-kvm.sh --nodo-aislado` y comprobar `kvm: 0` antes del primer arranque. Después revisar un plan con `start_vms=true`. Mantener `start_vms=true` en el laboratorio activo: el valor contrario puede provocar una parada. [Configuración QEMU en Proxmox](https://pve.proxmox.com/pve-docs/qm.conf.5.html)
- Cloud-Init sigue inicializando IP y llave. Ansible configura los invitados por SSH. Añadir `user_data_file_id` puede forzar reemplazos. Cambiar el pool o el origen del disco puede tocar volúmenes incluso en una actualización en sitio. Los valores por defecto conservan la topología existente y `prevent_destroy` protege las VM y bridges mientras sus recursos sigan declarados. Con comprobaciones estáticas queda por verificar el drift. En una fase autorizada, revisar un plan autenticado con refresco y bloquear cualquier alta inesperada, borrado, reemplazo, cambio de volumen, NIC, red, arranque o reinicio. Para desplegar Ansible sobre los invitados activos no hace falta aplicar IaC de Proxmox. [Explicación del mantenedor](https://github.com/bpg/terraform-provider-proxmox/issues/2901)
- Inventariar en Proxmox con `pvesm status`, `pvesm config`, `ip -br link`, `qm config <id>` y `qm pending <id>`. Confirmar soporte de imágenes, capacidad, volúmenes y discos físicos subyacentes. Probar pools distintos mediante `app_disk_datastores` en el ensayo aislado. `logiandes` es un pool de recursos. La caída del host único o del HAProxy único sigue afectando al servicio, aunque existan dos redes y dos pools.

## Procedimiento de despliegue para un ensayo aislado

1. Instalar Ansible y `ansible-galaxy collection install -r infra/provision/requirements.yml` en un controlador Linux. Cargar la llave privada localmente, verificar las claves de host por consola y mantener `known_hosts`. Confirmar que el bastión alcanza por SSH ambas apps y la IP privada del LB (`10.0.11.2`). Confirmar sudo, Python 3 y UFW. Si las apps aisladas no disponen de UFW, preparar paquetes Noble firmados y sus dependencias o preparar la imagen de ensayo antes de segmentar. En el LB verificar acceso a repositorios o paquetes de HAProxy.
2. Respaldar SSH, UFW, HAProxy y unidades actuales. Mantener consola Proxmox abierta. Revisar `sshd -T`, `ufw status numbered`, `ss -lntp`, reglas externas y estado IPv6. Identificar el proceso o unidad heredada que ocupa 8080 en cada app.
3. Configurar un invitado a la vez con `ansible-playbook -i infra/provision/inventory.yml infra/provision/site.yml --limit NOMBRE -e admin_cidr=IP_ADMIN/32`. Empezar por bastión y probar una conexión nueva. Migrar cada app con la otra sana. Antes de detener y deshabilitar la unidad heredada identificada, drenar la app según el procedimiento autorizado del LB. Confirmar `/` y `/healthz` desde el LB con la identidad correcta antes de devolverla a servicio. Si falla, detener la unidad nueva, restaurar la configuración respaldada y reactivar la anterior. Cambiar HAProxy al final y validar ambas apps. Su plantilla se comprueba antes de recargar.
4. Probar SSH con llave al bastión desde el /32, y rechazo desde otro origen con ruta válida. Desde el origen permitido probar rechazo de root, contraseña y teclado interactivo. Probar SSH a las apps vía ProxyJump y denegación desde el LB. Probar HTTP directo a apps desde el LB y denegación desde el bastión. Probar el frontal desde la red cliente. Usar conexiones nuevas sin multiplexación y conservar configuración efectiva de SSH, reglas IPv4/IPv6 y resultados.

## Estado GitLab y validaciones

Revocar y rotar el token expuesto. En una raíz y estado GitLab **desechables**, usar HTTPS y replicar `backend.tf`. Inyectar secretos por entorno o gestor de secretos. Usar `TF_HTTP_LOCK_ADDRESS` y `TF_HTTP_UNLOCK_ADDRESS` con sufijo `/lock` y métodos POST y DELETE. En fase autorizada, un cliente ejecuta una operación controlada sobre un recurso local `terraform_data` que mantiene el bloqueo mientras espera, sin proveedor Proxmox. Otro ejecuta `tofu plan -lock-timeout=5s` sobre ese mismo estado. Conservar el error de contención y verificar que el segundo puede planificar tras la liberación normal. [Estado GitLab](https://docs.gitlab.com/user/infrastructure/iac/terraform_state/)

Introducir un marcador público en el estado desechable. Consultar el objeto crudo autenticado y confirmar el envoltorio cifrado y la ausencia del marcador en claro. Comprobar en memoria que la frase correcta lo lee y otra falla. Guardar solo la síntesis redactada. El almacenamiento interno de GitLab requiere corroboración de la instancia o servicio. [Cifrado de OpenTofu](https://opentofu.org/docs/language/state/encryption/)

Crear un directorio de evidencias fuera del repositorio. Registrar versiones, SHA, salida y código de retorno por comando. Usar un entorno preparado para validación local. En un checkout limpio, instalar dependencias mediante `tofu -chdir=infra/envs/dev init -backend=false -lockfile=readonly` sin credenciales del backend. Una frase ficticia se puede inyectar para resolver el bloque de cifrado durante el análisis estático de una copia aislada.

```text
tofu fmt -check -recursive infra
tofu -chdir=infra/envs/dev validate -no-color
tflint --chdir=infra/envs/dev --recursive --no-color
gitleaks git --redact --no-color .
gitleaks dir --redact --no-color infra
gitleaks dir --redact --no-color docs
ansible-playbook -i infra/provision/inventory.yml infra/provision/site.yml --syntax-check
bash -n infra/provision/prepare-kvm.sh
```

## Procedimiento para repetir la medición en un ensayo autorizado

1. En fase autorizada sincronizar relojes y registrar carga, versiones, `inter`, `fall`, `rise` y `timeout check`. Ejecutar en la estación cliente `python3 docs/scripts/monitor-failover.py monitor http://192.168.204.20/ --seconds 360 --interval 0.5 > solicitudes.csv`. Desde otra terminal del mismo equipo ejecutar `python3 docs/scripts/monitor-failover.py mark > eventos.csv` y agregar marcas con `mark NOMBRE >> eventos.csv`. Usar archivos nuevos.
2. Conservar transiciones DOWN/UP con hora UTC en el receptor de logs de HAProxy (`local0`). Corroborar por `show stat` en `/run/haproxy/admin.sock`. Muestrear también `/healthz` directo hacia APP A desde el LB para registrar cuándo vuelve a estar lista.
3. Tras confirmar ambas apps sanas, parar solo el servicio de APP A y mantener APP B activa. Registrar solicitud y confirmación de parada y arranque, DOWN/UP y primera respuesta APP A. Una prueba adicional de arranque de VM requiere autorización y mide también el arranque del invitado.
4. Contar HTTP 200, otros códigos, `000` y respuestas 200 sin identidad. Medir parada a DOWN, disponibilidad directa a UP y UP a primera respuesta de cliente. Repetir con 2000 ms/2/2 y variar un parámetro por vez preservando el resto de condiciones. Registrar rango, mediana y tamaño de muestra. Los intervalos dependen de la fase y duración de cada chequeo. Guardar CSV y logs redactados. [Manual HAProxy 2.8](https://docs.haproxy.org/2.8/configuration.html)
