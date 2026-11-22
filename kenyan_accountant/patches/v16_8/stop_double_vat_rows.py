# Copyright (c) 2026, Royce Technologies LTD and contributors
# For license information, please see license.txt

from kenyan_accountant.setup.tax_rows import apply_all


def execute():
	# Item Tax Templates were adding the other side's VAT account as a second
	# VAT row (double VAT) - see setup/tax_rows.py.
	apply_all()
