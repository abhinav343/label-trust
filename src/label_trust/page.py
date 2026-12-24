"""Fill the page template with the results, wording included."""

import json
from datetime import date
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[2] / "page" / "template.html"


def _percent(value: float) -> str:
    return f"{value:.0%}"


def _ordinal(n: int) -> str:
    ending = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{ending}"


def _question_1(out: dict) -> dict:
    counts = out["counts"]
    share = {k: c["first_sn_like"] / c["objects"] for k, c in counts.items()}
    rows = {(e["rule"], e["night"]): e for e in out["evidence"]
            if e["compared_with"] == "quasar" and e["brightness"] == "all" and e.get("ratio")}
    label = {night: e for (rule, night), e in rows.items() if rule.startswith("CATS")}
    strict = {night: e for (rule, night), e in rows.items() if rule.startswith("Both")}
    first, last = label[1], label[max(label)]
    weak = first["high"] < 1.5
    text = (f"On its first labelled night, the classifier called {_percent(share['supernova'])} of real "
            f"supernovae a supernova. It also said so for {_percent(share['quasar'])} of known quasars.")
    text += (" So that first label tells you almost nothing." if weak else
             f" So a real supernova is {first['ratio']:.1f} times as likely to get it.")
    later = (f"Waiting helps a little. By the {_ordinal(last['night'])} labelled night the label is worth "
             f"{last['ratio']:.2f}×, against {first['ratio']:.2f}× on the first."
             if last["low"] > first["ratio"] else
             f"Waiting does not clearly help: the label is worth {last['ratio']:.2f}× on labelled "
             f"night {last['night']}, against {first['ratio']:.2f}× on the first.")
    if strict:
        s = strict[max(strict)]
        later += (f" Accepting only high scores from both of Fink's classifiers gives {s['ratio']:.2f}× on night "
                  f"{s['night']}, but misses {s['supernovae'] - s['supernovae_yes']} of {s['supernovae']} "
                  "real supernovae.")
    return {"q1_heading": "On night one, barely" if weak else "On night one, somewhat",
            "q1_answer": text, "q1_later": later}


def _question_2(out: dict) -> dict:
    quasar = out["duration"]["quasar"]
    curve = quasar["curve"]
    point = curve[min(10, len(curve)) - 1]
    night = point["night"]
    text = {
        "q2_night": str(night), "q2_update": _percent(point["update"]),
        "still_percent": _percent(1 - point["mind"] - point["update"]),
        "still_sentence": f"of quasars wrongly called supernovae still have that label on their "
                          f"{_ordinal(night)} labelled night. This allows for the ones not followed that long.",
        "q2_heading": "Wrong labels are slow to go" if point["mind"] < 0.5 else "Most wrong labels do go",
        "q2_answer": f"By the {_ordinal(night)} labelled night, the classifier had taken back about "
                     f"{_percent(point['mind'])} of its wrong labels "
                     f"({_percent(point['mind_low'])} to {_percent(point['mind_high'])}).",
        "q2_supernovae": "There are too few supernovae to show the same curve for right labels.",
    }
    if "supernova" in out["duration"]:
        real = out["duration"]["supernova"]
        dropped = real["outcomes"].get("changed its mind", 0)
        text["q2_supernovae"] = (
            f"It rarely takes back a right one: that happened to {dropped} of {real['objects']} supernovae. "
            "So a dropped label is a useful sign. A label that stays is not.")
    return text


def _prediction(p: dict) -> dict:
    question = "Can you tell tonight which wrong label will be gone the next time the classifier looks?"
    if not p["ready"]:
        return {
            "predict_heading": "Can you see it coming?",
            "predict_answer": f"{question} Not enough data yet.",
            "predict_detail": (
                f"<p>The test uses only later dates and objects the model has never seen. So far that part "
                f"holds {p['changes_in_test']} dropped labels, and I set a minimum of {p['changes_needed']}. "
                "When it gets there, the model is scored once, automatically, and the answer appears here "
                "whether it works or not.</p><p>To pass, it must beat a constant guess and also a cheat model "
                "that sees only the date and the position in the sky.</p>")}
    best = min(("logistic", "boosted trees"), key=lambda n: p["scores"][n]["log_loss"])
    won = p["scores"][best]["success"]
    rows = "".join(f"<tr><td>{name.capitalize()}</td><td>{s['log_loss']:.3f}</td></tr>"
                   for name, s in p["scores"].items())
    return {
        "predict_heading": "You can see it coming" if won else "You can't see it coming",
        "predict_answer": f"{question} " + (
            "Yes, better than chance." if won else "Not with these inputs. The model failed its test."),
        "predict_detail": (
            f"<p>Scored once, on {p['test']['nights']} later nights of {p['test']['objects']} objects the model "
            "had never seen. A smaller error is better.</p><table><thead><tr><th scope=\"col\">Model</th>"
            f"<th scope=\"col\">Error (log loss)</th></tr></thead><tbody>{rows}</tbody></table>")}


def render(out: dict) -> str:
    run, example, counts = out["runs"][-1], out["example"], out["counts"]
    day = date.fromisoformat(run["day"])
    slots = {
        "day": f"{day.day} {day:%B %Y}",
        "followed": f"{run['supernovae'] + run['neighbours']:,}",
        "used": f"{sum(c['objects'] for c in counts.values()):,}",
        "mag_gap": f"{counts['quasar']['median_first_mag'] - counts['supernova']['median_first_mag']:.1f}",
        "example_nights": str(len(example["nights"])), "example_id": example["object_id"],
        **_question_1(out), **_question_2(out), **_prediction(out["prediction"]),
        # "<" is escaped so that no value can close the script tag it sits in.
        "data": json.dumps(out, allow_nan=False).replace("<", "\\u003c"),
    }
    html = TEMPLATE.read_text(encoding="utf-8")
    for name, value in slots.items():
        html = html.replace("{{" + name + "}}", value)
    return html
