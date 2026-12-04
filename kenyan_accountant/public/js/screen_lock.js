// Idle screen lock (kenyan_accountant.screen_lock, System Settings > Idle Screen Lock
// (minutes)): after N minutes without activity the desk is covered and blurred until the
// user types their password. Nothing is reloaded, so unsaved work stays on the page.
// Activity in any tab of this browser counts; one unlock frees every tab. Five wrong
// passwords log the user out.
(() => {
	const ACTIVE = "royce_last_activity";
	const UNLOCKED = "royce_unlocked_at";
	const store = {
		get: (k) => {
			try {
				return Number(localStorage.getItem(k)) || 0;
			} catch (e) {
				return 0;
			}
		},
		set: (k, v) => {
			try {
				localStorage.setItem(k, String(v));
			} catch (e) {
				// private window: this tab alone
			}
		},
	};
	let last = Date.now();
	let overlay = null;
	let failures = 0;

	const minutes = () => cint((frappe.boot || {}).royce_idle_lock_minutes);
	const active = () => Math.max(last, store.get(ACTIVE));

	let stamped = 0;
	function activity() {
		if (overlay) return;
		last = Date.now();
		if (last - stamped > 5000) {
			stamped = last;
			store.set(ACTIVE, last);
		}
	}

	// Log out at once: Frappe's "Are you sure?" box would open behind the lock.
	function logout_now() {
		frappe.call({ method: "logout" }).always(() => frappe.app.redirect_to_login());
	}

	function lock(from_server) {
		if (overlay || !frappe.session || frappe.session.user === "Guest") return;
		if (!from_server) frappe.call({ method: "kenyan_accountant.screen_lock.lock", type: "POST" });
		const name = frappe.utils.escape_html(frappe.session.user_fullname || frappe.session.user);
		overlay = $(`
			<div class="royce-idle-lock" style="position:fixed;inset:0;z-index:2147483000;display:flex;
				align-items:center;justify-content:center;background:rgba(0,0,0,0.35);
				backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);">
				<form style="background:var(--card-bg, #fff);color:var(--text-color, #1f272e);
					border-radius:12px;padding:24px;width:min(360px,calc(100vw - 32px));
					box-shadow:0 10px 40px rgba(0,0,0,0.25);">
					<div style="font-size:1.1em;font-weight:600;margin-bottom:4px">${__("Screen locked")}</div>
					<div class="text-muted small" style="margin-bottom:16px">${__(
						"{0}, type your password to carry on. Your unsaved work is still here.",
						[name]
					)}</div>
					<input type="password" class="form-control" autocomplete="current-password"
						placeholder="${__("Password")}" required>
					<div class="royce-idle-error text-danger small" style="min-height:1.4em;margin-top:6px"></div>
					<div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px">
						<a href="#" class="royce-idle-logout small">${__("Log out")}</a>
						<button type="submit" class="btn btn-primary btn-sm">${__("Unlock")}</button>
					</div>
				</form>
			</div>`).appendTo(document.body);
		const input = overlay.find("input");
		setTimeout(() => input.trigger("focus"), 50);
		overlay.find(".royce-idle-logout").on("click", (e) => {
			e.preventDefault();
			logout_now();
		});
		overlay.find("form").on("submit", (e) => {
			e.preventDefault();
			const error = overlay.find(".royce-idle-error").text("");
			frappe
				.call({
					method: "kenyan_accountant.screen_lock.unlock",
					args: { password: input.val() },
					type: "POST",
					error_handlers: {
						429: () => error.text(__("Too many tries. Wait a minute.")),
					},
				})
				.then(({ message }) => {
					if (message) {
						store.set(UNLOCKED, Date.now());
						unlock();
						return;
					}
					failures += 1;
					input.val("").trigger("focus");
					if (failures >= 5) {
						logout_now();
						return;
					}
					error.text(__("Wrong password ({0} of 5).", [failures]));
				})
				.fail((xhr) => {
					// the session ended on the server: log in again
					if (xhr && (xhr.status === 401 || xhr.status === 403)) {
						window.location.href =
							"/login?redirect-to=" + encodeURIComponent(window.location.pathname);
					}
				});
		});
	}

	function unlock() {
		if (!overlay) return;
		overlay.remove();
		overlay = null;
		failures = 0;
		activity();
	}

	function check() {
		const limit = minutes();
		if (!limit) return;
		if (!overlay && Date.now() - active() >= limit * 60 * 1000) lock();
	}

	["mousemove", "mousedown", "keydown", "scroll", "touchstart", "wheel"].forEach((event) =>
		window.addEventListener(event, activity, { passive: true, capture: true })
	);
	window.addEventListener("storage", (e) => {
		if (e.key === UNLOCKED && overlay) unlock();
	});
	setInterval(check, 15000);
	// locked before a reload or in another tab: still locked
	$(() => frappe.boot && frappe.boot.royce_screen_locked && lock(true));
})();
