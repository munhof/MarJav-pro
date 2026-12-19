# Verificación de la preparación de MarJav

Registro de la preparación inicial, 10 de noviembre de 2026. La carga real posterior, autorizada por el usuario, se documenta en [integration-progress.md](integration-progress.md); la condición de base comercial vacía de esta matriz corresponde exclusivamente a la fase inicial.

Estado final de esa fase: preparación completada en la base operativa `odoo`, con respaldo restaurado y aceptación repetida después de reiniciar Odoo.

## Evidencia previa

La base operativa es `odoo`. Se comprobó Odoo Community 19.0, PostgreSQL 18.6 y servicios `odoo`, `odoo-postgresql` y `sshd` supervisados por Termux. Se identificaron 42 módulos instalados sin demo.

| Entidad | Antes de intervenir |
|---|---:|
| Productos / variantes | 0 / 0 |
| Tarifas de proveedor | 0 |
| Pedidos de venta y compra | 0 / 0 |
| Facturas y asientos | 0 |
| Transferencias / movimientos / líneas | 0 / 0 / 0 |
| Existencias / lotes | 0 / 0 |
| Órdenes de fabricación / listas de materiales | 0 / 0 |
| Centros de trabajo | 0 |
| Reglas de reabastecimiento de productos | 0 |
| Listas de precios / reglas de precios | 0 / 0 |
| Contactos | 6, todos técnicos o vinculados con empresa/usuarios |
| Usuarios | 5 registros, incluidos los técnicos |
| Almacenes / ubicaciones | 1 / 12 |

No se borran registros existentes. La comparación utiliza IDs previos y posteriores, no solo conteos: un conteo igual no sería suficiente para demostrar conservación.

## Respaldo recuperable

El respaldo de las 18:56:02 UTC está en el directorio privado documentado en [installation.md](installation.md). Se verificaron SHA-256, estructura de archivos y restauración completa en `marjav_setup_stage_20261110t185602z`, con filestore separado. Los 11 adjuntos referenciados coincidieron con sus checksums SHA-1 al leerlos por ORM.

La copia temporal tiene correo saliente y cron desactivados y no se publica por HTTP. La neutralización de cron se repitió después de instalar los módulos, porque las aplicaciones agregan tareas nuevas; se conserva una base temporal dormida, sin servidor ni ejecución de cron. No se cargan operaciones comerciales para verificar menús o campos. El respaldo original se conserva inalterado.

## Prueba previa a la configuración

`scripts/odoo/verify_setup.py` se ejecutó antes de modificar módulos/configuración. Terminó con código 1 por los motivos esperados: faltaban Compras, Ventas, Fabricación, Vencimientos y opciones de configuración. TEST-008 pasó: no había datos comerciales añadidos ni registros anteriores eliminados. TEST-007 pasó: los campos de SKU y código de barras ya existían sin aplicación de escaneo.

## Matriz de aceptación

La copia temporal completó 77 módulos y pasó todas las comprobaciones estrictas del verificador después de configurar la empresa y las opciones. Se comprobaron acciones accesibles por el administrador, conversión kg/g, ubicación de los tres sectores, fabricación de un paso y campos de códigos. No hubo IDs comerciales nuevos ni eliminación de IDs previos.

Su resultado mostró 6 contactos conservados, 5 usuarios conservados, 1 almacén reutilizado, 17 ubicaciones totales, 1 lista técnica vacía en ARS y cero reglas de precios. El plan técnico quedó como `generic_coa`, con los 4 impuestos nuevos archivados y sin impuesto predeterminado de compra o venta. Ninguna localización fiscal se instaló. El mismo resultado se verificó en producción y después de reiniciar Odoo; las opciones, IDs registrados y empresa coinciden antes y después del reinicio.

