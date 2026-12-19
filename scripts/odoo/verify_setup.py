"""Run with Odoo 19 shell. Read-only ORM checks; creates no business records.

MARJAV_REPORT_PATH selects a private JSON evidence file on the server.
MARJAV_BASELINE_PATH selects the pre-installation record-ID snapshot.
MARJAV_CAPTURE_BASELINE=1 captures that snapshot without changing the database.
"""

import json
import os
from pathlib import Path


REQUIRED_MODULES = (
    "contacts", "stock", "purchase", "sale_management", "mrp", "product_expiry",
)
BUSINESS_MODELS = (
    "product.template", "product.product", "product.supplierinfo",
    "sale.order", "sale.order.line", "purchase.order", "purchase.order.line",
    "account.move", "account.move.line", "stock.picking", "stock.move",
    "stock.move.line", "stock.quant", "stock.lot", "stock.warehouse.orderpoint",
    "mrp.production", "mrp.bom", "mrp.bom.line", "mrp.workcenter",
    "product.pricelist.item", "res.partner.bank",
)
TRACKED_MODELS = BUSINESS_MODELS + (
    "res.partner", "res.users", "product.pricelist", "stock.warehouse",
    "stock.location", "account.account", "account.journal", "account.tax",
)
FORBIDDEN_NEW_MODULES = (
    "point_of_sale", "website_sale", "crm", "hr", "mass_mailing",
    "marketing_automation", "maintenance", "stock_barcode", "web_enterprise",
)
SETTING_KEYS = (
    "group_uom", "group_stock_multi_locations", "group_stock_production_lot",
    "module_product_expiry", "group_stock_adv_location", "group_product_pricelist",
    "group_mrp_routings", "group_stock_tracking_owner",
)


def record_ids(model):
    if model not in env.registry:
        return []
    return env[model].sudo().with_context(active_test=False).search([], order="id").ids


def visible_action_models(user):
    menu_model = env["ir.ui.menu"].with_user(user)
    visible_ids = menu_model._visible_menu_ids()
    models = set()
    for menu in menu_model.browse(list(visible_ids)):
        if menu.action and menu.action._name == "ir.actions.act_window":
            if menu.action.res_model:
                models.add(menu.action.res_model)
    return sorted(models)


ids = {model: record_ids(model) for model in TRACKED_MODELS}
installed = env["ir.module.module"].sudo().search([("state", "=", "installed")])
installed_names = set(installed.mapped("name"))
baseline_path = os.environ.get("MARJAV_BASELINE_PATH")
baseline = {}
if baseline_path and Path(baseline_path).exists():
    baseline = json.loads(Path(baseline_path).read_text())
if os.environ.get("MARJAV_CAPTURE_BASELINE") == "1":
    if not baseline_path or Path(baseline_path).exists():
        raise RuntimeError("Capture requires a new, explicit baseline path")
    baseline = {"record_ids": ids, "installed_modules": sorted(installed_names)}
    Path(baseline_path).write_text(json.dumps(baseline, indent=2) + "\n")

admin = env.ref("base.user_admin")
settings_model = env["res.config.settings"].sudo()
existing_keys = [key for key in SETTING_KEYS if key in settings_model._fields]
settings = settings_model.default_get(existing_keys)
accessible_models = visible_action_models(admin)
company = env.company
warehouse = env["stock.warehouse"].sudo().search([
    ("company_id", "=", company.id),
], limit=1) if "stock.warehouse" in env.registry else False
locations = []
if warehouse:
    locations = env["stock.location"].sudo().search([
        ("location_id", "=", warehouse.lot_stock_id.id),
        ("usage", "=", "internal"),
    ]).mapped("name")

kg = env.ref("uom.product_uom_kgm", raise_if_not_found=False)
gram = env.ref("uom.product_uom_gram", raise_if_not_found=False)
conversion_ok = bool(kg and gram and abs(kg._compute_quantity(1, gram, round=False) - 1000) < 0.00001)
business_delta = {
    model: sorted(set(ids[model]) - set(baseline.get("record_ids", {}).get(model, [])))
    for model in BUSINESS_MODELS
}
partner_delta = sorted(set(ids["res.partner"]) - set(baseline.get("record_ids", {}).get("res.partner", [])))
lost_records = {
    model: sorted(set(old_ids) - set(ids.get(model, [])))
    for model, old_ids in baseline.get("record_ids", {}).items()
}
new_forbidden = sorted((installed_names - set(baseline.get("installed_modules", []))) & set(FORBIDDEN_NEW_MODULES))
new_localizations = sorted(name for name in installed_names - set(baseline.get("installed_modules", [])) if name.startswith("l10n_"))
enterprise = installed.filtered(lambda module: module.license in ("OEEL-1", "OPL-1"))
accounting = {"chart_template": False, "active_new_taxes": 0,
              "default_sale_tax": False, "default_purchase_tax": False}
