# Evidencias de Tarea 3

Copiar las salidas originales de las VM al repositorio desde PowerShell:

```powershell
scp -r logi-app-b:~/t3-async-01 .\data\evidencias\
scp -r logi-app-a:~/t3-sync-01 .\data\evidencias\
```

Cada carpeta original contiene `intentos.csv`, `marcadores.csv`, `run.json`, `resumen.json` y marcador de cierre. El marcador `finalizado.txt` síncrono fue creado manualmente tras finalizar el proceso; no ocultarlo.

Completar además las salidas de `patronictl list` y `pgbackrest info` reales, y capturas de PITR (DELETE, restore, consulta recuperada). Revisar que ninguna captura incluya tokens, claves ni contraseñas.
