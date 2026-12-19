# Instalación de Odoo para MarJav

Inspección del 10 de noviembre de 2026. Esta intervención conserva la instalación existente, su base y sus servicios. No instala módulos de terceros ni Enterprise.

## Entorno identificado

| Componente | Valor comprobado |
|---|---|
| Equipo | LG LM-Q610.FG, servidor temporal del proyecto |
| Sistema anfitrión | Android 8.1.0, kernel Linux 3.18.79, `armv7l` de 32 bits |
| CPU disponible | 4 procesadores reportados; CPUs `4-7` en línea al inspeccionar |
| Memoria física | 3.902.428 KiB; aproximadamente 4 GB nominales |
| Memoria disponible inicial | 2.359.196 KiB |
| Almacenamiento | `/data`, 48 GB totales, 40 GB disponibles al inspeccionar |
| Odoo | Community 19.0, código oficial de `odoo/odoo` |
| Revisión registrada | `aa121b1711e26846ec914341f4a610cf30b64422` |
| Entorno de Odoo | Debian 12 `armhf` mediante PRoot, entorno existente `odoo-eval` |
| PostgreSQL | 18.6, nativo de Termux, `127.0.0.1:5432` |
| Base operativa | `odoo` |
| URL en la red local | `http://192.168.50.38:8000` |
| Procesos HTTP | `workers = 0`, modo por hilos |
| Cron de la instancia normal | `max_cron_threads = 1` |
| Límite de conexiones de Odoo | Inicial: `db_maxconn = 10`; corrección posterior: `14` |

La configuración de PostgreSQL no se modifica: `shared_buffers=64MB`, `max_connections=20`. No se utiliza Docker ni Podman.

## Rutas y arranque existentes

Los comandos de este documento se ejecutan en Termux o en una sesión SSH del celular. `$PREFIX` es `/data/data/com.termux/files/usr`.

- Configuración de Odoo dentro de Debian: `/etc/odoo/odoo.conf`.
- Código dentro de Debian: `/opt/odoo`.
- Datos de Odoo dentro de Debian: `/var/lib/odoo`.
- Raíz real de Debian: `$PREFIX/var/lib/proot-distro/containers/odoo-eval/rootfs`.
- PostgreSQL: `~/.local/share/odoo-postgresql/data`.
- Supervisor: `$PREFIX/var/service`, administrado por `runsvdir`.
- Servicios: `odoo`, `odoo-postgresql` y `sshd`.
- Autoarranque existente: `~/.termux/boot/20-odoo-services`, mediante Termux:Boot.
- Registro de arranque: `~/.local/state/odoo/boot.log`.

El servicio ejecuta:

```sh
PROOT_NO_SECCOMP=1 proot-distro login odoo-eval --user odoo -- \
    python3 /opt/odoo/odoo-bin -c /etc/odoo/odoo.conf
```

El control de parada existente envía `SIGTERM` al PID comprobado de Odoo, no solamente a PRoot. No se cambia durante esta preparación.

```sh
sv status "$PREFIX/var/service/odoo" "$PREFIX/var/service/odoo-postgresql"
sv -w 40 down "$PREFIX/var/service/odoo"
sv -w 30 up "$PREFIX/var/service/odoo"
sv -w 40 restart "$PREFIX/var/service/odoo"
```

## Inspección y respaldo previos

Se identificaron 42 módulos instalados, incluidos `contacts`, `stock`, `product`, `uom` y `mail`. La aplicación ya tenía usuarios y configuración de correo; se conservan. Los registros comerciales inspeccionados estaban vacíos. Los seis contactos existentes están vinculados a usuarios, empresa o datos técnicos.

Directorio privado de la intervención:

```text
/data/data/com.termux/files/home/.local/share/marjav-erp-setup/20261110T185602Z
```

El respaldo se guardó en su subdirectorio `backup`, con permisos privados. Contiene:

- `odoo.dump`: copia completa en formato personalizado de `pg_dump`.
- `filestore.tar.gz`: filestore de la base `odoo`.
- `config/`: configuración existente, referencia de versión, scripts de inicio y control.
- `SHA256SUMS`: hashes de los archivos respaldados.

