# Rapport — Smart Internship Match

Projet 1 · Business Intelligence · ENSIM 5A IPS · Adam Hassen

Dashboard : https://adam-hassen-bi.github.io/smart-internship-match-TP1/dashboard.html
Code : https://github.com/adam-hassen-Bi/smart-internship-match-TP1

## 1. Le besoin

Je cherche un stage de fin d'études de 6 mois à partir de mars 2027, en data science, ML, NLP ou développement. Les offres sont éparpillées sur plusieurs sites, rédigées en trois langues, et chacune décrit les compétences à sa façon. Je voulais un outil qui m'aide à répondre à trois questions chaque semaine :

1. Quelles offres ouvrir en premier ?
2. Est-ce que mon profil correspond à ce que le marché demande, et qu'est-ce que je dois apprendre ensuite ?
3. Est-ce que ma recherche avance (candidatures, réponses, relances) ?

Le dashboard aide à décider, il ne décide pas à ma place. L'IA ne sert qu'à deux endroits : structurer le texte libre des offres et proposer un premier paragraphe de lettre. Le suivi des candidatures est un simple CSV que je remplis moi-même.

## 2. Le pipeline

| Étape | Script | Où | Ce qui est publié |
|---|---|---|---|
| Collecte | `fetch_offers.py` | GitHub Actions (lundi 07:00) et en local | compteurs par source seulement |
| Fusion | `merge_offer_sources.py` | Actions / local | rien |
| Structuration (LLM) | `extract_offers.py` | Actions (`qwen3:4b`) / local (`qwen3:8b`) | rien |
| KPI de match | `match_offers.py` | Actions / local | `docs/data/matches.json`, sans le texte des offres |
| Évaluation automatique du LLM | `evaluate_extraction.py` | Actions / local | `docs/data/extraction_eval.json`, agrégats seulement |
| Brouillons de lettre | `draft_cv.py` | Actions / local | rien (artefact privé 3 jours, ou disque local) |
| Monitoring | `monitor.py` | Actions / local | agrégats seulement |

