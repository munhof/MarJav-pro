# Integración MarJav: ejecución incremental

Fecha: 10/11/2026. La instrucción vigente conserva el lector actual de PDFs con texto, incluidas sus heurísticas y revisión. No se agrega OCR de imágenes. La prueba física de la B1 será manual por el usuario. La ampliación de etiquetas descrita al final utiliza el rollo confirmado de 50 × 20 mm con dos celdas de 22 × 20 mm.

## Respaldo e inventario de Firebase

Se leyó el documento `marjavpro/principal` mediante REST, sin abrir la app ni ejecutar `normalizarDB()`. El respaldo tipado conserva también metadatos de origen y fecha de actualización. Se guardó con permisos privados en la PC, fuera del repositorio:

```text
~/.local/share/marjav-migration/20261110T203555Z/
```

Contiene `firestore-principal.typed.json`, `SHA256SUMS`, `review/review-bundle.json` y `review/summary.json`. Los archivos de revisión contienen datos comerciales privados; no publicarlos ni adjuntarlos a Git. Es un respaldo del documento global identificado, no una exportación exhaustiva de todos los servicios Firebase ni de las cachés de los navegadores de la familia.

| Dominio | Registros |
|---|---:|
| Productos | 96 |
| Familias | 15 |
| Clientes | 14 |
| Listas | 4 |
| Precios manuales | 59 |
| Presentaciones manuales | 36 |
| Ventas | 89 |
| Historial de consignación | 115 |
| Gastos | 42 |
| Comercios con estructura de stock consignado | 14 |
| Conteos pendientes | 1 |

Cinco productos se cuentan por unidad y tres tienen `costoReal` separado de `costo`; no se asume que ambos importes representen costo de inventario. No se detectaron referencias a productos/clientes inexistentes en la estructura actual de stock consignado. Las 36 presentaciones manuales y las excepciones de precios se conservan como origen y requieren mapeo antes de generar productos terminados o reglas de precios.

La lectura del documento funcionó sin autenticación. Esto confirma lectura pública de esa ruta en el momento de inspección; no demuestra permiso de escritura pública. La consulta administrativa de reglas devolvió HTTP 403 con la sesión local disponible; no se pudo inspeccionar su definición. No se cambiaron reglas porque la interfaz vigente todavía depende del acceso actual. La autenticación, reglas activas y cachés de cada equipo deben resolverse antes del corte operativo.

El analizador privado es [`migration.py`](../../scripts/odoo/migration.py). No llama a Firebase ni a Odoo: decodifica tipos admitidos, rechaza coerciones desconocidas, verifica IDs duplicados y prepara propuestas pendientes. No transforma historial en transacciones.

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -p 'test_migration.py'
python scripts/odoo/migration.py /ruta/privada/firestore-principal.typed.json \
    --output /ruta/privada/nueva-revision
