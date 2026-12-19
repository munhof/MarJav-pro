# Configuración inicial de MarJav

Configuración aplicada el 10 de noviembre de 2026 a la base operativa `odoo`, después de probarla en una copia restaurada. Persistencia comprobada tras reiniciar Odoo; evidencia en [verification.md](verification.md).

## Empresa y usuarios

Los únicos datos de empresa autorizados para completar son nombre `MarJav`, país `AR`, moneda `ARS`, idioma `es_AR` y zona horaria `America/Argentina/Buenos_Aires`.

ARS ya era la moneda de la base y se conserva como resultado final. La carga automática de `generic_coa` cambió temporalmente la moneda durante la instalación de esa dependencia; el procedimiento la restablece a ARS antes de habilitar listas de precios, únicamente después de comprobar que no existen asientos ni operaciones comerciales. El país estaba vacío. Se preservan CUIT, domicilios, bancos, correos y demás información que ya exista: no se inventa ningún valor. El idioma y zona horaria se aplican a los usuarios internos activos de esta empresa; no se crean usuarios ni se cambian sus contraseñas.

No se elige un plan contable del negocio, responsabilidad tributaria, impuestos comerciales, facturación electrónica ni cuentas bancarias. El país fiscal que Odoo derive del país de la empresa no equivale a una configuración tributaria validada.

## Opciones estándar

| Funcionalidad | Mecanismo oficial | Alcance |
|---|---|---|
| Contactos | `contacts` existente | Catálogo disponible, sin contactos nuevos |
| Ubicaciones | `group_stock_multi_locations` | Ubicaciones internas y transferencias manuales |
| Lotes | `group_stock_production_lot` | Catálogo y trazabilidad; ningún lote creado |
| Vencimientos | `product_expiry` | Campos y lógica estándar, pendientes de definir por producto real |
| Unidades y presentaciones de compra | `group_uom`, `uom` existente | Unidades estándar; no se crean presentaciones comerciales |
| Listas de precios | `group_product_pricelist` | Funcionalidad habilitada, sin reglas ni importes comerciales |
| Reabastecimiento | `stock.warehouse.orderpoint` | Menús y modelo disponibles, sin reglas de producto |
| Compras y recepción | `purchase`, puente `purchase_stock` | Órdenes y recepciones disponibles, sin proveedores ni operaciones |
| Ventas y entregas | `sale_management`, puente `sale_stock` | Pedidos y entregas disponibles, sin clientes ni operaciones |
| Fabricación | `mrp` | Listas de materiales y órdenes disponibles, sin productos ni listas creadas |
| Referencias y códigos de barras | Campos `default_code` y `barcode` | Campos disponibles, ningún identificador asignado |

La activación de listas de precios usa `res.config.settings.set_values()`: el código estándar llama a `res.company._activate_or_create_pricelists()`. Se generó una única lista técnica vacía en ARS, ID 1, con cero reglas; no es una tarifa comercial. No se cargan reglas, descuentos, precios de muestra ni listas minorista/mayorista ficticias.

Las unidades estándar kilogramo y gramo se conservan y se verifica la conversión de 1 kg a 1.000 g. Las unidades para paquetes de venta y presentaciones concretas se definirán junto con los productos reales.

## Almacenamiento

Se reutilizan el almacén, su ubicación de vista y su ubicación interna principal. No se crea otro almacén ni se cambia su código operativo o sus secuencias.

```text
MARJAV
└── Almacén
    ├── Materia prima
    ├── Productos terminados
    └── Preparación de pedidos
```

Se reutilizó el almacén ID 1, conservando su código `WH`. Las tres ubicaciones nuevas son internas y pertenecen a la empresa: Materia prima ID 15, Productos terminados ID 16 y Preparación de pedidos ID 17. El script busca primero cada ubicación bajo el mismo padre para no duplicarla. No realiza transferencias, inventarios ni ajustes de existencias.

Además, el módulo oficial de Fabricación agrega sus dos ubicaciones técnicas de preproducción y posproducción. Permanecen inactivas al utilizar fabricación de un paso; no constituyen una ruta adicional habilitada.

Se mantienen recepción de un paso (`one_step`) y entrega de un paso (`ship_only`). No se activan rutas de varios pasos ni se automatiza el paso por Preparación de pedidos. Esta ubicación queda disponible para transferencias internas manuales cuando existan operaciones reales.

## Fabricación simple

Se conserva `manufacture_steps = mrp_one_step`. El tipo de operación estándar de fabricación se prepara para consumir desde Materia prima y depositar en Productos terminados. No se cambian las rutas logísticas globales.

El diseño permite listas de materiales con alimento a granel, envase y etiqueta como componentes separados, con cantidades y unidades propias. Envases y etiquetas son opcionales según la lista real que se defina más adelante.

No se activan `group_mrp_routings`, centros de trabajo, planificación avanzada, dependencias de órdenes de trabajo, subcontratación ni mantenimiento. No hay listas de materiales, órdenes, lotes o consumos creados para demostrar el funcionamiento.

## Compras, ventas y facturación

