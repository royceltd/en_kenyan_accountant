# Copyright (c) 2026, Royce Technologies LTD and contributors
# For license information, please see license.txt

"""Keep a document's VAT rows to the ones its Sales/Purchase template brings.

Our Item Tax Templates name both VAT accounts - Input VAT for buying, Output
VAT for selling - so one template serves both sides of the same item. With
ERPNext's Accounts Settings > "Automatically add Taxes and Charges from Item
Tax Template" on (ERPNext's default), picking an item adds a tax row for every
account in its template that the document doesn't have yet: a sale gets an
Input VAT row next to its Output VAT, a purchase an Output VAT row next to its
Input VAT, and the VAT is charged twice - FOUND 2026-11-18 on a Sales Order
(320.00 + 51.20 Output + 51.20 Input). That's turned off here; VAT rows come
from the document's Sales/Purchase Taxes and Charges Template, and the Item
Tax Template still sets each line's rate on those rows (16 / 8 / 0).

With that off, a document with no template has no VAT at all, so every
company also gets a default Sales and Purchase template if it has none: the
one it already uses most, else the standard 16% pair from Setup. A default the
accountant (or the Pricing Profile) chose is never changed.
"""

import frappe

from kenyan_accountant.setup.pricing import _make_default

SETTING = "add_taxes_from_item_tax_template"

# Template doctype -> (document it's used on, Kenya Accounting Settings fallback field).
TEMPLATE_DOCTYPES = {
	"Sales Taxes and Charges Template": ("Sales Invoice", "sales_vat_template"),
	"Purchase Taxes and Charges Template": ("Purchase Invoice", "purchase_vat_template"),
}


def stop_item_templates_adding_tax_rows():
	"""Turn the Accounts Settings option off. Returns True if it was on."""
	if not frappe.db.get_single_value("Accounts Settings", SETTING):
		return False
	frappe.db.set_single_value("Accounts Settings", SETTING, 0)
	# The desk reads this from the defaults (Accounts Settings.on_update does the same).
	frappe.db.set_default(SETTING, 0)
	frappe.clear_cache()
	return True


def ensure_default_tax_templates(settings):
	"""Give the company a default Sales and Purchase template where it has none.
	Returns {template doctype: template made default}."""
	made = {}
	for doctype, (document, fallback_field) in TEMPLATE_DOCTYPES.items():
		if frappe.db.exists(doctype, {"company": settings.company, "is_default": 1, "disabled": 0}):
			continue
		template = _most_used(doctype, document, settings.company) or settings.get(fallback_field)
		if template and frappe.db.exists(doctype, template):
			_make_default(doctype, template)
			made[doctype] = template
	return made


def _most_used(doctype, document, company):
	rows = frappe.db.sql(
		f"""
		SELECT d.taxes_and_charges FROM `tab{document}` d
		JOIN `tab{doctype}` t ON t.name = d.taxes_and_charges AND t.disabled = 0
		WHERE d.company = %s AND d.docstatus = 1
		GROUP BY d.taxes_and_charges ORDER BY COUNT(*) DESC LIMIT 1
		""",
		company,
	)
	return rows[0][0] if rows else None


def apply_all():
	"""Patch entry point: the setting, then defaults for every set-up company."""
	stop_item_templates_adding_tax_rows()
	for name in frappe.get_all("Kenya Accounting Settings", pluck="name"):
		ensure_default_tax_templates(frappe.get_doc("Kenya Accounting Settings", name))
