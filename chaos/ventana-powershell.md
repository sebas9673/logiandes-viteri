# Ventana de ensayos desde PowerShell

Procedimiento pendiente de ejecución. Usar una ventana independiente por ensayo. Confirmar copias, consola Proxmox, acceso SSH por alias verificados, relojes sincronizados y objetivos RTO/RPO antes de empezar. Registrar los límites de aborto acordados y un responsable de recuperación. No combinar intervenciones ni cambiar umbrales para inducir escalado.

## Preparación común

Desde la raíz del repositorio, en una terminal PowerShell por ensayo. Reutilizar las variables privadas del laboratorio para WAF, CA y Keycloak.

```powershell
$env:RUN_ID = 'T8-CAOS-' + (Get-Date).ToUniversalTime().ToString('yyyyMMddHHmmss')
$E = Join-Path "$HOME/Documents/LogiAndes-T8-Evidencias" $env:RUN_ID
New-Item -ItemType Directory -Path $E -ErrorAction Stop | Out-Null
function Marca($Evento) {
    "$( [DateTimeOffset]::UtcNow.ToString('o')),$Evento" | Add-Content "$E/eventos.csv"
}
$Ssh = @('-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=8')
ssh @Ssh logi-k8s 'sudo -n k3s kubectl -n logiandes get deploy,pod,hpa,scaledobject'
```

Si el ensayo requiere pedidos, ejecutar en otra terminal con el mismo `RUN_ID` y carpeta `$E`. Usar la rampa existente, con máximo ofrecido de 8/s y seis minutos de duración. Confirmar en línea base que ya se completan pedidos. Detener el generador con Ctrl+C si se pierde acceso de recuperación o se observa pérdida inesperada de escritura, quórum o servicio fuera del alcance. Guardar la captura parcial.

```powershell
$env:PERFIL = 'rampa'
$env:RECORD_ORDERS = '1'
k6 run --log-format raw --console-output "$E/pedidos.jsonl" --summary-export "$E/resumen.json" tests/tarea7/pedidos.js
```

## 1. APP A

Confirmar los dos backends, quórum de etcd y RabbitMQ al perder APP A, primario PostgreSQL distinto de APP A, acceso de recuperación por consola y HTTP 201 antes del fallo. Si uno falla, cancelar. En otra terminal iniciar el monitor HTTP existente con `python docs/scripts/monitor-failover.py monitor http://192.168.204.20/ --seconds 360` y guardar la salida. Seguir el [procedimiento de fallo de la VM](README.md#1-caída-de-nodo-de-aplicación): solo en consola autorizada, apagado normal de VM 210 y comprobación de estado. Registrar `Marca fallo_confirmado` desde PowerShell y conservar DOWN/UP de HAProxy. Si el apagado no termina, abortar sin forzarlo. Recuperar por consola con `qm start 210` y verificar ambos backends y dependencias antes de marcar `app_a_recuperada`. Esperar drenaje y usar la [conciliación de pedidos](../deployment/pendientes-final.md#1-caída-de-app-a-con-pedidos-autenticados).

## 2. Primario PostgreSQL

Verificar con Patroni quién es el primario. Continuar solo con una réplica sana, al día y elegible, quórum de etcd y una base de ensayo dedicada. Si falta WAL, hay liderazgo ambiguo o no se conoce el modo de réplica, abortar. Usar exclusivamente el [generador SQL existente](README.md#2-caída-del-primario-postgresql) con `PG_TEST_DSN` privado, `TEST_DB` y `REPL_MODE` comprobados. Acotar a 120 segundos con `--duration-sec 120`. Esta prueba usa SQL, sin k6 simultáneo.

```powershell
python data/scripts/failover_probe.py init --expected-db $env:TEST_DB
python data/scripts/failover_probe.py run --expected-db $env:TEST_DB --mode $env:REPL_MODE --duration-sec 120 --out "$E/pg"
```

Desde otra terminal, solo después de confirmar el nodo líder, usar `ssh @Ssh $Primario 'sudo -n docker stop logiandes-patroni'`. Confirmar la parada y ejecutar `python data/scripts/failover_probe.py mark --out "$E/pg" --event fallo_confirmado`. Si se pierde quórum o la elección excede el objetivo acordado, interrumpir la prueba y recuperar. Usar `ssh @Ssh $Primario 'sudo -n docker start logiandes-patroni'`. Confirmar un único líder, reincorporación de la réplica y escritura a través de HAProxy. No forzar promoción ni tocar volúmenes. Ejecutar `python data/scripts/failover_probe.py report --out "$E/pg"` para conservar RTO, RPO y ACK perdidos.

## 3. Consumidor de Facturación

Confirmar una única modalidad de consumo para `q.facturacion`, relay operativo y una réplica disponible si opera en K3s. Guardar cola inicial, DLQ, consumidores y un lote con pedidos exitosos. Si la réplica ya está ausente o la recuperación automática no es verificable, abortar.

```powershell
ssh @Ssh logi-k8s 'sudo -n k3s kubectl -n logiandes get pod -l app=worker-facturacion -o wide'
```

En la ventana autorizada, copiar a `$Pod` solo el nombre del pod Ready aprobado y ejecutar `ssh @Ssh logi-k8s "sudo -n k3s kubectl -n logiandes delete pod $Pod --wait=false"`. El controlador debe sustituirlo. Si el consumidor está en Docker, usar la [parada y restauración del Compose existente](README.md#3-caída-del-consumidor-de-facturación) vía `logi-app-b` desde su directorio de servicios. Abortarlo si otros consumidores o colas degradan fuera del alcance. Confirmar que Facturación recupera readiness AMQP, que la cola drena y que sigue activa solo la modalidad original. Conciliar facturas y duplicados con la consulta de solo lectura. Registrar reentrega únicamente si se observó el mismo `message_id`.

## Conciliación desde PowerShell

Confirmar primero que `$DbPrimario` contiene el alias SSH del primario observado y que se mantiene el mismo `RUN_ID` del generador. El ejemplo reutiliza el acceso local de administración al contenedor y fuerza una transacción de solo lectura. Guardar el resultado solo si el comando termina correctamente.

```powershell
if ($env:RUN_ID -notmatch '^T8-CAOS-[0-9]{14}$') { throw 'RUN_ID inválido' }
$csv = "BEGIN READ ONLY;`n" + (Get-Content -Raw chaos/reconcile.sql) + "`nROLLBACK;`n"
$rows = $csv | ssh @Ssh $DbPrimario "sudo -n docker exec -i -u postgres logiandes-patroni psql -X -w -q --csv -P footer=off -v ON_ERROR_STOP=1 -v run_id=$env:RUN_ID -d postgres"
if ($LASTEXITCODE -ne 0 -or $rows[0] -notmatch '^id,cliente,pedido,saga,') { throw 'Falló la conciliación' }
$rows | Set-Content "$E/conciliacion-sql.csv" -Encoding UTF8
```
