"""Choix des armatures longitudinales d'une poutre en béton armé."""
from itertools import combinations_with_replacement


def choix_armatures(A_s, b_w, h, c_nom, arm_acier=None,
                    espacement_min=0.15, jeu_vertical=50,
                    min_colonnes=2, max_lits=3):
    """Trouve les armatures de arm_acier qui couvrent A_s.

    Paramètres
    ----------
    A_s : float
        Section d'acier nécessaire en m² (unité de la cellule de calcul de A_s).
    b_w, h : float
        Largeur et hauteur de la poutre en m.
    c_nom : float
        Enrobage nominal en mm (même unité que la fonction c_nom du notebook),
        appliqué sur les quatre faces (dessous, dessus et côtés).
    arm_acier : dict, optionnel
        {nom: [section en cm², diamètre en mm]} ; par défaut le dictionnaire
        global arm_acier du notebook.
    espacement_min : float
        Entraxe minimal (axe à axe) entre colonnes voisines, en m (défaut 0.15).
    jeu_vertical : float
        Vide minimal entre les bords de deux barres non en contact, en mm
        (défaut 50).
    min_colonnes : int
        Nombre minimal de colonnes (défaut 2).
    max_lits : int
        Nombre maximal de barres empilées par colonne (défaut 3).

    Retour
    ------
    [n_colonnes, [noms du bas vers le haut]] ou None si aucune combinaison
    ne satisfait toutes les contraintes. Les colonnes sont identiques et les
    plus grosses barres sont placées en bas (1er lit).

    Règles appliquées : entraxe >= espacement_min et encombrement dans
    b_w - 2*c_nom ; 2 barres max en contact verticalement, jeu_vertical de
    vide pour chaque barre ajoutée au-dessus, tenue dans h - 2*c_nom ;
    écart d'index <= 2 dans arm_acier entre les armatures choisies ; HA40
    exclu sauf si aucune solution sans HA40 ; critère : surplus d'acier
    minimal, puis moins de barres au total, puis moins de colonnes.
    """
    if A_s <= 0:
        raise ValueError("A_s doit être strictement positif")
    if arm_acier is None:
        try:
            arm_acier = globals()["arm_acier"]
        except KeyError:
            raise ValueError("fournir le dictionnaire arm_acier") from None

    noms = list(arm_acier)
    if not noms:
        return None
    sections = [arm_acier[n][0] for n in noms]  # cm²
    diams = [arm_acier[n][1] for n in noms]     # mm

    A_s_cm2 = A_s * 1e4          # m² -> cm²
    b_w_mm = b_w * 1e3           # m -> mm
    h_mm = h * 1e3               # m -> mm
    esp_mm = espacement_min * 1e3
    TOL = 1e-6

    def cherche(autorises):
        """Meilleure combinaison parmi les index d'armatures autorises."""
        meilleur = None
        # Nombre max de colonnes envisageable (colonne la plus fine possible)
        w_min = min(diams[i] for i in autorises)
        n_col = min_colonnes
        while (n_col - 1) * max(esp_mm, w_min) + w_min + 2 * c_nom <= b_w_mm + TOL:
            n_col += 1
        n_col_max = n_col - 1

        # Fenêtres de classes : écart d'index <= 2 dans arm_acier
        for lo in range(len(noms)):
            for hi in range(lo, min(lo + 2, len(noms) - 1) + 1):
                fenetre = [i for i in range(lo, hi + 1) if i in autorises]
                if not fenetre:
                    continue
                for nc in range(min_colonnes, n_col_max + 1):
                    for k in range(1, max_lits + 1):
                        for stack in combinations_with_replacement(fenetre, k):
                            w = max(diams[i] for i in stack)
                            # Encombrement horizontal dans b_w (c_nom sur les côtés)
                            if (nc - 1) * max(esp_mm, w) + w + 2 * c_nom > b_w_mm + TOL:
                                continue
                            # Encombrement vertical dans h : c_nom en sous-face et
                            # en partie haute, 2 barres max en contact, jeu_vertical
                            # de vide pour chaque barre ajoutée au-dessus
                            hauteur = (2 * c_nom
                                       + sum(diams[i] for i in stack)
                                       + jeu_vertical * max(0, k - 2))
                            if hauteur > h_mm + TOL:
                                continue
                            section_totale = nc * sum(sections[i] for i in stack)
                            if section_totale < A_s_cm2 - TOL:
                                continue
                            surplus = section_totale - A_s_cm2
                            cle = (round(surplus, 6), nc * k, nc, stack)
                            if meilleur is None or cle < meilleur[0]:
                                meilleur = (cle, nc, stack)
        return meilleur

    # HA40 en dernier recours : on cherche d'abord sans lui
    sans_ha40 = {i for i, n in enumerate(noms) if n != "HA40"}
    resultat = cherche(sans_ha40)
    if resultat is None and len(sans_ha40) < len(noms):
        resultat = cherche(set(range(len(noms))))
    if resultat is None:
        return None

    _, nc, stack = resultat
    # Plus grosses barres en bas (1er lit), ordre déterministe
    stack = tuple(sorted(stack, key=lambda i: (-sections[i], noms[i])))
    return [nc, [noms[i] for i in stack]]
