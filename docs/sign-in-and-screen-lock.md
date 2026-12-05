# The sign-in page and the idle screen lock

**Who this is for:** the system manager who looks after the ERP.

## The sign-in page

The sign-in page shows your logo, your company's name and your colour. Set your logo in
**Website Settings > App Logo** (or **Navbar Settings > App Logo**); without one, the page shows
your company's initials.

When your organisation also has a portal (for applicants, students, suppliers or customers),
only staff sign in on this page:

- the heading says **Staff sign-in**;
- under the form, **Not staff?** sends everyone else to the portal, with a link to it.

![The sign-in page of an organisation with a portal](images/staff-sign-in.png)

Your engineer sets the portal's address and, if you want different wording, the note's text
(`royce_login` in the site's configuration: `portal_url`, `portal_note`). A site whose ERP
already knows its portal (`royce_portal_url`) shows the note without any extra setting.

There is no sign-up and no "log in with an email link": staff accounts are made by the system
manager, and staff sign in with their password.

## The idle screen lock

When someone walks away from a shared desk, the ERP locks itself.

- After a number of minutes without any mouse, keyboard or touch activity, the screen is
  covered and blurred. The user types **their own password** and carries on where they were:
  **unsaved work is still on the page**.
- Reloading the page or opening another tab doesn't get past the lock. Unlocking in one tab
  unlocks them all.
- Five wrong passwords log the user out. **Log out** on the lock does the same at once.

![The locked screen](images/screen-lock.png)

**Change the minutes:** **System Settings > Security > Idle Screen Lock (minutes)**. A new
site starts at 15. **0** switches the lock off.

Separately, **Session Expiry** (just above it) ends a login after a longer idle time; a new site
starts at 12 hours. After that, the user signs in again and unsaved work is lost.

## What a new site starts with

Set once, the first time the site is updated to this version. Anything you had already
changed stays as you set it, and later updates don't change your settings back.

| Setting | Starts at |
|---|---|
| Idle Screen Lock (minutes) | 15 (a hospital keeps the value it had in Kenya Health Settings) |
| Session Expiry | 12:00 (Frappe's own default is 170 hours) |
| Login with email link | off |
