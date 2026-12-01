#!/bin/bash
# downloads + sha256 verify against HF LFS metadata
cd /opt/llama/models
HF=/opt/llama/venv/bin/hf
PY=/opt/llama/venv/bin/python
mkdir -p whisper
while read repo file; do
  [ -z "$repo" ] && continue
  dest=/opt/llama/models; [[ $file == ggml-*.bin ]] && dest=/opt/llama/models/whisper
  echo "$(date -Is) START $repo/$file"
  for try in 1 2 3; do
    $HF download "$repo" "$file" --local-dir "$dest" >/dev/null 2>>dl.err && break
    echo "retry $try $file"; sleep 10
  done
  exp=$($PY -c "from huggingface_hub import HfApi;i=HfApi().model_info('$repo',files_metadata=True);print([s.lfs.sha256 if s.lfs else '' for s in i.siblings if s.rfilename=='$file'][0])")
  got=$(sha256sum "$dest/$file" | cut -d' ' -f1)
  if [ "$exp" = "$got" ]; then echo "$(date -Is) OK $file sha256=$got"; else echo "$(date -Is) SHAFAIL $file exp=$exp got=$got"; fi
done < /opt/llama/models.txt
echo ALLDONE
