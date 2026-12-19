# Modelo operativo de MarJav en Odoo

Este documento describe la preparación funcional y las integraciones futuras. No representa registros comerciales cargados en la base.

## Fuente de verdad

Odoo 19 Community será la fuente de verdad de productos, unidades, listas de materiales, proveedores, tarifas, pedidos y existencias. PostgreSQL permanece detrás de Odoo. MarJav Pro podrá actuar como interfaz operativa mediante operaciones autorizadas de Odoo; no escribirá tablas directamente ni mantendrá otro inventario independiente.

## Materias primas y presentaciones terminadas

La materia prima es un producto distinto de cada presentación terminada que se comercializa. Su unidad de inventario será de masa, compatible con las unidades estándar gramo/kilogramo. Las bolsas del proveedor representan cantidades o presentaciones de compra, no necesariamente nuevos productos internos.

Cada presentación comercial que requiera identidad, precio, SKU, código de barras o existencias diferenciadas debe tener una identidad de producto/variante definida. Las presentaciones disponibles dependen de cada alimento: no se genera automáticamente un catálogo de tamaños para todos los productos.

Una presentación de 100 g, 500 g o 1 kg puede modelarse como un paquete terminado contado en unidades. Su lista de materiales consume la masa correspondiente del producto a granel y, si corresponde, un envase y una etiqueta. Estos valores describen el modelo solicitado; no se han creado productos ni listas de materiales con ellos.

Las variantes pueden ser una alternativa cuando sus reglas y listas de materiales estén bien definidas. No se activa una configuración de variantes ni se generan combinaciones durante esta preparación.

## Fraccionamiento y trazabilidad

La orden de fabricación estándar de un paso representa el fraccionamiento. Permite registrar cantidad fabricada y consumo real, sin centros de trabajo ni órdenes de trabajo. Materia prima y producto terminado mantienen identidades y unidades distintas; una conversión de unidad no sustituye a una fabricación.

Cuando se defina seguimiento por lotes en productos reales, el lote de entrada de materia prima se vincula al consumo y al lote del producto terminado a través de las operaciones de fabricación. Vencimiento, consumo preferente, fecha de retiro y alertas deben definirse por producto; no se inventan plazos de conservación.

La configuración habilita estas capacidades, pero no asigna seguimiento a productos inexistentes ni crea lotes para probarlas.

## Compras y costos

Los proveedores reales serán contactos con tarifas `product.supplierinfo`, asociadas al producto o variante apropiados. Deben registrarse presentación, unidad, cantidad mínima, moneda y vigencia cuando se conozcan. Las órdenes de compra generan recepciones estándar.

La unidad de compra debe convertirse correctamente a la unidad interna. El precio de una bolsa no se puede aplicar como precio por kilogramo sin conocer su contenido. La tarifa del proveedor, el costo del producto y la valoración de inventario son conceptos diferentes: una actualización de tarifa no debe modificar automáticamente todos ellos.

No se han cargado proveedores, costos, órdenes ni recepciones.

## Ventas

Las ventas particulares y las ventas convencionales a comercios usan pedidos de venta, productos terminados, cantidades, condiciones y listas de precios aprobadas. Preparación de pedidos permite separar físicamente mercadería mediante transferencias internas manuales, sin añadir rutas automáticas de varias etapas.

Las listas comerciales minorista/mayorista se definirán con datos reales. Una lista vacía creada por el estándar al habilitar la función es un maestro técnico; no contiene precios comerciales de ejemplo.

## Consignación saliente

MarJav es propietario de la mercadería hasta la venta efectiva. La opción estándar de propietario de Inventario está orientada especialmente a recibir mercadería de terceros: no se debe asignar al comercio receptor como propietario del stock que todavía pertenece a MarJav. Para existencias propias, el propietario se mantiene como corresponde al stock de la empresa, no como un tercero.

| Evento futuro | Representación propuesta | Efecto comercial |
|---|---|---|
| Mercadería en depósito propio | Ubicaciones internas del almacén | Existencia propia |
| Envío inicial a un comercio | Transferencia interna a una ubicación externa físicamente, pero interna de la empresa en Odoo | No crea venta ni factura |
| Pendiente de liquidación | Existencia por ubicación, producto y lote | Sigue siendo propiedad de MarJav |
| Venta declarada y aprobada | Venta y salida definitiva de las cantidades efectivamente vendidas, vinculadas al stock del comercio | Recién entonces se reconoce la operación comercial correspondiente |
| Devolución | Transferencia interna de regreso, conservando producto y lote | No equivale a una compra nueva |
| Reposición | Nueva transferencia interna de mercadería propia | No factura automáticamente lo enviado |

