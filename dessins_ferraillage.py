"""Dessins de ferraillage du mini-projet béton armé (questions 12, 19 et 20).

Une fonction publique par question :
- schema_barycentre(...)   Q12 : schéma explicatif de la position du centre de
                         gravité des armatures de flexion, style figure 109 du
                         livre (zoom zone basse, cadre en U, chaîne de cotes
                         avec le calcul écrit) ;
- elevation_cadres(...)    Q19 : élévation longitudinale de la poutre avec les
                         cadres d'effort tranchant espacés de s et la vérification
                         de l'espacement maximal s_l,max ;
- coupe_transversale(...)  Q20 : coupe transversale à l'échelle 1/10 avec les
                         armatures de flexion et le cadre d'effort tranchant.

Conventions (livre Chappat, fiche 12.7 et exemple §11.2.5) :
- ``arm`` est la sortie de choix_armatures : [n_colonnes, [noms du bas vers le
  haut]] ; les colonnes sont identiques ;
- deux lits consécutifs peuvent être en contact, pas trois : un jeu vertical de
  50 mm sépare les groupes de deux lits ;
- c_nom_mm est l'enrobage nominal des barres longitudinales (distance parement ->
  surface de la barre). Avec un cadre, prendre c_nom_long = c_nom_cadre +
  encombrement du cadre (règle du sujet : max(20 mm ; Phi + 10 mm) par barre) ;
- les barres sont dessinées avec leur diamètre d'encombrement (pas nominal) ;
- par défaut les colonnes extrêmes touchent la limite d'enrobage (donc la joue
  intérieure du cadre) : les armatures de flexion touchent le cadre, comme sur
  la figure 109 du livre ; avec ``entraxe_mm`` explicite le groupe est centré et
  les joues du cadre se rapprochent pour toucher les barres (fond inchangé).

Les fonctions _positions_lits, _barycentre et _colonnes_x sont pures (sans
backend graphique) ; Pillow est importé paresseusement dans les fonctions de
dessin (pip install pillow).
"""

import math
from pathlib import Path

JEU_VERTICAL_MM = 50.0      # fiche 12.7 : vide entre groupes de deux lits
ACIER = (105, 120, 160)     # bleu-gris des barres (style figure 109 du livre)


# ---------------------------------------------------------------------------
# Géométrie pure
# ---------------------------------------------------------------------------

def _valide_arm(arm, arm_acier):
    """Valide la sortie de choix_armatures et retourne (n_colonnes, noms_lits)."""
    if (not isinstance(arm, (list, tuple)) or len(arm) != 2
            or not isinstance(arm[0], int) or arm[0] < 1
            or not isinstance(arm[1], (list, tuple)) or len(arm[1]) == 0):
        raise ValueError(
            "arm doit être [n_colonnes, [noms des lits]] (sortie de choix_armatures)")
    for nom in arm[1]:
        if nom not in arm_acier:
            raise ValueError(f"armature inconnue : {nom!r}")
    return arm[0], list(arm[1])


def _positions_lits(noms_lits, arm_acier, c_nom_mm):
    """Distance (mm) du bas de la poutre au centre de chaque lit, du bas vers le haut.

    Lit 1 : c_nom + encombrement/2. Lit suivant : en contact avec le précédent
    (2e lit d'un groupe) ou séparé par JEU_VERTICAL_MM (1er lit d'un nouveau
    groupe, fiche 12.7).
    """
    y = []
    for i, nom in enumerate(noms_lits):
        enc = arm_acier[nom][1]
        if i == 0:
            yi = c_nom_mm + enc / 2
        else:
            enc_prec = arm_acier[noms_lits[i - 1]][1]
            jeu = 0.0 if i % 2 == 1 else JEU_VERTICAL_MM
            yi = y[-1] + enc_prec / 2 + jeu + enc / 2
        y.append(yi)
    return y


def _barycentre(noms_lits, positions_mm, arm_acier):
    """Centre de gravité (mm du bas) et section (cm²) d'une colonne de lits."""
    num = sum(arm_acier[n][0] * y for n, y in zip(noms_lits, positions_mm))
    den = sum(arm_acier[n][0] for n in noms_lits)
    return num / den, den


