import os
import joblib
import numpy as np
import stanza
import textstat


from collections.abc import Iterable, Sequence
from sentence_transformers import SentenceTransformer
from pathlib import Path
from typing import Mapping


DEFAULT_STANZA_DIR = os.environ.get("STANZA_RESOURCES_DIR", "/app/stanza_data")

MODULE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = MODULE_DIR.parent
DEFAULT_WORDLIST_PATH = os.environ.get(
    "WORDS_PATH",
    str(PROJECT_ROOT / "artifacts" / "word2level.pkl"),
)

DEFAULT_EMBEDDER_NAME = os.environ.get("EMBEDDER_NAME", "BAAI/bge-small-en-v1.5")
TEXTSTAT_DIM: int = 13
EMBED_BATCH: int = 16

CEFR_LABELS: Sequence[str] = ("A1", "A2", "B1", "B2", "C1", "C2")
EMBEDDER_NAME: str = "BAAI/bge-small-en-v1.5"
TEXTSTAT_DIM: int = 13
EMBED_BATCH: int = 16



def embed_texts(
    model: SentenceTransformer,
    texts: Sequence[str],
    batch_size: int = EMBED_BATCH,
) -> np.ndarray:
    emb = model.encode(
        list(texts),
        batch_size=batch_size,
        show_progress_bar=False,
        convert_to_numpy=True,
    )
    return emb.astype(np.float32)


def compute_cefr_lexical_features_stanza(
    text: str,
    word2level: Mapping[str, int],
    nlp: stanza.Pipeline,
    num_levels: int | None = None,
) -> np.ndarray:
    num_levels = num_levels or len(set(word2level.values()))
    counts = np.zeros(num_levels, dtype=np.int32)

    total_tokens = 0
    levels_list: list[int] = []
    oov = 0

    doc = nlp(text)

    for sent in doc.sentences:
        for w in sent.words:
            if w.upos in {"PUNCT", "SYM"}:
                continue

            lemma = (w.lemma or "").lower().strip()
            if not lemma:
                continue

            total_tokens += 1

            lvl = word2level.get(lemma)
            if lvl is not None:
                counts[lvl] += 1
                levels_list.append(lvl)
            else:
                oov += 1

    if total_tokens == 0:
        return np.zeros(num_levels + 4, dtype=np.float32)

    shares = counts.astype(np.float32) / total_tokens

    if levels_list:
        arr = np.array(levels_list, dtype=np.float32)
        mean_level = arr.mean()
        max_level = arr.max()
        high_ratio = (arr >= 3).mean()
    else:
        mean_level = max_level = high_ratio = 0.0

    oov_share = oov / total_tokens

    return np.concatenate(
        [
            shares,
            np.array([mean_level, max_level, high_ratio, oov_share], dtype=np.float32),
        ]
    )


def compute_textstat_features(text: str) -> np.ndarray:
    if not isinstance(text, str) or len(text.strip()) == 0:
        return np.zeros(TEXTSTAT_DIM, dtype=np.float32)

    sentence_count = textstat.sentence_count(text)
    word_count = textstat.lexicon_count(text, removepunct=True)

    avg_sentence_length = word_count / sentence_count if sentence_count > 0 else 0.0

    avg_word_length = textstat.avg_letter_per_word(text)
    syllables_per_word = textstat.avg_syllables_per_word(text)

    flesch = textstat.flesch_reading_ease(text)
    fk_grade = textstat.flesch_kincaid_grade(text)
    fog = textstat.gunning_fog(text)
    smog = textstat.smog_index(text)
    ari = textstat.automated_readability_index(text)

    dale = textstat.dale_chall_readability_score(text)
    difficult = textstat.difficult_words(text)

    uniq_ratio = len(set(text.lower().split())) / max(word_count, 1)

    return np.array(
        [
            sentence_count,
            word_count,
            avg_sentence_length,
            avg_word_length,
            syllables_per_word,
            flesch,
            fk_grade,
            fog,
            smog,
            ari,
            dale,
            difficult,
            uniq_ratio,
        ],
        dtype=np.float32,
    )

class ClassificationFeatureExtractor:
    """API to build lexical + readability + embeddings) features"""

    def __init__(
        self,
        *,
        wordlist_path: str | None = None,
        stanza_dir: str | None = None,
        embedder_name: str | None = None,
        embed_batch_size: int = EMBED_BATCH,
    ) -> None:
        
        self.stanza_dir = stanza_dir or DEFAULT_STANZA_DIR
        self.wordlist_path = wordlist_path or DEFAULT_WORDLIST_PATH
        self.embedder_name = embedder_name or DEFAULT_EMBEDDER_NAME
        self.embed_batch_size = int(embed_batch_size)
        self.nlp = stanza.Pipeline(
            "en",
            processors="tokenize,pos,lemma",
            tokenize_pretokenized=False,
            dir=self.stanza_dir,
        )
        loaded = joblib.load(self.wordlist_path)
        if not isinstance(loaded, Mapping) or not loaded:
            raise ValueError(f"word2level artifact is invalid or empty: {self.wordlist_path}")
        self.word2level: Mapping[str, int] = {str(k): int(v) for k, v in loaded.items()}
        self.num_levels = int(max(self.word2level.values())) + 1
        self.cefr_dim = self.num_levels + 4
        self.embedder = SentenceTransformer(self.embedder_name)
        self.embed_dim = int(self.embedder.get_sentence_embedding_dimension())
        self.feature_dim = self.embed_dim + self.cefr_dim + TEXTSTAT_DIM


    def transform(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.feature_dim), dtype=np.float32)
        
        emb = self.embedder.encode(
            list(texts),
            batch_size=self.embed_batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
        ).astype(np.float32, copy=False)

        X_cefr = np.vstack(
            [compute_cefr_lexical_features_stanza(t, self.word2level, self.nlp, self.num_levels) for t in texts]
        ).astype(np.float32, copy=False)

        X_txt = np.vstack([compute_textstat_features(t) for t in texts]).astype(np.float32, copy=False)

        return np.concatenate([emb, X_cefr, X_txt], axis=1).astype(np.float32, copy=False)