| Prueba | Evidencia requerida | Estado final |
|---|---|---|
| TEST-001 — Servicio | HTTP 200 y supervisor activo después de la configuración | Aprobada |
| TEST-002 — Aplicaciones | Módulos oficiales instalados y acciones accesibles | Aprobada |
| TEST-003 — Inventario | Ubicaciones, lotes, vencimientos y conversión kg/g | Aprobada |
| TEST-004 — Fabricación | Acciones de listas de materiales y órdenes accesibles | Aprobada |
| TEST-005 — Compras | Proveedores, productos y órdenes disponibles | Aprobada |
| TEST-006 — Ventas | Pedidos y listas de precios accesibles | Aprobada |
| TEST-007 — Códigos | Campos `default_code`/`barcode`, sin escaneo ni códigos asignados | Aprobada |
| TEST-008 — Base vacía | Sin IDs comerciales nuevos y sin eliminar registros previos | Aprobada |
| TEST-009 — Persistencia | Repetición de aceptación tras reiniciar Odoo | Aprobada |
| TEST-010 — Rendimiento | RAM, procesos y PostgreSQL registrados al finalizar | Aprobada |

## Resultado operativo y persistencia

`production-run.exit` y `production-install.exit` contienen `0`. El archivo privado `acceptance-summary.json` reúne las diez pruebas, `browser-result.json` registra la comprobación de Chromium y `service-log-summary.json` resume el registro del último arranque sin exponer su contenido. Todos los controles estrictos de `production-final.json` y `production-after-restart.json` son verdaderos. La comprobación posterior preservó exactamente las opciones, los IDs registrados y la empresa. El supervisor de Odoo cambió de PID 10428 a 10511; el proceso Python final es 10518. PostgreSQL conservó su PID 5645 durante el reinicio de Odoo.

Desde la PC, después del reinicio, `GET /web/login` devolvió HTTP 200 en 0,265 segundos. Esta es una observación de disponibilidad, no una prueba de carga. Chromium también comprobó HTTP 200, formulario de acceso visible, cero errores JavaScript y cero respuestas HTTP fallidas de recursos locales. No se inició sesión desde el navegador ni se enviaron formularios. Los menús de aplicaciones y acciones se verificaron con los permisos del administrador mediante ORM. El registro del servicio desde su último arranque contiene cero entradas ERROR, CRITICAL o Traceback.

| Entidad | Resultado final |
|---|---:|
| Productos / variantes / tarifas de proveedor | 0 / 0 / 0 |
| Pedidos de venta / compra y sus líneas | 0 / 0 / 0 / 0 |
| Facturas y asientos / líneas contables | 0 / 0 |
| Transferencias / movimientos / líneas de movimiento | 0 / 0 / 0 |
| Existencias / lotes / reglas de reabastecimiento | 0 / 0 / 0 |
| Órdenes de fabricación / listas de materiales / componentes | 0 / 0 / 0 |
| Centros de trabajo / cuentas bancarias reales | 0 / 0 |
| Reglas de listas de precios | 0 |
| Contactos / usuarios | 6 / 5, todos los IDs iniciales conservados |
| Almacenes | 1, reutilizado |
| Ubicaciones | 17: 12 existentes, 2 técnicas MRP inactivas, 3 sectores solicitados |
| Listas de precios | 1 maestro técnico vacío en ARS |
| Cuentas / diarios técnicos | 51 / 7, sin asientos ni saldos operativos |
| Impuestos técnicos | 4 archivados; sin impuestos predeterminados de compra o venta |

No se incorporaron contactos comerciales, clientes, proveedores ni operaciones. La comparación de IDs de todos los modelos comerciales no detectó altas ni bajas. No se eliminó ningún registro inicial. Ningún módulo instalado tiene demo habilitada. No se instalaron componentes Enterprise, módulos externos ni localizaciones fiscales.

## Recursos y PostgreSQL

Medición posterior al reinicio, 19:46:40 UTC, sin proceso de instalación activo:

