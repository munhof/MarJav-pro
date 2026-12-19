# marJav Pro

Sistema integral de gestión comercial para **MarJav**, compuesto por una aplicación web progresiva (PWA) y su integración con **Odoo 19 Community** como ERP y fuente de verdad en PostgreSQL.

---

## Funcionalidades principales

### Aplicación operativa (PWA)
- **Módulo 1 — Listas y Proveedor** ([modulo1-listas.js](modulo1-listas.js), [modulo1-importar-precios.js](modulo1-importar-precios.js)):
  - Gestión de productos (por kg o unidad), familias, combos/ofertas y listas de precios personalizadas (ocultar productos/celdas, envases y márgenes).
  - Actualizador semanal de precios desde PDFs de proveedores (extracción de texto con PDF.js, revisión humana de coincidencias, vista de impacto en listas y alertas de margen antes de aplicar).
- **Módulo 2 — Consignaciones** ([index.html](index.html)):
  - Control de comercios (ordenados por última visita), stock consignado por cliente, reposiciones, devoluciones, liquidaciones e historial de visitas.
- **Módulo 3 — Ventas** ([index.html](index.html)):
  - Armado de pedidos/remitos, registro de pagos, ajustes y seguimiento de estado.
- **Módulo 4 — Finanzas** ([modulo4-gastos.js](modulo4-gastos.js)):
  - Caja en efectivo y cuenta, saldo inicial, registro de gastos/movimientos, cálculo de costos/márgenes y exportación a PDF.

### Integración con Odoo 19 Community
- **Puente y operación PWA (`marjav_bridge` 19.0.2.0.0)** ([odoo_addons/marjav_bridge/](odoo_addons/marjav_bridge/__manifest__.py)):
  - Modelos ORM propios para listas, precios/presentaciones manuales, stock consignado, conteos pendientes, ventas, historial de consignación, gastos y configuración de caja, vinculados con `product.template`, `product.category`, `res.partner` y `product.pricelist`.
  - Carga y migración idempotente desde respaldos de Firebase (`marjav.migration.batch`) sin crear duplicados.
  - Hosting autenticado de la PWA en `/marjav/app/` y API transaccional `GET` / `POST /marjav/api/state` protegida por sesión Odoo y CSRF.
  - Endpoint de catálogo paginado `GET /marjav/api/catalog`.
- **Etiquetas NIIMBOT B1 (`marjav_labels` 19.0.1.3.0)** ([odoo_addons/marjav_labels/](odoo_addons/marjav_labels/__manifest__.py)):
  - Generación de etiquetas de 50 × 20 mm (dos celdas de 22 × 20 mm o ancho completo) desde Productos o Pedidos de Venta, con editor visual, vencimiento obligatorio, validación EAN-13, importador Excel y envío por Bluetooth desde una estación Linux vía túnel SSH inverso ([tools/niimbot_local/bridge.py](tools/niimbot_local/bridge.py)).

---

## Arquitectura e integraciones

1. **Servidor ERP (LG Q7+ con Android 8.1 + Termux + PRoot Debian 12):**
   - **PostgreSQL 18.6** corre nativamente en Termux (`127.0.0.1:5432`).
   - **Odoo 19 Community** corre dentro del contenedor PRoot `odoo-eval` (`http://192.168.50.38:8000`).
   - **Supervisión y autorecuperación:** `runsvdir` gestiona `sshd`, `odoo-postgresql`, `odoo` y `odoo-watchdog`; `Termux:Boot` (`~/.termux/boot/20-odoo-services`) arranca los servicios automáticamente tras cada reinicio.
2. **PWA conectada a Odoo (`/marjav/app/`):**
   - Cuando se accede desde `/marjav/app/` (o con `?backend=odoo`), `index.html` lee y guarda el estado completo en PostgreSQL mediante `/marjav/api/state`, manteniendo respaldo local en `localStorage` ante cortes momentáneos de red.
   - Si se abre fuera de Odoo como archivo estático, conserva compatibilidad con Firestore como modo legado/respaldo.
