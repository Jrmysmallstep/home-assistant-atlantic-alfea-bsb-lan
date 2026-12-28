# Atlantic Alféa BSB-LAN pour Home Assistant

[![Offrir un café](https://img.shields.io/badge/Offrir_un_caf%C3%A9-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/jrmysmallstep)

**Pilotez et surveillez votre pompe à chaleur Atlantic Alféa depuis Home Assistant, tout en conservant la régulation native de la PAC.**

Cette intégration communautaire relie **Home Assistant** à une **pompe à chaleur Atlantic Alféa Extensa Duo** via une passerelle **BSB-LAN**. Elle rassemble les températures, les états de fonctionnement, les commandes des deux circuits et l'eau chaude sanitaire (ECS) dans une interface unique.

Elle s'adresse aux personnes qui souhaitent suivre leur installation au quotidien, ajuster certaines consignes et mieux comprendre le fonctionnement de leur PAC, **sans remplacer son programmateur d'origine**.

**Version stable : V1.5.30** · **Synoptique : V2.9.7** · Projet non officiel

## 📸 Aperçu

La carte **PAC Synoptique** propose deux visuels, au choix dans son menu (**Visuel de la carte**).

**Schéma** : vue d'ensemble de la PAC, des circuits et de l'ECS.

![Visuel Schéma : compresseur, PAC, circuits RDC/étage et eau chaude sanitaire](docs/images/pac-synoptique-apercu.svg)

**Maison 3D** : maison en coupe (RDC et étage), jour et nuit, avec les circuits qui passent dans le sol et les cadres d'informations reliés à vos entités.

![Visuel Maison 3D de jour, en chauffage](docs/images/maison-3d-jour.jpg)

![Visuel Maison 3D de nuit, en rafraîchissement](docs/images/maison-3d-nuit.jpg)

*Illustration avec des valeurs fictives. Les données réelles proviennent des entités de votre installation.*

La carte **PAC Synoptique** affiche d'un coup d'œil le compresseur, la PAC, les deux circuits de chauffage/rafraîchissement, l'ECS et les diagnostics. Elle fonctionne sur ordinateur et smartphone, avec plusieurs présentations et thèmes.

## ✨ Fonctionnalités

### 🌡️ Piloter les deux circuits de chauffage et de rafraîchissement

- **Deux thermostats Home Assistant indépendants** : circuit 1 (généralement RDC) et circuit 2 (généralement étage).
- **Mode global** : arrêt, chauffage ou rafraîchissement des deux circuits, avec contrôle des retours d'état.
- **Modes locaux** : chauffage, rafraîchissement ou arrêt de chaque circuit, dans les limites du mode global.
- **Températures et consignes** : température ambiante, consigne effective et réglage des consignes programmées Confort/Éco.
- **Dérogations temporaires** : ajustement ponctuel de la température avec retour à la programmation de la PAC après expiration.

### 🚿 Surveiller l'eau chaude sanitaire (ECS)

- Température du ballon et état de production d'eau chaude.
- Mode et consignes ECS lorsque les paramètres sont disponibles.
- Suivi de la commande de vanne trois voies **Q3**, pour les installations compatibles et correctement configurées.

- **Appoint électrique ECS (8821)** : lecture JSON toutes les 60 secondes, sans emplacement MQTT supplémentaire. Dans le synoptique ECS, un badge indique « Actif », « Inactif » ou « Indisponible » et remplace le doublon du badge V3V.

### 📊 Comprendre le fonctionnement de la PAC

- État du compresseur, modulation, heures de fonctionnement et démarrages.
- Températures de départ, de retour et température extérieure.
- États des circulateurs, des circuits et de la production ECS.
- Énergie totale remontée par BSB-LAN, si disponible.
- Diagnostics et alertes : cycles courts, redémarrages rapprochés, écarts de température et synchronisation de l'horloge.

### 🚨 Historique des défauts PAC

Les **10 dernières entrées de défauts** sont interrogées toutes les 15 minutes, en lecture seule via l'API JSON BSB-LAN (paramètres `6800` à `6819`). Les paramètres pairs fournissent l'horodatage, les impairs le code de défaut, avec une description si elle est disponible. Les entrées vides sont identifiées par la date `---` et le code `65535`.

L'historique apparaît dans **Alarmes et surveillance**, séparément des alarmes actives, sans modifier leur compteur. Si les 10 entrées sont vides, « Aucun défaut enregistré » est affiché ; une lecture impossible est signalée comme indisponible. Aucun effacement ni écriture vers la PAC.

### 🗓️ Consulter les programmes horaires natifs

L'intégration peut **lire à la demande** les programmes hebdomadaires enregistrés dans la PAC :

| Programme | Disponibilité |
| --- | --- |
| Chauffage circuit 1 (RDC) | Lecture sur 7 jours |
| Chauffage circuit 2 (étage) | Lecture sur 7 jours |
| Eau chaude sanitaire | Lecture sur 7 jours |
| Rafraîchissement circuit 1 | Lecture sur 7 jours |
| Rafraîchissement circuit 2 | Lecture sur 7 jours |

Les horaires peuvent être visualisés dans le synoptique ou dans la carte dédiée **PAC Programmes**.

**Important : les programmes horaires sont en lecture seule.** Home Assistant ne réécrit pas les plages horaires de la PAC. Leur actualisation est déclenchée manuellement et utilise l'interface HTTP JSON de BSB-LAN, sans ajouter 35 paramètres à la liste MQTT.

## 🚀 Nouveautés de la V1.5.30

- Maison 3D : sections « Consommation énergétique » et « Loi d'eau » masquables séparément, pastille « W » cachée sans capteur de puissance, carte toujours sombre et lisible.
- Nouvelle section **Paramètres MQTT de l'installation de référence**.

### Évolutions de la V1.5.29

- **Visuel « Maison 3D »** (RDC et étage, jour/nuit), à choisir dans le menu de la carte, avec une taille adaptée à l'écran et un suivi électrique désactivable.
- **Loi d'eau** lue en HTTP sur BSB-LAN (option **Adresse BSB-LAN JSON**), sans ajout à la liste MQTT.
- **Capteur « PAC - BSB-LAN hors ligne »**.
- Lectures BSB-LAN plus fiables, et correctif du rechargement de l'intégration.
- Redémarrez Home Assistant après la mise à jour.

### Évolutions de la V1.5.26

- État de l'appoint électrique ECS (`8821`) actualisé par JSON et badge dédié dans le ballon ECS, sans doublon V3V.
- Historique de 10 défauts (`6800–6819`) dans la section **Alarmes et surveillance**.
- Aucun nouveau paramètre dans la liste MQTT : ces fonctions nécessitent l'option **Adresse BSB-LAN JSON**.
- Les tests réels ont confirmé un appoint **inactif** et un historique **vide** ; les états actifs et les défauts réels restent à observer.

### Évolutions déjà présentes en V1.5.25

Cette version apporte notamment :

- **Programmes horaires natifs** : lecture et comparaison visuelle des cinq programmes hebdomadaires (chauffage, ECS et rafraîchissement).
- **Synoptique V2.9.7** : affichage plus complet, adaptation aux écrans mobiles, choix des présentations Classique, Épurée ou Aérien.
- **Vanne Q3** : visualisation de la commande de dérivation ECS/chauffage sur les installations compatibles.
- **Remontées MQTT** : améliorations de l'initialisation et de la réception directe de certains états.
- **Diagnostics** : meilleure distinction entre états réellement lus, régimes horaires et informations indisponibles.

Pour l'historique détaillé des développements et des bêtas, voir [les notes historiques du README](docs/README_HISTORIQUE_V1525.md).

## 🔌 Comment fonctionne l'intégration ?

```text
Pompe à chaleur Atlantic Alféa
             │ bus BSB
             ▼
      Passerelle BSB-LAN
             │
       MQTT / HTTP JSON
             │
             ▼
       Home Assistant
      ├─ Thermostats C1 / C2
      ├─ Capteurs et diagnostics
      ├─ Carte PAC Synoptique
      ├─ Programmes hebdomadaires (lecture)
      ├─ Appoint électrique ECS (JSON 8821)
      └─ Historique des défauts (JSON 6800–6819)
```

La **PAC reste responsable de sa régulation et de ses horaires**. L'intégration transmet certaines commandes prévues par le régulateur, lit les états BSB-LAN et les présente dans Home Assistant.

Les disponibilités et les réactions des commandes dépendent du modèle, du régulateur et des paramètres réellement exposés.

## ✅ Prérequis et compatibilité

- Une installation **Home Assistant** fonctionnelle.
- Une passerelle **BSB-LAN** reliée à la PAC et accessible sur le réseau.
- **MQTT** configuré pour publier les paramètres nécessaires dans Home Assistant.
- Pour l'importation des programmes natifs, l'appoint ECS, l'historique des défauts et certaines commandes : l'**adresse HTTP(S) JSON de BSB-LAN** renseignée dans les options de l'intégration.

**Matériel de référence testé :** Atlantic Alféa Extensa Duo, régulateur **RVS21.831F** (famille 211, variante 127).

D'autres PAC Atlantic Alféa ou régulateurs Siemens RVS pourraient fonctionner, **sans garantie de compatibilité** : les numéros de paramètres et leurs significations peuvent varier.

## 📡 Paramètres MQTT de l'installation de référence

Atlantic Alféa Extensa Duo, régulateur RVS21.831F, deux circuits plancher, ECS avec vanne 3 voies (Q3). Dans la configuration MQTT de BSB-LAN, activez la découverte Home Assistant et ajoutez les numéros de paramètres ci-dessous à la liste publiée. Les paramètres marqués **obligatoire** sont indispensables à l'ajout de l'intégration ; les autres activent des entités ou des fonctions précises et peuvent être retirés si la liste est pleine.

**Obligatoires (10)**

| Paramètre | Rôle |
| --- | --- |
| `700` / `1000` | Mode chauffage circuit 1 / circuit 2 |
| `710` / `1010` | Consigne Confort chauffage C1 / C2 |
| `901` / `1201` | Mode rafraîchissement C1 / C2 |
| `902` / `1202` | Consigne Confort rafraîchissement C1 / C2 |
| `8740` / `8770` | Température ambiante C1 / C2 |

**Recommandés**

| Paramètre | Rôle |
| --- | --- |
| `712` / `1012` | Consigne Réduit chauffage C1 / C2 |
| `903` / `1203` | Consigne Réduit rafraîchissement C1 / C2 |
| `8741` / `8771` | Consigne effective C1 / C2 |
| `8744` / `8774` | Départ cible chauffage C1 / C2 (non mesuré) |
| `8000` / `8001` | État chauffage C1 / C2 |
| `8004` / `8025` | État rafraîchissement C1 / C2 |
| `9031` / `8760` | Circulateur C1 (relais QX1) / C2 : retour MQTT direct |
| `8006` | État général de la PAC |
| `8400` | État du compresseur |
| `8413` | Modulation du compresseur |
| `8410` / `8412` / `8411` | Température de retour / de départ / consigne de départ |
| `8700` | Température extérieure |
| `7728` | Dégivrage |
| `3113` | Énergie électrique totale (graphes de consommation) |

**Eau chaude sanitaire**

| Paramètre | Rôle |
| --- | --- |
| `1600` / `1610` / `1612` | Mode ECS / consigne nominale / consigne réduite |
| `8830` | Température du ballon |
| `8003` | État de la production ECS |
| `8820` | Commande de la vanne 3 voies Q3 (retour MQTT direct) |
| `5731` | Type de Q3 (`2` = vanne de dérivation) |

**Facultatifs**

| Paramètre | Rôle |
| --- | --- |
| `0` | Horloge de la PAC (affichage et synchronisation) |
| `701` / `1001` | État de la dérogation C1 / C2 |
| `10990` / `10991` | Durée / écart de dérogation C1 |
| `10992` / `10993` | Durée / écart de dérogation C2 |
| `8450` / `8451` | Heures de fonctionnement / démarrages du compresseur |
| `2842` / `2843` | Durées minimales de marche / d'arrêt du compresseur |
| `7072` / `7073` | Démarrages par heure : seuil / actuel |

**Lus en HTTP JSON, sans emplacement MQTT** (option **Adresse BSB-LAN JSON**) : appoint électrique ECS `8821`, historique des défauts `6800–6819`, programmes horaires, loi d'eau (`720`, `721`, `730`, `740`, `741`, `750` et `1020`, `1021`, `1030`, `1040`, `1041`, `1050`).

Ces numéros viennent de l'installation de référence : vérifiez-les sur votre régulateur avant d'écrire quoi que ce soit.

## 📦 Installation avec HACS

1. Dans **HACS**, ouvrez le menu **⋮ → Dépôts personnalisés**.
2. Ajoutez ce dépôt en choisissant le type **Intégration** :

   ```text
   https://github.com/Jrmysmallstep/home-assistant-atlantic-alfea-bsb-lan
   ```

3. Recherchez **Atlantic Alfea BSB-LAN** dans HACS et installez-le.
4. **Redémarrez Home Assistant**.
5. Ouvrez **Paramètres → Appareils et services → Ajouter une intégration** et sélectionnez **Atlantic Alfea BSB-LAN**.
6. Vérifiez les paramètres BSB-LAN détectés et complétez ceux qui ne peuvent pas être associés automatiquement.

**Installation manuelle :** copiez le dossier `custom_components/atlantic_alfea_controller/` dans `/config/custom_components/`, puis redémarrez Home Assistant et ajoutez l'intégration.

## 🖥️ Ajouter les cartes au tableau de bord

### Carte PAC Synoptique

Dans **Paramètres → Tableaux de bord → Ressources**, ajoutez une ressource de type **Module JavaScript** ou modifiez l'URL de l'ancienne ressource, puis rechargez la page :

```text
/alfea-synoptique/pac-synoptique-card.js?v=1.5.30
```

Puis ajoutez une carte via l'éditeur visuel, ou utilisez :

```yaml
type: custom:pac-synoptique-card
title: Atlantic Alféa Extensa Duo
theme_mode: auto
layout_orientation: auto
layout_style: aerien
show_diagnostics: true
```

La carte propose les orientations automatique, paysage et portrait, ainsi que les styles Classique, Épurée et Aérien. **Le synoptique est une interface de supervision : il n'envoie pas de commande de régulation à la PAC.**

### Carte Programmes horaires (facultative)

Ajoutez une seconde ressource **Module JavaScript** :

```text
/alfea-synoptique/pac-programmes-card.js?v=1.5.30
```

Puis créez une carte manuelle :

```yaml
type: custom:pac-programmes-card
title: Programmes horaires PAC
```

La carte présente les cinq programmes et permet de demander leur **relecture** via Home Assistant. Cette action ne modifie pas les horaires dans le régulateur.

## ⚙️ Configuration et précautions

**Lecture des programmes :** renseignez l'option **Adresse BSB-LAN JSON**, puis utilisez le bouton **Programmes natifs - Actualiser**. Les cinq programmes correspondent à 35 lectures HTTP `/JQ` espacées ; aucune écriture `/JS` n'est envoyée pour cette fonction.

**Vanne Q3 :** le paramètre `8820` représente la **commande** de la vanne de dérivation sur les installations où `5731 = 2`. Confirmez cette configuration avant d'activer l'option correspondante. **Il ne s'agit pas d'un capteur de position mécanique réelle.**

**Paramètres MQTT :** la passerelle BSB-LAN dispose d'une limite de paramètres publiés en continu ; la lecture JSON des programmes natifs, de l'appoint ECS et des défauts ne consomme aucun emplacement supplémentaire.

**Sécurité :** vérifiez toujours les paramètres sur votre propre régulateur. Les commandes de changement de saison et certains comportements dépendent de la configuration matérielle. Évitez toute écriture de paramètres non validés sur votre installation.

## 📚 Documentation et ressources

- [Documentation détaillée du synoptique](docs/SYNOPTIQUE_V155.md)
- [Historique technique et notes des versions précédentes](docs/README_HISTORIQUE_V1525.md)
- [Documentation officielle BSB-LAN en français](https://docs.bsb-lan.de/fr/index.html)
- [Signaler un problème ou proposer une amélioration](https://github.com/Jrmysmallstep/home-assistant-atlantic-alfea-bsb-lan/issues)
- [Versions publiées](https://github.com/Jrmysmallstep/home-assistant-atlantic-alfea-bsb-lan/releases)

## ☕ Soutenir le projet

Cette intégration est gratuite. Si elle vous est utile, vous pouvez [m'offrir un café](https://buymeacoffee.com/jrmysmallstep). C'est facultatif et n'ouvre droit à aucune fonction en plus. Une étoile sur le dépôt ou un retour d'expérience aident tout autant.

---

**Projet communautaire non officiel**, sans affiliation avec Atlantic ni avec les développeurs de BSB-LAN. Les essais sur une installation de référence ne garantissent pas un fonctionnement identique sur toutes les PAC.
