import random
import string
import requests
from nltk.corpus import wordnet
# from service.loader import nlp, word2vec, stanza_pipe

import os
import stanza, en_core_web_trf, nltk.data
import gensim.downloader as api


os.environ['GENSIM_DATA_DIR'] = '/app/gensim_data'
stanza_path = os.environ.get('STANZA_RESOURCES_DIR', '/app/stanza_data')

try:
    nltk.data.find('corpora/wordnet')
except LookupError:
    nltk.download('wordnet')

# if not os.path.exists(os.path.join(stanza_path, 'en')):
#     os.environ['STANZA_RESOURCES_DIR'] = stanza_path
#     stanza.download('en')
# stanza_pipe = stanza.Pipeline(processors='tokenize', lang='en')
stanza_pipe = stanza.Pipeline(
    processors='tokenize',
    lang='en',
    dir=stanza_path
)
nlp = en_core_web_trf.load()
word2vec = api.load('glove-wiki-gigaword-100')


class Model:
    def __init__(self, text) -> None:
        self.txt = text
        self.nlp = nlp
        self.word2vec = word2vec
        self.stanza_pipe = stanza_pipe


    def generate_wrong_sentences(self, sentence: str) -> list:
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
    
    def generate_exercise_1(self) -> dict:
        doc_nlp = self.stanza_pipe(self.txt)
        sentences = doc_nlp.sentences[random.randint(0, len(doc_nlp.sentences)-1)]

        while len(sentences.words) >= 10:
            sentences = doc_nlp.sentences[random.randint(0, 
                                                        len(doc_nlp.sentences)-1)]
        selected_sentence = ' '.join([word.text for word in sentences.words])
        options = self.generate_wrong_sentences(selected_sentence)

        return {
            "title": "Choose the correct sentence",
            "options": options,
            "answer": selected_sentence
        }

    def generate_wrong_words(self, verb: str) -> list:
        wrong_words = [verb]
        word_vector = self.word2vec[verb.lower()]

        for _ in range(3):
            similar_words = self.word2vec.similar_by_vector(word_vector, topn=5)
            random_word = random.choice(similar_words)[0]
            wrong_words.append(random_word)

        return wrong_words

    def get_sentence_with_gap(self, text: str, verb: str) -> 'str | None':
        sentences = [sent.text for sent in self.nlp(text).sents]
        for sentence in sentences:
            if verb in sentence:
                sentence_with_gap = sentence.replace(verb, '___')
                return sentence_with_gap
        return None

    def generate_exercise_2(self) -> dict:
        doc = self.nlp(self.txt)
        verbs = [token for token in doc if token.pos_ == 'VERB']
        if not verbs:
            raise ValueError("Нет глаголов в тексте для генерации упражнения.")
        verb = random.choice(verbs)
        options = self.generate_wrong_words(verb.text)
        sentence = self.get_sentence_with_gap(self.txt, verb.text)
        if sentence is None:
            raise ValueError("Failed to find a sentence with the verb")
        return {
            "title": "Find the verb in the sentence",
            "question": sentence,
            "options": options,
            "answer": verb.text
        }

    def get_random_word(self, sentences: list[str], attempt: int = 5) -> tuple[str, str]:
        for _ in range(attempt):
            sentence = random.choice(sentences)
            words = sentence.split()

            for word in words:
                word_without_punctuation = "".join(
                    char for char in word if char not in string.punctuation
                )
                if len(word_without_punctuation) >= 6:
                    return word_without_punctuation, sentence
        
        raise ValueError("Failed to find a word with at least 6 characters")
    
    def get_synonym(self, word: str) -> list:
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
        
    def shuffle_and_highlight_word(self, sentence, word):
        letters = list(word)
        random.shuffle(letters)
        mixed_word = ''.join(letters)
        highlighted_sentence = sentence.replace(word, 
                                                f"<strong>{mixed_word}</strong>")
        return highlighted_sentence
    def generate_exercise_3(self) -> dict:
        doc = self.nlp(self.txt)
        sentences = [sent.text for sent in doc.sents]
        word, sentence = self.get_random_word(sentences)
        synonym = self.get_synonym(word)
        return {
            "title": "Find the original word in the sentence: ",
            "question": self.shuffle_and_highlight_word(sentence, word),
            "options": synonym[:3],
            "answer": word
        }

    def generate_exercise_4(self) -> dict:
        doc = self.nlp(self.txt)
        sentences = [sent for sent in doc.sents if sent.text.strip().endswith('?')]
        if not sentences:
            raise ValueError("В тексте нет вопросительных предложений для упражнения 4.")
        question = random.choice(sentences)
        words = question.text.split()
        random.shuffle(words)
        sentence = ' '.join(words)
        
        return {
            "title": "Rearrange the sentence",
            "question": sentence,
            "answer": question.text
        }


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
