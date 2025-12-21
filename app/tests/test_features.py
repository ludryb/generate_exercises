import numpy as np
import pytest

from service.classification_features import ClassificationFeatureExtractor

class FakeEmbedder:
    def __init__(self, dim: int = 8) -> None:
        self._dim = dim

    def get_sentence_embedding_dimension(self) -> int:
        return self._dim

    def encode(self, texts, batch_size=16, show_progress_bar=False, convert_to_numpy=True):
        if isinstance(texts, str):
            texts = [texts]
        out = np.zeros((len(texts), self._dim), dtype=np.float32)
        for i, t in enumerate(texts):
            out[i, 0] = float(len(t))
        return out

class FakeNLP:
    # заглушка под stanza
    class _Word:
        def __init__(self, lemma: str, upos: str = "NOUN") -> None:
            self.lemma = lemma
            self.upos = upos

    class _Sent:
        def __init__(self, words) -> None:
            self.words = words

    def __call__(self, text: str):
        tokens = [t for t in text.lower().split() if t]
        words = [self._Word(lemma=t, upos="NOUN") for t in tokens]
        return type("Doc", (), {"sentences": [self._Sent(words)]})


@pytest.fixture
def extractor(monkeypatch):
    import service.classification_features as feats

    monkeypatch.setattr(feats, "get_sentence_embedder", lambda name=None, force_reload=False: FakeEmbedder(dim=8))
    monkeypatch.setattr(feats, "get_stanza_pipeline", lambda stanza_dir=None, force_reload=False: FakeNLP())
    monkeypatch.setattr(feats, "get_word2level", lambda wordlist_path=None, force_reload=False: {"hello": 0, "world": 1, "test": 2})

    return ClassificationFeatureExtractor(embedder_name="fake", embed_batch_size=16)

def test_transform_empty(extractor):
    X = extractor.transform([])
    assert X.shape == (0, extractor.feature_dim)
    assert X.dtype == np.float32

def test_transform_shapes(extractor):
    X = extractor.transform(["hello world", "test"])
    assert X.shape == (2, extractor.feature_dim)
    assert X.dtype == np.float32

def test_featurize_text_consistent(extractor):
    a = extractor.featurize_text("hello world")
    b = extractor.transform(["hello world"])[0]
    assert a.shape == (extractor.feature_dim,)
    assert b.shape == (extractor.feature_dim,)
