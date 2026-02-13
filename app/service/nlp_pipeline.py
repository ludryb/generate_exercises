import os
import stanza

from typing import Optional


DEFAULT_STANZA_DIR = os.environ.get("STANZA_RESOURCES_DIR", "/app/stanza_data")

# Два пайплайна на процесс-воркер
_NLP_TOKENIZE: Optional["stanza.Pipeline"] = None
_NLP_TOKENIZE_POS_LEMMA: Optional["stanza.Pipeline"] = None


def get_nlp_tokenize() -> "stanza.Pipeline":
    """
    EN pipeline: processors="tokenize"
    Для exercise_model
    """
    global _NLP_TOKENIZE
    if _NLP_TOKENIZE is None:
        _NLP_TOKENIZE = stanza.Pipeline(
            "en",
            processors="tokenize",
            dir=DEFAULT_STANZA_DIR,
        )
    return _NLP_TOKENIZE


def get_nlp_tokenize_pos_lemma() -> "stanza.Pipeline":
    """
    EN pipeline: processors="tokenize,pos,lemma"
    Для classification_features
    """
    global _NLP_TOKENIZE_POS_LEMMA
    if _NLP_TOKENIZE_POS_LEMMA is None:
        _NLP_TOKENIZE_POS_LEMMA = stanza.Pipeline(
            "en",
            processors="tokenize,pos,lemma",
            tokenize_pretokenized=False,
            dir=DEFAULT_STANZA_DIR,
        )
    return _NLP_TOKENIZE_POS_LEMMA


def warmup() -> None:
    _ = get_nlp_tokenize()
    _ = get_nlp_tokenize_pos_lemma()
