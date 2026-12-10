using Toybox.Test;
using Toybox.Lang;

// What the watch uploads is what the server reads: sets keyed by exercise id
// with repsActual and completed, a hold's seconds as durationSeconds, a round
// step's count as rounds, a for-time clock as durationSec. Before, every set
// went up by name with "reps", and the analytics read none of them. Run with
// build.sh --test.

(:test)
function setsGoUpAsTheServerReadsThem(logger as Test.Logger) as Lang.Boolean {
    var squat = new WorkoutExercise({ "exerciseId" => "back_squat", "name" => "Back Squat", "slotType" => "sets_reps" }, {}, null);
    var plank = new WorkoutExercise({ "exerciseId" => "plank", "name" => "Plank", "slotType" => "static_hold" }, {}, null);
    var fran  = new WorkoutExercise({ "exerciseId" => "thruster", "name" => "Thruster", "slotType" => "for_time" }, {}, null);
    var cindy = new WorkoutExercise({ "exerciseId" => "pull_up", "name" => "Pull-up", "slotType" => "amrap" }, {}, null);
    var clean = new WorkoutExercise({ "name" => "KB Clean", "slotType" => "time_domain" }, {}, null);
    var list = [squat, plank, fran, cindy, clean];

    var logs = {
        "Back Squat" => [ { "reps" => 5, "weightKg" => 100, "rpe" => 8 }, { "reps" => 4, "weightKg" => 100, "rpe" => null } ],
        "Plank" => [ { "reps" => 45, "weightKg" => null, "rpe" => null } ],
        "Pull-up" => [ { "reps" => 19, "weightKg" => null, "rpe" => null } ],
        "KB Clean" => [ { "reps" => 102, "weightKg" => 24, "rpe" => null } ]
    };
    var outcomes = { "Thruster" => { "durationSec" => 298 } };
    var out = Wire.exercises(logs, outcomes, list);

    var sq = out["back_squat"]["sets"];
    Test.assertEqualMessage(sq.size(), 2, "keyed by exercise id");
    Test.assertEqual(sq[1]["setIndex"], 1);
    Test.assertEqual(sq[0]["repsActual"], 5);
    Test.assertEqual(sq[0]["weightKg"], 100);
    Test.assertEqual(sq[0]["completed"], true);
    Test.assertMessage(!sq[0].hasKey("reps"), "no bare reps");
    Test.assertEqualMessage(out["plank"]["sets"][0]["durationSeconds"], 45, "a hold's seconds");
    Test.assertMessage(!out["plank"]["sets"][0].hasKey("repsActual"), "a hold has no reps");
    Test.assertEqualMessage(out["thruster"]["durationSec"], 298, "a for-time clock");
    Test.assertEqualMessage(out["pull_up"]["rounds"], 19, "an AMRAP's rounds");
    Test.assertEqualMessage(out["pull_up"]["sets"].size(), 0, "rounds are not a set");
    Test.assertEqualMessage(out["KB Clean"]["sets"][0]["repsActual"], 102, "no id: the name stands");
    return true;
}

// Each step's window goes up keyed like its sets, in the session clock's
// seconds; a step with no time on it (skipped at once) is left out.
(:test)
function stepWindowsGoUpAsTheTimeline(logger as Test.Logger) as Lang.Boolean {
    var row = new WorkoutExercise({ "exerciseId" => "row", "name" => "Row", "slotType" => "time_domain" }, {}, null);
    var fran = new WorkoutExercise({ "exerciseId" => "thruster", "name" => "Thruster", "slotType" => "for_time" }, {}, null);
    var clean = new WorkoutExercise({ "name" => "KB Clean", "slotType" => "time_domain" }, {}, null);
    var out = Wire.timeline({ 0 => [row, 0, 900], 1 => [fran, 960, 1258], 2 => [clean, 1300, 1300] });
    Test.assertEqualMessage(out.size(), 2, "the empty step is left out");
    // Typed: `{}` alone is a dictionary of nulls to the checker, and
    // indexing its entries kept the whole test suite from compiling.
    var byId = {} as Lang.Dictionary<Lang.String, Lang.Dictionary>;
    for (var i = 0; i < out.size(); i += 1) { byId[out[i]["exerciseId"]] = out[i]; }
    var rowW = byId["row"];
    var franW = byId["thruster"];
    Test.assertMessage(rowW != null && franW != null, "both steps go up, keyed by exercise id");
    if (rowW != null && franW != null) {
        Test.assertEqual(rowW["startOffset"], 0);
        Test.assertEqual(rowW["endOffset"], 900);
        Test.assertEqualMessage(franW["startOffset"], 960, "keyed by exercise id");
    }
    return true;
}

