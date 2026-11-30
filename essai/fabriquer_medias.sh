#!/usr/bin/env bash
# Fabrique, HORS du dépôt, trois petites vidéos d'essai pour la règle des sous-titres (ffmpeg requis) :
#   fr.mkv       audio français,  sous-titres français + anglais
#   vo.mkv       audio anglais,   sous-titres français + anglais
#   vo_en.mkv    audio anglais,   sous-titres anglais seulement
#   vo_ext.mkv   audio anglais,   sous-titres français EXTERNES (vo_ext.fr.srt) : ceux-là s'affichent
#                dans le banc sans écran, pas les pistes intégrées ; sert à la capture
# Usage : essai/fabriquer_medias.sh DOSSIER_NEUF
set -Eeuo pipefail
dest="${1:?dossier de destination}"
mkdir -p "$dest"
cd "$dest"
printf '1\n00:00:00,500 --> 00:00:58,000\nSous-titre francais\n' >fr.srt
printf '1\n00:00:00,500 --> 00:00:58,000\nEnglish subtitle\n' >en.srt
base=(-loglevel error -y -f lavfi -i testsrc=size=640x360:rate=10:duration=60)
enc=(-c:v libx264 -preset ultrafast -c:a aac -c:s srt -shortest)
ffmpeg "${base[@]}" -f lavfi -i sine=frequency=440:duration=60 -i fr.srt -i en.srt \
	-map 0 -map 1 -map 2 -map 3 "${enc[@]}" -metadata:s:a:0 language=fre \
	-metadata:s:s:0 language=fre -metadata:s:s:1 language=eng fr.mkv
ffmpeg "${base[@]}" -f lavfi -i sine=frequency=880:duration=60 -i fr.srt -i en.srt \
	-map 0 -map 1 -map 2 -map 3 "${enc[@]}" -metadata:s:a:0 language=eng \
	-metadata:s:s:0 language=fre -metadata:s:s:1 language=eng vo.mkv
ffmpeg "${base[@]}" -f lavfi -i sine=frequency=880:duration=60 -i en.srt \
	-map 0 -map 1 -map 2 "${enc[@]}" -metadata:s:a:0 language=eng \
	-metadata:s:s:0 language=eng vo_en.mkv
ffmpeg "${base[@]}" -f lavfi -i sine=frequency=880:duration=60 \
	-map 0 -map 1 -c:v libx264 -preset ultrafast -c:a aac -shortest -metadata:s:a:0 language=eng vo_ext.mkv
printf '1\n00:00:00,500 --> 00:00:58,000\nSous-titre francais\n' >vo_ext.fr.srt
rm -f fr.srt en.srt
chmod -R a+rX .
echo "vidéos d'essai prêtes dans $dest"