Las ubicaciones de cada comercio deben crearse cuando se conozcan los participantes reales. Conviene separarlas de la raíz de stock físico disponible del depósito, para no reservar accidentalmente mercadería consignada al preparar ventas del almacén. La valoración global debe seguir reconociendo las existencias propias fuera del local.

El inventario estándar puede representar tenencia, ubicación y lotes. No ofrece por sí solo un documento integral de consignación saliente con contrato, liquidaciones parciales, declaraciones del comercio, conciliación de cantidades y prevención de doble liquidación. Tampoco debe asumirse que un pedido de venta convencional conserva la propiedad al confirmar una entrega a una ubicación de cliente.

Se propone para una etapa posterior `marjav_consignment`, compatible con Community y construido sobre ORM y documentos estándar. Debería vincular acuerdo, comercio real, ubicaciones y transferencias; controlar enviado, vendido, devuelto y pendiente por producto/lote; registrar declaraciones y aprobación humana; generar operaciones comerciales solo por lo liquidado; impedir liquidaciones duplicadas y mantener auditoría. No se desarrolla ni se instala en esta tarea.

## Futuro importador PDF/OCR

El importador actual está en `modulo1-importar-precios.js`:

- `m1_procesarPDFProveedor` y `m1_extraerLineasDePDF` extraen texto con PDF.js y reconstruyen líneas por coordenadas.
- `m1_parsearLineaProducto` detecta nombres y montos; no es un motor OCR de imágenes.
- `m1_analizarTextoProveedor` intenta coincidencias por nombre y propone el importe más cercano al costo actual.
- `m1_aplicarPreciosProveedor` modifica el estado local del navegador y recalcula precios. Ese mecanismo no debe seguir siendo una segunda fuente de verdad una vez migrado el ERP.

La migración futura debe incorporar una zona de revisión antes de cualquier escritura comercial:

1. Subir el PDF a un adjunto autorizado de Odoo y registrar su hash y procedencia.
2. Extraer texto o enviar OCR a un proceso separado cuando se trate de imágenes. No ejecutar OCR intensivo permanentemente en el LG.
3. Conservar página, fila, texto original, importe, moneda, presentación y unidad detectados.
4. Asociar con producto/variante y proveedor reales. Normalizar cantidades y unidades usando `uom.uom`.
5. Comparar la tarifa existente de `product.supplierinfo` y mostrar diferencias con su vigencia y unidad.
6. Marcar nombres parecidos, varias columnas de precios, paquetes ambiguos, impuestos no claros o conversiones dudosas. La cercanía al costo anterior puede ayudar a revisar, pero no demuestra que una columna sea la correcta.
7. Exigir aprobación humana por línea y por lote de cambios.
8. Aplicar únicamente cambios aprobados mediante ORM, permisos limitados y controles de concurrencia. No crear productos o proveedores automáticamente a partir de coincidencias dudosas.
9. Registrar documento, extracción, mapeo, valores anteriores/nuevos, usuario, fechas y decisión. Prevenir reimportaciones por documento/hash y permitir una revisión posterior sin sobrescribir la evidencia.

Una futura extensión `marjav_supplier_import` podría contener cabecera de importación y líneas de revisión. El canal de integración de MarJav Pro deberá autenticar usuarios, comprobar permisos y separar extracción, propuesta y aprobación. Ningún secreto, documento de proveedor o precio real debe incorporarse al repositorio.

Esta tarea no implementa OCR, importadores nuevos, sincronización ni cambios de costos.

## Identificadores y etiquetas

La referencia interna identifica el SKU operativo. El código de barras identifica la presentación acordada con el destinatario y su simbología. Un valor interno no debe hacerse pasar por un GTIN asignado por GS1, ni deben inventarse números EAN para completar el catálogo.

Un futuro generador de etiquetas puede reutilizar los datos de producto, lote y vencimiento para generar una salida revisable. La asignación de identificadores y el formato se validarán antes de imprimir. NIIMBOT B1 y cualquier integración de impresoras quedan expresamente fuera de esta etapa.
