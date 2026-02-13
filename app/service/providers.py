from functools import lru_cache

from service.classification_model import SentencePredictionService, CoralCEFRModel
from service.classification_features import ClassificationFeatureExtractor
from service.business import Client, ClientFactory
from models.models import BaseUser


@lru_cache(maxsize=1)
def get_cefr_model() -> CoralCEFRModel:
    model_path = "artifacts/coral_cefr_model.pkl"
    return CoralCEFRModel.load(model_path)


@lru_cache(maxsize=1)
def get_feature_extractor() -> ClassificationFeatureExtractor:
    return ClassificationFeatureExtractor()


@lru_cache(maxsize=1)
def get_sentence_selector() -> SentencePredictionService:
    model = get_cefr_model()
    extractor = get_feature_extractor()
    return SentencePredictionService(
        model=model,
        feature_extractor=extractor,
        batch_size=16,
        sentence_limit=4,
    )


def make_client_factory(selector: SentencePredictionService | None = None) -> ClientFactory:
    selector = selector or get_sentence_selector()

    def factory(user: BaseUser) -> Client:
        return Client(user, sentence_selector=selector)

    return factory
