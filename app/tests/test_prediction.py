import os
import pytest
import stanza
from pathlib import Path
from service.classification_features import ClassificationFeatureExtractor
from service.classification_model import CoralCEFRModel

@pytest.mark.integration
def test_smoke_predict_real():
    # import stanza
    # stanza.download("en", model_dir="app/stanza_data")

    ROOT = Path(__file__).resolve().parents[1]

    model_path = Path(os.environ.get(
        "CEFR_MODEL_PATH",
        ROOT / "artifacts" / "coral_cefr_model.pkl",
    ))
    word2level_path = Path(os.environ.get(
        "WORDS_PATH",
        ROOT / "artifacts" / "word2level.pkl",
    ))
    stanza_dir = ROOT / "stanza_data"

    assert model_path.exists()
    assert word2level_path.exists()
    stanza_dir.mkdir(parents=True, exist_ok=True)
    stanza.download("en", model_dir=str(stanza_dir), processors="tokenize,pos,lemma", verbose=False)

    model = CoralCEFRModel.load(str(model_path))

    extractor = ClassificationFeatureExtractor(
        wordlist_path=str(word2level_path),
        stanza_dir=str(stanza_dir),
        embedder_name=model.embedder_name,
        embed_batch_size=16,
    )

    X = extractor.transform(["""
        Once upon a time there was a sweet little girl. Everyone who saw 
        her liked her, but most of all her grandmother, who did not know 
        what to give the child next. Once she gave her a little cap made 
        of red velvet. Because it suited her so well, and she wanted to 
        wear it all the time, she came to be known as Little Red Cap.
        One day her mother said to her, "Come Little Red Cap. Here is 
        a piece of cake and a bottle of wine. Take them to your grandmother. 
        She is sick and weak, and they will do her well. Mind your manners 
        and give her my greetings. Behave yourself on the way, and do not 
        leave the path, or you might fall down and break the glass, and 
        then there will be nothing for your sick grandmother.
        Do you think you can do that?"
        """])
    y = model.predict(X)

    assert X.shape == (1, extractor.feature_dim)
    assert y.shape == (1,)