Las presentaciones y precios del proveedor se definirán en el catálogo real y sus tarifas de proveedor. No se cambian costos ni métodos de valoración; elegir costo estándar, promedio o FIFO requiere una decisión de negocio y contable posterior.

Las listas minoristas y para comercios se cargarán cuando existan precios reales aprobados. La consignación no debe registrarse como una venta al entregar mercadería: véase [business-model.md](business-model.md).

`account` se admite únicamente como dependencia oficial requerida por Compras/Ventas. Su código instala automáticamente el plan técnico `generic_coa`; tanto la prueba aislada como producción quedaron con 51 cuentas, 7 diarios y 4 impuestos genéricos. Son maestros del estándar, sin saldos, asientos ni números de cuenta bancaria reales. No se eliminan para aparentar una instalación vacía.

Los impuestos genéricos creados en esta intervención se archivan y se vacían `account_sale_tax_id` y `account_purchase_tax_id` de la empresa. No se establece ninguna tasa comercial. No se borran ni se desactivan datos fiscales preexistentes: la base inicial no tenía `account` instalado.

El país Argentina se completa con el contexto oficial `chart_template_load=True` para que ese cambio no instale automáticamente `l10n_ar`. Se comprueba que no se haya instalado ni programado una localización. Futuras instalaciones de aplicaciones deben volver a revisar este comportamiento del estándar.

Que aparezcan capacidades básicas de facturación no autoriza emitir comprobantes fiscales. CUIT, régimen, plan contable validado, impuestos, diarios reales, localización `l10n_ar`, AFIP/ARCA y certificados quedan para una segunda etapa con información confirmada.

## Códigos de barras y etiquetas

El catálogo estándar conserva SKU y código de barras. `barcodes` y `barcodes_gs1_nomenclature` ya estaban instalados como dependencias técnicas de Inventario; no son una aplicación de escaneo y no conceden numeración GS1.

No se instala `stock_barcode`, no se generan GTIN ni códigos reales y no se conecta ninguna impresora. Un identificador interno en Code 128 no debe presentarse como GTIN/EAN oficial; los identificadores GS1 requieren asignación válida y coordinación con el cliente que los solicita.

Un futuro generador puede leer producto/presentación, peso, SKU, identificador autorizado, lote y vencimiento mediante ORM y producir una plantilla QWeb o documento de etiquetas. Deben validarse simbología, dimensiones, legibilidad y dígito de control cuando corresponda. El renderizado PDF y su dependencia `wkhtmltopdf` requieren validación específica en ARM de 32 bits. Esta tarea no implementa ese generador, no instala controladores ni integra NIIMBOT B1.

## Pendientes y límites

- Catálogo real, proveedores, clientes y condiciones comerciales.
- Presentaciones disponibles por producto y cantidades de cada lista de materiales.
- Políticas de vencimiento, retiro y alertas por producto; eventual FEFO por categoría cuando se decida.
- Reglas de reabastecimiento con datos reales.
- Tratamiento operativo de consignaciones salientes y liquidaciones.
- Configuración contable y fiscal validada por el negocio.
- Validación del generador de etiquetas y reportes PDF en el servidor temporal.
- Integración de MarJav Pro mediante una API autorizada; no acceso directo a PostgreSQL.

Community permite este flujo básico con los módulos oficiales instalados. La aplicación Enterprise de escaneo y otras funciones avanzadas no se fuerzan ni se sustituyen por módulos externos sin evaluación. El límite del servidor se verifica con memoria y estado de servicios; no se agregan workers ni servicios adicionales.

## Corrección posterior: manifiesto del dashboard

El 10/11/2026 se detectó un HTTP 500 intermitente en `/web/manifest.webmanifest`. El registro identifica `psycopg2.pool.PoolError: The Connection Pool Is Full`, con el límite inicial `db_maxconn=10`. No era un error del JSON del manifiesto.

La prueba de regresión [`verify_manifest.py`](../../scripts/odoo/verify_manifest.py) realizó una única ráfaga de 12 GET simultáneos: antes del cambio, 3 devolvieron 500 y el registro confirmó agotamiento del pool. No autentica ni crea datos comerciales.

Se cambió únicamente `db_maxconn` de 10 a 14 en `/etc/odoo/odoo.conf` y se reinició Odoo. La misma prueba pasó con 12 respuestas HTTP 200. PostgreSQL conserva `max_connections=20`, con 3 conexiones reservadas para superusuario: 14 queda por debajo de las 17 ordinarias, dejando margen para otras conexiones. No se aumentan workers, cron ni parámetros de PostgreSQL. La configuración anterior completa permanece en el directorio privado `manifest-fix-20261110T195457Z/odoo.conf.before` de esta intervención.

Esta corrección amplía el margen para solicitudes simultáneas del navegador; no establece capacidad para una cantidad arbitraria de usuarios ni sustituye una prueba de carga real. Los procesos de mantenimiento deben ejecutarse de uno en uno y considerar el margen de PostgreSQL.

## Estado posterior a la autorización de maestros reales

