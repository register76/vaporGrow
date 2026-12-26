"""Render only the approved garden configuration and registered plant labels."""
from html import escape

from garden_setup import BED, SITE, SPRING, TOMATOES, ZONE


def panel(seasons):
    if not seasons:
        return ""
    choices = []
    for season, plants in seasons.items():
        options = ['<option value="">Whole bed</option>']
        for code, variety in plants.items():
            options.append(f'<option value="{escape(code)}">{escape(code)} · {escape(variety)}</option>')
        plan = ""
        if season == SPRING:
            pending = [code for code in TOMATOES if code not in plants]
            if pending:
                plan = f'<p>Planned Italian Heirloom tomatoes · {", ".join(pending)}</p>'
            if not any(code.startswith("BAS-") for code in plants):
                plan += '<p>Genovese basil · Count open</p>'
        choices.append(f"""<details{" open" if not choices else ""}>
            <summary>{escape(season)} · {len(plants)} registered</summary>
            {plan}
            <label>Garden target <select data-season="{escape(season)}">{"".join(options)}</select></label>
        </details>""")
    return f"""<section aria-labelledby="garden-heading">
        <h2 class="section-heading" id="garden-heading">{SITE} · {BED}</h2>
        <div class="card">
            <p>4 × 8 ft · {ZONE} · Planned devices VG-001 / VL-001</p>
            {"".join(choices)}
        </div>
    </section>"""
