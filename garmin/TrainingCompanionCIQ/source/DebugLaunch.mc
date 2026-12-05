using Toybox.Lang;
using Toybox.Math;
using Toybox.WatchUi as Ui;
using Toybox.Timer;
using Toybox.Application.Storage;

// A demo build opened straight on one screen, for screenshots: nothing can press
// a button in the Connect IQ simulator from a script, and monkeydo passes no
// argument, so the screen is named at build time: build.sh --shot "<spec>" writes
// it into SPEC below in a staged copy of the sources, and it is reached here
// without a key. Not a property: the simulator keeps an app's properties from
// one build to the next. Only with the demo programmes on; SPEC is empty in the
// repository and in every other build.
//
//   prog=sof|kb|uphill   the demo programme
//   session=<n>          today's nth session (0 first)
//   start=1              open the workout and press START (no count-in)
//   step=<n>             move on n steps
//   ticks=<s>            then let s seconds pass
//   laps=<k>             then press LAP k times, lapTicks=<s> seconds after each
//   after=<s>            then let s more seconds pass
//   page=<0|1|2>         the workout's page: work, heart, steps
//   summary=<page>       save, then All Stats on summary|hr|zones|exercises
//   hr=<bpm>             the heart rate the workout reads (a slow wave around it)
//
// Views only, as DemoProgram: never reach this from the app class or the glance.
module DebugLaunch {

    const SPEC = "";

    // Seconds passed in one timer callback: a long fast-forward in one call
    // trips the watchdog ("Code Executed Too Long").
    const CHUNK = 40;

    var _done = false;
    var _ops = null;     // [[:ticks, n] | [:lap] | [:end]] still to run
    var _timer = null;
    var _ctl = null;
    var _view = null;
    var _delegate = null;
    var _spec = null;
    var _hr = 0;

    function spec() {
        var out = {};
        var rest = SPEC;
        while (rest.length() > 0) {
            var cut = rest.find(";");
            var part = (cut == null) ? rest : rest.substring(0, cut);
            rest = (cut == null) ? "" : rest.substring(cut + 1, rest.length());
            var eq = part.find("=");
            if (eq != null) { out[part.substring(0, eq)] = part.substring(eq + 1, part.length()); }
        }
        return out;
    }

    function on() { return DemoSession.enabled() && spec().size() > 0; }

    function num(s, key, fallback) {
        if (!s.hasKey(key)) { return fallback; }
        var n = s[key].toNumber();
        return (n == null) ? fallback : n;
    }

    // The heart rate a second into the session: a slow wave around `hr`, so the
    // gauge, the chart and the zones have something to draw.
    function heartRate(sec) {
        return _hr + (14.0 * Math.sin(sec / 45.0)).toNumber() + (sec % 7) - 3;
    }

    // Called once by the session list when it shows (SessionListView.onShow).
    function run(list) {
        if (_done || !on()) { return; }
        _done = true;
        var s = spec();
        _spec = s;
        // The simulator keeps the last shot's finished day: start from a day not done.
        Storage.deleteValue(DayLog.KEY);
        if (s.hasKey("prog")) { DemoProgram.select(s["prog"]); list.reloadDemo(); }
        list.select(num(s, "session", 0));
        if (!s.hasKey("start")) { return; }

        var pair = list.startFirstSession();
        var app = TrainingCompanionApp.instance();
        _ctl = (app != null) ? app.activeController : null;
        if (pair == null || _ctl == null) { return; }
        _view = pair[0];
        _delegate = pair[1];
        _hr = num(s, "hr", 0);
        if (_hr > 0) { _ctl.debugHr = new Lang.Method(DebugLaunch, :heartRate); }
        // A watch app has three timers, and the workout uses them (its clock, a
        // step's alert, the metronome): the metronome gives its one to ours.
        if (_ctl.metronomeOn()) { _ctl.toggleMetronome(); }
        _ctl.start();

        _ops = [[:begin], [:steps, num(s, "step", 0)], [:ticks, num(s, "ticks", 0)]];
        for (var k = 0; k < num(s, "laps", 0); k += 1) {
            _ops.add([:lap]);
            _ops.add([:ticks, num(s, "lapTicks", 0)]);
        }
        _ops.add([:ticks, num(s, "after", 0)]);
        _ops.add([:end]);
        _timer = new Timer.Timer();
        _timer.start(new Lang.Method(DebugLaunch, :onTimer), 50, true);
    }

    // One callback: a chunk of the op at the head of the queue.
    function onTimer() as Void {
        if (_ops == null || _ops.size() == 0) { stop(); return; }
        var op = _ops[0];
        if (op[0] == :begin) {
            // The count-in after START runs on the same clock.
            if (_ctl.isReady()) { tick(); return; }
        } else if (op[0] == :steps) {
            for (var i = 0; i < op[1]; i += 1) { _ctl.nextExercise(); }
            _view.bindRenderer();
        } else if (op[0] == :ticks) {
            var n = (op[1] > CHUNK) ? CHUNK : op[1];
            for (var j = 0; j < n; j += 1) { tick(); }
            op[1] -= n;
            if (op[1] > 0) { return; }
        } else if (op[0] == :lap) {
            _delegate.onBack();
        } else if (op[0] == :end) {
            finish();
        }
        _ops = _ops.slice(1, null);
    }

    function tick() {
        _ctl.onTick();
        _ctl.takeAlert();   // a step's alert would open over the page
    }

    function stop() {
        if (_timer != null) { _timer.stop(); }
        _timer = null;
    }

    function finish() {
        var s = _spec;
        _view.bindRenderer();
        _view.setPage(num(s, "page", 0));
        if (s.hasKey("summary")) {
            _ctl.finish();
            var app = TrainingCompanionApp.instance();
            if (app != null) { app.activeController = null; }
            var sv = new SummaryView(_ctl);
            Ui.switchToView(sv, new SummaryDelegate(sv, _ctl), Ui.SLIDE_IMMEDIATE);
            var id = s["summary"];
            sv.show(id.equals("hr") ? :hr : id.equals("zones") ? :zones
                : id.equals("exercises") ? :exercises : :summary);
        }
        Ui.requestUpdate();
    }
}
