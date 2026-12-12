// LogiAndes - C4 de Tarea 6. Los flujos denegados representan sondas observadas.
workspace "LogiAndes - Tarea 6" "Seguridad Zero Trust en el laboratorio K3s" {
    !identifiers hierarchical

    model {
        cliente = person "Cliente del laboratorio" "Realiza solicitudes HTTPS y comprueba la autorización de Saga."
        sinMalla = softwareSystem "Pod de prueba sin malla" "Cliente de la sonda denegada en Facturación."
        workers = softwareSystem "Workers AMQP/SQL de Tarea 5" "Permanecen en las VM APP A y APP B, fuera de Kubernetes."
        plataforma = softwareSystem "LogiAndes (laboratorio K3s)" "Interfaces HTTP de demostración y controles de acceso." {
            waf = container "WAF" "Termina HTTPS y reenvía las solicitudes admitidas a Saga. ServiceAccount logiandes/waf." "Nginx + ModSecurity + OWASP CRS PL1"
            keycloak = container "Keycloak" "Proveedor OIDC del realm logiandes en el namespace logi-auth. Emite JWT y publica JWKS." "Keycloak 26.8.2"
            saga = container "API Saga" "ServiceAccount logiandes/saga. Valida JWT y roles en el GET protegido." "Python HTTP + Linkerd"
            credito = container "API Crédito" "ServiceAccount logiandes/credito." "Python HTTP + Linkerd"
            despacho = container "API Despacho" "ServiceAccount logiandes/despacho." "Python HTTP + Linkerd"
            facturacion = container "API Facturación" "ServiceAccount logiandes/facturacion. Puerto 8080 restringido a la identidad de Saga." "Python HTTP + Linkerd"
            rastreo = container "API Rastreo" "ServiceAccount logiandes/rastreo." "Python HTTP + Linkerd"
            notificaciones = container "API Notificaciones" "ServiceAccount logiandes/notificaciones." "Python HTTP + Linkerd"
            relay = container "API Relay" "ServiceAccount logiandes/relay." "Python HTTP + Linkerd"
        }

        cliente -> plataforma.waf "Envía solicitudes al borde" "HTTPS / NodePort 30080"
        cliente -> plataforma.keycloak "Solicita un JWT como logi-m2m" "OIDC Client Credentials"
        plataforma.waf -> plataforma.saga "Reenvía solicitudes admitidas" "HTTP 8080 sobre Linkerd mTLS"
        plataforma.saga -> plataforma.keycloak "Consulta las claves públicas por DNS interno" "JWKS / HTTP 8080"
        plataforma.saga -> plataforma.facturacion "Sonda autorizada (HTTP 200)" "HTTP 8080 sobre Linkerd mTLS"
        plataforma.notificaciones -> plataforma.facturacion "Sonda denegada (HTTP 403)" "HTTP 8080 sobre Linkerd mTLS"
        sinMalla -> plataforma.facturacion "Sonda denegada (HTTP 403)" "HTTP 8080 sin identidad mTLS"
    }

    views {
        systemContext plataforma "LogiAndes_T6_Contexto" {
            include *
            include workers
            autoLayout lr
        }
        container plataforma "LogiAndes_T6_Contenedores" {
            include *
            include workers
            autoLayout lr
        }
        styles {
            element "Element" {
                shape roundedbox
                background #E8EEF4
                color #1F2937
                stroke #64748B
            }
        }
    }
}
