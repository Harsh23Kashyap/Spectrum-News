# usage: startsrv.sh PORT FLAG MODE [FULLTEXT]
cd /tmp/nn/run
export OPENAI_API_KEY="$(cat /tmp/nn/.oai)"
NEWSNERD_QUERY_LANGUAGE=en NEWSNERD_AGENTIC=$2 NEWSNERD_FORCE_MODE=$3 NEWSNERD_FULLTEXT=${4:-1} exec /tmp/nn/venv/bin/python /tmp/nn/eng/bench/serve.py "$1"
