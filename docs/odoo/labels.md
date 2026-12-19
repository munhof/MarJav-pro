# Etiquetas NIIMBOT B1 en Odoo

Complemento propio `marjav_labels` 19.0.1.3.0, Odoo 19 Community, LGPL-3. Utiliza los productos y pedidos nativos de Odoo. Se opera directamente en **http://192.168.50.38:8000/odoo**. Odoo permanece en el celular y la PC Linux aporta su Bluetooth mediante un enlace privado. El lector PDF de MarJav Pro y sus escrituras a Firebase se conservan. El formato reproduce la referencia: logo junto al nombre, vencimiento y EAN-13 agrupado.

## Uso

1. En **Inventario → Productos**, seleccionar productos y abrir **Acciones → Etiquetas NIIMBOT B1**. También admite variantes.
2. Para un pedido de Odoo, abrir **Ventas → Pedido → Etiquetas NIIMBOT**; desde la lista se pueden seleccionar varios pedidos de una misma empresa.
3. Revisar las cantidades de etiquetas. Las cantidades enteras por unidad se convierten a la unidad del producto; los productos por peso y las cantidades fraccionarias requieren indicar manualmente el número de etiquetas. No se interpreta un kg como un paquete.
4. Si falta un código, escribir un **EAN-13 aportado y válido** en «Asignar EAN-13 si falta». Preparar verifica el dígito de control y la unicidad; no genera ni corrige números, ni reemplaza otro código existente.
5. Elegir dos etiquetas de 22 × 20 mm por fila del rollo 50 × 20 mm, o una de ancho completo. La separación central inicial es 2 mm y se puede ajustar antes de preparar.
6. Ingresar un **vencimiento real común**, o el vencimiento específico en cada línea. La fecha de una línea reemplaza la común. Sin fecha no se permite preparar; no se calcula ni se copia desde el día de embolsado.
7. Revisar la vista previa y pulsar **Preparar etiquetas** desde **http://192.168.50.38:8000/odoo**. En la pantalla elegir **Conectar B1 en la PC** y luego **Imprimir todo desde Odoo**. Conectar solo consulta el modelo; no imprime. La PC de impresión debe estar encendida y con sesión iniciada. El ZIP alternativo contiene todas las filas como PNG para impresión manual.

El diseño nuevo muestra **logo y nombre → vencimiento → EAN-13**, con el primer dígito separado, dos grupos de seis dígitos y barras de guarda extendidas. El nombre sale del producto existente; no se cambia el catálogo para imitar el texto de la fotografía. No se inventan presentación, precio, lote ni vencimiento. Una cantidad impar deja vacía la segunda celda de la última fila. El envío incluye todas las filas; la pantalla muestra hasta diez.

El contenido se congela al preparar. Una desconexión deja un resultado desconocido, sin reintento automático. Verificar el papel y crear explícitamente una reimpresión desde el trabajo. Si el navegador quedó cerrado durante el envío, «Marcar resultado desconocido» permite registrar esa comprobación antes de reimprimir. Usar una sola sesión/equipo para cada impresora; no se implementa una cola compartida entre dispositivos.

## Editor dentro de Odoo

En un trabajo en preparación se puede:

- Reemplazar o quitar el logo. Empieza con el logo de la empresa y se adapta conservando su proporción; al quitarlo se usa el texto MarJav. Elegir PNG o JPG y preferir un diseño simple para la impresión térmica en blanco y negro.
- Ajustar el ancho máximo y alto del logo, tamaño del nombre y de la fecha, alto de barras y espacio vertical, en milímetros. Los nombres largos requieren revisar el ajuste en la vista previa.
- Mostrar u ocultar los dígitos debajo del código.
- Ver la primera fila actualizada al cambiar los campos. La vista previa no prepara trabajos, asigna códigos ni modifica productos. Cuando todavía falta confirmar una cantidad por peso, muestra una celda orientativa de ese producto; el envío sigue exigiendo cantidades confirmadas.