| Indicador | Resultado |
|---|---:|
| Memoria física | 3.902.428 KiB |
| Memoria disponible inicial / final | 2.359.196 / 2.475.424 KiB |
| Python de Odoo, RSS / pico RSS | 98.396 / 98.400 KiB |
| Python de Odoo, hilos | 5 |
| Proceso principal PostgreSQL, RSS | 15.576 KiB |
| Espacio libre final | 43.303.899.136 bytes, aproximadamente 40,3 GiB |
| PostgreSQL | 18.6; `pg_isready` correcto |
| PostgreSQL, `shared_buffers` / `max_connections` | 64 MB / 20, conservados |
| Odoo, workers / hilos cron / conexiones máximas | 0 / 1 / 10, conservados |

Android reportó cuatro CPU disponibles (`4-7`) durante la inspección y dos (`4-5`) durante la medición final: el conjunto en línea varía. No se interpreta como un cambio de hardware. RSS corresponde a cada proceso indicado; no es la memoria total de Android, del árbol PRoot o de todos los procesos PostgreSQL. La memoria disponible varía con las aplicaciones y cachés del teléfono. No se justifica aumentar workers ni ajustar PostgreSQL con estas observaciones.

La prueba reinició Odoo, no Android. Se conservó el mecanismo existente de Termux:Boot; esta intervención no certifica un arranque del teléfono sin desbloqueo.

## Alcance de las verificaciones

El verificador usa lectura por ORM, visibilidad de menús/acciones del administrador y campos del catálogo. No crea productos, contactos ficticios, pedidos, movimientos, lotes, listas de materiales ni transacciones de prueba. Tampoco envía invitaciones o correos.

La instalación se realizó de forma incremental. Después de cada módulo se comparan las invariantes de datos, ausencia de demo, licencias y ausencia de localizaciones fiscales nuevas. La comprobación estricta final exige todas las pruebas funcionales del script, además de HTTP, reinicio y medición externa de recursos.

Los maestros técnicos obligatorios quedaron registrados por separado de las operaciones comerciales, incluida la lista de precios vacía. Tener el modelo de facturación instalado como dependencia no significa haber configurado un sistema fiscal.

## Problemas y pendientes

- `account` es una dependencia oficial de Compras/Ventas. La copia demostró la carga automática de `generic_coa` (51 cuentas, 7 diarios y 4 impuestos técnicos), sin operaciones. Se preservan esos maestros, se archivan los impuestos nuevos y se vacían las tasas predeterminadas; no se configura un plan fiscal del negocio ni `l10n_ar`.
- La comprobación adicional de Chromium requirió ejecutarse fuera del sandbox local por una restricción del navegador; pasó sin cambiar la configuración de Odoo.
- El servidor tiene ARM de 32 bits y usa PRoot con `PROOT_NO_SECCOMP=1`; las instalaciones y traducciones son más lentas que en un servidor Linux nativo.
- No se cambia la cantidad de workers, la configuración de PostgreSQL ni el mecanismo de despliegue.
- La consignación saliente requiere completar el diseño de liquidaciones; no se implementa el módulo propuesto.
- No se instala OCR, aplicación de escaneo, punto de venta, tienda web, CRM, RR. HH., marketing, mantenimiento ni NIIMBOT.
- La facturación electrónica y el generador PDF/etiquetas quedan fuera de esta etapa.

## Incidente posterior: HTTP 500 del manifiesto

Después de la aceptación inicial, una sesión del usuario encontró un fallo intermitente al abrir el dashboard. A las 19:52:05 UTC el registro mostró `psycopg2.pool.PoolError: The Connection Pool Is Full` al solicitar `/web/manifest.webmanifest`. Esto evidencia un límite de concurrencia que las pruebas iniciales de menús por ORM y acceso público individual no detectaron.

Se agregó primero [`verify_manifest.py`](../../scripts/odoo/verify_manifest.py): una ráfaga limitada de 12 consultas GET de solo lectura. Antes de cambiar configuración falló, con estados `[200, 200, 200, 200, 500, 500, 500, 200, 200, 200, 200, 200]`; los tres fallos quedaron confirmados como agotamiento del pool en el servidor. Después de cambiar únicamente `db_maxconn=10` a `14` y reiniciar Odoo, la misma prueba pasó con **12 respuestas HTTP 200 de 12**.

