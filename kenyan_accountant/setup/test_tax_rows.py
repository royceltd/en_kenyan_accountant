# Copyright (c) 2026, Royce Technologies LTD and Contributors
# See license.txt

"""setup/tax_rows.py: no second VAT row from Item Tax Templates, and a default
template for every company that has none."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from kenyan_accountant.setup import tax_rows


class IntegrationTestTaxRows(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_option_turned_off_in_settings_and_defaults(self):
		frappe.db.set_single_value("Accounts Settings", tax_rows.SETTING, 1)
		self.assertTrue(tax_rows.stop_item_templates_adding_tax_rows())
		self.assertEqual(frappe.db.get_single_value("Accounts Settings", tax_rows.SETTING), 0)
		self.assertEqual(str(frappe.db.get_default(tax_rows.SETTING)), "0")
		self.assertFalse(tax_rows.stop_item_templates_adding_tax_rows())

	def test_existing_default_is_kept(self):
		settings = frappe._dict(company="C", sales_vat_template="S", purchase_vat_template="P")
		with (
			patch("frappe.db.exists", return_value=True),
			patch("kenyan_accountant.setup.tax_rows._make_default") as make_default,
		):
			self.assertEqual(tax_rows.ensure_default_tax_templates(settings), {})
		make_default.assert_not_called()

	def test_most_used_template_wins_then_setup_fallback(self):
		settings = frappe._dict(company="C", sales_vat_template="S-STD", purchase_vat_template="P-STD")
		used = {"Sales Taxes and Charges Template": "S-INCL", "Purchase Taxes and Charges Template": None}
		with (
			patch(
				"frappe.db.exists", side_effect=lambda doctype, filters=None: not isinstance(filters, dict)
			),
			patch(
				"kenyan_accountant.setup.tax_rows._most_used", side_effect=lambda doctype, *a: used[doctype]
			),
			patch("kenyan_accountant.setup.tax_rows._make_default") as make_default,
		):
			made = tax_rows.ensure_default_tax_templates(settings)
		self.assertEqual(
			made,
			{"Sales Taxes and Charges Template": "S-INCL", "Purchase Taxes and Charges Template": "P-STD"},
		)
		self.assertEqual(make_default.call_count, 2)
