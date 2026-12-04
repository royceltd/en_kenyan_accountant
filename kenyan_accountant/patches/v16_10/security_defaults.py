"""Once per site: idle screen lock (15 minutes, or the hospital's own value), 12-hour session
expiry, no log-in by email link. Values someone already chose stay (screen_lock.apply_defaults)."""

from frappe.utils.fixtures import sync_fixtures


def execute():
	from kenyan_accountant.screen_lock import apply_defaults

	# Frappe syncs fixtures after the patches: the Idle Screen Lock field must exist first.
	sync_fixtures("kenyan_accountant")
	apply_defaults()