El vencimiento comienza vacío. La vista previa muestra guiones hasta completarlo; no se imprimen esos guiones porque preparar exige una fecha. Se presenta como `venc DD/MM/AA`. Estas fechas pertenecen al trabajo de etiquetas: no crean ni actualizan lotes o fechas de inventario.

**Guardar diseño predeterminado**, disponible a administradores, conserva logo, tamaños, espaciado, opción de dígitos, número de columnas y separación central mediante `ir.default`. No conserva el vencimiento: cada trabajo nuevo requiere confirmarlo.

Después de preparar, el diseño completo, logo y fecha quedan congelados. **Crear reimpresión** conserva exactamente ese contenido. Para cambiar el diseño o la fecha, usar **Copiar para editar diseño**; esto crea un trabajo nuevo en preparación sin imprimirlo. No se permite esa copia mientras un envío siga en curso.

Los trabajos preparados con versiones anteriores mantienen su diseño y fecha originales, incluso los de impresión/embolsado de 19.0.1.1.0. Su instantánea no se convierte al formato nuevo. Para aplicar la referencia a un trabajo anterior, usar **Copiar para editar diseño** y completar vencimientos. El editor valida que los elementos quepan en los 20 mm de alto; si no, reducir tamaños o separación.

## Conexión desde Android, Windows y Linux

### Servicio del celular con Bluetooth de la PC Linux

Esta PC tiene la B1 registrada como dispositivo Bluetooth serie (RFCOMM). El conector local utiliza el SDK comunitario MIT `niimprint`, con un adaptador para B1, y abre el canal serie directamente. Se comprobó la conexión real y la respuesta de modelo 4096, sin enviar comandos de impresión.

Los servicios de usuario `marjav-niimbot-local.service` y `marjav-niimbot-tunnel.service` arrancan al iniciar sesión en la PC. Abrir **MarJav Odoo + NIIMBOT** desde el menú de aplicaciones o **http://192.168.50.38:8000/odoo**. Iniciar sesión normalmente y preparar el trabajo; en la pantalla seleccionar la B1 de la PC, conectar y decidir cuándo imprimir. La impresora debe estar encendida, cerca de esa PC y libre de otras apps. No es necesario conectarla desde el botón genérico de los ajustes Bluetooth de Linux.

El conector escucha solo en `127.0.0.1:8765` de la PC. Un túnel SSH inverso publica exclusivamente `127.0.0.1:8767` en el celular y lo enlaza con ese conector. Los controles autenticados de Odoo atienden `/marjav-local/status` y las acciones de conexión, impresión y progreso; el navegador llama únicamente al origen de Odoo. No necesita Web Bluetooth, permisos de acceso a localhost ni un cambio de dirección. El token privado del conector no llega al navegador y los POST de Odoo exigen CSRF. Los usuarios anónimos y portal no pueden controlar la impresora; para imprimir también se comprueba el acceso al trabajo y su empresa.

Los envíos se aceptan en segundo plano en la PC y Odoo consulta el progreso, evitando mantener una petición o transacción abierta durante toda la impresión. Conectar no inicia un trabajo. Un registro privado impide reenviar el mismo trabajo incluso tras reiniciar el conector; las reimpresiones se crean en Odoo. No se almacena la cookie Odoo en ese registro. La cookie se envía a la PC únicamente para recuperar las imágenes autorizadas de un envío solicitado, no al consultar progreso o conectar.

```sh
systemctl --user status marjav-niimbot-local.service marjav-niimbot-tunnel.service
systemctl --user restart marjav-niimbot-local.service marjav-niimbot-tunnel.service
# Detener y quitar el arranque automático si se desea retirar el conector:
systemctl --user disable --now marjav-niimbot-tunnel.service marjav-niimbot-local.service
```

