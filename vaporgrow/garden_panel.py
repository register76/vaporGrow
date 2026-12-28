"""Render only the approved garden configuration and registered plant labels."""
import json
from html import escape

from vaporgrow.garden_setup import BED, SITE, SPRING, TOMATOES, ZONE


def panel(seasons, targets=None):
    if not seasons:
        return ""
    metadata = escape(json.dumps(targets or {}))
    choices = []
    for season, plants in seasons.items():
        options = ['<option value="">Whole bed</option>']
        for code, variety in plants.items():
            options.append(f'<option value="{escape(code)}">{escape(code)} · {escape(variety)}</option>')
        plan = ""
        if season == SPRING:
            pending = [code for code in TOMATOES if code not in plants]
            if pending:
                plan = f'<p>Italian Heirloom · Planned {", ".join(pending)}</p>'
            if not any(code.startswith("BAS-") for code in plants):
                plan += '<p>Genovese basil · Quantity undecided</p>'
        choices.append(f"""<details{" open" if not choices else ""}>
            <summary>{escape(season)} · {len(plants)} registered</summary>
            {plan}
            <label>Target <select data-season="{escape(season)}">{"".join(options)}</select></label>
        </details>""")
    return f"""<section id="garden" data-targets="{metadata}" aria-labelledby="garden-heading">
        <h2 class="section-heading" id="garden-heading" tabindex="-1">{SITE} <span>{BED}</span></h2>
        <div class="card">
            <div class="bed-info"><strong>4 × 8 ft</strong>Raised bed · Eastern time</div>
            {"".join(choices)}
        </div>
    </section>"""
