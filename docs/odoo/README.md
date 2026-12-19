# MarJav: guía de operación y réplica

Estado consolidado: 11/11/2026. Comenzar por [replication.md](replication.md).
Los documentos de instalación y progreso conservan etapas históricas; para el
estado vigente prevalecen esta guía, la sección más reciente de cada documento
y el código de los manifiestos.

| Documento | Contenido |
|---|---|
| [Réplica](replication.md) | Requisitos, servicios, configuración privada, instalación y validación |
| [Instalación](installation.md) | Entorno detectado, versiones, módulos, comandos y recuperación |
| [Configuración](configuration.md) | Empresa, inventario y opciones habilitadas |
| [Modelo comercial](business-model.md) | Compras, fraccionamiento, ventas y consignación |
| [Etiquetas](labels.md) | Diseño, editor, códigos, impresión y límites |
| [PWA y autorecuperación](pwa-sync-and-recovery.md) | Sincronización PWA ↔ Odoo, migración completa y watchdog LG Q7+ |
| [Plan](integration-plan.md) | Decisiones iniciales y etapas futuras; no representa todo como implementado |
| [Progreso](integration-progress.md) | Migración autorizada y cambios posteriores al plan |
| [Verificación](verification.md) | Evidencia y pruebas, con distinción entre simulación y hardware |

## Decisiones vigentes

- Odoo 19 Community en el celular es el ERP. PostgreSQL nativo de Termux;
  Odoo corre en Debian mediante PRoot. No se usa Podman/Docker.
- Se conserva el OCR de texto de MarJav Pro y su funcionamiento existente.
  La sustitución total de Firebase todavía no está completada.
- La prohibición inicial de cargar datos se sustituyó por autorización explícita
  para maestros reales. Se preservan los datos posteriores agregados por el usuario.
- Odoo sirve el editor y los trabajos de impresión. Linux controla el Bluetooth;
  un túnel SSH privado permite operar desde la URL del celular.
- Diseño vigente: logo junto al nombre, vencimiento informado y EAN-13.
  Dos etiquetas de 22 × 20 mm por fila de 50 × 20 mm; separación ajustable.
  No se inventan vencimientos ni GTIN oficiales.
- Impresión física y alineación pendientes de prueba manual. No declarar soporte
  nativo Windows/Android: pueden ser clientes del Odoo con estación Linux activa.
- Secretos y datos comerciales permanecen fuera de Git. Cada réplica configura
  sus propias credenciales. No se desarrolló facturación electrónica ni OCR nuevo.

## Alcance de la entrega

El código, pruebas, plantillas y documentación están en el árbol local. Esta entrega
no hace commit ni push. Revisar el diff, incorporar los archivos y publicar queda
bajo control del propietario. Los respaldos privados no forman parte del repo.