La configuración y la base pueden contener secretos: permanecen en el celular y no se incorporan al repositorio.

| Archivo | SHA-256 |
|---|---|
| `odoo.dump` | `ec4f926aac7465792d45f4a06b390784dcb76c2dddf2d4b4e6f5f785f368eddf` |
| `filestore.tar.gz` | `dcbe38e35dd4e89e852b3c32e4d0392903068a07fd76944eb6941f04fb693efc` |

Para obtener una copia consistente se detuvo Odoo, se ejecutaron `pg_dump` y `tar`, se comprobaron los archivos y se volvió a iniciar el servicio. PostgreSQL permaneció disponible.

```sh
pg_dump -U odoo_admin -Fc -f "$run_dir/backup/odoo.dump" odoo
tar -czf "$run_dir/backup/filestore.tar.gz" \
    -C "$rootfs/var/lib/odoo" filestore/odoo
pg_restore --list "$run_dir/backup/odoo.dump"
tar -tzf "$run_dir/backup/filestore.tar.gz"
```

No se consideró suficiente listar el archivo: se restauró en `marjav_setup_stage_20261110t185602z`, con filestore separado, y se comprobó por ORM la existencia y el SHA-1 de los 11 adjuntos referenciados. Se recuperaron los 42 módulos, cero productos y seis contactos originales.

## Instalación incremental

Los nombres, dependencias, licencia e instalabilidad se verifican contra los `__manifest__.py` del código instalado. Los módulos incorporados son oficiales y LGPL-3.

| Módulo solicitado | Situación inicial | Dependencias directas del código |
|---|---|---|
| `contacts` | Instalado | `base`, `mail` |
| `stock` | Instalado | `product`, `barcodes_gs1_nomenclature`, `digest` |
| `purchase` | Ausente; instalado en esta intervención | `account` |
| `sale_management` | Ausente; instalado en esta intervención | `sale`, `digest` |
| `mrp` | Ausente; instalado en esta intervención | `product`, `stock`, `resource` |
| `product_expiry` | Ausente; instalado en esta intervención | `stock` |

Compras requiere `account`; Ventas también incorpora sus dependencias oficiales. `sale_stock` y `purchase_stock` son puentes oficiales con instalación automática al estar presentes sus aplicaciones.

La prueba aislada detectó que Odoo 19 carga obligatoriamente `generic_coa` al instalar `account`: se crean 51 cuentas, 7 diarios y 4 impuestos técnicos genéricos, sin asientos ni cuentas bancarias reales. No se elige ese plan para el negocio ni se instala la localización argentina. Se conservan los maestros obligatorios, se archivan únicamente los impuestos genéricos nuevos y se vacían sus valores por defecto para evitar su uso accidental. La configuración fiscal real continúa pendiente.

Al completar el país, se utiliza el contexto estándar `chart_template_load=True`, que evita la autoinstalación de localizaciones en `res.company.install_l10n_modules()`. No se modifica código de Odoo. Una futura instalación de módulos debe revisar nuevamente la selección automática de localizaciones: `l10n_ar` declara autoinstalación sobre `account` cuando corresponde al país.

El procedimiento reproducible está en [`install_modules.sh`](../../scripts/odoo/install_modules.sh): instala `purchase`, `sale_management`, `mrp` y `product_expiry` de a uno y comprueba las invariantes después de cada paso. Omite los ya instalados.

La copia verificada y la base operativa terminaron con los mismos 77 módulos. Además de las aplicaciones solicitadas, el grafo oficial incorporó estos 35 módulos respecto de la captura inicial; varios son puentes de instalación automática y capacidades técnicas de las aplicaciones, no integraciones configuradas:

```text
account account_add_gln account_edi_ubl_cii account_payment analytic
mrp mrp_account mrp_product_expiry onboarding payment product_expiry
purchase purchase_edi_ubl_bis3 purchase_mrp purchase_stock
sale sale_edi_ubl sale_management sale_mrp sale_pdf_quote_builder
sale_purchase sale_purchase_stock sale_sms sale_stock sale_stock_product_expiry
sales_team snailmail_account spreadsheet spreadsheet_account spreadsheet_dashboard
spreadsheet_dashboard_account spreadsheet_dashboard_sale
spreadsheet_dashboard_stock_account stock_account utm
```

