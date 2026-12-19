# Replicar MarJav

Esta guía distingue desplegar los complementos sobre Odoo 19 de restaurar los
 datos privados del comercio. No es una imagen de Android ni un instalador completo
 del teléfono desde fábrica. La instalación existente se conserva.

## Componentes y requisitos

| Componente | Referencia verificada |
|---|---|
| ERP | Odoo Community 19, revisión `aa121b1711e26846ec914341f4a610cf30b64422` |
| Teléfono | LG Q7+, Android 8.1, ARMv7; Debian 12 armhf en PRoot `odoo-eval` |
| Persistencia | PostgreSQL 18.6 de Termux; DB `odoo`; filestore de `/var/lib/odoo` |
| Módulos propios | `marjav_bridge` 19.0.1.0.0; `marjav_labels` 19.0.1.3.0 |
| Estación Bluetooth | Linux, BlueZ/bluetoothctl, adaptador RFCOMM, OpenSSH y systemd de usuario |
| Python estación | 3.14; Pillow 13.0.0 y pyserial 3.5 |
| SDK | niimprint comunitario MIT incluido en `tools/niimbot_local/vendor`, revisión fijada en su README |
| Impresora | NIIMBOT B1, modelo 4096; B1 Pro y USB no verificados |

Las dependencias oficiales de Odoo se declaran en los manifiestos. Consultar
[installation.md](installation.md) para aplicaciones, revisión y parámetros.
En otro sistema se debe preparar Odoo siguiendo los requisitos de esa revisión,
con un usuario de servicio, base, configuración, addons_path y filestore propios.
La receta de Termux depende de las rutas y supervisión allí documentadas; no ejecutar
los scripts históricos con otros nombres sin revisar sus precondiciones.

## Instalar los complementos

1. Respaldar base, filestore, configuración y addons de manera consistente, con
   Odoo detenido para impedir escrituras. Mantener el respaldo fuera del repo,
   calcular SHA-256 y probar restauración en otra base con correo/cron neutralizados.
2. Copiar `odoo_addons/marjav_bridge` y `odoo_addons/marjav_labels` a un directorio
   de addons accesible al usuario Odoo. Incorporarlo a `addons_path` conservando
   los directorios oficiales. En el teléfono es `/opt/marjav-addons`.
3. Ensayar en la copia: instalar los módulos faltantes con `--init`; actualizar
   módulos ya instalados con `--update`. Nunca actualizar todos indiscriminadamente.
   Ejemplo dentro del entorno Odoo, reemplazando CONFIG y BASE por rutas reales:

   ```sh
   python3 /opt/odoo/odoo-bin -c CONFIG -d BASE \
     --init=marjav_bridge,marjav_labels --without-demo=True \
     --stop-after-init --no-http --max-cron-threads=0 --pidfile=
   ```

4. Aplicar la configuración mediante ORM/interfaz siguiendo `configuration.md`.
   `scripts/odoo/configure_setup.py` y los instaladores son evidencia ejecutable
   de la intervención original: requieren baseline, respaldo y nombres concretos.
   No son un bootstrap genérico. No reutilizar sus reportes como si fueran de otra base.
5. Verificar en copia antes de repetir en producción con el servicio detenido.
   Reiniciar mediante el supervisor existente y comprobar PostgreSQL y `/odoo`.
   No cambiar versión de Odoo ni restaurar sobre la base existente para instalar módulos.

Una base nueva no recupera productos, usuarios, logos ni trabajos: requieren un
respaldo privado autorizado. La exportación parcial de Firebase documentada en
`integration-progress.md` no es un respaldo completo de Firebase.

## Preparar la estación Linux

Usar una ruta estable para el checkout y un Python compatible. Desde la raíz:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r tools/niimbot_local/requirements.txt
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
```

Instalar BlueZ, OpenSSH y soporte venv según la distribución. Verificar
`bluetoothctl show` (adaptador encendido) y registrar/emparejar la B1 desde los
ajustes Bluetooth. Cerrar otras apps conectadas a la impresora. El botón genérico
“conectar” del escritorio no sustituye la apertura RFCOMM del conector.

Configurar una clave SSH propia y autorizar **solo su clave pública** en Termux.
Comprobar la huella del teléfono durante la primera conexión interactiva; después:

```sh
ssh -F /dev/null -i ~/.ssh/id_ed25519 -o BatchMode=yes -p 8022 USUARIO@IP_CELULAR true
```

No desactivar la verificación de host. El usuario Termux cambia entre instalaciones.

Copiar las dos plantillas de `deploy/systemd/` a
`~/.config/systemd/user/`, quitando `.example`. Sustituir todos los marcadores:

| Marcador | Valor local |
|---|---|
| `@REPO@` | Ruta absoluta del checkout |
| `@PYTHON@` | Ruta absoluta de `.venv/bin/python` |
| `@ODOO_URL@` | URL del ERP, actualmente `http://192.168.50.38:8000` |
| `@SSH_KEY@` | Ruta absoluta de la clave privada local; nunca su contenido |
| `@SSH_PORT@` | Puerto SSH del celular, actualmente 8022 |
| `@SSH_USER@` | Usuario de Termux, actualmente `u0_a219` |
| `@PHONE_HOST@` | IP o nombre del celular |

