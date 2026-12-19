"""Configure existing MarJav masters with Odoo ORM; never creates business data.

Run using Odoo shell with MARJAV_EXPECT_DATABASE and MARJAV_BASELINE_PATH.
Requires the official modules to have been installed and separately verified.
"""

import json
import os
from pathlib import Path


assert env.cr.dbname == os.environ["MARJAV_EXPECT_DATABASE"], "Unexpected database"
baseline = json.loads(Path(os.environ["MARJAV_BASELINE_PATH"]).read_text())
required = {"contacts", "stock", "purchase", "sale_management", "mrp", "product_expiry"}
installed = env["ir.module.module"].sudo().search([("state", "=", "installed")])
assert required.issubset(set(installed.mapped("name"))), "Required modules missing"
assert not installed.filtered("demo"), "Demo data must not be enabled"
env = env(context=dict(env.context, tracking_disable=True, mail_notrack=True,
                       mail_create_nosubscribe=True, mail_notify_force_send=False))

business_models = (
    "product.template", "product.product", "product.supplierinfo", "sale.order",
    "purchase.order", "account.move", "stock.picking", "stock.move", "stock.quant",
    "stock.lot", "mrp.production", "mrp.bom", "product.pricelist.item",
)
for model in business_models:
    current = set(env[model].sudo().with_context(active_test=False).search([]).ids)
    assert current == set(baseline["record_ids"].get(model, [])), "Business data changed: " + model

company = env.company
country = env.ref("base.ar")
currency = env.ref("base.ARS")
language = env["res.lang"].sudo().search([("code", "=", "es_AR")], limit=1)
assert language, "Spanish (Argentina) must be activated through Odoo first"
company_values = {}
for field, value in (("name", "MarJav"), ("country_id", country.id), ("currency_id", currency.id)):
    current = company[field].id if field.endswith("_id") else company[field]
    if current != value:
        if field == "currency_id":
            assert not env["account.move"].sudo().search_count([]), "Currency change with accounting entries"
        company_values[field] = value
if company_values:
    # This official context prevents automatic fiscal-module installation on a
    # country change. Fiscal localization is deliberately a separate stage.
    company.with_context(chart_template_load=True).write(company_values)

timezone = "America/Argentina/Buenos_Aires"
users = env["res.users"].sudo().search([("share", "=", False), ("company_ids", "in", company.ids)])
users_to_update = users.filtered(lambda user: user.lang != "es_AR" or user.tz != timezone)
if users_to_update:
    users_to_update.write({"lang": "es_AR", "tz": timezone})
company.partner_id.write({"lang": "es_AR", "tz": timezone})

desired = {
    "group_uom": True,
    "group_stock_multi_locations": True,
    "group_stock_production_lot": True,
    "group_product_pricelist": True,
}
settings_model = env["res.config.settings"].sudo().with_company(company)
assert all(key in settings_model._fields for key in desired), "Unsupported settings fields"
current = settings_model.default_get(list(desired) + ["group_stock_adv_location", "group_mrp_routings"])
assert not current.get("group_stock_adv_location"), "Existing advanced routes require review"
assert not current.get("group_mrp_routings"), "Existing work orders require review"
if any(current.get(key) != value for key, value in desired.items()):
    settings_model.create({"company_id": company.id, **desired}).execute()

warehouses = env["stock.warehouse"].sudo().search([("company_id", "=", company.id)])
assert len(warehouses) == 1, "Select the existing warehouse explicitly if there are several"
warehouse = warehouses
assert warehouse.reception_steps == "one_step" and warehouse.delivery_steps == "ship_only"
assert warehouse.manufacture_steps == "mrp_one_step"
warehouse.view_location_id.write({"name": "MARJAV"})
warehouse.lot_stock_id.write({"name": "Almacén"})

locations = {}
created_locations = []
for name in ("Materia prima", "Productos terminados", "Preparación de pedidos"):
    domain = [
        ("location_id", "=", warehouse.lot_stock_id.id),
        ("company_id", "=", company.id),
        ("name", "=", name),
        ("usage", "=", "internal"),
    ]
    location = env["stock.location"].sudo().with_context(active_test=False).search(domain)
    assert len(location) <= 1, "Duplicate structural location: " + name
    if not location:
        location = env["stock.location"].sudo().create({
            "name": name,
            "location_id": warehouse.lot_stock_id.id,
            "company_id": company.id,
            "usage": "internal",
        })
        created_locations.append(location.id)
    elif not location.active:
        location.write({"active": True})
    locations[name] = location

# Standard one-step MRP operation: consume raw material and store finished packs.
warehouse.manu_type_id.write({
    "default_location_src_id": locations["Materia prima"].id,
    "default_location_dest_id": locations["Productos terminados"].id,
})

assert not env["ir.module.module"].sudo().search_count([
    ("name", "like", "l10n_%"), ("name", "not in", baseline["installed_modules"]),
    ("state", "in", ["installed", "to install", "to upgrade"]),
]), "Fiscal localization unexpectedly scheduled"
assert company.chart_template in (False, "generic_coa"), "A real fiscal chart requires confirmed business information"
# Odoo 19 creates generic_coa automatically when account is installed. Keep its
# mandatory technical masters, but prevent its sample tax defaults being used.
new_taxes = env["account.tax"].sudo().with_context(active_test=False).search([
    ("id", "not in", baseline["record_ids"].get("account.tax", [])),
])
new_taxes.write({"active": False})
company.write({"account_sale_tax_id": False, "account_purchase_tax_id": False})
env.cr.commit()
print("MARJAV_CONFIGURATION " + json.dumps({
    "database": env.cr.dbname,
    "company_fields_changed": sorted(company_values),
    "internal_users_updated": users_to_update.ids,
    "warehouse_id": warehouse.id,
    "warehouse_code_preserved": warehouse.code,
    "location_ids": {name: location.id for name, location in locations.items()},
    "created_location_ids": created_locations,
    "mrp_one_step": True,
    "technical_chart_template": company.chart_template,
    "generic_tax_records_archived": new_taxes.ids,
}, ensure_ascii=False))
