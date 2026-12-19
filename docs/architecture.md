# Arquitectura del sistema — marJav Pro

Este documento describe la arquitectura vigente del sistema según los archivos del repositorio (`index.html`, `sw.js`, `odoo_addons/marjav_bridge`, `odoo_addons/marjav_labels`, `tools/niimbot_local`, `deploy/docker` y `docs/odoo/`). Los componentes planificados o externos cuya configuración no reside en el repositorio se marcan como `[inferido]`.

## Diagrama de arquitectura

```mermaid
flowchart LR
    subgraph EXT["Zona no confiable / Red del usuario"]
        USR["Navegador / PWA marJav Pro<br/>(index.html, modulo*.js, sw.js)<br/>Caché: Service Worker v4 + localStorage"]
        ODOOWEB["Navegador / Odoo Webclient<br/>(/odoo + print.js BLE opcional)"]
        CF["Cloudflare Tunnel / Edge HTTPS<br/>(*.munhof.com.ar) [inferido]"]
        FB["Firebase Firestore<br/>(marjavpro/principal - modo legado)<br/>Lectura sin auth verificada"]
        TN["Tiendanube API / Webhooks<br/>(plan futuro) [inferido]"]
    end

    subgraph LOCAL["Opción A: Servidor Local LG Q7+ (Termux + PRoot Debian 12)"]
        CADDY["Proxy reverso Caddy (:8000) [inferido en repo]<br/>Sirve /marjav/app/ estático + proxy a :8069"]
        WATCH["Watchdog HTTP + runsvdir + Termux:Boot<br/>Verifica :8069 cada 60s"]
        ODOO_L["Odoo 19 Community (PRoot :8069)<br/>workers=0, max_cron_threads=1"]
        PG_L[("PostgreSQL 18.6 Termux<br/>127.0.0.1:5432 + Filestore")]
        SSHD_L["OpenSSH Termux (:8022)<br/>Túnel inverso 127.0.0.1:8767"]
    end

    subgraph OCI["Opción B: Servidor OCI Free Tier (Docker / Podman Compose)"]
        NGINX["nginx:alpine (:8000)<br/>gzip + estáticos /marjav/app/"]
        ODOO_D["odoo:19.0 (:8069 interno)<br/>workers=2, proxy_mode=True"]
        PG_D[("postgres:18 (marjav_pgdata)<br/>+ volumen marjav_filestore")]
    end

    subgraph ADDONS["Módulos Odoo 19 (compartidos en Opción A y B)"]
        BRIDGE["marjav_bridge 19.0.2.0.0<br/>API: /marjav/api/state (Cookie + X-CSRF-Token)<br/>/marjav/api/catalog (admin) | /marjav/app/<br/>ORM: marjav.*, sale.order, product.template, res.partner"]
        LABELS["marjav_labels 19.0.1.3.0<br/>Editor etiquetas, EAN-13, Excel<br/>Relay HTTP -> 127.0.0.1:8767"]
    end

    subgraph PRINT["Estación Linux Bluetooth (Límite SSH + Token)"]
        TUNNEL["marjav-niimbot-tunnel.service<br/>SSH -R 127.0.0.1:8767 -> 127.0.0.1:8765"]
        NBRIDGE["tools/niimbot_local/bridge.py<br/>127.0.0.1:8765 + jobs.json"]
        NDRV["driver.py (niimprint MIT)<br/>Bluetooth RFCOMM"]
        B1["Impresora NIIMBOT B1<br/>(modelo 4096)"]
    end

    USR -->|"HTTP LAN (:8000)<br/>REST JSON + Cookie + CSRF"| CADDY
    USR -->|"HTTPS (*.munhof.com.ar) [inferido]"| CF
    USR -.->|"Modo legado fuera de Odoo<br/>HTTPS Firestore SDK"| FB
    ODOOWEB -->|"HTTP/HTTPS (/odoo)"| CADDY
    ODOOWEB -->|"HTTPS (*.munhof.com.ar) [inferido]"| CF
    ODOOWEB -.->|"Web Bluetooth BLE (alternativa)"| B1

    CF -->|"HTTP interno (:8000) [inferido]"| NGINX
    TN -.->|"Webhooks HTTPS / REST [inferido]"| CF

    CADDY -->|"Proxy HTTP 127.0.0.1:8069"| ODOO_L
    WATCH -.->|"GET /web/login (60s)"| ODOO_L
    ODOO_L -->|"SQL TCP 127.0.0.1:5432"| PG_L

    NGINX -->|"Proxy HTTP odoo:8069"| ODOO_D
    ODOO_D -->|"SQL TCP db:5432"| PG_D

    ODOO_L --- ADDONS
    ODOO_D --- ADDONS

    LABELS -->|"HTTP loopback :8767 + Token + Cookie"| SSHD_L
    SSHD_L -->|"Túnel SSH inverso (id_ed25519)"| TUNNEL
    TUNNEL -->|"HTTP 127.0.0.1:8765"| NBRIDGE
    NBRIDGE --> NDRV
    NDRV -->|"RFCOMM serie"| B1
```

## Resumen de componentes