def _colonnes_x(b_mm, c_nom_mm, enc_max_mm, n_colonnes, entraxe_mm=None):
    """Abcisses (mm depuis le bord gauche) des colonnes de barres.

    Par défaut, les colonnes extrêmes affleurent la limite d'enrobage : la
    surface des barres est à c_nom_mm de chaque face, donc contre la joue
    intérieure du cadre quand c_nom = c_nom_cadre + enc_cadre (les armatures
    de flexion touchent le cadre, comme sur la figure 109 du livre) ; les
    colonnes intermédiaires sont réparties uniformément. Avec ``entraxe_mm``
    explicite, le groupe est centré avec cet entraxe. Erreur si les barres ne
    rentrent pas ou se chevauchent.
    """
    if n_colonnes < 1:
        raise ValueError("il faut au moins une colonne")
    if b_mm - 2 * c_nom_mm < enc_max_mm:
        raise ValueError(f"une colonne ne rentre pas dans b = {b_mm} mm")
    if n_colonnes == 1:
        return [b_mm / 2]
    if entraxe_mm is None:
        x_prem = c_nom_mm + enc_max_mm / 2
        x_der = b_mm - c_nom_mm - enc_max_mm / 2
        e = (x_der - x_prem) / (n_colonnes - 1)
        if e < enc_max_mm:
            raise ValueError(
                f"les {n_colonnes} colonnes se chevauchent dans b = {b_mm} mm")
        return [x_prem + j * e for j in range(n_colonnes)]
    e = entraxe_mm
    if e < enc_max_mm:
        raise ValueError(f"entraxe {e} mm < encombrement {enc_max_mm} mm")
    if (n_colonnes - 1) * e + enc_max_mm > b_mm - 2 * c_nom_mm + 1e-9:
        raise ValueError(f"entraxe {e} mm ne rentre pas dans b = {b_mm} mm")
    largeur_groupe = (n_colonnes - 1) * e + enc_max_mm
    x0 = (b_mm - largeur_groupe) / 2 + enc_max_mm / 2
    return [x0 + j * e for j in range(n_colonnes)]


def _terme(x):
    """Nombre pour les cotes : entier si possible, sinon 1 décimale (virgule)."""
    x = round(x, 6)
    return str(int(x)) if float(x).is_integer() else _fr(x, 1)


def _chaine_cotes(noms_lits, arm_acier, c_nom_mm, cadre=None):
    """Chaîne de cotes verticale avec le calcul écrit, style figure 109 du livre.

    Retourne une liste de (y_mm, label) par lit, du bas vers le haut, ex.
    (42.0, "20+10+12 = 42 mm") avec cadre ("HA8", 20.0) et HA20 en lit 1.
    Lit 1 : c_nom (décomposé en c_nom_cadre + enc_cadre si le cadre est
    cohérent) + enc/2. Lit suivant : y_précédent + enc_précédent/2
    (+ jeu de 50 mm si nouveau groupe de lits) + enc/2.
    """
    y = _positions_lits(noms_lits, arm_acier, c_nom_mm)
    cotes = []
    for i, nom in enumerate(noms_lits):
        enc = arm_acier[nom][1]
        if i == 0:
            termes = [_terme(c_nom_mm)]
            if cadre is not None:
                nom_cadre, c_nom_cadre = cadre
                enc_cadre = arm_acier[nom_cadre][1]
                if abs(c_nom_cadre + enc_cadre - c_nom_mm) < 1e-6:
                    termes = [_terme(c_nom_cadre), _terme(enc_cadre)]
            termes.append(_terme(enc / 2))
        else:
            enc_prec = arm_acier[noms_lits[i - 1]][1]
            termes = [_terme(y[i - 1]), _terme(enc_prec / 2)]
            if i % 2 == 0:
                termes.append(_terme(JEU_VERTICAL_MM))
            termes.append(_terme(enc / 2))
        cotes.append((y[i], "+".join(termes) + f" = {_terme(y[i])} mm"))
    return cotes


def _enrobage_cadre_joues(x_prem, enc_max_mm, cadre, arm_acier):
    """Enrobage extérieur effectif des joues du cadre pour toucher les barres extrêmes.

    Les joues se rapprochent des barres si nécessaire : joue intérieure à la
    surface de la barre extrême (x_prem − enc_max/2), sans jamais descendre
    sous l'enrobage donné. Le fond du cadre garde l'enrobage donné.
    """
    nom_cadre, c_nom_donne = cadre
    enc_cadre = arm_acier[nom_cadre][1]
    return max(c_nom_donne, x_prem - enc_max_mm / 2 - enc_cadre)


def _verifie_tenue_verticale(y_lits, noms_lits, arm_acier, h_mm, c_nom_mm):
    """Erreur si le dernier lit dépasse h - c_nom (enrobage en partie haute)."""
    enc_derniere = arm_acier[noms_lits[-1]][1]
    if y_lits[-1] + enc_derniere / 2 > h_mm - c_nom_mm + 1e-9:
        raise ValueError(
            f"les lits ne tiennent pas dans h = {h_mm} mm "
            f"(haut du dernier lit à {y_lits[-1] + enc_derniere / 2:.0f} mm)")


