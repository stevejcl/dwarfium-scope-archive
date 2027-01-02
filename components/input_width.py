"""Width of a text field fitted to its content."""

import json


def fit_width_js(field, min_px: int, max_px: int, padding_px: int = 40) -> str:
    """JavaScript giving the ui.input `field` the width of its text, between
    min_px and max_px. The text comes from Python, as the page may not show the
    new value yet; the width goes to the whole field (.q-field), html_id being
    the <input> inside it."""
    text = field.value or field.props.get("placeholder") or ""
    return f"""
        (() => {{
            const input = document.getElementById({json.dumps(field.html_id)});
            const box = input && input.closest('.q-field');
            if (!box) return;
            const span = document.createElement('span');
            span.style.cssText = 'position:absolute;visibility:hidden;white-space:pre';
            span.style.font = window.getComputedStyle(input).font;
            span.textContent = {json.dumps(str(text))};
            document.body.appendChild(span);
            const width = Math.ceil(span.getBoundingClientRect().width) + {padding_px};
            span.remove();
            box.style.width = Math.min(Math.max(width, {min_px}), {max_px}) + 'px';
        }})();
    """
