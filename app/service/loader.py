import os
import stanza, en_core_web_trf, nltk.data
import gensim.downloader as api


os.environ['GENSIM_DATA_DIR'] = '/app/gensim_data'
stanza_path = os.environ.get('STANZA_RESOURCES_DIR', '/app/stanza_data')

try:
    nltk.data.find('corpora/wordnet')
except LookupError:
    nltk.download('wordnet')

if not os.path.exists(os.path.join(stanza_path, 'en')):
    os.environ['STANZA_RESOURCES_DIR'] = stanza_path
    stanza.download('en')

nlp = en_core_web_trf.load()
word2vec = api.load('glove-wiki-gigaword-100')
stanza_pipe = stanza.Pipeline(processors='tokenize', lang='en')