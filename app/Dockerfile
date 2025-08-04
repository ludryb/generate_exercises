FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt /app/
# COPY ./app/requirements.txt /app/requirements.txt
# RUN pip install --no-cache-dir -r requirements.txt

ENV GENSIM_DATA_DIR=/app/gensim_data
ENV STANZA_DATA_DIR=/app/stanza_data
ENV NLTK_DATA_DIR=/app/nltk_data
RUN mkdir -p $GENSIM_DATA_DIR $STANZA_DATA_DIR $NLTK_DATA_DIR
RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-client \
    build-essential \
    python3-dev \
    libffi-dev \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir --upgrade pip && pip install -r requirements.txt 
# gensim
RUN pip install gensim
# en_core_web_trf.load()
RUN python -m spacy download en_core_web_trf
# stanza.download('en')
RUN pip install stanza
RUN STANZA_RESOURCES_DIR=/app/stanza_data python -c "import stanza; stanza.download('en')"
# nltk.download('wordnet')
RUN python -m nltk.downloader -d $NLTK_DATA_DIR wordnet
# api.load('glove-wiki-gigaword-100')
RUN python -c "import os; os.environ['GENSIM_DATA_DIR'] = os.getenv('GENSIM_DATA_DIR'); \
import gensim.downloader as api; api.load('glove-wiki-gigaword-100', return_path=True)"


COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh


EXPOSE 8080

COPY . /app

ENTRYPOINT ["/entrypoint.sh"]
# CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8080"]
