# Sincronización PWA ↔ Odoo y autorecuperación en LG Q7+

## 1. Integración de la PWA con Odoo (`marjav_bridge` 19.0.2.0.0)

### Modelo de datos en PostgreSQL
`marjav_bridge` extiende los maestros nativos y agrega modelos propios aislados por empresa (`company_id`):

- **Maestros nativos extendidos:**
  - `product.template`: `marjav_legacy_id`, `marjav_costo_real`, `marjav_costo_pwa`, `marjav_has_costo_real`, `marjav_es_unidad`.
  - `res.partner`: `marjav_legacy_id`, `marjav_zona`, `marjav_deuda`, `marjav_ultima_visita`, `marjav_ocultos_json`.
- **Modelos operativos MarJav (`marjav.*`):**
  - `marjav.pricelist` (enlazado a `product.pricelist`), `marjav.manual.price`, `marjav.manual.pres`.
  - `marjav.consignment.stock`, `marjav.consignment.pending`, `marjav.consignment.history`.
  - `marjav.sale`, `marjav.expense`, `marjav.ledger.config` (saldos iniciales de caja).

### Endpoints HTTP autenticados
- `GET /marjav/app/` (y archivos estáticos permitidos bajo `/marjav/app/<archivo>`): sirve la PWA con sesión Odoo obligatoria (`auth='user'`). Si el usuario no está autenticado, Odoo redirige a `/web/login`.
- `GET /marjav/api/state`: devuelve `{ ok, csrf_token, user, company, state }` ensamblado en vivo desde PostgreSQL.
- `POST /marjav/api/state`: valida `X-CSRF-Token` y persiste atómicamente el estado completo mediante `marjav.ledger.config.sync_pwa_state()`.

### Migración desde Firebase
El método `action_apply_full_state()` en `marjav.migration.batch`:
1. Reutiliza los registros ya enlazados en `ir.model.data` (`marjav_legacy`) para no duplicar maestros previos.
2. Crea o actualiza categorías, productos, clientes, listas, precios/presentaciones manuales, stock consignado, conteos pendientes, ventas, historial, gastos y saldos iniciales.
3. Es idempotente y se ejecuta dentro de una transacción ORM con bloqueo de lote (`lock_for_update()`).

---

## 2. Autorecuperación ante reinicios en el LG Q7+

La infraestructura de Termux (`$PREFIX = /data/data/com.termux/files/usr`) cuenta con cuatro mecanismos encadenados:

1. **Arranque automático (`~/.termux/boot/20-odoo-services`):**
   - Ejecutado por **Termux:Boot** al encender el teléfono.
   - Adquiere `termux-wake-lock`, inicia `service-daemon` (`runsvdir`) y solicita el arranque de `sshd`, `odoo-postgresql`, `odoo` y `odoo-watchdog`.
   - Verifica la disponibilidad HTTP de Odoo (`http://127.0.0.1:8000/web/login?db=odoo`) y registra el resultado en `~/.local/state/odoo/boot.log`.

2. **Limpieza segura de PID obsoleto en PostgreSQL (`~/.local/share/odoo-services/odoo-postgresql/run`):**
   - Antes de iniciar `postgres`, si existe `postmaster.pid` y `pg_isready` falla, verifica `/proc/<pid>/cmdline`; si no corresponde a un proceso `postgres` activo, elimina el lock obsoleto para evitar bloqueos tras cortes de energía.

3. **Limpieza segura de PID obsoleto en Odoo (`~/.local/share/odoo-services/odoo/run`):**
   - Espera a que PostgreSQL responda con `pg_isready`.
   - Si existe `/var/lib/odoo/odoo.pid` dentro del rootfs de PRoot y el PID no corresponde a un proceso `odoo-bin` vivo, lo elimina antes de lanzar `proot-distro`.

4. **Watchdog HTTP (`~/.local/share/odoo-services/odoo-watchdog/run`):**
   - Cada 60 segundos consulta `http://127.0.0.1:8000/web/login?db=odoo` (timeout de 20 s).
   - Si falla 3 veces consecutivas, reinicia el servicio `odoo` mediante `sv -w 40 restart "$PREFIX/var/service/odoo"` y deja registro en `~/.local/state/odoo/watchdog-log/current`.

---

## 3. Verificación y mantenimiento rutinario

```sh
# Estado de todos los servicios
sv status "$PREFIX/var/service/odoo" "$PREFIX/var/service/odoo-postgresql" "$PREFIX/var/service/odoo-watchdog" "$PREFIX/var/service/sshd"

# Ver último arranque y últimas líneas del watchdog
tail -n 30 ~/.local/state/odoo/boot.log
tail -n 30 ~/.local/state/odoo/watchdog-log/current

# Comprobar respuesta HTTP local
curl -fsS -o /dev/null -w "HTTP %{http_code}\n" "http://127.0.0.1:8000/web/login?db=odoo"
```

Si se actualiza la PWA en el repositorio raíz, recordar sincronizar `odoo_addons/marjav_bridge/static/app/` y copiar `odoo_addons/marjav_bridge` al directorio `/opt/marjav-addons/marjav_bridge` dentro de PRoot.
