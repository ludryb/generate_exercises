import os
import random
import requests
import nltk
import string
import logging

from dataclasses import dataclass
from typing import Optional, List, Callable, Sequence
from nltk.corpus import wordnet
from requests.exceptions import RequestException
from service.nlp_pipeline import get_nlp_tokenize
from service.nltk_utils import ensure_wordnet
from service.nltk_utils import ensure_wordnet

os.environ['GENSIM_DATA_DIR'] = '/app/gensim_data'

_STANZA_TOKENIZE = None
_SPACY_NLP = None
_WORD2VEC = None
_RESOURCES_READY = False
logger = logging.getLogger(__name__)


def warmup_exercise_resources() -> None:
    """
    Прогрев ресурсов
    """
    global _STANZA_TOKENIZE, _SPACY_NLP, _WORD2VEC, _RESOURCES_READY

    if _RESOURCES_READY:
        return
    ensure_wordnet(raise_on_error=True, copy_bundled=True)
    _STANZA_TOKENIZE = get_nlp_tokenize()
    import en_core_web_trf
    _SPACY_NLP = en_core_web_trf.load()
    import gensim.downloader as api
    _WORD2VEC = api.load("glove-wiki-gigaword-100")

    _RESOURCES_READY = True


def _get_stanza_tokenize():
    if _STANZA_TOKENIZE is None:
        warmup_exercise_resources()
    return _STANZA_TOKENIZE


def _get_spacy_nlp():
    if _SPACY_NLP is None:
        warmup_exercise_resources()
    return _SPACY_NLP


def _get_word2vec():
    if _WORD2VEC is None:
        warmup_exercise_resources()
    return _WORD2VEC


@dataclass(frozen=True)
class Exercise:
    title: str
    question: Optional[str]
    options: Optional[list[str]]
    answer: str
    level_sentence: str


class Model:
    """
    Генерирует упражнения из готовых предложений
    """
    def __init__(self, text: str) -> None:
        self.txt = text
        # Для работы с частями речи и разметкой используем spaCy,
        # а stanza держим отдельно для задач, где нужна только токенизация.
        self.spacy_nlp = _SPACY_NLP or _get_spacy_nlp()
        self.nlp = self.spacy_nlp
        self.word2vec = _WORD2VEC or _get_word2vec()
        self.stanza_pipe = _STANZA_TOKENIZE or _get_stanza_tokenize()


    def generate_wrong_sentences(self, sentence: str) -> list:
        unique_sentences: set[str] = {sentence}
        words = sentence.split()
        if len(words) < 3:
            # слишком короткое предложение
            return [sentence, sentence, sentence]

        first_word = words[0]
        remaining_words = words[1:]
        
        while len(unique_sentences) < 3:
            shuffled_words = random.sample(remaining_words, len(remaining_words))
            shuffled_sentence = first_word + " " + " ".join(shuffled_words)
            unique_sentences.add(shuffled_sentence)

        return list(unique_sentences)
    
    def generate_exercise_1(self, sentence: str) -> Exercise:
        options = self.generate_wrong_sentences(sentence)
        
        return Exercise(
            title="Choose the correct sentence",
            question=None,
            options=options,
            answer=sentence,
            level_sentence=sentence,
        )

    def generate_wrong_words(self, verb: str) -> list:
        wrong_words = [verb]
        word_vector = self.word2vec[verb.lower()]

        for _ in range(3):
            similar_words = self.word2vec.similar_by_vector(word_vector, topn=5)
            random_word = random.choice(similar_words)[0]
            wrong_words.append(random_word)

        return wrong_words

    def get_sentence_with_gap(self, text: str, verb: str) -> 'str | None':
        for sent in self.spacy_nlp(text).sents:
            s = sent.text
            if verb in s:
                return s.replace(verb, '___')
        return None

    def generate_exercise_2(self, sentence: str) -> Exercise:
        doc = self.spacy_nlp(sentence)
        verbs = [token for token in doc if token.pos_ == 'VERB']
        
        if not verbs:
            raise ValueError("No verbs in sentence")
        
        verb = random.choice(verbs)
        options = self.generate_wrong_words(verb.text)
        sentence = self.get_sentence_with_gap(self.txt, verb.text)
        
        if sentence is None:
            raise ValueError("Failed to find a sentence with the verb")
        
        return Exercise(
            title="Find the verb in the sentence",
            question=sentence,
            options=options,
            answer=verb.text,
            level_sentence=sentence,
        )
    
    def get_synonym(self, word: str) -> list:
        synonyms: List[str] = []
        try:
            response = requests.get(
                f"https://api.datamuse.com/words?rel_syn={word}",
                timeout=5,
            )
            if response.status_code == 200:
                synonyms = [synonym["word"] for synonym in response.json()]
            else:
                logger.warning(
                    "Datamuse returned status %s for word=%s, using WordNet fallback",
                    response.status_code,
                    word,
                )
        except RequestException as exc:
            logger.warning(
                "Datamuse unavailable for word=%s, using WordNet fallback: %s",
                word,
                exc,
            )

        if not synonyms:
            for syn in wordnet.synsets(word):
                for lemma in syn.lemmas():
                    synonyms.append(lemma.name())

        out: List[str] = []
        seen: set[str] = set()
        for s in synonyms:
            s_norm = s.lower().strip()
            if not s_norm or s_norm == word.lower().strip():
                continue
            if s_norm in seen:
                continue
            seen.add(s_norm)
            out.append(s)

        if not out:
            raise ValueError("No synonyms found")
        return out
    
    def _clean_word(self, word: str) -> str:
        return "".join(ch for ch in word if ch not in string.punctuation)

    def _pick_long_word(self, sentence: str, min_len: int = 6) -> str:
        words = [self._clean_word(w) for w in sentence.split()]
        words = [w for w in words if len(w) >= min_len]
        if not words:
            raise ValueError("No suitable long word in sentence")
        return random.choice(words)
    
    def generate_exercise_3(self, sentence: str) -> Exercise:
        word = self._pick_long_word(sentence, min_len=6)
        synonyms = self.get_synonym(word)

        letters = list(word)
        random.shuffle(letters)
        mixed_word = "".join(letters)
        question = sentence.replace(word, f"<strong>{mixed_word}</strong>")

        return Exercise(
            title="Find the original word in the sentence",
            question=question,
            options=synonyms[:3],
            answer=word,
            level_sentence=sentence,
        )


    def generate_exercise_4(self, sentence: str) -> Exercise:
        words = sentence.split()
        if len(words) < 3:
            raise ValueError("Sentence too short for rearrange")

        shuffled = words[:]
        random.shuffle(shuffled)
        question = " ".join(shuffled)
        
        return Exercise(
            title="Rearrange the sentence",
            question=question,
            options=None,
            answer=sentence,
            level_sentence=sentence,
        )

