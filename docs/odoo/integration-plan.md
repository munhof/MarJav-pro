# Plan de integración: MarJav Pro, Firebase, Odoo y NIIMBOT B1

Fecha: 10/11/2026. Estado: implementación incremental autorizada; la lectura actual de texto se conserva por indicación del usuario. La prueba física de impresión estará a cargo del usuario y el estilo de etiqueta está pendiente. Equipos de impresión confirmados: celular Android, PC Windows y PC Linux.

## 1. Resultado buscado

Conservar la interfaz de MarJav Pro y su lector de documentos, recuperar los datos existentes de Firebase y utilizar Odoo 19 Community como registro central del negocio. Generar etiquetas desde esos mismos productos, presentaciones y lotes para la B1, sin mantener catálogos o existencias independientes.

```mermaid
flowchart LR
    F[Firebase existente] -->|Migración revisada y única por registro| O[Odoo: catálogo, precios, lotes y operaciones]
    P[PDF con texto] --> L[MarJav Pro: extracción y revisión]
    L -->|Cambios aprobados| A[Backend autorizado]
    A --> O
    O -->|Consultas y confirmaciones| M[MarJav Pro]
    M --> A
    O --> E[Trabajo de etiqueta y contenido versionado]
    E --> D[Android / Windows / Linux]
    D -->|Conector validado para ese equipo| N[NIIMBOT B1]
```

Decisión recomendada: cada entidad tiene un único sistema que acepta sus cambios. Durante la transición se migra por dominio; después del corte, Firestore queda como archivo histórico o proyección de consulta, sin recibir escrituras del mismo dominio que ya administra Odoo. No implementar sincronización bidireccional general.

El ROADMAP anterior propone conservar Firestore como base operativa. Este plan propone reemplazar esa decisión para los dominios transferidos al ERP, conforme al objetivo actual. No se modifica todavía ese ROADMAP ni se retiran servicios.

## 2. Hallazgos verificados y límites de la inspección