```sh
python scripts/odoo/verify_manifest.py http://192.168.50.38:8000
```

Durante el reinicio, la primera señal cerró HTTP y todas las conexiones SQL, pero Python no terminó dentro de los 40 segundos del supervisor. Se verificaron PID y argumentos exactos del proceso 10518 y el registro de cierre de su pool (`used=0/count=0`); se envió una segunda señal SIGTERM, admitida por el manejador estándar de Odoo para completar la salida. El supervisor volvió a iniciar Odoo (PID supervisor 11180, Python 11188); PostgreSQL siguió con PID 5645. No se modificó el mecanismo de servicios. Este comportamiento de cierre queda documentado; no se certifica que toda parada futura termine dentro de 40 segundos.

La corrección no cambia datos comerciales, módulos, PostgreSQL, workers, cron ni código de Odoo. El límite ordinario de PostgreSQL es 17 conexiones (20 totales menos 3 reservadas); el pool de 14 deja margen de 3. No se prueba una carga superior ni se garantiza capacidad ilimitada.

El directorio privado `manifest-fix-20261110T195457Z` contiene la configuración anterior y los resultados de esta corrección. Para revertir únicamente el ajuste, establecer `db_maxconn=10` en la configuración existente y reiniciar Odoo; esto recuperaría también el límite que causó el fallo. No sobrescribir la configuración con el respaldo completo si hubo cambios posteriores.

La verificación ORM repetida tras la corrección terminó con código 0: aplicaciones, opciones, empresa, ausencia de demo y ausencia de localización fiscal siguen correctas. Todos los incrementos de IDs comerciales y contactos están vacíos y no se perdió ningún registro previo. Chromium volvió a comprobar el formulario de acceso con HTTP 200, cero errores JavaScript y cero recursos locales fallidos.

Medición posterior a la corrección, 19:58:27 UTC: Odoo Python RSS 133.312 KiB, memoria disponible del teléfono 2.485.252 KiB, PostgreSQL disponible y 13 conexiones cliente observadas incluida la consulta de diagnóstico. Desde el nuevo arranque no hubo ERROR, CRITICAL, Traceback ni agotamientos del pool. Evidencia privada: `resources-after.json`, `manifest-after.json` y `verification.json` dentro del directorio de la corrección. Estas cifras son una instantánea tras la prueba, no un máximo de consumo garantizado.

## Carga real posterior autorizada

El usuario autorizó cargar los maestros ensayados: 96 productos, 14 clientes y 15 categorías. La condición inicial de ausencia de maestros queda sustituida para esta etapa; no se alteran las evidencias de la preparación inicial para aparentar una base vacía.

La nueva verificación exige exactamente los IDs esperados de los maestros, conserva todos los IDs previos y mantiene cero órdenes, facturas/asientos, movimientos, existencias, lotes y fabricación introducidos. Se comprobaron unidades, costos, categorías y datos de contacto contra el origen, sin modificar configuración fiscal ni reglas de precios. El respaldo previo a los maestros se restauró y validó con 13 adjuntos.

Evidencia y límites actuales: [integration-progress.md](integration-progress.md). El verificador histórico `verify_setup.py` contra la captura inicial ya no es una prueba de salud cotidiana después de cargar datos reales.

## Etiquetas: verificación posterior

`marjav_labels` 19.0.1.0.0 está instalado; total 79 módulos. El respaldo previo de base y filestore se restauró en `marjav_labels_backup_20261110t2300`, verificando los 13 adjuntos, 96 productos y cero códigos anteriores. Los archivos están bajo `labels-20261110T225534Z/backup/`, dentro del directorio privado de intervención.

