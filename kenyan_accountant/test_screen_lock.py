# Copyright (c) 2026, Royce Technologies LTD and contributors
# For license information, please see license.txt

"""Idle screen lock: the setting, the server-side lock, unlocking with the user's own password,
and the once-per-site defaults that keep a site's own choices."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from kenyan_accountant import screen_lock

USER = "screen-lock-test@example.com"
PASSWORD = "Screen-Lock-Test-2026!"


def set_system(**values):
	ss = frappe.get_single("System Settings")
	ss.update(values)
	ss.flags.ignore_mandatory = True
	ss.save(ignore_permissions=True)


class TestScreenLock(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("User", USER):
			frappe.get_doc(
				{"doctype": "User", "email": USER, "first_name": "Lock", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		from frappe.utils.password import update_password

		update_password(USER, PASSWORD)

	def test_field_exists(self):
		self.assertTrue(frappe.get_meta("System Settings").has_field(screen_lock.FIELD))

	def test_boot_carries_the_minutes(self):
		set_system(**{screen_lock.FIELD: 7})
		boot = frappe._dict()
		with patch.object(screen_lock, "older_lock_in_charge", return_value=False):
			screen_lock.extend_bootinfo(boot)
		self.assertEqual(boot.royce_idle_lock_minutes, 7)
		self.assertFalse(boot.royce_screen_locked)

	def test_older_hospital_lock_keeps_this_one_off(self):
		set_system(**{screen_lock.FIELD: 7})
		boot = frappe._dict()
		with patch.object(screen_lock, "older_lock_in_charge", return_value=True):
			screen_lock.extend_bootinfo(boot)
		self.assertEqual(boot.royce_idle_lock_minutes, 0)

	def test_lock_survives_reload_until_unlocked(self):
		set_system(**{screen_lock.FIELD: 7})
		frappe.set_user(USER)
		try:
			screen_lock.lock()
			boot = frappe._dict()
			with patch.object(screen_lock, "older_lock_in_charge", return_value=False):
				screen_lock.extend_bootinfo(boot)
			self.assertTrue(boot.royce_screen_locked)
			self.assertFalse(screen_lock.unlock("wrong password"))
			self.assertTrue(screen_lock.unlock(PASSWORD))
			boot = frappe._dict()
			with patch.object(screen_lock, "older_lock_in_charge", return_value=False):
				screen_lock.extend_bootinfo(boot)
			self.assertFalse(boot.royce_screen_locked)
		finally:
			frappe.set_user("Administrator")

	def test_defaults_fill_frappe_defaults(self):
		set_system(**{screen_lock.FIELD: 0, "session_expiry": "170:00", "login_with_email_link": 1})
		with patch.object(screen_lock, "_hospital_minutes", return_value=None):
			screen_lock.apply_defaults()
		ss = frappe.get_single("System Settings")
		self.assertEqual(ss.get(screen_lock.FIELD), screen_lock.DEFAULT_MINUTES)
		self.assertEqual(ss.session_expiry, "12:00")
		self.assertEqual(ss.login_with_email_link, 0)

	def test_defaults_keep_chosen_values(self):
		set_system(**{screen_lock.FIELD: 30, "session_expiry": "08:00"})
		screen_lock.apply_defaults()
		ss = frappe.get_single("System Settings")
		self.assertEqual(ss.get(screen_lock.FIELD), 30)
		self.assertEqual(ss.session_expiry, "08:00")

	def test_hospital_value_carries_over(self):
		set_system(**{screen_lock.FIELD: 0})
		with patch.object(screen_lock, "_hospital_minutes", return_value=10):
			screen_lock.apply_defaults()
		self.assertEqual(frappe.get_single("System Settings").get(screen_lock.FIELD), 10)
		set_system(**{screen_lock.FIELD: 0})
		with patch.object(screen_lock, "_hospital_minutes", return_value=0):
			screen_lock.apply_defaults()
		self.assertEqual(frappe.get_single("System Settings").get(screen_lock.FIELD), 0)