`utm`/`sales_team` no implican instalar CRM o Email Marketing; los adaptadores SMS aprovechan bibliotecas que ya existían y no se configuran campañas ni envíos. Los adaptadores EDI no equivalen a configurar facturación electrónica argentina. Los módulos de identificadores no asignan códigos comerciales durante esta preparación. No se añaden procesos nativos para estas capacidades.

Primero se ejecuta en la copia restaurada, con SMTP y cron neutralizados por ORM, sin HTTP. Solo después de verificarla se utiliza en la base operativa, durante una parada controlada de Odoo.

La orquestación ejecutada en producción está conservada en [`run-production.sh`](../../scripts/odoo/run-production.sh). Verifica los archivos de respaldo y la aceptación de la copia antes de parar el servicio. Su uso concreto fue `nohup bash "$run_dir/run-production.sh" "$run_dir"`, con salida al registro privado `production-runner.log`. Son scripts de esta intervención sobre el entorno descubierto, no un instalador genérico ni un módulo de Odoo.

Comando subyacente de instalación:

```sh
PROOT_NO_SECCOMP=1 proot-distro login odoo-eval --user odoo -- \
    python3 /opt/odoo/odoo-bin -c /etc/odoo/odoo.conf \
    -d "$database" --data-dir "$data_dir" --pidfile= \
    --init="$module" --without-demo=True --stop-after-init \
    --no-http --max-cron-threads=0
```

`--without-demo=True` es booleano en Odoo 19. `--pidfile=` evita que un proceso de mantenimiento sobrescriba el PID del servicio normal. El archivo de configuración normal no se modifica para ejecutar comandos de mantenimiento.

Los ajustes se aplican con [`configure_setup.py`](../../scripts/odoo/configure_setup.py), mediante `res.config.settings` y ORM. La aceptación utiliza [`verify_setup.py`](../../scripts/odoo/verify_setup.py), que no crea operaciones comerciales y compara los IDs contra la captura previa. Los nombres de base y rutas se pasan explícitamente en variables de entorno; los scripts no contienen contraseñas.

Comprobación de aceptación sin crear registros:

```sh
run_dir=$(cat "$HOME/.local/share/marjav-erp-setup/current-run")
PROOT_NO_SECCOMP=1 proot-distro login odoo-eval --user odoo \
    --env MARJAV_BASELINE_PATH="$run_dir/baseline.json" -- \
    python3 /opt/odoo/odoo-bin shell -c /etc/odoo/odoo.conf -d odoo \
    --pidfile= --no-http --max-cron-threads=0 --shell-interface=python \
    < "$run_dir/verify_setup.py"
```

No ejecutar el antiguo `~/.local/share/odoo/check-odoo.py` sobre la base operativa: ese diagnóstico previo crea y elimina un contacto de prueba y no cumple el contrato de esta etapa. El verificador nuevo es de lectura por ORM. Al comenzar a cargar datos reales, la condición de base vacía dejará de cumplirse deliberadamente; no borrar registros para hacer pasar esa comprobación.

## Resultado de la ejecución

Instalación en producción terminada con código 0, verificación posterior terminada correctamente y repetida después de reiniciar Odoo. Los módulos preexistentes no se reinstalaron y no se actualizó la revisión de Odoo.

| Módulo | Versión instalada final |
|---|---|
| `contacts` | 19.0.1.0 |
| `stock` | 19.0.1.1 |
| `purchase` | 19.0.1.2 |
| `sale_management` | 19.0.1.0 |
| `mrp` | 19.0.2.0 |
| `product_expiry` | 19.0.1.0 |
| `account` | 19.0.1.5 |
| `purchase_stock` | 19.0.1.2 |
| `sale_stock` | 19.0.1.0 |
| `stock_account` | 19.0.1.1 |
| `mrp_account` | 19.0.1.0 |

Inventario completo de módulos instalados al finalizar:

