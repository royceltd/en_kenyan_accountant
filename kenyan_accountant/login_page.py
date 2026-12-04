"""Login page branding.

Restyles Frappe's own /login page with CSS: the site's logo, company name and colour on
a centred card. Frappe's form, its JavaScript and the sign-in, 2FA, email-link, reset and
social-login flows are not touched, so a Frappe upgrade cannot break sign-in through this
code; at worst a CSS selector stops matching and the page falls back towards Frappe's own
look.

Every site gets it with no setup. Optional overrides, in site_config.json:

    "royce_login": {
        "name": "Acme Traders Ltd", # defaults to the site's default Company
        "accent": "#0b6fd6",        # button and highlight colour, #rrggbb
        "powered_by": "...",        # one small line under the card, when set
        "portal_url": "https://...", # a separate portal for everyone who isn't staff
        "portal_note": "...",       # what the note under the form says (has a default)
        "off": true                 # Frappe's own login page instead
    }

When the site has a separate portal (portal_url, else the royce_portal_url the portal link
already uses), only staff sign in here: the heading says "Staff sign-in" and a note under the
form sends everyone else to the portal. That note is the one piece of markup added; if Frappe's
page changes, it sits under the card instead of inside it.

The logo is the client's own (Navbar Settings or Website Settings > App Logo), else a
monogram of the name's initials. The platform's brand logo, which provisioning puts in
both settings (/files/brand-logo-<hash>.png), doesn't count as the client's own. Nothing here names the platform (ADR-021).
The CSS lives in public/css/login_page.css and only matches under body.royce-login.
"""

import base64
import re

import frappe
from frappe import _
from frappe.utils import escape_html

DEFAULT_ACCENT = "#0b2d52"
HEX_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")


def update_website_context(context):
	"""Frappe hook (update_website_context). Runs for every web page; acts on /login only."""
	if getattr(frappe.local, "path", None) != "login":
		return None

	try:
		return branding(context)
	except Exception:
		# Branding must never stop anyone signing in: fall back to Frappe's page.
		frappe.log_error(title="Login page branding")
		return None


def branding(context):
	"""The context values that brand the login page; None when switched off."""
	settings = get_settings()
	if not settings:
		return None

	css_vars = {
		"--royce-accent": settings["accent"],
		"--royce-accent-ink": ink_for(settings["accent"]),
	}
	if settings["name"]:
		css_vars["--royce-name"] = css_string(settings["name"])
	if settings["powered_by"]:
		css_vars["--royce-powered-by"] = css_string(settings["powered_by"])
	if settings["portal_url"]:
		css_vars["--royce-heading"] = css_string(_("Staff sign-in"))
	root = ":root{" + "".join(f"{k}:{v};" for k, v in css_vars.items()) + "}"

	body_class = "royce-login royce-staff-login" if settings["portal_url"] else "royce-login"
	values = {
		"body_class": f"{context.get('body_class') or ''} {body_class}".strip(),
		"colocated_css": f"{context.get('colocated_css') or ''}\n{root}".strip(),
	}
	if settings["portal_url"]:
		values["body_include"] = (context.get("body_include") or "") + portal_note(settings)
	values["logo"] = own_logo() or monogram(settings["name"], settings["accent"])
	return values


def get_settings():
	"""The site's login settings, cleaned; None when switched off."""
	conf = frappe.local.conf.get("royce_login") or {}
	if not isinstance(conf, dict):
		conf = {}
	if conf.get("off"):
		return None

	accent = conf.get("accent")
	if not (isinstance(accent, str) and HEX_COLOUR.match(accent)):
		accent = DEFAULT_ACCENT

	return {
		"name": text(conf.get("name")) or default_company(),
		"accent": accent.lower(),
		"powered_by": text(conf.get("powered_by")),
		"portal_url": web_address(conf.get("portal_url") or frappe.local.conf.get("royce_portal_url")),
		"portal_note": text(conf.get("portal_note"), limit=200),
	}


def web_address(value):
	"""An http(s) address with nothing that could break out of an attribute, or ""."""
	value = text(value, limit=300).rstrip("/")
	if not re.match(r"^https?://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._~/-]*)?$", value):
		return ""
	return value


def portal_note(settings):
	"""Under the sign-in form: "Not staff?" and a link to the portal."""
	note = escape_html(settings["portal_note"] or _("Everyone else signs in on the portal."))
	return (
		'<div class="royce-portal-note" hidden>'
		f'<p class="royce-portal-note-title">{escape_html(_("Not staff?"))}</p>'
		f"<p>{note}</p>"
		f'<a href="{settings["portal_url"]}/">{escape_html(_("Go to the portal"))} &rarr;</a>'
		"</div>"
		"<script>(function(){var n=document.querySelector('.royce-portal-note');"
		"var c=document.querySelector('section.for-login .page-card');"
		"if(n){if(c)c.appendChild(n);n.hidden=false;}})();</script>"
	)


def default_company():
	company = frappe.db.get_single_value("Global Defaults", "default_company")
	if not company:
		company = frappe.db.get_value("Company", {}, "name", order_by="creation asc")
	return text(company)


PLATFORM_LOGO_PREFIX = "/files/brand-logo-"


def own_logo():
	"""The logo the client set (desk first, then website), or "" when there is only the
	platform's brand logo or none."""
	for logo in (
		frappe.get_cached_value("Navbar Settings", "Navbar Settings", "app_logo"),
		frappe.get_website_settings("app_logo"),
	):
		if isinstance(logo, str) and logo.strip() and not logo.startswith(PLATFORM_LOGO_PREFIX):
			return logo.strip()
	return ""


def text(value, limit=140):
	"""A single line of plain text, trimmed, or ""."""
	if not isinstance(value, str):
		return ""
	return " ".join(value.split())[:limit]


def css_string(value):
	"""value as a quoted CSS string that is also safe inside a <style> element."""
	out = []
	for ch in value:
		if ch.isalnum() or ch in " .,&'()-_@+/:!?":
			out.append(ch)
		else:
			out.append(f"\\{ord(ch):x} ")
	return '"' + "".join(out) + '"'


def ink_for(hex_colour):
	"""White or near-black text, whichever reads better on hex_colour (WCAG luminance)."""
	channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
	linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
	luminance = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
	contrast_white = 1.05 / (luminance + 0.05)
	contrast_dark = (luminance + 0.05) / 0.05
	return "#ffffff" if contrast_white >= contrast_dark else "#111827"


def initials(name):
	words = [w for w in re.split(r"[^A-Za-z0-9]+", name or "") if w]
	skip = {"ltd", "limited", "plc", "llc", "inc", "co", "company", "the", "and"}
	main = [w for w in words if w.lower() not in skip] or words
	return "".join(w[0] for w in main[:2]).upper() or "?"


def monogram(name, accent):
	"""A square SVG with the name's initials, as a data: URI (no file to upload)."""
	svg = (
		'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96">'
		f'<rect width="96" height="96" rx="22" fill="{accent}"/>'
		f'<text x="48" y="50" fill="{ink_for(accent)}" font-family="Inter,Arial,sans-serif" '
		'font-size="38" font-weight="700" text-anchor="middle" dominant-baseline="central">'
		f"{initials(name)}</text></svg>"
	)
	return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
