# Observabilidad de LogiAndes

Este directorio prepara una instalación de laboratorio. Los manifiestos y reglas tienen validaciones locales. Para confirmar ingestión, alertas, trazas y percentiles se requiere una prueba posterior en el clúster.

## Topología y capacidad

| Componente | Ubicación | Solicitud / límite de RAM | Datos |
| --- | --- | --- | --- |
| Collector contrib | Nodo `logi-k8s`, una réplica | 96 / 192 MiB | Lotes en memoria y lectura de CRI desde el final |
| Tempo monolítico | K3s | 128 / 512 MiB | PVC local de 2 GiB, retención 24 h |
| Loki monolítico | K3s | 128 / 320 MiB | PVC local de 2 GiB, retención 24 h |
| kube-state-metrics | K3s | 32 / 64 MiB | Deployments de `logiandes` |
| Alertmanager | K3s | 24 / 64 MiB | Cola y estado local temporal |
| Receptor SLO | K3s | 16 / 40 MiB | Evidencia JSON en logs del pod |
| Collector agente | Uno en APP A y APP B | Límite 128 MiB por VM | Lectura de JSON de servicios Docker seleccionados |

Los seis componentes del Proyecto Final en K3s suman **424 MiB de solicitudes y 1.192 MiB de límites**. Tempo conserva su solicitud de 128 MiB y aporta 512 MiB al límite. El aumento de 256 MiB elevó el subtotal de límites de 936 a 1.192 MiB. Incluyendo los contenedores principales de Prometheus, Grafana y Prometheus Adapter de Tarea 7, el subtotal versionado es **696 MiB de solicitudes y 2.088 MiB de límites** con una réplica por componente. Estos valores excluyen agentes Docker de APP A/B, proxies inyectados, contenedores auxiliares y el resto de K3s. Los límites expresan capacidad configurada. Medir el consumo y el margen real del nodo de 4 GiB y vigilar el espacio de `local-path`. Los agentes y el Collector pueden perder lotes durante reinicios o interrupciones. [Recursos de observabilidad de Tarea 7](../k8s/tarea7/observabilidad/) · [Configuración de Tempo](https://grafana.com/docs/tempo/latest/configuration/) · [Ingestión OTLP en Loki](https://grafana.com/docs/loki/latest/send-data/otel/)

## Red, permisos e imágenes

- Mantener Prometheus y Grafana del namespace `logi-observabilidad`. Los backends usan ClusterIP. Las NetworkPolicies limitan la consulta a Grafana y las escrituras a Collector. Comprobar el enforcement de NetworkPolicy, los selectores del Grafana existente y el nombre real del nodo antes de aplicar.
- K3s envía OTLP/HTTP a `http://pf-collector.logi-observabilidad.svc:4318` desde `logiandes`. Los agentes de APP A/B envían HTTPS con mTLS al NodePort privado 30419. Antes de habilitarlo, resolver la ruta desde ambas VM, limitar el origen a sus IP efectivas en el perímetro y firmar certificados con SAN y uso de servidor/cliente adecuados. El Secret `pf-collector-tls` contiene `tls.crt`, `tls.key` y `ca.crt` de confianza para clientes. Los agentes reciben certificados propios y su CA de servidor fuera de Git.
- El Collector K3s requiere lectura de `/var/log/pods` con hostPath de solo lectura y usuario 0 sin capacidades añadidas. Restringir ese permiso a este Deployment. El agente Docker lee directorios de logs en modo solo lectura, sin Docker socket. Los logs de aplicaciones se limitan a JSON estructurado y los del WAF a campos de estado y acción. El audit log crudo de ModSecurity, cuerpos y cabeceras quedan fuera de la ingestión.
- El scrape RabbitMQ requiere `rabbitmq_prometheus` activo en APP A, APP B y LB y acceso privado desde Prometheus a los tres endpoints de datos en 15692. Confirmar `/metrics/per-object` y sus labels `queue` y `vhost`. Grafana agrupa por vhost y cola y usa el máximo observado para evitar sumar exposiciones duplicadas. Verificar el estado de cada target y el quorum. kube-state-metrics solo lista y observa Deployments de `logiandes`. [Métricas Prometheus de RabbitMQ](https://www.rabbitmq.com/docs/prometheus)
- Las versiones de imágenes están fijadas en los manifiestos y en el script del agente. Preparar las imágenes para la arquitectura efectiva si las VMs carecen de salida a los registries. Reconstruir la imagen de aplicación con una etiqueta nueva y cargarla en K3s si se usa `imagePullPolicy: Never`. Conservar las etiquetas anteriores de la aplicación para reversión.

## Instalación autorizada posterior

### Restricción del Collector a APP A y APP B

Usar únicamente la dirección privada seleccionada de VM 214. En cada APP, ejecutar `ip route get "$K3S_PRIVATE_IP"` y registrar la IP `src` observada por el filtro de entrada. Las IP de datos `10.0.21.10` y `10.0.21.11` se usan solo si coinciden con ese trayecto. Registrar interfaz, IP de destino y los dos orígenes efectivos.

Antes de habilitar el NodePort, configurar en el perímetro de VM 214, antes del DNAT de K3s, dos permisos de entrada TCP/30419, uno por cada origen `/32`, y a continuación denegar el resto a ese puerto, incluidas otras interfaces o rutas hacia el nodo. Verificar que reglas anteriores no admitan el tráfico. El `externalTrafficPolicy: Local` del Service conserva la IP origen para tráfico externo. La NetworkPolicy deja 4319 disponible a cualquier origen, de modo que el filtro perimetral y el mTLS con la CA de agentes son controles necesarios. Mantener el acceso interno de K3s por 4318 separado. [Service NodePort](vm-ingress.yaml) · [NetworkPolicy](k8s/network.yaml) · [IP origen en servicios Kubernetes](https://kubernetes.io/docs/tutorials/services/source-ip/)

En una ventana autorizada, probar el handshake desde APP A y APP B con sus respectivos certificados y la CA del servidor. Desde un origen distinto, comprobar que TCP/30419 se bloquea. Desde una APP, repetir el handshake sin certificado de cliente y comprobar su rechazo. Guardar hora e IP de origen y el resultado de cada prueba sin registrar claves. Esta jornada no verificó las reglas activas del perímetro.

```bash
timeout 8 openssl s_client -connect "${K3S_PRIVATE_IP}:30419" \
  -servername "$COLLECTOR_DNS" -verify_hostname "$COLLECTOR_DNS" -verify_return_error -brief \
  -CAfile "$LOGI_TLS_DIR/ca.crt" -cert "$LOGI_TLS_DIR/tls.crt" -key "$LOGI_TLS_DIR/tls.key" </dev/null
```

### Secuencia de instalación

1. Confirmar capacidad y acceso. Preparar certificados fuera de Git y crear el Secret desde archivos privados.

   ```bash
   kubectl -n logi-observabilidad create secret generic pf-collector-tls \
     --from-file=tls.crt --from-file=tls.key --from-file=ca.crt
   kubectl apply -f observability/kube-state-rbac.yaml
   kubectl apply -k observability/k8s
   ```

2. Solo después de verificar el filtro de red, habilitar el acceso de agentes VM con `kubectl apply -f observability/vm-ingress.yaml`. En cada VM con los contenedores activos usar el alias apropiado y su directorio local de `services`. El comando requiere Docker con permisos de administración y el controlador `json-file`.

   ```bash
   LOGI_GATEWAY=https://nombre-privado-del-collector:30419 \
   LOGI_TLS_DIR=/ruta/privada/otel \
   bash observability/docker/start-agent.sh app-a /ruta/services
   ```

   En APP B usar `app-b` y declarar solo los roles trasladados en `LOGI_K3S_ROLES`, separados por espacios. El agente los omite y también omite los contenedores Docker detenidos. Si se recrea un contenedor de aplicación cambia su directorio de logs. Recrear el agente después del cambio para volver a resolver los montajes. Los servicios Docker con red host envían trazas a `http://127.0.0.1:14318`. Verificar que cada contenedor renovado tiene `OTEL_EXPORTER_OTLP_ENDPOINT` y un `OTEL_SERVICE_NAME` descriptivo. Los Deployments K3s seleccionados usan el endpoint ClusterIP anterior. Usar muestreo de entrada controlado al estimar p95 y mantener una configuración coherente entre procesos.

3. Extender Prometheus sin reemplazar su scrape de Saga ni las reglas existentes. El generador requiere PyYAML. Conservar una copia local del ConfigMap original antes del parche.

   ```bash
   kubectl -n logi-observabilidad get cm prometheus-t7 -o json > prometheus-original.json
   python observability/prometheus/render.py < prometheus-original.json > prometheus-pf.patch.json
   kubectl -n logi-observabilidad patch cm prometheus-t7 --type merge --patch-file prometheus-pf.patch.json
   kubectl -n logi-observabilidad rollout restart deploy/prometheus-t7
   ```

   Confirmar que siguen saludables `saga-t7` y el Adapter. Revisar los targets `pf-sql`, `pf-replicas` y `pf-rabbitmq` y comprobar la carga de reglas. El parche agrega un destino de Alertmanager sin quitar los existentes. El receptor de laboratorio escribe únicamente evidencia JSON de las alertas SLO seleccionadas y sus resoluciones. La configuración no envía correo o mensajería externa. [Verificación del receptor](../deployment/pendientes-final.md#7-receptor-slo)

4. Agregar las fuentes al release Grafana existente. Confirmar el nombre y fijar `GRAFANA_CHART` a la versión instalada.

   ```bash
   helm list -n logi-observabilidad
   helm upgrade grafana-t7 grafana-community/grafana -n logi-observabilidad \
     --version "$GRAFANA_CHART" --reuse-values -f observability/grafana/values.yaml
   ```

   Importar `dashboard.json` y seleccionar el Prometheus existente en la variable del tablero. Verificar el vínculo Loki→Tempo sobre un log con `trace_id` y Tempo→Loki desde un span de la misma traza. [Correlación de trazas y logs en Grafana](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/)

## Indicadores y alertas

- Disponibilidad interna de pedidos en 24 h con objetivo de 99,9 % para el laboratorio. El denominador contiene HTTP 201, 429 y 5xx de POST en Saga. Se excluyen rechazos de autenticación y validación y las respuestas emitidas antes de Saga. Sin solicitudes elegibles el indicador queda sin dato. El presupuesto restante se expresa como una fracción y puede ser negativo tras agotar el presupuesto.
- El tablero presenta por separado los 403 locales y 429 del WAF a partir del campo `action` del access log. Un 403 del upstream no cuenta como bloqueo local. El panel de errores HTTP de Saga incluye los códigos que vio la API.
- El percentil PostgreSQL mide la latencia de `cursor.execute` vista por la aplicación, incluida la comunicación con PostgreSQL. Las etiquetas se limitan a operación y tablas de negocio conocidas. El histograma se calcula en Collector a partir de spans de consultas, sin texto SQL ni parámetros y sin convertir el tiempo de transacción en percentil de consulta. Corresponde a los spans recibidos, por lo que el muestreo y la pérdida de telemetría afectan la cobertura.
- Los umbrales 14,4× y 6× combinan dos ventanas por alerta. Los valores son disparadores del laboratorio. Las ventanas no acreditan un objetivo contractual mensual. [Alerta rápida](runbooks/fast-burn.md) · [Alerta sostenida](runbooks/slow-burn.md)

## Reversión

Restaurar la configuración previa de exportación de las aplicaciones desde su revisión o archivo Compose anterior. Detener solo el agente de observabilidad si se retira de una VM. Eliminar el Service NodePort independiente. Restaurar en Prometheus el contenido previo de `prometheus.yml` y de `pf-rules.yml` desde la copia. Si esa clave anteriormente no existía, retirarla del ConfigMap. Reiniciar solo la réplica de Prometheus después de restaurar el ConfigMap. Restaurar el release Grafana y retirar el tablero del proyecto si corresponde.

Retirar los Deployments, Services, NetworkPolicies y el RBAC propios de esta ampliación después de cerrar accesos y detener la exportación. Conservar los PVC y certificados hasta decidir su disposición. Evitar borrar el namespace compartido o eliminar todo el Kustomize, que incluye los PVC.

## Validación local

Validar los YAML y renderizar con `kubectl kustomize observability/k8s`. Usar `otelcol-contrib validate --config` para ambos modos, `loki -verify-config` y la verificación de configuración de Tempo. Para Prometheus ejecutar `promtool check rules observability/prometheus/rules.yaml` y `promtool test rules observability/prometheus/rules.test.yaml`. La suite de servicios se ejecuta con `python -m unittest discover -s tests -v` desde `services/`. Las pruebas del generador se ejecutan con `python -m unittest discover -s observability/tests -v` y PyYAML.