La preparación vacía descrita arriba fue seguida por una carga explícitamente autorizada: 96 productos, 14 clientes y 15 categorías reales. Se conservó la configuración inicial y se agregó únicamente el complemento propio de revisión y su ruta de addons. Véase [integration-progress.md](integration-progress.md).

Los 96 productos usan las unidades y costos verificados del origen; se asignaron referencias internas `MJ-`, mientras los campos de código de barras siguen vacíos. Se mantienen fuera de venta (`sale_ok=False`) hasta definir presentaciones y tarifas aprobadas. Las cuatro listas comerciales permanecen como propuestas, no como reglas nativas con importes inventados. No se cargaron stock, deudas, documentos comerciales, recetas o lotes.
## Etiquetas NIIMBOT: ampliación posterior autorizada

`marjav_labels` agrega selección de productos/variantes, etiquetas de pedidos Odoo, importación revisable de códigos y trabajos de impresión auditados. Se utiliza rollo 50 × 20 mm, dos celdas de 22 × 20 mm con separación inicial de 2 mm ajustable; también hay modalidad de ancho completo. Nombre, barras y número legible son el contenido inicial. Los pedidos por peso requieren indicar cuántas etiquetas preparar.

Se asignaron los 28 códigos del Excel aportado a productos existentes, sin generar GTIN ni crear productos o presentaciones. Los productos conservan su configuración previa, incluida la venta deshabilitada hasta definir tarifas y presentaciones. El otro producto duplicado de Granola permanece sin código. No se habilitan escaneo, POS, OCR ni sincronización nueva con Firebase.

La conexión con la B1 es por Web Bluetooth con sesión Odoo en HTTPS/localhost; el HTTP de red permite vista previa y descarga ZIP. Impresión física, separación del rollo y lectura del EAN compacto quedan pendientes del ensayo manual. Procedimiento y límites: [labels.md](labels.md).

La ampliación 19.0.1.1.0 incorpora el editor dentro del trabajo: logo de la empresa o imagen propia, fecha editable de impresión/embolsado, tamaños, espaciado vertical, dígitos opcionales y vista previa reactiva. El nuevo orden es logo → fecha → barras; se omite el nombre del producto por la elección del usuario. Los ajustes predeterminados se guardan por empresa con `ir.default`, incluyendo columnas y separación del rollo, pero no la fecha. Los trabajos preparados conservan su instantánea original, y una copia editable permite preparar otro diseño sin alterar el anterior.

### Solicitud posterior: referencia con vencimiento

19.0.1.2.0 adopta **logo junto al nombre → vencimiento → EAN-13** según la imagen y la confirmación explícita del usuario. Se conserva el nombre real del catálogo. El vencimiento común empieza vacío y puede reemplazarse en cada línea. Preparar exige una fecha para todas las etiquetas; guardar el diseño predeterminado no guarda fechas. El campo anterior de impresión/embolsado se conserva para compatibilidad, sin reinterpretarlo como vencimiento. No se actualizan lotes, productos ni fechas de inventario.

El editor permite ajustar también el tamaño del nombre. El EAN ocupa el ancho disponible con bordes alineados a píxeles, primer dígito separado y dos grupos de seis; el código almacenado no cambia. Las instantáneas preparadas antes de esta versión conservan el formato anterior; usar una copia editable para adoptar el nuevo.

La B1 de esta PC está registrada con perfil serie RFCOMM. El modo Python abre ese canal y comprueba modelo 4096 antes de habilitar la impresión. La pantalla separa **Conectar B1 por Python** de **Imprimir todo por Python**. Se usa Odoo desde `http://localhost:8765`, servido por el conector de la PC; la dirección LAN del LG y su despliegue siguen disponibles. No se abren puertos nuevos en la red.

### Aclaración posterior: operar directamente en Odoo del celular

19.0.1.3.0 conserva la impresión por Bluetooth de la PC y permite manejarla directamente desde `http://192.168.50.38:8000/odoo`. Los botones actuales son **Conectar B1 en la PC** e **Imprimir todo desde Odoo**. El navegador utiliza rutas del propio Odoo con sesión, permisos y CSRF; no necesita Web Bluetooth ni comunicarse con localhost.

La PC mantiene su conector y un enlace SSH inverso privado. El celular atiende los controles y consulta progreso; la PC ejecuta el envío en segundo plano, sin mantener abierta una transacción de Odoo durante toda la impresión. El token interno de la PC no se devuelve al navegador. El acceso al trabajo y su empresa se comprueba antes de enviar o consultar progreso; anónimos y usuarios portal quedan excluidos. La cookie se transmite a la estación solo al solicitar un envío autorizado, para obtener las imágenes del usuario, y no se almacena en el registro de trabajos.

Producción usa puertos de loopback 8767 en el celular y 8765 en la PC. No se cambian datos de empresa, costos, códigos, diseño, vencimientos ni instantáneas existentes. La PC debe permanecer encendida y con su sesión iniciada; los dos servicios arrancan con esa sesión. Si está desconectada, el resto de Odoo sigue disponible y la interfaz avisa, sin reenviar etiquetas automáticamente.

