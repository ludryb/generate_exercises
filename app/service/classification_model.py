import joblib
import numpy as np

from dataclasses import dataclass
from queue import Empty, Queue
from threading import Event, Lock, Thread
from typing import Iterable, List, Optional, Sequence, Tuple, TypeVar
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from service.classification_features import ClassificationFeatureExtractor

DEFAULT_SENTENCE_LIMIT = 4

T = TypeVar("T")

def chunk(items: Sequence[T], batch_size: int) -> Iterable[List[T]]:
    for i in range(0, len(items), batch_size):
        yield list(items[i:i+batch_size])

@dataclass(frozen=True)
class PredictionResult:
    sentence: str
    level: str
    level_id: int
    index: int

@dataclass(frozen=True)
class CoralCEFRModel:
    scaler: StandardScaler
    models: Sequence[LogisticRegression]
    threshold: float
    cefr_labels: Sequence[str]
    embedder_name: Optional[str] = None
    expected_feature_dim: Optional[int] = None
    artifact_version: int = 1

    def _validate_config(self) -> None:
        if not self.cefr_labels:
            raise ValueError("cefr_labels must be non-empty")
        if len(set(self.cefr_labels)) != len(self.cefr_labels):
            raise ValueError("cefr_labels must be unique")

        k = len(self.cefr_labels)
        if len(self.models) != k - 1:
            raise ValueError(
                f"CORAL expects K-1 models for K labels, got models={len(self.models)} for K={k}"
            )
        if not (0.0 <= float(self.threshold) <= 1.0):
            raise ValueError(f"threshold must be in [0, 1], got {self.threshold}")

    def _validate_input(self, X_full: np.ndarray) -> np.ndarray:
        X_full = np.asarray(X_full)
        if X_full.ndim != 2:
            raise ValueError(f"X_full must be 2D array, got shape={X_full.shape}")
        if (self.expected_feature_dim is not None and 
            X_full.shape[1] != self.expected_feature_dim):
            raise ValueError(
                f"Unexpected feature dim: got {X_full.shape[1]}, expected {self.expected_feature_dim}"
            )
        return X_full

    def predict(self, X_full: np.ndarray) -> np.ndarray:
        X_full = self._validate_input(X_full)

        X_sc = self.scaler.transform(X_full)
        n_samples = X_sc.shape[0]
        num_thr = len(self.models)

        proba = np.empty((n_samples, num_thr), dtype=np.float32)
        for k, clf in enumerate(self.models):
            if not hasattr(clf, "classes_"):
                raise ValueError(f"Model at index {k} looks unfitted (missing classes)")
            proba[:, k] = clf.predict_proba(X_sc)[:, 1].astype(np.float32, copy=False)

        preds = (proba > float(self.threshold)).sum(axis=1)
        preds = np.clip(preds, 0, len(self.cefr_labels) - 1)
        return preds.astype(np.int32, copy=False)

    def label_index(self, label: str) -> int:
        try:
            return list(self.cefr_labels).index(label)
        except ValueError as exc:
            raise ValueError(f"Unknown CEFR label: {label}") from exc

    @classmethod
    def load(cls, path: str) -> "CoralCEFRModel":
        data = joblib.load(path)
        expected_feature_dim = data.get("expected_feature_dim", data.get("expected_dim"))
        artifact_version = int(data.get("artifact_version", 0))

        model = cls(
            scaler=data["scaler"],
            models=data["models"],
            threshold=float(data["threshold"]),
            cefr_labels=tuple(data["cefr_labels"]),
            embedder_name=data.get("embedder_name"),
            expected_feature_dim=expected_feature_dim,
            artifact_version=artifact_version,
        )
        model._validate_config()
        return model


class SentencePredictionService:
    """Batch-based selector for sentences that match a target CEFR level."""

    extractor: ClassificationFeatureExtractor

    def __init__(
        self,
        model: CoralCEFRModel,
        feature_extractor: ClassificationFeatureExtractor,
        *,
        batch_size: int = 16,
        sentence_limit: int = DEFAULT_SENTENCE_LIMIT,
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if sentence_limit < 1:
            raise ValueError("sentence_limit must be >= 1")

        self.model = model
        self.feature_extractor = feature_extractor
        self.batch_size = batch_size
        self.sentence_limit = sentence_limit

        if (self.model.expected_feature_dim is not None and 
            self.feature_extractor.feature_dim != self.model.expected_feature_dim):
            raise ValueError(
                "Feature dim mismatch between extractor and model: "
                f"extractor={self.feature_extractor.feature_dim}, model_expected={self.model.expected_feature_dim}"
            )

    def select_sentences(
            self, 
            sentences: Sequence[str], 
            target_level: str, 
            limit: int = 4
        ) -> List[str]:
        
        if limit < 1:
            raise ValueError("limit must be >= 1")
        if not sentences:
            return []

        target_idx = self.model.label_index(target_level)
        fallback_idx = max(target_idx - 1, 0)

        target_hits: List[str] = []
        fallback_hits: List[str] = []

        for batch in chunk(list(sentences), self.batch_size):
            X = self.feature_extractor.transform(batch)
            y = self.model.predict(X)

            for i, sent in enumerate(batch):
                lvl_id = int(y[i])
                if lvl_id == target_idx:
                    target_hits.append(sent)
                    if len(target_hits) >= limit:
                        return target_hits[:limit]
                elif lvl_id == fallback_idx and len(target_hits) < limit:
                    # collect fallback candidates
                    fallback_hits.append(sent)

        if len(target_hits) >= limit:
            return target_hits[:limit]

        need = limit - len(target_hits)
        return target_hits + fallback_hits[:need]


    def _classify_batch(self, batch: List[Tuple[int, str]]) -> List[PredictionResult]:
        idxs = [i for i, _ in batch]
        texts = [t for _, t in batch]

        X = self.feature_extractor.transform(texts)
        y = self.model.predict(X)
        labels = self.model.cefr_labels

        return [
            PredictionResult(sentence=texts[j], level=labels[int(y[j])], level_id=int(y[j]), index=idxs[j])
            for j in range(len(texts))
        ]

    @staticmethod
    def _chunk_indexed(sentences: Sequence[str], batch_size: int) -> Iterable[List[Tuple[int, str]]]:
        chunk: List[Tuple[int, str]] = []
        for idx, text in enumerate(sentences):
            chunk.append((idx, text))
            if len(chunk) >= batch_size:
                yield chunk
                chunk = []
        if chunk:
            yield chunk