| Comprobación | Resultado |
|---|---|
| Analizador local de Excel/EAN y migración anterior | 10 pruebas correctas |
| ORM/HTTP del complemento en copia separada | 8 pruebas, cero fallos/errores |
| Docenas en pedidos | Regresión confirmó 2 frente a 24 antes del cambio; 24 después de convertir a unidad de inventario |
| Peso o cantidad fraccionaria | Cantidad de etiquetas manual, sin redondeo automático |
| Cantidad impar | Última celda vacía; PNG 384 × 160 |
| HTTP | Página, JSON e imagen autenticados; POST sin CSRF rechazado; ciclo iniciar/resultado desconocido correcto |
| Navegador con impresora simulada | Envío de todas las filas, cancelación, desconexión y trabajo ya enviado; sin errores JavaScript |
| Códigos del archivo | 28 aplicados; unicidad y checksum; importación idempotente |
| Duplicidad de Granola | Código al registro más antiguo por elección explícita; ambos conservados |
| Conservación | Mismos 96 productos; campos anteriores conservados salvo los 28 códigos; IDs comerciales y usuarios sin cambios |
| Transacciones y fixtures en producción | Cero pedidos, movimientos y fabricación; cero trabajos de impresión de prueba |
| Persistencia | Comprobación ORM desde nueva conexión tras reinicio, código 0 |
| Servicios | Mismo runit; Odoo y PostgreSQL activos; PostgreSQL acepta conexiones |
| Dashboard | Doce GET simultáneos al manifiesto desde la PC, todos HTTP 200 |
| Acceso sin sesión a impresión | HTTP 303 hacia autenticación |

Medición 23:18:47 UTC: Python Odoo PID 18048, RSS 96.292 KiB; memoria disponible del teléfono 2.456.812 KiB; cuatro CPU visibles; 39,84 GiB disponibles. Es una instantánea posterior al arranque, no una medida de máximo bajo carga. No se cambiaron workers, PostgreSQL ni parámetros de rendimiento.

No se conectó la impresora real. Alineación, espacio central, calidad y lectura del EAN-13 compacto quedan para el ensayo manual; 22 mm está por debajo del ancho mínimo GS1. [Guía de uso y conexión](labels.md).

## Editor de logo, fecha y barras

Versión 19.0.1.1.0 de `marjav_labels`, con los mismos 79 módulos. Se conservan el código de Odoo, PostgreSQL, el controlador NIIMBOT y el lector PDF.

- Regresión previa en Odoo: el nuevo caso falló por no existir `label_date`; el analizador de diseño local falló inicialmente por ausencia de `design.py`.
- Catorce pruebas locales correctas, incluidas composición vertical, cambio de fecha sin alterar las barras, celda impar vacía, logo inválido y límites de tamaño.
- Doce casos ORM finales correctos. Cubren vista previa sin preparar ni asignar códigos, diseño y fecha congelados al reimprimir, límites de altura, fecha nueva al reutilizar predeterminados y conservación del formato ancho. El caso de formato ancho falló antes del ajuste y pasó al guardar también columnas y separación central.
- Caso HTTP correcto con página, JSON, PNG, CSRF y ciclo de envío; no se operó la impresora.
- Chromium comprobó el formulario real en una copia neutralizada, a 1440 px y a 390 px: imagen visible, cambio de vista previa al editar el alto del logo, sin errores JavaScript. El servidor y túnel temporales se detuvieron después.
- Los seis archivos desplegados coinciden byte a byte con la fuente ensayada. El manifiesto respondió HTTP 200 después del reinicio; PostgreSQL continuó aceptando conexiones.

El respaldo previo `editor-20261110T232329Z/backup/`, dentro del directorio privado de etiquetas, se restauró con 13 adjuntos verificados, 96 productos y 28 códigos. Incluye también el código de complementos para recuperar una combinación compatible de fuente y base.

