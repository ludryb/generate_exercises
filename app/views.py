import random, os
import string
import requests
import stanza
import en_core_web_trf
import nltk.data
import gensim.downloader as api
from nltk.corpus import wordnet
from fastapi import FastAPI, UploadFile, Form, Request
from fastapi.responses import JSONResponse



os.environ['GENSIM_DATA_DIR'] = '/app/gensim_data'

NLP = en_core_web_trf.load()
WORD2VEC_MODEL = api.load('glove-wiki-gigaword-100')
NLP_STANZA = stanza.Pipeline(processors='tokenize', lang='en') 

try:
    nltk.data.find('corpora/wordnet')
except LookupError:
    nltk.download('wordnet')

stanza_path = os.environ.get('STANZA_RESOURCES_DIR', '/app/stanza_data')
if not os.path.exists(os.path.join(stanza_path, 'en')):
    os.environ['STANZA_RESOURCES_DIR'] = stanza_path
    stanza.download('en')

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "ok"}

def generate_exercise_1(text: str) -> dict:
    doc_nlp = NLP_STANZA(text)
    sentences = doc_nlp.sentences[random.randint(0, len(doc_nlp.sentences)-1)]
    while len(sentences.words) >= 10:
        sentences = doc_nlp.sentences[random.randint(0, 
                                                     len(doc_nlp.sentences)-1)]
    selected_sentence = ' '.join([word.text for word in sentences.words])
    options = generate_wrong_sentences(selected_sentence)

    return {'answer': selected_sentence, 'options': options}


def generate_wrong_sentences(sentence: str) -> list:
    
    unique_sentences = set()
    unique_sentences.add(sentence)
    words = sentence.split()
    first_word = words[0]
    remaining_words = words[1:]
    
    while len(unique_sentences) < 3:
        shuffled_words = random.sample(remaining_words, len(remaining_words))
        shuffled_sentence = first_word + " " + " ".join(shuffled_words)
        unique_sentences.add(shuffled_sentence)

    return list(unique_sentences)



def generate_exercise_2(text: str) -> dict:
    doc = NLP(text)
    verbs = [token for token in doc if token.pos_ == 'VERB']
    verb = random.choice(verbs)
    options = generate_wrong_words(verb.text)
    sentence = get_sentence_with_gap(text, verb.text)
    return {'sentence': sentence, 'answer': verb.text, 'options': options}


def generate_wrong_words(verb: str) -> list:
    wrong_words = [verb]
    word_vector = WORD2VEC_MODEL[verb.lower()]
    for _ in range(3):
        similar_words = WORD2VEC_MODEL.similar_by_vector(word_vector, topn=5)
        random_word = random.choice(similar_words)[0]
        wrong_words.append(random_word)

    return wrong_words


def get_sentence_with_gap(text: str, verb: str) -> 'str | None':
    sentences = [sent.text for sent in NLP(text).sents]
    for sentence in sentences:
        if verb in sentence:
            sentence_with_gap = sentence.replace(verb, '___')
            return sentence_with_gap
    return None



def generate_exercise_3(text: str) -> dict:
    doc = NLP(text)
    sentences = [sent.text for sent in doc.sents]
    word, sentence = get_random_word(sentences)
    synonym = get_synonym(word)
    return {'sentence': highlight_word(sentence, word), 
            'answer': word,
            'clue': synonym[:3]}

def get_random_word(sentences: list) -> tuple[str, str]:
    sentence = random.choice(sentences)
    words = sentence.split()
    
    for word in words:
        word_without_punctuation = "".join(
            char for char in word if char not in string.punctuation
        )
        if len(word_without_punctuation) >= 6:
            return word_without_punctuation, sentence
      
    return get_random_word(sentences)


def get_synonym(word: str) -> list:
    response = requests.get(f"https://api.datamuse.com/words?rel_syn={word}")
    synonyms = [item['word'] for item in response.json()]
    if response.status_code == 200:
        if synonyms == []:
            for syn in wordnet.synsets(word):
                for lemma in syn.lemmas():
                    synonyms.append(lemma.name())
            return synonyms
        return synonyms
    else:
        raise Exception(f'Failed to fetch synonyms. Status code: {response.status_code}')
    
def highlight_word(sentence, word):
    letters = list(word)
    random.shuffle(letters)
    mixed_word = ''.join(letters)
    highlighted_sentence = sentence.replace(word, 
                                            f"<strong>{mixed_word}</strong>")
    return highlighted_sentence

def generate_exercise_4(text: str) -> dict:
    doc = NLP(text)
    sentences = [sent for sent in doc.sents if sent.text.endswith('?')]
    question = random.choice(sentences)
    words = question.text.split()
    random.shuffle(words)
    sentence = ' '.join(words)
    return {'answer': question.text, 'sentence': sentence}

@app.post('/generate_exercises/')
async def exercises(file: UploadFile) -> dict:
    text = (await file.read()).decode('utf-8')
    return {'exercise_1': generate_exercise_1(text), 
            'exercise_2': generate_exercise_2(text), 
            'exercise_3': generate_exercise_3(text),
            'exercise_4': generate_exercise_4(text)}