- **Frontend / PWA ([index.html](file:///home/munhof/Escritorio/proyectos/MarJav-pro/index.html), [sw.js](file:///home/munhof/Escritorio/proyectos/MarJav-pro/sw.js), `modulo*.js`):**
  - Aplicación estática con Service Worker (`marjavpro-v4`, estrategia *network-first* para HTML/JS y *cache-first* para íconos/manifest) y caché local en `localStorage` (`mjp3_db_cache`).
  - Al ejecutarse bajo `/marjav/app/` (o `?backend=odoo`), consume `GET` y `POST /marjav/api/state` usando sesión Odoo y `X-CSRF-Token`. Fuera de Odoo mantiene compatibilidad con Cloud Firestore (`marjavpro/principal`).
- **Capa API y ORM en Odoo 19 (`marjav_bridge` 19.0.2.0.0):**
  - [pwa_api.py](file:///home/munhof/Escritorio/proyectos/MarJav-pro/odoo_addons/marjav_bridge/controllers/pwa_api.py): sirve la PWA autenticada (`/marjav/app/`), expone el estado completo (`/marjav/api/state`) y publica recursos PWA públicos (`manifest.json`, `sw.js`, íconos).
  - [catalog.py](file:///home/munhof/Escritorio/proyectos/MarJav-pro/odoo_addons/marjav_bridge/controllers/catalog.py): endpoint paginado `GET /marjav/api/catalog` restringido a administradores (`base.group_system`).
  - [marjav_ops.py](file:///home/munhof/Escritorio/proyectos/MarJav-pro/odoo_addons/marjav_bridge/models/marjav_ops.py) y [migration.py](file:///home/munhof/Escritorio/proyectos/MarJav-pro/odoo_addons/marjav_bridge/models/migration.py): modelos `marjav.*`, extensión de `product.template`, `res.partner` y `sale.order` (ventas sincronizadas en borrador sin entregas ni facturas), y migración idempotente desde respaldos de Firebase.
- **Capa de etiquetas (`marjav_labels` 19.0.1.3.0 + `tools/niimbot_local`):**
  - [print_labels.py](file:///home/munhof/Escritorio/proyectos/MarJav-pro/odoo_addons/marjav_labels/controllers/print_labels.py) y [relay.py](file:///home/munhof/Escritorio/proyectos/MarJav-pro/odoo_addons/marjav_labels/relay.py) reenvían trabajos de impresión por loopback (`127.0.0.1:8767`) a través de un túnel SSH inverso hacia [bridge.py](file:///home/munhof/Escritorio/proyectos/MarJav-pro/tools/niimbot_local/bridge.py) (`127.0.0.1:8765`) y [driver.py](file:///home/munhof/Escritorio/proyectos/MarJav-pro/tools/niimbot_local/driver.py) (Bluetooth RFCOMM hacia NIIMBOT B1).
- **Opciones de despliegue:**
  - **Local (LG Q7+):** PostgreSQL 18.6 nativo en Termux (`127.0.0.1:5432`), Odoo 19 en PRoot Debian 12 (`workers=0`, `max_cron_threads=1`), supervisión por `runsvdir` (`odoo`, `odoo-postgresql`, `odoo-watchdog`, `sshd`) y arranque con `Termux:Boot`.
  - **Contenedores (OCI Free Tier / VPS / mini-PC):** stack en [deploy/docker/](file:///home/munhof/Escritorio/proyectos/MarJav-pro/deploy/docker/docker-compose.yml) con `nginx:alpine` (`:8000`), `odoo:19.0` (`workers=2`, `proxy_mode=True`) y `postgres:18`.

## Límites de confianza

1. **Red externa / LAN (`:8000` o `*.munhof.com.ar`):** único punto de entrada HTTP/HTTPS. En OCI se prevé aislar tras Cloudflare Tunnel `[inferido]`.
2. **Sesión Odoo + CSRF + ACL por empresa:** `/marjav/api/state`, `/odoo` y `/marjav/app/` requieren usuario autenticado (`auth='user'`), reglas `ir.rule` por `company_id` y `X-CSRF-Token` en escrituras; `/marjav/api/catalog` y `marjav.migration.batch` exigen `base.group_system`.
3. **Loopback y túnel SSH (`127.0.0.1`):** PostgreSQL (`5432`), Odoo detrás de proxy (`8069`) y el puente de impresión (`8767` ↔ `8765`) no se exponen a la red; el túnel usa clave `id_ed25519` y token privado de conector.
4. **Firebase legado:** el documento `marjavpro/principal` sigue siendo accesible en lectura sin autenticación según lo verificado en [integration-progress.md](file:///home/munhof/Escritorio/proyectos/MarJav-pro/docs/odoo/integration-progress.md).

## Supuestos y huecos detectados

- **`[inferido]` Cloudflare Tunnel (`cloudflared`):** mencionado en [ROADMAP.md](file:///home/munhof/Escritorio/proyectos/MarJav-pro/docs/ROADMAP.md) para `*.munhof.com.ar`, pero aún no existe un servicio/manifiesto `cloudflared` ni workflow CI/CD en el repositorio.
- **`[inferido]` Caddy en LG Q7+:** documentado en [pwa-sync-and-recovery.md](file:///home/munhof/Escritorio/proyectos/MarJav-pro/docs/odoo/pwa-sync-and-recovery.md) y activo en el teléfono, pero su `Caddyfile` y los scripts de `runsvdir` viven fuera del repositorio Git.
- **`[inferido]` Tiendanube:** planificado en el roadmap; no hay código ni credenciales implementadas todavía.
- **Impresión física NIIMBOT B1:** la conexión Bluetooth RFCOMM (modelo `4096`) fue verificada, pero la impresión física real y el rediseño del editor quedan pendientes según [ISSUES.md](file:///home/munhof/Escritorio/proyectos/MarJav-pro/docs/ISSUES.md).
- **Colas y caché distribuida:** no existen brokers externos (Redis/RabbitMQ); Odoo usa su hilo cron estándar (`max_cron_threads=1`) y `bridge.py` serializa trabajos de impresión en memoria con un ledger en disco (`jobs.json`).
