"""Résume la prévision mondiale ARPEGE de Météo-France en un petit fichier pour Fondance.

Source : Météo-France, « Données Arpège - Résolution 0,25° », Licence Ouverte 2.0, sans compte ni clé.
https://www.data.gouv.fr/datasets/donnees-arpege-resolution-0-25deg

Le monde est découpé en 32 morceaux de 45° sur 45° : z-L-C.gz, L de 0 (nord) à 3, C de 0 (de 0° à 45° E) à 7.
L'appli ne télécharge que celui où se trouve le téléphone, environ 15 Ko.
Contenu (gzip), gros-boutiste : "FMET2", heure de la prévision (int64, secondes), pas (int32, secondes),
nombre de pas (int16), puis pour chaque pas 91 lignes du nord au sud et 90 colonnes d'ouest en est, tous les 0,5°,
un demi-octet par point : 0 ciel clair, 1 nuages, 2 pluie, 3 neige, 4 brume, 5 forte pluie.
Le premier état vaut pour les trois heures qui suivent l'heure de la prévision.
"""
import datetime as dt, gzip, json, os, struct, sys, tempfile, urllib.error, urllib.request
import eccodes, numpy as np

BASE = "https://meteofrance-pnt.s3.rbx.io.cloud.ovh.net/pnt/{r}/arpege/025/SP1/arpege__025__SP1__{g}__{r}.grib2"
GROUPES, PAS, FIN = ("000H024H", "025H048H"), 3, 48
VOULU = {(1, 52): "pluie", (1, 66): "neige", (6, 1): "nuages", (1, 1): "humidite", (2, 1): "vent", (0, 0): "air"}

def existe(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=30).status == 200
    except urllib.error.HTTPError: return False

def dernier_calcul():
    m = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    m -= dt.timedelta(hours=m.hour % 6)
    for i in range(8):
        r = (m - dt.timedelta(hours=6 * i)).strftime("%Y-%m-%dT%H:00:00Z")
        if all(existe(BASE.format(r=r, g=g)) for g in GROUPES): return r
    sys.exit("aucune prévision complète depuis deux jours")

def lire(chemin, champs):
    with open(chemin, "rb") as f:
        while (g := eccodes.codes_grib_new_from_file(f)) is not None:
            nom = VOULU.get((eccodes.codes_get(g, "parameterCategory"), eccodes.codes_get(g, "parameterNumber")))
            h = eccodes.codes_get(g, "endStep")
            if nom and h % PAS == 0:
                assert (eccodes.codes_get(g, "Ni"), eccodes.codes_get(g, "Nj"), eccodes.codes_get(g, "latitudeOfFirstGridPointInDegrees"), eccodes.codes_get(g, "longitudeOfFirstGridPointInDegrees")) == (1440, 721, 90, 0), "la grille a changé"
                champs[nom, h] = eccodes.codes_get_values(g).reshape(721, 1440)[::2, ::2].astype("f4")
            eccodes.codes_release(g)

def etats(c, h):
    zero = np.zeros((361, 720), "f4")
    p = np.maximum(c["pluie", h] - (c["pluie", h - PAS] if h > PAS else zero), 0) / PAS      # mm par heure
    n = np.maximum(c["neige", h] - (c["neige", h - PAS] if h > PAS else zero), 0) / PAS
    e = np.where(c["nuages", h] >= 60, 1, 0)
    e = np.where((c["humidite", h] >= 97) & (c["vent", h] < 3) & (c["nuages", h] >= 40), 4, e)
    e = np.where(p >= 0.15, 2, e); e = np.where(p >= 2.5, 5, e)
    return np.where((p >= 0.1) & (n >= p * 0.5), 3, e).astype("u1")

def main(sortie):
    r = dernier_calcul(); infos = os.path.join(sortie, "meteo.json")
    if os.path.exists(infos) and json.load(open(infos))["prevision"] == r: print("déjà à jour", r); return
    c = {}
    for g in GROUPES:
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.grib2"); urllib.request.urlretrieve(BASE.format(r=r, g=g), p); lire(p, c)
    if c["nuages", 3].max() <= 1.01:  # fraction plutôt que pourcentage
        for k in c:
            if k[0] == "nuages": c[k] *= 100
    heures = range(PAS, FIN + 1, PAS); e = np.stack([etats(c, h) for h in heures])
    t = int(dt.datetime.strptime(r, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).timestamp())
    os.makedirs(sortie, exist_ok=True); total = 0
    for i in range(4):
        for j in range(8):
            m = e[:, i * 90:i * 90 + 91, j * 90:j * 90 + 90].reshape(-1)
            o = gzip.compress(b"FMET2" + struct.pack(">qih", t, PAS * 3600, len(heures)) + ((m[::2] << 4) | m[1::2]).tobytes(), 9, mtime=0)
            open(os.path.join(sortie, f"z-{i}-{j}.gz"), "wb").write(o); total += len(o)
    json.dump({"source": "Météo-France, modèle ARPEGE 0,25°", "licence": "Licence Ouverte 2.0 (Etalab)", "prevision": r}, open(infos, "w"), ensure_ascii=False)
    print(r, total, "octets", {i: f"{(e == i).mean():.0%}" for i in range(6)})

if __name__ == "__main__": main(sys.argv[1] if len(sys.argv) > 1 else ".")
