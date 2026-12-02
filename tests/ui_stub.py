"""Stand-in Streamlit + Plotly so the dashboard script can be executed in tests without
installing or launching them. It checks that every code path runs (no NameError,
wrong column, bad pandas call, ...). It does NOT check how the page looks.

Widgets return their default value unless overridden in CONFIG by label."""
from __future__ import annotations

import functools
import sys
import types

CONFIG: dict = {}
CALLS: list = []


def _choice(label, default):
    return CONFIG.get(label, default)


class _Block:
    """Anything with st.* methods: the page, sidebar, a column, a tab, an expander."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    # --- layout
    def columns(self, spec, **kw):
        n = spec if isinstance(spec, int) else len(spec)
        return [_Block() for _ in range(n)]

    def tabs(self, labels):
        return [_Block() for _ in labels]

    def expander(self, *a, **kw):
        return _Block()

    # --- widgets
    def radio(self, label, options, index=0, **kw):
        return _choice(label, list(options)[index])

    def slider(self, label, min_value=None, max_value=None, value=None, step=None, **kw):
        v = _choice(label, value)
        assert min_value is None or min_value <= v <= max_value, (label, v)
        return v

    def select_slider(self, label, options=(), value=None, format_func=str, **kw):
        options = list(options)
        for o in options[:3]:
            format_func(o)
        v = _choice(label, value if value is not None else options[0])
        assert v in options, label
        return v

    def multiselect(self, label, options, default=None, format_func=str, **kw):
        for o in options:
            format_func(o)
        v = _choice(label, list(default or []))
        assert all(x in options for x in v)
        return v

    def toggle(self, label, value=False, **kw):
        return _choice(label, value)

    def button(self, label, **kw):
        return _choice(label, False)

    # --- output (record and ignore)
    def _out(self, name):
        def f(*a, **kw):
            CALLS.append((name, a[:1]))
        return f

    def __getattr__(self, name):
        if name in ("title", "caption", "markdown", "metric", "info", "warning", "success", "error",
                    "subheader", "dataframe", "plotly_chart", "image", "write"):
            return self._out(name)
        raise AttributeError(name)


def _cache(func=None, **kw):
    def deco(f):
        memo = {}

        @functools.wraps(f)
        def wrapper(*a):
            key = (f.__name__,) + a
            if key not in memo:
                memo[key] = f(*a)
            return memo[key]
        return wrapper
    return deco(func) if callable(func) else deco


def install():
    st = types.ModuleType("streamlit")
    page = _Block()
    for name in ("columns", "tabs", "expander", "radio", "slider", "select_slider", "multiselect",
                 "toggle", "button"):
        setattr(st, name, getattr(page, name))
    for name in ("title", "caption", "markdown", "metric", "info", "warning", "success", "error",
                 "subheader", "dataframe", "plotly_chart", "image", "write"):
        setattr(st, name, page._out(name))
    st.sidebar = _Block()
    st.set_page_config = lambda **kw: None
    st.cache_data = _cache
    st.cache_resource = _cache
    sys.modules["streamlit"] = st

    class _Fig:
        def __init__(self, data=None, **kw):
            self.data = list(data) if isinstance(data, (list, tuple)) else ([data] if data else [])

        def add_trace(self, trace, row=None, col=None):
            assert isinstance(trace, _Trace)
            self.data.append(trace)

        def __getattr__(self, name):
            if name in ("add_annotation", "add_vline", "add_hline", "update_layout", "update_yaxes",
                        "update_xaxes", "update_annotations"):
                return lambda *a, **kw: None
            raise AttributeError(name)

    class _Trace:
        def __init__(self, **kw):
            for k, v in kw.items():
                if k in ("x", "y") and v is not None:
                    len(v)  # must be a sequence
            self.kw = kw

    go = types.ModuleType("plotly.graph_objects")
    go.Figure, go.Scatter, go.Bar = _Fig, type("Scatter", (_Trace,), {}), type("Bar", (_Trace,), {})
    sub = types.ModuleType("plotly.subplots")
    sub.make_subplots = lambda rows=1, cols=1, **kw: _Fig()
    plotly = types.ModuleType("plotly")
    plotly.graph_objects, plotly.subplots = go, sub
    sys.modules.update({"plotly": plotly, "plotly.graph_objects": go, "plotly.subplots": sub})