Fuente: [`tools/niimbot_local`](../../tools/niimbot_local/bridge.py) y [`relay.py`](../../odoo_addons/marjav_labels/relay.py). Las unidades están en `~/.config/systemd/user/`. Registro privado de trabajos: `~/.local/state/marjav-niimbot/jobs.json`; no borrarlo para forzar una repetición sin comprobar el papel. Se reutiliza el SSH ya instalado del celular, sin abrir puertos nuevos a la LAN ni cambiar PostgreSQL, workers o cron. Los parámetros técnicos `marjav_labels.relay_port` y `marjav_labels.print_service_port` permiten puertos alternativos de loopback para ensayos; producción usa los valores predeterminados 8767 y 8765.

El proxy anterior en `localhost:8765` permanece como alternativa compatible y mantiene la dirección canónica de Odoo, pero no es necesario para el uso normal. Su límite de espera es 180 segundos porque se observó una carga inicial de traducciones superior a 90 segundos. El acceso operativo y el acceso del menú de aplicaciones apuntan ahora al servicio del celular. Si la PC se apaga o pierde el enlace, Odoo sigue disponible y avisa que la estación de impresión está desconectada; no se reenvían etiquetas automáticamente.

### Alternativa BLE en navegadores compatibles

Web Bluetooth comunica BLE; no abre el perfil serie RFCOMM. La alternativa existente sigue disponible para transportes compatibles. Requiere un contexto seguro y navegador compatible. La URL de red `http://192.168.50.38:8000` permite revisar y descargar; para BLE utilizar HTTPS o un túnel local:

```sh
ssh -N -L 8800:127.0.0.1:8000 -p 8022 u0_a219@192.168.50.38
```

Mantener el túnel abierto y acceder a **http://localhost:8800**, iniciando sesión normalmente. Funciona como acceso local desde Windows/Linux con OpenSSH; desde otro Android puede usarse un cliente SSH con reenvío local, por ejemplo Termux. En el propio teléfono servidor basta **http://localhost:8000**. La impresora debe estar encendida y próxima al dispositivo donde corre el navegador.

