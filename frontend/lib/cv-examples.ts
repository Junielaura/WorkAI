import type {
  CvTemplateKey,
  ResumeBasics,
  ResumeContent,
} from "@/lib/cv-api";

export type CvExample = {
  id: string;
  jobLabel: string;
  title: string;
  suggestedTemplate: CvTemplateKey;
  content: ResumeContent;
};

function basics(partial: ResumeBasics): ResumeBasics {
  return partial;
}

const base = {
  address: "",
  linkedin_url: "",
  website: "",
  birth_date: null,
  birth_place: "",
  region: "",
  departement: "",
  nationality: "Française",
  driving_license: "B",
  marital_status: "",
};

export const CV_EXAMPLES: CvExample[] = [
  {
    id: "data-analyst",
    jobLabel: "Data Analyst",
    title: "CV Léa Fontaine — Data Analyst",
    suggestedTemplate: "modern",
    content: {
      basics: basics({
        ...base,
        first_name: "Léa",
        last_name: "Fontaine",
        headline: "Data Analyst",
        email: "lea.fontaine@example.com",
        phone: "+33 6 98 12 34 56",
        city: "Lyon",
        country: "France",
        linkedin_url: "linkedin.com/in/lea-fontaine",
      }),
      summary:
        "Data Analyst avec 5 ans d'expérience en écosystème SaaS. Je transforme des jeux de données bruts en tableaux de bord actionnables, en SQL, Python et outils de visualisation, pour aider les équipes métier à décider vite et bien.",
      experiences: [
        {
          title: "Data Analyst Senior",
          company: "Nubelia Software (fictive)",
          location: "Lyon, France",
          start_date: "2021-03",
          end_date: null,
          current: true,
          description: "",
          achievements: [
            "Conçu un tableau de bord produit suivi quotidiennement par 40 collaborateurs",
            "Réduit de 30 % le délai de production des rapports hebdomadaires grâce à l'automatisation SQL",
            "Identifié une chute d'activation de 12 % et contribué à un plan de correction mesuré",
          ],
        },
        {
          title: "Data Analyst",
          company: "Atelier Marchand (fictif)",
          location: "Grenoble, France",
          start_date: "2019-09",
          end_date: "2021-02",
          current: false,
          description: "",
          achievements: [
            "Nettoyé et documenté 15 sources de données commerciales",
            "Automatise en Python le reporting mensuel des ventes (gain estimé de 2 jours par mois)",
          ],
        },
      ],
      education: [
        {
          degree: "Master Statistique et science des données",
          school: "Université Grenoble Alpes",
          location: "Grenoble, France",
          start_date: "2017-09",
          end_date: "2019-06",
          current: false,
          description: "",
        },
      ],
      skills: [
        { name: "SQL", level: 5, category: "Data" },
        { name: "Python (pandas)", level: 4, category: "Data" },
        { name: "Tableau / Power BI", level: 4, category: "Visualisation" },
        { name: "dbt", level: 3, category: "Data engineering" },
        { name: "A/B testing", level: 3, category: "Analyse" },
      ],
      languages: [
        { name: "Français", level: "Langue maternelle" },
        { name: "Anglais", level: "C1" },
      ],
      certifications: [
        { name: "Google Data Analytics Certificate", issuer: "Google", date: "2022", url: "" },
      ],
      interests: [{ name: "Dataviz" }, { name: "Course à pied" }],
      qualities: ["Rigoureuse", "Curieuse", "Pédagogue"],
      custom_sections: [],
      section_order: [],
      hidden_sections: [],
    },
  },
  {
    id: "developpeur-web",
    jobLabel: "Développeur Web",
    title: "CV Hugo Lambert — Développeur Web",
    suggestedTemplate: "vertical",
    content: {
      basics: basics({
        ...base,
        first_name: "Hugo",
        last_name: "Lambert",
        headline: "Développeur Web Full-Stack",
        email: "hugo.lambert@example.com",
        phone: "+33 7 45 22 18 90",
        city: "Nantes",
        country: "France",
        website: "hugolambert.example.com",
      }),
      summary:
        "Développeur full-stack avec 6 ans d'expérience sur des produits web SaaS. À l'aise de la base de données à l'interface, je privilégie un code testé, lisible et des livraisons incrémentales.",
      experiences: [
        {
          title: "Développeur Full-Stack",
          company: "Plateforme Kova (fictive)",
          location: "Nantes, France",
          start_date: "2020-06",
          end_date: null,
          current: true,
          description: "",
          achievements: [
            "Migré une application monolithique vers une API REST documentée (-40 % de temps de réponse moyen)",
            "Mis en place une suite de tests intégrant 200+ scénarios critiques en CI",
            "Animé les revues de code hebdomadaires d'une équipe de 5 développeurs",
          ],
        },
        {
          title: "Développeur Front-End",
          company: "Studio Pixelane (fictif)",
          location: "Rennes, France",
          start_date: "2018-01",
          end_date: "2020-05",
          current: false,
          description: "",
          achievements: [
            "Intégré 12 sites vitrines accessibles (score Lighthouse > 95)",
            "Réduit le temps de chargement initial de 3,2 s à 1,1 s sur la boutique principale",
          ],
        },
      ],
      education: [
        {
          degree: "Master Informatique, spécialité web",
          school: "Université de Nantes",
          location: "Nantes, France",
          start_date: "2015-09",
          end_date: "2018-06",
          current: false,
          description: "",
        },
      ],
      skills: [
        { name: "TypeScript / React", level: 5, category: "Front-end" },
        { name: "Node.js", level: 4, category: "Back-end" },
        { name: "PostgreSQL", level: 4, category: "Base de données" },
        { name: "Docker", level: 3, category: "DevOps" },
        { name: "Accessibilité web", level: 4, category: "Front-end" },
      ],
      languages: [
        { name: "Français", level: "Langue maternelle" },
        { name: "Anglais", level: "B2" },
      ],
      certifications: [
        { name: "AWS Certified Cloud Practitioner", issuer: "Amazon Web Services", date: "2023", url: "" },
      ],
      interests: [{ name: "Open source" }, { name: "Échecs" }],
      qualities: ["Autonome", "Rigoureux", "Esprit d'équipe"],
      custom_sections: [],
      section_order: [],
      hidden_sections: [],
    },
  },
  {
    id: "commercial",
    jobLabel: "Commercial",
    title: "CV Inès Kaci — Commerciale",
    suggestedTemplate: "horizontal",
    content: {
      basics: basics({
        ...base,
        first_name: "Inès",
        last_name: "Kaci",
        headline: "Commerciale B2B",
        email: "ines.kaci@example.com",
        phone: "+33 6 71 08 54 23",
        city: "Bordeaux",
        country: "France",
      }),
      summary:
        "Commerciale B2B avec 7 ans d'expérience en prospection et fidélisation de comptes PME. Orientée résultats, je construis des relations durables fondées sur la compréhension des besoins du client.",
      experiences: [
        {
          title: "Responsable de compte",
          company: "Distriplus (fictive)",
          location: "Bordeaux, France",
          start_date: "2021-01",
          end_date: null,
          current: true,
          description: "",
          achievements: [
            "Développé un portefeuille de 80 comptes PME (+25 % de chiffre d'affaires en 2 ans)",
            "Réactivé 18 clients dormants grâce à une campagne de relance ciblée",
            "Atteint 112 % de l'objectif annuel sur l'exercice 2024",
          ],
        },
        {
          title: "Commerciale terrain",
          company: "Nordal Diffusion (fictif)",
          location: "Lille, France",
          start_date: "2017-09",
          end_date: "2020-12",
          current: false,
          description: "",
          achievements: [
            "Prospecté plus de 300 contacts qualifiés par an sur un secteur de 4 départements",
            "Formé 3 nouveaux commerciaux aux techniques de découverte des besoins",
          ],
        },
      ],
      education: [
        {
          degree: "BTS Management commercial opérationnel",
          school: "Lycée professionnel Gustave-Flaubert (fictif)",
          location: "Lille, France",
          start_date: "2015-09",
          end_date: "2017-06",
          current: false,
          description: "",
        },
      ],
      skills: [
        { name: "Prospection B2B", level: 5, category: "Vente" },
        { name: "CRM (HubSpot)", level: 4, category: "Outils" },
        { name: "Négociation", level: 4, category: "Vente" },
        { name: "Fidélisation", level: 5, category: "Relation client" },
      ],
      languages: [
        { name: "Français", level: "Langue maternelle" },
        { name: "Anglais", level: "B2" },
      ],
      certifications: [
        { name: "HubSpot Sales Software", issuer: "HubSpot Academy", date: "2022", url: "" },
      ],
      interests: [{ name: "Networking" }, { name: "Théâtre d'improvisation" }],
      qualities: ["Persévérante", "Écoute active", "Orientée résultats"],
      custom_sections: [],
      section_order: [],
      hidden_sections: [],
    },
  },
  {
    id: "comptable",
    jobLabel: "Comptable",
    title: "CV Marc Delcourt — Comptable",
    suggestedTemplate: "professional",
    content: {
      basics: basics({
        ...base,
        nationality: "Française",
        first_name: "Marc",
        last_name: "Delcourt",
        headline: "Comptable général",
        email: "marc.delcourt@example.com",
        phone: "+33 6 20 97 41 08",
        city: "Toulouse",
        country: "France",
      }),
      summary:
        "Comptable général avec 8 ans d'expérience en PME et cabinet. Je sécurise les clôtures, la TVA et le reporting avec des processus documentés et des contrôles systématiques.",
      experiences: [
        {
          title: "Comptable général",
          company: "Groupe Ferrand (fictif)",
          location: "Toulouse, France",
          start_date: "2020-02",
          end_date: null,
          current: true,
          description: "",
          achievements: [
            "Réduit le délai de clôture mensuelle de 12 à 5 jours ouvrés",
            "Digitalisé la gestion des factures fournisseurs pour 120 comptes",
            "Préparé sans réserve les liasses fiscales 2022, 2023 et 2024",
          ],
        },
        {
          title: "Comptable",
          company: "Cabinet Aubert & Associés (fictif)",
          location: "Albi, France",
          start_date: "2016-09",
          end_date: "2020-01",
          current: false,
          description: "",
          achievements: [
            "Tenu la comptabilité de 25 clients TPE/PME en autonomie",
            "Traité les déclarations de TVA mensuelles et trimestrielles",
          ],
        },
      ],
      education: [
        {
          degree: "DCG — Diplôme de comptabilité et de gestion",
          school: "Université Toulouse Capitole",
          location: "Toulouse, France",
          start_date: "2013-09",
          end_date: "2016-06",
          current: false,
          description: "",
        },
      ],
      skills: [
        { name: "Comptabilité générale", level: 5, category: "Comptabilité" },
        { name: "TVA et fiscalité", level: 4, category: "Fiscalité" },
        { name: "Sage", level: 4, category: "Outils" },
        { name: "Excel (TCD, macros)", level: 4, category: "Outils" },
      ],
      languages: [
        { name: "Français", level: "Langue maternelle" },
        { name: "Anglais", level: "B1" },
      ],
      certifications: [
        { name: "Certification Sage Comptabilité", issuer: "Sage", date: "2021", url: "" },
      ],
      interests: [{ name: "Randonnée" }, { name: "Bénévolat comptable associatif" }],
      qualities: ["Précis", "Méthodique", "Confidentiel"],
      custom_sections: [],
      section_order: [],
      hidden_sections: [],
    },
  },
  {
    id: "infirmier",
    jobLabel: "Infirmier",
    title: "CV Nadia Cherif — Infirmière diplômée d'État",
    suggestedTemplate: "circular",
    content: {
      basics: basics({
        ...base,
        first_name: "Nadia",
        last_name: "Cherif",
        headline: "Infirmière diplômée d'État",
        email: "nadia.cherif@example.com",
        phone: "+33 7 83 56 29 14",
        city: "Marseille",
        country: "France",
        driving_license: "B",
      }),
      summary:
        "Infirmière diplômée d'État avec 6 ans d'expérience en soins généraux et en unité de médecine interne. Rigoureuse et empathique, j'assure la continuité et la sécurité des soins en équipe pluridisciplinaire.",
      experiences: [
        {
          title: "Infirmière en médecine interne",
          company: "Clinique Sainte-Anne (fictive)",
          location: "Marseille, France",
          start_date: "2021-05",
          end_date: null,
          current: true,
          description: "",
          achievements: [
            "Pris en charge quotidienne de 8 à 10 patients en unité de 24 lits",
            "Participé à la réduction de 20 % des erreurs d'administration médicamenteuse via une double vérification systématique",
            "Encadré 4 étudiants infirmiers en stage sur le service",
          ],
        },
        {
          title: "Infirmière en EHPAD",
          company: "Résidence Les Oliviers (fictif)",
          location: "Aix-en-Provence, France",
          start_date: "2019-09",
          end_date: "2021-04",
          current: false,
          description: "",
          achievements: [
            "Suivi de 30 résidents dépendants (transmissions, constantes, pansements)",
            "Mis en place un cahier de liaison numérique améliorant le relais entre équipes",
          ],
        },
      ],
      education: [
        {
          degree: "Diplôme d'État d'infirmier",
          school: "IFSI de Marseille (fictif)",
          location: "Marseille, France",
          start_date: "2016-09",
          end_date: "2019-06",
          current: false,
          description: "",
        },
      ],
      skills: [
        { name: "Soins généraux", level: 5, category: "Soins" },
        { name: "Administration des traitements", level: 5, category: "Soins" },
        { name: "Transmissions ciblées", level: 4, category: "Traçabilité" },
        { name: "Prise de constantes", level: 5, category: "Soins" },
      ],
      languages: [
        { name: "Français", level: "Langue maternelle" },
        { name: "Arabe", level: "Langue maternelle" },
        { name: "Anglais", level: "B1" },
      ],
      certifications: [
        { name: "Formation aux gestes et soins d'urgence (AFGSU niveau 2)", issuer: "CESU Bouches-du-Rhône (fictif)", date: "2022", url: "" },
      ],
      interests: [{ name: "Natation" }, { name: "Bénévolat en maison de retraite" }],
      qualities: ["Empathique", "Rigoureuse", "Calme en situation d'urgence"],
      custom_sections: [],
      section_order: [],
      hidden_sections: [],
    },
  },
  {
    id: "designer-graphique",
    jobLabel: "Designer graphique",
    title: "CV Tom Reynaud — Designer graphique",
    suggestedTemplate: "informel",
    content: {
      basics: basics({
        ...base,
        first_name: "Tom",
        last_name: "Reynaud",
        headline: "Designer graphique",
        email: "tom.reynaud@example.com",
        phone: "+33 6 55 14 87 30",
        city: "Paris",
        country: "France",
        website: "tomreynaud.example.com",
      }),
      summary:
        "Designer graphique avec 5 ans d'expérience en branding et édition digitale. Je conçois des identités visuelles cohérentes, du logo au kit réseaux sociaux, en lien étroit avec les équipes éditoriales.",
      experiences: [
        {
          title: "Designer graphique",
          company: "Agence Forme Libre (fictive)",
          location: "Paris, France",
          start_date: "2021-09",
          end_date: null,
          current: true,
          description: "",
          achievements: [
            "Créé 6 identités visuelles complètes (logo, palette, typographies, déclinaisons)",
            "Réduit de 35 % les délais de production de visuels réseaux sociaux grâce à des gabarits partagés",
            "Présenté et défendu les propositions créatives auprès de 10 clients",
          ],
        },
        {
          title: "Graphiste junior",
          company: "Éditions du Parc (fictif)",
          location: "Paris, France",
          start_date: "2019-01",
          end_date: "2021-08",
          current: false,
          description: "",
          achievements: [
            "Mise en page de 15 catalogues saisonniers (24 à 64 pages)",
            "Préparé les fichiers d'impression en respectant les contraintes CMJN des imprimeurs",
          ],
        },
      ],
      education: [
        {
          degree: "DNMADE — Design graphique",
          school: "École des arts décoratifs (fictive)",
          location: "Paris, France",
          start_date: "2016-09",
          end_date: "2019-06",
          current: false,
          description: "",
        },
      ],
      skills: [
        { name: "Adobe Illustrator", level: 5, category: "Création" },
        { name: "Adobe Photoshop", level: 4, category: "Création" },
        { name: "InDesign", level: 4, category: "Édition" },
        { name: "Figma", level: 3, category: "Digital" },
        { name: "Branding", level: 4, category: "Stratégie" },
      ],
      languages: [
        { name: "Français", level: "Langue maternelle" },
        { name: "Anglais", level: "B2" },
      ],
      certifications: [
        { name: "Adobe Certified Professional — Illustrator", issuer: "Adobe", date: "2022", url: "" },
      ],
      interests: [{ name: "Photographie argentique" }, { name: "Typographie" }],
      qualities: ["Créatif", "À l'écoute", "Souci du détail"],
      custom_sections: [],
      section_order: [],
      hidden_sections: [],
    },
  },
];
