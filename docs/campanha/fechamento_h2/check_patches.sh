#!/bin/sh
# Applies each closing patch to a temporary index of its base (no worktree, no ref, nothing written in the repo).
set -u
D=/home/vinicius/code/hab-wt/h2-close/docs/campanha/fechamento_h2/patches
rc=0
for pair in "01-study-c-release-manifest-files.patch study-c" "01-study-c-release-manifest-files.patch 4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85" \
            "02-study-c-preregistro-c-secao6.patch study-c" "02-study-c-preregistro-c-secao6.patch 4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85" \
            "03-main-execucoes-fechamento-h2.patch main"; do
  set -- $pair
  idx=$(mktemp /tmp/h2-closing/idx.XXXXXX)
  GIT_INDEX_FILE=$idx git read-tree "$2" && GIT_INDEX_FILE=$idx git apply --check --cached "$D/$1"
  r=$?; echo "$1 on $2 ($(git rev-parse "$2")): exit $r"; [ $r -eq 0 ] || rc=1
  rm -f "$idx"
done
exit $rc
