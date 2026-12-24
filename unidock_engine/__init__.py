"""Compatibility name for the upstream Uni-Dock dispatcher.

The upstream dispatcher imports unidock_engine.api.python.pipeline by name and
reads its version 0.4.8 to enable features. This package only re-exports
unidock_rattle.api.python.pipeline under that name. The project package is
unidock_rattle, version 0.1.0.
"""
