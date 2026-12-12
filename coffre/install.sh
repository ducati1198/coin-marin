#!/bin/bash
# Installe le Coffre aux trésors sur un Raspberry Pi Zero 2 W (Raspberry Pi OS Lite, Bookworm).
set -e
DIR=/opt/coffre
echo "=== Coffre aux trésors : installation ==="
sudo apt-get update
sudo apt-get install -y python3-gpiozero python3-lgpio libttspico-utils alsa-utils
sudo mkdir -p $DIR/sons
sudo cp "$(dirname "$0")/coffre.py" $DIR/coffre.py
sudo chown -R "$USER" $DIR

echo
echo "Quel haut-parleur avez-vous ?"
echo "  1) Petit ampli MAX98357A (branché sur les broches du Pi)"
echo "  2) Haut-parleur USB ou carte son USB"
read -r -p "Votre choix (1 ou 2) : " HP
CFGTXT=/boot/firmware/config.txt; [ -f $CFGTXT ] || CFGTXT=/boot/config.txt
if [ "$HP" = "1" ]; then
  grep -q "dtoverlay=max98357a" $CFGTXT || echo "dtoverlay=max98357a" | sudo tee -a $CFGTXT
  sudo sed -i 's/^dtparam=audio=on/#dtparam=audio=on/' $CFGTXT
  echo "MAX98357A activé (redémarrage nécessaire)."
fi

read -r -p "Code secret (copiez celui de Coin marin, Pour l'adulte > Coffre aux trésors) : " TOPIC
read -r -p "Prénom (Entrée = Emanuel) : " NAME; NAME=${NAME:-Emanuel}
cat > $DIR/config.json <<CFG
{"topic": "$TOPIC", "servo_pin": 12, "button_pin": 17, "open_angle": 0, "lock_angle": 90,
 "name": "$NAME", "volume": 90, "auto_lock_minutes": 0}
CFG

sudo tee /etc/systemd/system/coffre.service >/dev/null <<SVC
[Unit]
Description=Coffre aux tresors
After=network-online.target sound.target
Wants=network-online.target
[Service]
User=$USER
SupplementaryGroups=gpio audio
WorkingDirectory=$DIR
ExecStart=/usr/bin/python3 $DIR/coffre.py
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
SVC
sudo systemctl daemon-reload
sudo systemctl enable coffre.service
amixer -q sset PCM 90% 2>/dev/null || amixer -q sset Master 90% 2>/dev/null || true
IP=$(hostname -I | awk '{print $1}')
echo
echo "C'est installé. Page de réglage : http://$IP:8080"
if [ "$HP" = "1" ]; then echo "Redémarrez le Pi :  sudo reboot"; else sudo systemctl restart coffre.service; fi