# ---------------------------------------------------------------------------
# Backend graphique (Pillow, import paresseux)
# ---------------------------------------------------------------------------

def _backend():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise ImportError(
            "Pillow est requis pour les dessins : pip install pillow") from None
    return Image, ImageDraw, ImageFont


def _font(ImageFont, size):
    for path in ("/System/Library/Fonts/Helvetica.ttc",
                 "/Library/Fonts/Arial.ttf",
                 "C:/Windows/Fonts/arial.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _fr(x, nd=1):
    """Formatage français : virgule décimale (arrondi préalable anti-flottant)."""
    return f"{round(x, 6):.{nd}f}".replace(".", ",")


def _pointilles(dr, x1, y1, x2, y2, fill, width=2, dash=10, gap=6):
    """Ligne pointillée (PIL ne gère pas les dash nativement)."""
    longueur = math.hypot(x2 - x1, y2 - y1)
    if longueur == 0:
        return
    ux, uy = (x2 - x1) / longueur, (y2 - y1) / longueur
    t = 0.0
    while t < longueur:
        t2 = min(t + dash, longueur)
        dr.line([x1 + ux * t, y1 + uy * t, x1 + ux * t2, y1 + uy * t2],
                fill=fill, width=width)
        t = t2 + gap


def _cote_horiz(dr, x1, x2, y, label, font, fill="black", au_dessus=False):
    """Cote horizontale avec ticks et label centré."""
    dr.line([x1, y, x2, y], fill=fill, width=2)
    dr.line([x1, y - 7, x1, y + 7], fill=fill, width=2)
    dr.line([x2, y - 7, x2, y + 7], fill=fill, width=2)
    tw = dr.textlength(label, font=font)
    dy = -26 if au_dessus else 8
    dr.text(((x1 + x2) / 2 - tw / 2, y + dy), label, font=font, fill=fill)


def _fleche_double(dr, x, y_top, y_bottom, fill="black"):
    """Flèche verticale à double pointe (px, y_top < y_bottom)."""
    dr.line([x, y_top, x, y_bottom], fill=fill, width=2)
    dr.polygon([(x, y_top), (x - 6, y_top + 12), (x + 6, y_top + 12)], fill=fill)
    dr.polygon([(x, y_bottom), (x - 6, y_bottom - 12), (x + 6, y_bottom - 12)], fill=fill)


def _cadre_points(b_mm, y_bas, y_haut, cc_j, r, ferme):
    """Points (mm) de la ligne médiane du cadre, coins arrondis de rayon r.

    y_bas / y_haut : ordonnées des segments horizontaux (fond ; tête si ferme).
    cc_j : abscisse de la ligne médiane des joues. Si ferme, le cadre est fermé
    par une tête à y_haut (boucle qui revient à son point de départ) ; sinon
    c'est un U ouvert dont les joues montent jusqu'à y_haut (schéma Q12).
    """
    if ferme:
        # boucle fermée : les joues vont de y_bas + r à y_haut − r (tangentes des arcs)
        pts = [(cc_j, y_haut - r), (cc_j, y_bas + r)]
    else:
        # U ouvert (schéma Q12) : les joues montent jusqu'à y_haut
        pts = [(cc_j, y_haut), (cc_j, y_bas + r)]
    cx, cy = cc_j + r, y_bas + r          # arc bas-gauche : 180° -> 270°
    for a in range(180, 271, 15):
        pts.append((cx + r * math.cos(math.radians(a)),
                    cy + r * math.sin(math.radians(a))))
    pts.append((b_mm - cc_j - r, y_bas))
    cx, cy = b_mm - cc_j - r, y_bas + r   # arc bas-droit : 270° -> 360°
    for a in range(270, 361, 15):
        pts.append((cx + r * math.cos(math.radians(a)),
                    cy + r * math.sin(math.radians(a))))
    if ferme:
        pts.append((b_mm - cc_j, y_haut - r))
        cx, cy = b_mm - cc_j - r, y_haut - r   # arc haut-droit : 0° -> 90°
        for a in range(0, 91, 15):
            pts.append((cx + r * math.cos(math.radians(a)),
                        cy + r * math.sin(math.radians(a))))
        pts.append((cc_j + r, y_haut))
        cx, cy = cc_j + r, y_haut - r          # arc haut-gauche : 90° -> 180°
        for a in range(90, 181, 15):
            pts.append((cx + r * math.cos(math.radians(a)),
                        cy + r * math.sin(math.radians(a))))
        # l'arc haut-gauche se termine au point de départ (cc_j, y_haut − r) :
        # la boucle est déjà fermée. On la fait démarrer au milieu de la joue
        # gauche pour que le joint de fermeture tombe sur un segment droit.
        y_mid = (y_bas + y_haut) / 2
        pts = [(cc_j, y_mid)] + pts[1:] + [(cc_j, y_mid)]
    else:
        pts.append((b_mm - cc_j, y_haut))
    return pts


def _trace_cadre(dr, pts, X, Y, enc_cadre, scale):
    """Trace le cadre en double trait fin à coins arrondis (style figure 109)."""
    pts_px = [(X(px), Y(py)) for px, py in pts]
    w = max(4, int(enc_cadre * scale))
    dr.line(pts_px, fill="black", width=w, joint="curve")
    dr.line(pts_px, fill="white", width=max(2, w - 4), joint="curve")


def _barres(dr, X, Y, xs, noms, y, arm_acier, scale):
    """Barres longitudinales bleu-gris au diamètre d'encombrement."""
    for x in xs:
        for nom, yi in zip(noms, y):
            r = arm_acier[nom][1] / 2 * scale
            dr.ellipse([X(x) - r, Y(yi) - r, X(x) + r, Y(yi) + r],
                       fill=ACIER, outline="black", width=2)


def _chaine_verticale(dr, X, Y, b_mm, xs, noms, cotes, arm_acier, scale, f_s):
    """Chaîne de cotes verticale à droite avec le calcul écrit (style fig. 109)."""
    x_chain = X(b_mm) + 60
    for (yi, _), nom in zip(cotes, noms):
        x_deb = X(xs[-1]) + arm_acier[nom][1] / 2 * scale + 6
        _pointilles(dr, x_deb, Y(yi), x_chain - 8, Y(yi), fill="gray", width=1,
                    dash=6, gap=5)
    niveaux = [0.0] + [yi for yi, _ in cotes]
    for bas, haut in zip(niveaux[:-1], niveaux[1:]):
        _fleche_double(dr, x_chain, Y(haut), Y(bas))
    for yi, label in cotes:
        dr.text((x_chain + 14, Y(yi) - 11), label, font=f_s, fill="black")


def _annote_jeu_50(dr, X, Y, xs, y, noms, arm_acier, enc_max, scale, f_s):
    """Flèches « 50 mm » entre colonnes pour chaque groupe de lits supplémentaire."""
    for i in range(2, len(noms), 2):
        enc_prec = arm_acier[noms[i - 1]][1]
        enc_i = arm_acier[noms[i]][1]
        y_bas = y[i - 1] + enc_prec / 2
        y_haut = y[i] - enc_i / 2
        if len(xs) >= 2:
            xg = (X(xs[0]) + X(xs[1])) / 2
        else:
            xg = X(xs[0]) - enc_max / 2 * scale - 30
        _fleche_double(dr, xg, Y(y_haut), Y(y_bas))
        label = f"{_terme(y_haut - y_bas)} mm"
        tw = dr.textlength(label, font=f_s)
        dr.text((xg - tw / 2, Y(y_haut) - 30), label, font=f_s, fill="black")


def _prepare_chemin(chemin):
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    return chemin


# ---------------------------------------------------------------------------
# Q12 — schéma explicatif du centre de gravité
# ---------------------------------------------------------------------------

def schema_barycentre(b_m, h_m, arm, arm_acier, c_nom_mm, chemin, titre=None, cadre=None,
                      entraxe_mm=None):
    """Schéma explicatif du CG des armatures de flexion (Q12), style figure 109 du livre.

    Zoom sur la zone basse de la section : parois et fibre inférieure, cadre en U
    à coins arrondis (si ``cadre`` est fourni, dessiné sur sa ligne médiane à
    c_nom_cadre + enc/2 pour que le lit 1 repose dessus), colonnes de barres au
    diamètre d'encombrement, chaîne de cotes verticale avec le calcul écrit
    (ex. « 20+10+12 = 42 mm »), cotes horizontales (rive -> 1re colonne,
    entraxes), annotation du jeu de 50 mm entre groupes de lits, ligne de CG
    et calcul de d_réel.

    Paramètres
    ----------
    b_m, h_m : largeur et hauteur de la section (m)
    arm : [n_colonnes, [noms du bas vers le haut]] (sortie de choix_armatures)
    arm_acier : {nom: [section cm², encombrement mm]}
    c_nom_mm : enrobage nominal des barres longitudinales (mm)
    chemin : fichier PNG de sortie
    cadre : (nom, c_nom_cadre_mm) ou None — ex. ("HA8", 20.0)
    entraxe_mm : entraxe explicite entre colonnes (groupe centré ; les joues du
        cadre se rapprochent alors pour toucher les barres extrêmes, le fond
        garde l'enrobage donné)

    Retour : dict(y_lits_mm, x_colonnes_mm, cg_mm, d_reel_m, section_cm2, cotes,
    enrobage_cadre_joues_mm, chemin)
    """
    n_col, noms = _valide_arm(arm, arm_acier)
    b_mm, h_mm = b_m * 1000, h_m * 1000
    y = _positions_lits(noms, arm_acier, c_nom_mm)
    _verifie_tenue_verticale(y, noms, arm_acier, h_mm, c_nom_mm)
    cg, sec_col = _barycentre(noms, y, arm_acier)
    section = n_col * sec_col
    d_reel = h_m - cg / 1000
    enc_max = max(arm_acier[n][1] for n in noms)
    xs = _colonnes_x(b_mm, c_nom_mm, enc_max, n_col, entraxe_mm)
    cotes = _chaine_cotes(noms, arm_acier, c_nom_mm, cadre=cadre)
    enrobage_joues = None
    if cadre is not None:
        enrobage_joues = _enrobage_cadre_joues(xs[0], enc_max, cadre, arm_acier)

    Image, ImageDraw, ImageFont = _backend()
    zoom_mm = y[-1] + enc_max / 2 + 70
    scale = min(4.0, 900.0 / b_mm, 470.0 / zoom_mm)
    ML, MR, MT, MB = 90, 480, 110, 230
    W = int(b_mm * scale) + ML + MR
    H = int(zoom_mm * scale) + MT + MB
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    f_t, f, f_s = _font(ImageFont, 28), _font(ImageFont, 22), _font(ImageFont, 19)

    def X(x_mm):
        return ML + x_mm * scale

    def Y(y_mm):
        return MT + (zoom_mm - y_mm) * scale

    # parois latérales et fibre inférieure
    dr.line([X(0), Y(0), X(0), Y(zoom_mm)], fill="black", width=3)
    dr.line([X(b_mm), Y(0), X(b_mm), Y(zoom_mm)], fill="black", width=3)
    dr.line([X(0) - 25, Y(0), X(b_mm) + 25, Y(0)], fill="black", width=5)

    # ligne de centre de gravité (tracée sous les armatures)
    _pointilles(dr, X(0), Y(cg), X(b_mm), Y(cg), fill="red", width=2)
    dr.text((X(0) - 78, Y(cg) - 11), "CG", font=f_s, fill="red")

    # cadre en U à coins arrondis (joues à enrobage_joues, fond à l'enrobage donné)
    if cadre is not None:
        nom_cadre, c_nom_cadre = cadre
        enc_cadre = arm_acier[nom_cadre][1]
        cc_j = enrobage_joues + enc_cadre / 2
        cc_f = c_nom_cadre + enc_cadre / 2
        r = max(2 * enc_cadre, 15.0)
        _trace_cadre(dr, _cadre_points(b_mm, cc_f, zoom_mm, cc_j, r, ferme=False),
                     X, Y, enc_cadre, scale)

    # barres longitudinales
    _barres(dr, X, Y, xs, noms, y, arm_acier, scale)

    # chaîne de cotes verticale (à droite) avec le calcul écrit
    _chaine_verticale(dr, X, Y, b_mm, xs, noms, cotes, arm_acier, scale, f_s)

    # cotes horizontales sous la fibre inférieure (rive -> colonnes, entraxes)
    y_dim = Y(0) + 50
    _cote_horiz(dr, X(0), X(xs[0]), y_dim, f"{_terme(xs[0])} mm", f_s)
    for xa, xb in zip(xs[:-1], xs[1:]):
        _cote_horiz(dr, X(xa), X(xb), y_dim, f"{_terme(xb - xa)} mm", f_s)

    # annotation du jeu de 50 mm entre groupes de lits (entre les colonnes)
    _annote_jeu_50(dr, X, Y, xs, y, noms, arm_acier, enc_max, scale, f_s)

    # calculs en pied de schéma
    termes = " + ".join(f"{_fr(arm_acier[n][0], 2)}x{_fr(yi, 0)}"
                        for n, yi in zip(noms, y))
    ty = Y(0) + 105
    dr.text((ML, ty),
            f"y_CG = Σ A_i.y_i / Σ A_i = ({termes}) / {_fr(sec_col, 2)} = {_fr(cg, 1)} mm",
            font=f_s, fill="black")
    dr.text((ML, ty + 28),
            f"Section totale = {n_col} colonnes x {_fr(sec_col, 2)} = {_fr(section, 2)} cm²",
            font=f_s, fill="black")
    dr.text((ML, ty + 56),
            f"CG = {_terme(cg)} mm du bas ; d_reel = h - CG = {_fr(h_mm, 0)} - {_fr(cg, 0)} "
            f"= {_fr(h_mm - cg, 0)} mm = {_fr(d_reel, 3)} m", font=f_s, fill="red")
    dr.text((ML, ty + 84),
            "2 lits en contact max, jeu de 50 mm entre groupes (fiche 12.7) ; "
            "barres au diamètre d'encombrement", font=f_s, fill="black")

    # titre
    dr.text((ML, 24), titre or "Schéma explicatif — centre de gravité des armatures (Q12)",
            font=f_t, fill="black")
    sous_titre = (f"zone basse de la section b = {_fr(b_m * 100, 0)} cm ; "
                  f"c_nom = {_fr(c_nom_mm, 0)} mm")
    if cadre is not None:
        sous_titre += f" ; cadre {cadre[0]} (fond {_fr(cadre[1], 0)} mm"
        if enrobage_joues != cadre[1]:
            sous_titre += f", joues {_fr(enrobage_joues, 0)} mm"
        sous_titre += f")"
        if entraxe_mm is not None:
            sous_titre += f" ; entraxe {_fr(entraxe_mm, 0)} mm"
    dr.text((ML, 62), sous_titre, font=f_s, fill="black")

    chemin = _prepare_chemin(chemin)
    img.save(chemin)
    return {"y_lits_mm": y, "x_colonnes_mm": xs, "cg_mm": cg, "d_reel_m": d_reel,
            "section_cm2": section, "cotes": cotes,
            "enrobage_cadre_joues_mm": enrobage_joues, "chemin": str(chemin)}


# ---------------------------------------------------------------------------
# Q19 — élévation longitudinale, cadres d'effort tranchant
# ---------------------------------------------------------------------------

def elevation_cadres(L_m, h_m, s_m, s_max_m, nom_cadre="HA8", chemin="elevation.png",
                     titre=None):
    """Élévation de la poutre avec les cadres espacés de s (Q19).

    Paramètres
    ----------
    L_m, h_m : portée et hauteur (m)
    s_m : espacement choisi entre cadres (m)
    s_max_m : espacement maximal réglementaire s_l,max (m)
    nom_cadre : nom de l'acier des cadres (pour la légende)
    chemin : fichier PNG de sortie

    Retour : dict(nb_cadres, positions_m, s_m, s_max_m, s_respecte, chemin)
    """
    if s_m <= 0 or L_m <= 0 or h_m <= 0:
        raise ValueError("L, h et s doivent être strictement positifs")
    positions = []
    k = 1
    while k * s_m <= L_m + 1e-9:
        positions.append(round(k * s_m, 6))
        k += 1
    s_respecte = s_m <= s_max_m + 1e-12

    Image, ImageDraw, ImageFont = _backend()
    L_mm, h_mm = L_m * 1000, h_m * 1000
    sx = min(0.25, 1500.0 / L_mm)  # px par mm, proportions conservées
    marge_x, haut = 150, 130
    W = int(L_mm * sx) + 2 * marge_x
    bas_poutre = haut + int(h_mm * sx)
    H = bas_poutre + 300
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    f_t, f, f_s = _font(ImageFont, 28), _font(ImageFont, 22), _font(ImageFont, 19)

    def X(x_mm):
        return marge_x + x_mm * sx

    # poutre
    dr.rectangle([X(0), haut, X(L_mm), bas_poutre], outline="black", width=4)
    # appuis (triangles)
    for x_app in (X(0), X(L_mm)):
        dr.polygon([(x_app, bas_poutre), (x_app - 26, bas_poutre + 38),
                    (x_app + 26, bas_poutre + 38)], outline="black", fill="white")
        dr.line([x_app - 34, bas_poutre + 38, x_app + 34, bas_poutre + 38],
                fill="black", width=3)
    # cadres
    couleur = "black" if s_respecte else "red"
    for p in positions:
        dr.line([X(p * 1000), haut, X(p * 1000), bas_poutre], fill=couleur, width=3)
    # cote s entre les deux premiers cadres
    if len(positions) >= 2:
        _cote_horiz(dr, X(positions[0] * 1000), X(positions[1] * 1000),
                    bas_poutre + 70, f"s = {_fr(s_m * 100, 0)} cm", f_s)
    # cote s_max (pointillés rouges) depuis le premier cadre
    if positions:
        x_deb = X(positions[0] * 1000)
        x_fin = X(min(positions[0] + s_max_m, L_m) * 1000)
        _pointilles(dr, x_deb, bas_poutre + 120, x_fin, bas_poutre + 120,
                    fill="red", width=2)
        dr.line([x_deb, bas_poutre + 112, x_deb, bas_poutre + 128], fill="red", width=2)
        dr.line([x_fin, bas_poutre + 112, x_fin, bas_poutre + 128], fill="red", width=2)
        dr.text((x_deb, bas_poutre + 130),
                f"s_l,max = {_fr(s_max_m * 100, 2)} cm", font=f_s, fill="red")
    # cotes générales
    _cote_horiz(dr, X(0), X(L_mm), bas_poutre + 215, f"L = {_fr(L_m, 2)} m", f_s)
    xh = marge_x - 45
    dr.line([xh, haut, xh, bas_poutre], fill="black", width=2)
    dr.line([xh - 8, haut, xh + 8, haut], fill="black", width=2)
    dr.line([xh - 8, bas_poutre, xh + 8, bas_poutre], fill="black", width=2)
    dr.text((5, haut + int(h_mm * sx) / 2 - 12),
            f"h = {_fr(h_m, 2)} m", font=f_s, fill="black")
    # titre et légende
    dr.text((marge_x, 24), titre or "Élévation — armatures d'effort tranchant (Q19)",
            font=f_t, fill="black")
    verdict = "OK" if s_respecte else "NON respecté"
    dr.text((marge_x, 62),
            f"{len(positions)} cadres {nom_cadre} tous les {_fr(s_m * 100, 0)} cm — "
            f"s = {_fr(s_m * 100, 0)} cm {'<=' if s_respecte else '>'} "
            f"s_l,max = {_fr(s_max_m * 100, 2)} cm : {verdict}",
            font=f, fill=couleur)
    dr.text((marge_x, H - 35),
            "Cadres verticaux (alpha = 90°) ; s_l,max = 0,75.d.(1+cot alpha) et <= 600 mm",
            font=f_s, fill="black")

    chemin = _prepare_chemin(chemin)
    img.save(chemin)
    return {"nb_cadres": len(positions), "positions_m": positions, "s_m": s_m,
            "s_max_m": s_max_m, "s_respecte": s_respecte, "chemin": str(chemin)}


# ---------------------------------------------------------------------------
# Q20 — coupe transversale à l'échelle (flexion + effort tranchant)
# ---------------------------------------------------------------------------

def coupe_transversale(b_m, h_m, arm, arm_acier, c_nom_mm, cadre=None,
                       chemin="coupe.png", titre=None, echelle=10, legende=None,
                       entraxe_mm=None):
    """Coupe transversale cotée avec armatures de flexion et cadre (Q20).

    Paramètres
    ----------
    b_m, h_m : largeur et hauteur de la section (m)
    arm : [n_colonnes, [noms du bas vers le haut]] (sortie de choix_armatures)
    arm_acier : {nom: [section cm², encombrement mm]}
    c_nom_mm : enrobage nominal des barres longitudinales (mm)
    cadre : (nom, c_nom_cadre_mm) ou None — ex. ("HA8", 20.0)
    chemin : fichier PNG de sortie
    echelle : dénominateur de l'échelle affichée (1/10 par défaut)
    legende : lignes de légende supplémentaires (liste de str)
    entraxe_mm : entraxe explicite entre colonnes (groupe centré ; les joues du
        cadre se rapprochent pour toucher les barres, fond/tête inchangés)

    Retour : dict(y_lits_mm, x_colonnes_mm, cg_mm, d_reel_m, section_cm2, cotes,
    enrobage_cadre_joues_mm, chemin)
    """
    n_col, noms = _valide_arm(arm, arm_acier)
    b_mm, h_mm = b_m * 1000, h_m * 1000
    y = _positions_lits(noms, arm_acier, c_nom_mm)
    _verifie_tenue_verticale(y, noms, arm_acier, h_mm, c_nom_mm)
    cg, sec_col = _barycentre(noms, y, arm_acier)
    section = n_col * sec_col
    d_reel = h_m - cg / 1000
    enc_max = max(arm_acier[n][1] for n in noms)
    xs = _colonnes_x(b_mm, c_nom_mm, enc_max, n_col, entraxe_mm)
    enrobage_joues = None
    if cadre is not None:
        enrobage_joues = _enrobage_cadre_joues(xs[0], enc_max, cadre, arm_acier)
    cotes = _chaine_cotes(noms, arm_acier, c_nom_mm, cadre=cadre)

    Image, ImageDraw, ImageFont = _backend()
    S = max(1.2, min(3.5, 2000.0 / h_mm))  # px par mm
    ML, MR, MT, MB = 300, 480, 160, 290
    W = int(b_mm * S) + ML + MR
    H = int(h_mm * S) + MT + MB
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    f_t, f, f_s = _font(ImageFont, 30), _font(ImageFont, 24), _font(ImageFont, 20)

    def X(x_mm):
        return ML + x_mm * S

    def Y(y_mm):
        return MT + (h_mm - y_mm) * S

    # section béton
    dr.rectangle([X(0), Y(h_mm), X(b_mm), Y(0)], outline="black", width=4)
    # ligne de CG sous les armatures + tag hors section (style Q12)
    _pointilles(dr, X(0), Y(cg), X(b_mm), Y(cg), fill="red", width=2)
    dr.text((X(0) - 78, Y(cg) - 11), "CG", font=f_s, fill="red")
    # cadre fermé à coins arrondis (joues à enrobage_joues, fond/tête à l'enrobage donné)
    if cadre is not None:
        nom_cadre, c_nom_cadre = cadre
        enc_cadre = arm_acier[nom_cadre][1]
        cc_j = enrobage_joues + enc_cadre / 2
        cc_f = c_nom_cadre + enc_cadre / 2
        r = max(2 * enc_cadre, 15.0)
        _trace_cadre(dr, _cadre_points(b_mm, cc_f, h_mm - cc_f, cc_j, r, ferme=True),
                     X, Y, enc_cadre, S)
    # barres longitudinales
    _barres(dr, X, Y, xs, noms, y, arm_acier, S)
    # chaîne de cotes verticale à droite avec le calcul écrit
    _chaine_verticale(dr, X, Y, b_mm, xs, noms, cotes, arm_acier, S, f_s)
    # annotation du jeu de 50 mm entre groupes de lits
    _annote_jeu_50(dr, X, Y, xs, y, noms, arm_acier, enc_max, S, f_s)
    # cotes horizontales sous la section (rive -> colonnes, entraxes, puis b)
    y_dim = Y(0) + 40
    _cote_horiz(dr, X(0), X(xs[0]), y_dim, f"{_terme(xs[0])} mm", f_s)
    for xa, xb in zip(xs[:-1], xs[1:]):
        _cote_horiz(dr, X(xa), X(xb), y_dim, f"{_terme(xb - xa)} mm", f_s)
    _cote_horiz(dr, X(0), X(b_mm), Y(0) + 80, f"b = {_fr(b_m * 100, 0)} cm", f)
    # cote hauteur à gauche
    xl = X(0) - 36
    dr.line([xl, Y(0), xl, Y(h_mm)], fill="black", width=2)
    dr.line([xl - 8, Y(0), xl + 8, Y(0)], fill="black", width=2)
    dr.line([xl - 8, Y(h_mm), xl + 8, Y(h_mm)], fill="black", width=2)
    dr.text((10, Y(h_mm / 2) - 12), f"h = {_fr(h_m * 100, 0)} cm", font=f, fill="black")
    # titre et sous-titre
    dr.text((ML, 24), titre or f"Coupe transversale à mi-travée — échelle 1/{echelle} (Q20)",
            font=f_t, fill="black")
    sous_titre = (f"b = {_fr(b_m * 100, 0)} cm ; h = {_fr(h_m * 100, 0)} cm ; "
                  f"c_nom = {_fr(c_nom_mm, 0)} mm")
    if cadre is not None:
        sous_titre += f" ; cadre {cadre[0]} (fond/tête {_fr(cadre[1], 0)} mm"
        if enrobage_joues != cadre[1]:
            sous_titre += f", joues {_fr(enrobage_joues, 0)} mm"
        sous_titre += ")"
    if entraxe_mm is not None:
        sous_titre += f" ; entraxe {_fr(entraxe_mm, 0)} mm"
    dr.text((ML, 62), sous_titre, font=f_s, fill="black")
    # légende en pied + CG/d_réel en rouge
    lignes = [f"Flexion : {n_col} colonnes x {len(noms)} lits ({', '.join(noms)}) — "
              f"A_s = {_fr(section, 2)} cm²"]
    if cadre is not None:
        leg_cadre = f"Effort tranchant : cadre {cadre[0]} (fond/tête {_fr(cadre[1], 0)} mm"
        if enrobage_joues != cadre[1]:
            leg_cadre += f", joues {_fr(enrobage_joues, 0)} mm"
        lignes.append(leg_cadre + ")")
    if legende:
        lignes.extend(legende)
    ty = Y(0) + 120
    for i, ligne in enumerate(lignes):
        dr.text((ML, ty + i * 30), ligne, font=f, fill="black")
    dr.text((ML, ty + len(lignes) * 30),
            f"CG = {_terme(cg)} mm du bas ; d_reel = h - CG = {_fr(h_mm, 0)} - {_fr(cg, 0)} "
            f"= {_fr(h_mm - cg, 0)} mm = {_fr(d_reel, 3)} m", font=f_s, fill="red")

    chemin = _prepare_chemin(chemin)
    img.save(chemin)
    return {"y_lits_mm": y, "x_colonnes_mm": xs, "cg_mm": cg, "d_reel_m": d_reel,
            "section_cm2": section, "cotes": cotes,
            "enrobage_cadre_joues_mm": enrobage_joues, "chemin": str(chemin)}
