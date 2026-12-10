"""Visuals looped on a channel (images, GIF, short videos), distinct from the animated backgrounds of the coach."""

from __future__ import annotations

from .base import Base, UidMixin, VisualAssetMixin


class Visual(UidMixin, VisualAssetMixin, Base):
    __uid_prefix__ = "vis"
    __tablename__ = "visuals"
