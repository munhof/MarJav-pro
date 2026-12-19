# SDK revisado

`niimprint`, https://github.com/AndBondStyle/niimprint, revisión
`35c41a705cbc25ded388f1d562f184bf8994080e`, licencia MIT conservada.
Se incluyen sin cambios `packet.py`, `printer.py` y `__init__.py`.

Es un proyecto comunitario, no un SDK oficial del fabricante. El paquete original
declara Python ~3.11; no se instala su paquete/Poetry. El código vendorizado y el
adaptador se verifican con el Python 3.14 de esta PC, Pillow y pyserial ya presentes.

El adaptador añade límites de espera, recepción de tramas parciales sin bloqueo,
identificación B1, comandos B1 de inicio/dimensiones y confirmación por fila. No usa
el método genérico de impresión con reintentos ilimitados del SDK. Conectar consulta
el modelo y no ejecuta comandos de impresión. El controlador web anterior se conserva.
