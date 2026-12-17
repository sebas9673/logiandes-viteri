workspace "LogiAndes - Proyecto Final" "Laboratorio de cinco VMs y ampliación de observabilidad preparada" {
    model {
        client = person "Cliente corporativo de laboratorio" "Emite pedidos autenticados."
        admin = person "Operador" "Administra y consulta evidencias."
        wms = softwareSystem "Oracle WMS" "Integración del caso pendiente."
        sri = softwareSystem "SRI" "Integración tributaria real pendiente."
        aws = softwareSystem "AWS S3" "Repositorio histórico documentado de pgBackRest."
        system = softwareSystem "LogiAndes" "Plataforma de pedidos y despacho en el laboratorio híbrido." {
            http = container "HTTP de aplicación" "Servicio redundante de Tarea 2" "HTTP 8080"
            lb = container "HAProxy" "Balancea HTTP y enruta PostgreSQL al líder mediante Patroni" "HAProxy"
            db = container "PostgreSQL y Patroni" "Pedidos, SAGA, Outbox y respaldos pgBackRest" "PostgreSQL 16"
            etcd = container "DCS" "Coordina liderazgo de Patroni" "etcd"
            rabbit = container "RabbitMQ" "Colas quorum, reintentos y DLQ" "AMQPS 5671"
            minio = container "MinIO" "Objetos y repositorio aislado ensayado para pgBackRest" "S3 sobre HTTPS"
            vault = container "Vault y KES" "Claves de cifrado de objetos" "Vault / KES"
            ssh = container "Bastión" "Acceso administrativo por llave" "SSH"
            dockerA = container "Procesos Docker APP A" "Relay, SAGA, Crédito y Despacho" "Python / Docker"
            dockerB = container "Procesos Docker APP B" "Rastreo, Facturación y Notificaciones antes del traslado" "Python / Docker"
            waf = container "WAF" "Entrada HTTPS y filtros CRS" "Nginx / ModSecurity"
            auth = container "Keycloak" "Realm logiandes y proveedor JWKS" "OIDC"
            saga = container "API Saga" "Pedidos autenticados y métricas" "Python / Linkerd"
            apis = container "Interfaces HTTP auxiliares" "Seis interfaces de Tarea 6; Facturación restringida a Saga" "K3s / Linkerd"
            workers = container "Workers K3s" "Facturación, Rastreo y Notificaciones según modalidad de operación" "AMQP / HPA de KEDA"
            metrics = container "Prometheus y Grafana" "Scrape de Saga y consulta de disponibilidad del flujo de pedidos" "Prometheus / Grafana"
            controllers = container "Control de escalado" "HPA, metrics-server, Prometheus Adapter y KEDA" "K3s"
            otel = container "Telemetría de Proyecto Final" "Collector, Tempo, Loki y captura de logs; integración validada localmente" "OTLP" {
                tags "Preparado"
            }
            agents = container "Agente Docker de Proyecto Final" "Recolección local por VM y envío mTLS" "OpenTelemetry" {
                tags "Preparado"
            }
        }

        client -> system "Crea pedidos en el laboratorio" "HTTPS"
        admin -> system "Administra el laboratorio y revisa evidencias" "SSH / HTTPS"
        system -> wms "Integración del caso pendiente de validación"
        system -> sri "Facturación tributaria pendiente de integración"
        system -> aws "Destino histórico de respaldo y WAL"
        client -> waf "Envía el POST de pedidos" "HTTPS 30080"
        client -> auth "Solicita JWT" "OIDC 30880"
        admin -> ssh "Accede al bastión" "SSH"
        admin -> metrics "Consulta métricas" "Grafana"
        waf -> saga "Reenvía tráfico admitido" "HTTP por Linkerd mTLS"
        saga -> auth "Consulta las claves JWKS" "HTTP interno"
        saga -> apis "Acceso autorizado a Facturación" "Linkerd mTLS"
        saga -> lb "Escribe pedido, SAGA y Outbox" "PostgreSQL 5432 TLS"
        lb -> http "Distribuye HTTP y comprueba /healthz" "HTTP 8080"
        lb -> db "Enruta escritura al primario" "PostgreSQL"
        db -> etcd "Consulta el DCS"
        db -> aws "Archivo histórico de WAL y respaldos" "S3"
        db -> minio "Restauración ensayada en instancia aislada" "S3 HTTPS"
        minio -> vault "Solicita claves por KES" "TLS"
        dockerA -> rabbit "Publica Outbox y consume mensajes" "AMQPS"
        dockerB -> rabbit "Consume en la modalidad Docker" "AMQPS"
        workers -> rabbit "Consume en la modalidad K3s" "AMQPS"
        dockerA -> lb "Lee y escribe estado de negocio" "PostgreSQL"
        dockerB -> lb "Persiste efectos en modalidad Docker" "PostgreSQL"
        workers -> lb "Persiste efectos en modalidad K3s" "PostgreSQL"
        metrics -> saga "Recolecta métricas"
        controllers -> metrics "Consulta RPS mediante Adapter"
        controllers -> rabbit "Consulta longitud de cola por KEDA" "AMQPS"
        saga -> otel "Exportación preparada" "OTLP"
        workers -> otel "Exportación preparada" "OTLP"
        dockerA -> agents "Envío local preparado" "OTLP"
        dockerB -> agents "Envío local preparado" "OTLP"
        agents -> otel "Envío preparado" "OTLP/HTTPS mTLS"
        metrics -> otel "Consulta trazas y logs preparada"

        deploymentEnvironment "Laboratorio" {
            deploymentNode "Host único pve" "Cinco VMs bajo Proxmox con KVM documentado." "Proxmox VE sobre VMware" {
                publicNet = infrastructureNode "vmbr0" "Red privada de acceso administrativo y del laboratorio." "192.168.204.0/24"
                appA = infrastructureNode "vmbr11" "Segmento APP A." "10.0.11.0/24"
                appB = infrastructureNode "vmbr12" "Segmento APP B." "10.0.12.0/24"
                dataNet = infrastructureNode "vmbr21" "Datos compartidos por PostgreSQL, RabbitMQ y almacenamiento." "10.0.21.0/24"
                a = deploymentNode "210 APP A" "vmbr11 y vmbr21. PostgreSQL, etcd, RabbitMQ, MinIO y procesos Docker." "VM Proxmox" {
                    containerInstance http
                    containerInstance db
                    containerInstance etcd
                    containerInstance rabbit
                    containerInstance minio
                    containerInstance dockerA
                    containerInstance agents
                }
                b = deploymentNode "211 APP B" "vmbr12 y vmbr21. Primario PostgreSQL en la última comprobación documentada." "VM Proxmox" {
                    containerInstance http
                    containerInstance db
                    containerInstance etcd
                    containerInstance rabbit
                    containerInstance minio
                    containerInstance dockerB
                    containerInstance agents
                }
                l = deploymentNode "212 LB" "vmbr0, vmbr11, vmbr12 y vmbr21. HAProxy HTTP y PostgreSQL." "VM Proxmox" {
                    containerInstance lb
                    containerInstance rabbit
                }
                s = deploymentNode "213 Bastión" "vmbr0, vmbr11, vmbr12 y vmbr21. Acceso SSH, etcd, Vault y KES." "VM Proxmox" {
                    containerInstance ssh
                    containerInstance etcd
                    containerInstance vault
                }
                k = deploymentNode "214 logi-k8s" "Entrada privada 192.168.204.22. Inventario efectivo de NIC y rutas pendiente." "VM Proxmox" {
                    containerInstance waf
                    containerInstance auth
                    containerInstance saga
                    containerInstance apis
                    containerInstance workers
                    containerInstance metrics
                    containerInstance controllers
                    containerInstance otel
                }
                publicNet -> l "Acceso HTTP del laboratorio"
                publicNet -> s "Administración SSH"
                publicNet -> k "Acceso por IP privada; verificar puente efectivo"
                appA -> a "Red de aplicación A"
                appB -> b "Red de aplicación B"
                dataNet -> a "Red de datos"
                dataNet -> b "Red de datos"
                dataNet -> l "HAProxy PostgreSQL y RabbitMQ"
                dataNet -> s "etcd y Vault/KES"
            }
        }
    }

    views {
        systemContext system "PF_Contexto" {
            include *
            autoLayout lr
        }
        container system "PF_Contenedores" {
            include *
            autoLayout lr
        }
        deployment system "Laboratorio" "PF_Despliegue" {
            include *
            autoLayout lr
        }
        styles {
            element "Element" {
                shape roundedbox
                background #E8EEF4
                color #1F2937
                stroke #64748B
            }
            element "Preparado" {
                background #FFF0D9
                stroke #B87825
            }
        }
    }
}
