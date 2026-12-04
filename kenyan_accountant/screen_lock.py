# Copyright (c) 2026, Royce Technologies LTD and contributors
# For license information, please see license.txt
"""Idle screen lock, for every site.

After System Settings > Idle Screen Lock (minutes) without activity, the desk is covered and
blurred until the user types their own password (public/js/screen_lock.js). Nothing reloads,
so unsaved work stays on the page. Activity in any tab counts; one unlock frees every tab;
five wrong passwords log the user out. 0 switches it off.

The lock is also kept on the server for the login (session), so reloading the page or opening
a new tab doesn't get past it.

Frappe's own Session Expiry still ends a login after a longer idle time; the lock covers the
minutes in between, when someone walks away from a shared desk.

Moved here from the hospital app (royce_health_ke.security), so colleges and companies have it
too. While a site still runs a hospital app with its own lock, this one stays off, so nobody
sees two locks.
"""

import importlib

import frappe
from frappe.rate_limiter import rate_limit
from frappe.utils import cint

FIELD = "royce_idle_lock_minutes"
DEFAULT_MINUTES = 15
LOCK_SECONDS = 24 * 3600


def idle_lock_minutes() -> int:
	"""The site's idle lock in minutes; 0 when off."""
	try:
		return max(cint(frappe.db.get_single_value("System Settings", FIELD)), 0)
	except Exception:
		# the field isn't there yet (before the fixtures sync)
		return 0


def older_lock_in_charge() -> bool:
	"""True while a hospital app of an older release still runs its own idle lock."""
	if "royce_health_ke" not in frappe.get_installed_apps():
		return False
	try:
		security = importlib.import_module("royce_health_ke.security")
	except ImportError:
		return False
	return hasattr(security, "unlock")


def _lock_key():
	return f"royce_screen_locked|{frappe.session.sid}"


def extend_bootinfo(bootinfo):
	try:
		minutes = 0 if older_lock_in_charge() else idle_lock_minutes()
		bootinfo.royce_idle_lock_minutes = minutes
		bootinfo.royce_screen_locked = bool(minutes and frappe.cache.get_value(_lock_key(), expires=True))
	except Exception:
		bootinfo.royce_idle_lock_minutes = 0
		bootinfo.royce_screen_locked = False


@frappe.whitelist(methods=["POST"])
def lock():
	"""The screen locked itself: remembered for this login until the password is typed."""
	if frappe.session.user != "Guest":
		frappe.cache.set_value(_lock_key(), 1, expires_in_sec=LOCK_SECONDS)


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=60)
def unlock(password: str) -> bool:
	"""The user's own password unlocks the screen."""
	from frappe.utils.password import check_password

	if frappe.session.user == "Guest":
		return False
	try:
		check_password(frappe.session.user, password)
	except frappe.AuthenticationError:
		frappe.clear_last_message()
		return False
	frappe.cache.delete_value(_lock_key())
	return True


# Security defaults, set once per site (patch v16_10.security_defaults). Only a value still at
# Frappe's default changes, so a client's own choice stands.
SESSION_EXPIRY = ("12:00", "170:00")  # (ours, Frappe's default): a login ends after 12 idle hours


def apply_defaults():
	ss = frappe.get_single("System Settings")
	changed = {}
	if ss.meta.has_field(FIELD) and not cint(ss.get(FIELD)):
		hospital = _hospital_minutes()
		minutes = DEFAULT_MINUTES if hospital is None else hospital
		if minutes:
			ss.set(FIELD, minutes)
			changed[FIELD] = minutes
	if str(ss.session_expiry or "") in (SESSION_EXPIRY[1], ""):
		ss.session_expiry = changed["session_expiry"] = SESSION_EXPIRY[0]
	if cint(ss.login_with_email_link):
		# an emailed link signs in whoever holds the mailbox; staff sign in with their password
		ss.login_with_email_link = changed["login_with_email_link"] = 0
	if changed:
		ss.flags.ignore_mandatory = True
		ss.save(ignore_permissions=True)
	return changed


def _hospital_minutes():
	"""A hospital site keeps what it chose in Kenya Health Settings (0 = off); None elsewhere."""
	if not frappe.db.exists("DocType", "Kenya Health Settings"):
		return None
	# Read the stored value itself: once the hospital app drops the field, Frappe's
	# get_single_value refuses a field the doctype no longer has.
	rows = frappe.db.sql(
		"select value from `tabSingles` where doctype=%s and field=%s",
		("Kenya Health Settings", "idle_lock_minutes"),
	)
	return cint(rows[0][0]) if rows else None