Durante la intervención hubo altas desde Administrador, UID 2: un borrador de etiquetas y posteriormente un usuario con su contacto. La primera comparación estricta detectó estas diferencias. Se comprobaron sus fechas, autoría y ausencia de bajas; se conservaron y no se eliminaron registros para igualar artificialmente el respaldo. Los fixtures del editor se crearon exclusivamente en la copia. La auditoría final distingue estas altas de los cambios del complemento y contrasta todos los valores de productos con el respaldo.

Medición posterior al último reinicio, 23:50:40 UTC: Python Odoo PID 19770, RSS 108.156 KiB y memoria disponible 2.523.140 KiB. En ese momento el nuevo proceso no registraba ERROR, CRITICAL, Traceback ni agotamiento del pool. Es una instantánea, no un máximo garantizado.

Evidencia privada en el directorio del editor: `backup/verification.json`, `editor-before.log`, `editor-tests.log`, `wide-defaults-before.log`, `editor-final-tests.log`, `browser-verified`, `data-deltas.json`, `production-verification.json`, `final-audit.log` y `resources-after.json`. La impresión física sigue pendiente del usuario.

## Referencia con vencimiento y Python local — 19.0.1.2.0

El usuario confirmó copiar toda la referencia, incluido vencimiento, y señaló que el fallo ocurría en los ajustes Bluetooth de Linux. Se comprobó BlueZ activo, adaptador sin bloqueo y la B1 registrada con perfil serie RFCOMM. El modo anterior era Web Bluetooth/BLE; no utilizaba Python.

Resultados de esta ampliación:

- 23 pruebas locales correctas: EAN con primer dígito separado y grupos de seis, guardas extendidas, nombre/vencimiento, imágenes, recepción parcial de paquetes, rechazo de otro modelo, ausencia de impresión sin ACK, registros persistentes sin reenvío, validación de Host/Origin y preservación de la dirección canónica de Odoo.
- 15 casos ORM correctos en la copia `marjav_standard_20261111001634`. Incluyen vencimiento obligatorio al preparar, sustitución por línea, congelación al reimprimir y ausencia de una fecha predeterminada al guardar el diseño.
- Chromium comprobó el formulario real a 1440 y 390 px por el proxy Python: vencimiento inicialmente vacío, vista previa reactiva al completarlo y cero errores JavaScript. La pantalla mostró los controles Python y verificó CSRF y el ciclo iniciar/resultado desconocido solo en la copia. Otro chequeo confirmó que el PNG autenticado terminó de cargar con 384 × 160 puntos.
- Tres escenarios simulados del modo Python correctos: conectar sin iniciar trabajo, envío confirmado de todas las filas y desconexión sin reenvío. Los cuatro escenarios de la alternativa BLE también continuaron correctos. Ninguno imprimió físicamente.
- La conexión real por RFCOMM respondió modelo **4096**. La misma apertura/consulta/cierre funcionó a través de la API del servicio local instalado. No se enviaron comandos de impresión.
- Se midió una carga inicial de traducciones de unos 93 segundos en el teléfono. Una regresión reprodujo el límite insuficiente de 90; el proxy ahora espera hasta 180 segundos. No se modificaron parámetros de Odoo o PostgreSQL.

Los errores de ausencia del campo `expiry_date`, el formato anterior de dígitos y la falta de controles Python se reprodujeron antes de las correcciones. El respaldo original del ensayo verificó 96 productos y 28 códigos. Después de la pausa, el respaldo renovado se restauró en `marjav_prestandard_20261111022853`: **102 productos, 28 códigos y 14 adjuntos verificados**, con filestore y código separados. Los productos nuevos del usuario quedaron incluidos.

La auditoría posterior al reinicio de producción terminó con código 0: versión 19.0.1.2.0, los mismos **88 módulos** de ese respaldo reciente, 102 productos y 28 códigos. Los módulos adicionales respecto a la etapa anterior ya estaban instalados antes de esta actualización. Todos los valores de producto y los IDs anteriores se conservaron, junto con las instantáneas preparadas; no se crearon fixtures en producción ni se inventaron vencimientos. Los ocho archivos desplegados coinciden con la fuente ensayada.

