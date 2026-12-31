# Dimensionnement d'une poutre en béton armé

Projet personnel de retranscription et d'automatisation de calculs de ferraillage pour des poutres en béton armé sur deux appuis, basé sur le cours CCMAT d'Olivier Chappat (ENPC).

## Contenu

- `dimensionement poutre béton.ipynb` : charges, sollicitations ELU/ELS et ferraillage.
- `choix_armatures.py` : choix des armatures longitudinales.
- `dessins_ferraillage.py` : génération de schémas et de coupes.
- `test_*.py` : tests automatisés.

## Installation et tests

```bash
python -m pip install numpy pillow pytest
python -m pytest
```

Ouvrir le notebook avec Jupyter pour exécuter les calculs.

## Avertissement

Cet outil est pédagogique. Les résultats doivent être vérifiés selon l'Eurocode 2 et les règles de l'ingénierie avant tout usage structurel.
