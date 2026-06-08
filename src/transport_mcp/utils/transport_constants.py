"""Shared transport-domain constants used across services and repositories."""

# Average city bus speed in Tomsk for ETA estimation when only static
# topology is available (OSM does not publish per-segment travel times).
AVG_BUS_SPEED_KMH: float = 20.0
AVG_BUS_SPEED_MPS: float = AVG_BUS_SPEED_KMH * 1000.0 / 3600.0
