"""Tests de choix_armatures (développement piloté par les tests)."""
import pytest

from choix_armatures import choix_armatures

# Dictionnaire du notebook : nom -> [section cm², diamètre mm]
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

# Géométrie du notebook
B_W = 0.3   # m
H = 0.95    # m
C_NOM = 50  # mm


def appel(A_s, **kwargs):
    params = dict(b_w=B_W, h=H, c_nom=C_NOM, arm_acier=ARM_ACIER)
    params.update(kwargs)
    return choix_armatures(A_s, **params)


def test_exemple_utilisateur_A_s_du_notebook():
    # A_s = 20,96 cm² -> 2 colonnes x (HA32 + HA20) = 22,36 cm², surplus minimal
    assert appel(20.96e-4) == [2, ["HA32", "HA20"]]


def test_surplus_minimal_avec_petites_sections():
    # A_s = 5 cm² -> par colonne il faut >= 2,5 cm² ; le plus juste est
    # HA12 + HA14 = 2,67 cm² (2 lits) -> total 5,34 cm²
    assert appel(5e-4) == [2, ["HA14", "HA12"]]


def test_ha40_seulement_si_aucune_solution_sans():
    # A_s = 24 cm² : sans HA40, HA32 + HA25 = 12,95 cm² par colonne (total 25,90).
    # HA40 seul donnerait un surplus plus faible (25,14) mais il est interdit
    # tant qu'une solution sans HA40 existe.
    assert appel(24e-4) == [2, ["HA32", "HA25"]]


def test_ha40_quand_c_est_le_seul_choix():
    # A_s = 60 cm² : max sans HA40 = 2 x 3 x 8,04 = 48,24 cm² -> impossible.
    # Avec HA40 : 2 x (2 HA40 + HA25) = 60,10 cm².
    assert appel(60e-4) == [2, ["HA40", "HA40", "HA25"]]


def test_aucune_solution_retourne_none():
    # A_s = 100 cm² > max possible (2 x 3 x 12,57 = 75,42 cm²)
    assert appel(100e-4) is None


def test_enrobage_trop_grand_retourne_none():
    # c_nom = 80 mm : 150 (entraxe) + 10 (colonne la plus fine) + 2 x 80 > 300 mm
    assert appel(20.96e-4, c_nom=80) is None


def test_ecart_de_classes_superieur_a_2_interdit():
    # A (index 0) + D (index 3) = 12 cm² par colonne couvrirait exactement
    # A_s = 24 cm², mais l'écart d'index 3 est interdit : la fonction doit
    # choisir D + D = 14 cm² (seule combinaison autorisée qui couvre)
    arm = {"A": [5.0, 20], "B": [1.0, 20], "C": [1.0, 20], "D": [7.0, 20]}
    assert appel(24e-4, arm_acier=arm, max_lits=2) == [2, ["D", "D"]]


def test_melange_autorise_quand_ecart_inférieur_ou_egal_a_2():
    # Mêmes sections mais A et D adjacents (écart d'index 1) : le mélange
    # A + D = 12 cm² est permis et donne un surplus nul
    arm = {"A": [5.0, 20], "D": [7.0, 20]}
    assert appel(24e-4, arm_acier=arm, max_lits=2) == [2, ["D", "A"]]


def test_tenue_verticale_dans_h():
    # h = 150 mm : 2 barres en contact max (2 x 50 + somme diamètres <= 150).
    # Sans HA40 rien ne couvre 20,96 cm² ; avec HA40 seul en 1 lit : 148 mm <= 150.
    assert appel(20.96e-4, h=0.15) == [2, ["HA40"]]


def test_min_colonnes_paramétrable():
    # Avec min_colonnes=1 : 1 colonne x (2 HA32 + HA25) = 20,99 cm² (surplus 0,03)
    assert appel(20.96e-4, min_colonnes=1) == [1, ["HA32", "HA32", "HA25"]]


def test_couverture_exacte_tolérance_flottante():
    # A_s = 22,36 cm² = exactement 2 x (HA32 + HA20)
    assert appel(22.36e-4) == [2, ["HA32", "HA20"]]


def test_A_s_nul_ou_negatif_leve_une_erreur():
    with pytest.raises(ValueError):
        appel(0.0)
