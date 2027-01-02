# Météo de Fondance

Ce dépôt prépare la météo des fonds d'écran animés de l'application Fondance. Plusieurs fois par jour, il résume la prévision mondiale de Météo-France en petits fichiers.

Source : Météo-France, [Données Arpège, résolution 0,25°](https://www.data.gouv.fr/datasets/donnees-arpege-resolution-0-25deg), Licence Ouverte 2.0. L'heure de la dernière prévision est dans `meteo.json`. Les états (nuages, pluie, neige, brume) sont calculés à partir de ces données. Ils servent à décorer un fond d'écran, pas à prendre une décision de sécurité.