// An interval step's rounds go up beside its seconds, and a timed kettlebell
// set's reps the athlete counted at the end as its one set beside its seconds:
// Wildman's EMOM rounds and cadence (reps over seconds), which the watch kept
// only as the step's window before.
(:test)
function intervalRoundsAndCountedRepsGoUp(logger as Test.Logger) as Lang.Boolean {
    var swing = new WorkoutExercise({ "exerciseId" => "kb_swing", "name" => "Swing", "slotType" => "emom" }, {}, null);
    var snatch = new WorkoutExercise({ "exerciseId" => "kb_snatch", "name" => "Snatch", "slotType" => "time_domain",
                                       "logs" => ["minutes", "reps"] }, {}, null);
    Test.assertMessage(snatch.asksReps() && !swing.asksReps(), "a step asks for reps only when its logs say so");
    var outcomes = { "Swing" => { "rounds" => 10, "durationSec" => 600 }, "Snatch" => { "durationSec" => 360 } };
    var logs = { "Snatch" => [ { "reps" => 84, "weightKg" => 16, "rpe" => null } ] };
    var out = Wire.exercises(logs, outcomes, [swing, snatch]);
    Test.assertEqualMessage(out["kb_swing"]["rounds"], 10, "an interval's rounds");
    Test.assertEqualMessage(out["kb_swing"]["durationSec"], 600, "and its seconds");
    Test.assertEqualMessage(out["kb_snatch"]["sets"][0]["repsActual"], 84, "the counted reps as its set");
    Test.assertEqualMessage(out["kb_snatch"]["durationSec"], 360, "beside the block's seconds");
    return true;
}

// The rounds of an interval left mid-work do not count the round in progress;
// left in a rest, or as the last work ran out, they do.
(:test)
function intervalRoundsCountOnlyFinishedWork(logger as Test.Logger) as Lang.Boolean {
    Test.assertEqualMessage(WorkoutController.intervalRoundsDone(4, true, 23), 3, "skipped mid-work");
    Test.assertEqualMessage(WorkoutController.intervalRoundsDone(4, false, 10), 4, "skipped in a rest");
    Test.assertEqualMessage(WorkoutController.intervalRoundsDone(10, true, 0), 10, "the last work ran out");
    Test.assertEqualMessage(WorkoutController.intervalRoundsDone(1, true, 40), 0, "never below zero");
    return true;
}