```text
account account_add_gln account_edi_ubl_cii account_payment analytic api_doc
auth_passkey auth_passkey_portal auth_signup auth_totp auth_totp_mail auth_totp_portal
barcodes barcodes_gs1_nomenclature base base_import base_import_module base_install_request
base_setup bus contacts digest google_gmail html_editor http_routing iap iap_mail
mail mail_bot mail_plugin microsoft_outlook mrp mrp_account mrp_product_expiry onboarding
partner_autocomplete payment phone_validation portal privacy_lookup product product_expiry
purchase purchase_edi_ubl_bis3 purchase_mrp purchase_stock resource resource_mail rpc
sale sale_edi_ubl sale_management sale_mrp sale_pdf_quote_builder sale_purchase
sale_purchase_stock sale_sms sale_stock sale_stock_product_expiry sales_team sms
snailmail snailmail_account spreadsheet spreadsheet_account spreadsheet_dashboard
spreadsheet_dashboard_account spreadsheet_dashboard_sale spreadsheet_dashboard_stock_account
stock stock_account stock_sms uom utm web web_tour web_unsplash
```

La evidencia privada del directorio de intervención incluye `baseline.json`, `backup-verification.json`, `production-preflight.json`, los cuatro `production-checkpoint-*.json`, `production-final.json`, `production-after-restart.json`, `production-configuration.log` y `resources-final.json`. El archivo `production-run.exit` contiene `0`. Las copias de prueba usan el prefijo `trial-`. No se incorpora la base ni el filestore al repositorio.

## Recuperación

No se ejecuta una recuperación sobre la base operativa durante esta tarea. Si se requiere recuperar:

1. Detener Odoo y respaldar también el estado actual antes de intervenir.
2. Comprobar `SHA256SUMS` en el directorio privado de respaldo.
3. Restaurar en una base nueva, nunca encima de `odoo`:

   ```sh
   createdb -U odoo_admin -O odoo -T template0 "$recovery_db"
   pg_restore -U odoo_admin --exit-on-error \
       --dbname="$recovery_db" "$run_dir/backup/odoo.dump"
   ```

4. Extraer `filestore.tar.gz` en un directorio nuevo. Renombrar únicamente su subdirectorio extraído `filestore/odoo` a `filestore/$recovery_db`.
5. Ejecutar Odoo sin HTTP sobre esa base y ese `data_dir`, con cron y SMTP desactivados en la copia; verificar archivos y datos por ORM.
6. Solo tras revisar esa recuperación, planificar el cambio de `db_name`, `dbfilter` y `data_dir` del servicio. Conservar la base y filestore anteriores. El script de instalación contiene una protección para la base operativa original y debe revisarse antes de utilizarse con otro nombre.
7. Reiniciar Odoo y comprobar HTTP, módulos y persistencia.

No usar `pg_restore --clean`, `dropdb`, borrado de filestore o reinstalación de Odoo para recuperar esta intervención. No se actualizaron Odoo ni PostgreSQL.

## Extensión posterior: integración con datos existentes

Después de la preparación inicial, el usuario autorizó avanzar con Firebase y cargar maestros reales. Se incorporó el complemento propio `marjav_bridge` 19.0.1.0.0, LGPL-3, en `/opt/marjav-addons`; se agregó únicamente esa ruta a `addons_path`. Total actual: 78 módulos, los 77 anteriores más `marjav_bridge`.

Las dependencias directas son `contacts`, `stock`, `sale_management`, `purchase`, `mrp` y `web`, ya instaladas. No hay dependencias externas. La ejecución y los respaldos posteriores están detallados en [integration-progress.md](integration-progress.md), incluida la carga autorizada de 96 productos, 14 clientes y 15 categorías. La lista de módulos y la condición de base vacía anteriores describen el cierre de la preparación inicial.

Antes de la carga real se creó `integration/pre-master-backup/`, dentro del directorio privado de intervención, y se probó su restauración con filestore separado. Para recuperar esa etapa se necesitan el dump, filestore, configuración y el código del complemento presente en `/opt/marjav-addons` o su paquete privado. Restaurar siempre en otra base/directorio y neutralizar correo/cron antes de evaluarla; no desinstalar módulos o borrar maestros como procedimiento de recuperación.

