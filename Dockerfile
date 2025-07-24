FROM python:3.10-slim

WORKDIR /app

COPY ./requirements.txt /app/

RUN pip install --upgrade pip && pip install -r requirements.txt && pip install gensim
# en_core_web_trf.load()
RUN python -m spacy download en_core_web_trf
# stanfordnlp.download('en')
RUN python -c "import stanfordnlp; stanfordnlp.download('en')"
# nltk.download('wordnet')
RUN python -m nltk.downloader wordnet
# api.load('glove-wiki-gigaword-100')
RUN python -c "import gensim.downloader as api; api.load('glove-wiki-gigaword-100')"

EXPOSE 8080

COPY ./app /app
