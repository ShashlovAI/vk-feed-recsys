"""Прогноз для одной пары зритель — клип без чтения сырых логов."""

import json
from pathlib import Path

import duckdb
import joblib
import pandas as pd


class UnknownClip(Exception):
    """Без длительности клипа нельзя выбрать поправку зрителя."""


class Predictor:
    def __init__(self, directory: Path):
        config = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        self.model = joblib.load(directory / "model.joblib")
        self.version = config["model_version"]
        self.prior = config["prior"]
        self.history_last_week = config["history_last_week"]
        with duckdb.connect(str(directory / "snapshot.duckdb"), read_only=True) as db:
            self.clips = db.sql("SELECT * FROM clips").df().set_index("item_id")
            self.viewers = db.sql("SELECT * FROM viewers").df().set_index("user_id")

        if config["features"] != self.model.feature_names_in_.tolist():
            raise ValueError("Признаки в manifest.json и в модели различаются")
        for table, size in [(self.clips, config["n_items"]), (self.viewers, config["n_users"])]:
            if not table.index.is_unique or len(table) != size:
                raise ValueError("Проверьте число строк и уникальность ID в snapshot.duckdb")

    def features(self, user_id: int, item_id: int) -> tuple[pd.DataFrame, bool]:
        if item_id not in self.clips.index:
            raise UnknownClip(item_id)
        clip = self.clips.loc[item_id]
        cold_start = user_id not in self.viewers.index
        if cold_start:
            viewer_mean, deviation = self.prior, 0.0
        else:
            viewer = self.viewers.loc[user_id]
            group = int(clip["duration_group"])
            viewer_mean = viewer["viewer_mean"]
            deviation = viewer[f"dev_{group}"]

        row = pd.DataFrame([{
            "duration": clip["duration"],
            "clip_mean": clip["clip_mean"],
            "author_mean": clip["author_mean"],
            "viewer_mean": viewer_mean,
            "viewer_duration_deviation": deviation,
        }])
        return row, cold_start

    def predict(self, user_id: int, item_id: int) -> tuple[float, bool]:
        row, cold_start = self.features(user_id, item_id)
        seconds = self.model.predict(row)[0]
        return float(seconds), cold_start
