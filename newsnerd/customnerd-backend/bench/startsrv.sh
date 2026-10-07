# usage: startsrv.sh PORT FLAG MODE [FULLTEXT]
cd /tmp/nn/run
export OPENAI_API_KEY="$(cat /tmp/nn/.oai)"
NEWSNERD_AGENTIC=$2 NEWSNERD_FORCE_MODE=$3 NEWSNERD_FULLTEXT=${4:-1} exec /tmp/nn/venv/bin/python -c "import uvicorn,main;uvicorn.run(main.app,host='127.0.0.1',port=$1)"
