"""环境音：雨声 / 笔尖沙沙声（默认关闭）。"""
from __future__ import annotations

from ..config import asset_path

try:
    from PySide6.QtCore import QUrl
    from PySide6.QtMultimedia import QSoundEffect
    _HAVE_AUDIO = True
except Exception:  # pragma: no cover
    QSoundEffect = None
    QUrl = None
    _HAVE_AUDIO = False


class AmbientPlayer:
    def __init__(self):
        self._rain = None
        self._pen = None
        if _HAVE_AUDIO:
            try:
                self._rain = QSoundEffect()
                self._rain.setSource(QUrl.fromLocalFile(str(asset_path("sounds", "rain.wav"))))
                self._rain.setLoopCount(QSoundEffect.Infinite)
                self._pen = QSoundEffect()
                self._pen.setSource(QUrl.fromLocalFile(str(asset_path("sounds", "pen.wav"))))
                self._pen.setLoopCount(QSoundEffect.Infinite)
            except Exception:
                self._rain = self._pen = None

    def apply(self, enabled: bool, kind: str, volume: float) -> None:
        if self._rain is None or self._pen is None:
            return
        self.stop()
        eff = self._rain if kind == "rain" else self._pen
        eff.setVolume(max(0.0, min(1.0, float(volume))))
        if enabled:
            eff.play()

    def stop(self) -> None:
        for eff in (self._rain, self._pen):
            if eff is not None:
                eff.stop()

    def shutdown(self) -> None:
        self.stop()