- `modulo1-importar-precios.js` extrae texto y coordenadas con PDF.js. Se conserva este comportamiento: no se agregará reconocimiento de imágenes ni soporte para PDF escaneado en esta etapa.
- El lector conserva revisión humana, pero sugiere la columna de precio por cercanía al costo anterior. El parser elimina información de presentación del nombre y su expresión de importes no contempla correctamente todos los decimales. Su parser y heurísticas actuales no se modificarán en esta etapa. El conector exigirá revisar los resultados y confirmar unidades antes de cualquier escritura en Odoo.
- `index.html` usa `marjavpro/principal`, un documento global, y `DOC_REF.set(db)` para guardar el estado completo. Un navegador con datos viejos podría sobrescribir cambios de otro.
- `normalizarDB()` agrega automáticamente productos del catálogo incluido en el código; una lectura de migración no debe abrir la app y disparar esa normalización. Los productos existentes requieren clasificación: no asumir que todos fueron confirmados por el negocio.
- Existen cachés de navegador y estructuras antiguas de localStorage. Pueden contener cambios todavía no sincronizados; se deben reconciliar con la nube, no elegir simplemente el archivo más reciente.
- El esquema contempla productos, familias, listas, clientes, consignaciones, ventas, gastos y saldos. No se ha leído el contenido real de Firestore, comprobado sus reglas activas ni contado sus registros durante este plan.
- El ROADMAP menciona Firebase Authentication, pero el código inspeccionado inicializa App/Firestore y no acredita un inicio de sesión Firebase desplegado. Verificarlo antes de decidir conservar identidades.
- El código instalado de Odoo contiene JSON-2 en `addons/rpc/controllers/json2.py`, con autenticación bearer. Su presencia se verificó en esta instalación Community; falta la prueba autenticada con una cuenta limitada. La nota comercial de los planes alojados en la [documentación de Odoo](https://www.odoo.com/documentation/19.0/developer/reference/external_api.html) no se interpreta como un bloqueo demostrado de esta instalación propia.
- La B1 física, firmware, conexión USB/Bluetooth, tamaños de rollo y compatibilidad por equipo todavía no fueron probados. No se presupone compatibilidad por el nombre comercial solamente.

## 3. Arquitectura mínima y acceso

Mantener el cliente en JavaScript y las reglas comerciales en Odoo. Un complemento pequeño, propuesto como `marjav_bridge`, expondría únicamente las operaciones de MarJav Pro que requieran validación adicional, utilizando ORM, ACL y reglas de registros. No exponer un método genérico para ejecutar operaciones como administrador.

Para el MVP se recomienda servir la interfaz y su backend bajo un mismo origen HTTPS y utilizar los usuarios de Odoo existentes. Los scripts privados de migración pueden usar JSON-2 con una clave limitada guardada fuera del repositorio y del navegador. No poner claves de administrador ni credenciales de servicio Firebase en JavaScript.

Si se comprueba que Firebase Auth ya identifica usuarios reales y conviene conservarlo, evaluar un enlace explícito UID → usuario/empresa/rol Odoo, con verificación de token en servidor. La identidad verificada no sustituye las autorizaciones de Odoo. [Verificación oficial de tokens](https://firebase.google.com/docs/auth/admin/verify-id-tokens).

Una web pública HTTPS no debe depender directamente del Odoo actual en HTTP privado: resolver origen, certificados, cookies y acceso a la LAN antes de integrarla. Empezar en la red local; acceso remoto mediante una solución privada acordada. No publicar el puerto 8000 ni PostgreSQL como parte de este plan.

No añadir colas, contenedores ni servidores de OCR permanentes al LG Q7+. La extracción existente de texto y la futura preparación de etiquetas permanecen en el equipo del usuario; no se incorpora OCR de imágenes. Limitar peticiones concurrentes y evitar sondeo continuo; conservar workers=0 y el pool actual de 14 salvo medición que justifique otro cambio.

## 4. Etapas y condiciones de salida

### Etapa 0 — Inventario y respaldo de los datos reales

1. Identificar el despliegue que usa la familia, proyecto Firebase, reglas activas, autenticación y navegadores que operan sin conexión.
2. Respaldar Firestore mediante herramientas autorizadas, conservando tipos, IDs, referencias y timestamps; obtener también las cachés relevantes sin sobrescribirlas. No usar `JSON.stringify` sin un formato que preserve los tipos Firestore.
3. Generar informe privado de conteos, referencias rotas, duplicados, importes, presentaciones y datos faltantes. Conservar hashes y procedencia. No publicar valores comerciales en Git.
4. Restaurar el respaldo en un entorno separado y verificar que es legible. Conservar el respaldo recuperable de Odoo; renovarlo antes de cualquier futura escritura comercial.

La exportación administrada de Firestore requiere facturación/Blaze: comprobar el plan antes de elegirla. Si no corresponde, evaluar una extracción paginada autorizada con SDK, formato tipado y prueba de restauración, sin cambiar el plan de facturación automáticamente. [Documentación oficial](https://firebase.google.com/docs/firestore/manage-data/export-import).

**Salida:** inventario y respaldo recuperable de cada origen, sin migraciones en producción.

### Etapa 1 — Correspondencia del catálogo y ensayo de migración

| Origen | Destino propuesto | Regla de migración |
|---|---|---|
| `productos`, `familias` | Categorías y productos a granel | Revisar cuáles son reales, unidad del costo y duplicados |
| Columnas de `listas`, `pres_manuales` | Presentaciones terminadas, productos/variantes y cantidades | Distinguir la misma presentación usada en varias listas; no crear un producto por celda |
| `listas`, `precios_manuales` | Listas y reglas de precios | Conservar excepciones manuales; validar margen, redondeo y envases con resultados actuales |
| `clientes` | Contactos reales | Mantener identidad y separar comercio consignatario de venta convencional |
| `stock_consignacion`, `conteos_pendientes` | Propuesta de existencias por comercio y conciliación | Validar significado de `cant`/`pV`; no convertir stock enviado en ventas |
| `historial_consignacion`, `ventas` | Archivo histórico; luego importación selectiva | Evitar duplicar cobros, liquidaciones, salidas e ingresos |
| `gastos`, saldos iniciales | Archivo y conciliación financiera pendiente | No generar asientos ni configuración fiscal automáticamente |

Crear correspondencias estables entre ID legado y registro Odoo, usando identificadores externos cuando alcancen. No depender del nombre del producto. Conservar el origen y una versión/hash de cada registro migrado.

Ensayar primero categorías, catálogo y contactos en una base temporal independiente. Después, listas reales aprobadas. Materia prima y paquete terminado son identidades diferentes; la lista de materiales usa cantidades explícitas y no deduce que un precio corresponde a kg por cercanía numérica.

Historial y apertura son decisiones separadas: si se abre stock/deuda a una fecha de corte, no reproducir además todo el historial con efectos sobre esos mismos saldos. El historial puede conservarse consultable como archivo, sin confirmar pedidos, facturas o movimientos antiguos.

**Salida:** simulación sin escrituras, importación repetible en copia, conteos y precios conciliados, registros dudosos pendientes de revisión. No cargar datos reales en la base operativa con esta tarea de planificación.

### Etapa 2 — Conexión inicial de MarJav Pro

1. Introducir una capa pequeña de acceso a datos, empezando por lectura de catálogo y listas desde Odoo; conservar pantallas y cálculos que ya funcionan mientras se verifican equivalencias.
2. Implementar autenticación y permisos efectivos en servidor. Asegurar que cada usuario vea las empresas y operaciones autorizadas.
3. Sustituir escrituras globales por comandos concretos y versionados: propuesta de precio, aprobación, consulta y preparación de etiqueta. El servidor valida empresa, estado, producto, unidad, importe y autorización.
4. Cada comando lleva un identificador idempotente. La deduplicación y el cambio se confirman en una misma transacción; una respuesta perdida permite consultar el resultado antes de reintentar.
5. Mostrar estados diferenciados: borrador local, pendiente de envío, confirmado por Odoo y rechazado/conflicto. Si Odoo no está disponible, conservar propuestas; no mostrar existencias, ventas o impresiones como confirmadas.

**Salida:** catálogo real consultable y un comando limitado validado en copia, sin dobles escrituras Firebase/Odoo.

### Etapa 3 — Lector de proveedores conectado

Conservar sin cambios la selección de archivo, extracción PDF.js, parser, heurísticas y pantalla de revisión actuales. Las adaptaciones de persistencia se harán fuera del lector; no se agregarán dependencias de OCR ni reconocimiento de imágenes.

Flujo acordado: PDF con texto → lector actual → candidatos → revisión → aprobación → aplicación auditada. Si un PDF no contiene texto, se conserva la respuesta y alternativa manual existentes.

El complemento propuesto `marjav_supplier_import` conservaría documento/hash, propuestas por línea, correspondencias, decisiones y valores anteriores/nuevos. Una lista de precios de proveedor actualiza primero `product.supplierinfo` cuando esté aprobada. Cambiar costo de inventario, recalcular precios de venta o generar una compra son decisiones distintas y requieren acciones explícitas.

La confirmación debe detectar si alguien cambió el precio mientras se revisaba. Documento + proveedor + versión/hash y estados por línea permiten repetir solicitudes sin aplicar cambios dos veces. No usar solo el hash para impedir revisiones legítimas de un documento ya conocido.

**Salida:** lectura existente conservada, presentaciones ambiguas bloqueadas y ninguna escritura antes de aprobar.

### Etapa 4 — Etiquetas en Android, Windows y Linux

Separar tres responsabilidades: contenido aprobado por Odoo, imagen/plantilla versionada y transporte hacia la impresora. La etiqueta toma producto/presentación, peso neto, SKU/código autorizado y, cuando corresponda, lote y vencimiento de Odoo. No genera GTIN ni completa información alimentaria o fiscal desconocida.

| Equipo solicitado | Primera alternativa a probar | Alternativa si falla |
|---|---|---|
| Android | Chrome HTTPS + Web Bluetooth, si la B1 expone un transporte compatible | Conector Android dedicado; evaluar primero flujo manual con app oficial y archivos admitidos |
| Windows | Chrome/Edge HTTPS + Web Bluetooth, validado con esa B1 | Agente local mínimo mediante USB o Bluetooth nativo, según interfaz/driver real |
| Linux | Probar Web Bluetooth con navegador/adaptador disponible | Agente local mínimo usando BlueZ o USB, según soporte físico confirmado |

Web Bluetooth requiere contexto seguro, selección iniciada por el usuario y soporte de plataforma; Linux puede requerir opciones experimentales. No suponer que BLE, Bluetooth clásico y USB son intercambiables. [Documentación de Chrome](https://developer.chrome.com/docs/capabilities/bluetooth).

Hay un [proyecto comunitario de Web Bluetooth](https://github.com/iscarelli/niimbot-web-bluetooth) cuyo autor declara pruebas con B1 y licencia MIT. Es un candidato para una prueba aislada, no un SDK oficial ni una compatibilidad demostrada con esta unidad. Antes de incorporarlo: revisar código, licencia y dependencias, fijar revisión y probar firmware, papel, resolución y errores. No instalarlo todavía.

Un mismo formato de trabajo debe servir a los tres equipos. Empezar con un único trabajo en curso por impresora, selección explícita del equipo y bloqueo con vencimiento para evitar que dos clientes impriman la misma solicitud. Un agente de PC, si resulta necesario, escucha solo localmente y acepta trabajos autenticados del origen permitido; no abre un servicio público.

Estados mínimos: preparado, enviado, confirmado por dispositivo cuando exista esa señal, resultado desconocido, fallido y reimpresión autorizada. Una desconexión después del envío no autoriza a reimprimir automáticamente: registrar incertidumbre y pedir comprobación física. La confirmación de transporte no demuestra que la etiqueta salió bien.

Probar tamaño real del rollo, orientación, márgenes, acentos, contraste, peso, lote y legibilidad del código. La etiqueta de prueba debe identificarse como prueba, sin datos comerciales ficticios persistidos. Conservar registro de quién imprimió, versión de contenido, cantidad y motivo de reimpresión. Un eventual `marjav_labels` se justifica solo si ese registro no puede resolverse con una extensión menor.

**Salida:** impresión física y recuperación de errores probadas por separado en Android, Windows y Linux. No declarar terminada la integración con una sola plataforma o un PDF generado.

### Etapa 5 — Consignaciones y corte operativo

Antes de migrar existencias pendientes y liquidaciones, implementar o validar el flujo documentado en [business-model.md](business-model.md). `marjav_consignment` sigue siendo una propuesta: envío inicial interno, liquidación por venta declarada y devolución/reposición diferenciadas.

Elegir fecha de corte, impedir nuevas escrituras del dominio migrado desde clientes viejos, reconciliar cambios offline y tomar una exportación final. Migrar únicamente el lote aprobado; comparar IDs, cantidades, importes y saldos por comercio. Retirar `saveDB()`/normalización automática para esos dominios en la interfaz conectada y aplicar restricciones efectivas al origen legado.

No cortar la operación de consignaciones mientras el nuevo flujo no pueda representarla correctamente. Se puede transferir primero catálogo/lector/etiquetas, manteniendo consignaciones antiguas en su sistema hasta su propio corte claramente delimitado.

**Salida:** Odoo acepta las escrituras del dominio transferido, el histórico permanece recuperable y no hay dos sistemas actualizando la misma entidad.

## 5. Pruebas obligatorias antes de cada implementación

Escribir y ejecutar primero la regresión del comportamiento que se cambia. Pruebas con operaciones comerciales solo en base temporal y Firebase de prueba/emulador. Ningún producto, pedido o movimiento ficticio en producción.

| Área | Casos de aceptación |
|---|---|
| Migración | Segunda ejecución sin duplicados; IDs y decimales conservados; referencias válidas; caché atrasada no sobrescribe datos; catálogo incluido no se importa como confirmado |
| Presentaciones | 100 g, 500 g, kg, bolsa por unidades y columnas vacías; costo por bolsa distinto de costo por kg; misma presentación en varias listas |
| Lector | PDF con texto y casos ya soportados, columnas ambiguas, producto no encontrado; rechazo y aprobación parcial; documento repetido |
| Concurrencia | Precio cambiado durante revisión; doble clic; timeout después de confirmar; recuperación por ID de solicitud |
| Permisos | Accesos permitidos/denegados por rol y empresa; token vencido; claves ausentes del cliente y repositorio |
| Impresión | Prueba física Android/Windows/Linux; impresora apagada, sin papel, desconexión, dos clientes y reimpresión auditada |
| Consignación | Enviar no vende; vender liquida solo lo declarado; devolver no compra; reposición y cobro no duplican ingresos |
| Rendimiento | RAM, latencia y conexiones con uso representativo; incluir la regresión existente del manifiesto; ningún aumento de workers sin medición |

## 6. Recuperación y entregas

Cada etapa tiene una copia temporal, informe de diferencias y versión anterior de interfaz disponible. Antes del corte, basta desactivar la función nueva y conservar el origen. Después de aceptar operaciones nuevas en Odoo, no restaurar automáticamente una copia antigua ni reactivar escritores Firebase: pausar escrituras, respaldar ambos estados y conciliar lo ocurrido desde el corte.

Entregas propuestas, en orden: inventario/respaldo → mapeo y simulación de migración → catálogo Odoo en MarJav Pro → lector con aprobación auditada → impresión validada en tres plataformas → consignaciones y corte por dominio. La prueba de hardware de impresión puede adelantarse sin escribir datos operativos.

Pendientes para comenzar la implementación: acceso autorizado de lectura a Firebase y sus reglas, identificación del despliegue vigente, muestras privadas de documentos y acceso físico a B1/rollos/equipos. Decidir histórico frente a apertura de saldos y política de costos antes de cargar operaciones. La estimación de esfuerzo se realiza después del inventario y la prueba física, sin prometer compatibilidad aún no comprobada.

Al redactar este plan no se modificaron Odoo, Firebase, datos comerciales ni configuración de impresoras.
