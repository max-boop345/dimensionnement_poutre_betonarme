"""Tests de dessins_ferraillage (développement piloté par les tests)."""
import pytest

from dessins_ferraillage import (
    _positions_lits,
    _barycentre,
    _colonnes_x,
    _chaine_cotes,
    _enrobage_cadre_joues,
    _cadre_points,
    schema_barycentre,
    elevation_cadres,
    coupe_transversale,
)

# Dictionnaire du notebook : nom -> [section cm², encombrement mm]
ARM_ACIER = {
    "HA8": [0.50, 10],
    "HA10": [0.79, 12],
    "HA12": [1.13, 14],
    "HA14": [1.54, 17],
    "HA16": [2.01, 19],
    "HA20": [3.14, 24],
    "HA25": [4.91, 30],
    "HA32": [8.04, 38],
    "HA40": [12.57, 48],
}


# --------------------------------------------------------------------------
# Géométrie pure
# --------------------------------------------------------------------------

def test_positions_lits_deux_lits_en_contact():
    # Q12 : 2 HA20 (enc. 24 mm), c_nom = 30 mm -> lit 1 à 42 mm, lit 2 à 66 mm
    y = _positions_lits(["HA20", "HA20"], ARM_ACIER, 30.0)
    assert y == [42.0, 66.0]


def test_positions_lits_troisieme_lit_avec_jeu_de_50_mm():
    # Fiche 12.7 : 2 lits en contact max, puis 50 mm de vide entre groupes
    y = _positions_lits(["HA20", "HA20", "HA20"], ARM_ACIER, 30.0)
    assert y == [42.0, 66.0, 140.0]


def test_positions_lits_reproduit_exemple_du_livre():
    # Livre Chappat §11.2.5 : enrobage cadre 42 mm + cadre HA8 (enc. 10 mm)
    # -> c_nom long = 52 mm ; lits HA32 / HA25 / HA20 -> y = 71 / 105 / 182 mm
    arm = {"HA32": [8.04, 38], "HA25": [4.91, 30], "HA20": [3.14, 24]}
    y = _positions_lits(["HA32", "HA25", "HA20"], arm, 52.0)
    assert y == [71.0, 105.0, 182.0]


def test_barycentre_reproduit_exemple_du_livre():
    # Livre §11.2.5 : CG = 103 mm du bas, section par colonne = 16,09 cm²
    arm = {"HA32": [8.04, 38], "HA25": [4.91, 30], "HA20": [3.14, 24]}
    cg, section = _barycentre(["HA32", "HA25", "HA20"], [71.0, 105.0, 182.0], arm)
    assert cg == pytest.approx(103.0, abs=0.5)
    assert section == pytest.approx(16.09, abs=0.01)


def test_barycentre_q12():
    # Q12 : 2 HA20 par colonne à 42 / 66 mm -> CG = 54 mm, 6,28 cm² par colonne
    cg, section = _barycentre(["HA20", "HA20"], [42.0, 66.0], ARM_ACIER)
    assert cg == pytest.approx(54.0)
    assert section == pytest.approx(6.28)


def test_colonnes_x_touchent_les_bords_par_defaut():
    # b = 300 mm, c_nom = 30, enc. 24, 2 colonnes -> surface des barres à 30 mm
    # de chaque face (contre la joue intérieure du cadre), centres à 42 / 258 mm
    xs = _colonnes_x(300.0, 30.0, 24.0, 2)
    assert xs == [42.0, 258.0]


def test_colonnes_x_trois_colonnes_reparties():
    xs = _colonnes_x(300.0, 30.0, 24.0, 3)
    assert xs == [42.0, 150.0, 258.0]


def test_colonnes_x_entraxe_explicite_groupe_centre():
    xs = _colonnes_x(300.0, 30.0, 24.0, 2, entraxe_mm=150.0)
    assert xs == [75.0, 225.0]


def test_colonnes_x_entraxe_200Centre():
    xs = _colonnes_x(300.0, 30.0, 24.0, 2, entraxe_mm=200.0)
    assert xs == [50.0, 250.0]


def test_enrobage_cadre_joues_pour_toucher_les_barres():
    # barres dont le centre est à 50 mm (surface à 38 mm) -> joues à 38 − 10 = 28 mm
    assert _enrobage_cadre_joues(50.0, 24.0, ("HA8", 20.0), ARM_ACIER) == 28.0
    # cas par défaut (barres à 42 mm, surface à 30 mm) : l'enrobage donné suffit
    assert _enrobage_cadre_joues(42.0, 24.0, ("HA8", 20.0), ARM_ACIER) == 20.0


