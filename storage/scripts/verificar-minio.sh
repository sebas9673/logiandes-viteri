#!/bin/sh
# SOLO APP A. Comprobaciones de lectura; requiere alias mc llamado logi para root.
set -eu
sudo mc admin info logi
sudo mc version info logi/documentos
sudo mc version info logi/pg-backups
sudo mc quota info logi/documentos
sudo mc quota info logi/evidencias
sudo mc quota info logi/pg-backups
sudo mc encrypt info logi/documentos
sudo mc encrypt info logi/evidencias
sudo mc encrypt info logi/pg-backups
sudo mc admin user ls logi
sudo mc admin policy info logi logi-backups
