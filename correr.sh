set -e
R=bagasy-search/claudeyoutubevideos; D=D:/tmp_sesiones/claude/s/766925792884/scratchpad/entrega45
for s in le04 le05; do n=${s#le0}; c=E:/novelas_mapa2/ola21/novelas/laentrevista$n/$s/entrega/$s.mp4
  gh release create $s -R $R --title $s --notes "entrega $s" >/dev/null 2>&1 || true
  for k in 1 2 3; do gh release upload $s "$c" -R $R --clobber && break; sleep 20; done; echo "subido $s"; done
cd $D && git init -q && git checkout -q -b entrega-le45 && git add -A && git -c user.email=noreply@local -c user.name=farm commit -qm entrega-le45 && git push -qf https://github.com/$R.git entrega-le45:entrega-le45
echo empujado; sleep 60
for m in $(seq 1 80); do st=$(gh run list -R $R --branch entrega-le45 --limit 1 --json status,conclusion -q '.[0].status+" "+.[0].conclusion'); case "$st" in "completed "*) echo "run: $st"; break;; esac; sleep 30; done
for s in le04 le05; do n=${s#le0}; gh release download $s -R $R -p ${s}_entrega.mp4 -D E:/novelas_mapa2/ola21/novelas/laentrevista$n/$s/entrega --clobber && node C:/Users/bauti/Downloads/video2/scripts/check_entrega.mjs E:/novelas_mapa2/ola21/novelas/laentrevista$n/$s/entrega/${s}_entrega.mp4 | tail -2; done