También quedó un respaldo posterior a la carga, `integration/after-real-master-backup/`, restaurado y verificado con los 96 productos, 20 contactos y 125 maestros aplicados. Conserva configuración y paquete del complemento además de base y filestore; los respaldos previos permanecen disponibles.

## Etiquetas NIIMBOT y códigos aportados

Se incorporó `marjav_labels` 19.0.1.0.0, LGPL-3, en `/opt/marjav-addons/marjav_labels`. Total: 79 módulos; el único agregado sobre los 78 anteriores es este complemento. Depende de `marjav_bridge`, `sale_management` y `stock`, ya instalados. No se cambian Odoo, PostgreSQL, configuración de procesos, arranque ni el lector PDF.

El driver JavaScript MIT vendorizado, su revisión fijada y la operación están documentados en [labels.md](labels.md). No requiere paquetes ni servicios nuevos.

Antes de instalar se restauró y comprobó el respaldo `labels-20261110T225534Z/backup/` dentro del directorio privado de intervención, con base, filestore, configuración, hashes y 13 adjuntos verificados. El código preparado y los scripts exactos de despliegue, aplicación ORM y verificación se conservan en ese directorio privado. Después de pasar las pruebas en una copia, se detuvo el servicio, se copió únicamente el nuevo complemento y se utilizó la CLI oficial:

```sh
sv -w 40 down "$PREFIX/var/service/odoo"
PROOT_NO_SECCOMP=1 proot-distro login odoo-eval --user odoo -- \
 python3 /opt/odoo/odoo-bin -c /etc/odoo/odoo.conf -d odoo --pidfile= \
 --no-http --max-cron-threads=0 --without-demo=True \
 --init=marjav_labels --stop-after-init
```

La aplicación del Excel se realizó como Administrador mediante `marjav.barcode.import.load_rows()` y `action_apply()`, no mediante SQL. Se asignaron 28 códigos a productos existentes y se verificaron los demás campos y todos los IDs comerciales contra el respaldo. La ambigüedad de Granola se resolvió conforme a la elección explícita del usuario: registro más antiguo, ambos productos conservados. Luego se inició el mismo servicio con `sv -w 30 up "$PREFIX/var/service/odoo"`.

## Editor de etiquetas 19.0.1.1.0

El editor amplía únicamente `marjav_labels`; no instala aplicaciones ni bibliotecas nuevas. Pillow, ReportLab y DejaVu ya estaban disponibles. Se añadieron campos de diseño al trabajo, composición de logo/fecha/barras, vista previa y guardado de valores predeterminados mediante ORM. Se conserva el controlador Bluetooth y la compatibilidad con instantáneas anteriores.

Respaldo previo restaurado: `labels-20261110T225534Z/editor-20261110T232329Z/backup/`, bajo el directorio privado de intervención. Contiene dump, filestore, configuración, paquete completo de complementos y SHA-256. La restauración en `marjav_editor_backup_20261110t2323` verificó 13 adjuntos, 96 productos, 28 códigos y 79 módulos. Esa copia neutralizada se utilizó luego para pruebas y revisión visual; los archivos de respaldo permanecen intactos.

Después de las pruebas se detuvo el mismo servicio, se copiaron únicamente los archivos modificados del complemento y se ejecutó:

```sh
PROOT_NO_SECCOMP=1 proot-distro login odoo-eval --user odoo -- \
 python3 /opt/odoo/odoo-bin -c /etc/odoo/odoo.conf -d odoo --pidfile= \
 --no-http --max-cron-threads=0 --without-demo=True \
 --update=marjav_labels --stop-after-init
```

El ajuste final al guardado del formato modifica solamente Python y requirió reiniciar el servicio, sin otra migración. No se cambiaron Odoo, PostgreSQL, sus parámetros ni el mecanismo de inicio. Los scripts exactos, registros, respaldo y fuente ensayada están dentro del directorio privado del editor. Para recuperar esta etapa, utilizar juntos el dump, filestore, configuración y paquete de complementos del mismo punto; restaurar primero en otra base y directorio, como se detalla anteriormente.