En la plantilla de túnel la secuencia `@SSH_USER@@@PHONE_HOST@` representa
`usuario@host` después de reemplazar los dos marcadores. Para rutas con espacios,
conservar las comillas de ExecStart; entrecomillar también el ejecutable Python.
Los valores son argumentos de systemd, no comandos de shell. Revisar el archivo
renderizado antes de habilitarlo; no instalar una plantilla sin sustituir.

```sh
systemd-analyze --user verify ~/.config/systemd/user/marjav-niimbot-local.service ~/.config/systemd/user/marjav-niimbot-tunnel.service
systemctl --user daemon-reload
systemctl --user enable --now marjav-niimbot-local.service marjav-niimbot-tunnel.service
systemctl --user status marjav-niimbot-local.service marjav-niimbot-tunnel.service
```

Arrancan al iniciar sesión. La PC debe permanecer encendida y sin suspensión para
imprimir. No se configuró arranque antes del login ni soporte nativo en Windows.
Reservar una IP estable en la LAN o actualizar URL y destino SSH cuando cambie.

El túnel es `127.0.0.1:8767` **del celular** hacia `127.0.0.1:8765` **de la PC**.
No abrir esos puertos a la LAN ni usar GatewayPorts para exponerlos. Odoo usa esos
valores por defecto; parámetros `marjav_labels.relay_port` y
`marjav_labels.print_service_port` solo se cambian si ambos lados se coordinan.
Solo una estación puede ocupar ese puerto inverso a la vez.

## Credenciales y estado privado

| Elemento | Gestión |
|---|---|
| SSH | Clave privada en `~/.ssh`, permiso 600; pública en authorized_keys del celular |
| PostgreSQL/Odoo | Archivo privado `/etc/odoo/odoo.conf`, accesible al usuario de servicio; conservar permisos restrictivos |
| Administrador Odoo | Contraseña personal gestionada desde Odoo; no compartir cuentas para la réplica |
| SMTP Zoho | Usuario y contraseña de aplicación configurados en Odoo; recrear en destino; no poner en ejemplos |
| Firebase | Credenciales de servicio fuera de Git y del navegador; verificar reglas/autenticación por separado |
| Conector | Token efímero generado internamente; no se copia al navegador ni se configura en el repo |
| Registro impresión | `~/.local/state/marjav-niimbot/jobs.json`, privado; conservar para evitar repetición accidental |
| Respaldos | Dump, filestore y configuración fuera del repo, acceso restringido y copia externa protegida |

Una configuración pública de cliente Firebase no reemplaza reglas ni credenciales
administrativas. No se ha realizado aquí una auditoría integral de secretos históricos.
`.gitignore` evita agregar patrones comunes por accidente, pero no protege secretos
ya versionados ni sustituye revisar el diff antes de publicar.

## Comprobación y recuperación

- Ejecutar las pruebas locales indicadas arriba. Ejecutar los tests ORM de los
  complementos únicamente en una base temporal con datos demo deshabilitados.
- Abrir la URL del celular y autenticar un usuario interno autorizado. Preparar
  etiquetas, verificar logo/nombre/vencimiento/código, conectar B1 desde la PC.
- Conectar no imprime. La primera prueba física debe ser manual, con poca cantidad:
  validar alineación, legibilidad y lectura del código de barras. Aún pendiente.
- Reiniciar servicios y verificar persistencia de configuración. En Linux consultar
  `journalctl --user -u marjav-niimbot-local -u marjav-niimbot-tunnel`.
- Si hay resultado incierto, revisar el papel antes de reimprimir; no borrar el
  registro privado para forzar una repetición.
- Recuperar Odoo restaurando dump + filestore + código compatible en otra base,
  verificar antes de cambiar el servicio. No desinstalar módulos para deshacer datos.

El detalle de evidencia, pruebas simuladas y límites está en `verification.md` y
`labels.md`. Los backups comprobados del teléfono no se incluyen en el repositorio.
