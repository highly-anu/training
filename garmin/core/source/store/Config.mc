using Toybox.Application;
using Toybox.Time;
using Toybox.Time.Gregorian;

// Central constants + storage keys. Mirrors the iOS app's UserDefaults keys where
// it helps keep the two companions conceptually aligned.
//
// (:background) as well as (:glance): the manifest holds the Background permission
// but nothing runs in the background yet, and with no annotated code the compiler
// loads the WHOLE app as the background image, which outgrew the 64 KB background
// limit. Annotating this module confines the background image to it.
(:glance, :background)
module Config {
    // Must match src/device_store.py TOKEN_PREFIX and the backend routes.
    const TOKEN_PREFIX = "ciqdev_";

    // Storage keys (Application.Storage).
    const KEY_DEVICE_TOKEN   = "deviceToken";
    const KEY_CLAIMED        = "claimed";
    const KEY_TODAY_SESSION  = "todaySession";   // cached today-session JSON dict
    const KEY_TODAY_DATE     = "todaySessionDate";
    const KEY_TODAY_GLANCE   = "todayGlance";     // GlanceCache: the slim copy the glance reads
    const KEY_WEEK           = "weekAhead";       // today and the six days after it ({offset, title, sessions})
    const KEY_UPLOAD_BUFFER  = "uploadBuffer";    // array of pending upload dicts
    const KEY_READINESS      = "readiness";       // cached /health/readiness dict
    const KEY_LAST_SYNC      = "lastSync";        // { "code", "at" } of the last today-session request
    // The hour after which a finished day's glance previews tomorrow.
    const GLANCE_EVENING_HOUR = 18;
    const KEY_WELLNESS_PENDING = "wellnessPending"; // one wellness reading the server never got
    const KEY_WELLNESS_SENT_AT = "wellnessSentAt";  // epoch seconds of the last accepted post

    // Opening the app more often than this sends no new wellness reading.
    const WELLNESS_MIN_GAP_SEC = 15 * 60;

    // Poll cadence for pairing status (ms).
    const PAIR_POLL_MS = 3000;

    // Seconds between captured GPS track points during cardio sessions.
    const GPS_STRIDE_SEC = 5;

    // Consecutive seconds outside the prescribed HR zone before a drift alert fires.
    const HR_DRIFT_HOLD_SEC = 15;

    // Default per-modality rest seconds — mirrors ios/.../WatchSessionManager.swift
    // modalityRestDefaults, used only when the backend omits a value.
    function defaultRestSec(modality) {
        var m = {
            "max_strength" => 240, "relative_strength" => 180, "strength_endurance" => 90,
            "power" => 240, "aerobic_base" => 0, "anaerobic_intervals" => 120,
            "mixed_modal_conditioning" => 60, "mobility" => 30, "movement_skill" => 30,
            "durability" => 0, "combat_sport" => 0, "rehab" => 30
        };
        return m.hasKey(modality) ? m[modality] : 60;
    }

    // The athlete's own day as "YYYY-MM-DD". The watch sends it with every
    // today-session request, so the server answers for this day rather than for
    // its UTC one, and every cache is stamped and checked with it.
    function localDate() {
        var i = Gregorian.info(Time.now(), Time.FORMAT_SHORT);
        return i.year.format("%04d") + "-" + i.month.format("%02d") + "-" + i.day.format("%02d");
    }

    function apiBaseUrl() {
        var url = Application.Properties.getValue("apiBaseUrl");
        if (url == null || url.length() == 0) {
            return "https://training-api.fly.dev/api";
        }
        return url;
    }

    // Value encoded in the pairing QR: the page that claims the code, so a scan
    // is one tap. The server names it with the code (`served`); the webBaseUrl
    // property overrides that for a dev server. With neither, the raw code
    // (still scannable, just not a link).
    function pairQrValue(code, served) {
        var web = Application.Properties.getValue("webBaseUrl");
        if (web != null && web.length() > 0) {
            return web + "/pair?code=" + code;
        }
        if (served != null && served.length() > 0) {
            return served;
        }
        return code;
    }
}