## Formato de referencia y conector Linux 19.0.1.2.0

La nueva solicitud reemplaza la fecha de impresión por un vencimiento ingresado manualmente y agrega el nombre junto al logo. Se incorporan campos únicamente a los trabajos de etiquetas y sus líneas. Las instantáneas anteriores conservan su imagen; no se migran fechas de impresión a vencimientos. El EAN se presenta con dígito inicial separado, dos grupos de seis y guardas extendidas.

Se ensayó el cambio en `marjav_standard_20261111001634`, restaurada desde `labels-20261110T225534Z/standard-20261111T001623Z/backup/`. Antes del despliegue, tras la pausa, se tomó y restauró otro respaldo en el subdirectorio indicado por `current-predeploy` de ese mismo directorio: 102 productos, 28 códigos y 14 adjuntos verificados. Los productos adicionales del usuario quedan incluidos. La copia más reciente es `marjav_prestandard_20261111022853`; ambos respaldos incluyen base, filestore, configuración, complementos y hashes.

Se copiaron ocho archivos del complemento, cotejados con la fuente ensayada, y se utilizó la misma CLI oficial con `--update=marjav_labels --without-demo=True --stop-after-init --no-http --max-cron-threads=0 --pidfile=` sobre `odoo`. El único módulo actualizado es el propio complemento; no se amplían las dependencias ni se cambia PostgreSQL o el arranque del LG.

En la PC Linux se añadió el servicio de usuario `marjav-niimbot-local.service`, que ejecuta `tools/niimbot_local/bridge.py` y escucha solamente en `127.0.0.1:8765`. Se habilitó con `systemctl --user enable --now marjav-niimbot-local.service`. Existe también el acceso de aplicaciones **MarJav Odoo + NIIMBOT**. Utiliza Python 3.14, Pillow y pyserial ya instalados, con fuente MIT revisada de `niimprint`; no se instaló ese paquete con dependencias incompatibles ni se añadió software al teléfono. El estado privado del conector queda fuera del repositorio.

Los detalles de conexión, procedencia y recuperación están en [labels.md](labels.md). La prueba física de impresión queda a cargo del usuario; la conexión real solo consultó el modelo de la B1.

## Control directo desde el servicio del celular — 19.0.1.3.0

El usuario confirmó que desea usar Odoo del celular con Bluetooth de la PC. Se añadieron rutas autenticadas de enlace en el mismo complemento, sin cambiar el despliegue de Odoo. El acceso operativo vuelve a ser `http://192.168.50.38:8000/odoo`; ya no requiere entrar por el proxy de localhost.

En la PC se habilitó `marjav-niimbot-tunnel.service`, que reutiliza SSH con la clave ya autorizada y publica `127.0.0.1:8767` exclusivamente en el celular, hacia `127.0.0.1:8765` de la PC. Arranca con la sesión del usuario y reconecta si se pierde el enlace. La impresora permanece conectada al Bluetooth de esa PC. No se abre un puerto de impresión a la LAN, no se instala un controlador Bluetooth en Android y no se cambian PostgreSQL, workers ni cron.

Antes de actualizar se restauró el respaldo renovado `predeploy-20261111T025956Z/backup/`, bajo el directorio privado de etiquetas estándar: 102 productos, 28 códigos y 14 adjuntos. La copia `marjav_prestandard_20261111030008` se neutralizó y utilizó para ensayos; sus puertos de prueba se configuraron solo en esa copia.

Se desplegaron únicamente `__manifest__.py`, `relay.py`, `controllers/print_labels.py`, `views/print.xml` y `static/print.js`. Se usó la CLI oficial con `--update=marjav_labels --without-demo=True --stop-after-init --no-http --max-cron-threads=0 --pidfile=` y se reinició el mismo servicio runit. La fuente ensayada, scripts y auditoría están en el subdirectorio apuntado por `current-relay-run`, dentro del directorio privado estándar. La recuperación utiliza el dump, filestore y código del mismo respaldo, primero en otra base; no requiere eliminar productos ni desinstalar el complemento.
