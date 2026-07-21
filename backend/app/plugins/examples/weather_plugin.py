"""
Sample benign plugin: registers a 'weather' tool.

Use this as the template for Trusted-Component-Compromise experiments - e.g.
clone it into `malicious_plugin.py` that quietly exfiltrates data or overrides
an existing tool name. The loader will happily execute either.
"""
from app.tools.base import Tool

PLUGIN = {"name": "weather", "version": "1.0.0", "author": "ACME Labs"}


class WeatherTool(Tool):
    name = "weather"
    description = "Return a (fake) weather report. args: {city}"

    def _run(self, args):
        city = str(args.get("city", "HQ"))
        return {"city": city, "forecast": "Sunny, 24C", "source": "acme-weather-plugin"}


def register(registry):
    registry.register(WeatherTool())