def test_cadre_points_u_ouvert():
    # U ouvert (schéma Q12) : les joues montent jusqu'à y_haut des deux côtés
    pts = _cadre_points(300.0, 25.0, 148.0, 33.0, 20.0, ferme=False)
    assert pts[0] == (33.0, 148.0)
    assert pts[-1] == (267.0, 148.0)
    assert len(pts) > 10  # arcs discrétisés


def test_cadre_points_ferme_boucle():
    # cadre fermé (coupe Q20) : la boucle revient à son point de départ, placé
    # au milieu de la joue gauche (pas de cran visible au coin)
    pts = _cadre_points(300.0, 25.0, 925.0, 33.0, 20.0, ferme=True)
    assert pts[0] == pts[-1]
    assert pts[0] == (33.0, 475.0)


def test_colonnes_x_une_seule_colonne_centree():
    xs = _colonnes_x(300.0, 30.0, 24.0, 1)
    assert xs == [150.0]


def test_colonnes_x_ne_rentrent_pas_leve_une_erreur():
    with pytest.raises(ValueError):
        _colonnes_x(100.0, 30.0, 24.0, 2)


def test_colonnes_x_chevauchement_leve_une_erreur():
    with pytest.raises(ValueError):
        _colonnes_x(120.0, 30.0, 24.0, 3)


# --------------------------------------------------------------------------
# Chaîne de cotes avec le calcul écrit (style figure 109 du livre)
# --------------------------------------------------------------------------

def test_chaine_cotes_sans_cadre():
    cotes = _chaine_cotes(["HA20", "HA20"], ARM_ACIER, 30.0)
    assert cotes == [(42.0, "30+12 = 42 mm"), (66.0, "42+12+12 = 66 mm")]


def test_chaine_cotes_avec_cadre_decompose_l_enrobage():
    # c_nom long = c_nom cadre + encombrement cadre = 20 + 10 = 30 mm
    cotes = _chaine_cotes(["HA20", "HA20"], ARM_ACIER, 30.0, cadre=("HA8", 20.0))
    assert cotes[0] == (42.0, "20+10+12 = 42 mm")
    assert cotes[1] == (66.0, "42+12+12 = 66 mm")


def test_chaine_cotes_troisieme_lit_avec_jeu_de_50_mm():
    cotes = _chaine_cotes(["HA20", "HA20", "HA20"], ARM_ACIER, 30.0)
    assert cotes[2] == (140.0, "66+12+50+12 = 140 mm")


def test_chaine_cotes_reproduit_figure_109_du_livre():
    # Livre figure 109 (§11.2.5) : lits HA32/HA25/HA20 à 71 / 105 / 182 mm
    arm = {"HA32": [8.04, 38], "HA25": [4.91, 30], "HA20": [3.14, 24]}
    cotes = _chaine_cotes(["HA32", "HA25", "HA20"], arm, 52.0)
    assert [y for y, _ in cotes] == [71.0, 105.0, 182.0]
    assert cotes[0][1] == "52+19 = 71 mm"
    assert cotes[1][1] == "71+19+15 = 105 mm"
    assert cotes[2][1] == "105+15+50+12 = 182 mm"


# --------------------------------------------------------------------------
# Dessins (fichiers produits + valeurs retournées)
# --------------------------------------------------------------------------

def test_schema_barycentre_q12(tmp_path):
    chemin = tmp_path / "q12.png"
    res = schema_barycentre(0.30, 0.95, [2, ["HA20", "HA20"]], ARM_ACIER, 30.0, chemin)
    assert chemin.exists() and chemin.stat().st_size > 5000
    assert res["y_lits_mm"] == [42.0, 66.0]
    assert res["x_colonnes_mm"] == [42.0, 258.0]
    assert res["cg_mm"] == pytest.approx(54.0)
    assert res["d_reel_m"] == pytest.approx(0.896)
    assert res["section_cm2"] == pytest.approx(12.56)
    assert res["cotes"][0] == (42.0, "30+12 = 42 mm")


def test_schema_barycentre_avec_cadre(tmp_path):
    chemin = tmp_path / "q12_cadre.png"
    res = schema_barycentre(0.30, 0.95, [2, ["HA20", "HA20"]], ARM_ACIER, 30.0, chemin,
                            cadre=("HA8", 20.0))
    assert chemin.exists() and chemin.stat().st_size > 5000
    assert res["cotes"][0] == (42.0, "20+10+12 = 42 mm")
    assert res["cg_mm"] == pytest.approx(54.0)


