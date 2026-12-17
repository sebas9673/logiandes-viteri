# Verificación operativa por VM

Para una ventana autorizada sobre las cinco VMs existentes. Registrar la revisión desplegada, el estado inicial, los dueños de los consumidores y la vía de recuperación por consola. Mantener fuera de Git los respaldos y salidas que contengan datos sensibles. [Despliegue y reversión](README.md)

## 213 — Bastión, etcd, Vault y KES

```bash
sudo ufw status
bash storage/scripts/verificar-vault-kes.sh
```

Verificar SSH por llave y quorum etcd con el cliente y certificados aprobados. Si Vault está sellado, recuperar mediante desellado autorizado. Ante un problema de SSH, conservar la sesión abierta y revisar las reglas desde consola. [Almacenamiento seguro](../storage/README.md)

## 210 — APP A

```bash
sudo docker ps --format '{{.Names}} {{.Status}}'
sudo docker exec logiandes-patroni patronictl -c /etc/patroni/patroni.yml list
sudo docker exec logi-rabbitmq rabbitmqctl cluster_status
```

Comprobar Relay, Saga, Crédito y Despacho. Si APP A continúa sin WAL, posponer el fallo del primario y seguir el procedimiento de recuperación de Patroni y pgBackRest. Si RabbitMQ carece de mayoría, recuperar sus miembros existentes antes de activar carga. [PostgreSQL](../docs/registro-tarea3.md) · [RabbitMQ](../messaging/README.md)

## 211 — APP B

```bash
sudo docker ps --format '{{.Names}} {{.Status}}'
sudo docker exec logiandes-patroni patronictl -c /etc/patroni/patroni.yml list
bash storage/scripts/verificar-minio.sh
```

Confirmar el líder real. Verificar que Facturación, Rastreo y Notificaciones consumen en una sola modalidad. Para recuperar Docker tras una intervención con KEDA, comprobar primero que terminaron los pods de los roles afectados y reanudar solo los servicios correspondientes. Mantener colas y volúmenes. [Traslado y reversión](../docs/tarea7/README.md#reversión)

## 212 — Balanceador

```bash
sudo haproxy -c -f /etc/haproxy/haproxy.cfg
sudo systemctl is-active haproxy
curl -fsS --max-time 5 http://192.168.204.20/healthz
```

Desde el equipo de verificación, con conexión SQL de lectura y TLS hacia HAProxy en `10.0.21.2:5432`, ejecutar `psql -X -w -c 'SELECT pg_is_in_recovery(), inet_server_addr();'`. Ante una regresión, recuperar la configuración anterior de HAProxy y validarla antes de recargar. [Rutas y failover](../docs/registro-tarea2.md)

## 214 — K3s

En la VM o con su contexto autorizado desde el equipo administrador:

```bash
kubectl get nodes
kubectl -n logiandes get deploy,pods,hpa,scaledobject
kubectl -n logiandes get events --field-selector type=Warning
kubectl -n logi-auth get pod,pvc
kubectl -n logi-observabilidad get deploy,svc,pvc
```

Confirmar que todos los consumidores activos usan una revisión que emite los atributos de negocio. Verificar la modalidad única de consumo y abrir Tempo desde una terminal aparte con `kubectl -n logi-observabilidad port-forward svc/pf-tempo 3200:3200`. Ante una regresión, recuperar la revisión previa del componente sin modificar el almacenamiento. [Observabilidad y reversión](../observability/README.md)

## Humo y recuperación

Ejecutar desde el equipo administrador el [humo explícito](../chaos/README.md#4-pedido-autenticado-extremo-a-extremo) tras revisar las cinco VMs. La prueba exige procesamiento del pedido en Saga, Crédito, Despacho, Rastreo, Facturación y Notificaciones. Si falla, guardar los roles faltantes y conciliar por RUN_ID antes de decidir cualquier nuevo POST. Evitar reenvíos automáticos de escrituras de resultado incierto.