// Where the workout stands, as the phone follows it (src/live_workout.py):
// a set step says its sets, a round step its rounds, a rest its time left;
// a clock is sent only where the step has one running.
(:test)
function theLiveStateSaysWhereTheWorkoutStands(logger as Test.Logger) as Lang.Boolean {
    var squat = new WorkoutExercise({ "exerciseId" => "back_squat", "name" => "Back Squat", "slotType" => "sets_reps" }, {}, null);
    var plank = new WorkoutExercise({ "exerciseId" => "plank", "name" => "Plank", "slotType" => "static_hold" }, {}, null);
    var swing = new WorkoutExercise({ "exerciseId" => "swing", "name" => "Swing", "slotType" => "emom" }, {}, null);
    var cindy = new WorkoutExercise({ "exerciseId" => "pull_up", "name" => "Pull-up", "slotType" => "amrap" }, {}, null);
    var v = {
        "sessionId" => "1-Monday-0", "date" => "2026-12-04", "startedAt" => "2026-12-04T07:00:00Z",
        "at" => "2026-12-04T07:10:00Z", "status" => "running", "elapsedSec" => 600, "step" => 0,
        "sets" => 2, "rounds" => 3, "sideIsLeft" => true, "resting" => false, "restLeft" => 0, "restTotal" => 0,
        "restAdvances" => false, "stepSec" => 95, "holdSec" => null, "intRound" => 3, "intWork" => false,
        "intLeft" => null
    } as Lang.Dictionary<Lang.String, Lang.Object or Null>;

    var set = Wire.live(squat, v);
    Test.assertEqual(set["source"], "garmin");
    Test.assertEqualMessage(set["setsDone"], 2, "a set step says its sets");
    Test.assertMessage(!set.hasKey("stepSec") && !set.hasKey("rounds") && !set.hasKey("interval"), "sets have no clock");

    v["resting"] = true; v["restLeft"] = 45; v["restTotal"] = 120;
    var rest = Wire.live(squat, v);
    Test.assertEqualMessage(rest["restLeftSec"], 45, "a rest's time left");
    Test.assertEqual(rest["restTotalSec"], 120);
    Test.assertEqual(rest["restAdvances"], false);
    v["resting"] = false;

    Test.assertMessage(!Wire.live(plank, v).hasKey("stepSec"), "a hold not started has no clock");
    v["holdSec"] = 12;
    Test.assertEqualMessage(Wire.live(plank, v)["stepSec"], 12, "a hold's seconds so far");

    Test.assertMessage(!Wire.live(swing, v).hasKey("interval"), "no interval running");
    v["intLeft"] = 15;
    var iv = Wire.live(swing, v)["interval"] as Lang.Dictionary;
    Test.assertEqual(iv["round"], 3);
    Test.assertEqual(iv["work"], false);
    Test.assertEqual(iv["leftSec"], 15);

    var amrap = Wire.live(cindy, v);
    Test.assertEqualMessage(amrap["rounds"], 3, "a round step says its rounds");
    Test.assertEqualMessage(amrap["stepSec"], 95, "and its clock");
    Test.assertMessage(!amrap.hasKey("setsDone"), "rounds are not sets");

    v["status"] = "ended"; v["step"] = 4;
    var ended = Wire.live(null, v);
    Test.assertEqual(ended["status"], "ended");
    Test.assertMessage(!ended.hasKey("setsDone"), "past the last step: only where it stands");
    return true;
}

// Rounds of blocks: the controller keeps each round apart ("Wall ball#2",
// WorkoutController.logKey) and the upload merges them into the exercise — a
// set a round, in round order, the seconds summed.
(:test)
function roundsGoUpAsOneExercise(logger as Test.Logger) as Lang.Boolean {
    var ball = new WorkoutExercise({ "exerciseId" => "wall_ball", "name" => "Wall ball", "slotType" => "time_domain", "round" => 1 }, {}, null);
    var list = [ball];
    var logs = {
        "Wall ball#2" => [ { "reps" => 17, "weightKg" => 9, "rpe" => null } ],
        "Wall ball#1" => [ { "reps" => 20, "weightKg" => 9, "rpe" => null } ]
    };
    var outcomes = { "Wall ball#1" => { "durationSec" => 60 }, "Wall ball#2" => { "durationSec" => 58 } };
    var out = Wire.exercises(logs, outcomes, list);
    var sets = out["wall_ball"]["sets"];
    Test.assertEqualMessage(sets.size(), 2, "a set a round, under the exercise");
    Test.assertEqualMessage(sets[0]["repsActual"], 20, "round 1 first");
    Test.assertEqual(sets[1]["repsActual"], 17);
    Test.assertEqual(sets[1]["setIndex"], 1);
    Test.assertEqualMessage(out["wall_ball"]["durationSec"], 118, "the seconds summed");
    Test.assertEqual(WorkoutController.keyName("Wall ball#2"), "Wall ball");
    Test.assertEqual(WorkoutController.logKey(ball), "Wall ball#1");
    return true;
}
