# Ejecutar en la PowerShell que ya tiene configurado el entorno de LogiAndes.
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$required = @(
    'TF_HTTP_ADDRESS', 'TF_HTTP_LOCK_ADDRESS', 'TF_HTTP_UNLOCK_ADDRESS',
    'TF_HTTP_LOCK_METHOD', 'TF_HTTP_UNLOCK_METHOD',
    'TF_HTTP_USERNAME', 'TF_HTTP_PASSWORD', 'TF_VAR_state_passphrase',
    'PROXMOX_VE_ENDPOINT', 'PROXMOX_VE_API_TOKEN'
)
$missing = @($required | Where-Object { -not [Environment]::GetEnvironmentVariable($_, 'Process') })
if ($missing.Count) {
    throw ('Faltan variables en este proceso: ' + ($missing -join ', '))
}
if ($env:TF_HTTP_ADDRESS -ne 'https://gitlab.com/api/v4/projects/89566274/terraform/state/dev') {
    throw 'El backend no coincide con el estado dev de LogiAndes.'
}
if ($env:TF_HTTP_LOCK_ADDRESS -ne "$env:TF_HTTP_ADDRESS/lock" -or
    $env:TF_HTTP_UNLOCK_ADDRESS -ne "$env:TF_HTTP_ADDRESS/lock" -or
    $env:TF_HTTP_LOCK_METHOD -ne 'POST' -or $env:TF_HTTP_UNLOCK_METHOD -ne 'DELETE') {
    throw 'La configuracion de bloqueo del estado GitLab no coincide con la esperada.'
}
if (Get-ChildItem Env: | Where-Object Name -Match '^TF_CLI_ARGS($|_)') {
    throw 'Retira TF_CLI_ARGS* de esta sesión antes de ejecutar el diagnóstico.'
}

function Get-VmFields($value) {
    [ordered]@{
        started = $value.started
        on_boot = $value.on_boot
        disk = @($value.disk | Where-Object { $_ } | ForEach-Object {
            [ordered]@{
                interface = $_.interface
                datastore_id = $_.datastore_id
                import_from = $_.import_from
                file_format = $_.file_format
                path_in_datastore = $_.path_in_datastore
                size = $_.size
            }
        })
        initialization = @($value.initialization | Where-Object { $_ } | ForEach-Object {
            [ordered]@{
                datastore_id = $_.datastore_id
                interface = $_.interface
                ip_config = $_.ip_config
                custom_user_data = [bool]$_.user_data_file_id
            }
        })
    }
}

$repo = git rev-parse --show-toplevel
if ($LASTEXITCODE -ne 0) { throw 'Ejecuta el script desde el repositorio.' }
$tempParent = (Resolve-Path -LiteralPath ([IO.Path]::GetTempPath())).Path.TrimEnd('\')
$diagnosticRoot = Join-Path $tempParent ('logiandes-plan-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $diagnosticRoot | Out-Null
try {
    $archive = Join-Path $diagnosticRoot 'infra.zip'
    git -C $repo archive --format=zip -o $archive HEAD infra
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo copiar el commit actual.' }
    Expand-Archive -LiteralPath $archive -DestinationPath $diagnosticRoot
    $compute = Join-Path $diagnosticRoot 'infra/modules/compute/main.tf'
    $source = [IO.File]::ReadAllText($compute)
    $guard = [regex]'(?m)^[ \t]*prevent_destroy[ \t]*=[ \t]*true[ \t]*\r?$'
    if ($guard.Matches($source).Count -ne 1) {
        throw 'La copia temporal no tiene exactamente una protección de VM reconocible.'
    }
    [IO.File]::WriteAllText($compute, $guard.Replace($source, '    prevent_destroy = false'))

    $dev = Join-Path $diagnosticRoot 'infra/envs/dev'
    $plan = Join-Path $diagnosticRoot 'diagnostico.tfplan'
    tofu "-chdir=$dev" init -reconfigure -input=false -lockfile=readonly -no-color
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo inicializar la copia.' }

    tofu "-chdir=$dev" plan -input=false -lock=true -lock-timeout=30s -detailed-exitcode -no-color "-out=$plan" | Out-Null
    if ($LASTEXITCODE -notin 0, 2) { throw "Plan de diagnóstico falló (código $LASTEXITCODE)." }

    $planData = tofu "-chdir=$dev" show -json $plan | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo leer el plan.' }
    $summary = [ordered]@{
        commit = (git -C $repo rev-parse HEAD)
        actions = @($planData.resource_changes | Where-Object { $_.mode -eq 'managed' } | ForEach-Object {
            [ordered]@{
                address = $_.address
                actions = $_.change.actions
                action_reason = $_.action_reason
                replace_paths = $_.change.replace_paths
            }
        })
        vms = @(
            foreach ($entry in $planData.resource_changes) {
                if ($entry.type -ne 'proxmox_virtual_environment_vm') { continue }
                $drift = $planData.resource_drift | Where-Object address -eq $entry.address | Select-Object -First 1
                [ordered]@{
                    address = $entry.address
                    remote_state = if ($drift) { Get-VmFields $drift.change.before } else { Get-VmFields $entry.change.before }
                    after_refresh = Get-VmFields $entry.change.before
                    desired = Get-VmFields $entry.change.after
                    unknowns = @($entry.change.after_unknown.PSObject.Properties.Name)
                }
            }
        )
    }
    $summary | ConvertTo-Json -Depth 15

    $credentialBytes = [Text.Encoding]::UTF8.GetBytes("${env:TF_HTTP_USERNAME}:${env:TF_HTTP_PASSWORD}")
    $authorization = 'Basic ' + [Convert]::ToBase64String($credentialBytes)
    $response = Invoke-RestMethod -Uri $env:TF_HTTP_ADDRESS -Headers @{Authorization = $authorization} -Method Get -MaximumRedirection 0
    if ($response -is [string]) { $response = ConvertFrom-Json -InputObject $response }
    [ordered]@{
        encrypted_payload_present = [bool]$response.encrypted_data
        key_provider_metadata_present = [bool]$response.meta
        readable_by_opentofu = $true
    } | ConvertTo-Json
}
finally {
    $resolved = (Resolve-Path -LiteralPath $diagnosticRoot).Path
    if ($resolved.StartsWith($tempParent + '\logiandes-plan-', [StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
