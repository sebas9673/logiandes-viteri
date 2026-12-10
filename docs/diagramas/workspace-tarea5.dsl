// LogiAndes - C4 de la implementación real al 10-12-2026 (Tarea 5).
// Complementa workspace.dsl, que conserva la arquitectura inicial propuesta.
// Los contenedores representan funciones lógicas; distribución en VM documentada
// en docs/tarea5/resultados-y-limitaciones.md.
workspace "LogiAndes - Tarea 5" "Integracion asincrona implementada en el laboratorio Proxmox" {
    !identifiers hierarchical

    model {
        operador = person "Operador de laboratorio" "Ejecuta pruebas de creación de pedidos y revisa resultados."
        plataforma = softwareSystem "LogiAndes (laboratorio)" "Procesamiento asíncrono de pedidos con SAGA y outbox." {
            productor = container "Productor de pedidos" "Inserta pedido, SAGA y evento outbox en una transacción local." "Python 3.12 + psycopg2"
            relay = container "Relay del outbox" "Publica eventos pendientes con publisher confirms y marca enviado tras la confirmación." "Python 3.12 + Pika"
            saga = container "Orquestador SAGA" "Persiste transiciones y coordina reservar cupo, asignar vehículo y compensar." "Python 3.12"
            credito = container "Crédito" "Reserva y libera cupo, responde con eventos." "Python 3.12"
            despacho = container "Despacho" "Asigna vehículo o comunica indisponibilidad." "Python 3.12"
            rastreo = container "Rastreo" "Registra los eventos de seguimiento del pedido." "Python 3.12"
            facturacion = container "Facturación" "Registra una factura idempotente por pedido confirmado; sin emisión externa SRI." "Python 3.12"
            notificaciones = container "Notificaciones" "Persiste notificaciones simuladas; no envía correo real." "Python 3.12"
            pg = container "PostgreSQL HA" "Pedidos, SAGA, outbox, inbox e idempotencia; Patroni líder y réplica síncrona." "PostgreSQL 16 + Patroni" {
                tags "Database"
            }
            balanceador = container "HAProxy PostgreSQL" "Enruta escrituras al líder según health checks Patroni en el puerto 5432." "HAProxy TCP" {
                tags "Infraestructura"
            }
            broker = container "Clúster de mensajería" "Tres nodos y colas quorum replicadas; DLQ, reintentos y permisos por servicio." "RabbitMQ 4.2.9, AMQPS 5671" {
                tags "Cola"
            }
        }

        operador -> plataforma.productor "Inicia pruebas de pedidos" "CLI"
        plataforma.productor -> plataforma.balanceador "Crea pedido, estado SAGA y outbox" "PostgreSQL/5432"
        plataforma.relay -> plataforma.balanceador "Lee y confirma filas de outbox" "PostgreSQL/5432"
        plataforma.relay -> plataforma.broker "Publica eventos con confirmación" "AMQPS/TLS 5671"
        plataforma.broker -> plataforma.saga "Entrega eventos SAGA" "AMQPS/TLS 5671"
        plataforma.broker -> plataforma.credito "Entrega comandos de cupo" "AMQPS/TLS 5671"
        plataforma.broker -> plataforma.despacho "Entrega comandos de despacho" "AMQPS/TLS 5671"
        plataforma.broker -> plataforma.rastreo "Entrega eventos" "AMQPS/TLS 5671"
        plataforma.broker -> plataforma.facturacion "Entrega eventos" "AMQPS/TLS 5671"
        plataforma.broker -> plataforma.notificaciones "Entrega eventos" "AMQPS/TLS 5671"
        plataforma.saga -> plataforma.balanceador "Persiste estado, deduplicación y outbox" "PostgreSQL/5432"
        plataforma.credito -> plataforma.balanceador "Persiste reserva y outbox" "PostgreSQL/5432"
        plataforma.despacho -> plataforma.balanceador "Persiste asignación y outbox" "PostgreSQL/5432"
        plataforma.rastreo -> plataforma.balanceador "Persiste evento y deduplicación" "PostgreSQL/5432"
        plataforma.facturacion -> plataforma.balanceador "Persiste factura y deduplicación" "PostgreSQL/5432"
        plataforma.notificaciones -> plataforma.balanceador "Persiste registro y deduplicación" "PostgreSQL/5432"
        plataforma.balanceador -> plataforma.pg "Ruta activa al líder Patroni" "PostgreSQL/5432"
    }

    views {
        systemContext plataforma "LogiAndes_T5_Contexto" {
            include *
            autoLayout lr
        }
        container plataforma "LogiAndes_T5_Contenedores" {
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
            element "Database" {
                shape cylinder
                background #DCEFE0
                color #173B25
                stroke #4B8060
            }
            element "Cola" {
                background #FFF0D9
                color #55360E
                stroke #B87825
            }
            element "Infraestructura" {
                background #EAE5FB
                color #32285A
                stroke #7562AD
            }
        }
    }
}