3. **Estación de impresión Bluetooth (PC Linux):**
   - Conecta la impresora térmica NIIMBOT B1 por RFCOMM y se enlaza con Odoo mediante un túnel SSH inverso (`deploy/systemd/`).

---

## Pasos de instalación, migración y uso

### 1. Desarrollo local (PWA estática)
No hay paso de compilación:

```sh
python3 -m http.server 8000
```

Abrir `http://localhost:8000/` en el navegador.

### 2. Pruebas automatizadas locales

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'
```

### 3. Actualizar módulos y migrar respaldo de Firebase a Odoo
1. Exportar el documento de Firebase a una ruta privada (fuera del repositorio) y generar el lote de revisión:
   ```sh
   python3 scripts/odoo/migration.py /ruta/privada/firestore-principal.typed.json --output /ruta/privada/revision
   ```
2. Respaldar la base `odoo` y el directorio del módulo con Odoo detenido (`sv -w 40 down "$PREFIX/var/service/odoo"` y `pg_dump -U odoo_admin -Fc`).
3. Copiar `odoo_addons/marjav_bridge` a `/opt/marjav-addons/marjav_bridge` en PRoot y ejecutar `--update=marjav_bridge --stop-after-init`.
4. Aplicar el lote completo desde `odoo-bin shell` con `env['marjav.migration.batch'].load_bundle(bundle)` y `batch.action_apply_full_state(...)`.
5. Levantar Odoo (`sv -w 30 up "$PREFIX/var/service/odoo"`) y operar desde `http://192.168.50.38:8000/marjav/app/`.

La guía paso a paso de sincronización y autorecuperación está en [docs/odoo/pwa-sync-and-recovery.md](docs/odoo/pwa-sync-and-recovery.md).

---

## Mantenimiento y recuperación

### En el celular LG Q7+ (por SSH en el puerto `8022`)
- **Ver estado de servicios:**
  ```sh
  sv status "$PREFIX/var/service/odoo" "$PREFIX/var/service/odoo-postgresql" "$PREFIX/var/service/odoo-watchdog" "$PREFIX/var/service/sshd"
  ```
- **Reiniciar Odoo manualmente:**
  ```sh
  sv -w 40 restart "$PREFIX/var/service/odoo"
  ```
- **Revisar logs de arranque y watchdog:**
  - Arranque tras reinicio: `~/.local/state/odoo/boot.log`
  - Watchdog HTTP: `~/.local/state/odoo/watchdog-log/current`
- **Verificar optimización de batería en Android:** mantener **Termux** y **Termux:Boot** sin optimización de batería en los ajustes de Android para evitar que el sistema detenga los servicios en segundo plano.

### Reglas de mantenimiento del repositorio
- **No subir secretos ni datos comerciales reales a Git:** credenciales, dumps, archivos Excel de códigos y exportaciones de Firebase deben permanecer en rutas privadas fuera del repo.
- **Sincronizar archivos PWA con `marjav_bridge`:** si se editan `index.html`, `modulo*.js`, `sw.js` o `manifest.json`, copiarlos a `odoo_addons/marjav_bridge/static/app/` y actualizar `CACHE_NAME` en [sw.js](sw.js) cuando corresponda.

---

## Documentación adicional

- [Diagrama de arquitectura](docs/architecture.md)
- [Índice de documentación Odoo](docs/odoo/README.md)
- [Sincronización PWA y autorecuperación del LG Q7+](docs/odoo/pwa-sync-and-recovery.md)
- [Instalación en LG Q7+ / Termux / PRoot](docs/odoo/installation.md)
- [Despliegue portable en Docker (VPS / mini-PC)](deploy/docker/README.md)
- [Guía de réplica y estación Linux](docs/odoo/replication.md)
- [Modelo comercial y evolución](docs/odoo/business-model.md)
- [Etiquetas NIIMBOT B1](docs/odoo/labels.md)
- [Roadmap de producto](docs/ROADMAP.md)
