import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from service.classification_model import CoralCEFRModel
def _make_dummy_model(feature_dim: int = 10, k_labels: int = 6) -> CoralCEFRModel:
    X = np.random.randn(50, feature_dim).astype(np.float32)
    y = (np.random.rand(50) > 0.5).astype(int)

    scaler = StandardScaler().fit(X)
    models = []
    for _ in range(k_labels - 1):
        clf = LogisticRegression(max_iter=50).fit(scaler.transform(X), y)
        models.append(clf)

    return CoralCEFRModel(
        scaler=scaler,
        models=models,
        threshold=0.5,
        cefr_labels=("A1","A2","B1","B2","C1","C2"),
        expected_feature_dim=feature_dim,
    )

def test_predict_shape():
    m = _make_dummy_model(feature_dim=10)
    X = np.random.randn(3, 10).astype(np.float32)
    y = m.predict(X)
    assert y.shape == (3,)
    assert y.dtype == np.int32

def test_predict_dim_mismatch():
    m = _make_dummy_model(feature_dim=10)
    X = np.random.randn(3, 11).astype(np.float32)
    with pytest.raises(ValueError):
        m.predict(X)
