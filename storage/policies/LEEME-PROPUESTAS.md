# Propuesta de menor privilegio — NO APLICADA

Los archivos `backups-restringido.PROPUESTA.json` y `expiracion.PROPUESTA.json` **no son las políticas desplegadas**. La política activa que refleja el informe sigue siendo `backups.json`, con `DeleteObject` sobre `pg-backups/*`.

Durante el FULL, pgBackRest ejecutó `DELETE` sobre `repo/backup/logiandes/latest`. El ejemplo restringido contempla permitir `DeleteObject` **solo** para ese puntero y reservar el borrado de respaldos vencidos a una identidad distinta. Esto reduce el alcance del borrado, pero **no prueba** aún que todas las operaciones de respaldo, retención y recuperación funcionen con dicha política. Además, la cuenta restringida todavía podría borrar el puntero `latest`: no satisface literalmente una política sin borrado.

Antes de sustituir la política activa: probar un FULL, WAL, `verify`, restauración y `expire` en entorno aislado; verificar un `Access Denied` al intentar borrar un objeto de respaldo real y revisar versionado, marcadores de eliminación y capacidad de recuperación de versiones. No aplicar directamente estas plantillas a producción ni asignar `expiracion` a pgBackRest en operación normal.
