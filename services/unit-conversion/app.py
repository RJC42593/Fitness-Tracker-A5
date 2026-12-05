"""Convert weight, distance, and temperature measurements."""

import math
from flask import Flask, jsonify, request

app = Flask(__name__)


@app.post("/convert")
def convert():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(success=False, error="Send a JSON object."), 400

    value = data.get("value")
    try:
        valid_number = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        valid_number = False
    if not valid_number:
        return jsonify(success=False, error="value must be a finite JSON number."), 400

    source = data.get("from_unit")
    target = data.get("to_unit")
    if not isinstance(source, str) or not isinstance(target, str):
        return jsonify(success=False, error="from_unit and to_unit are required strings."), 400

    # Each pair has one conversion factor or temperature formula.
    factors = {("lb", "kg"): 0.45359237, ("kg", "lb"): 1 / 0.45359237,
               ("mi", "km"): 1.609344, ("km", "mi"): 1 / 1.609344}
    if (source, target) in factors:
        result = value * factors[source, target]
    elif (source, target) == ("F", "C"):
        result = (value - 32) * (5 / 9)
    elif (source, target) == ("C", "F"):
        result = value * (9 / 5) + 32
    elif source == target and source in ("lb", "kg", "mi", "km", "F", "C"):
        result = value
    else:
        return jsonify(success=False, error="Unsupported or incompatible unit pair."), 400

    if not math.isfinite(result):
        return jsonify(success=False, error="The converted value is too large."), 400
    return jsonify(success=True, value=result, unit=target)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5004)
