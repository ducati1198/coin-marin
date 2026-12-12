# Coffre aux trésors (Raspberry Pi Zero 2 W)

Le coffre s'ouvre quand Emanuel gagne ses étoiles dans Coin marin (Pour l'adulte → Coffre aux trésors).

Sur le Pi (Raspberry Pi OS Lite 64-bit) :

```
curl -sLO https://raw.githubusercontent.com/ducati1198/coin-marin/main/coffre/coffre.py
curl -sLO https://raw.githubusercontent.com/ducati1198/coin-marin/main/coffre/install.sh
bash install.sh
```

Branchements : servo SG90 signal GPIO12 (broche 32), bouton GPIO17 (broche 11) et GND, ampli MAX98357A (GPIO18/19/21).
Page de réglage : http://<ip-du-pi>:8080
