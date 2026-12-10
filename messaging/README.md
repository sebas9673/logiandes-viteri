# LogiAndes — Tarea 5: mensajería RabbitMQ 4.2

Alcance de este paquete: **infraestructura del clúster + topología declarativa**. No incluye ni pretende acreditar aún servicios, SAGA, idempotencia o pruebas de carga. Evita alterar las configuraciones existentes de Patroni, MinIO, Vault y HAProxy.

## Nodos previstos

| VM | IP datos | RabbitMQ | Datos persistentes |
| --- | --- | --- | --- |
| 210 / APP A | 10.0.21.10 | rabbit@rmq-a | /srv/logiandes-data/rabbitmq |
| 211 / APP B | 10.0.21.11 | rabbit@rmq-b | /opt/logiandes/rabbitmq/data |
| 212 / LB | 10.0.21.2 | rabbit@rmq-lb | /opt/logiandes/rabbitmq/data |

**Control de capacidad antes del despliegue:** el host Proxmox tenía solo **187 MiB disponibles**. Confirmar capacidad antes de iniciar tres procesos RabbitMQ. VM 212 dispone solo de 1 GiB total. Hay un límite Docker de 512 MiB por nodo; no garantiza que ese límite baste para la prueba completa. Se necesitan medir alarmas de memoria/disco bajo carga.

## Preparación de archivos (antes de arrancar)

1. En un Linux con OpenSSL, ejecutar `sh scripts/generar-pki-y-entornos.sh` **una sola vez**. Genera una CA privada, certificados de servidor con SAN correcto y un cookie Erlang idéntico en los tres nodos. **Nunca regenerar después del primer arranque sin un procedimiento de rotación.**
2. Llevar `compose.yml` y `rabbitmq.conf` a cada VM, junto con `generated/<nombre>/.env` (como `.env`) y su carpeta `generated/<nombre>/certs` (como `certs`). Ejecutar desde un directorio `messaging` en cada VM.
3. En cada VM ejecutar `sudo sh scripts/preparar-vm.sh`: prepara permisos para RabbitMQ (UID 999), crea su directorio persistente y valida Compose. No subir secretos a GitHub.
4. En las tres VM, abrir **solo entre 10.0.21.10, 10.0.21.11 y 10.0.21.2** los puertos TCP **4369, 25672** para clúster. Para consumidores, abrir 5671/TCP exclusivamente desde IP autorizadas. La consola 15672/TCP debe limitarse a origen administrativo (o usar túnel SSH). Revisar UFW antes de hacer cambios, para no interrumpir los accesos existentes.
5. Comprobar `sudo docker compose config --quiet` en cada VM. Arrancar primero `rmq-a`, luego `rmq-b`, finalmente `rmq-lb`; comprobar la incorporación con `sudo docker exec logi-rabbitmq rabbitmqctl cluster_status` hasta ver los tres nodos **running**. Nunca usar `docker compose down -v`: destruiría la persistencia del broker.
6. **Después** de que el clúster tenga tres miembros, ejecutar **una sola vez** desde rmq-a: `sh scripts/importar-topologia.sh`. Eso crea las colas quorum con tres miembros disponibles para réplica, y aplica políticas DLQ y reintentos.
7. Crear las cuentas individuales mediante `sh scripts/crear-usuarios.sh` en rmq-a, manteniendo `generated/services.env` solo allí y fuera de Git. Verificar colas con `sudo docker exec logi-rabbitmq rabbitmqctl list_queues name type durable leader members` y `sudo docker exec logi-rabbitmq rabbitmq-queues quorum_status --vhost / q.rastreo`.

## Seguridad y límites

- TLS disponible en **5671**; puerto AMQP sin TLS 5672 deshabilitado. Los clientes validarán la CA, no usarán `verify=False`.
- El tráfico de distribución Erlang (25672) usa cookie para autenticación, **no está cifrado con TLS de distribución** en este alcance. El firewall debe restringirlo a los nodos. No afirmar mTLS entre nodos.
- Administración **15672 es HTTP**, no HTTPS. Debe quedar accesible exclusivamente a la administración a través de UFW o túnel SSH.
- La cuenta `logiadmin` se genera solo para laboratorio. `scripts/crear-usuarios.sh` declara siete cuentas por servicio con permisos de lectura/escritura limitados por recurso; guardar sus contraseñas solamente en `generated/services.env`, que está excluido de Git. Las futuras aplicaciones deben utilizar estas cuentas, nunca la administrativa.
- `definitions.json` incluye **6 colas de negocio**, **6 DLQ** y **3 colas de reintento** de quórum (15 en total). Todos los exchanges, bindings y políticas están versionados.
- Las colas de reintento llevan TTL de 5 s, 30 s y 120 s; la aplicación debe reenviar al exchange correcto **con la routing key original**, confirmar publicación y luego confirmar (ACK) el mensaje anterior. Los mensajes de las colas de reintento regresan a `logiandes.eventos` al expirar.
- DLQ por dominio (rastreo, facturación, notificaciones, SAGA, cupo, despacho). El límite de entregas de las colas de negocio es 5 y se usa dead-lettering `at-least-once` junto a `overflow=reject-publish`.
- **No iniciar prueba de carga hasta completar** outbox, publisher confirms, usuarios por servicio, consumidores idempotentes, lógica de reintentos y monitor DLQ.

## Referencias del proveedor

- https://www.rabbitmq.com/docs/4.2/clustering
- https://www.rabbitmq.com/docs/4.2/cluster-formation
- https://www.rabbitmq.com/docs/4.2/quorum-queues
- https://www.rabbitmq.com/docs/4.2/dlx
- https://www.rabbitmq.com/docs/4.2/definitions
