# usage: QFILE=... run2.sh PORT TAG [PAR]  (parallel per-question, skips finished)
P=$1; TAG=$2; PAR=${3:-3}; Q=${QFILE:-/tmp/nn/eng/bench/questions17.txt}; mkdir -p /tmp/nn/bench_out/$TAG
one(){ n=$1; CAT=$2; Q=$3; F=/tmp/nn/bench_out/$TAG/$n.json; [ -s $F ] && return
  S=$(curl -s -X POST localhost:$P/process_detailed_combined_query -F user_query="$Q" -F search_pubmed=true -F search_pmid=false -F search_pdf=false -F source_language=english -F factuality=high_or_very_high -F recency_days_max=14 | jq -r .session_id)
  for k in $(seq 1 80); do st=$(curl -s "localhost:$P/session_result?session_id=$S" | tee $F.tmp | jq -r .status); [ "$st" = completed ] && break; sleep 6; done
  jq -c --arg c "$CAT" --arg q "$Q" '{cat:$c,q:$q,result:.result}' $F.tmp > $F; rm -f $F.tmp; }
export -f one; export P TAG
n=0; while IFS='|' read -r CAT QQ; do n=$((n+1)); echo "$n|$CAT|$QQ"; done < $Q | xargs -P $PAR -I{} bash -c 'IFS="|" read -r n c q <<< "{}"; one "$n" "$c" "$q"'
echo done > /tmp/nn/bench_out/$TAG.done