ExerciseFactory = Callable[[str], Exercise]

def _build_with_sentence_fallback(
    sentences: Sequence[str],
    factory: ExerciseFactory,
) -> Exercise:
    """
    Пробуем сгенерировать упражнение на каждом предложении по очереди
    """
    last_err: Optional[Exception] = None
    for s in sentences:
        s = (s or "").strip()
        if not s:
            continue
        try:
            return factory(s)
        except Exception as e:
            last_err = e
            continue

    raise RuntimeError(f"Failed to build exercise with provided sentences: {last_err!r}")


def generate_4_exercises_from_selected_sentences(
    model: Model,
    selected_sentences: Sequence[str],
) -> List[Exercise]:

    pool = [s.strip() for s in selected_sentences if (s or "").strip()]
    if not pool:
        raise ValueError("No sentences were provided for generation")

    def shuffled_pool() -> List[str]:
        tmp = pool[:]
        random.shuffle(tmp)
        return tmp

    ex1 = _build_with_sentence_fallback(shuffled_pool(), model.generate_exercise_1)
    ex2 = _build_with_sentence_fallback(shuffled_pool(), model.generate_exercise_2)
    ex3 = _build_with_sentence_fallback(shuffled_pool(), model.generate_exercise_3)
    ex4 = _build_with_sentence_fallback(shuffled_pool(), model.generate_exercise_4)

    return [ex1, ex2, ex3, ex4]


text = """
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
"""

def main():
    model = Model(text)

    print("\n=== Упражнение 1 ===")
    try:
        print(model.generate_exercise_1())
    except Exception as e:
        print("Ошибка:", e)

    print("\n=== Упражнение 2 ===")
    try:
        print(model.generate_exercise_2())
    except Exception as e:
        print("Ошибка:", e)

    print("\n=== Упражнение 3 ===")
    try:
        print(model.generate_exercise_3())
    except Exception as e:
        print("Ошибка:", e)

    print("\n=== Упражнение 4 ===")
    try:
        print(model.generate_exercise_4())
    except Exception as e:
        print("Ошибка:", e)

if __name__ == "__main__":
    main()