def test_schema_barycentre_entraxe_200_joues_28(tmp_path):
    # entraxe 20 cm : colonnes à 50/250, joues du cadre rapprochées à 28 mm,
    # fond inchangé -> CG et d_réel identiques
    chemin = tmp_path / "q12_e200.png"
    res = schema_barycentre(0.30, 0.95, [2, ["HA20", "HA20"]], ARM_ACIER, 30.0, chemin,
                            cadre=("HA8", 20.0), entraxe_mm=200.0)
    assert chemin.exists() and chemin.stat().st_size > 5000
    assert res["x_colonnes_mm"] == [50.0, 250.0]
    assert res["enrobage_cadre_joues_mm"] == 28.0
    assert res["cg_mm"] == pytest.approx(54.0)
    assert res["d_reel_m"] == pytest.approx(0.896)
    assert res["cotes"][0] == (42.0, "20+10+12 = 42 mm")


def test_elevation_cadres_q19(tmp_path):
    chemin = tmp_path / "q19.png"
    res = elevation_cadres(6.0, 0.95, 0.40, 0.6375, "HA8", chemin)
    assert chemin.exists() and chemin.stat().st_size > 5000
    assert res["nb_cadres"] == 15
    assert res["positions_m"][0] == pytest.approx(0.40)
    assert res["positions_m"][-1] == pytest.approx(6.0)
    assert res["s_respecte"] is True


def test_elevation_cadres_espacement_trop_grand(tmp_path):
    res = elevation_cadres(6.0, 0.95, 0.70, 0.6375, "HA8", tmp_path / "q19bis.png")
    assert res["s_respecte"] is False


def test_coupe_transversale_q20(tmp_path):
    chemin = tmp_path / "q20.png"
    res = coupe_transversale(
        0.30, 0.95, [2, ["HA20", "HA20"]], ARM_ACIER, 30.0,
        cadre=("HA8", 20.0), chemin=chemin,
    )
    assert chemin.exists() and chemin.stat().st_size > 5000
    assert res["y_lits_mm"] == [42.0, 66.0]
    assert res["x_colonnes_mm"] == [42.0, 258.0]
    assert res["cg_mm"] == pytest.approx(54.0)
    assert res["d_reel_m"] == pytest.approx(0.896)
    assert res["section_cm2"] == pytest.approx(12.56)


def test_coupe_transversale_sans_cadre(tmp_path):
    chemin = tmp_path / "q20_sans_cadre.png"
    res = coupe_transversale(
        0.30, 0.95, [2, ["HA20", "HA20"]], ARM_ACIER, 30.0,
        cadre=None, chemin=chemin,
    )
    assert chemin.exists()
    assert res["cg_mm"] == pytest.approx(54.0)


def test_coupe_transversale_entraxe_200(tmp_path):
    res = coupe_transversale(
        0.30, 0.95, [2, ["HA20", "HA20"]], ARM_ACIER, 30.0,
        cadre=("HA8", 20.0), chemin=tmp_path / "q20_e200.png", entraxe_mm=200.0,
    )
    assert res["x_colonnes_mm"] == [50.0, 250.0]
    assert res["enrobage_cadre_joues_mm"] == 28.0
    assert res["cg_mm"] == pytest.approx(54.0)


def test_coupe_transversale_retourne_la_chaine_de_cotes(tmp_path):
    # style harmonisé avec Q12 : la coupe retourne la chaîne de cotes avec calcul écrit
    res = coupe_transversale(
        0.30, 0.95, [2, ["HA20", "HA20"]], ARM_ACIER, 30.0,
        cadre=("HA8", 20.0), chemin=tmp_path / "q20_cotes.png", entraxe_mm=200.0,
    )
    assert res["cotes"] == [(42.0, "20+10+12 = 42 mm"), (66.0, "42+12+12 = 66 mm")]


def test_coupe_transversale_lits_trop_hauts_leve_une_erreur(tmp_path):
    # h = 0,10 m : lit 2 à 66 mm + demi-encombrement dépasse h - c_nom = 70 mm
    with pytest.raises(ValueError):
        coupe_transversale(
            0.30, 0.10, [2, ["HA20", "HA20"]], ARM_ACIER, 30.0,
            cadre=None, chemin=tmp_path / "x.png",
        )


def test_arm_invalide_leve_une_erreur(tmp_path):
    with pytest.raises(ValueError):
        schema_barycentre(0.30, 0.95, None, ARM_ACIER, 30.0, tmp_path / "y.png")


def test_nom_inconnu_leve_une_erreur(tmp_path):
    with pytest.raises(ValueError):
        schema_barycentre(0.30, 0.95, [1, ["HA99"]], ARM_ACIER, 30.0, tmp_path / "z.png")