if "account.tax" in env.registry:
    new_tax_ids = sorted(set(ids["account.tax"]) - set(baseline.get("record_ids", {}).get("account.tax", [])))
    accounting = {
        "chart_template": company.chart_template,
        "active_new_taxes": env["account.tax"].sudo().search_count([("id", "in", new_tax_ids), ("active", "=", True)]),
        "default_sale_tax": bool(company.account_sale_tax_id),
        "default_purchase_tax": bool(company.account_purchase_tax_id),
    }

tests = {
    "TEST-002": all(name in installed_names for name in REQUIRED_MODULES)
    and not new_forbidden and not enterprise,
    "TEST-003": all(settings.get(key) for key in (
        "group_uom", "group_stock_multi_locations", "group_stock_production_lot", "module_product_expiry",
    )) and conversion_ok
    and {"Materia prima", "Productos terminados", "Preparación de pedidos"}.issubset(set(locations)),
    "TEST-004": {"mrp.bom", "mrp.production"}.issubset(set(accessible_models)),
    "TEST-005": {"res.partner", "purchase.order"}.issubset(set(accessible_models))
    and "product.supplierinfo" in env.registry,
    "TEST-006": {"sale.order", "product.pricelist"}.issubset(set(accessible_models))
    and bool(settings.get("group_product_pricelist")),
    "TEST-007": "product.product" in env.registry
    and {"barcode", "default_code"}.issubset(env["product.product"]._fields)
    and "stock_barcode" not in installed_names,
    "TEST-008": bool(baseline) and not any(business_delta.values())
    and not partner_delta and not any(lost_records.values()),
    "COMPANY": company.name == "MarJav" and company.country_id.code == "AR"
    and company.currency_id.name == "ARS" and admin.lang == "es_AR"
    and admin.tz == "America/Argentina/Buenos_Aires",
    "SIMPLE_ROUTES": bool(warehouse) and warehouse.reception_steps == "one_step"
    and warehouse.delivery_steps == "ship_only"
    and ("manufacture_steps" not in warehouse._fields or warehouse.manufacture_steps == "mrp_one_step")
    and not settings.get("group_stock_adv_location") and not settings.get("group_mrp_routings"),
    "NO_FISCAL_LOCALIZATION": not new_localizations,
    "FISCAL_PENDING": accounting["chart_template"] in (False, "generic_coa")
    and not accounting["active_new_taxes"]
    and not accounting["default_sale_tax"] and not accounting["default_purchase_tax"],
    "NO_DEMO": not installed.filtered("demo"),
}
report = {
    "database": env.cr.dbname,
    "tests": tests,
    "settings": {key: settings.get(key) for key in existing_keys},
    "counts": {model: len(values) for model, values in ids.items()},
    "record_ids": ids,
    "business_record_delta": business_delta,
    "partner_delta": partner_delta,
    "lost_records": {model: values for model, values in lost_records.items() if values},
    "installed_modules": [{"name": module.name, "version": module.installed_version, "license": module.license}
                          for module in installed.sorted("name")],
    "accessible_action_models": accessible_models,
    "locations": sorted(locations),
    "company": {"name": company.name, "country": company.country_id.code, "currency": company.currency_id.name},
    "new_forbidden_modules": new_forbidden,
    "new_localizations": new_localizations,
    "accounting": accounting,
    "pricelists": [{"id": price.id, "items": len(price.item_ids), "currency": price.currency_id.name,
                    "xmlid": price.get_external_id().get(price.id, "")}
                   for price in env["product.pricelist"].sudo().with_context(active_test=False).search([])]
                  if "product.pricelist" in env.registry else [],
}
if os.environ.get("MARJAV_REPORT_PATH"):
    Path(os.environ["MARJAV_REPORT_PATH"]).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
print("MARJAV_VERIFICATION " + json.dumps(report, ensure_ascii=False))
env.cr.rollback()
checkpoint_module = os.environ.get("MARJAV_CHECKPOINT_MODULE")
if checkpoint_module:
    if not (tests["TEST-008"] and tests["NO_DEMO"] and tests["NO_FISCAL_LOCALIZATION"]
            and not new_forbidden and not enterprise and checkpoint_module in installed_names):
        raise SystemExit(1)
elif not all(tests.values()):
    raise SystemExit(1)
