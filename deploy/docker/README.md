# Despliegue portable en contenedores (OCI Free Tier / VPS / mini-PC)

Este stack replica **MarJav Pro + Odoo 19 + PostgreSQL 18 + Nginx** para migrar desde el LG Q7+ a **OCI Free Tier** (compatible con `amd64` y Ampere `arm64`), un VPS o mini-PC, usando **Docker Compose** o **Podman Compose**.

## 1. Preparación inicial

```sh
cd deploy/docker
cp .env.example .env
cp odoo.conf.example odoo.conf
# Editar .env y odoo.conf con contraseñas reales (nunca subir a Git)
```

## 2. Levantar el stack

```sh
docker compose up -d --build
```

Queda escuchando en `http://localhost:8000`:
- `/marjav/app/` servido directo por Nginx
- `/odoo` y `/marjav/api/*` proxificados a Odoo (`workers = 2`)

## 3. Migrar datos desde el LG Q7+

1. En el LG Q7+ (con Odoo detenido `sv -w 40 down "$PREFIX/var/service/odoo"`):
   ```sh
   pg_dump -U odoo_admin -Fc -f odoo.dump odoo
   tar -czf filestore.tar.gz -C "$PREFIX/var/lib/proot-distro/containers/odoo-eval/rootfs/var/lib/odoo" filestore/odoo
   ```
2. Copiar `odoo.dump` y `filestore.tar.gz` al VPS/mini-PC y restaurar en los volúmenes del stack:
   ```sh
   docker compose stop odoo
   docker compose exec -T db pg_restore -U odoo_admin -d odoo --clean --if-exists < odoo.dump
   docker compose run --rm -T --entrypoint sh odoo -c "rm -rf /var/lib/odoo/filestore/odoo && mkdir -p /var/lib/odoo/filestore && tar -xzf - -C /var/lib/odoo" < filestore.tar.gz
   docker compose up -d odoo
   ```
