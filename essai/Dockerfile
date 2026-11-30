# Banc d'essai de bout en bout : Kodi 21 (Debian 13) sans écran. Voir README, « Essai dans un vrai Kodi ».
# Sortie audio « null » (asound.conf) : sans elle Kodi n'émet jamais onAVStarted (pas de carte son).
FROM debian:trixie
RUN apt-get update -qq \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
      kodi xvfb imagemagick xdotool curl python3 ca-certificates mesa-utils libgl1-mesa-dri \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -m kodi \
 && printf 'pcm.!default { type null }\n' > /etc/asound.conf
USER kodi
