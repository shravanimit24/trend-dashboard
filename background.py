"""Animated login background: faint trend lines behind one forecast cone (plain SVG)."""
import base64
import math


def _points(x0, x1, base, seed, slope=0.05):
    return " ".join(
        f"{x},{base + math.sin(x*.012+seed)*30 + math.sin(x*.041+seed*2)*14 + math.sin(x*.11+seed*3)*6 - x*slope:.0f}"
        for x in range(x0, x1 + 1, 8))


def background_css() -> str:
    lines = "".join(
        f'<polyline pathLength="100" stroke-dasharray="100" points="{_points(0, 1440, y, s)}" fill="none" stroke="{c}" stroke-width="2" opacity=".3">'
        f'<animate attributeName="stroke-dashoffset" values="100;0;0" keyTimes="0;.8;1" dur="{d}s" repeatCount="indefinite"/></polyline>'
        for c, y, s, d in [("#4ade80", 180, 0, 9), ("#8ea2ff", 450, 2, 12), ("#f2c94c", 780, 4, 10)])
    history = _points(0, 900, 640, 1, 0.12)
    end = int(history.split()[-1].split(",")[1])
    cone = (
        '<clipPath id="c"><rect width="0" height="900"><animate attributeName="width" values="0;1440;1440" '
        'keyTimes="0;.75;1" dur="10s" repeatCount="indefinite"/></rect></clipPath><g clip-path="url(#c)">'
        f'<polyline points="{history}" fill="none" stroke="#4ade80" stroke-width="3"/>'
        f'<path d="M900 {end} Q1100 {end-160} 1440 {end-260} L1440 {end+80} Q1100 {end+40} 900 {end}Z" fill="#bb86fc" opacity=".22"/>'
        f'<path d="M900 {end} L1440 {end-90}" stroke="#bb86fc" stroke-width="3" stroke-dasharray="10 8"/></g>')
    grid = '<pattern id="g" width="60" height="60" patternUnits="userSpaceOnUse"><path d="M60 0H0V60" fill="none" stroke="#1c2231"/></pattern>'
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice">'
           f'{grid}<rect width="1440" height="900" fill="#0f121a"/><rect width="1440" height="900" fill="url(#g)"/>{lines}{cone}</svg>')
    data = base64.b64encode(svg.encode()).decode()
    return (f'<style>.stApp{{background:url("data:image/svg+xml;base64,{data}") center/cover fixed}}'
            '[data-testid="stHeader"]{background:transparent}.st-key-login_card{background:rgba(23,27,36,.93)}</style>')
