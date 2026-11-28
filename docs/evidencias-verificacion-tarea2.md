# Anexo de evidencias de verificación de la Tarea 2

Fecha de verificación: 28/11/2026. Base de código auditada: `16f3404`. Se preservan los dos CSV históricos.

## Plan e inventario de Proxmox

- El intento de plan completo desde Codex terminó con código 1 antes de evaluar recursos. La sesión no tenía la frase de cifrado ni acceso configurado al backend GitLab. El error fue `Unable to compute static value` en la configuración PBKDF2. El plan parcial con `-exclude` y el bloqueo por `prevent_destroy` del plan completo proceden de la terminal de VS Code, según el autor. Siguen pendientes las rutas exactas de reemplazo y un plan completo satisfactorio.
- La API autenticada devolvió Proxmox VE 9.2.2 y un nodo visible, `pve`. Las cuatro VM estaban activas con `onboot=1` y `kvm=0`. Cada volumen `scsi0` de 6 GiB y cada volumen Cloud-Init `ide2` estaban en `local-lvm`. La API mostró `local-lvm` (LVM thin) y `local` (directorio), ambos de alcance local. La consulta adicional de membresía del clúster devolvió HTTP 403. Sigue sin acreditarse un segundo nodo ni pools de discos distintos para las apps.
- En `pve`, la API mostró activos `vmbr0`, `vmbr11`, `vmbr12` y `vmbr21`. Solo `vmbr0` mostró un puerto físico, `nic0`. Las IP de Cloud-Init leídas coinciden con el inventario del registro.

## Acceso y aplicación

Verificación SSH con llave, sin autenticación interactiva, comprobación estricta de claves de host y sin cambiar servicios.

| Destino | Resultado observado |
|---|---|
| Bastión | Acceso SSH con la llave desde `192.168.204.1`. UFW inactivo. `PasswordAuthentication no` y `KbdInteractiveAuthentication no`. `PermitRootLogin without-password` permite autenticación de root por llave según la política global observada. Sin evidencia de un filtro administrativo `/32` efectivo. |
| APP A | ProxyJump exitoso desde el bastión. El invitado vio `10.0.11.3` como origen. UFW activo, política entrante denegada, SSH desde `10.0.11.3` y HTTP 8080 desde `10.0.11.2`. SSH mostró los mismos valores globales de contraseña, teclado interactivo y root que el bastión. |
| APP B y LB privado | Tiempo de espera durante el intercambio del banner SSH vía ProxyJump desde el controlador. |
| LB por IP de acceso | Acceso SSH directo a `192.168.204.20` con llave. La configuración instalada y la plantilla renderizada pasaron `haproxy -c` sin recarga. Las comprobaciones activas consultan `GET /`, esperan 200 y usan `inter=2s`, `fall=2`, `rise=2`. Desde el LB, las dos apps devolvieron 404 en `/healthz`. |
| Frontal HTTP | Cuatro sondas a `/` devolvieron 200 con secuencia A/B/A/B. Las cuatro sondas a `/healthz` devolvieron 404. |

Ansible Core 2.21.6 y `community.general` 14.0.1 se instalaron en un directorio aislado. `ansible-playbook --syntax-check` pasó. Queda pendiente verificar un acceso de recuperación independiente antes de cambiar SSH o UFW. El playbook no se ejecutó contra las VM.

Una conexión adicional al bastión, limitada al cliente a contraseña y teclado interactivo, recibió solo la oferta `publickey` y terminó con `Permission denied (publickey)`. El LB pudo abrir TCP/22 hacia la IP del bastión. La prueba de root no produjo un rechazo de autenticación concluyente. La política global leída sigue admitiendo root por llave.

## Bloqueo y cifrado de GitLab

Transcripción proporcionada por el autor a partir de una terminal compartida en ChatGPT. No se dispone de un archivo original verificado.

```text
Error: Error acquiring the state lock
Error message: HTTP remote state already locked:
ID=06b7fc95-8156-4d95-9b17-a56f339f2a1f
Lock Info:
Operation: OperationTypePlan
Who: sebas9673
Version: 1.13.10
Created: 2026-11-28 21:53:20.182 +0000 UTC
```

Según el autor, el bloqueo se liberó y se volvió a ejecutar un plan. La respuesta acredita que GitLab rechazó adquirir un bloqueo activo. Quedan pendientes una prueba controlada de contención y la verificación del objeto cifrado del estado. PBKDF2/AES-GCM está declarado en el código. La revocación y rotación del token expuesto fuera del repositorio sigue sin confirmación.

## Failover histórico

- [Prueba inicial](ha-evidence.csv). 240 solicitudes, 238 HTTP 200, dos errores. Los eventos de VM no coinciden con la ventana de monitoreo.
- [Prueba sincronizada](failover-20261128-015037.csv). 274 solicitudes de 01:50:40 a 01:55:36 UTC, 272 HTTP 200, dos errores y 99,27 % de éxito observado. APP B respondió a 21 solicitudes entre el apagado confirmado y la solicitud de encendido. APP A volvió a responder a las 01:53:42 UTC, 126 s después del encendido confirmado. Ese intervalo incluye el arranque de Ubuntu sin KVM.
- La configuración histórica registrada usó comprobaciones a `/` con `inter=2s`, `fall=2` y `rise=2`. Los CSV no contienen los eventos internos DOWN/UP de HAProxy. Dos comprobaciones consecutivas son necesarias para declarar caída o recuperación. Con comprobaciones instantáneas a intervalos fijos, el intervalo de detección esperado sería aproximadamente 2 a 4 s. En ejecución influyen la fase del muestreo, la duración de cada comprobación y los timeouts. Los 126 s miden la reincorporación observada de extremo a extremo.
- La consulta de las fuentes disponibles de HAProxy en el LB no recuperó transiciones DOWN/UP para la ventana original. No se repitió el apagado.

## Validaciones estáticas

- OpenTofu 1.13.10: `fmt -check -recursive infra` y `validate` correctos. TFLint 0.66.0 sin advertencias.
- Gitleaks 8.30.1: 18 commits de la base auditada y archivos locales de `docs/` sin hallazgos.

## Rúbrica oficial

Fuente: transcripción de la consigna de UDLA MASC0003-8 proporcionada por el autor. Son cinco criterios de 20 puntos cada uno.

| Criterio | Descriptor del nivel EXCELENTE |
|---|---|
| Aplicación de infraestructura como código | Implementa módulos reutilizables y parametrizados de red y cómputo; despliega y destruye el entorno íntegramente con OpenTofu/Terraform y validaciones correctas. |
| Segmentación de red y redundancia | Configura subred pública, privadas de aplicación y de datos, dos nodos en zonas/hosts distintos y balanceador con comprobaciones de salud operativas. |
| Seguridad de acceso y gestión del estado | Implementa bastión, SSH solo por llaves, bloqueo de root, firewall mínimo, estado remoto bloqueado y protegido y verificación sin secretos en Git. |
| Pruebas de tolerancia a fallos y análisis | Ejecuta prueba controlada de caída y recuperación, registra solicitudes, detección y reincorporación, interpreta métricas y justifica ajustes de health checks. |
| Informe técnico y trazabilidad del repositorio | Entrega PDF claro con diagramas, reglas, resultados y enlace al repositorio etiquetado; documenta coherencia con la Tarea 1 y actualiza ADR cuando corresponde. |

La Ruta B admite Proxmox con separación de redes y pools de almacenamiento y exige documentar la limitación del host único. La auditoría acreditó separación de redes. Los discos de aplicación observados comparten pool.