Deux workflows : `fetch_offers.yml` (collecte hebdomadaire) et `analyze_offers.yml`, qui installe Ollama sur le runner, télécharge le modèle et fait tourner toute la partie analyse. Le runner est détruit à la fin du job, donc le texte des offres et les brouillons ne touchent jamais le dépôt. Les extractions sont mises en cache entre deux runs (clé : id de l'offre + hash du texte), une offre inchangée n'est pas renvoyée au modèle.

### Écart par rapport au manuel

Le manuel prévoyait l'extraction sur mon Mac. Je l'ai aussi déplacée dans GitHub Actions pour qu'elle tourne sans moi. Un runner n'a que 4 CPU et pas de GPU, alors j'y utilise `qwen3:4b` (même famille, moitié moins gros) : 57,5 s par offre en moyenne sur le premier run, 83 offres en environ 1 h 20. En local, `./run_local.sh` garde `qwen3:8b`. Le modèle et le timeout se règlent par variables d'environnement (`OLLAMA_MODEL`, `OLLAMA_TIMEOUT`).

## 3. Les sources (France Travail remplacée)

L'API France Travail est bloquée pour notre promo. Je l'ai remplacée par des API publiques, gratuites et sans clé, une requête par source et par run.

| Source | Type | Lues → gardées (fetch du 29 nov.) |
|---|---|---|
| Arbeitnow | job board européen (FR, DE, NL) | 2517 → 71 |
| Pages carrières (Greenhouse, Lever, Ashby, SmartRecruiters) | offres publiées par une vingtaine d'entreprises tech (Datadog, Dataiku, Mirakl, Pennylane…) | 1014 → 15 |
| Jobicy | télétravail | 300 → 0 |
| Remotive | télétravail | 32 → 0 |
| Remote OK | télétravail | 100 → 0 |

86 offres, 83 après suppression de 3 doublons (la même offre publiée sur deux sites).

Les filtres : un mot de stage dans le titre ou le type de contrat (stage, internship, Praktikum, Werkstudent, alternance…), un titre technique, une localisation France, Europe ou remote. Les trois sources de télétravail ne gardent presque rien : elles publient surtout des postes seniors aux États-Unis. Je les laisse quand même, le tableau *Sources* du dashboard montre leur état chaque semaine. Une source qui tombe se voit.

The Muse (404 sur toutes les requêtes) et 43 slugs d'entreprises sans page publique ont été retirés. JobSpy (Indeed, ZipRecruiter) reste optionnel et local : c'est du scraping, interdit par leurs conditions d'utilisation, donc jamais publié.

## 4. Le KPI de match

Profil mis à jour le 1er décembre (`data/profile/my_skills.csv`) pour refléter mon orientation IA / data science : analyse de données, statistiques (année actuariat à ESPRIT), PyTorch, Jupyter, Spark, pipelines de données, Azure, Excel, et des alias (« AI agents », « prompt engineering », « scikit-learn »…) pour que les mêmes compétences écrites autrement soient reconnues. Le classement ne garde ensuite que ma cible, les stages data / IA : `match_offers.py` filtre sur le titre (data, IA, machine learning, scientist, analyst, NLP, LLM…, sans les postes business). Sur 79 stages tech, 39 sont data / IA, et 9 passent le seuil de 40.

Pour chaque offre, l'IA extrait la liste des compétences demandées. `match_offers.py` les normalise (casse, accents, alias : « ML » = « Machine learning », « nodejs » = « Node.js »…), retire les soft skills, puis compare avec `data/profile/my_skills.csv` (compétence, niveau de 1 à 5, preuve).

```
couverture pondérée = somme(niveau/5 des compétences matchées) / nombre de compétences demandées
confiance           = min(1, nombre de compétences demandées / 3)
score               = couverture pondérée × confiance
```

Pourquoi pas la couverture simple : une offre qui ne cite que « Python » ferait 100 % et passerait devant une offre data science détaillée où j'ai 6 compétences sur 8. La confiance pénalise les offres qui en disent trop peu pour juger. Le niveau compte parce qu'un match sur une compétence que je note 2/5 vaut moins qu'un match à 4/5, et `draft_cv.py` cite la preuve de chaque compétence matchée.

Le seuil « ça vaut le coup de postuler » est fixé à 0,4. Avec mon profil, une offre passe ce seuil si j'en couvre environ la moitié à un bon niveau.

Résultat du premier run (83 offres) : 8 offres au-dessus du seuil, 35 entre 0 et 0,1. La meilleure : *IT Internship – Fullstack Engineer: Agentic AI in Billing* chez Swisscom (0,53). Viennent ensuite Intescia (Data Scientist, stage M2), Metyis (Data Engineering), l'Agence du Numérique en Santé (Data Analyst) et Dataiku (Software Engineer Intern). Au run 2 (80 offres, profil mis à jour), 9 offres sont au-dessus du seuil : Swisscom à 0,73, Zeitgeist Labs (Full-Stack) à 0,60, puis Dataiku à 0,52.

Le KPI qui ne mesure pas « plus de candidatures » : *Quoi apprendre ensuite*. Pour chaque compétence qui me manque, il compte combien d'offres passeraient le seuil si je l'apprenais au niveau 3. Au premier run : Power BI débloque 3 offres, Tableau 2. Ce n'est pas le même classement que les manques les plus fréquents (Excel 7, Power BI 6, JavaScript 5, TypeScript 5) : un manque fréquent dans des offres où je suis loin du seuil ne change rien à mes décisions.

## 5. Le dashboard et le choix des graphiques

Une page en français, quatre blocs, dans l'ordre où je les utilise. Pour chaque visuel : pour qui, quelle décision, pourquoi cette forme. Le lecteur, c'est moi, une fois par semaine.

| Visuel | Décision | Pourquoi cette forme |
|---|---|---|
| **Phrase de synthèse** en haut de page (« Cette semaine, 6 offres valent une candidature sur 79… ») | savoir en 5 secondes s'il y a quelque chose à faire | Le premier lecteur, c'est moi le lundi matin : une phrase avec les deux chiffres qui comptent se lit plus vite qu'un graphique. |
| **Les offres à ouvrir en premier** : 6 cartes avec une jauge de score sur 100, « J'ai » / « Manque » et un bouton vers l'offre, puis le tableau complet repliable | quelles offres ouvrir en premier | Pour agir il me faut le titre, l'entreprise, le lien, et les compétences présentes et manquantes pour juger le score. Un graphique cacherait les trois. Le score est affiché sur 100, plus parlant que 0,73. |
| **Répartition des scores**, histogramme par tranches de 0,1 | est-ce que mes mots-clés trouvent des offres qui me vont | C'est une question de distribution, pas de liste. Si tout s'entasse sous 0,1, c'est la recherche qu'il faut changer, pas mes candidatures. |
| **Ce qui me manque le plus souvent**, barres horizontales classées | ce qui revient le plus dans les offres que je ne couvre pas | Comparer des fréquences entre catégories aux noms longs : barres horizontales triées, lisibles sans légende. |
| **Quoi apprendre ensuite**, barres horizontales classées | quoi apprendre ensuite | Même forme que le précédent exprès, pour que l'on voie que les deux classements ne coïncident pas. C'est celui-ci qui sert à décider. |
| **Mes points forts demandés**, barres + niveau affiché | quelle compétence mieux prouver sur mon CV | Une compétence fréquente à un niveau bas (Docker, demandé 7 fois, que je note 2/5) est celle à renforcer en premier. |
| **Où en sont mes candidatures**, barre empilée par statut | relancer, préparer un entretien | Une seule barre pour voir la répartition d'un coup d'œil : peu de statuts, parts d'un total. |
| **Candidatures par semaine**, barres par semaine ISO | garder un rythme régulier | Deux semaines sans candidature comptent plus que le total. Une série dans le temps se lit en barres puisque chaque semaine est un compte discret. |
| **Données et lecture par l'IA**, **Historique du monitoring**, **Sources des offres** : petits tableaux | est-ce que je peux croire le classement | Ce sont des chiffres exacts à vérifier, pas des tendances. Des tableaux, pas des graphiques. |

Les trois catégories de KPI demandées sont couvertes : santé du pipeline (offres par source, erreurs d'extraction, taux d'erreur mesuré à la relecture), efficacité de la recherche (distribution des scores, manques, compétence à apprendre), résultats (statuts, taux de réponse, rythme).

## 6. Critique de l'IA

### Mesures automatiques (toutes les compétences extraites)

`evaluate_extraction.py` mesure deux choses sur toutes les sorties du modèle, sans relecture :

| Métrique | Calcul | Résultat (`qwen3:8b`, 79 offres) |
|---|---|---|
| Ancrage | compétences extraites retrouvées dans le texte de l'offre ÷ compétences extraites | **99,7 %** (583 / 585) |
| Rappel | compétences d'une liste de référence (42 compétences tech courantes) écrites dans l'offre ET ressorties par le modèle ÷ celles écrites dans l'offre | **82,4 %** (150 / 182) |

L'ancrage dit que le modèle n'invente pas de compétences. Le rappel dit qu'il en oublie environ une sur cinq, surtout « machine learning » (8 fois), « LLM » (4) et « AWS » (3). Le rappel est une approximation : un mot de la liste peut être écrit dans l'offre sans être exigé (« notre infra tourne sur AWS »).

Ce que ces deux mesures ne voient pas : un mot bien présent dans l'offre mais qui n'est pas une exigence. Pour ça, il faut lire le contexte, c'est le contrôle ci-dessous.

### Erreurs de contexte (contrôle)

J'ai relu les extractions du premier run (`qwen3:4b`) et noté chaque erreur dans `data/quality/critique_log.csv`. Le dashboard calcule le taux d'erreur à partir de ce fichier.

Erreurs du modèle relevées :

- **Pennylane, Machine Learning & AI Internship** : 16 compétences extraites, dont 5 qui sont des sujets du projet, pas des compétences (« Calibrated confidence », « Non-regression guarantees », « Model routing », « Data evaluation », « Data monitoring »). Effet sur le KPI : le dénominateur passe de 11 à 16 et le score tombe de 0,20 à 0,14, alors que c'est un stage ML qui me correspond. C'est l'erreur la plus intéressante : une extraction trop généreuse fait baisser le score sans que rien ne paraisse anormal.
- **Pennylane (page Ashby)** : « GPU », « API access to frontier models » et « GDPR-compliant data » ressemblent à ce que l'équipe fournit ou manipule, pas à ce que le stagiaire doit savoir. Elles remontent même dans *Quoi apprendre ensuite*. Sans ces trois faux manques, l'offre aurait 0,47 au lieu de 0,28 et passerait au-dessus du seuil : l'erreur me fait rater une offre à ouvrir. Vérifié le 30 novembre sur le texte complet : ces trois éléments sont dans la ligne « Resources » de l'offre, c'est ce que Pennylane fournit au stagiaire.
- **Agile Robots, DevOps intern** : seulement « Git » et « AI Coding Agents » pour un poste DevOps. Sûrement incomplet. Avec 2 compétences, la confiance tombe à 0,67 et l'offre recule dans le classement. Le texte de l'offre a changé entre les deux runs, elle a donc été ré-extraite au run 2 : même résultat. Le modèle se trompe de façon stable, relancer ne corrige rien.

### Est-ce que le gros modèle fait mieux ?

Le 30 novembre, j'ai relancé tout le pipeline sur mon Mac avec `qwen3:8b`, sans cache : 79 offres en 31 min, 23,2 s par offre. J'ai relu les deux offres Pennylane avec leur texte complet.

| | `qwen3:4b` (Actions) | `qwen3:8b` (Mac) |
|---|---|---|
| Compétences extraites (offre Ashby) | 5 | 18 |
| dont erreurs | 3 | 7 |
| Offres au-dessus du seuil | 9 | 6 |
| Offres sous 0,1 | 32 | 39 |

Le gros modèle ne corrige pas l'erreur, il l'amplifie : il extrait plus d'éléments, donc il ramasse aussi plus de sujets de stage (« model routing », « confidence calibration ») et toujours les ressources (« GPU », « API access »). Une offre Dataiku sort même avec 38 « compétences ». Comme mon KPI divise par le nombre de compétences demandées, des listes plus longues font baisser tous les scores : 6 offres au-dessus du seuil au lieu de 9. Le vrai problème est donc le prompt, pas la taille du modèle : il faudrait demander uniquement les outils et langages de la section « profil recherché », et plafonner la liste.

Au total j'ai relu 6 offres et 78 compétences extraites sur les deux modèles : 23 erreurs, soit 29,5 % (le chiffre affiché dans le dashboard). Sur un échantillon choisi parce qu'il avait l'air suspect, ce taux surestime l'erreur moyenne, mais le type de faute est clair et le même pour les deux modèles : ils confondent le sujet du stage et les moyens fournis avec les compétences demandées.

### Les brouillons de lettre

Le run local a écrit les ouvertures de lettre pour le top 3 (environ 12 s chacune), relues dans le même journal :

- **Swisscom, Agentic AI in Billing** : les trois affirmations (JavaScript, Python, ML) correspondent à mes preuves. À corriger seulement « un(e) élève ».
- **Intescia, Data Scientist** : deux affirmations sans preuve. Il parle d'une expérience en « gestion de bases de données » alors que ma preuve se limite à SQLite dans une app Android, et dit que mes compétences correspondent à la rédaction d'états de l'art, ce que mon profil ne dit pas. Je réécrirais ce passage avant d'envoyer.

C'est pour ça que chaque brouillon se termine par la liste des preuves à vérifier : le modèle écrit bien, mais il généralise vite.

Erreurs qui ne viennent pas du modèle, notées aussi pour être honnête :

- Deux offres hors tech sont passées par mon filtre de titre : un stage *Medical Research & Content Marketing* (« Research » reconnu comme technique) et un stage *Communication & Développement commercial* (« Développement »). Le modèle les a bien extraites (SEO, Canva…), elles ont un score de 0, mais elles n'avaient rien à faire là. Corrigé dans `fetch_offers.py` : un titre marketing, communication, commercial ou RH est rejeté sauf s'il contient aussi un mot clairement technique.
- JavaScript apparaissait comme un manque alors que je fais du Node.js, du Next.js et du React. Le problème venait de mon profil, qui ne listait pas JavaScript. J'ai ajouté JavaScript et Angular (stage chez Aman Bank). Au run 2, l'offre Swisscom passe de 0,53 à 0,73 et une deuxième offre Swisscom (Angular, Python, AWS) entre au-dessus du seuil.

## 7. Monitoring

`monitor.py` lance quatre vérifications à chaque run et les ajoute à `docs/data/monitoring_log.json` :

| Check | Alerte si | Pourquoi |
|---|---|---|
| stale | une candidature envoyée il y a plus de 10 jours, sans réponse | relancer |
| freshness | dernière collecte de plus de 8 jours, ou une source en panne | ne pas décider sur des données mortes |
| new_match | aucune nouvelle offre au-dessus du seuil depuis le check précédent | ma recherche ne trouve plus rien, élargir les mots-clés |
| backlog | des offres au-dessus du seuil auxquelles je n'ai pas encore postulé | passer à l'action |

Run 1 (29 nov., 11:54 UTC) : stale 0, freshness 0 jour, 8 nouvelles offres au-dessus du seuil, et une alerte backlog : 8 offres à fort match sans candidature. C'est exactement ce que le check doit attraper : le pipeline trouve des offres, c'est moi qui n'ai pas encore agi.

Run 2 (29 nov., 12:26 UTC, Actions), après la relecture du run 1, la correction du filtre et la mise à jour du profil : 80 offres (les deux offres marketing ont disparu, d'autres ont été retirées ou ajoutées par les sites). Le cache a servi : 58 extractions réutilisées, 22 offres nouvelles ou modifiées envoyées au modèle (36,6 s par offre), le run a duré environ 35 min au lieu de 1 h 35.

Run 3 (30 nov., 08:06 UTC, sur mon Mac avec `qwen3:8b`) : 79 offres.

| Check | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| stale | 0 | 0 | 0 |
| freshness (jours) | 0 | 0 | 0 |
| new_match | 8 | 2 | ▲ 0 |
| backlog | ▲ 8 | ▲ 9 | ▲ 6 |

Ce que le run 2 a montré : new_match ne tombe pas à zéro (2 nouvelles offres au-dessus du seuil, un stage fullstack chez Jobexit et la deuxième offre Swisscom), donc la recherche trouve encore des offres. Une offre du run 1 (Metyis, Data Engineering) n'est plus publiée. L'alerte backlog grimpe à 9 : le pipeline marche, c'est la partie candidature qui est en retard. La prochaine action est de postuler et de remplir `applications.csv`, pas de modifier le pipeline. Le check stale ne pourra rien dire tant que ce fichier est vide.

Ce que le run 3 a montré : new_match passe en alerte pour la première fois (0 nouvelle offre au-dessus du seuil). Mais en regardant de près, ce n'est pas le marché qui s'est tari : le run 3 utilise l'autre modèle, qui fait des listes plus longues et baisse les scores (voir section 6). Le check a donc attrapé un changement de modèle, pas un changement du marché. Leçon : le monitoring doit noter le modèle avec chaque run pour qu'on puisse comparer les runs entre eux. C'est fait : `monitor.py` enregistre maintenant le modèle à chaque run, et j'ai complété les trois runs déjà dans le journal.

### Bouton « J'ai postulé »

Chaque offre du dashboard a un bouton « J'ai postulé ». Il ouvre une issue GitHub pré-remplie (`Postulé : <id de l'offre>`) ; je clique sur « Create ». Le workflow `record_application.yml` (déclenché à l'ouverture d'une issue, seulement si c'est moi qui l'ouvre) ajoute l'offre à `data/tracker/applied.csv` avec la date, relance le calcul des candidatures (`monitor.py`, sans compter un nouveau passage du monitoring), publie, puis ferme l'issue. Le dashboard affiche alors « Postulé ✓ ». Choix assumé : les offres où je postule deviennent visibles dans le dépôt. Les statuts (entretien, refus) restent dans mon suivi privé `applications.csv` sur mon Mac.

## 8. Données personnelles

- Seuls sont publiés : les offres des sources publiables (titre, entreprise, lien, compétences, score), sans leur texte, et des agrégats.
- Restent en local ou dans l'artefact privé du run : le texte des offres, les extractions, les brouillons de lettre, mon fichier de candidatures (`data/tracker/applications.csv`, dans le `.gitignore`).
- `matches.json` ne contient que des offres `publishable: true`. Remotive et JobSpy n'y apparaissent jamais.
- Aucune clé d'API à protéger : toutes les sources sont publiques.

## 9. Limites et suite

- Le suivi des candidatures est encore vide : les KPI de résultat (taux de réponse, rythme) se rempliront quand j'aurai saisi mes candidatures.
- Le prompt d'extraction est le vrai point faible (section 6) : il faut lui faire lire seulement la partie « profil recherché » et plafonner le nombre de compétences.
- Pennylane publie la même offre sur Arbeitnow et sur sa page Ashby avec deux titres différents : ma déduplication, qui compare entreprise et titre, ne l'a pas vue. Comparer aussi le début du texte réglerait ça.
- Les sources de télétravail ne donnent presque rien pour un stage en France. Il faudrait ajouter d'autres pages carrières d'entreprises françaises, c'est la source la plus utile après Arbeitnow.