```

## Complemento de revisión

[`marjav_bridge`](../../odoo_addons/marjav_bridge/__manifest__.py) es un complemento propio LGPL-3 para Odoo 19 Community, sin bibliotecas externas. Agrega:

- Lotes de revisión con respaldo de origen inmutable y correspondencias estables por empresa/ID legado.
- Propuestas de categorías, productos, contactos y listas; cargar el respaldo no aplica ninguno.
- Confirmación explícita de unidad/costo por producto. Aplicar maestros aprobados es una operación distinta de preparar la revisión.
- Importación de maestros exclusivamente mediante ORM, sin saldos, ventas, facturas, movimientos, cantidades iniciales ni fabricación.
- Bloqueo de importación de listas hasta mapear presentaciones/precios. Ninguna heurística de precio decide escrituras automáticamente.
- Protección contra doble aplicación y bloqueo ORM por lote para serializar confirmaciones. Los identificadores externos de maestros usan el espacio `marjav_legacy`, separado del módulo instalado, para que no queden asociados a su desinstalación.
- ACL de administradores, reglas de empresa y API autenticada de catálogo paginado, sin costos ni caché HTTP.

La API `GET /marjav/api/catalog?offset=0` devuelve hasta 100 variantes accesibles con nombre, SKU, código de barras, unidad e ID de plantilla. Requiere sesión Odoo y grupo de administradores durante esta etapa. No admite CORS público ni incorpora claves al navegador. Es el primer contrato de lectura; aún no sustituye la persistencia completa de la aplicación heredada.

Para cargar un archivo de revisión privado se usa Odoo shell con el complemento instalado, sin HTTP ni cron y con `--pidfile=`. La llamada es:

```python
bundle = json.loads(Path(private_path).read_text())
batch = env['marjav.migration.batch'].load_bundle(bundle)
env.cr.commit()
```

No ejecutar `action_apply()` de manera automática sobre la base operativa. Revisar las propuestas antes de aprobarlas. Los maestros aplicados no se sobrescriben al cargar otro respaldo: una correspondencia existente exige tratar la actualización explícitamente.

## Respaldo de Odoo

Se renovó el respaldo antes de cambios en producción: base en formato personalizado, filestore y configuración vigente. Ubicación privada en el celular:

```text
~/.local/share/marjav-erp-setup/20261110T185602Z/integration/backup/
```

Se detuvo Odoo durante la copia y se volvió a iniciar. La restauración en `marjav_migration_review_20261110t2050`, con filestore separado, verificó 13 adjuntos por SHA-1 y conservó 77 módulos, cero productos y seis contactos. La copia se neutralizó por ORM: SMTP y cron desactivados, sin publicación HTTP normal. Los archivos incluyen hashes SHA-256 y `verification.json`.

## Verificación y alcance pendiente

Los tests locales del analizador se escribieron antes de implementarlo y fallaron por ausencia del módulo; después pasaron los cinco casos. La comprobación previa en la copia de Odoo también falló al no existir el modelo de revisión. Las pruebas del complemento se ejecutan exclusivamente en la copia, incluyendo productos/contactos ficticios solo dentro de transacciones de test revertidas.

La aplicación existente conserva su lectura PDF, su guardado Firebase y la operación de la familia durante esta etapa. La conexión completa de sus pantallas, aprobación de tarifas, productos terminados, fraccionamiento y consignaciones exige el mapeo posterior; no se declara una sincronización operativa terminada por tener un endpoint de lectura.

Para el corte definitivo aún se requiere reconciliar cachés, revisar correspondencias, resolver autenticación/origen HTTPS, impedir escrituras del dominio migrado desde clientes viejos y verificar saldos/historial sin duplicaciones. En esta primera etapa todavía no se añadían controladores de impresión. La ampliación posterior solicitada se detalla al final; la prueba física continúa pendiente y no se generan códigos oficiales.

## Ensayo de carga nativa en base separada

La revisión se cargó de forma idempotente en `marjav_migration_review_20261110t2050`: 129 propuestas, todas inicialmente pendientes, sin cambios en los IDs comerciales y con el menú visible para el administrador.

En esa copia se ensayó además la aplicación de 125 maestros: 15 categorías, 96 productos y 14 clientes. Se verificaron nombres, unidades, costos, teléfonos y domicilios contra el origen. No hubo diferencias de precisión en los costos. La segunda aplicación no agregó duplicados. Las cuatro listas permanecen pendientes de mapear presentaciones y reglas; el historial y las deudas siguen preservados como origen, sin convertirlos en asientos, ventas, movimientos, existencias o fabricación.

Este ensayo no cargó maestros en la base operativa. El informe privado es `integration/review-native-import-verification.json`. La validación automática de teléfonos está ausente en la instalación existente (`phonenumbers` opcional no instalado); se preservaron las cadenas originales y no se añadió esa dependencia.

## Despliegue y autorización de carga real

Se instaló `marjav_bridge` 19.0.1.0.0 en producción mediante CLI oficial, después de las pruebas y el respaldo restaurado. La única ampliación del archivo de configuración fue agregar `/opt/marjav-addons` a `addons_path`; el código propio está en esa ruta dentro de Debian. No se modificaron Odoo, PostgreSQL, workers, cron ni el supervisor. El conjunto pasó de 77 a 78 módulos y el único agregado es este complemento propio.

La carga de revisión dejó inicialmente 129 propuestas pendientes y los mismos IDs nativos que antes: cero productos y seis contactos. El acceso y el manifiesto volvieron a responder; el manifiesto pasó las 12 consultas simultáneas y Chromium comprobó HTTP 200 sin errores JavaScript ni recursos locales fallidos.

Después de ver la revisión disponible, el usuario respondió explícitamente **«Cargar los maestros reales»** a la selección de 96 productos, 14 clientes y 15 categorías. Esa autorización sustituye la condición inicial de base comercial vacía para esos maestros. No autoriza importar historial, deudas, existencias, ventas, facturas ni las cuatro listas sin mapeo.

Se volvió a leer Firebase antes de aplicar la carga: los campos utilizados para mapear los maestros coincidían con el respaldo ensayado. El documento tenía `updateTime=2026-11-10T14:43:19.501823Z`. Se conservó otra copia tipada privada y el informe `pre-master-source-check.json`.

También se tomó y restauró un respaldo del estado exacto anterior a la carga real: `integration/pre-master-backup/`, base temporal `marjav_pre_masters_20261110t2200`. La restauración verificó 13 adjuntos, 78 módulos, 129 propuestas y cero productos; SMTP y cron de esa copia se neutralizaron. Estos archivos y el paquete del complemento permiten recuperar el estado previo a los maestros.

### Resultado de la carga autorizada

`integration/real-master-import.exit` contiene `0`. Se aplicaron los 125 maestros mediante ORM con el usuario Administrador, ID 2, dentro de una única transacción. No se crearon usuarios nuevos ni se cambiaron contraseñas.

| Elemento | Resultado |
|---|---:|
| Plantillas / variantes | 96 / 96 |
| Clientes añadidos | 14 |
| Contactos totales | 20, incluidos los seis originales |
| Categorías añadidas | 15; categorías anteriores conservadas |
| Productos por kg / por unidad | 91 / 5 |
| Listas comerciales pendientes | 4, sin reglas cargadas |
| Listas nativas de precios | 1 maestro técnico vacío en ARS, preexistente |
| SKU internos | 96, prefijo `MJ-`, derivados del ID legado |
| Códigos de barras / GTIN asignados al cargar maestros | 0 / 0 |
| Productos ofrecidos para venta | 0, pendientes de validar presentaciones y tarifas |

Se contrastaron los nombres, unidades, costos y categorías de todos los productos, y los nombres, teléfonos y domicilios de los clientes. Los tres productos con `costoReal` utilizaron ese importe como costo de inventario; los importes originales completos permanecen en el respaldo y en el lote de revisión. La carga no recalcula precios comerciales ni modifica Firebase.

Los productos tienen `sale_ok=False` y precio base técnico cero para impedir que el precio genérico de Odoo se use como tarifa aprobada. Se consultan en el catálogo de Inventario/Compras. Definir presentaciones terminadas, precios y disponibilidad para venta es una etapa separada. No se generaron GTIN ni etiquetas.

La comparación por IDs conservó todos los registros anteriores y admitió exactamente los nuevos maestros esperados. Órdenes, facturas/asientos, movimientos, existencias, lotes, reglas de reposición, fabricación, tarifas de proveedores, reglas de precios y cuentas bancarias conservan sus IDs previos: cero registros operativos. Usuarios, cuentas/diarios/impuestos técnicos, ubicaciones, almacén, unidades y configuración también se conservaron.

El lote se encuentra en **MarJav → Revisión de Firebase**, con 125 maestros aplicados y cuatro listas pendientes. Los informes privados son `real-master-authorization.json`, `before-real-master-import.json`, `real-master-import-verification.json` y `real-master-import.log`.

### Pruebas y límites actuales

Pasaron cinco tests locales del analizador, siete pruebas ORM de migración y tres pruebas HTTP del catálogo. Estas últimas cubren acceso anónimo, lectura autenticada de un producto real de la prueba sin exponer costo y rechazo de una sesión interna sin permisos de administrador. Las transacciones ficticias permanecieron exclusivamente en bases de prueba y fueron revertidas.

La condición TEST-008 de la preparación inicial dejó de significar ausencia de maestros tras la autorización del usuario. Su reemplazo en esta etapa es verificar correspondencia exacta con el respaldo aprobado, conservación de IDs previos y ausencia de transacciones o saldos introducidos. No borrar productos o clientes reales para hacer pasar el verificador histórico de base vacía.

Esta es una **carga inicial de maestros**, no una sincronización continua ni un corte de la operación. La interfaz heredada y su lector todavía guardan en Firebase. Antes de trasladar esas escrituras deben completarse el mapeo de presentaciones/listas, el adaptador de persistencia, las identidades/permisos y la conciliación de cachés. La consulta administrativa de reglas Firebase está impedida por HTTP 403 con las credenciales locales disponibles. No se aplicó una política que interrumpa la app vigente.

Las recetas de fabricación, saldos de apertura y consignaciones requieren decisiones de negocio y conciliación; no se deducen automáticamente del historial. El estilo, dimensiones y prueba manual de la etiqueta NIIMBOT siguen pendientes del usuario.

### Servicio y recursos después de la carga

El servicio siguió activo y PostgreSQL disponible. Medición del 10/11/2026, 22:19:07 UTC: Python de Odoo PID 15429, RSS 125.624 KiB y cinco hilos; memoria disponible del teléfono 2.438.092 KiB; espacio libre 43.030.433.792 bytes. PostgreSQL conservó versión 18.6, `shared_buffers=64MB`, `max_connections=20`; Odoo conserva workers=0, cron=1 y pool=14. No se ajustaron parámetros de rendimiento.

El registro del servicio desde su último arranque tuvo cero ERROR, CRITICAL, Traceback y agotamientos de pool. Evidencia: `resources-after-real-masters.json`. Las cifras son una instantánea, no una capacidad garantizada bajo carga. El proceso PostgreSQL conservó PID 5645.

La guía privada `~/odoo-operacion.md` se actualizó para usar comprobaciones de salud de solo lectura; se retiró como diagnóstico cotidiano la comparación contra la base inicial vacía. Las copias históricas y los informes anteriores permanecen conservados.

### Respaldo final con los maestros cargados

El respaldo `integration/after-real-master-backup/` contiene el dump posterior a la carga, filestore, configuración y paquete del complemento, con `SHA256SUMS`. Se creó en línea y luego se restauró por completo en `marjav_recovery_after_masters_20261110t2220`, con directorio de datos separado. La restauración comprobó los 13 adjuntos por checksum, los 96 productos, 20 contactos, 125 maestros aplicados, todos los conteos e IDs esperados y la coincidencia del origen. El correo y cron de la copia quedaron neutralizados.

`after-real-master-backup.exit`, `real-master-import.exit` y `real-master-recheck.exit` terminaron en `0`. La segunda comprobación del importador, desde otra conexión, no creó registros adicionales y volvió a validar unidades, costos, categorías y contactos. Evidencia del respaldo: `after-real-master-backup/verification.json`.

El respaldo final permite recuperar directamente el estado con los maestros; el respaldo `pre-master-backup/` conserva el punto anterior. Usar siempre una base y filestore separados para verificar una recuperación; no restaurar encima de la operación ni desinstalar el complemento para revertir una carga.

## Etiquetas de selección y pedidos Odoo

Por petición posterior del usuario se instaló `marjav_labels` 19.0.1.0.0 y se aplicaron los 28 códigos EAN-13 del Excel aportado a los productos existentes. Hubo una sola ambigüedad: Granola Coco y Miel. El usuario eligió expresamente el registro más antiguo; ambos productos permanecen y el otro queda sin código. El archivo y la auditoría de correspondencias permanecen privados, fuera de Git.

El módulo ofrece acciones sobre productos, variantes y pedidos de Odoo, cantidades revisables, asignación de códigos faltantes, dos etiquetas de 22 × 20 por fila de 50 × 20 mm, vista previa, ZIP y envío Bluetooth desde un contexto seguro. El contenido inicial es nombre, barras y número; no incluye datos inventados de precio, peso, lote o vencimiento. La prueba física será manual. No se amplía el OCR ni se cambia el almacenamiento Firebase.

La verificación de producción, repetida desde otra conexión después del reinicio, conserva 96 productos y todos los IDs comerciales y usuarios previos. Solo se modificaron los 28 códigos aprobados; costos, unidades, SKU, categorías, precios y disponibilidad de venta coinciden con el respaldo. Hay 79 módulos instalados, cero pedidos, cero movimientos y cero órdenes de fabricación. No hay trabajos de impresión de prueba en producción. El lote de asociaciones está aplicado e importar otra vez el mismo archivo no duplica registros.

Pasaron diez pruebas locales, ocho pruebas ORM/HTTP en la copia y cuatro escenarios de navegador con impresora simulada. El manifiesto de Odoo respondió 200 en las doce consultas simultáneas desde la PC. PostgreSQL continuó disponible y el mismo supervisor inició Odoo correctamente. No se realizó impresión física.

Respaldo restaurado antes de cambios: `labels-20261110T225534Z/backup/`, dentro del directorio privado de intervención; 13 adjuntos verificados. Evidencia privada: `verified-tests.log`, `uom-before.log`, `trial-import-verification.json`, `production-import-verification.json`, `post-restart-verification.json` y `resources-after.json`. Procedimiento y limitaciones de la impresión compacta: [labels.md](labels.md).

### Editor solicitado posteriormente

La versión 19.0.1.1.0 agrega un editor en el formulario del trabajo, con el orden pedido **logo → fecha de impresión/embolsado → código de barras**. Usa inicialmente el logo de la empresa, permite reemplazarlo, modificar tamaños y separaciones y ver el resultado antes de preparar. Los administradores pueden guardar los valores predeterminados por empresa, sin fijar una fecha para los próximos trabajos. Las instantáneas anteriores permanecen compatibles; una reimpresión conserva su diseño y fecha, y otra acción permite crear una copia editable.

Se restauró otro respaldo completo antes del editor, con los 28 códigos ya cargados. Las verificaciones locales, ORM, HTTP y del formulario real en escritorio/móvil están detalladas en [verification.md](verification.md). Los cambios concurrentes de Administrador —un borrador y un usuario con contacto— se conservaron. No se introdujeron fixtures en producción, no se cambiaron productos ni códigos y no se imprimió físicamente.

### Referencia de etiqueta y conexión serie Linux

Por confirmación posterior del usuario, 19.0.1.2.0 presenta logo junto al nombre, vencimiento manual común o por producto y EAN-13 con dígito inicial separado, grupos de seis y guardas extendidas. El vencimiento empieza vacío y no se calcula desde el embolsado. Las etiquetas ya preparadas conservan su instantánea; para aplicar el formato nuevo se crea otra preparación mediante copia editable.

La B1 de Linux está registrada como dispositivo RFCOMM. Se incorporó un conector Python de la PC con SDK comunitario MIT revisado, separando conectar de imprimir. El acceso operativo es **http://localhost:8765/odoo**, con servicio de usuario y acceso en el menú de aplicaciones. La conexión real identificó modelo 4096 y se cerró sin imprimir; la impresión física queda manual. La alternativa BLE se conserva para transportes y navegadores compatibles.

Después de la pausa se renovó y restauró el respaldo: el usuario ya tenía 102 productos y 88 módulos, que se conservaron junto con los 28 códigos. La auditoría de producción posterior al reinicio pasó sin cambios en valores de producto o instantáneas existentes y sin fixtures. Tampoco se cambió el lector PDF ni la persistencia de Firebase. Detalles de uso, límites y evidencia: [labels.md](labels.md) y [verification.md](verification.md).

### Acceso operativo definitivo por la dirección del celular

El usuario aclaró que desea usar el servicio de Odoo del celular y el Bluetooth de la PC, sin cambiar a localhost. 19.0.1.3.0 incorpora los controles de enlace en Odoo: se opera en **http://192.168.50.38:8000/odoo**, se conecta la B1 de la PC y se decide cuándo imprimir. La PC mantiene un enlace SSH privado y procesa los envíos en segundo plano; el celular conserva el ERP y consulta progreso. No depende de Web Bluetooth ni de permisos del navegador para acceder a dispositivos locales.

Pasaron 28 pruebas locales, 15 ORM y un recorrido completo desde Odoo con estación simulada, incluidos permisos y CSRF, sin imprimir físicamente. El despliegue real conservó los 102 productos, 28 códigos, 88 módulos y las instantáneas existentes. El conector y el enlace arrancan con la sesión de la PC; el acceso del menú de aplicaciones apunta al celular. El modo proxy anterior permanece compatible pero no es necesario para el acceso operativo.