Odoo y PostgreSQL siguen activos bajo el mismo supervisor. Inicio de sesión y manifiesto responden HTTP 200 desde `localhost:8765`. El conector de usuario está activo y habilitado al iniciar sesión, escuchando únicamente en `127.0.0.1:8765`; se cerraron el servidor, proxy y túnel temporales. Instantánea 02:38:48 UTC: Python Odoo PID 27356, RSS 99.316 KiB y memoria disponible del teléfono 2.453.624 KiB. No es una medición de máximo bajo carga.

Evidencia privada bajo `labels-20261110T225534Z/standard-20261111T001623Z/`: `tests.log`, `expiry-before.log`, `browser-verified`, `production-verification.json`, `resources-after.json`, `production-upgrade.log` y el respaldo apuntado por `current-predeploy`. La lectura y alineación del código impreso siguen pendientes de la prueba manual del usuario.

## Control directo desde Odoo del celular — 19.0.1.3.0

Se reprodujo la ausencia del enlace servidor-PC con pruebas que fallaron al no existir el cliente de enlace ni el envío asíncrono. Después pasaron **28 pruebas locales** y las **15 pruebas ORM** en la copia restaurada. Se cubren ocultación del token de la PC, envío de la cookie solo para imprimir, comandos permitidos, aceptación sin esperar a toda la impresión, progreso, envío idempotente y resultado desconocido sin reintentos.

La prueba completa del navegador entró directamente al servidor Odoo de ensayo, sin proxy web, con Web Bluetooth deshabilitado y una estación simulada aislada. Comprobó que todas las acciones se enviaron al origen de Odoo, que conectar dejó el trabajo listo sin imprimir y que el envío confirmó dos filas y terminó en `sent`. También rechazó POST sin CSRF, redirigió al anónimo a autenticación y devolvió 403 al usuario portal. No hubo errores JavaScript ni impresión física. Los usuarios y trabajos de prueba se crearon solo en esa copia.

El enlace privado real respondió desde el celular con HTTP 200, perfil RFCOMM y una B1 registrada. La auditoría posterior al despliegue terminó con código 0: versión 19.0.1.3.0, 88 módulos, 102 productos y 28 códigos. Se conservaron todos los valores de producto, IDs anteriores e instantáneas preparadas. No hay fixtures introducidos en producción ni vencimientos inventados; la configuración de puertos de ensayo no se aplicó a producción y el token de la PC no se expone al navegador.

El respaldo previo se restauró y verificó con 14 adjuntos, base, filestore y código. Evidencia en el subdirectorio privado indicado por `current-relay-run`: `tests.log`, `browser-verified`, `production-verification.json`, `production-upgrade.log` y `production.exit`. El conector y túnel permanentes usan los servicios de usuario de la PC; servidor, estación simulada y túneles temporales se detuvieron. La comprobación de lectura y alineación de una etiqueta real sigue siendo manual.

## Paquete de réplica local — 11/11/2026

Se agregaron el índice `README.md`, `replication.md`, las dos plantillas de servicios
Linux bajo `deploy/systemd/`, dependencias Python fijadas y exclusiones de estado
privado en `.gitignore`. No se modificaron servicios desplegados ni datos comerciales.
Las plantillas se renderizaron en un directorio temporal y pasaron
`systemd-analyze --user verify` (salida 0). Se comprobaron los enlaces del índice
 y pasaron los 28 tests locales existentes. El entorno emite una advertencia por
una variable inválida preexistente en `firefox.conf`, ajena a las plantillas.

No se ensayó una instalación de Android desde fábrica ni una impresión física.
La guía explicita estos límites y los requisitos de configuración manual.
No se realizó commit ni push; los archivos nuevos deben incorporarse a Git antes
de publicar. Las credenciales y los respaldos permanecen fuera de la entrega.