Usar Chrome/Edge con Web Bluetooth disponible para esta alternativa. En Linux puede requerirse `chrome://flags/#experimental-web-platform-features`, según la [documentación de Chrome](https://developer.chrome.com/docs/capabilities/bluetooth); esto no convierte un dispositivo serie en BLE. La disponibilidad depende del adaptador, transporte y navegador. No se desactiva la seguridad del navegador. El modo recomendado por el servicio del celular no usa Web Bluetooth: otros clientes de Odoo pueden enviar a la estación Linux, que debe permanecer encendida. El controlador Bluetooth se verificó en Linux; no se instala ni declara probado un controlador nativo Windows/Android. No se implementa USB.

## Tamaño y lectura

El cabezal B1 se prepara para 384 × 160 puntos, 203 dpi, centrado sobre el rollo de 50 × 20 mm; el ancho imprimible considerado es 48 mm. La geometría elegida por el usuario es de dos celdas de 22 mm. La separación y alineación deben comprobarse con el rollo real.

**EAN-13 completo requiere al menos 29,83 mm de ancho según GS1**. Por eso la modalidad de 22 mm es compacta y queda por debajo de ese mínimo; debe ensayarse con el lector del destinatario. La opción de ancho completo permite barras más anchas, pero no certifica la calidad de impresión. Véase [GS1: EAN-13](https://www.gs1ie.org/standards/data-carriers/barcodes/ean-13/).

No se asigna una licencia GS1 ni se declara oficial un GTIN por superar su checksum. Los códigos proporcionados en Excel se conservan exactamente; la legitimidad comercial y aceptación por terceros requieren validación del negocio.

## Excel y conservación de datos

Administración: **Etiquetas NIIMBOT → Importar Excel**. Encabezados esperados: `Producto` y `Código EAN-13`. La revisión muestra coincidencias, ambigüedades y conflictos antes de aplicar. No crea productos y no reemplaza códigos distintos. El hash del archivo evita repetir la importación; el origen y las asociaciones aplicadas quedan auditados.

El archivo aportado contiene 28 filas válidas, sin códigos repetidos. La duplicidad de «Granola Coco y Miel» se resuelve por autorización del usuario asignando al registro más antiguo por fecha de creación e ID. Ambos productos se conservan; el otro queda sin código. No se cargan pedidos, stock ni transacciones de prueba en producción.

Los productos migrados siguen pendientes de presentaciones y tarifas, con `sale_ok=False`. Imprimir sus etiquetas no habilita su venta ni transforma materia prima por kg en un producto terminado.

## Procedencia y mantenimiento

Driver de terceros MIT: [iscarelli/niimbot-web-bluetooth](https://github.com/iscarelli/niimbot-web-bluetooth), revisión `50801f40bc91a5bde782451c0e45b7e4e826f729`, vendorizada con su licencia y sin dependencias adicionales. No es un SDK oficial. El perfil comprueba modelo B1, ID 4096, y rechaza B1 Pro. No utiliza servicios de impresión en la nube.

Conector Python: [AndBondStyle/niimprint](https://github.com/AndBondStyle/niimprint), revisión `35c41a705cbc25ded388f1d562f184bf8994080e`, MIT. No es un SDK oficial. Se conservan sus archivos y licencia, con un adaptador propio para recepción parcial, tiempos de espera, comandos B1 y confirmaciones. El paquete declara Python ~3.11; no se fuerza su instalación con Poetry. La fuente vendorizada se verificó con Python 3.14, Pillow y pyserial ya disponibles en esta PC.

Pruebas ORM/HTTP se ejecutan exclusivamente en una copia neutralizada de la base, con fixtures revertidos. La prueba física está pendiente del usuario; las verificaciones de software no acreditan impresión ni lectura reales.

### Recuperación

Antes de 19.0.1.2.0 se restauró el respaldo `labels-20261110T225534Z/standard-20261111T001623Z/backup/` bajo el directorio privado de intervención. Después de la pausa se renovó en un subdirectorio `predeploy-*`, indicado por `current-predeploy` dentro del mismo directorio. Ambos incluyen base, filestore, configuración, código y hashes. El despliegue exige verificar la restauración más reciente antes de modificar módulos.

Antes de 19.0.1.3.0 se renovó y restauró el respaldo en `predeploy-20261111T025956Z/backup/` de ese directorio. Incluye el complemento 19.0.1.2.0 y los datos actuales, con los 102 productos y 28 códigos. La copia de ensayo `marjav_prestandard_20261111030008` permanece neutralizada y no se expone por el servicio operativo. El enlace privado de producción se puede detener sin desinstalar Odoo ni alterar datos.

Antes de incorporar el editor 19.0.1.1.0 se tomó otro respaldo completo en `labels-20261110T225534Z/editor-20261110T232329Z/backup/`, relativo al directorio privado de intervención del teléfono. Incluye también el código de complementos. Se restauró y verificó con los 96 productos, 28 códigos y 13 adjuntos referenciados. La copia restaurada utilizada para ensayos quedó neutralizada y su servidor temporal se detuvo al terminar.

El respaldo previo está en el teléfono, bajo el directorio privado apuntado por `~/.local/share/marjav-erp-setup/current-run`, subdirectorio `labels-20261110T225534Z/backup/`. Incluye dump personalizado, filestore, configuración, hashes y verificación de restauración. Su copia separada `marjav_labels_backup_20261110t2300` verificó 13 adjuntos, 96 productos y ningún pedido.

Para recuperar, detener Odoo, preservar el estado actual y restaurar primero en una base nueva con su filestore homónimo. Verificar hashes, adjuntos y datos antes de cambiar el servicio. Mantener SMTP y cron neutralizados en la copia de ensayo. El respaldo anterior al complemento no contiene sus modelos: debe recuperarse con el código/configuración compatibles, conservando `marjav_bridge`; no desinstalar módulos ni borrar productos para simular una reversión.
