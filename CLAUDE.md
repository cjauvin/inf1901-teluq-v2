# INF1901 v2 — consignes pour tout travail sur le contenu

- Lire et appliquer **GUIDE-STYLE.md** avant d'écrire ou de retoucher la moindre
  prose : registre neutre, et **tout renvoi à une autre partie du cours porte un
  lien** (section « Renvois : toujours un lien »).
- Après toute écriture de prose : `uv run scripts/espaces_insecables.py <fichiers>`.
- Après tout ajout ou changement de lien : `uv run scripts/verifier_liens.py`
  (serveur local :1313 en marche) doit donner 0 lien cassé.
- Pour une réécriture de style : `uv run scripts/verifier_invariants.py <fichiers>`
  (titres, liens, shortcodes, code, formules inchangés).
- Après tout ajout de prose qui nomme une personne : ajouter la personne à
  `scripts/data/personnes.txt` au besoin, puis `uv run scripts/gen_personnes.py`
  (régénère la page « Personnes mentionnées »).
- Tout changement visible pour les étudiants s'inscrit dans le journal
  (`content/docs/17-journal.md`), sous la date du jour.
