"""Mixture-window simulator (SPEC I3).

A simulated window is a real South African background window (store I2) plus, for
most windows, one VTUAD passage reference (bank I1) whose time course, relative
channel and energy are varied as the organisers describe (FACTS F-11, F-12). The
target follows the official definition in ``vnoise.sim.target``.
"""

from vnoise.sim.target import added_present, share

__all__ = ["added_present", "share"]
