$sshOptions = @('-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
    '-o', 'ConnectTimeout=5', '-o', 'ServerAliveInterval=5', '-o', 'ServerAliveCountMax=2')

$inventory = [ordered]@{
    'logi-app-a' = 'sudo -n docker exec logiandes-patroni patronictl -c /etc/patroni/patroni.yml list && sudo -n docker exec logi-rabbitmq rabbitmq-diagnostics -q ping'
    'logi-app-b' = 'sudo -n docker exec logiandes-patroni patronictl -c /etc/patroni/patroni.yml list && sudo -n docker exec logi-rabbitmq rabbitmq-diagnostics -q ping'
    'logi-lb' = 'systemctl is-active haproxy && curl -fsS --max-time 5 http://192.168.204.20/healthz && sudo -n docker exec logi-rabbitmq rabbitmq-diagnostics -q ping'
    'logi-bastion' = 'systemctl is-active vault kes etcd && sudo -n env VAULT_ADDR=https://10.0.21.3:8200 VAULT_CACERT=/opt/logiandes/vault/certs/ca.crt vault status'
    'logi-k8s' = 'sudo -n k3s kubectl get --raw /readyz && sudo -n k3s kubectl -n logiandes get deploy,hpa,scaledobject && python3 ~/t8-transfer/t8-humo.py'
}

$failed = $false
foreach ($hostName in $inventory.Keys) {
    Write-Output "`n=== $hostName ==="
    $probe = "hostname; date -u; timedatectl show -p NTPSynchronized; free -m; df -h /; " + $inventory[$hostName]
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($probe))
    & ssh @sshOptions $hostName "echo $encoded | base64 -d | timeout 40 bash"
    if ($LASTEXITCODE -eq 0) {
        Write-Output "PASS $hostName (comandos completados; revisar estado y margen)"
    } else {
        Write-Output "FAIL $hostName (SSH o comprobacion remota, codigo $LASTEXITCODE)"
        $failed = $true
    }
}
if ($failed) { exit 1 }
