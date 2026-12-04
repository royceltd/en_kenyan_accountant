# Copyright (c) 2026, Royce Technologies LTD and contributors
# For license information, please see license.txt

"""Login page branding: what a site gets by default, that config can't inject markup,
and that other pages, "off" and a broken config leave Frappe's page alone."""

import base64
from contextlib import contextmanager
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from kenyan_accountant import login_page


@contextmanager
def site(conf=None, path="login"):
	old_conf = frappe.local.conf.get("royce_login")
	old_path = getattr(frappe.local, "path", None)
	frappe.local.path = path
	if conf is None:
		frappe.local.conf.pop("royce_login", None)
	else:
		frappe.local.conf["royce_login"] = conf
	try:
		yield
	finally:
		frappe.local.path = old_path
		if old_conf is None:
			frappe.local.conf.pop("royce_login", None)
		else:
			frappe.local.conf["royce_login"] = old_conf


def render(conf=None, context=None, path="login"):
	with site(conf, path):
		return login_page.update_website_context(frappe._dict(context or {}))


class TestLoginPage(IntegrationTestCase):
	def test_other_pages_are_untouched(self):
		self.assertIsNone(render(path="about"))
		self.assertIsNone(render(path="update-password"))

	def test_default_needs_no_config(self):
		with patch.object(login_page, "default_company", return_value="Mwangaza Traders Ltd"):
			values = render()
		self.assertIn("royce-login", values["body_class"])
		self.assertIn('--royce-name:"Mwangaza Traders Ltd"', values["colocated_css"])
		self.assertIn(f"--royce-accent:{login_page.DEFAULT_ACCENT};", values["colocated_css"])
		self.assertNotIn("--royce-powered-by", values["colocated_css"])

	def test_config_overrides(self):
		values = render({"name": "Acme", "accent": "#B45309", "powered_by": "Powered by X"})
		css = values["colocated_css"]
		self.assertIn('--royce-name:"Acme"', css)
		self.assertIn("--royce-accent:#b45309;", css)
		self.assertIn('--royce-powered-by:"Powered by X"', css)

	def test_off_leaves_frappes_page(self):
		self.assertIsNone(render({"off": True}))

	def test_existing_context_is_kept(self):
		values = render({"name": "X"}, {"body_class": "lang-sw", "colocated_css": ".a{}"})
		self.assertTrue(values["body_class"].startswith("lang-sw "))
		self.assertTrue(values["colocated_css"].startswith(".a{}"))

	def test_name_cannot_break_out_of_the_style_element(self):
		values = render({"name": 'Evil"</style><script>alert(1)</script>'})
		css = values["colocated_css"]
		self.assertNotIn("<", css)
		self.assertNotIn('Evil"', css)
		self.assertEqual(css.count('"'), 2)  # just the string's own quotes

	def test_bad_colour_falls_back(self):
		values = render({"accent": "red;}body{display:none"})
		self.assertIn(f"--royce-accent:{login_page.DEFAULT_ACCENT};", values["colocated_css"])
		values = render({"accent": 123})
		self.assertIn(f"--royce-accent:{login_page.DEFAULT_ACCENT};", values["colocated_css"])

	def test_button_text_colour_follows_the_accent(self):
		self.assertEqual(login_page.ink_for("#0b2d52"), "#ffffff")
		self.assertEqual(login_page.ink_for("#fde047"), "#111827")

	def test_monogram_when_no_logo_is_set(self):
		with patch.object(login_page, "own_logo", return_value=""):
			values = render({"name": "Mwangaza Traders Ltd"})
		svg = base64.b64decode(values["logo"].split(",", 1)[1]).decode()
		self.assertIn(">MT</text>", svg)

	def test_own_logo_is_used(self):
		with patch.object(login_page, "own_logo", return_value="/files/acme.png"):
			values = render({"name": "X"})
		self.assertEqual(values["logo"], "/files/acme.png")

	def test_platform_logo_is_not_the_clients(self):
		# Provisioning puts the brand logo in both settings; a client's upload wins over it.
		brand = "/files/brand-logo-a57282959925.png"
		cases = [
			((brand, brand), ""),
			(("/files/lick.jpg", brand), "/files/lick.jpg"),  # desk logo uploaded
			((brand, "/files/site.png"), "/files/site.png"),  # website logo uploaded
			((None, None), ""),
		]
		for (navbar, website), expected in cases:
			with (
				self.subTest(navbar=navbar, website=website),
				patch.object(frappe, "get_cached_value", return_value=navbar),
				patch.object(frappe, "get_website_settings", return_value=website),
			):
				self.assertEqual(login_page.own_logo(), expected)

	def test_initials_skip_company_suffixes(self):
		self.assertEqual(login_page.initials("Acme Ltd"), "A")
		self.assertEqual(login_page.initials("The Green Grocers Limited"), "GG")
		self.assertEqual(login_page.initials("<>"), "?")

	def test_an_error_never_blocks_sign_in(self):
		# Any step can fail, not just reading the config: each falls back to Frappe's page.
		for step in ("get_settings", "default_company", "own_logo", "monogram", "css_string"):
			with self.subTest(step=step), patch.object(login_page, step, side_effect=Exception("boom")):
				self.assertIsNone(render({"powered_by": "x"}))


class TestStaffLogin(IntegrationTestCase):
	"""With a separate portal, the page is for staff and points everyone else to the portal."""

	def render_with_portal_conf(self, royce_portal_url=None, conf=None):
		old = frappe.local.conf.get("royce_portal_url")
		frappe.local.conf["royce_portal_url"] = royce_portal_url
		try:
			return render(conf or {})
		finally:
			frappe.local.conf["royce_portal_url"] = old

	def test_no_portal_no_note(self):
		values = self.render_with_portal_conf(None)
		self.assertNotIn("royce-staff-login", values["body_class"])
		self.assertNotIn("body_include", values)
		self.assertNotIn("--royce-heading", values["colocated_css"])

	def test_portal_from_the_portal_link(self):
		values = self.render_with_portal_conf("https://portal.example.ac.ke/")
		self.assertIn("royce-staff-login", values["body_class"])
		self.assertIn('--royce-heading:"Staff sign-in"', values["colocated_css"])
		self.assertIn('href="https://portal.example.ac.ke/"', values["body_include"])
		self.assertIn("Everyone else signs in on the portal.", values["body_include"])

	def test_own_note_and_address(self):
		values = self.render_with_portal_conf(
			None, {"portal_url": "https://campus.example.ac.ke", "portal_note": "Students <b>here</b>"}
		)
		self.assertIn('href="https://campus.example.ac.ke/"', values["body_include"])
		self.assertIn("Students &lt;b&gt;here&lt;/b&gt;", values["body_include"])

	def test_unsafe_address_is_ignored(self):
		for bad in ('https://x.example/"><script>', "javascript:alert(1)", "ftp://x.example"):
			values = self.render_with_portal_conf(bad)
			self.assertNotIn("body_include", values, bad)
